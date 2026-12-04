"""
✅ 1204-01 회귀: 주문 조회·취소를 주소(query string) 방식으로 + 늦은 확정 감사 시각 (2026-12-04)

원 결함 (계획 docs/plans/2026-12-04-order-lookup-fix/plan.md):
- 12/01 부터 업비트가 GET + body 를 403(HTML)으로 막음 → pyupbit get_order None → OrderReconciler 확정 못 함.
- 늦게 확정되면 감사 행 시각이 확정 처리 시각(now)이라, 옛 매수가 「가장 최근 매수」로 읽힘.

시험 (계획 3절):
- T1 감싸개 요청 모양·실패 처리·로그   - T2 다른 메서드 넘김     - T3 늦은 확정 감사 시각
- T4 옛 매수 체결 콜백 무시            - T5 싱글턴이 감싸개 씀   - T6 옛 주문 확정 때 알림 0회
- T7 확정 뒤 has_pending_bot_limit_buy 거짓                    - T8 688→685 확정 뒤 열린 매수 없음

바깥 연결 없음(requests 는 mock). 실행:
    python3 -m unittest tests.regressions.test_r_2026_12_04_order_lookup -v
"""
from __future__ import annotations

import hashlib
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import urlsplit, unquote

from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import jwt  # noqa: E402
import requests  # noqa: E402

KST = ZoneInfo("Asia/Seoul")
U = "test_r_2026_12_04_order_lookup"
T = "KRW-JTO"
FAKE_ACCESS = "ACCESSKEY-1204-should-not-leak"
FAKE_SECRET = "SECRETKEY-1204-should-not-leak-xxxxxxxxxxxxxxxx"
ORDER_UUID = "9f1c2b7e-1204-4e2a-9c1d-000000000685"


def _resp(status, json_body=None, text="", json_raises=False):
    r = MagicMock()
    r.status_code = status
    r.text = text
    if json_raises or json_body is None:
        r.json.side_effect = ValueError("not json")
    else:
        r.json.return_value = json_body
    return r


