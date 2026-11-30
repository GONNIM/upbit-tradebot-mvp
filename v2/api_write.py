"""신버전 대시보드 쓰기 API: 「저장만 하기」 (POST /v2/api/params/save, GET /v2/api/params/current),
매매 중지/재개 (POST /v2/api/pause), 로그아웃 (POST /v2/api/logout).

- 매매 중지/재개는 v2.db.set_paused 한 함수만 실매매 DB 에 쓴다(users.trading_paused 한 칸 + logs 한 줄).
  로그아웃은 신버전 세션 쿠키(v2s)만 지운다.
- 「저장만 하기」가 쓰는 곳은 PULLBACK 파라미터 파일 하나(제자리 덮어쓰기)와 신버전 이력 DB(v2hist)뿐이다.
  실매매 DB 와 EMA·MACD 파라미터 파일, active_strategy 파일은 건드리지 않는다.
- 임시 파일+rename 은 쓰지 않는다(E18: 서비스 유닛이 그 파일 하나만 쓰기 허용).
- 6단계(파일 쓰기)와 7단계(이력) 사이에 프로세스가 죽으면 파일은 새 값·이력은 없는 틈이 남는다
  (알려진 틈: 복구는 GET current 와 v2hist 마지막 행 대조).
- 오류 응답 본문에는 파일 내용·경로·예외 문자열을 넣지 않는다.
"""
import hashlib
import json
import logging
import os
import re
import sqlite3
from datetime import datetime

from v2 import auth, control, db, params_schema, ticker_change
from v2.handlers import ApiHandler

log = logging.getLogger(__name__)

MAX_BODY_BYTES = 64 * 1024
_TICKER_RE = re.compile(r"^KRW-[A-Z]{1,15}$")   # 2차 T13: 엔진 로더와 같게(영문 대문자만)
SQL_SAVED_AT = "SELECT saved_at FROM v2_settings_history WHERE id=? LIMIT 1"


def _write_in_place(path, text):
    """파일을 열린 그대로(inode 유지) 덮어쓴다. 새 내용·되쓰기가 같은 함수를 쓴다."""
    with open(path, "r+", encoding="utf-8", newline="") as f:
        f.seek(0)
        f.write(text)
        f.truncate()
        f.flush()
        os.fsync(f.fileno())


