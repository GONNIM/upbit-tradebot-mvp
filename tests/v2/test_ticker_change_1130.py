"""1130-01·02: 백테스터 저장으로 엔진 종목 바꾸기 — 화면 서버(v2) 시험. 임시 폴더·가짜 DB 만 쓴다(바깥 연결 없음).

계획 4판 4절: B1(범위·keepTicker) · B2 표 4행(각각 409·파일·이력 무변경) · 먼지 경계 · 오래됨 기준(실계좌 엔진 돎 + 모든 행 최솟값 3분) ·
B2-1 적용 요청 · B2-2 TEST 엔진 멈춤 · B6·B7·B8 · 정적 검사(v2 에 업비트 키·pyupbit 없음).
"""
import json
import re
import sqlite3
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from tests.v2.test_api_read import create_pb_schema
from tests.v2.test_api_write import VALID, WriteBase
from v2 import db, params_schema, ticker_change

ROOT = Path(__file__).resolve().parents[2]
CHECK_URL = "/v2/api/params/ticker-check"
LAST_URL = "/v2/api/params/last-saved"
CONTROL_URL = "/v2/api/control"
UP = dict(VALID, symbol="KRW-PROM")        # 업비트 출처로 시험한 값(종목 KRW-PROM · 3분봉)


def kst_iso(delta_sec=0.0):
    return (datetime.now(db.KST) - timedelta(seconds=delta_sec)).isoformat()


def naive_localtime(delta_sec=0.0):
    return (datetime.now(db.KST) - timedelta(seconds=delta_sec)).strftime("%Y-%m-%d %H:%M:%S")


class TickerBase(WriteBase):
    """지금 전략 PULLBACK · 적용본·저장본 종목 KRW-JTO · 3분봉. 모의(TEST) 입장이 기본."""

    def setUp(self):
        super().setUp()
        create_pb_schema(self.conn)
        (self.root / ("%s_active_strategy.txt" % self.USER)).write_text("PULLBACK\n", encoding="utf-8")
        self.applied = params_schema.to_engine_file(params_schema.validate_params(UP, "upbit"), "KRW-JTO")
        db.applied_params_path(self.USER).write_text(json.dumps(self.applied), encoding="utf-8")
        self.pb.write_text(json.dumps(self.applied, indent=2) + "\n", encoding="utf-8")

    # ---- 픽스처 ----
    def pos(self, ticker, coin=0.0, locked=0.0, at=None):
        self.conn.execute(
            "INSERT OR REPLACE INTO account_positions(user_id,ticker,virtual_coin,virtual_coin_locked,updated_at) "
            "VALUES (?,?,?,?,?)", (self.USER, ticker, coin, locked, at or kst_iso()))
        self.conn.commit()

    def state(self, mode="TEST", entry=0, qty=0.0, pending=0):
        self.conn.execute(
            "INSERT OR REPLACE INTO pullback_state(user_id,mode,ticker,interval,entry_count,qty,pending_fill,updated_at) "
            "VALUES (?,?,?,?,?,?,?,?)", (self.USER, mode, "KRW-JTO", "minute3", entry, qty, pending, kst_iso()))
        self.conn.commit()

    def alive(self, running=True, at=None):
        body = {"pid": 1, "at": at or kst_iso(), "running": {self.USER: running}, "gen": {}}
        (self.data / ".engine_alive.json").write_text(json.dumps(body), encoding="utf-8")

    def last_mode(self, mode):
        self.conn.execute("INSERT OR REPLACE INTO engine_status(user_id,is_running,last_mode) VALUES (?,1,?)",
                          (self.USER, mode))
        self.conn.commit()

    def live_ready(self):
        """실계좌 엔진이 돌고 지갑 사본이 신선한 상태(JTO·PROM 둘 다 보유 0)."""
        self.alive()
        self.last_mode("LIVE")
        self.pos("KRW-JTO")
        self.pos("KRW-PROM")

    def save(self, body=None, mode="TEST", **extra):
        b = {"params": UP, "source": "upbit"}
        b.update(body or {})
        b.update(extra)
        return self.post_json(b, mode=mode)

    def saved_file(self):
        return json.loads(self.pb.read_text(encoding="utf-8"))

    def assert_blocked(self, r, code, before):
        self.assertEqual(r.code, 409, r.body)
        self.assertEqual(self.body(r)["error"], code)
        self.assertEqual(self.snap(), before)        # 파일 무변경
        self.assertEqual(self.hist_rows(), [])       # 이력 무변경