# ============================================================ T1 · T2 감싸개
class TestT1QueryClient(unittest.TestCase):
    def setUp(self):
        import config
        self._p = [patch.object(config, "ACCESS", FAKE_ACCESS), patch.object(config, "SECRET", FAKE_SECRET)]
        for p in self._p:
            p.start()
        from services import upbit_query_client as qc
        self.qc = qc
        self.inner = MagicMock()
        self.q = qc.QueryUpbit(self.inner)

    def tearDown(self):
        for p in self._p:
            p.stop()

    def _call(self, method_name, resp=None, side_effect=None):
        with patch.object(self.qc._requests, "request", return_value=resp, side_effect=side_effect) as rq, \
                self.assertLogs("services.upbit_query_client", level="DEBUG") as cm:
            # assertLogs 는 로그가 0줄이면 실패 → 성공 경로는 _call_ok 로
            out = getattr(self.q, method_name)(ORDER_UUID)
        return out, rq, cm

    def _call_ok(self, method_name, resp):
        with patch.object(self.qc._requests, "request", return_value=resp) as rq:
            with self.assertNoLogs("services.upbit_query_client", level="WARNING"):
                out = getattr(self.q, method_name)(ORDER_UUID)
        return out, rq

    def _assert_no_secret(self, cm, extra=()):
        joined = "\n".join(r.getMessage() for r in cm.records)
        for bad in (FAKE_ACCESS, FAKE_SECRET, "Bearer", "eyJ", *extra):
            self.assertNotIn(bad, joined)

    def test_get_order_sends_query_string_no_body(self):
        body = {"uuid": ORDER_UUID, "state": "cancel", "trades": [{"created_at": "2026-12-01T09:24:11+09:00"}]}
        out, rq = self._call_ok("get_order", _resp(200, body))
        self.assertEqual(out, body)
        args, kwargs = rq.call_args
        self.assertEqual(args[0], "GET")
        self.assertEqual(args[1], "https://api.upbit.com/v1/order")
        self.assertEqual(kwargs["params"], {"uuid": ORDER_UUID})
        self.assertNotIn("data", kwargs)
        self.assertNotIn("json", kwargs)
        self.assertEqual(kwargs["timeout"], 10)

    def test_query_hash_matches_sent_query_string(self):
        _, rq = self._call_ok("get_order", _resp(200, {"uuid": ORDER_UUID, "state": "done"}))
        args, kwargs = rq.call_args
        # requests 가 실제로 만들 주소의 query 부분
        prepared = requests.Request(args[0], args[1], params=kwargs["params"]).prepare()
        sent_query = unquote(urlsplit(prepared.url).query)
        token = kwargs["headers"]["Authorization"].split(" ", 1)[1]
        claims = jwt.decode(token, FAKE_SECRET, algorithms=["HS256"])
        self.assertEqual(claims["access_key"], FAKE_ACCESS)
        self.assertEqual(claims["query_hash_alg"], "SHA512")
        self.assertEqual(claims["query_hash"], hashlib.sha512(sent_query.encode("utf-8")).hexdigest())
        self.assertEqual(sent_query, f"uuid={ORDER_UUID}")

    def test_403_html_returns_none_one_warning(self):
        html = "<html><body>403 ERROR The request could not be satisfied. CloudFront</body></html>"
        out, _, cm = self._call("get_order", _resp(403, text=html, json_raises=True))
        self.assertIsNone(out)
        warns = [r for r in cm.records if r.levelname == "WARNING"]
        self.assertEqual(len(warns), 1)
        self.assertIn("status=403", warns[0].getMessage())
        self._assert_no_secret(cm, extra=("CloudFront", "<html"))

    def test_json_error_returns_none_with_error_name(self):
        out, _, cm = self._call("get_order", _resp(404, {"error": {"name": "order_not_found",
                                                                    "message": "주문을 찾지 못했습니다."}}))
        self.assertIsNone(out)
        self.assertEqual(len(cm.records), 1)
        msg = cm.records[0].getMessage()
        self.assertEqual(cm.records[0].levelname, "WARNING")
        self.assertIn("status=404", msg)
        self.assertIn("error=order_not_found", msg)
        self._assert_no_secret(cm, extra=("주문을 찾지 못했습니다",))

    def test_200_with_error_body_returns_none(self):
        out, _, cm = self._call("get_order", _resp(200, {"error": {"name": "x"}}))
        self.assertIsNone(out)
        self.assertEqual(len(cm.records), 1)

    def test_timeout_returns_none_within_bound(self):
        t0 = time.monotonic()
        out, rq, cm = self._call("get_order", side_effect=requests.exceptions.Timeout("read timed out"))
        self.assertIsNone(out)
        self.assertLess(time.monotonic() - t0, 10)
        self.assertLessEqual(rq.call_args.kwargs["timeout"], 10)
        self.assertEqual(len(cm.records), 1)
        self.assertIn("Timeout", cm.records[0].getMessage())
        self._assert_no_secret(cm)

    def test_network_exception_returns_none(self):
        out, _, cm = self._call("get_order", side_effect=requests.exceptions.ConnectionError("boom"))
        self.assertIsNone(out)
        self.assertEqual(len(cm.records), 1)
        self.assertEqual(cm.records[0].levelname, "WARNING")
        self._assert_no_secret(cm)

    def test_cancel_order_same_rules(self):
        body = {"uuid": ORDER_UUID, "state": "wait"}
        out, rq = self._call_ok("cancel_order", _resp(200, body))
        self.assertEqual(out, body)
        args, kwargs = rq.call_args
        self.assertEqual(args[0], "DELETE")
        self.assertEqual(kwargs["params"], {"uuid": ORDER_UUID})
        self.assertNotIn("data", kwargs)
        self.assertEqual(kwargs["timeout"], 10)
        for resp, se in ((_resp(403, text="<html>x</html>", json_raises=True), None),
                         (_resp(400, {"error": {"name": "order_not_found"}}), None),
                         (None, requests.exceptions.Timeout("t")),
                         (None, OSError("net"))):
            out, _, cm = self._call("cancel_order", resp=resp, side_effect=se)
            self.assertIsNone(out)
            self.assertEqual(len(cm.records), 1)
            self.assertIn("cancel_order", cm.records[0].getMessage())
            self._assert_no_secret(cm)

    def test_wrapper_does_not_call_inner_get_order(self):
        self._call_ok("get_order", _resp(200, {"uuid": ORDER_UUID}))
        self.inner.get_order.assert_not_called()


