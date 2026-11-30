# 계획 4판 — 1130-01 종목 보이기 · 1130-02 백테스터 저장으로 종목 바꾸기 (2026-11-30)

1판 → 2판: verifier 1회 「고친 뒤 다시」(막음 3 · 권고 9) 반영 + 사용자 결정 「1130-02 ㉠ (라)」(11/30).

## 0. 계기 (사실 · PO 가 11/30 12~13시 서버 SSH 읽기 전용으로 확인)
- 11/29 23:12~23:19 투자자가 휴대폰 백테스터에서 업비트 KRW-PROM 3분 30일 시험(nginx access.log.1 `/v2/api/candles?market=KRW-PROM&unit=3`).
- 23:20:58·23:27:48 「이 설정으로 동작」 엔진 응답 없음 20초로 취소, 23:29:52 세 번째 성공(v2hist id 14·15·16 symbol KRW-PROM, applied_at 은 16 만).
- 적용본·저장본·last_good ticker = KRW-JTO (v2/api_write.py:84 → :103).
- 23:30:29 강제 매수 → KRW-JTO 1,045,231원 → 3,461.02980132개 @302. 11/30 13:20 account_positions: KRW-JTO virtual_coin 0 · locked 3461.02980132(매도 주문 묶임).
- 원인: 결정 X8(docs/fable/2026-10-29-phase2-t13-decision-1.md:117), 투자자에게 알린 적 없음. 승인 요청서 그림 5 「시험한 데이터: 업비트 · KRW-XXX」.
- 클레임 2: 6값 줄(v2/control.py:268-296)·홈 보유 카드(index.html:63)·강제 매수 문구(ops.js:118-135)·강제 매도 문구(ops.js:31)에 종목 없음.
- 사용자 결정 11/30: ㉠ 투자자는 이미 앎 · ㉡ 진행 · ㉢ 지금 당장 · 클레임 2 해결 · 「1130-02 ㉠ (라)」(새 종목 지갑은 화면 서버가 지갑 사본 표로 확인).
- 다른 사용자 gon1972: active EMA, 눌림목 파일 없음(서버 확인) → 영향 없음.

## 1. 엔진은 이미 종목 바꾸기를 지원한다 (verifier 확인)
- classify ticker·interval → restart (engine/pullback_apply.py:104-111). _guard 는 LIVE 를 막지 않음(strategy_switch.py:634-649; pullback_apply.py:5 독스트링 live_not_supported 는 낡은 글 — 이번에 안 고침).
- 옛 종목 보유면 holding_interval_change 거절(:432-441, 조회 실패 = 보유). before_start 에서 rewrite_row_market(:202-229 회차 0·수량 0·대기 0 행만) → 실패면 _rollback(:518-540).
- 기동 종목 출처 = 적용본(engine_manager.py:82-116 load_for_boot). 워밍업 봉 부족이면 기동 실패 → _rollback 으로 이전 종목 복귀(live_loop.py:241-263, :1620-1627).
- **엔진은 새 종목 지갑을 보지 않는다**(:432-437 prev_ticker 만). 새 종목을 앱으로 들고 있으면 새 엔진이 기동 지갑 동기화로 넘겨받는다(position_state.py:103-107). → 사용자 결정 (라)로 화면 서버가 막는다(B2).
- 엔진·core 파일은 바꾸지 않는다. 배포는 tradebot-v2 만 재시작.

## 2. 범위
- 종목 바꾸기는 **지금 전략이 PULLBACK(active 파일·적용본 모두)이고 시험 출처가 업비트**일 때만. EMA·MACD 사용자·바이낸스 출처는 지금처럼 엔진 종목(PO 결정, 전환 경로 strategy_switch.py:587-590·699-735 영향 없게).
- 옛 Streamlit 화면은 안 바꿈(실계좌+PULLBACK 이면 멈춤 pages/dashboard.py:160-163, 모의는 적용본 종목 :809-825 — 적용본 기준이라 자동으로 맞음).

## 3. 바꿀 것