# ================================================================ B1 범위
class TestScope(TickerBase):
    def test_pullback_upbit_saves_tested_ticker(self):
        r = self.save()
        self.assertEqual(r.code, 200, r.body)
        b = self.body(r)
        self.assertEqual((b["ticker"], b["engine_ticker"], b["ticker_changed"]), ("KRW-PROM", "KRW-JTO", True))
        self.assertEqual(self.saved_file()["ticker"], "KRW-PROM")
        rows = self.hist_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(json.loads(rows[0]["params_json"])["symbol"], "KRW-PROM")
        self.assertEqual(rows[0]["note"], "source=upbit")      # B7: 메모 모양은 그대로

    def test_keep_ticker_saves_engine_ticker(self):
        r = self.save(keepTicker=True)
        self.assertEqual(r.code, 200, r.body)
        b = self.body(r)
        self.assertEqual((b["ticker"], b["ticker_changed"]), ("KRW-JTO", False))
        self.assertEqual(self.saved_file()["ticker"], "KRW-JTO")
        self.assertEqual(json.loads(self.hist_rows()[0]["params_json"])["symbol"], "KRW-PROM")   # 이력은 시험한 종목
        self.assertEqual(self.hist_rows()[0]["note"], "source=upbit")

    def test_keep_ticker_must_be_true_literal(self):
        for v in ("true", 1, "yes", None, False):
            r = self.save(keepTicker=v)
            self.assertEqual(r.code, 200, (v, r.body))
            self.assertEqual(self.body(r)["ticker"], "KRW-PROM", v)

    def test_ema_active_keeps_engine_ticker(self):
        self.set_strategy("EMA", "KRW-ZRO", "minute3")
        r = self.save()
        self.assertEqual(r.code, 200, r.body)
        self.assertEqual(self.body(r)["ticker"], "KRW-ZRO")
        self.assertEqual(self.saved_file()["ticker"], "KRW-ZRO")

    def test_binance_source_keeps_engine_ticker(self):
        r = self.save({"params": VALID, "source": "binance"})
        self.assertEqual(r.code, 200, r.body)
        self.assertEqual(self.body(r)["ticker"], "KRW-JTO")
        self.assertEqual(self.saved_file()["ticker"], "KRW-JTO")

    def test_same_ticker_while_holding_still_allowed(self):
        self.pos("KRW-JTO", coin=3461.0, locked=0.0)
        self.state(entry=2, qty=3461.0)
        r = self.save({"params": dict(UP, symbol="KRW-JTO")})
        self.assertEqual(r.code, 200, r.body)
        self.assertFalse(self.body(r)["ticker_changed"])

    def test_applied_missing_is_engine_ticker_unknown(self):
        db.applied_params_path(self.USER).unlink()
        before = self.snap()
        r = self.save()
        self.assertEqual(r.code, 409)
        self.assertEqual(self.body(r), {"error": "engine_ticker_unknown"})
        self.assertEqual(self.snap(), before)