class SaveHandler(ApiHandler):
    def post(self):
        user = self.current_user["user_id"]

        # 1. 본문
        raw = self.request.body or b""
        if len(raw) > MAX_BODY_BYTES:
            return self.send_json({"error": "bad_request"}, 400)
        try:
            req = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return self.send_json({"error": "bad_request"}, 400)
        source = req.get("source") if isinstance(req, dict) else None
        if source not in ("binance", "upbit"):   # 시험한 데이터 출처(이력 메모에 남김)
            return self.send_json({"error": "bad_request"}, 400)

        # 2. 검증
        try:
            params = params_schema.validate_params(req.get("params"), source)
        except ValueError as e:
            return self.send_json({"error": "invalid_param", "field": str(e)}, 400)

        # 2-1. 1109 작업 C: 눌림목 전용 투자 비율(%) — 선택 필드. 없으면 기존 저장값 보존, null 이면 입장 모드 칸만 지움
        ratio_given = isinstance(req, dict) and "investRatioPct" in req
        ratio = None
        if ratio_given:
            try:
                ratio = params_schema.valid_ratio(req.get("investRatioPct"))
            except ValueError:
                return self.send_json({"error": "invest_ratio_pct"}, 400)

        # 2-2. 1110-01: 추적 손절 — 선택 필드 trailing({ts_on, ts_mode, ts_pct}). 없으면 기존 저장값 보존, 끔이면 3키를 지움
        trailing_given = isinstance(req, dict) and "trailing" in req
        trailing = None
        if trailing_given:
            try:
                trailing = params_schema.valid_trailing(req.get("trailing"))
            except ValueError:
                return self.send_json({"error": "invalid_param", "field": "trailing"}, 400)
            if trailing is None:
                return self.send_json({"error": "invalid_param", "field": "trailing"}, 400)

        # 3. 엔진 종목
        engine_ticker = self._engine_ticker(user)
        if engine_ticker is None:
            return self.send_json({"error": "engine_ticker_unknown"}, 409)

        # 4. 실매매 DB 가 없으면 이력 DB 를 만들 수 없다
        if not db.live_db_path(user).exists():
            return self.send_json({"error": "no_data"}, 404)

        # 4-1. 1130-02 B1: 저장 종목. 지금 전략이 PULLBACK(active 파일·적용본)이고 시험 출처가 업비트면 시험한 종목으로 저장한다
        #      (keepTicker=true 면 지금처럼 엔진 종목 — 「숫자만 지금 종목에」). 그 밖(EMA·MACD·바이낸스)은 지금처럼 엔진 종목.
        keep_ticker = isinstance(req, dict) and req.get("keepTicker") is True
        ticker = engine_ticker
        if source == "upbit" and not keep_ticker and self._strategy_value(user) == "PULLBACK":
            ticker = params["symbol"]       # validate_params 가 ^KRW-[A-Z]{1,15}$ 로 이미 검사함
        # 4-2. 1130-02 B2: 종목이 바뀌는 저장이면 옛 종목·새 종목 보유와 지갑 사본을 확인한다(걸리면 파일·이력 무변경)
        if ticker != engine_ticker:
            block = ticker_change.check_change(user, self.current_user["mode"], engine_ticker, ticker)
            if block is not None:
                return self.send_json(block, 409)

        # 5·6. 파일 읽기(없으면 500, 만들지 않음)
        path = db.pullback_params_path(user)
        try:
            with open(path, "r+", encoding="utf-8", newline="") as f:
                old = f.read()
        except FileNotFoundError:
            return self.send_json({"error": "pullback_file_missing",
                                   "message": "배포 설정 누락"}, 500)
        except (OSError, UnicodeDecodeError):
            return self.send_json({"error": "file_write_failed"}, 500)

        file_dict = params_schema.to_engine_file(params, ticker)
        try:   # 2차 T13: 이전 저장본의 선택 4키(거래 시간)는 지우지 않는다(깨진 이전 파일이면 보존할 것 없음)
            file_dict = params_schema.keep_optional(file_dict, json.loads(old))
        except ValueError:
            pass
        if ratio_given:      # 입장 모드의 키만 바꾼다(다른 모드 키는 keep_optional 이 보존한 값 그대로)
            rkey = params_schema.ratio_key(self.current_user["mode"])
            if ratio is None:
                file_dict.pop(rkey, None)
            else:
                file_dict[rkey] = ratio
        if trailing_given:   # 1110-01: 시험한 추적 손절 설정 그대로(끔이면 키 없음)
            file_dict = params_schema.apply_trailing(file_dict, trailing)
        new_text = json.dumps(file_dict, ensure_ascii=False, indent=2) + "\n"
        try:
            _write_in_place(path, new_text)
        except FileNotFoundError:
            # 읽은 뒤 파일이 지워짐: open 단계 실패라 쓴 것이 없다. 되쓰기·생성 없이 종료.
            return self.send_json({"error": "pullback_file_missing",
                                   "message": "배포 설정 누락"}, 500)
        except Exception:
            if self._restore(user, path, old):
                return self.send_json({"error": "file_write_failed"}, 500)
            return self.send_json({"error": "file_changed"}, 500)

        # 7. 이력
        params_json = json.dumps(params, ensure_ascii=False)
        try:
            history_id = db.insert_history(user, params_json, "source=" + source)
        except Exception:
            if self._restore(user, path, old):
                return self.send_json({"error": "history_failed"}, 500)
            return self.send_json({"error": "file_changed"}, 500)

        # 8. 응답 (saved_at 조회 실패는 저장 실패가 아니다)
        # 2차 T13: 「이 설정으로 동작」이 엔진에 넘길 저장본 해시(파일에 쓴 바이트 그대로)
        self.send_json({"ok": True, "history_id": history_id,
                        "saved_at": self._saved_at(user, history_id),
                        "ticker": ticker, "engine_ticker": engine_ticker,
                        "ticker_changed": ticker != engine_ticker, "interval": file_dict["interval"],
                        "saved_sha256": hashlib.sha256(new_text.encode("utf-8")).hexdigest()})

    @staticmethod
    def _strategy_value(user):
        return db.active_strategy(user)[0]

    @staticmethod
    def _engine_ticker(user):
        value, _mtime = db.active_strategy(user)
        if not value:
            return None
        try:
            sp = db.active_params(user, value)   # 2차 T13: PULLBACK 운용 중이면 적용본 종목
        except ValueError:
            return None
        t = db.normalize_ticker(sp.get("ticker"))   # 'JTO' → 'KRW-JTO'
        if t is not None and _TICKER_RE.fullmatch(t):
            return t
        return None

    @staticmethod
    def _restore(user, path, old):
        """old 로 제자리 되쓰기. 성공 True, 실패면 경고 1줄 남기고 False."""
        try:
            _write_in_place(path, old)
            return True
        except Exception:
            log.warning("pullback params file may be changed: user=%s path=%s",
                        user, path)
            return False

    @staticmethod
    def _saved_at(user, history_id):
        try:
            conn = db.open_v2hist(user)
            try:
                row = conn.execute(SQL_SAVED_AT, (history_id,)).fetchone()
            finally:
                conn.close()
            return row[0] if row else None
        except Exception:
            return None


