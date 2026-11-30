# 질의: 1130-01·02 구현·시험·실측·verifier 를 마쳤고, 다음은 사용자 커밋 승인 요청입니다

**지금 단계:** 구현
**다음에 하려는 일:** 사용자에게 커밋 승인을 요청합니다. 승인되면 pages/dashboard.py 버전을 갱신하고, 1130-01(종목 보이기)과 1130-02(저장으로 종목 바꾸기)를 따로 커밋해 feat/1130-01 을 push 합니다(main 합치기·배포는 따로 승인). 계획 문서는 docs/plans/2026-11-30-ticker-change/plan.md 로 옮겨 함께 커밋합니다(사용자 승인 때 함께 묻습니다).

## 지금까지 확인한 사실
| # | 사실 | 확인/추정 | 근거 (명령·출력·파일 경로·웹 주소) |
|---|---|---|---|
| 1 | engine/·core/·services/·app.py·pages/ 무변경 | 확인 | `git status --short -- engine core services app.py pages` 빈 출력 (verifier) |
| 2 | 게이트 통과: Py v2 611 · JS 268 · 회귀 1554/1554 · NETGUARD 0 · 종료 0 | 확인 | PO 가 고친 뒤 다시 실행 · /private/tmp/claude-501/-Users-gonnim-Project-MVP-Source-upbit-tradebot-mvp/00764b2f-231c-4ab0-931b-c5c5f582d57f/scratchpad/gate_out2.txt |
| 3 | verifier 구현 검증 「사용자 보고 가능」 · 주장 8개 확인 · 막음 0 · 권고 6 | 확인 | verifier 보고(11/30 14시대) |
| 4 | 실계좌 엔진 돎 = 생존 파일 running[user] AND engine_status.last_mode == LIVE · last_mode 는 start_engine 마다 갱신(engine/engine_manager.py:469-471) · 켜는 길 셋 모두 start_engine | 확인 | verifier 코드 추적 · v2/ticker_change.py:69-79 |
| 5 | 최솟값 계산에서 빼는 행 = services/db.py:2503-2509 와 같음 | 확인 | v2/ticker_change.py:37-43 · 시험 test_sync_skip_rule_matches_services_db |
| 6 | 브라우저 실측 26항목(412px·1280px) 모두 종목 보임 · 그림은 커밋 제외 | 확인(모의 화면만) | /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/outputs/1130-ticker-change/raw/ · verifier 가 4장 직접 열람 |
| 7 | verifier 권고 2(B2-1 못 읽으면 통과)는 PO 가 고침 — 못 읽으면 409 ticker_unknown · 화면 문구 「종목 바꾸기를 확인하지 못했습니다…」 · 시험 1개 추가 | 확인 | v2/api_write.py `_ticker_change_block` · v2/static/save.js BLOCK_CODES · tests/v2/test_ticker_change_1130.py test_apply_saved_ticker_unreadable_409 |
| 8 | 남은 틈: 「저장만 하기」로 새 종목 저장 → 「기존 전략으로 복귀」 → 「백테스터 규칙으로 전환」 경로는 이번 확인이 안 걸림. 실계좌는 엔진이 새 종목을 직접 막음(strategy_switch.py:651-665), 모의만 틈 | 확인 | verifier 지적 1 · PO 결정: 남은 위험으로 적고 다음 작업(되돌리기 쉬움) |
| 9 | 남은 위험: R7 동기화 1단계 중간 예외 때 한 주기 보유 0 으로 보임 · 3분 안 앱 매수 · last_mode 기록 실패 때(그래도 3분 검사가 막음) · 실계좌 화면 미실측 | 확인(코드) | 계획 6절 · verifier 지적 4·5 |
| 10 | 1130-01 과 1130-02 가 save.js·app.js·ops.js 한 파일에 섞여 있어 따로 커밋하려면 부분 스테이징이 필요 | 확인 | verifier 대응표 |
| 11 | UI 변경 브리핑: 지운 문구 symbolWarning · 바뀐 줄(보유 없음·6값 줄·강제 매수·매도 문구·마지막 저장 줄·엔진 종목 줄) · 새 단추(숫자만 적용)·한 번 더 확인 · 240초 대기 · 종목 바뀜 상태에서 봉 단위 경고 대신 「봉 단위 n분 → m분」 · 막힘 상태에서 저장만 하기도 막힘 · EMA 사용자도 백테스터 위 줄에 「저장한 종목 … · 숫자만 적용」이 보일 수 있음 · 접힘 변화 없음 | 확인 | 구현 보고 · verifier 지적 6 |