# ================================================================ B2 표 4행
class TestChecks(TickerBase):
    def test_old_ticker_held_wallet_active(self):
        self.pos("KRW-JTO", coin=1.5)
        before = self.snap()
        r = self.save()
        self.assert_blocked(r, "holding_ticker_change", before)
        b = self.body(r)
        self.assertEqual((b["ticker"], b["target"]), ("KRW-JTO", "KRW-PROM"))
        self.assertAlmostEqual(b["qty"], 1.5)

    def test_old_ticker_held_locked_only(self):
        self.pos("KRW-JTO", coin=0.0, locked=3461.02980132)       # 11/30 실제 상태(주문 묶임)
        before = self.snap()
        r = self.save()
        self.assert_blocked(r, "holding_ticker_change", before)
        self.assertAlmostEqual(self.body(r)["qty"], 3461.02980132)

    def test_old_ticker_held_pullback_state(self):
        for kw in ({"entry": 1}, {"qty": 0.5}, {"pending": 1}, {"pending": -1}):
            self.conn.execute("DELETE FROM pullback_state")
            self.state(**kw)
            before = self.snap()
            r = self.save()
            self.assert_blocked(r, "holding_ticker_change", before)

    def test_pullback_state_of_other_mode_ignored(self):
        self.state(mode="LIVE", entry=2, qty=5.0)               # 입장 모드는 TEST
        r = self.save(mode="TEST")
        self.assertEqual(r.code, 200, r.body)

    def test_target_ticker_held(self):
        self.pos("KRW-PROM", coin=0.0, locked=2.0)
        before = self.snap()
        r = self.save()
        self.assert_blocked(r, "target_ticker_held", before)
        b = self.body(r)
        self.assertEqual((b["ticker"], b["target"]), ("KRW-JTO", "KRW-PROM"))
        self.assertAlmostEqual(b["qty"], 2.0)

    def test_dust_boundary(self):
        self.pos("KRW-JTO", coin=0.0000009)            # 1e-6 미만 → 통과
        r = self.save()
        self.assertEqual(r.code, 200, r.body)
        self.pos("KRW-JTO", coin=0.000001)             # 1e-6 → 막음
        before = self.snap()
        n = len(self.hist_rows())
        r = self.save()
        self.assertEqual(r.code, 409)
        self.assertEqual(self.body(r)["error"], "holding_ticker_change")
        self.assertEqual(self.snap(), before)
        self.assertEqual(len(self.hist_rows()), n)
        self.assertEqual(ticker_change.FLAT_EPS, 1e-6)

    def test_flat_eps_equals_engine(self):
        src = (ROOT / "engine" / "strategy_switch.py").read_text(encoding="utf-8")
        self.assertRegex(src, r"(?m)^FLAT_EPS = 1e-6\b")

    def test_read_failure_fails_closed(self):
        self.conn.execute("DROP TABLE account_positions")
        self.conn.commit()
        before = self.snap()
        r = self.save()
        self.assert_blocked(r, "wallet_cache_stale", before)

    def test_pullback_state_table_missing_fails_closed(self):
        self.conn.execute("DROP TABLE pullback_state")
        self.conn.commit()
        before = self.snap()
        r = self.save()
        self.assert_blocked(r, "wallet_cache_stale", before)

    def test_test_mode_has_no_staleness_check(self):
        # 엔진 생존 파일 없음 · 지갑 행 0 이어도 모의(TEST)는 통과
        r = self.save(mode="TEST")
        self.assertEqual(r.code, 200, r.body)

    def test_test_mode_engine_stopped_changes_ticker(self):
        """B2-2: TEST 엔진 멈춤 — 엔진 적용 경로가 재시작 없이 적용본·행만 쓴다. 화면 서버는 막지 않는다."""
        self.alive(running=False)
        r = self.save(mode="TEST")
        self.assertEqual(r.code, 200, r.body)
        self.assertEqual(self.saved_file()["ticker"], "KRW-PROM")