class TestT2Delegation(unittest.TestCase):
    def test_other_attrs_go_to_inner(self):
        from services.upbit_query_client import QueryUpbit
        inner = MagicMock()
        inner.get_balances.return_value = [{"currency": "KRW", "balance": "1"}]
        inner.access = "x"
        q = QueryUpbit(inner)
        self.assertEqual(q.get_balances(), [{"currency": "KRW", "balance": "1"}])
        inner.get_balances.assert_called_once_with()
        q.get_balance("KRW-JTO")
        inner.get_balance.assert_called_once_with("KRW-JTO")
        self.assertEqual(q.access, "x")

    def test_missing_attr_raises_attribute_error(self):
        from services.upbit_query_client import QueryUpbit

        class _Inner:
            pass
        with self.assertRaises(AttributeError):
            QueryUpbit(_Inner()).no_such_method  # noqa: B018


# ============================================================ T3 늦은 확정 감사 시각
class TestT3LateFinalizeTimestamp(unittest.TestCase):
    def _fin(self, executed_at):
        from engine.order_reconciler import OrderReconciler
        upbit = MagicMock()
        upbit.get_balances.return_value = []
        r = OrderReconciler(upbit)
        r._pending["u1"] = {"user_id": U, "ticker": T, "side": "BUY", "meta": {"reason": "PULLBACK"}}
        with patch("engine.order_reconciler.update_order_completed"), \
                patch("engine.order_reconciler.update_account_from_balances"), \
                patch("engine.order_reconciler.update_position_from_balances"), \
                patch.object(OrderReconciler, "_order_strategy_type", return_value="EMA"), \
                patch("engine.order_reconciler.insert_trade_audit") as ins:
            r._finalize_order("u1", U, T, "BUY", 10.0, 700.0, 0.1, "FILLED", executed_at=executed_at)
        self.assertEqual(ins.call_count, 1)
        return ins.call_args.kwargs["timestamp"]

    def test_5min_ago_uses_executed_at(self):
        ex = (datetime.now(KST) - timedelta(minutes=5)).isoformat()
        self.assertEqual(self._fin(ex), ex)

    def test_2s_ago_keeps_none(self):
        ex = (datetime.now(KST) - timedelta(seconds=2)).isoformat()
        self.assertIsNone(self._fin(ex))

    def test_none_or_bad_keeps_none(self):
        self.assertIsNone(self._fin(None))
        self.assertIsNone(self._fin("not-a-time"))

    def test_naive_treated_as_kst(self):
        ex = (datetime.now(KST) - timedelta(days=3)).replace(tzinfo=None).isoformat()
        self.assertEqual(self._fin(ex), ex)


# ============================================================ T4 옛 매수 체결 콜백
class TestT4LateBuyCallbackIgnored(unittest.TestCase):
    def _eng(self, strategy, pending_split=None, pending_buy=None):
        from core.strategy_engine import StrategyEngine
        e = StrategyEngine.__new__(StrategyEngine)
        e.strategy_type = strategy
        e._execution_lock = threading.Lock()
        e._pending_split = pending_split
        e._pending_buy_uuid = pending_buy
        e.position = MagicMock()
        e.bar_count = 100
        return e

    def _fire(self, e, state):
        e._on_limit_fill(uuid="old-685", executed_price=700.0, executed_qty=10.0,
                         executed_ts=datetime(2026, 12, 1, 9, 24, 11, tzinfo=KST), state=state)

    def test_pullback_no_pending_split(self):
        for st in ("CANCELED", "FILLED"):
            e = self._eng("PULLBACK")
            self._fire(e, st)
            e.position.apply_split_entry.assert_not_called()
            e.position.apply_entry.assert_not_called()
            self.assertIsNone(e._pending_split)

    def test_pullback_other_uuid(self):
        sp = {"uuid": "new-999", "base_qty": 0.0, "base_cost": 0.0, "bar": 5}
        for st in ("CANCELED", "FILLED"):
            e = self._eng("PULLBACK", pending_split=dict(sp))
            self._fire(e, st)
            e.position.apply_split_entry.assert_not_called()
            e.position.apply_entry.assert_not_called()
            self.assertEqual(e._pending_split, sp)

    def test_ema_other_pending_uuid(self):
        for pb in (None, "new-999"):
            e = self._eng("EMA", pending_buy=pb)
            self._fire(e, "FILLED")
            e.position.apply_entry.assert_not_called()
            self.assertEqual(e._pending_buy_uuid, pb)


