# Fable 질의 — 1204-03 진행 중 기록 커밋·push (/wrap-up) · 1회

## 묻는 것
사용자가 /wrap-up 을 보냈다. 아래 범위로 커밋·push 해도 되는가.

## 지금까지 확인한 사실
| # | 사실 | 확인/추정 | 근거 |
|---|---|---|---|
| 1 | 저장소는 공개(PUBLIC)다 | 확인 | `gh repo view --json visibility` |
| 2 | 가지 fix/1204-01 은 원격보다 2커밋 앞섬(c9a8c06 1204-01·02 기록 · 9ea4f5b 1204-02 투자자 ver13 원본 폴더 .gitignore) — 앞 세션에서 커밋, push 안 됨 | 확인 | `git log origin/fix/1204-01..HEAD` |
| 3 | 고친 파일 2: HANDOFF.md(1204-03 행 추가·현재 상태 · 1204-02 행 2→3) · investor-notice-log.md(26행: 사용자가 보낸 대조 PDF 기록) | 확인 | `git diff` |
| 4 | 새 Fable 기록 8개 docs/fable/2026-12-0[45]-binance-*.md — 비밀값·이메일·UID 시그니처 검색 0건 | 확인 | grep(sk- · eyJ · ghp_ · AKIA · @gmail · @naver · UID · password) |
| 5 | docs/outputs/1204-binance-futures-practice/ 는 투자자 Ver13 전략 코드 사본(ver13_ref.py · ver13_signal.py)·안내서 PDF·데모 기록을 담음. raw/(Aside 기록·화면 그림)은 .git/info/exclude 로 이미 빠짐 | 확인 | `git check-ignore -v` |
| 6 | 9ea4f5b 에서 1204-02 의 투자자 Ver13 원본·대조 분석 폴더를 공개 저장소에서 뺀 선례가 있음 | 확인 | 9ea4f5b |
| 7 | 데모 거래는 진행 중(거래 7 보유 · 감시 계속). 커밋은 실매매·서버에 영향 없음 | 확인 | run24h.md |

## 다음에 하려는 일
1. docs/outputs/1204-binance-futures-practice/ 전체를 커밋하지 않고 .git/info/exclude 에 넣어 맥에만 둔다(투자자 전략 사본 · 선례 9ea4f5b). 12/12 최종 보고 뒤 다시 정하지 않는다.
2. 커밋 1개: HANDOFF.md · investor-notice-log.md · docs/fable/ 새 파일 9개(이 질의 포함). 커밋 전 `git diff --staged` 시그니처 검사.
3. fix/1204-01 push(강제 아님 · 앞선 2커밋 포함). main·서버는 그대로.

## 판정 요청
진행 / 수정 후 진행 / 멈춤 과 막음·권고.

---
# 답변 (Fable · 12/07)
**판정:** 수정 후 진행
- 막음 1: 2026-12-04-binance-practice-ver13-2.md 사실 표 1·2행의 Ver13 기본값·주문 규칙 값을 가림 → 고침(값은 맥 보관 plan.md 8.1 로 가리킴).
- 권고 2: plan-1.md 7행 투자자 말 원문을 요약으로 줄임 → 고침.
- 권고 3: exclude 대신 .gitignore 한 줄 + 주석 → 고침(117행).
- 권고 4: 파일 이름을 하나씩 스테이징 · 커밋과 push 따로 → 따름.
- 권고 5: HANDOFF 1204-03 행에 「맥에만 보관 · 사본 없음」 → 고침.
- 권고 6: 버전 올리지 않음 · pre-push 게이트 결과 보고 → 따름.
- 질문 1·3: 됨(높음). 2커밋 추가 739줄 시그니처 0건.
