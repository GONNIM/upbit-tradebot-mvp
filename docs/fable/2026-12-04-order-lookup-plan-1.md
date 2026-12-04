# 질의: 1204-01 계획(업비트 주문 체결 조회를 주소 방식으로 바꾸기) 2판을 마쳤고, 사용자에게 계획 승인을 올리려 함

**지금 단계:** 계획
**다음에 하려는 일:** 사용자에게 계획 2판 승인을 요청한다. 승인되면 계획을 docs/plans/2026-12-04-order-lookup-fix/plan.md 로 옮기고 구현(F1~F4·시험 T1~T7·게이트) → verifier → Fable 구현 질의 → 커밋 승인 → 배포 승인 순서로 간다. 이번 질의에 구현·커밋·배포는 들어 있지 않다.

## 지금까지 확인한 사실
| # | 사실 | 확인/추정 | 근거 (명령·출력·파일 경로·웹 주소) |
|---|---|---|---|
| 1 | 12/01 09:24 부터 봇 주문 4건 체결 조회가 모두 빈 값, 경고 124,034줄 | 확인 | journalctl -u tradebot `empty info from get_order` |
| 2 | 11/29 23:30 까지는 같은 경로로 2초 안에 확정·감사 기록 | 확인 | journal 11/29 23:30:31~34 |
| 3 | 같은 uuid: 주소(query) 방식 200·state cancel·trades 1 / 요청 내용(body) 방식 403 text/html | 확인(PO 실행 출력 · verifier 는 재실행 못 함) | /private/tmp/claude-501/s/714046906120/scratchpad/or_probe.py · or_probe2.py |
| 4 | pyupbit 0.2.34(서버·로컬 같은 파일) get_order·cancel_order 가 body 로 보내고 get_order 는 예외를 삼켜 None | 확인 | pyupbit exchange_api.py:295-298·315-317·350-353 |
| 5 | 감사 로그에 12/01 뒤 봇 거래 4건 없음 · orders REQUESTED 4건(685~688) | 확인 | services/data/tradebot_mcmax33.db (sqlite3 -readonly) |
| 6 | 매매는 계속 돎(지갑 맞춤) | 확인 | journal [SELL]·[PULLBACK-STATE] |
| 7 | REQUESTED BUY 2건 때문에 JTO 앱 매수 감지(Issue #17 보호)·묶임 경고가 지금 꺼져 있음 | 확인 | services/db.py:815-819·842 · engine/order_reconciler.py:949-954 |
| 8 | 늦은 매수 체결 콜백은 전략 상태에 반영 안 됨(PULLBACK·EMA 모두 uuid 대조) | 확인 | core/strategy_engine.py:546-561 |
| 9 | 옛 주문 확정 때 즉시 알림 없음 · 일일·주간 요약 숫자만 바뀜 | 확인(코드) | verifier (g) |
| 10 | 엔진 재시작 때 REQUESTED 4건을 다시 불러와 새 조회로 확정함 | 확인 | engine_manager.py:461-465 · db.py:2211-2232 |
| 11 | DELETE + body 가 막히는지 | 추정 | 끝난 주문 취소 시험은 자동 모드가 막음 |
| 12 | 업비트 변경 공지·문서 원문의 요청 방식 | 못 찾음 | 웹 검색 12/04 |
| 13 | 403 반복이 IP 차단으로 커질 수 있음 | 추정 | — |
| 14 | verifier 1회 「고친 뒤 다시」(지적 10) → 2판 → 2회 「사용자 보고 가능」(권고 2 반영) | 확인 | 이 세션 |
| 15 | 사용자 12/04 「㉠ 고침」 | 확인 | 이 세션 |

## 물어볼 것
| # | 질문 | PO의 생각 |
|---|---|---|
| 1 | 감싸개(services/upbit_query_client.py) + 싱글턴 1줄 방식이 OrderReconciler 본체를 고치는 것보다 맞는가 | 맞다. 본체는 바이트 고정 대상이고 시험 mock 주입을 그대로 둘 수 있다. |
| 2 | F3(120초 넘게 늦은 확정이면 감사 시각을 실제 체결 시각으로)를 이번에 넣는 것이 맞는가, 아니면 범위를 넓히는가 | 넣는다. 안 넣으면 옛 4건이 배포 시각으로 기록돼 감사 로그가 틀린다. 보통 흐름은 지금과 같은 값. |
| 3 | 옛 4건을 DB 스크립트 없이 재시작 때 자연 확정에 맡기는 것이 안전한가 | 안전하다. 체결 콜백 uuid 대조(사실 8)·지갑 기준 보유 동기화·알림 없음(사실 9)으로 전략·보유·투자자에 영향 없음. 시험 T4·T6·T7 로 고정. |
| 4 | 배포 전까지 JTO 앱 매수 보호가 꺼진 위험(사실 7)을 빠른 배포 말고 따로 다룰 것이 있는가 | 투자자 연락 원칙(3종류)에 안 맞아 통보하지 않고, 운영자 보고와 빠른 배포로 대응. |

## 참고 파일
- /private/tmp/claude-501/s/714046906120/scratchpad/1204-01-plan.md (계획 2판 전문)
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/CLAUDE.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/.claude/context/project-rules.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/engine/order_reconciler.py
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/engine/reconciler_singleton.py
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/core/strategy_engine.py
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/services/db.py
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/tests/regressions/baseline_commits.py

---

# 답변: 1204-01 계획(업비트 주문 체결 조회를 주소 방식으로 바꾸기) 2판을 마쳤고, 사용자에게 계획 승인을 올리려 함 (1회째 · 12/04 12:26~12:40 Fable)

**판정:** 수정 후 진행
**이유:** 고치는 방향(주소 방식 감싸개 + 싱글턴 1줄 + 늦은 확정 시각)은 서버 실측과 업비트 공식 문서로 맞다고 확인했습니다. 다만 계획 F1 의 「지금과 같은 모양으로 돌려줌」이 코드와 다르고, 바이트 고정 파일을 바꿀 때의 승인 보고 표기가 빠져 있어 이 2건을 고친 뒤 올려야 합니다.

직접 확인: 사실 1(12:26 에 124,269줄 · JSONDecodeError 123,824줄) · 2 · 4(로컬) · 5 · 6 · 8 · 9 · 10 확인, 7 은 HTS 감지 건너뜀 경로만 확인(묶임 경고 쪽 못 읽음), 3 은 재실행 못 함(공식 문서 https://docs.upbit.com/kr/reference/get-order 에서 uuid 가 query 파라미터임을 확인), 서버 HEAD 16ee17b · 엔진 기동 커밋 eb79132 뒤 engine·core·services 변경 0줄.

## 질문별 답
| # | 질문 | 답 | 확신 정도 |
|---|---|---|---|
| 1 | 감싸개 + 싱글턴 1줄 | 맞음. OrderReconciler 가 쓰는 메서드는 get_order·cancel_order·get_balances·get_current_price 4개뿐. 오류 JSON 을 `{"error":…}` 로 돌려주면 다른 경로를 탐(고칠 것 1) | 높음 |
| 2 | F3 를 이번에 넣나 | 넣음. F3 없으면 688→685 순 삽입으로 685 가 「가장 최근 매수」가 되어 db.py 2146줄·v2 SQL_LAST_BUY 가 열린 매수 있음으로 읽음 | 높음 |
| 3 | 자연 확정에 맡겨도 안전한가 | 안전하다고 봄. uuid 대조·timeout_cancel 표식 없음. id 순 조회 4곳(db.py 850·2184·2821·3034)과 목록 순서는 보유 0 배포면 영향 작음. 묶임 경고 재개는 확인 못 함 | 보통 |
| 4 | 보호 공백 따로 다룰 것 | 빠른 배포·운영자 보고 외 안전한 임시 조치 없음. DB 손수정은 위험이 더 큼. 투자자 앱 거래 이력(11/30·12/04)과 봇 매수가 약 3분 뒤 외부 매수 감지로 반영되는 점을 보고에 적을 것 | 보통 |

## 고쳐야 할 것
| # | 중요도 | 무엇을 | 왜 | 확인 |
|---|---|---|---|---|
| 1 | 막음 | F1 오류 때 돌려줄 값을 정하고 T1 에 넣음 | `{"error":…}` 면 `_handle` 이 2초마다 ERROR · 대기 목록 유지 → 「ERROR 0」 과 부딪힘 | pyupbit errors.py 161 · request_api.py 97-111 · order_reconciler.py 370-378 |
| 2 | 막음 | 승인 요청·5절에 바이트 고정 공용 파일 변경과 기준 올림 절차(변경 커밋 → 기준 올림 커밋 · 함께 push · 「옛 → 새: 사유」) | baseline_commits.py 14-21·41 규칙 | baseline_commits.py · HANDOFF 1104-02 선례 |
| 3 | 권고 | 시험 추가: 688→685 확정 뒤 「열린 매수」 조회 None · 기존 원본 비교 시험 영향 따로 봄 | F3 까닭 고정 | regression_gate |
| 4 | 권고 | S10 「3봉 뒤」 재확인 · R0 에 POSITION-SYNC 외부 매수 감지 반영 | 09:24:11→09:27:11 · 00:21:10→00:24:11 | journal POSITION-SYNC |
| 5 | 권고 | 5절 요약 문장 고침 | 일일 요약은 requested_at·timestamp 기준, 매수는 CANCELED 로 「취소」 칸 가능 | /root/daily_digest_tradebot.sh 38-57 |
| 6 | 권고 | S7·R5 공식 문서 반영 · 시험 스크립트·출력 원문 계획 폴더 보존 · CloudFront 원인 단정 금지 | 근거 보존 | 계획 폴더 |
| 7 | 권고 | 보유가 생겨 조건이 안 맞을 때의 길 | 11/19 보유 중 재시작 선례 · 배포 승인 때 사용자 결정 | HANDOFF 12줄 |

## 사용자에게 물어야 할 것
- 없음 (보유 중 재시작 허용 여부는 배포 승인 요청 때)

## PO 반영 (12/04 · 계획 3판)
- 막음 1: F1 — 성공이면 dict, 그 밖의 모든 실패는 None(지금 pyupbit 와 같은 경로). cancel_order 도 같음.
- 막음 2: F3·5절 — 바이트 고정 공용 파일 변경 명시 · 기준 올림 2커밋 절차.
- 권고 3~7 모두 반영(T8 · S10/R0 실측 09:27:11 POSITION-SYNC 확인 · 5절 요약 문장 · R5 공식 문서·근거 파일 probe-output-20261204.txt · R0-b 보유 중 재시작은 배포 승인 때 묻기).

---

# 다시 묻기 (2회째): 막음 2건을 고친 3판이 계획 승인 요청에 올려도 되는가

**지금 단계:** 계획 · **다음에 하려는 일:** 1회째와 같음.
- 계획 3판: /private/tmp/claude-501/s/714046906120/scratchpad/1204-01-plan.md (F1 셋째·넷째 줄 · F3 · 3절 T8 · 5절 · 6절 R0·R0-b·R5)
- 근거 원문: /private/tmp/claude-501/s/714046906120/scratchpad/probe-output-20261204.txt

# 답변 (2회째 · 12/04 Fable)

**판정:** 진행
**이유:** 3판은 1회째 막음 2건을 모두 풀었고, 새 막음은 없습니다. 권고 3건만 남았습니다.

| # | 질문 | 답 | 확신 |
|---|---|---|---|
| 1 | 막음 2건이 풀렸나 | 풀림 — F1 반환값, F3·5절 고정 파일 변경 표기·기준 올림 절차가 코드·규칙과 맞음 | 높음 |
| 2 | 새 막음 | 없음 | 보통 |
| 3 | 승인 요청에 올려도 되나 | 됨. 「공용 고정 파일 변경」과 「보유 중 재시작은 배포 승인 때 묻기」를 보이게 적을 것 | 높음 |

고쳐야 할 것(모두 권고): ① S18 끝 문장을 5절과 맞춤 ② T1 「정해진 값」→ None, JSON 오류 응답도 None 시험 ③ or_probe3.py 미실행을 근거 파일과 함께 남김.
확인 못 함: 출력 재실행(업비트 호출 금지) · `_has_pending_sell` 묶임 경고 재개 · 주간 요약 스크립트.
사용자에게 물어야 할 것: 없음.

## PO 반영 (12/04)
- 권고 ①②③ 모두 계획 3판에 반영함.
