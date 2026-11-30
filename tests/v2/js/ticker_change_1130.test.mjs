// 1130-01·02 화면 시험: 종목 보이기(홈 보유 없음 줄 · 강제 매수·매도 문구 · 백테스터 엔진 종목 줄) +
// 저장으로 종목 바꾸기(확인 창 세 갈래 · keepTicker 요청 본문 · B4 코드 우선 · B5 240초 · 막힘 문구).
// 바깥 연결 0: vm 안에서 순수 함수만 부른다.
import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(here, "../../..");
const STATIC = path.join(ROOT, "v2/static");
const J = (x) => JSON.parse(JSON.stringify(x));

function loadGlobal(file, name) {
  const ctx = { globalThis: null, document: undefined, window: undefined, console };
  ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(STATIC, file), "utf8"), ctx);
  return ctx[name];
}
const S = loadGlobal("save.js", "__v2save");
const O = loadGlobal("ops.js", "__v2ops");
const B = loadGlobal("bt_ui.js", "__v2bt");
const SAVE_SRC = fs.readFileSync(path.join(STATIC, "save.js"), "utf8");
const HTML = fs.readFileSync(path.join(STATIC, "backtester.html"), "utf8");
const INDEX = fs.readFileSync(path.join(STATIC, "index.html"), "utf8");

const ST = (strategy = "PULLBACK", extra = {}) =>
  ({ strategy: { value: strategy }, ticker: "KRW-JTO", interval: "minute3", mode_entry: "TEST", ...extra });
const SNAP = (symbol, source = "upbit", src = "3m") => ({ source, params: { symbol, src } });
const OK_CHECK = { in_scope: true, engine_ticker: "KRW-JTO", target: "KRW-PROM", changes: true, ok: true, block: null };

// ---- 확인 창 세 갈래 + 범위 밖 ----
test("tickerPlan: 같음", () => {
  const p = S.tickerPlan(ST(), SNAP("krw-jto"), { in_scope: true, changes: false, ok: true });
  assert.equal(p.kind, "same");
});

test("tickerPlan: 다르고 통과 → change(from·to)", () => {
  const p = S.tickerPlan(ST(), SNAP("KRW-PROM"), OK_CHECK);
  assert.deepEqual(J(p), { kind: "change", from: "KRW-JTO", to: "KRW-PROM", text: "" });
});

test("tickerPlan: 다르고 걸림 → blocked + 까닭 문장 3종", () => {
  const cases = [
    [{ error: "holding_ticker_change", ticker: "KRW-JTO", target: "KRW-PROM", qty: 3461.02980132 },
      "지금 KRW-JTO 3,461.02980132개를 보유(주문 묶임 포함) 중이라 종목을 바꿀 수 없습니다. 매도가 끝난 뒤 다시 저장해 주세요"],
    [{ error: "target_ticker_held", ticker: "KRW-JTO", target: "KRW-PROM", qty: 2 },
      "KRW-PROM 을 이미 2개 갖고 계십니다. 봇이 넘겨받지 않도록 종목 바꾸기를 막았습니다"],
    [{ error: "wallet_cache_stale", ticker: "KRW-JTO", target: "KRW-PROM" },
      "지갑 확인이 안 됩니다(엔진이 꺼져 있거나 동기화가 늦음). 엔진을 켠 뒤 다시 시도해 주세요"],
  ];
  for (const [block, text] of cases) {
    const p = S.tickerPlan(ST(), SNAP("KRW-PROM"), { in_scope: true, target: "KRW-PROM", changes: true, ok: false, block });
    assert.equal(p.kind, "blocked", block.error);
    assert.equal(p.text, text);
    assert.equal(S.tickerBlockText(block), text);
  }
});

