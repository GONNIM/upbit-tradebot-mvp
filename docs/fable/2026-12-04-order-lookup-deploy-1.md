# 질의: 1204-01 배포 승인 요청을 사용자에게 올려도 되는가

**지금 단계:** 배포 준비(배포 승인 요청 직전)
**다음에 하려는 일:** 사용자에게 배포 승인 요청서(deploy-request-20261204-1204-01.md 8절 (가)~(마))를 올린다. 승인되면 Claude 가 deploy-1204.sh 를 A pre(서버: 정지선 · 투자자 사본 끄는 파일 · 감사 DB 백업) → B push(로컬: `git push origin 0d0b1de:main` 빨리 감기만) → C go(서버: ff-only · import 확인 · 3분 봉 경계 피해 tradebot 만 재시작 · 확인 12항목 · 끄는 파일 지움) 순으로 실행하고 단계마다 출력을 읽고 보고한다. 요청서·스크립트·HANDOFF 문서 변경은 배포 뒤 기록 커밋에 묶는다.

## 지금까지 확인한 사실
| # | 사실 | 확인/추정 | 근거 |
|---|---|---|---|
| 1 | 배포 대상 0d0b1de(fix/1204-01, push 됨) = c585681 변경 + 기준 올림. origin/main 78c966b 는 조상(빨리 감기 가능) | 확인 | verifier 1회 주장 14 |
| 2 | 16ee17b→0d0b1de 런타임 변경은 engine 2 · services 새 1 · dashboard 버전뿐, v2/ 0 → tradebot-v2 재시작 불필요 | 확인 | verifier 주장 15 |
| 3 | 서버 HEAD 16ee17b · 추적 변경 0 · 버전 1451 · tradebot 11/25 기동 NRestarts 0 · .env/secrets 600 · 끄는 파일 없음 | 확인(12/04 13:20~13:3x) | 요청서 2절 · verifier 1~6 |
| 4 | 봇 JTO 보유·묶임 0 · 눌림목 회차·수량·대기 0 · 마지막 눌림목 줄 02:12 청산 · REQUESTED 는 685~688 정확히 4건 | 확인(13:27) | verifier 7·9~11 |
| 5 | 지금도 1시간에 empty info 약 1,600줄 · ERROR 0 · 429 0 | 확인 | verifier 12 |
| 6 | 업비트 문서: Exchange 한도 포켓 단위 default 초당 30 · cancel-order 「쿼리 파라미터 형식만 지원」 | 확인(12/04 13:23 · verifier curl) | 요청서 7절 |
| 7 | 서버 PyJWT 2.10.1(str 토큰) | 확인 | verifier 22 |
| 8 | QueryUpbit 자체로는 서버에서 조회해 본 적 없음(같은 방식 조사 스크립트는 200) | 확인 | 요청서 R9 |
| 9 | 스크립트: 정지선 실패면 바꾼 것 없이 멈춤 · 끄는 파일 재시작 전 · 백업 600 · mode=ro+timeout · push 는 --force 없음 · 23~28 실패면 checkout 16ee17b 후 재시작 없이 멈춤 · 기동 실패면 자동 되돌림 1회 · 확인 다르면 되돌리지 않고 끄는 파일 둔 채 멈춤 · journal `_PID --since 재시작 시각` · heredoc 0 · 키 출력 0 | 확인 | verifier 1회(고친 뒤 다시) → 2회 「승인 요청 가능」 · bash -n |
| 10 | mode=ro 백업은 서버 작은 WAL DB 로 rc=0 확인, 1.1GB 실 DB 로는 미시험 | 확인/추정 | verifier 2회 |
| 11 | 취소(DELETE) 경로는 실제 업비트로 미시험, 지금 눌림목은 시장가라 취소 안 씀 | 확인 | 요청서 R1 |
| 12 | 옛 매수 2건 늦은 체결 콜백은 전략 상태를 바꾸지 않음 | 확인(코드) | verifier 17 · core/strategy_engine.py 543~560 |

## 물어볼 것
| # | 질문 | PO의 생각 |
|---|---|---|
| 1 | 이 요청서·스크립트로 배포 승인을 요청해도 되는가(사실·위험 누락) | 된다 |
| 2 | 정해 받을 것 (가) 승인 (나) 보유 중 재시작 no 권고 (다) 투자자 통보 안 함 권고 (라) 승인 즉시 (마) 중간 멈춤 때 끄는 파일 지우기는 사용자 결정 — 빠진 결정이 있는가 | 없다 |