class CurrentHandler(ApiHandler):
    def get(self):
        user = self.current_user["user_id"]
        path = db.pullback_params_path(user)
        try:
            st = path.stat()
        except OSError:
            return self.send_json({"exists": False, "params": None,
                                   "mtime": None, "broken": False})
        mtime = datetime.fromtimestamp(st.st_mtime, db.KST).isoformat()
        params, broken = None, False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                params = data
            else:
                broken = True
        except (OSError, ValueError):
            broken = True
        self.send_json({"exists": True, "params": params,
                        "mtime": mtime, "broken": broken})


class TickerCheckHandler(ApiHandler):
    """GET /v2/api/params/ticker-check?symbol=KRW-PROM&source=upbit (1130-02 B3) — 저장 확인 창이 저장 전에 미리 읽는다.
    저장 POST 가 쓰는 규칙과 같은 함수(SaveHandler 의 범위 판정 + ticker_change.check_change)를 쓴다. 읽기만 한다.
    응답: in_scope(종목 바꾸기 범위: 지금 전략 PULLBACK + 업비트 출처) · engine_ticker · engine_interval · target(바뀔 종목, 범위 밖·형식 틀림이면 null)
    · changes(target ≠ 엔진 종목) · ok(통과) · block(걸린 확인: {error, ticker, target, qty?, reason?} 아니면 null)."""

    def get(self):
        user = self.current_user["user_id"]
        source = self.get_argument("source", "")
        symbol = self.get_argument("symbol", "").strip().upper()
        engine_ticker = SaveHandler._engine_ticker(user)
        engine_interval = None
        try:
            iv = db.active_params(user, db.active_strategy(user)[0]).get("interval")
            engine_interval = iv if isinstance(iv, str) else None
        except ValueError:
            engine_interval = None
        in_scope = (source == "upbit" and engine_ticker is not None
                    and SaveHandler._strategy_value(user) == "PULLBACK")
        target = symbol if in_scope and _TICKER_RE.fullmatch(symbol) else None
        changes = target is not None and target != engine_ticker
        block = None
        if changes:
            block = ticker_change.check_change(user, self.current_user["mode"], engine_ticker, target)
        self.send_json({"in_scope": in_scope, "engine_ticker": engine_ticker, "engine_interval": engine_interval,
                        "target": target, "changes": changes, "ok": block is None, "block": block})