test("blocked 문구: 먼지(1개 미만)는 운영자 문의 문장, 분할 기록만 남은 경우는 따로", () => {
  const dust = S.tickerBlockText({ error: "holding_ticker_change", ticker: "KRW-JTO", qty: 0.0000012 });
  assert.match(dust, /남은 수량이 너무 적어 팔 수 없으면 운영자에게 문의해 주세요$/);
  assert.doesNotMatch(S.tickerBlockText({ error: "holding_ticker_change", ticker: "KRW-JTO", qty: 5 }), /운영자/);
  assert.match(S.tickerBlockText({ error: "holding_ticker_change", ticker: "KRW-JTO", qty: 0 }), /분할 매수 기록/);
});

test("tickerPlan: 확인을 못 읽으면 종목 바꾸기를 닫는다(blocked) · 범위 밖은 na", () => {
  assert.equal(S.tickerPlan(ST(), SNAP("KRW-PROM"), null).kind, "blocked");
  assert.equal(S.tickerPlan(ST("EMA"), SNAP("KRW-PROM"), OK_CHECK).kind, "na");
  assert.equal(S.tickerPlan(ST("MACD"), SNAP("KRW-PROM"), OK_CHECK).kind, "na");
  assert.equal(S.tickerPlan(ST(), SNAP("JTOUSDT", "binance"), OK_CHECK).kind, "na");
  assert.equal(S.tickerPlan(ST("PULLBACK", { ticker: null }), SNAP("KRW-PROM"), OK_CHECK).kind, "na");
  assert.equal(S.tickerPlan(ST(), SNAP("KRW-PROM"), { in_scope: false }).kind, "na");
});

test("단추 판정: blocked 이면 저장만 하기·이 설정으로 동작 막힘, keep 단추는 보유 + 봉 단위 변경일 때만 막힘", () => {
  const base = { preloaded: true, hasTicker: true, plan: "apply" };
  assert.equal(S.saveButtonDisabled({ ...base, blocked: true }), true);
  assert.equal(S.saveButtonDisabled({ ...base }), false);
  assert.equal(S.runButtonDisabled({ ...base, blocked: true }), true);
  assert.equal(S.runButtonDisabled({ ...base }), false);
  assert.equal(S.keepButtonDisabled({ ...base }), false);
  assert.equal(S.keepButtonDisabled({ ...base, keepBlocked: "x" }), true);
  assert.equal(S.keepButtonDisabled({ ...base, saved: true }), true);
  assert.equal(S.keepButtonDisabled({ ...base, plan: "disabled" }), true);
  // 보유 중 + 봉 단위가 다르면 keep 도 막힘(엔진이 holding_interval_change 로 거절할 것)
  assert.match(S.keepBlockText(ST(), SNAP("KRW-PROM", "upbit", "5m"), true), /봉 단위를 바꿀 수 없어/);
  assert.equal(S.keepBlockText(ST(), SNAP("KRW-PROM", "upbit", "3m"), true), "");
  assert.equal(S.keepBlockText(ST(), SNAP("KRW-PROM", "upbit", "5m"), false), "");
  assert.equal(S.intervalChangeText("5m", "minute3"), "봉 단위 3분 → 5분");
  assert.equal(S.intervalChangeText("3m", "minute3"), null);
});

test("keep 단추 글자 · 확인 문구 두 가지", () => {
  assert.equal(S.keepBtnText("KRW-JTO"), "종목은 그대로(KRW-JTO), 숫자만 적용");
  assert.equal(S.keepConfirmText("KRW-JTO", "KRW-PROM"), "KRW-JTO 로 매매합니다. 시험한 KRW-PROM 이 아닙니다. 진행할까요?");
  const c = S.changeConfirmText("KRW-JTO", "KRW-PROM");
  assert.match(c, /KRW-JTO 에서 KRW-PROM 로 종목을 바꿉니다/);
  assert.match(c, /최대 약 4분/);
  assert.match(c, /최근 3분 안에 앱으로 KRW-PROM 을 사셨다면 봇이 넘겨받을 수 있습니다/);
});