# ============================================================ T5 싱글턴
class TestT5Singleton(unittest.TestCase):
    def test_singleton_wraps_pyupbit(self):
        import pyupbit
        import engine.reconciler_singleton as rs
        from engine.order_reconciler import OrderReconciler
        from services.upbit_query_client import QueryUpbit
        saved = rs._reconciler
        rs._reconciler = None
        try:
            with patch.object(OrderReconciler, "start") as st:
                r = rs.get_reconciler()
            st.assert_called_once()
            self.assertIsInstance(r.upbit, QueryUpbit)
            self.assertIsInstance(r.upbit._upbit, pyupbit.Upbit)
            self.assertTrue(r.guard_mock_wallet)
        finally:
            rs._reconciler = saved


# ============================================================ T6 · T7 · T8 DB 시험
class _DbCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="o1204_"))
        self.db_path = str(self.tmpdir / f"tradebot_{U}.db")
        self.notify = MagicMock(return_value=True)
        self._patchers = [
            patch("services.init_db.get_db_path", return_value=self.db_path),
            patch("services.db.get_db_path", return_value=self.db_path),
            patch("services.notifier.send", self.notify),
        ]
        for p in self._patchers:
            p.start()
        from services.init_db import initialize_db, ensure_all_schemas
        from services.db import ensure_schema
        initialize_db(U)
        ensure_all_schemas(U)
        ensure_schema(U)
        import services.db as db
        self.db = db

    def tearDown(self):
        for p in self._patchers:
            p.stop()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _order(self, uuid, side, ts):
        con = sqlite3.connect(self.db_path)
        con.execute(
            "INSERT INTO orders (user_id, timestamp, ticker, side, price, volume, status, provider_uuid, state, "
            "requested_at, executed_volume, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (U, ts, T, side, 700.0, 0, "requested", uuid, "REQUESTED", ts, 0, ts),
        )
        con.commit()
        con.close()

    def _audit(self, ts, kind, reason="X"):
        con = sqlite3.connect(self.db_path)
        con.execute("INSERT INTO audit_trades (timestamp, ticker, interval_sec, bar, type, reason, price) "
                    "VALUES (?,?,?,?,?,?,?)", (ts, T, 180, 0, kind, reason, 700.0))
        con.commit()
        con.close()

    def _rec(self):
        from engine.order_reconciler import OrderReconciler
        upbit = MagicMock()
        upbit.get_balances.return_value = []
        return OrderReconciler(upbit)

    @staticmethod
    def _info(side, ex_iso, vol=10.0, px=700.0):
        # 시장가 매수는 업비트 state=cancel(체결량 있음), 매도는 done
        return {"state": "cancel" if side == "BUY" else "done", "avg_price": str(px),
                "executed_volume": str(vol), "paid_fee": "0.1", "created_at": ex_iso,
                "trades": [{"created_at": ex_iso, "volume": str(vol), "funds": str(vol * px), "fee": "0.1"}]}

    def _pend(self, rec, uuid, side, reason):
        rec._pending[uuid] = {"user_id": U, "ticker": T, "side": side,
                              "meta": {"reason": reason, "interval": 180, "bar": 1}, "last": None}