def _read_json_dict(path):
    """파일 → dict. 없거나 깨졌거나 dict 가 아니면 None."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    return d if isinstance(d, dict) else None


def _trailing_or_off(d):
    """dict 의 추적 손절 3키 → 정규화 dict. 없거나 틀리면 끔."""
    try:
        ts = params_schema.valid_trailing(d) if isinstance(d, dict) else None
    except ValueError:
        ts = None
    return ts if ts is not None else {"ts_on": False}


class LastSavedHandler(ApiHandler):
    """GET /v2/api/params/last-saved (1121-03 A1, 결정 ③) — 백테스터 시작값 = 그 사용자 이력 마지막 행의 화면 값 25칸
    + 추적 손절(저장본 파일 3키, 없으면 끔). 이력 DB 가 없으면 만들지 않고 exists=false. 깨진 행·검증 실패·출처 없는 행은
    broken(화면 기본값). differs_from_applied = 이력 25칸을 적용본 종목으로 바꾼 23키 + 추적 손절 3키 중 하나라도 적용본과 다름
    (투자비율은 비교하지 않음). 적용본이 없거나 깨졌으면 null. 읽기만 한다."""

    def get(self):
        user = self.current_user["user_id"]
        try:
            row = db.last_history_full(user)
        except FileNotFoundError:
            return self.send_json({"exists": False})
        except (sqlite3.Error, OSError):
            return self.send_json({"error": "db_unavailable"}, 503)
        if row is None:
            return self.send_json({"exists": False})
        note = row.get("note") if isinstance(row.get("note"), str) else ""
        source = note[len("source="):] if note.startswith("source=") else None
        try:
            if source not in ("upbit", "binance"):
                raise ValueError("source")
            raw = json.loads(row.get("params_json") or "")
            params = params_schema.validate_params(raw, source)
        except (ValueError, TypeError, RecursionError):
            return self.send_json({"exists": False, "broken": True})
        try:
            saved_at_text = db.kst_stamp(db.parse_ts(str(row.get("saved_at") or "")))
        except (ValueError, TypeError):
            saved_at_text = "—"
        saved = _read_json_dict(db.pullback_params_path(user))
        trailing = _trailing_or_off(saved)
        applied = _read_json_dict(db.applied_params_path(user))
        differs = None
        saved_ticker = db.normalize_ticker((saved or {}).get("ticker"))
        if applied is not None:
            eng = params_schema.to_engine_file(params, applied.get("ticker"))
            differs = any(eng[k] != applied.get(k) for k in eng if k != "ticker")
            if _trailing_or_off(applied) != trailing:
                differs = True
            # 1130-02 B6: 업비트 출처는 저장본 파일의 종목과 적용본 종목도 비교한다(이력 symbol 이 아니라 파일 — keepTicker 저장은
            # 이력이 PROM 이어도 저장본은 JTO). 바이낸스 출처는 종목 비교를 하지 않는다.
            applied_ticker = db.normalize_ticker(applied.get("ticker"))
            if source == "upbit" and saved_ticker and applied_ticker and saved_ticker != applied_ticker:
                differs = True
        # 1130-02 B8: 이력 symbol 과 저장본 종목이 다르면 화면이 따로 알린다(「PROM 으로 저장했다」 오해 막음)
        tested = params.get("symbol") if source == "upbit" else None
        self.send_json({"exists": True, "saved_at": row.get("saved_at"), "saved_at_text": saved_at_text,
                        "source": source, "params": params, "trailing": trailing,
                        "differs_from_applied": differs,
                        "saved_ticker": saved_ticker if source == "upbit" else None,
                        "tested_ticker": tested})


class PauseHandler(ApiHandler):
    """POST /v2/api/pause {"paused": true|false} — Origin·세션·허용 목록은 ApiHandler 가 확인."""

    def post(self):
        raw = self.request.body or b""
        if len(raw) > 1024:
            return self.send_json({"error": "bad_request"}, 400)
        try:
            req = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return self.send_json({"error": "bad_request"}, 400)
        if not isinstance(req, dict) or not isinstance(req.get("paused"), bool):
            return self.send_json({"error": "bad_request"}, 400)
        user = self.current_user["user_id"]
        try:
            db.set_paused(user, req["paused"])
        except FileNotFoundError:
            return self.send_json({"error": "no_data"}, 404)
        except sqlite3.Error:
            return self.send_json({"error": "db_unavailable"}, 503)
        self.send_json({"ok": True, "paused": req["paused"]})


class ControlHandler(ApiHandler):
    """POST /v2/api/control {"kind","payload"} (2차 T11) — 세션 user·입장 모드로 엔진 제어 요청 파일을 쓴다.
    진행 중 요청이 있으면 409 busy. 실행은 엔진 프로세스가 한다(이 프로세스는 엔진 모듈이 없다)."""

    def post(self):
        raw = self.request.body or b""
        if len(raw) > 8 * 1024:
            return self.send_json({"error": "bad_request"}, 400)
        try:
            req = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return self.send_json({"error": "bad_request"}, 400)
        if not isinstance(req, dict):
            return self.send_json({"error": "bad_request"}, 400)
        u = self.current_user
        if req.get("kind") == "apply_params":
            # 2차 T13: 「이 설정으로 동작」은 업비트 데이터로 시험한 마지막 저장만(바이낸스 결과는 참고용 — 엔진도 다시 본다)
            try:
                _hid, source = db.last_history(u["user_id"])
            except (sqlite3.Error, OSError, ValueError):
                return self.send_json({"error": "db_unavailable"}, 503)
            if source != "upbit":
                return self.send_json({"error": "source_not_upbit"}, 400)
            # 1130-02 B2-1: 「저장만 하기」 뒤 따로 적용하는 경우 — 저장본 종목 ≠ 적용본 종목이면 종목 바꾸기 확인을 한 번 더 한다
            block = _ticker_change_block(u)
            if block is not None:
                return self.send_json(block, 409)
        keys = None
        if req.get("kind") == "ops_settings":
            # 2차 T14: 운용 설정 = 거래 시간 4키만(형식이 맞을 때만 요청). 엔진이 지금 적용본에 이 4키만 합친다.
            payload = req.get("payload")
            keys = control.ops_keys_or_none(payload.get("keys") if isinstance(payload, dict) else None)
            if keys is None or set(payload) != {"keys"}:
                return self.send_json({"error": "bad_request"}, 400)
            # fix 1 (PO 결정 2·3): 저장본 4키 맞춤은 새 전략 운용 중 + 그 모드 예약 없음일 때만. 아니면 요청도 쓰지 않는다.
            # 1109: 실계좌(LIVE)도 이제 열렸다 — 엔진이 모드 표식·모드 충돌을 판정한다(여기서 먼저 막지 않음).
            active, _mt = db.active_strategy(u["user_id"])
            if active != "PULLBACK":
                return self.send_json({"error": "not_pullback"}, 409)
            try:
                if control.reservation(u["user_id"], u["mode"]) is not None:
                    return self.send_json({"error": "reserved"}, 409)
            except sqlite3.Error:
                return self.send_json({"error": "reservation_unknown"}, 503)
            # 1029-09: 「시간 밖에도 익절」(allow_sell_during_off_hours) 잠금을 풂 — 결정 1029-08 뒤 바꿀 수 있다(형식은 위 검사).
        try:
            rid = control.write_request(u["user_id"], u["mode"], req.get("kind"), req.get("payload", {}))
        except control.Busy as e:
            return self.send_json({"error": "busy", "pending": e.pending}, 409)
        except ValueError:
            return self.send_json({"error": "bad_request"}, 400)
        except OSError:
            return self.send_json({"error": "file_write_failed"}, 500)
        if keys is not None:
            # 저장본의 같은 4키도 맞춰 쓴다 — 다음 「이 설정으로 동작」(저장본 → 적용본)이 거래 시간을 지우지 않게.
            # 요청을 쓴 뒤에만(진행 중 요청으로 거절되면 저장본도 그대로). 실패해도 요청은 나갔다(응답에 표시).
            return self.send_json({"id": rid, "saved_synced": _sync_saved_ops_keys(u["user_id"], keys)}, 202)
        self.send_json({"id": rid}, 202)


def _ticker_change_block(u):
    """B2-1: 지금 전략이 PULLBACK 이고 저장본 종목 ≠ 적용본 종목이면 check_change 결과(걸리면 dict), 아니면 None."""
    user = u["user_id"]
    if db.active_strategy(user)[0] != "PULLBACK":
        return None
    saved = db.normalize_ticker((_read_json_dict(db.pullback_params_path(user)) or {}).get("ticker"))
    applied = db.normalize_ticker((_read_json_dict(db.applied_params_path(user)) or {}).get("ticker"))
    if not saved or not applied:
        # 1130-02 (verifier 권고 2): 종목을 못 읽으면 같다고 보지 않고 막는다(fail closed)
        return {"error": "ticker_unknown", "message": "종목을 확인할 수 없어 적용하지 않았습니다"}
    if saved == applied:
        return None
    return ticker_change.check_change(user, u["mode"], applied, saved)



def _sync_saved_ops_keys(user, keys) -> bool:
    """저장본(신버전이 쓰는 파일 하나, 제자리 덮어쓰기)의 운용 설정 4키만 바꾼다. 다른 키·이력(v2hist)은 그대로.
    파일이 없거나 깨졌으면 쓰지 않고 False."""
    path = db.pullback_params_path(user)
    try:
        with open(path, "r", encoding="utf-8", newline="") as f:
            old = f.read()
        d = json.loads(old)
    except (OSError, ValueError, UnicodeDecodeError):
        return False
    if not isinstance(d, dict):
        return False
    d.update(keys)
    try:
        _write_in_place(path, json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    except Exception:
        SaveHandler._restore(user, path, old)
        return False
    return True


class AppliedHandler(ApiHandler):
    """POST /v2/api/params/applied {"history_id", "request_id"} (2차 T13) — 엔진 적용 결과가 done 이고 그 행이 마지막 저장이면
    v2hist 그 행 applied_at 을 결과 시각(KST ISO)으로 1회 채운다. 결과 파일은 읽기만(엔진이 쓴 것)."""

    def post(self):
        raw = self.request.body or b""
        if len(raw) > 1024:
            return self.send_json({"error": "bad_request"}, 400)
        try:
            req = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            return self.send_json({"error": "bad_request"}, 400)
        if not isinstance(req, dict):
            return self.send_json({"error": "bad_request"}, 400)
        hid, rid = req.get("history_id"), req.get("request_id")
        if isinstance(hid, bool) or not isinstance(hid, int) or not isinstance(rid, str):
            return self.send_json({"error": "bad_request"}, 400)
        user = self.current_user["user_id"]
        try:
            res = control.read_result(user, rid)
        except ValueError:
            return self.send_json({"error": "bad_request"}, 400)
        detail = (res or {}).get("detail") if isinstance(res, dict) else None
        if not res or res.get("status") != "done" or not isinstance(detail, dict) \
                or not isinstance(detail.get("applied_sha256"), str):
            return self.send_json({"error": "not_applied"}, 409)
        try:
            last_id, _source = db.last_history(user)
            if last_id != hid:
                return self.send_json({"error": "not_latest"}, 409)
            # fix 1: 그 결과가 이 저장을 적용한 것이어야 한다(옛 request_id 결과로 새 저장 행을 채우지 않음).
            # 이력 행에는 해시 칸이 없고, 마지막 저장 행의 저장본 = 지금 저장본 파일이라 그 바이트 해시와 비교한다.
            try:
                saved_sha = hashlib.sha256(db.pullback_params_path(user).read_bytes()).hexdigest()
            except OSError:
                return self.send_json({"error": "not_applied"}, 409)
            if detail["applied_sha256"] != saved_sha:
                return self.send_json({"error": "stale_result"}, 409)
            at = res.get("at") if isinstance(res.get("at"), str) else db.now_kst_iso()
            changed = db.set_applied_at(user, hid, at)
        except FileNotFoundError:
            return self.send_json({"error": "no_data"}, 404)
        except sqlite3.Error:
            return self.send_json({"error": "db_unavailable"}, 503)
        self.send_json({"ok": True, "applied_at": at, "changed": changed})


class LogoutHandler(ApiHandler):
    """POST /v2/api/logout — 이 브라우저의 신버전 세션 쿠키만 지운다(서버 폐기 없음)."""

    def post(self):
        self.clear_cookie(auth.SESSION_COOKIE, path="/v2/")
        self.send_json({"ok": True, "redirect": "/"})


ROUTES = [
    (r"/v2/api/pause", PauseHandler),
    (r"/v2/api/control", ControlHandler),
    (r"/v2/api/logout", LogoutHandler),
    (r"/v2/api/params/save", SaveHandler),
    (r"/v2/api/params/current", CurrentHandler),
    (r"/v2/api/params/ticker-check", TickerCheckHandler),
    (r"/v2/api/params/last-saved", LastSavedHandler),
    (r"/v2/api/params/applied", AppliedHandler),
]