// ---- 요청 본문 ----
test("keepTicker 요청 본문: keep 일 때만 true, 평소에는 키 없음", () => {
  const snap = { params: { symbol: "KRW-PROM" }, source: "upbit" };
  assert.deepEqual(JSON.parse(S.bodyWithRatio(snap, { dirty: false }, true)).keepTicker, true);
  assert.equal("keepTicker" in JSON.parse(S.bodyWithRatio(snap, { dirty: false }, false)), false);
  assert.equal("keepTicker" in JSON.parse(S.bodyWithRatio(snap, { dirty: false })), false);
  assert.equal("keepTicker" in JSON.parse(S.snapshotBody(snap)), false);
  assert.equal(JSON.parse(S.bodyWithRatio(snap, { dirty: true, value: 12.5 }, true)).investRatioPct, 12.5);
});

test("미리 읽기 주소 · preloadAll 다섯째", async () => {
  assert.equal(S.tickerCheckUrl(SNAP(" krw-prom ")), "/v2/api/params/ticker-check?source=upbit&symbol=KRW-PROM");
  const get = (url) => Promise.resolve({ url });
  const r = await S.preloadAll(get, "/x");
  assert.equal(r.length, 5);
  assert.equal(r[4].url, "/x");
  const r2 = await S.preloadAll((url) => (url === "/x" ? Promise.reject(new Error("e")) : Promise.resolve({})), "/x");
  assert.equal(r2[4], null);      // 확인을 못 읽어도 나머지는 그대로
});

// ---- 저장·적용 응답 문구 ----
test("저장 409 · 적용 409 문구는 막힌 까닭으로", () => {
  const b = { error: "target_ticker_held", ticker: "KRW-JTO", target: "KRW-PROM", qty: 1 };
  assert.match(S.saveMessage(409, b), /KRW-PROM 을 이미 1개 갖고 계십니다/);
  assert.match(S.controlPostText(409, b), /KRW-PROM 을 이미 1개 갖고 계십니다/);
  assert.equal(S.controlPostText(409, {}), "앞 요청을 처리하는 중입니다. 잠시 뒤 다시 눌러 주세요.");   // busy 는 그대로
  assert.equal(S.saveMessage(409, { error: "engine_ticker_unknown" }), "엔진 종목을 알 수 없어 저장하지 않았습니다");
  const ok = S.saveMessage(200, { ok: true, saved_at: "2026-11-30T09:00:00+09:00", history_id: 17, ticker: "KRW-PROM",
    engine_ticker: "KRW-JTO", ticker_changed: true, interval: "minute3" });
  assert.match(ok, /KRW-PROM/);
  assert.match(ok, /엔진 종목은 아직 KRW-JTO 입니다/);
  assert.doesNotMatch(S.saveMessage(200, { ok: true, history_id: 1, ticker: "KRW-JTO", ticker_changed: false, interval: "minute3" }), /아직/);
});

test("B4: holding_interval_change 코드는 엔진 message 보다 먼저 (save.js · ops.js)", () => {
  const res = { status: "rejected", code: "holding_interval_change", message: "엔진이 쓴 다른 문장" };
  const want = "보유 중에는 종목·봉 단위를 바꿀 수 없습니다 — 매도 뒤 다시 적용해 주세요";
  assert.equal(S.runResultText(res), want);
  assert.equal(O.resultText(res), want);
  assert.equal(S.runResultText({ status: "rejected", code: "other", message: "엔진 문장" }), "엔진 문장");
});

