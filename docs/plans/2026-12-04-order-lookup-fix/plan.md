# 1204-01 계획 3판 — 주문 체결 확인(업비트 조회) 고치기

- 작성: 2026-12-04 · 사용자 승인: 12/04 「㉠ 고침」 · 2판: verifier 1회 「고친 뒤 다시」 지적 10개 반영 · 3판: Fable 1회 「수정 후 진행」 막음 2·권고 5 반영
- 저장 위치: docs/plans/2026-12-04-order-lookup-fix/plan.md · 사용자 12/04 「1204-01 계획 승인」

## 1. 문제 (확인한 사실 · 12/04 11:45~12:30 서버 읽기)

| # | 사실 | 확인/추정 | 근거 |
|---|---|---|---|
| S1 | 12/01 09:24 부터 OrderReconciler 의 get_order 가 4건 모두 빈 값 (경고 12/04 12:2x 기준 124,034줄, 지금도 늘어남) | 확인 | journalctl -u tradebot `empty info from get_order` · verifier 재집계 |
| S2 | 11/29 23:30 FORCE 매수까지는 같은 경로로 2초 안에 `[OR] final` · `audit_trades inserted` · `[SPLIT-FILL] applied` | 확인 | journal 11/29 23:30:31~34 |
| S3 | 같은 uuid 조회: 조건을 주소(query string)로 보내면 200·state=cancel·trades 1, 요청 내용(form body)으로 보내면 403 text/html | 확인(PO 세션 출력) | scratchpad or_probe.py · or_probe2.py 서버 실행 12/04 11:5x · 저널 pyupbit `JSONDecodeError` 출력 123,582줄과도 맞음 |
| S4 | pyupbit get_order 는 `requests.get(url, headers, data=...)`(body) 로 보내고 예외를 삼켜 None | 확인 | exchange_api.py:295-298·315-317 · request_api.py:41-42 |
| S5 | pyupbit cancel_order 도 DELETE + body | 확인(코드) | exchange_api.py:350-353 |
| S6 | DELETE + body 가 업비트에서 막히는지 | 추정 | 끝난 주문 취소 시험은 자동 모드가 막아 못 함 |
| S7 | 업비트 변경 공지 | 못 찾음 | 웹 검색 12/04 |
| S8 | 감사 로그(audit_trades)에 12/01 뒤 봇 거래 4건 없음 (마지막 봇 행 1563 = 11/29 FORCE) | 확인 | services/data/tradebot_mcmax33.db |
| S9 | orders 표 REQUESTED = 정확히 4건: 685 BUY · 686 SELL(TRAILING_STOP) · 687 BUY(GOLDEN) · 688 SELL(SL) | 확인 | 같은 DB orders |
| S10 | 매매는 계속 돎 (봇 매수 약 3분 뒤 `[POSITION-SYNC]` 외부 매수 감지로 보유를 맞춤, 매도 2건 201) | 확인 | journal 12/01 09:27:11 · 12/04 00:24:11 [POSITION-SYNC] · [SELL]·[PULLBACK-STATE] |
| S11 | 늦게 들어온 매수 체결 콜백은 반영 안 됨: PULLBACK 은 `_pending_split` uuid 대조, CANCELED 는 반환, EMA 는 `_pending_buy_uuid` 대조 | 확인(코드) | core/strategy_engine.py:546-561 · 1821-1824 |
| S12 | 감사 행 시각은 확정 처리 시각(now) | 확인(코드) | engine/order_reconciler.py `_finalize_order` `timestamp=None` → db.insert_trade_audit now_kst |
| S13 | order_reconciler.py 는 바이트 고정 비교 대상(FIXED_FILES_COMMIT=eaa417f), `_finalize_order` 는 이미 AST 비교 제외 목록 | 확인 | tests/regressions/baseline_commits.py:59 · test_r_2026_10_28_p4_t11_control.py:1280-1296 |
| S14 | **지금 위험:** REQUESTED BUY 2건 때문에 `has_pending_bot_limit_buy(KRW-JTO)` 가 계속 참 → JTO 앱 매수가 「봇 매수」로 처리돼 HTS 표식이 안 남음(Issue #17 보호 빠짐). REQUESTED SELL 2건 때문에 JTO 묶임 경고도 꺼짐. get_balances 자체는 body 없어 정상(USDT 감지 12/04 됨) | 확인 | services/db.py:815-819·842 · order_reconciler.py:949-954 · verifier |
| S15 | 엔진 주문 넣기는 core/trader.py 직접 POST(JSON) — 정상 201 | 확인 | trader.py:117-136 · journal status=201 |
| S16 | pyupbit 판: 서버·로컬 모두 0.2.34(dist-info), 파일 md5 같음(`__version__` 문자열만 "0.2.33") | 확인 | verifier md5 대조 |
| S17 | 실행 경로의 GET/DELETE + body 호출은 get_order·cancel_order 둘뿐 (수동 도구 utils/check_order_status.py 는 범위 밖) | 확인 | grep · verifier |
| S18 | 옛 주문 확정 때 즉시 알림(투자자 사본 포함) 없음 — `_finalize_order`·insert_trade_audit 에 notify 없음, 체결 콜백은 S11 로 막힘. 요약 숫자 영향은 5절 참조(F3 뒤 12/01 매도는 지난 기간이라 일일 요약에 안 들어감) | 확인(코드) | verifier (g) |
| S19 | 2초마다 403 이 사흘 넘게 이어짐 → 업비트 방화벽이 IP 차단으로 키우면 같은 IP 의 주문 POST 도 막힐 수 있음 | 추정 | 공지·문서 미확인 |

## 2. 고칠 것

F1. 새 파일 `services/upbit_query_client.py`
- `QueryUpbit(upbit)` 감싸개: `get_order(uuid)` · `cancel_order(uuid)` 만 주소(query string) 방식으로 직접 보내고, 나머지 속성은 원래 pyupbit 객체로 넘김(`__getattr__`).
- 인증 머리: core/trader.py `_build_auth_headers` 와 같은 방식(urlencode → unquote → SHA512 query_hash, JWT). 키·토큰은 로그에 쓰지 않음.
- 원인을 남김: 실패하면 HTTP 상태·업비트 error.name 을 WARNING 한 줄로 남김(키·토큰 미출력).
- 돌려주는 값(3판 고침 · Fable 막음 1): 성공(200 JSON dict)이면 그 dict, **그 밖의 모든 실패(403 HTML·JSON 오류·시간 초과·네트워크 예외)는 None**. 지금 pyupbit 도 오류 때 예외를 삼켜 None 을 주므로 `_handle` 은 지금과 같은 경로(`empty info` WARNING · 대기 목록 유지 · 다음 회차 재시도)를 탐. `{"error":…}` 를 돌려주면 `_handle` 이 2초마다 ERROR 를 찍고 배포 확인 「ERROR 0」과 부딪히므로 쓰지 않음. cancel_order 도 같은 규칙(성공 dict / 실패 None — 지금 호출부 order_reconciler.py:739-743 은 None 을 로그만 함).
- 로그 폭주 줄이기는 이번 목표가 아님 — 목표는 조회 성공.
- 시간 상한 10초 (지금 pyupbit 는 상한 없음 — 나빠지지 않음).

F2. `engine/reconciler_singleton.py` 1줄: `OrderReconciler(QueryUpbit(pyupbit.Upbit(ACCESS, SECRET)))`. OrderReconciler 본체·시험 mock 주입은 그대로.

F3. 늦은 확정의 감사 시각 — `engine/order_reconciler.py` `_finalize_order` 한 곳:
- `executed_at`(업비트 trades 실제 체결 시각, `_final_timestamps`)이 확정 처리 시각보다 120초 넘게 이르면 감사 행 `timestamp=executed_at`, 아니면 지금처럼 None(now). 보통 흐름(2초 안 확정)은 지금과 같은 값.
- **바이트 고정 파일을 일부러 바꿈(Fable 막음 2):** engine/order_reconciler.py 는 EMA·MACD 도 타는 공용 경로이고 바이트 고정 대상(FIXED_FILES_COMMIT=eaa417f)이다. `_finalize_order` 는 이미 AST 비교 제외 목록이라 AST 시험은 그대로.
- 기준 올림 절차(baseline_commits.py 14-21·40-59줄 규칙 · 1104-02 선례): ① 변경 커밋 → ② 기준 올림 커밋(FIXED_FILES_COMMIT 을 ①의 해시로, 메시지에 「eaa417f → <①>: 1204-01 늦은 확정 감사 시각」) → 둘을 함께 push. 주석에 「eaa417f 뒤 strategy_engine.py·engine_manager.py·live_loop.py 도 바뀌어 있어(EMA 경로 AST 비교로 통과) 기준이 함께 옮겨 감」을 적음.

F4. 배포 뒤 처리되는 옛 주문 4건(id 685~688)
- 엔진 재시작 때 load_inflight_from_db(engine_manager.py:461-465 · db.py:2211-2232)가 다시 불러와 새 조회로 확정 → orders FILLED/CANCELED · 감사 행 4개(실제 체결 시각). id 역순(688→685)으로 들어감.
- 매수 2건 체결 콜백은 전략 상태에 반영 안 됨(S11 · `_pending_split` 은 새 발주 때만 채워짐, 재시작 뒤 None).
- 확정 뒤 `update_position_from_balances` 는 지금 지갑 기준(db.py:2429-2456)이라 보유 표를 옛 값으로 되돌리지 않음.
- REQUESTED 가 0이 되므로 S14 의 JTO 앱 매수 감지·묶임 경고가 다시 켜짐.
- 별도 DB 수정 스크립트는 쓰지 않음.

## 3. 시험

- T1 감싸개: query string 으로 보내는지(body 없음), query_hash 가 주소 문자열과 같은지, 403 HTML·JSON 오류 응답(예: 주문 없음)·시간 초과·네트워크 예외에서 예외 없이 None 과 WARNING 1줄 · 200 이면 dict · cancel_order 도 같음, 키·토큰 미출력, 시간 초과 때 1건 지연 ≤ 상한.
- T2 감싸개 넘김: get_balances 등 다른 메서드는 원래 객체로 감.
- T3 늦은 확정 시각: executed_at 5분 전 → 감사 timestamp = executed_at, 2초 전 → None 경로(지금과 같음).
- T4 옛 매수 체결 늦게 들어옴: PULLBACK `_pending_split` 없음/다른 uuid, EMA `_pending_buy_uuid` 다름 → 분할 상태·position 안 바뀜.
- T5 싱글턴이 감싸개를 씀.
- T6 옛 주문 확정 때 notifier.send 0회.
- T7 REQUESTED BUY 확정 뒤 has_pending_bot_limit_buy 가 거짓.
- T8 옛 4건이 688→685 순으로 확정된 뒤(F3 적용) 「열린 매수」 조회(services/db.py:2146 · v2/api_read.py SQL_LAST_BUY)가 열린 매수 없음으로 읽음. F3 없으면 685 가 가장 최근 매수가 되어 「열린 매수 있음」으로 잘못 읽는 것이 F3 의 실제 까닭.
- 감사 시각을 고정해 둔 기존 원본 비교 시험이 F3 로 값이 달라지는지 게이트 결과를 따로 봄.
- 게이트: `bash scripts/regression_gate.sh` 전체 · NETGUARD 0 (시험은 바깥 연결 없음).

## 4. 배포 (따로 승인)

- 엔진(tradebot) 재시작 필요 → 조건: 업비트 지갑 JTO 보유·묶임 0 이고, 엔진 로그 마지막 PULLBACK 상태가 「청산 → 분할 상태 초기화」 뒤 새 「주문 접수」 없음. (orders 표 REQUESTED 4건은 이번에 정리될 대상이라 조건에서 뺌.) 이 조건은 배포 승인 요청 때 그 시각의 지갑 값·저널 끝 줄로 다시 읽어 붙임.
- 순서: ① `services/data/.investor_copy_off` 먼저 둠(투자자 사본 끔) ② 감사 DB 백업(600) ③ pull ④ tradebot 재시작(tradebot-v2 는 화면 파일 변경 없어 재시작 안 함 — 버전 줄만) ⑤ 확인 ⑥ 끄는 파일 지움.
- 버전 `pages/dashboard.py` 갱신(구버전 화면 버전은 엔진 재시작으로 바뀜).
- 배포 뒤 확인(journalctl -u tradebot): `empty info` 새 줄 0 · `[OR] final` 4줄(685~688) · `audit_trades inserted` 4줄 · 옛 주문 `[SPLIT-FILL] applied` 0 · 운영자 `[NOTIFY] sent` 옛 주문 관련 0(사본은 꺼 둔 동안이라 `[NOTIFY-COPY]` 로는 판정 안 함) · ERROR 0 · 429 0 · orders REQUESTED 0 · 1시간 관찰. 다음 실제 주문 1건에서 2초 안 확정 확인.
- 되돌리기: 앞 커밋으로 되돌리고 엔진 재시작(감사 행 4개는 남아도 사실 기록).

## 5. 바뀌는 것 · 바뀌지 않는 것

- 바뀌지 않음: 매매 판정·주문 넣기(core/trader.py)·전략 엔진·화면 파일.
- **바뀜(코드): 바이트 고정 공용 파일 engine/order_reconciler.py 의 `_finalize_order` 한 곳(늦은 확정 감사 시각) — EMA·MACD 도 타는 경로. 보통 흐름(2초 안 확정)은 지금과 같은 값.** 그 밖에 새 파일 services/upbit_query_client.py, engine/reconciler_singleton.py 1줄, 시험, baseline_commits.py.
- 바뀜(화면에 보임): 감사 로그 탭(시각 순)과 신버전 전체 거래 목록(v2/api_read.py:117 id 역순 — 옛 4행이 맨 위)에 12/01 뒤 거래 4행이 생김. 일일 요약은 orders requested_at·audit_trades timestamp 기준이라(F3 뒤) 12/01 매도는 이미 지난 기간이라 안 들어가고, 배포 시각 기준 기간 안의 것만 들어감. 매수 2건은 orders 에서 CANCELED(시장가 매수는 업비트 state=cancel)로 확정돼 요약 「취소」 칸에 잡힐 수 있음(주간 스크립트는 배포 전 읽기에서 확인). 투자자 통보 여부는 운영자가 정함(연락 원칙상 내부 개선이면 통보 안 함).

## 6. 남은 위험

- R0 배포 전까지 JTO 앱 매수 보호(Issue #17)가 꺼져 있음(S14) → 빠른 배포가 대책. 투자자는 11/30(JTO 앱 매도)·12/04(USDT 앱 매수)에 앱 거래를 했으므로 가능성이 낮지 않음. 또 지금은 봇 매수도 체결 반영(`[SPLIT-FILL]`)이 빠지고 약 3분(3분봉 1개) 뒤 `[POSITION-SYNC] 외부 매수 감지 → apply_entry`(진입가 = 업비트 평단)로 반영됨(12/01 09:24:11 → 09:27:11 · 12/04 00:21:10 → 00:24:11 확인). 분할 회차 반영이 빠진 것이 추가 분할 매수에 주는 영향은 확인하지 못함(눌림목 2회차 이상이 생기면 위험).
- R0-b 배포가 「보유 0」 조건 때문에 밀리면 공백이 길어짐 → 보유 중 재시작 선례(11/19 PULLBACK-RESTORE restored=True)가 있으므로, 보유 중 재시작 허용 여부는 배포 승인 요청 때 사용자에게 함께 물음.
- R1 업비트가 DELETE + query 도 거절하면 취소 경로는 여전히 실패. 지금 PULLBACK 은 시장가라 취소를 안 씀(EMA 현재가 매수만 씀). 실제 취소가 생길 때 로그로 확인.
- R2 403 반복이 IP 차단으로 커질 수 있음(S19 추정) → 빠른 배포가 대책.
- R3 옛 매도 2건 감사 행의 회차·평단 칸은 발주 때 meta 기준.
- R4 감사 행이 688→685 순으로 들어가 `estimate_bars_held_from_audit`(db.py:2184)가 다음 매수 전까지 옛 매수를 「최근 매수」로 봄 — 보유 0 때 배포라 영향 거의 없음.
- R5 업비트 공식 문서(https://docs.upbit.com/kr/reference/get-order, 12/04 Fable 확인)는 uuid 를 query 파라미터로 정함 → 주소 방식이 문서 방식. 변경 공지는 못 찾음. CloudFront 의 「GET + body → 403」 규칙과 같은지는 확인 못 해 원인으로 단정하지 않음. 한도 단위(IP/계정)는 미확인.
- 근거 보존: 시험 스크립트 or_probe.py·or_probe2.py 와 실행 출력 원문(probe-output-20261204.txt)을 계획 폴더 docs/plans/2026-12-04-order-lookup-fix/ 로 옮김(계획 승인 때). or_probe3.py(끝난 주문 취소 시험)는 자동 모드가 막아 실행하지 않았음 — 원문 파일에 그대로 적혀 있고 스크립트는 옮기지 않음.
