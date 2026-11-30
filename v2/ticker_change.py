"""1130-02: 백테스터 저장으로 엔진 종목을 바꿀 때 화면 서버가 하는 확인 (읽기만 — 실매매 DB 쓰기·업비트 호출 없음).

종목이 바뀌는 저장(새 종목 ≠ 엔진 종목)·적용 요청은 아래 순서로 확인하고, 하나라도 걸리면 409 로 막는다(파일·이력 무변경).
  1. holding_ticker_change  옛(엔진) 종목을 갖고 있음 — 지갑 사본(가용+잠김 ≥ 1e-6) 또는 분할 상태(회차·수량·체결 대기)
  2. target_ticker_held     새 종목을 이미 갖고 있음(사용자 결정 「1130-02 ㉠ (라)」 — 봇이 넘겨받지 않게)
  3. wallet_cache_stale     (실계좌만) 지갑 사본이 오래됨 — 두 조건을 모두 만족해야 통과:
       (가) 실계좌 엔진이 지금 돎(생존 파일 running + engine_status.last_mode = LIVE)
       (나) account_positions 모든 행 updated_at 의 최솟값이 3분 안
     읽기 실패·행 0·못 읽는 시각이 하나라도 있으면 막는다(fail closed).
최솟값에서 빼는 행은 services/db.py sync_all_positions 2단계 건너뛰기 조건과 같다(KRW- 로 시작하지 않거나 '-' 로 나눠 2조각이 아닌 행).
엔진은 새 종목 지갑을 보지 않으므로(옛 종목만 막음) 이 확인이 새 종목 쪽의 유일한 방어다.
"""
import json
import sqlite3
from datetime import datetime
from typing import Optional

from v2 import db, status as v2status

FLAT_EPS = 1e-6                 # engine/strategy_switch.FLAT_EPS 와 같은 값(시험이 비교)
WALLET_FRESH_SEC = 180          # 지갑 사본 최솟값이 이 초 안이어야 통과(3분)
MAX_POSITION_ROWS = 10000
ENGINE_ALIVE_FILE = ".engine_alive.json"

SQL_POSITION_QTY = ("SELECT virtual_coin, virtual_coin_locked FROM account_positions "
                    "WHERE user_id=? AND ticker=? LIMIT 1")
SQL_POSITION_STAMPS = "SELECT ticker, updated_at FROM account_positions WHERE user_id=? LIMIT 10001"
SQL_PULLBACK_HELD = ("SELECT entry_count, qty, pending_fill FROM pullback_state "
                     "WHERE user_id=? AND mode=? LIMIT 1")
SQL_LAST_MODE = "SELECT last_mode FROM engine_status WHERE user_id=? LIMIT 1"

HOLDING = "holding_ticker_change"
TARGET_HELD = "target_ticker_held"
STALE = "wallet_cache_stale"


def sync_skips(ticker) -> bool:
    """services/db.py sync_all_positions 2단계(:2503-2509)가 건너뛰는 행이면 True — 그 조건과 똑같이."""
    if not isinstance(ticker, str) or not ticker:
        return True
    if not ticker.startswith("KRW-"):
        return True
    return len(ticker.split("-")) != 2


def _num(v) -> float:
    return 0.0 if v is None else float(v)


def wallet_qty(user_id: str, ticker: str) -> float:
    """account_positions 한 종목의 가용 + 잠김. 행이 없으면 0. 읽기 실패는 예외."""
    rows = db.query(user_id, SQL_POSITION_QTY, (user_id, ticker))
    if not rows:
        return 0.0
    return _num(rows[0].get("virtual_coin")) + _num(rows[0].get("virtual_coin_locked"))


def pullback_held(user_id: str, mode: str) -> "tuple[bool, float]":
    """분할 상태 표의 보유 흔적 (있음, 수량). 회차>0·수량>0·체결 대기≠0 중 하나면 있음. 읽기 실패는 예외."""
    rows = db.query(user_id, SQL_PULLBACK_HELD, (user_id, mode))
    if not rows:
        return (False, 0.0)
    r = rows[0]
    qty = _num(r.get("qty"))
    held = int(_num(r.get("entry_count"))) > 0 or qty > 0 or int(_num(r.get("pending_fill"))) != 0
    return (held, max(qty, 0.0))


def _live_engine_running(user_id: str, now: datetime) -> bool:
    """(가) 그 사용자의 실계좌 엔진이 지금 돎. 생존 파일은 모드를 구분하지 않으므로 engine_status.last_mode(시작 때 모드)를 함께 본다."""
    try:
        with open(db.DATA_DIR / ENGINE_ALIVE_FILE, "rb") as f:
            alive = json.loads(f.read(65536).decode("utf-8"))
    except (OSError, ValueError):
        return False
    if not v2status.engine_alive_running(alive, user_id, now):
        return False
    rows = db.query(user_id, SQL_LAST_MODE, (user_id,))
    return bool(rows) and str(rows[0].get("last_mode") or "").upper() == "LIVE"


def wallet_fresh(user_id: str, now: datetime) -> bool:
    """(나) 동기화가 건너뛰지 않는 모든 행 updated_at 의 최솟값이 3분 안. 행 0·못 읽는 값이 있으면 False. 읽기 실패는 예외."""
    rows = db.query(user_id, SQL_POSITION_STAMPS, (user_id,))
    if len(rows) > MAX_POSITION_ROWS:
        return False
    oldest = None
    for r in rows:
        if sync_skips(r.get("ticker")):
            continue
        raw = r.get("updated_at")
        if not isinstance(raw, str) or not raw.strip():
            return False
        try:
            t = db.parse_ts(raw)            # KST ISO(+09:00) · 시간대 없는 DATETIME(KST 로 봄) 두 모양
        except (ValueError, TypeError):
            return False
        if oldest is None or t < oldest:
            oldest = t
    if oldest is None:
        return False
    return (now - oldest).total_seconds() <= WALLET_FRESH_SEC


def check_change(user_id: str, mode: str, old: str, new: str, now: Optional[datetime] = None) -> Optional[dict]:
    """종목 old → new 로 바꿔도 되는가. 통과면 None, 아니면 {"error": 코드, "ticker", "target", "qty"?}.
    old == new 이면 확인하지 않는다(지금처럼 통과). 표·행을 못 읽으면 wallet_cache_stale(fail closed)."""
    if old == new:
        return None
    now = now or datetime.now(db.KST)
    base = {"ticker": old, "target": new}
    try:
        q_old = wallet_qty(user_id, old)
        held_state, q_state = pullback_held(user_id, mode)
        if q_old >= FLAT_EPS or held_state:
            return dict(base, error=HOLDING, qty=max(q_old, q_state))
        q_new = wallet_qty(user_id, new)
        if q_new >= FLAT_EPS:
            return dict(base, error=TARGET_HELD, qty=q_new)
        if mode == "LIVE":      # 모의(TEST)는 account_positions 가 모의 지갑 원본이라 오래됨 검사를 하지 않는다
            if not _live_engine_running(user_id, now):
                return dict(base, error=STALE, reason="engine_not_live")
            if not wallet_fresh(user_id, now):
                return dict(base, error=STALE, reason="wallet_old")
    except (sqlite3.Error, OSError, ValueError, TypeError):
        return dict(base, error=STALE, reason="read_failed")
    return None