test("B5: 종목이 바뀌는 적용은 240초까지 읽고, 60초 읽기는 그대로", async () => {
  assert.equal(S.CHANGE_POLL_MAX_MS, 240000);
  let reads = 0;
  const get = () => { reads += 1; return Promise.resolve({ status: "pending" }); };
  const wait = () => Promise.resolve();
  assert.equal(await S.pollResult(get, wait, "id", null, S.CHANGE_POLL_MAX_MS), null);
  assert.equal(reads, 240000 / 2000 + 1);
  reads = 0;
  assert.equal(await S.pollResult(get, wait, "id"), null);
  assert.equal(reads, 60000 / 2000 + 1);
  assert.match(S.RESTART_WAIT_TEXT, /엔진을 다시 켜는 중/);
  assert.equal(S.CHANGE_TIMEOUT_TEXT, "결과는 잠시 뒤 감사 로그·알림에서 확인해 주세요");
  // 소스: 종목이 바뀌는 적용(ticker_changed)만 240초·재시작 문구, 못 받으면 실패 문구 대신 timeoutText
  const apply = SAVE_SRC.slice(SAVE_SRC.indexOf("function applyNow("), SAVE_SRC.indexOf("function doRun("));
  assert.match(apply, /save\.ticker_changed === true/);
  assert.match(apply, /maxMs: CHANGE_POLL_MAX_MS/);
  assert.match(SAVE_SRC, /!res && opts && opts\.timeoutText \? opts\.timeoutText/);
});

test("doRun: 종목 바꾸기·keep 모두 확인 창이 저장·요청보다 먼저, keep 은 keepTicker 로 저장", () => {
  const run = SAVE_SRC.slice(SAVE_SRC.indexOf("function doRun("));
  const keepAsk = run.indexOf("window.confirm(keepConfirmText(");
  const changeAsk = run.indexOf("window.confirm(changeConfirmText(");
  const save = run.indexOf("doSave(keep === true)");
  assert.ok(keepAsk > 0 && changeAsk > keepAsk && save > changeAsk, "확인 → 저장 순서");
  assert.match(SAVE_SRC, /bodyWithRatio\(snapshot, \{ dirty: ratioState\.dirty, value: rp\.value \}, keep === true\)/);
  assert.match(run, /tp\.kind === "blocked"/);
});