# ================================================================ B2 오래됨(실계좌)
class TestLiveStaleness(TickerBase):
    def blocked(self, reason=None):
        before = self.snap()
        r = self.save(mode="LIVE")
        self.assert_blocked(r, "wallet_cache_stale", before)
        if reason:
            self.assertEqual(self.body(r).get("reason"), reason)

    def test_live_ready_passes(self):
        self.live_ready()
        r = self.save(mode="LIVE")
        self.assertEqual(r.code, 200, r.body)
        self.assertEqual(self.saved_file()["ticker"], "KRW-PROM")

    def test_engine_stopped_blocks(self):
        self.live_ready()
        self.alive(running=False)
        self.blocked("engine_not_live")

    def test_engine_alive_file_missing_blocks(self):
        self.live_ready()
        (self.data / ".engine_alive.json").unlink()
        self.blocked("engine_not_live")

    def test_engine_alive_file_old_blocks(self):
        self.live_ready()
        self.alive(at=kst_iso(60))                       # 15초 기준보다 오래됨
        self.blocked("engine_not_live")

    def test_test_engine_running_with_live_entry_blocks(self):
        """모의 엔진 돎 + 실계좌 입장 → 막음(생존 파일은 모드를 구분하지 않아 engine_status.last_mode 로 구분)."""
        self.live_ready()
        self.last_mode("TEST")
        self.blocked("engine_not_live")

    def test_last_mode_missing_blocks(self):
        self.live_ready()
        self.conn.execute("DELETE FROM engine_status")
        self.conn.commit()
        self.blocked("engine_not_live")

    def test_only_one_row_fresh_blocks(self):
        self.live_ready()
        self.pos("KRW-ETH", at=kst_iso(900))             # 한 행만 낡음 — 한 행만 새로워도 소용없다
        self.blocked("wallet_old")

    def test_all_fresh_many_rows_pass(self):
        self.live_ready()
        for i, t in enumerate(("KRW-ETH", "KRW-XRP", "KRW-ADA")):
            self.pos(t, at=kst_iso(10 + i))
        r = self.save(mode="LIVE")
        self.assertEqual(r.code, 200, r.body)

    def test_zero_rows_blocks(self):
        self.alive()
        self.last_mode("LIVE")
        self.blocked("wallet_old")

    def test_unreadable_time_blocks(self):
        self.live_ready()
        for bad in ("", "어제", None, "2026-13-45T99:00:00"):
            self.pos("KRW-ETH", at=kst_iso())
            self.conn.execute("UPDATE account_positions SET updated_at=? WHERE ticker='KRW-ETH'", (bad,))
            self.conn.commit()
            self.blocked("wallet_old")

    def test_two_time_shapes_read(self):
        """KST ISO(+09:00) 와 시간대 없는 DATETIME(KST 로 봄) 두 모양을 모두 읽는다."""
        self.live_ready()
        self.pos("KRW-ETH", at=naive_localtime(20))
        self.pos("KRW-XRP", at=kst_iso(20))
        r = self.save(mode="LIVE")
        self.assertEqual(r.code, 200, r.body)

    def test_boundary_179_and_181_seconds(self):
        self.live_ready()
        now = datetime.now(db.KST)
        self.conn.execute("DELETE FROM account_positions")
        self.pos("KRW-JTO", at=(now - timedelta(seconds=179)).isoformat())      # 2분59초
        self.assertIsNone(ticker_change.check_change(self.USER, "LIVE", "KRW-JTO", "KRW-PROM", now))
        self.pos("KRW-JTO", at=(now - timedelta(seconds=181)).isoformat())      # 3분1초
        r = ticker_change.check_change(self.USER, "LIVE", "KRW-JTO", "KRW-PROM", now)
        self.assertEqual((r["error"], r["reason"]), ("wallet_cache_stale", "wallet_old"))

    def test_metadata_only_rows_do_not_count(self):
        """accounts.updated_at 과 한 행만 쓰는 쓰기(주문 마무리 등)는 신선함으로 치지 않는다."""
        self.live_ready()
        self.conn.execute("INSERT OR REPLACE INTO accounts(user_id,virtual_krw,updated_at) VALUES (?,1000,?)",
                          (self.USER, kst_iso()))
        self.pos("KRW-ETH", at=kst_iso(900))
        self.conn.commit()
        self.blocked("wallet_old")

    def test_sync_skipped_rows_excluded_from_minimum(self):
        """동기화 2단계가 건너뛰는 행(KRW- 로 시작하지 않음 · '-' 2조각이 아님)은 낡아도 최솟값에서 뺀다."""
        self.live_ready()
        for t in ("BTC-ETH", "USDT", "KRW-A-B", ""):
            self.pos(t, at=kst_iso(9000))
        r = self.save(mode="LIVE")
        self.assertEqual(r.code, 200, r.body)

    def test_sync_skip_rule_matches_services_db(self):
        for t, want in (("KRW-JTO", False), ("BTC-ETH", True), ("USDT", True), ("KRW-A-B", True), ("", True),
                        (None, True), ("krw-jto", True), ("KRW-", False)):
            self.assertIs(ticker_change.sync_skips(t), want, t)
        src = (ROOT / "services" / "db.py").read_text(encoding="utf-8")
        i = src.index("# 2. DB에는 있지만 실제로는 없는 코인")
        seg = src[i:i + 1400]
        self.assertIn('if not ticker or not ticker.startswith("KRW-"):', seg)
        self.assertIn("parts = ticker.split(\"-\")", seg)
        self.assertIn("if len(parts) != 2:", seg)

    def test_live_holdings_still_checked_before_staleness(self):
        self.live_ready()
        self.pos("KRW-PROM", coin=1.0)
        before = self.snap()
        r = self.save(mode="LIVE")
        self.assert_blocked(r, "target_ticker_held", before)