### 1130-01 종목 보이기
- A1 v2/control.py settings_summary_text: 맨 앞 「종목 KRW-JTO · 3분」(p.ticker·p.interval; ticker 없거나 형식 틀리면 「종목 —」, interval 없으면 봉 단위 생략). 홈(api_read.py:479)·운용(control.py:315)·감사 로그 설정 적용(api_read.py:1146-1155) 세 곳 함께. 감사 로그 과거 행은 그때 종목(params_after_values 가 ticker diff 를 되돌림).
- A2 홈 보유 카드: 보유 없으면 「보유 없음 · 다음 매수 종목 KRW-JTO」(status.ticker, 없으면 「보유 없음」만).
- A3 강제 매수(ops.js:118-135)·강제 매도(ops.js:31) 확인 문구 맨 앞에 종목(「KRW-JTO 강제 매수: …」). 모르면 「종목 확인 불가 · 」. 단추 판정 무변경.
- A4 백테스터 종목 칸 아래 작은 줄 「지금 엔진 종목: KRW-JTO · 3분봉」(엔진 상태를 못 읽으면 숨김).
- A5 저장 확인 창 save.js:526-527 「저장될 종목 … (엔진 현재 종목)」 줄을 B3 세 갈래에 맞춰 바꿈.

### 1130-02 저장으로 종목 바꾸기
- B1 v2/api_write.py SaveHandler: 범위(2절) 안이고 요청 `keepTicker` 가 true 가 아니면 저장 파일 ticker = params.symbol(이미 validate_params 가 `^KRW-[A-Z]{1,15}$` 검사 — params_schema.py:58, :169-174 · 정규화 코드 추가 안 함). keepTicker true 면 지금처럼 엔진 종목(「숫자만 지금 종목에」 선택지 — PO 결정, 기존 사용 방식 유지). 범위 밖이면 지금처럼.
- B2 종목이 바뀌는 저장(새 종목 ≠ 엔진 종목)일 때 서버 확인 — 하나라도 걸리면 409, 파일·이력 무변경:
  | 확인 | 출처 | 걸리면 |
  |---|---|---|
  | 옛 종목 보유 | account_positions(엔진 종목) virtual_coin+virtual_coin_locked ≥ 1e-6 (엔진 FLAT_EPS 와 같게, strategy_switch.py:52) 또는 pullback_state(user, mode) entry_count>0·qty>0·pending_fill≠0 | `holding_ticker_change` |
  | 새 종목 보유(사용자 결정 (라)) | account_positions(새 종목) 같은 식 | `target_ticker_held` |
  | 지갑 사본이 오래됨(LIVE 만) | 두 조건을 **모두** 만족해야 통과: (가) 실계좌 엔진이 지금 돎(화면 서버가 이미 읽는 엔진 상태 — 멈춤·모름이면 막음) (나) 그 사용자 account_positions **모든 행 updated_at 의 최솟값(MIN)** 이 지금부터 **3분** 안. 까닭: 60초 동기화는 매번 모든 행을 다시 쓰고(services/db.py:2474-2519 — 1단계 지갑 화폐 · 2단계 DB 에만 있는 코인 0), 한 행만 쓰는 쓰기(주문 마무리 order_reconciler.py:699 · 앱 매수 표식 services/db.py:2903-2910 · 모의 매매 trader.py:1698·1719)는 최솟값을 올리지 못함. 동기화가 건너뛰거나(:899-901) 반복문·2단계 예외면 최솟값이 낡아 막힘(fail closed). 단 1단계 반복문 중간 예외(services/db.py:2489-2490)는 못 읽은 보유 코인이 그 주기 동안 0·새 시각으로 보여 통과할 수 있음(R7). KRW- 꼴이 아닌 행은 동기화 2단계 건너뛰기 조건(:2503-2509)과 똑같은 규칙으로 최솟값 계산에서 뺀다(11/30 13:51 서버 0행 · 한 주기 약 2초 · 최솟값 20초 전). (가) 엔진 상태는 그 사용자의 **실계좌** 엔진이어야 함(v2/api_read.py:1367 engine_running 이 모드를 구분하는지 확인 · 시험 「모의 엔진 돎 + 실계좌 입장 → 막음」). accounts.updated_at 은 쓰지 않음(쓰는 곳 5곳 — 동기화 :911 · 주문 마무리 :699 · 로그인 검증 app.py:431·auto_verify.py:99 · update_account services/db.py:684 — 어느 것도 「전체 동기화」를 뜻하지 않음). 행 0·읽기 실패도 막음. 시각 모양 두 가지(KST ISO +09:00 · 시간대 없는 DATETIME localtime) 모두 읽고 시간대 없으면 KST, 못 읽는 값이 하나라도 있으면 막음. (구현 때 2단계가 0 인 행도 매 주기 updated_at 을 쓰는지 코드로 확인 — 아니면 보고하고 멈춤) | `wallet_cache_stale` |
  | 표·행 읽기 실패 | 예외 | `wallet_cache_stale` (fail closed) |
  - TEST(모의) 모드는 account_positions 가 모의 지갑 원본이라 오래됨 검사는 하지 않음(행 없음 = 0).
  - 화면 서버는 업비트 키·pyupbit 를 쓰지 않는다(DB 만 읽음). 정적 검사로 확인.
  - 엔진 적용 경로가 옛 종목을 한 번 더 막는다(:432-441) — 이중 방어.
  - 남는 틈: 마지막 전체 동기화 뒤 **최대 3분** 안에 앱으로 산 새 종목은 못 봄. 확인 창 문구 「최근 3분 안에 앱으로 KRW-PROM 을 사셨다면 봇이 넘겨받을 수 있습니다」.
  - B2-1 화면 서버의 적용 요청(v2/api_write.py:304 apply_params)도 저장본 종목 ≠ 적용본 종목이면 B2 를 한 번 더 돌린다(「저장만 하기」 뒤 따로 적용하는 경우).
  - B2-2 엔진 멈춤: LIVE 는 (가)로 막힘(「엔진을 켠 뒤 다시 시도해 주세요」). TEST 는 엔진 멈춤이면 엔진 적용 경로가 재시작 없이 적용본·행만 씀(pullback_apply.py:453-467) — B5 240초 대신 바로 결과. 시험에 넣음.