## 참고 파일
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/specs/v2-dashboard/deploy-request-20261204-1204-01.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/plans/2026-12-04-order-lookup-fix/plan.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/CLAUDE.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/.claude/context/project-rules.md

---

# 답변 (1회째 · Fable)

# 답변: 1204-01 배포 승인 요청을 사용자에게 올려도 되는가

**판정:** 수정 후 진행
**이유:** 서버 상태·코드·업비트 문서는 질의서와 맞습니다. 다만 배포 스크립트의 「3분 봉 경계 피하기」가 실측으로는 지켜지지 않습니다. 봉 경계 창을 잡은 뒤에 도는 보유 확인이 약 80초 걸려, 재시작이 봉 경계와 겹칠 수 있습니다.

## 직접 확인한 것 (12/04 13:38~13:41 KST)
| # | 질의서 사실 | 결과 | 근거 |
|---|---|---|---|
| 1 | 빨리 감기 가능 | 맞음 | 로컬 `git fetch` 뒤 origin/main 78c966b · origin/fix/1204-01 0d0b1de · `merge-base --is-ancestor` 통과 |
| 2 | 런타임 변경 범위 | 맞음 | `git diff --stat 16ee17b 0d0b1de` 23파일. engine 2 · services 새 1 · pages/dashboard.py 버전 1줄 · v2/ 0 |
| 3 | 서버 상태 | 맞음 | SSH 읽기 13:38:34. HEAD 16ee17b · 추적 변경 0 · 버전 1451 · tradebot 기동 11/25 14:37:47 NRestarts 0 · .env·secrets.toml 600 · .env 사본 0 · 끄는 파일 없음 |
| 4 | 보유·미체결 | 맞음 | 같은 읽기. REQUESTED 는 685~688 4건뿐 · pullback_state 0/0.0/0 · 지갑 JTO 0.0/0.0 · 지갑 사본 나이 5초 · 마지막 눌림목 줄 12/04 02:12:12 청산 · 감사 마지막 id 1565 |
| 5 | empty info 계속 · ERROR 0 | 맞음 | 최근 10분 empty info 264줄 · 최근 60분 ERROR·CRITICAL·Traceback 0 |
| 6 | 업비트 문서 | 맞음 | WebFetch 13:40. https://docs.upbit.com/kr/reference/cancel-order 는 400 예시에 「이 API는 쿼리 파라미터 형식의 요청만 지원합니다」와 `QUERY_PARAMETER_NOT_SUPPORTED` 를 적음. https://docs.upbit.com/kr/reference/get-order 는 uuid 가 query 파라미터 · default 그룹 초당 30회 |
| 7 | PyJWT 2.10.1 | 맞음 | 서버 venv `jwt.__version__` 2.10.1 · requests 2.32.4 |
| 8 | 조회 방식 시험 | 맞음 | `/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/plans/2026-12-04-order-lookup-fix/probe-output-20261204.txt` 에 주소 방식 200 · body 방식 403 |
| 9 | 스크립트 동작 | 한 곳 다름 | 아래 「고쳐야 할 것」 1번. 나머지(정지선 · 끄는 파일 · 백업 600 · mode=ro · --force 없음 · 출구 23~28 checkout · 자동 되돌림 1회 · heredoc 0 · 키 출력 0)는 스크립트 줄로 맞음 |
| 10 | 1.1GB 실 DB 백업 미시험 | 확인하지 못함 | 서버 쓰기라 돌려 보지 않았습니다. 11/25 백업 파일(1,142,980,608바이트 · 600)이 남아 있고 디스크 여유는 18G 입니다 |
| 11 | 취소 경로 미시험 | 맞음 | probe-output 에 「or_probe3 실행하지 않음」 |
| 12 | 옛 매수 늦은 체결 콜백 | 맞음 | `/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/core/strategy_engine.py` 543~560. 재시작 뒤 `_pending_split`·`_pending_buy_uuid` 가 비어 있어 두 갈래 모두 건너뜀 |
| 추가 | 기동 줄 기대값 | 맞음 | 11/25 기동 journal 에 `[NOTIFY-COPY] off reason=파일` · `[OR] recovered pending: 0` · `[BOOT-RESUME] success`(7.3초) · `[PULLBACK-RESTORE] 결과 restored=False reason=flat` 이 있고, 그 4분 동안 ERROR·429 는 0줄 |
| 추가 | 파일 바뀜 감시 | 맞음 | 서버 `.streamlit/config.toml` 의 `fileWatcherType = "none"`. 받기와 재시작 사이에 새 코드가 저절로 읽히지 않습니다 |