# ================================================================ 미리 읽기 + B2-1 적용 요청
class TestPreviewAndApply(TickerBase):
    def get_check(self, symbol="KRW-PROM", source="upbit", mode="TEST"):
        r = self.fetch("%s?symbol=%s&source=%s" % (CHECK_URL, symbol, source), headers=self.cookie(mode=mode))
        return r.code, json.loads(r.body.decode())

    def test_preview_same_changes_blocked_out_of_scope(self):
        code, b = self.get_check("KRW-JTO")
        self.assertEqual(code, 200)
        self.assertEqual((b["in_scope"], b["changes"], b["ok"], b["engine_ticker"], b["engine_interval"]),
                         (True, False, True, "KRW-JTO", "minute3"))
        code, b = self.get_check("krw-prom")
        self.assertEqual((b["changes"], b["ok"], b["target"], b["block"]), (True, True, "KRW-PROM", None))
        self.pos("KRW-JTO", locked=7.0)
        code, b = self.get_check()
        self.assertEqual((b["changes"], b["ok"], b["block"]["error"]), (True, False, "holding_ticker_change"))
        code, b = self.get_check(source="binance")
        self.assertEqual((b["in_scope"], b["changes"], b["ok"]), (False, False, True))
        code, b = self.get_check("JTOUSDT")
        self.assertEqual((b["target"], b["changes"]), (None, False))

    def test_preview_ema_out_of_scope(self):
        self.set_strategy("EMA", "KRW-ZRO", "minute3")
        code, b = self.get_check()
        self.assertEqual((b["in_scope"], b["changes"], b["engine_ticker"]), (False, False, "KRW-ZRO"))

    def test_preview_needs_session(self):
        r = self.fetch(CHECK_URL + "?symbol=KRW-PROM&source=upbit", headers={})
        self.assertEqual(r.code, 401)

    def test_preview_matches_save_verdict(self):
        self.pos("KRW-PROM", coin=2.0)
        code, b = self.get_check()
        r = self.save()
        self.assertEqual(self.body(r)["error"], b["block"]["error"])

    def apply(self, mode="TEST"):
        db.insert_history(self.USER, json.dumps(UP), "source=upbit")
        return self.fetch(CONTROL_URL, method="POST", headers=self.headers(mode=mode),
                          body=json.dumps({"kind": "apply_params", "payload": {"saved_sha256": "0" * 64}}))

    def requests_written(self):
        d = self.data / "v2_control" / self.USER
        return sorted(p.name for p in d.glob("req-*.json")) if d.exists() else []

    def test_apply_with_saved_ticker_differs_and_target_held_409(self):
        d = dict(self.applied, ticker="KRW-PROM")
        self.pb.write_text(json.dumps(d), encoding="utf-8")            # 「저장만 하기」 로 저장본만 PROM
        self.pos("KRW-PROM", coin=3.0)
        r = self.apply()
        self.assertEqual(r.code, 409, r.body)
        self.assertEqual(self.body(r)["error"], "target_ticker_held")
        self.assertEqual(self.requests_written(), [])                  # 요청 파일을 쓰지 않았다

    def test_apply_with_saved_ticker_differs_old_held_409(self):
        self.pb.write_text(json.dumps(dict(self.applied, ticker="KRW-PROM")), encoding="utf-8")
        self.pos("KRW-JTO", locked=1.0)
        r = self.apply()
        self.assertEqual((r.code, self.body(r)["error"]), (409, "holding_ticker_change"))
        self.assertEqual(self.requests_written(), [])

    def test_apply_live_stale_409(self):
        self.pb.write_text(json.dumps(dict(self.applied, ticker="KRW-PROM")), encoding="utf-8")
        self.pos("KRW-JTO")
        r = self.apply(mode="LIVE")                                    # 엔진 생존 파일 없음
        self.assertEqual((r.code, self.body(r)["error"]), (409, "wallet_cache_stale"))

    def test_apply_ok_when_clear(self):
        self.pb.write_text(json.dumps(dict(self.applied, ticker="KRW-PROM")), encoding="utf-8")
        r = self.apply()
        self.assertEqual(r.code, 202, r.body)
        self.assertEqual(len(self.requests_written()), 1)

    def test_apply_saved_ticker_unreadable_409(self):
        # verifier 권고 2: 저장본 종목을 못 읽으면 통과시키지 않는다(fail closed)
        self.pb.write_text(json.dumps({k: v for k, v in self.applied.items() if k != "ticker"}), encoding="utf-8")
        r = self.apply()
        self.assertEqual((r.code, self.body(r)["error"]), (409, "ticker_unknown"))
        self.assertEqual(self.requests_written(), [])

    def test_apply_same_ticker_not_checked(self):
        self.pos("KRW-JTO", coin=5.0)                                  # 보유 중이어도 종목이 같으면 지금처럼 요청이 나간다
        r = self.apply()
        self.assertEqual(r.code, 202, r.body)