class TestT6T7(_DbCase):
    def test_t6_old_order_finalize_sends_no_notify(self):
        rec = self._rec()
        ex = (datetime.now(KST) - timedelta(days=3)).isoformat(timespec="seconds")
        self._order("o-685", "BUY", ex)
        self._pend(rec, "o-685", "BUY", "PULLBACK")
        with patch("services.notifier.notify", MagicMock(), create=True) as n2:
            rec._handle("o-685", self._info("BUY", ex))
        self.assertEqual(self.notify.call_count, 0)
        self.assertEqual(n2.call_count, 0)
        con = sqlite3.connect(self.db_path)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM audit_trades WHERE type='BUY'").fetchone()[0], 1)
        con.close()

    def test_t7_requested_buy_finalized_clears_pending_flag(self):
        rec = self._rec()
        ex = (datetime.now(KST) - timedelta(days=3)).isoformat(timespec="seconds")
        self._order("o-687", "BUY", ex)
        self.assertTrue(self.db.has_pending_bot_limit_buy(U, T))
        self._pend(rec, "o-687", "BUY", "GOLDEN")
        rec._handle("o-687", self._info("BUY", ex))
        self.assertFalse(self.db.has_pending_bot_limit_buy(U, T))
        con = sqlite3.connect(self.db_path)
        st = con.execute("SELECT state FROM orders WHERE provider_uuid='o-687'").fetchone()[0]
        con.close()
        self.assertEqual(st, "CANCELED")   # 시장가 매수는 업비트 state=cancel → CANCELED (계획 5절)


class TestT8OpenBuyAfterLateFinalize(_DbCase):
    def _run(self, force_now_ts=False):
        now = datetime.now(KST)
        iso = lambda d: d.isoformat(timespec="seconds")  # noqa: E731
        # 12/01 앞 기록: 11/29 봇 매수 · 11/30 앱 매도
        self._audit(iso(now - timedelta(days=5)), "BUY", "FORCE")
        self._audit(iso(now - timedelta(days=4)), "HTS_SELL", "HTS_SELL")
        plan = [  # (uuid, side, 체결 시각, reason)
            ("o-685", "BUY", now - timedelta(days=3), "PULLBACK"),
            ("o-686", "SELL", now - timedelta(days=3) + timedelta(hours=1), "TRAILING_STOP"),
            ("o-687", "BUY", now - timedelta(hours=12), "GOLDEN"),
            ("o-688", "SELL", now - timedelta(hours=11), "SL"),
        ]
        rec = self._rec()
        for u, side, ex, reason in plan:
            self._order(u, side, iso(ex))
            self._pend(rec, u, side, reason)
        import engine.order_reconciler as orm
        real_insert = orm.insert_trade_audit

        def _as_before_f3(**kw):          # F3 없을 때(감사 시각 = 확정 처리 시각)를 흉내
            kw["timestamp"] = None
            return real_insert(**kw)
        ctx = patch.object(orm, "insert_trade_audit", side_effect=_as_before_f3) if force_now_ts else None
        if ctx:
            ctx.start()
        try:
            for u, side, ex, _ in reversed(plan):     # 688 → 685 (load_inflight_from_db id 역순)
                rec._handle(u, self._info(side, iso(ex)))
        finally:
            if ctx:
                ctx.stop()
        con = sqlite3.connect(self.db_path)
        n = con.execute("SELECT COUNT(*) FROM audit_trades WHERE type IN ('BUY','SELL')").fetchone()[0]
        con.close()
        self.assertEqual(n, 1 + 4)

    def _v2_open(self):
        """v2/api_read.py 판정: 마지막 SELL 이 마지막 BUY(SQL_LAST_BUY) 보다 이르면 「열린 매수 있음」."""
        from v2.api_read import SQL_LAST_BUY
        con = sqlite3.connect(self.db_path)
        last_buy = con.execute(SQL_LAST_BUY, (T,)).fetchone()[0]
        last_sell = con.execute("SELECT timestamp FROM audit_trades WHERE ticker=? AND type='SELL' "
                                "ORDER BY timestamp DESC, id DESC LIMIT 1", (T,)).fetchone()[0]
        con.close()
        return datetime.fromisoformat(last_sell) < datetime.fromisoformat(last_buy)

    def test_with_f3_no_open_buy(self):
        self._run()
        self.assertIsNone(self.db.get_last_open_buy_trade(U, T))
        self.assertFalse(self._v2_open())

    def test_without_f3_reads_open_buy(self):
        """F3 의 까닭: 감사 시각이 확정 처리 시각이면 685 가 가장 최근 매수가 되어 「열린 매수 있음」."""
        self._run(force_now_ts=True)
        r = self.db.get_last_open_buy_trade(U, T)
        self.assertIsNotNone(r)
        self.assertEqual(r["reason"], "PULLBACK")
        self.assertTrue(self._v2_open())


if __name__ == "__main__":
    unittest.main()