## 질문별 답
| # | 질문 | 답 | 확신 정도 (높음·보통·낮음) |
|---|---|---|---|
| 1 | 이 요청서·스크립트로 배포 승인을 요청해도 되는가 | 아래 1번을 고친 뒤에는 됩니다. 사실 누락은 없고, 위험 R6(재시작 순간 봇 주문)의 「막는 것」이 지금 스크립트로는 성립하지 않습니다 | 높음 |
| 2 | 정해 받을 것 (가)~(마)에 빠진 결정이 있는가 | 없습니다. 다만 (가)의 승인 범위에 「ssh 연결이 중간에 끊기면 읽기만 하고 멈춘 뒤 보고」를 한 줄 넣기를 권합니다 | 보통 |

## 고쳐야 할 것
| # | 중요도 (막음·권고) | 무엇을 | 왜 | 어떻게 확인하는지 |
|---|---|---|---|---|
| 1 | 막음 | `/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh` 180~183줄: `wait_window` 뒤의 `hold_check` 가 재시작을 봉 경계 쪽으로 밀어냅니다. 느린 journal 읽기는 봉 경계 창을 기다리기 전에 하고, 창을 잡은 뒤에는 빠른 DB 확인(pullback_state · 지갑 · 새 미체결)과 짧은 journal 읽기(예: 최근 10분의 「시장가 주문 접수」)만 하십시오. `systemctl restart` 바로 앞에서 시계가 아직 창 안(분%3==1, 또는 정한 상한 초)인지 다시 보고, 벗어났으면 다음 창을 기다리게 하십시오. 64~65줄의 같은 journal 읽기 2번은 1번으로 줄이십시오. `revert` 단계(121~123줄)도 같은 원칙으로 맞추십시오 | `hold_check` 는 7일 치 journal 을 2번 읽습니다. 서버에서 1번 읽기가 40초 걸렸습니다(13:40 실측 · 7일 치 1,500,717줄 · 1번 측정). 창은 분%3==1 의 5~45초에 열리므로, 80초 뒤 재시작은 분%3==2 의 25초부터 다음 봉 경계 뒤 5초 사이에 떨어집니다. 봇 주문은 경계 뒤 약 10초에 나가므로, 엔진이 경계에서 꺼져 있거나 주문 직전에 꺼질 수 있습니다. 요청서 R6 과 3절 ⑤의 「봉 경계를 피해 … 바로 재시작」과 다릅니다 | 고친 뒤 `bash -n` 통과. 서버에서 읽기만으로 「창 잡은 뒤 ~ 재시작 직전」 구간의 명령 시간을 재서 10초 안인지 확인. verifier 재검증(프로젝트 CLAUDE.md 「에이전트 운용」) 뒤 요청서 3절 ⑤ · R6 · 소요 시간 글을 맞춤 |
| 2 | 권고 | A·C 단계 ssh 명령에 `-o ServerAliveInterval=30` 을 넣고, 연결이 끊겼을 때의 순서를 요청서 5절에 한 줄 적으십시오(읽기만: 서버 HEAD · 끄는 파일 · tradebot 기동 시각 · REQUESTED 수를 본 뒤 멈추고 보고) | C 단계는 최대 15분 동안 한 연결로 돕니다. 받기(ff) 뒤 재시작 전에 끊기면 디스크는 새 코드, 엔진은 옛 코드인 채 남습니다. 그 상태로 `go` 를 다시 돌리면 정지선(출구 10)에서 멈추므로 바뀌는 것은 없지만, 손으로 정리할 순서가 글에 없습니다 | 요청서 5절에 그 줄이 있는지 봄 |
| 3 | 권고 | 요청서 3절의 「verifier 1회(12/04 13:40)」 시각과, 근거 절의 「아직 안 한 것: verifier 의 배포 요청 검증 · Fable 배포 질의」 줄을 지금 상태로 고치십시오 | 서버·맥 시계가 13:38 일 때 이미 13:40 으로 적혀 있었습니다. 근거 절은 3절(verifier 1회·2회 끝)과 서로 다릅니다 | 요청서를 다시 읽음 |
| 4 | 권고 | 194줄의 기동 줄 출력에서 `[PULLBACK-RESTORE] 결과` 는 옛 주문 확정 기다림(198~202줄) 뒤에 한 번 더 찍으십시오 | 11/25 기동에서 이 줄은 `[BOOT-RESUME] success` 2초 뒤에 나왔습니다. 지금 위치에서는 빠질 수 있습니다(확인 항목 4번은 출력만이라 판정에는 영향 없음) | 스크립트 줄 순서를 봄 |
| 5 | 권고 | 요청서 R3 에 「옛 주문 4건의 orders 행 current_krw·current_coin 칸은 확정 순간(12/04) 잔고로 적힘」을 덧붙이십시오 | `_finalize_order` 가 확정할 때 그 순간 잔고를 읽어 적습니다(`/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/engine/order_reconciler.py` 608~636줄). 12/01 주문 행에 12/04 잔고가 들어갑니다. 매매 판정에는 쓰이지 않습니다 | 배포 뒤 orders 685~688 행을 읽음 |
| 6 | 권고 | 배포 뒤 기록 커밋에 스크립트를 넣을 때 `git add -f` 가 필요합니다 | `.gitignore` 39줄 `*.sh` 에 걸립니다(`git check-ignore -v` 확인). 11/30 스크립트는 추적되고 있습니다. project-rules 「push 전 스테이징 확인」 사례와 같은 모양입니다 | 커밋 전 `git status` 로 스테이징 확인 |

