"""
1130-02: 저장으로 종목 바꾸기 — 엔진 경로 시험 (엔진 파일 무변경, 시험만 추가).

화면 서버(v2)가 시험한 종목으로 저장본을 쓰면, 「이 설정으로 동작」은 엔진 apply_params 경로(engine/pullback_apply.py)를 탄다.
그 경로는 종목(ticker)·봉 단위(interval)가 바뀌면 restart 로 분류한다(classify · MARKET_KEYS). 운영에서 종목만 바뀐 적이 없어
(journal 11/10~ 「분할 상태 행 종목」 0줄) 기존 시험 0건이던 것을 모의(TEST)·실계좌 흉내(LIVE) 둘 다 채운다.
- 미보유 → 분할 상태 행 종목·봉 단위 교체 + 재시작 성공(실현 손익 유지)
- 보유(지갑·행) → holding_interval_change 거절, 적용본·행·엔진 무변경
- 정지 뒤 행에 회차가 생김 → 거절 + 이전 설정으로 1회 다시(CRITICAL 없음)
- 재시작 실패 → _rollback: 적용본·사본 바이트 + 행의 종목 되돌림 + 이전 설정 1회 다시 + 운영자 CRITICAL 1건
- 엔진 멈춤 → 재시작 없이 적용본·행만(B2-2)
실계좌는 모드 표식(LIVE)·투자 비율(invest_ratio_pct_live)이 있어야 적용된다(1109) — 이 시험이 그것을 갖춘다.

실행:
    TELEGRAM_BOT_TOKEN= TELEGRAM_CHAT_ID= TELEGRAM_CHAT_ID_OPERATOR= \
        python3 -m unittest tests.regressions.test_r_2026_11_30_ticker_change_engine -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from engine import active_mode as am  # noqa: E402
from engine import pullback_apply as pa  # noqa: E402
from engine import pullback_params as pbp  # noqa: E402
from engine import strategy_switch as ss  # noqa: E402
from services import pullback_state as ps  # noqa: E402
from tests.regressions.test_r_2026_10_28_p3_t5_pullback_engine import CFG, TICKER, USER  # noqa: E402
from tests.regressions.test_r_2026_10_29_p4_t13_apply import T13Case  # noqa: E402

NEW = "KRW-PROM"


class TickerCase(T13Case):
    MODE = "TEST"

    def setUp(self):
        super().setUp()
        if self.MODE == "LIVE":
            # 실계좌: 모드 표식 LIVE + 저장본·적용본에 실계좌 투자 비율(없으면 live_ratio_missing)
            am.write_marker(USER, "LIVE")
            d = dict(CFG, invest_ratio_pct_live=10.0)
            self.write_saved(d)
            pbp.apply_saved(USER, self.sha)
            self.applied_sha = self.sha

    # ---- 도우미 ----
    def save_ticker(self, ticker=NEW, **over):
        d = dict(CFG, ticker=ticker)
        if self.MODE == "LIVE":
            d["invest_ratio_pct_live"] = 10.0
        d.update(over)
        self.write_saved(d)
        return self.sha

    def go(self):
        return self.apply(mode=self.MODE)

    def put(self, **kw):
        d = dict(ticker=TICKER, interval="minute3", entry_count=0, qty=0.0, realized_pnl_krw=1234.0,
                 prev_golden=True, buy_fail_bar_ts="2026-10-29T10:00:00+09:00",
                 last_bar_ts="2026-10-29T10:03:00+09:00")
        d.update(kw)
        self.assertTrue(ps.save(USER, self.MODE, d))

    def prow(self):
        return ps.load(USER, self.MODE)

    def run_engine_for_mode(self):
        eng = self.pb_engine()
        self.mgr.mode = self.MODE          # LIVE 흉내: 엔진 큐는 같고 관리자가 보는 모드만 실계좌
        return eng


class _Common:
    """모의·실계좌 흉내가 같이 쓰는 시험 모음(믹스인 — 아래 두 클래스가 각자 MODE 로 돈다)."""

    def test_flat_ticker_change_restarts_rewrites_row_and_records(self):
        self.run_engine_for_mode()
        self.put()
        new = self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("done", "ok"), r)
        self.assertEqual(r["detail"]["apply"], "restart")
        self.assertEqual([c[0] for c in self.mgr.calls], ["stop", "start"])
        self.assertEqual(self.starts("PULLBACK")[0][2], self.MODE)
        row = self.prow()
        self.assertEqual((row["ticker"], row["interval"]), (NEW, "minute3"))                  # 종목 교체, 봉 단위는 그대로
        self.assertEqual((row["buy_fail_bar_ts"], row["prev_golden"], row["last_bar_ts"]), (None, None, None))
        self.assertEqual(row["realized_pnl_krw"], 1234.0)                                     # 실현 손익 유지
        self.assertEqual((row["entry_count"], row["qty"]), (0, 0.0))
        self.assertEqual(pbp.sha256_of(pbp.applied_path(USER)), new)
        self.assertEqual(self.applied()["ticker"], NEW)
        rows = self.params_rows()
        self.assertEqual(len(rows), 1)
        n = self.note(rows[0])
        self.assertEqual(n["apply"], "restart")
        self.assertEqual(n["changed"]["ticker"], [TICKER, NEW])
        self.assertEqual(self.op_crit(), [])

    def test_row_rewrite_is_logged(self):
        self.run_engine_for_mode()
        self.put()
        self.save_ticker()
        with self.assertLogs("engine.pullback_apply", level="WARNING") as lg:
            self.assertEqual(self.go()["code"], "ok")
        msgs = [x.getMessage() for x in lg.records]
        self.assertTrue(any("분할 상태 행 종목·봉 단위 정리" in m and "KRW-TEST/minute3 → KRW-PROM/minute3" in m
                            for m in msgs), msgs)       # 배포 뒤 첫 관찰에서 찾을 journal 줄

    def test_holding_by_wallet_rejected_nothing_touched(self):
        self.run_engine_for_mode()
        self.put()
        self.wallet = 1.5
        before = self.applied_bytes()
        self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("rejected", "holding_interval_change"))
        self.assertEqual(self.applied_bytes(), before)
        self.assertEqual(self.mgr.calls, [])
        self.assertEqual(self.params_rows(), [])
        self.assertEqual(self.prow()["ticker"], TICKER)

    def test_holding_by_row_rejected_nothing_touched(self):
        self.run_engine_for_mode()
        self.put(entry_count=1, qty=0.5)
        before = self.applied_bytes()
        self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("rejected", "holding_interval_change"))
        self.assertEqual(self.applied_bytes(), before)
        self.assertEqual(self.mgr.calls, [])
        self.assertEqual((self.prow()["ticker"], self.prow()["entry_count"]), (TICKER, 1))

    def test_holding_appears_after_stop_keeps_row_and_restarts_old_once(self):
        self.run_engine_for_mode()
        self.put()
        before = self.applied_bytes()
        self.mgr.on_stop = lambda u, m: self.put(entry_count=1, qty=0.5)
        self.save_ticker()
        with self.assertLogs("engine.pullback_apply", level="WARNING"):
            r = self.go()
        self.assertEqual((r["status"], r["code"]), ("rejected", "holding_interval_change"))
        row = self.prow()
        self.assertEqual((row["ticker"], row["entry_count"]), (TICKER, 1))      # 보유 행은 손대지 않음
        self.assertEqual(self.applied_bytes(), before)
        self.assertEqual(len(self.starts("PULLBACK")), 1)                        # 이전 설정으로 1회
        self.assertEqual(self.params_rows(), [])
        self.assertEqual(self.op_crit(), [])

    def test_restart_failure_rolls_back_to_previous_ticker_and_row(self):
        """새 종목 봉 부족 같은 기동 실패: 적용본·사본 바이트와 행의 종목이 이전 종목으로 돌아오고 이전 설정으로 1회 다시 띄운다."""
        self.run_engine_for_mode()
        self.put()
        before_a = self.applied_bytes()
        before_lg = Path(pbp.last_good_path(USER)).read_bytes()
        self.mgr.fail_next = 1
        self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("error", "apply_failed"), r)
        self.assertEqual(self.applied_bytes(), before_a)
        self.assertEqual(Path(pbp.last_good_path(USER)).read_bytes(), before_lg)
        row = self.prow()
        self.assertEqual((row["ticker"], row["interval"]), (TICKER, "minute3"))        # 이전 종목 복귀
        self.assertEqual((row["prev_golden"], row["buy_fail_bar_ts"] is not None, row["last_bar_ts"] is not None),
                         (1, True, True))
        self.assertEqual(len(self.starts("PULLBACK")), 2)                              # 새 설정 1 + 이전 설정 1
        self.assertEqual(r["detail"]["restarted"], "done/ok")
        self.assertEqual(len(self.op_crit()), 1)                                       # 운영자 CRITICAL 1건
        self.assertEqual(self.params_rows(), [])

    def test_restart_failure_and_old_start_also_fails_is_reported(self):
        self.run_engine_for_mode()
        self.put()
        self.mgr.fail_next = 2
        self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("error", "apply_failed"))
        self.assertEqual(self.applied()["ticker"], TICKER)
        self.assertEqual(self.prow()["ticker"], TICKER)
        self.assertEqual(len(self.op_crit()), 1)

    def test_stopped_engine_writes_applied_and_row_only(self):
        """B2-2: 엔진 멈춤(TEST) — 재시작 없이 적용본·분할 상태 행만. 엔진이 있어야 한다는 가정이 없다."""
        self.put()
        new = self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("done", "ok"), r)
        self.assertEqual((r["detail"]["apply"], r["detail"]["engine"]), ("restart", "stopped"))
        self.assertEqual(self.mgr.calls, [])
        self.assertEqual(pbp.sha256_of(pbp.applied_path(USER)), new)
        self.assertEqual(self.prow()["ticker"], NEW)
        self.assertEqual(len(self.params_rows()), 1)

    def test_stopped_engine_holding_row_rejected_and_restored(self):
        self.put(entry_count=2, qty=1.0)
        before = self.applied_bytes()
        self.save_ticker()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("rejected", "holding_interval_change"))
        self.assertEqual(self.applied_bytes(), before)
        self.assertEqual(self.prow()["ticker"], TICKER)

    def test_stopped_engine_row_error_restores_applied(self):
        self.put()
        before = self.applied_bytes()
        self.save_ticker()
        with mock.patch.object(pa, "rewrite_row_market", side_effect=RuntimeError("locked")):
            r = self.go()
        self.assertEqual((r["status"], r["code"]), ("error", "apply_failed"))
        self.assertEqual(self.applied_bytes(), before)
        self.assertEqual(self.prow()["ticker"], TICKER)

    def test_ticker_and_interval_together_is_one_restart(self):
        self.run_engine_for_mode()
        self.put()
        self.save_ticker(interval="minute5")
        r = self.go()
        self.assertEqual((r["code"], r["detail"]["apply"]), ("ok", "restart"), r)
        row = self.prow()
        self.assertEqual((row["ticker"], row["interval"]), (NEW, "minute5"))
        self.assertEqual([c[0] for c in self.mgr.calls], ["stop", "start"])

    def test_classify_only_market_keys_make_restart(self):
        prev = {k: CFG[k] for k in CFG}
        changed = pa.diff(prev, dict(CFG, ticker=NEW))
        self.assertEqual(sorted(changed), ["ticker"])
        self.assertEqual(pa.classify(changed, prev), "restart")
        self.assertIn("ticker", pa.MARKET_KEYS)


class TestTickerChangeTest(_Common, TickerCase):
    MODE = "TEST"


class TestTickerChangeLive(_Common, TickerCase):
    """실계좌 흉내: 모드 표식 LIVE · 투자 비율 · 관리자 모드 LIVE(엔진 큐는 같은 대역)."""
    MODE = "LIVE"

    def test_live_without_ratio_is_refused_not_a_ticker_problem(self):
        self.write_saved(dict(CFG, ticker=NEW))                 # 투자 비율 없는 저장본
        before = self.applied_bytes()
        r = self.go()
        self.assertEqual((r["status"], r["code"]), ("rejected", "live_ratio_missing"))
        self.assertEqual(self.applied_bytes(), before)


if __name__ == "__main__":
    unittest.main()