- B3 save.js 저장 확인 창(저장 전 미리 읽기 — 새 GET 또는 기존 미리 읽기 응답에 engine_ticker·확인 결과를 더함; 서버 POST 가 같은 함수로 다시 확인):
  - 종목 같음: 지금 그대로.
  - 다르고 확인 통과: 큰 글씨 「종목이 바뀝니다: KRW-JTO → KRW-PROM」 · 「이 설정으로 동작을 누르면 엔진을 다시 켜고(최대 약 4분, 그동안 매수 없음) 새 종목을 감시합니다」 · 「새 종목을 몇 분 안에 앱으로 사셨다면 봇이 넘겨받을 수 있습니다」 · 단추 「저장만 하기」「이 설정으로 동작」(한 번 더 확인) + 낮은 위계(작은 글자 단추)의 「종목은 그대로(KRW-JTO), 숫자만 적용」(keepTicker) — 누르면 「KRW-JTO 로 매매합니다. 시험한 KRW-PROM 이 아닙니다. 진행할까요?」 한 번 더 확인(Fable 권고 5).
  - 다르고 걸림: 까닭 문장(옛 종목 보유 「지금 KRW-JTO n개를 보유(주문 묶임 포함) 중이라 종목을 바꿀 수 없습니다. 매도가 끝난 뒤 다시 저장해 주세요」 · 새 종목 보유 「KRW-PROM 을 이미 n개 갖고 계십니다. 봇이 넘겨받지 않도록 종목 바꾸기를 막았습니다」 · 오래됨 「지갑 확인이 안 됩니다(엔진이 꺼져 있거나 동기화가 늦음). 엔진을 켠 뒤 다시 시도해 주세요」 · 먼지 수량이면 「남은 수량이 너무 적어 팔 수 없으면 운영자에게 문의해 주세요」) · 종목 바꾸는 두 단추 막음 · 「종목은 그대로, 숫자만 적용」만 열림.
  - 옛 symbolWarning(save.js:204-210) 지움.