## 사용자에게 물어야 할 것
- 없음 (요청서 8절 (가)~(마)는 1번을 고친 요청서로 그대로 올리면 됩니다.)


## PO 반영 (12/04 13:4x~13:5x)
- 막음 1: hold_check 의 7일 journal 읽기를 1번(LASTLINE)으로 줄이고, 정지선(봉 경계 창 기다리기 전)에서만 부름. 새 hold_fast(DB 지갑 사본 나이 ≤180초 · pullback · 지갑 · 새 미체결 + journal 최근 10분 「시장가 주문 접수」 0) · in_window · ready_to_restart(창 기다림 → hold_fast → `systemctl restart` 바로 앞 in_window 재확인 → 벗어나면 다음 창, 최대 3번 · 반환 0/1/2). go ⑤(1→exit 27 checkout, 2→exit 28 checkout)·revert(0 아니면 exit 11) 모두 사용. 서버 실측(읽기 전용 13:43): hold_fast 명령 묶음 0.026초. verifier 3회째 「승인 요청 가능」(자동 되돌림만 창을 안 봄 — 기동 실패 때라 허용, 지난 판과 같음).
- 권고 2~6: ssh `-o ServerAliveInterval=30` · 요청서 5절 ssh 끊김 순서(「새 코드 · 옛 엔진」 표기) · 요청서 시각·근거 절 고침 · `[PULLBACK-RESTORE] 결과` 확정 기다림 뒤 다시 출력 · R3 보충 · 기록 커밋 때 스크립트 `git add -f`.

# 다시 묻기 (2회째): 막음 1 을 반영한 스크립트·요청서로 배포 승인 요청을 올려도 되는가

---

# 답변 (2회째 · Fable)

# 답변: 막음 1 을 반영한 스크립트·요청서로 배포 승인 요청을 올려도 되는가

**판정:** 진행
**이유:** 1회째 막음 1(봉 경계 창 뒤의 느린 확인)이 스크립트에서 고쳐졌고, 창 안에서 도는 명령 묶음은 서버 실측 0.03초입니다. 남은 것은 권고뿐입니다.