## 물어볼 것
| # | 질문 | PO의 생각 |
|---|---|---|
| 1 | 이 상태로 사용자에게 커밋 승인을 요청해도 되는가? | 막음 0 · 게이트 통과 · 엔진 무변경이라 된다고 봄 |
| 2 | 사실 8 의 모의 전환 경로 틈을 남긴 채 커밋해도 되는가? | 실계좌는 엔진이 막고 모의는 실자산 무관이라 남은 위험으로 알리고 다음 작업으로 둔다 |
| 3 | 두 일을 부분 스테이징으로 나눠 커밋하는 것이 위험을 늘리지 않는가? 차라리 한 커밋으로 묶는 편이 나은가? | 나누다 어긋날 위험이 있으면 한 커밋 + 메시지에 두 일을 나눠 적는 것도 받아들일 수 있다고 봄. 각 커밋에서 게이트를 다시 돌려 확인한다면 나눔 |
| 4 | 사실 11 의 「EMA 사용자에게도 숫자만 적용 줄이 보임」은 고쳐야 하는가? | EMA 사용자에게는 문구가 정확하지 않음. 지금 투자자는 PULLBACK 이라 영향은 없지만, 배포 전 고칠지 판단을 구함 |

## 참고 파일
- /private/tmp/claude-501/-Users-gonnim-Project-MVP-Source-upbit-tradebot-mvp/00764b2f-231c-4ab0-931b-c5c5f582d57f/scratchpad/ticker-plan.md (계획 4판)
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/fable/2026-11-30-ticker-change-plan-1.md (계획 질의 2회)
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/v2/ticker_change.py · /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/v2/api_write.py · /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/v2/static/save.js · /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/v2/static/bt_ui.js
- 저장소 git diff (가지 feat/1130-01)
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/CLAUDE.md · /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/.claude/context/project-rules.md

---

# 답변 (1회째)

**판정:** 진행
**이유:** 게이트를 직접 다시 돌려 통과(Py v2 611 · JS 268 · 회귀 1554/1554 · NETGUARD 0 · 종료 0)했고, 엔진·core·services 무변경과 새 확인 코드가 계획 4판과 맞는 것을 변경분에서 직접 봄. 남은 것은 모두 권고. 확인 못 함: verifier 원문 · 실측 그림 · 서버.

## 질문별 답 (요지)
| # | 답 | 확신 |
|---|---|---|
| 1 | 커밋 승인 요청해도 됨. 저장·미리 읽기·적용 요청 세 곳이 같은 check_change. 승인 요청서에 남은 위험 4가지와 실계좌 화면 미실측을 그대로 적을 것 | 높음 |
| 2 | 됨. 실계좌는 엔진이 전환 대상 종목을 직접 확인(strategy_switch.py:651). 엔진 기동은 저장본을 읽지 않음(pullback_params.py:352-382). 남은 일 표에 적어 잊히지 않게 | 보통 |
| 3 | 한 커밋 권함(부분 스테이징 불가 환경 · A5 가 1130-02 에 기댐 · 함께 배포). 메시지에 두 일을 나눠 적음 | 높음 |
| 4 | 커밋 전에 고치기 권함(EMA 사용자에게 「숫자만 적용」은 틀린 글). 막음은 아님 | 보통 |

## 고쳐야 할 것 (모두 권고)
1. savedTickerNote 문구를 전략에 맞게 → PO 가 「(시험한 종목 X 아님)」으로 바꿈 · JS 268 통과
2. 한 커밋 · 새 파일 4개와 질의서 스테이징 확인 · 명령 묶지 않음
3. 커밋 직전 버전 갱신 · 「구 → 신」 보고 · 갱신 뒤 게이트 다시
4. 승인 요청서 UI 브리핑에 「종목이 바뀌는 상태의 저장만 하기는 한 번 더 묻지 않고 새 종목을 저장본에 씀(엔진 종목은 그대로, 결과 글이 알림)」
5. HANDOFF 엔진 경로 시험 수 → 실행 결과 `Ran 25 tests` (함수 13 × 모의·실계좌, 실계좌 전용 1) 로 맞춤
6. 모의 전환 경로 틈을 남은 일 표에 → 승인 전 제안이라 번호 없이 ㉠ 으로 사용자에게 올림(규칙 [4])
7. 배포 승인 전 서버 읽기: account_positions 최솟값·최댓값 차이 · 동기화가 다시 쓰지 않는 행 · engine_status.last_mode

## 사용자에게 물어야 할 것
- 커밋 승인 · 계획 문서를 docs/plans/2026-11-30-ticker-change/plan.md 로 옮겨 함께 커밋할지.