- B4 적용 결과 문구: `holding_interval_change` 코드면 결과 message 보다 먼저 「보유 중에는 종목·봉 단위를 바꿀 수 없습니다 — 매도 뒤 다시 적용해 주세요」(ops.js:141-143·save.js 결과 문구 함수 모두 message 우선이므로 코드 분기를 앞에 둠).
- B5 종목이 바뀌는 「이 설정으로 동작」은 결과 기다림을 60초(save.js:147-149 POLL_MAX_MS)에서 240초로(재시작 30+180초, control_requests.py:84-85). 기다리는 동안 「엔진을 다시 켜는 중」 문구. 240초가 지나면 실패로 쓰지 않고 「결과는 잠시 뒤 감사 로그·알림에서 확인해 주세요」로 끝낸다(실패 뒤 _rollback 재기동까지 더하면 240초를 넘을 수 있음 — pullback_apply.py:518-533).
- B3 보강(keepTicker 와 봉 단위): keepTicker 여도 봉 단위는 백테스트 src 로 정해진다(params_schema.py:217-220). 확인 창에 「봉 단위 n분 → m분」을 함께 보이고, 봉 단위가 다르고 보유 중이면 「종목은 그대로, 숫자만 적용」 단추도 막는다(엔진이 holding_interval_change 로 거절할 것이므로).
- B6 「마지막 저장 ↔ 적용본 다름」 판정에 종목 포함: `k != "ticker"` 만 지우면 :257 `to_engine_file(params, applied.get("ticker"))` 때문에 늘 같음이 된다(verifier 2회). → **저장본 파일의 ticker(:252 에서 이미 읽음)와 적용본 ticker 를 따로 비교**해 다르면 「다름」. 이력 symbol 로 비교하지 않는다(keepTicker 저장은 이력 symbol 이 PROM 이어도 저장본은 JTO). 바이낸스 출처 이력은 지금처럼 종목 비교 안 함.
- B7 이력 메모(note) 모양은 바꾸지 않는다(「source=upbit」 그대로 — engine/pullback_apply.py:163-181·v2/db.py:279-293 이 「source=」 뒤 전체를 출처로 읽어 바꾸면 source_not_upbit 거절). keepTicker 여부는 저장본 ticker 로만 알 수 있다.
- B8 백테스터 「마지막 저장」 줄: 이력 symbol 과 저장본 ticker 가 다르면 「저장한 종목: KRW-JTO (시험한 종목 KRW-PROM · 숫자만 적용)」로 따로 보인다(PO 결정 — 「PROM 으로 저장했다」 오해 막음).

## 4. 시험
- 새 Py: B1(범위 안 업비트 → 새 종목 · keepTicker → 엔진 종목 · EMA 활성 → 엔진 종목 · 바이낸스 → 엔진 종목) · B2 표 4행 각각 409·파일·이력 무변경 · 먼지 0.0000009 통과/0.000001 막음 · TEST 모드 오래됨 검사 없음 · 같은 종목 보유 중 저장 지금처럼 허용 · A1 문자열 · 감사 로그 과거 행 종목 · B6 ticker 다름 판정 · 정적 검사(v2 에 pyupbit·키 import 0).
- 엔진 경로 시험(엔진 파일 무변경, 시험만 추가): ticker 만 바뀐 저장본 → restart · 미보유면 rewrite_row_market 종목 교체 + 재시작 성공 · 보유면 거절 · 재시작 실패 → _rollback 으로 이전 종목·행 복귀. 모의(TEST)와 실계좌 흉내(LIVE) 둘 다(지금 0건 — tests/regressions/test_r_2026_10_29_p4_t13_apply.py:442-520 은 봉 단위만).
- 새 JS: 확인 창 세 갈래·keepTicker 요청 본문 · 강제 매수·매도 문구 종목 · 홈 다음 매수 종목 · 백테스터 엔진 종목 줄 · B4 코드 우선 · B5 240초.
- 오래됨 시험: 엔진 멈춤 → stale · 한 행만 새롭고 나머지 낡음 → stale · 모든 행 3분 안 → 통과 · 경계 2분59초 통과/3분1초 막음 · 못 읽는 시각 하나 → stale · 행 0 → stale · B2-1 저장본 종목 ≠ 적용본 + 새 종목 보유 + 적용 요청 → 409 · B2-2 TEST 엔진 멈춤 종목 바꾸기.
- 추가 Py: B6 저장본 ticker ≠ 적용본 → 다름 · keepTicker 저장(이력 PROM·저장본 JTO) → 같음 · B7 note 「source=upbit」 그대로 · 오래됨 기준 — 메타만 갱신된 account_positions 행은 신선함으로 치지 않음 · 두 시각 모양.
- 바꿀 기존 시험: tests/v2/test_fullback_1121.py:446-452 test_differs(「종목은 비교하지 않음」 — 업비트 출처는 저장본 ticker 비교로 바뀜, 바이낸스는 그대로) · tests/v2/test_fullback_1121.py:37·41·49·128(6값 줄 정확 비교) · tests/v2/test_api_write.py:472(「저장은 엔진 종목 기준」) · tests/v2/js/save.test.mjs:227-230(symbolWarning).
- 게이트: bash scripts/regression_gate.sh 전체 · NETGUARD 0.
- 브라우저 412px·PC 실측(1-A): 홈·운용·백테스터·확인 창 세 갈래. UI diff 브리핑: symbolWarning 문구 삭제 · 「저장될 종목」 줄 변경 · 확인 창 단추 추가.