# ================================================================ B6 · B7 · B8
class TestLastSavedTicker(TickerBase):
    def add_hist(self, params, note="source=upbit"):
        conn = db.open_v2hist(self.USER)
        try:
            conn.execute("INSERT INTO v2_settings_history(user_id,saved_at,source_page,strategy_type,params_json,note) "
                         "VALUES (?,?,?,?,?,?)", (self.USER, "2026-11-30T09:00:00+09:00", "v2_backtester", "PULLBACK",
                                                  json.dumps(params), note))
            conn.commit()
        finally:
            conn.close()

    def get(self):
        r = self.fetch(LAST_URL, headers=self.cookie())
        return json.loads(r.body.decode())

    def test_saved_ticker_differs_from_applied_is_different(self):
        self.add_hist(UP)
        self.pb.write_text(json.dumps(dict(self.applied, ticker="KRW-PROM")), encoding="utf-8")
        b = self.get()
        self.assertIs(b["differs_from_applied"], True)
        self.assertEqual((b["saved_ticker"], b["tested_ticker"]), ("KRW-PROM", "KRW-PROM"))

    def test_keep_ticker_save_is_same(self):
        """keepTicker 저장: 이력 symbol 은 PROM 이어도 저장본은 JTO → 적용본 JTO 와 같음(이력 symbol 로 비교하지 않는다)."""
        r = self.save(keepTicker=True)
        self.assertEqual(r.code, 200, r.body)
        b = self.get()
        self.assertIs(b["differs_from_applied"], False)
        self.assertEqual((b["saved_ticker"], b["tested_ticker"]), ("KRW-JTO", "KRW-PROM"))   # B8 재료

    def test_binance_history_ticker_not_compared(self):
        self.add_hist(VALID, note="source=binance")
        self.pb.write_text(json.dumps(dict(self.applied, ticker="KRW-PROM")), encoding="utf-8")
        b = self.get()
        self.assertIs(b["differs_from_applied"], False)
        self.assertIsNone(b["saved_ticker"])

    def test_note_shape_unchanged_for_engine_reader(self):
        """B7: 메모는 「source=upbit」 그대로(엔진 engine/pullback_apply·v2/db 가 「source=」 뒤 전체를 출처로 읽는다)."""
        self.save()
        self.assertEqual(db.last_history(self.USER)[1], "upbit")


# ================================================================ 정적 검사
class TestStatic(unittest.TestCase):
    def test_v2_has_no_upbit_client_or_keys(self):
        for p in sorted((ROOT / "v2").glob("*.py")):
            src = p.read_text(encoding="utf-8")
            code = "\n".join(re.sub(r"#.*", "", ln) for ln in src.splitlines())
            for bad in ("pyupbit", "UPBIT_ACCESS", "UPBIT_SECRET", "import config", "from config"):
                self.assertNotIn(bad, code, (p.name, bad))

    def test_ticker_change_only_reads_live_db(self):
        src = (ROOT / "v2" / "ticker_change.py").read_text(encoding="utf-8")
        for bad in ("INSERT", "UPDATE", "DELETE", "sqlite3.connect", "requests", "urllib", "socket"):
            self.assertNotIn(bad, src, bad)
        for const in ("SQL_POSITION_QTY", "SQL_POSITION_STAMPS", "SQL_PULLBACK_HELD", "SQL_LAST_MODE"):
            sql = getattr(ticker_change, const)
            self.assertTrue(sql.startswith("SELECT"), const)
            self.assertRegex(sql, r"\bLIMIT \d+$", const)
            self.assertIn("user_id=?", sql, const)


if __name__ == "__main__":
    unittest.main()