## 직접 확인한 것 (12/04 13:44~13:45 KST)
| # | 무엇 | 결과 | 근거 |
|---|---|---|---|
| 1 | 7일 journal 읽기는 1번, 창 기다리기 전에만 | 맞음 | `/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh` 65줄(1번) · `hold_check` 호출은 152줄(revert)과 172줄(정지선)뿐이고 둘 다 `ready_to_restart` 앞 |
| 2 | 창 안에서는 빠른 확인만 | 맞음 | 79~93줄 `hold_fast`: DB 조회 4개 + 최근 10분 journal. 지갑 사본 나이 · 새 미체결 · 눌림목 · 지갑 · 최근 10분 주문 접수를 봄. `$TK` 는 앞선 `hold_check` 가 채움 |
| 3 | 재시작 바로 앞 창 재확인 | 맞음 | 107~115줄 `ready_to_restart`: 창 기다림 → `hold_fast` → `in_window` 다시 봄 → 벗어나면 다음 창(최대 3번). 반환 1은 출구 27, 2는 출구 28 이고 둘 다 `git checkout 16ee17b` 뒤 재시작 없이 멈춤(213~215줄). revert 는 0 이 아니면 출구 11(153~154줄) |
| 4 | 창 안 명령 시간 | 맞음 | 서버 읽기 13:44:42. 최근 10분 journal grep 1번 + sqlite 조회 4번 = 0.032초. 창은 5~45초라 재시작은 늦어도 분%3==1 의 46초 무렵이고, 다음 봉 경계까지 약 74초 남습니다(11/25 기동은 7.3초) |
| 5 | 문법 · heredoc | 맞음 | `bash -n` 통과. 스크립트에 heredoc 없음 |
| 6 | 권고 반영 | 맞음 | ssh `-o ServerAliveInterval=30`(7·11·13줄) · `[PULLBACK-RESTORE] 결과` 다시 출력(238줄) · 요청서 5절 ssh 끊김 순서 · R3 보충 · R6 글 · 소요 시간(최대 약 20분) · 근거 절 「검증」 줄 |
| 7 | 서버 상태 | 그대로 | 13:44:42 HEAD 16ee17b · 끄는 파일 없음 · tradebot 기동 11/25 14:37:47 · 최근 10분 주문 접수 0 |
| 8 | verifier 3회째 「승인 요청 가능」 | 확인하지 못함 | 그 출력 파일을 받지 못했습니다. 위 1~5는 제가 스크립트 줄과 서버 실측으로 따로 확인했습니다 |

## 질문별 답
| # | 질문 | 답 | 확신 정도 (높음·보통·낮음) |
|---|---|---|---|
| 1 | 막음 1 을 반영한 스크립트·요청서로 배포 승인 요청을 올려도 되는가 | 됩니다. 요청서 8절 (가)~(마)를 그대로 올리십시오 | 높음 |

## 고쳐야 할 것
| # | 중요도 (막음·권고) | 무엇을 | 왜 | 어떻게 확인하는지 |
|---|---|---|---|---|
| 1 | 권고 | 요청서 3절과 근거 절 「검증」 줄에 verifier 3회째(막음 1 고친 뒤 재검증) 결과를 한 줄 적으십시오 | 지금 요청서에는 verifier 2회까지만 있습니다. 이 파일 「PO 반영」에는 3회째가 적혀 있어 두 글이 다릅니다 | 요청서 `/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/specs/v2-dashboard/deploy-request-20261204-1204-01.md` 43~44줄 · 120줄을 다시 읽음 |
| 2 | 권고 | 요청서 3절 ⑤의 글을 스크립트 순서대로 고치십시오(「창 기다림 → 빠른 확인 → 창 재확인 → 바로 재시작」) | ⑤ 본문은 아직 「봉 경계를 피해 보유 조건 한 번 더 → 바로 재시작」으로만 적혀 있습니다. 같은 절 아래 Fable 1회 줄에 설명이 있어 뜻은 통합니다 | 요청서 3절을 다시 읽음 |
| 3 | 권고 | 자동 되돌림(기동 실패 때 `do_revert`)은 봉 경계 창을 보지 않는다는 것을 요청서 5절 첫 줄에 적으십시오 | 엔진이 이미 꺼진 상태라 바로 되돌리는 것이 맞습니다. 다만 사용자가 읽는 글에는 그 예외가 없습니다 | 요청서 5절을 다시 읽음 |

## 사용자에게 물어야 할 것
- 없음