test("확인 창 HTML: keep 단추는 처음에 숨김·작은 글자, 옛 「저장될 종목 … (엔진 현재 종목)」 줄 문구 갈래", () => {
  assert.match(HTML, /<button type="button" id="saveKeepBtn" class="dlg-keep" hidden disabled><\/button>/);
  assert.match(HTML, /\.dlg-keep\{[^}]*font-size:12px/);
  assert.match(HTML, /id="btEngineTicker"[^>]*hidden/);
  assert.match(SAVE_SRC, /addBig\("종목이 바뀝니다: " \+ tp\.from \+ " → " \+ tp\.to\)/);
  assert.match(SAVE_SRC, /addBig\("종목을 바꿀 수 없습니다: "/);
  assert.match(SAVE_SRC, /최근 3분 안에 앱으로 " \+ tp\.to \+ " 을 사셨다면 봇이 넘겨받을 수 있습니다/);
});

// ---- 강제 매수·매도 문구 (A3) ----
test("강제 매수·매도 확인 문구 맨 앞에 종목, 모르면 「종목 확인 불가 · 」", () => {
  const p = O.forceBuyConfirmText({ strategy: "PULLBACK", ticker: "KRW-JTO", perBuy: 600000, round: { entry: 2, max: 5 } });
  assert.ok(p.startsWith("KRW-JTO "), p);
  assert.ok(p.includes("회당 금액 약 600,000원"), p);
  const e = O.forceBuyConfirmText({ strategy: "EMA", ticker: "KRW-JTO", krw: 1000000, orderRatio: 0.3 });
  assert.ok(e.startsWith("KRW-JTO "), e);
  assert.ok(O.forceBuyConfirmText({ strategy: "PULLBACK", ticker: null }).startsWith("종목 확인 불가 · "));
  assert.equal(O.forceSellConfirmText({ ticker: "KRW-JTO" }), "KRW-JTO 강제 매도: 지금 보유분을 시장가로 모두 팔까요?");
  assert.equal(O.forceSellConfirmText({}), "종목 확인 불가 · 지금 보유분을 시장가로 모두 팔까요?");
  assert.equal(O.forceSellConfirmText({ ticker: "  " }), "종목 확인 불가 · 지금 보유분을 시장가로 모두 팔까요?");
  assert.equal(O.CONFIRM.forceSell, "지금 보유분을 시장가로 모두 팔까요?");     // 원래 문구는 그대로(단추 판정 무변경)
});

test("app.js 가 종목을 확인 문구에 넘긴다", () => {
  const app = fs.readFileSync(path.join(STATIC, "app.js"), "utf8");
  assert.match(app, /ticker: st\.ticker \|\| null/);
  assert.match(app, /O\.forceSellConfirmText\(this\.opsCtx\)/);
  assert.doesNotMatch(app, /ask\(O\.CONFIRM\.forceSell\)/);
});

// ---- 홈 보유 없음 (A2) ----
globalThis.window = globalThis;
globalThis.document = { hidden: false, addEventListener() {} };
const labels = await import(path.join(STATIC, "labels.js"));
globalThis.v2Labels = labels;
vm.runInThisContext(fs.readFileSync(path.join(STATIC, "kst_time.js"), "utf8"));
vm.runInThisContext(fs.readFileSync(path.join(STATIC, "app.js"), "utf8"));
const NOW = Date.parse("2026-11-30T10:00:00+09:00");

test("홈 보유 카드: 보유 없음이면 다음 매수 종목, 종목 모르면 「보유 없음」만, 보유 중이면 종목이 제목에", () => {
  const status = { mode_engine: "TEST", strategy: { value: "PULLBACK" }, ticker: "KRW-JTO", interval: "minute3" };
  const flat = { krw: 1000000, coin: 0, coin_locked: 0, price: 300 };
  const v = homeView(status, flat, { engine_running: true }, NOW);
  assert.equal(v.holding, null);
  assert.equal(v.emptyText, "보유 없음 · 다음 매수 종목 KRW-JTO");
  assert.equal(homeView({ ...status, ticker: null }, flat, null, NOW).emptyText, "보유 없음");
  assert.equal(homeView(null, null, null, NOW).emptyText, "보유 없음");
  const held = homeView(status, { ...flat, coin: 10, entry_price: 300, tp_price: 310, sl_price: 290 }, null, NOW);
  assert.equal(held.holding.ticker, "KRW-JTO");
  assert.match(INDEX, /<h2 x-text="'보유' \+ \(home\.holding \? ' · ' \+ home\.holding\.ticker : ''\)"><\/h2>/);
  assert.match(INDEX, /<p class="empty" x-show="!home\.holding" x-text="home\.emptyText"><\/p>/);
});

// ---- 백테스터 (A4 · B8) ----
test("백테스터: 엔진 종목 줄 문구 · 저장한 종목 따로 알림", () => {
  assert.equal(B.engineTickerText({ ticker: "KRW-JTO", interval: "minute3" }), "지금 엔진 종목: KRW-JTO · 3분봉");
  assert.equal(B.engineTickerText({ ticker: "KRW-JTO" }), "지금 엔진 종목: KRW-JTO");
  assert.equal(B.engineTickerText({ ticker: "JTOUSDT", interval: "minute3" }), null);
  assert.equal(B.engineTickerText(null), null);
  assert.equal(B.engineTickerText({}), null);
  const ls = { saved_at_text: "26.11.30 09:00", differs_from_applied: false, saved_ticker: "KRW-JTO", tested_ticker: "KRW-PROM" };
  assert.equal(B.loadedText(ls),
    "불러온 설정: 마지막 저장 26.11.30 09:00 · 저장한 종목: KRW-JTO (시험한 종목 KRW-PROM 아님)");
  assert.equal(B.loadedText({ ...ls, tested_ticker: "KRW-JTO" }), "불러온 설정: 마지막 저장 26.11.30 09:00");
  assert.equal(B.loadedText({ saved_at_text: "26.11.30 09:00" }), "불러온 설정: 마지막 저장 26.11.30 09:00");
});