## 5. 가지·배포·통보
- feat/1125-01 위에 feat/1130-01(1125-01 은 main 에 그대로 이어 붙음 확인). 배포 때 1125-01 과 함께(tradebot-v2 만 재시작 · 엔진 재시작 없음 → JTO 보유와 무관).
- 버전 pages/dashboard.py 커밋 직전 갱신.
- 순서: 계획 2판 verifier → Fable → 구현(하위 작업) → 게이트·실측 → verifier → Fable → 커밋 승인 → 서버 읽기 → 배포 승인 → 배포 → 관찰.
- 투자자 통보: 체감 변경(저장으로 종목 바뀜·확인 창)이라 연락 원칙상 통보 대상. 배포 승인 때 짧은 안내 초안을 함께 올려 사용자에게 묻는다(사용자 ㉠ 「현상황을 이미 알고 있다」는 11/29 사건에 대한 것으로 해석 — 추정).
- 첫 실사용 관찰: JTO 매도 뒤 투자자 PROM 저장·적용 때 journal `[PULLBACK-APPLY] 분할 상태 행 종목·봉 단위 정리 … KRW-JTO/minute3 → KRW-PROM/minute3` · `적용(재시작)` · 새 종목 첫 봉 · 지갑 동기화. 운영에서 처음 쓰이는 경로.

## 6. 남은 위험
- R1 먼지: 엔진 기준 1e-6개. 매도 수량 = position.qty 라 보통 0 이 남지만, 앱 매수분이 섞이면 팔 수 없는 먼지가 남아 종목 바꾸기가 막힐 수 있음 → 문구에 운영자 문의 출구.
- R2 restart 경로 실계좌 첫 사용 → 실패 시 _rollback(JTO 복귀 + 운영자 CRITICAL, 투자자 사본도 감).
- R3 새 종목 봉 부족 기동 실패 → _rollback. PROM 3분 30일은 백테스터가 받았으므로 낮음(추정).
- R4 지갑 사본 틈(B2 남는 틈).
- R5 재시작 동안 최대 약 4분 매수 없음(보유 없을 때만이라 손절 공백 없음). 그동안 감시 스레드가 다른 요청을 처리하지 않아 다른 단추 요청은 60초 만료(REQUEST_TTL_SEC, control_requests.py:82)로 시간 초과될 수 있음.
- R6 지금 JTO 3,461개는 전부 잠김(봇 매도는 시장가 core/trader.py:1500 → 앱 지정가 매도로 추정). 체결 전에는 종목 바꾸기 막힘(의도). 일부 체결이면 먼지(R1).

- R7 동기화 1단계 반복문 중간 예외 때 한 주기(약 60초) 동안 보유 코인이 0 으로 보일 수 있음 — 엔진 파일을 안 바꾸는 범위라 글로 남김(옛 종목은 엔진이 업비트에서 직접 다시 막음). 커밋 승인 때 사용자에게 알림.
- 배포 뒤 첫 관찰: account_positions 최솟값·최댓값 차이와 지금 시각(3분 기준이 평소 통과하는지).

## 7. 검증 이력
- Fable 2회(11/30): 진행 — 권고 4(1단계 예외 위험 글 · KRW- 꼴 아닌 행 · 실계좌 엔진 구분 · 배포 뒤 관찰) 반영.
- verifier 1회(11/30): 고친 뒤 다시 — 막음 3·권고 9 → 2판.
- verifier 2회(11/30): 고친 뒤 다시 — 1회 12건 반영 확인 · 막음 2(B6 비교 대상 · note 모양) · 권고 4(오래됨 기준 행 · keepTicker 봉 단위 · 240초 뒤 · 잠김 확인) → 3판.
- Fable 1회(11/30, docs/fable/2026-11-30-ticker-change-plan-1.md): 수정 후 진행 — 막음 2(오래됨 기준 · 남는 틈 값) · 권고 7 → 4판(이 파일): 기준 = 실계좌 엔진 돎 + account_positions 모든 행 최솟값 3분 · 틈 3분 문구 · 적용 요청 때 다시 확인 · 엔진 멈춤 갈래 · keepTicker 낮은 위계·한 번 더 확인. 권고 6(계획 저장소로)은 커밋 승인 때 · 7(X8 대체 기록)은 HANDOFF 에 적음 · 8·9 는 구현 보고·배포 승인 때. 구현 뒤 verifier 가 3·4판 반영을 함께 확인한다.
- 커밋: 1130-01 과 1130-02 를 따로 커밋(1130 만 되돌릴 수 있게 · Fable 답 4).
