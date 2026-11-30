# 질의: 1130-01·02(+1125-01) 배포 요청 검증을 마쳤고, 다음은 사용자 배포 승인 요청 → 승인 뒤 배포 실행입니다

**지금 단계:** 리뷰(배포 직전)
**다음에 하려는 일:** 사용자에게 배포 승인과 투자자 안내 발송을 함께 묻습니다. 승인되면 ① `git push origin 16ee17b:main`(가지 안 바꿈, pre-push 게이트) ② `ssh root@orionhunter7.cafe24.com 'bash -s' -- eb79132 16ee17b v1.2026.11.30.1451 new < deploy-1130.sh`(tradebot-v2 만 재시작, 엔진 무접촉) ③ 배포 보고(3점 일치 · 버전 1344 → 1451) ④ 사용자 휴대폰 새로고침 실측 · 1시간 관찰 · 투자자 첫 종목 바꾸기 때 엔진 journal 관찰.

## 지금까지 확인한 사실
| # | 사실 | 확인/추정 | 근거 (명령·출력·파일 경로·웹 주소) |
|---|---|---|---|
| 1 | 커밋 16ee17b(1130-01·02 한 커밋, v1.2026.11.30.1451) push 됨. 그 아래 1125-01 커밋 3개(876ca6f·77f02f1·aa80006) 함께 나감 | 확인 | `git log` · `git push` 출력 |
| 2 | origin/main = 3aa34ab(문서 커밋, 16ee17b 의 조상) · 서버 HEAD = eb79132 | 확인 | verifier `git rev-parse origin/main` · PO 서버 읽기 14:58 |
| 3 | eb79132..16ee17b 에서 docs·tests·v2 밖 파일은 pages/dashboard.py 버전 1줄뿐 · engine·core·services·deploy·scripts 무변경 · 엔진은 v2 를 import 하지 않음 | 확인 | verifier `git diff --name-only` · grep |
| 4 | 서버 14:58: 추적 변경 0 · tradebot 기동 11/25 14:37:47 NRestarts 0 · tradebot-v2 11/25 12:31:04 · 보유 없음(JTO 13:36~13:39 앱 지정가 매도 체결, 엔진 회차 0) · last_mode LIVE · 지갑 사본 110행 1분 안 | 확인(14:58 기준) | PO SSH 읽기 · 스크립트 0단계가 실행 직전 다시 확인 |
| 5 | 배포 스크립트 verifier 2회째 「사용자 보고 가능」: 정지선 출구 10·11 · ff 12~15 · v2 active 16·17 · 엔진 기동 시각 그대로 18 · HTTP 기대값 19 · 재시작 뒤 오류 줄 20 · MODE new/revert | 확인 | /private/tmp/claude-501/-Users-gonnim-Project-MVP-Source-upbit-tradebot-mvp/00764b2f-231c-4ab0-931b-c5c5f582d57f/scratchpad/deploy-1130.sh |
| 6 | 게이트(커밋 전): Py v2 611 · JS 268 · 회귀 1554/1554 · NETGUARD 0 | 확인 | scratchpad gate_out3.txt |
| 7 | 투자자 안내 초안을 코드와 대조해 고침(봉 단위도 바뀜 · 지갑 확인 늦음 · 봉 단위 다르면 숫자만 단추도 막힘 · 위험 시간 「3분 전부터 다시 켜질 때까지 최대 약 4분」) | 확인 | /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/outputs/1130-ticker-change/investor-notice-1130.md · verifier 2회째 |
| 8 | 화면 확인 창 문구는 「최근 3분 안에」(save.js:292·652)로 안내 글보다 좁음 — 고치려면 새 커밋 | 확인 | verifier |
| 9 | 되돌리기: 되돌림 커밋 push → 같은 스크립트 revert. 엔진 종목이 이미 바뀐 뒤면 엔진 종목은 그대로라 그때 사용자에게 물음. 한 커밋이라 1130-01 만 되돌릴 수 없음 | 확인 | verifier 2회째 |
| 10 | 투자자 「이대루 해주면되구」 = 1125-01 안내 내용 동의 | 추정 | 투자자 메시지(사용자 전달) — 안내 PDF 는 아직 안 보냄 |

## 물어볼 것
| # | 질문 | PO의 생각 |
|---|---|---|
| 1 | 이 절차로 사용자 배포 승인을 요청하고, 승인 뒤 실행해도 되는가? | 엔진 무접촉 · 정지선·출구가 촘촘해 된다고 봄 |
| 2 | 화면 문구(사실 8)를 이번엔 안내 글로 보완하고 다음 커밋에서 맞추는 것이 맞는가? | 안내 글이 더 넓은 시간을 알려 주므로 그렇게 함. 사용자 결정으로 올림 |
| 3 | 투자자 안내는 배포 전에 보내야 하는가, 뒤에 보내야 하는가? | 기능이 배포 뒤에 생기므로 배포 확인 직후 보냄(11/17 은 배포 전 발송). 1125-01 PDF 와 묶음 |
| 4 | 출구 20(오류 줄)이 기동 로그의 무해한 ERROR 낱말로 날 수 있는데 판단 기준은? | 출구 20 은 v2 가 이미 재시작된 뒤라, tail 20줄을 보고 Traceback·5xx 면 되돌림, 아니면 진행으로 사용자에게 보고 |

## 참고 파일
- /private/tmp/claude-501/-Users-gonnim-Project-MVP-Source-upbit-tradebot-mvp/00764b2f-231c-4ab0-931b-c5c5f582d57f/scratchpad/deploy-1130.sh
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/outputs/1130-ticker-change/investor-notice-1130.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/plans/2026-11-30-ticker-change/plan.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/docs/fable/2026-11-30-ticker-change-impl-1.md
- /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/CLAUDE.md · /Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp/.claude/context/project-rules.md

---

# 답변 (1회째)

**판정:** 진행
**이유:** 스크립트와 안내 초안을 직접 읽었고 배포 범위가 tradebot-v2 뿐임을 커밋 범위에서 확인. 고칠 것은 모두 권고. 확인 못 함: 서버 사실(14:58 PO 읽기) · verifier 원문 · gate_out3 · 투자자 원문. .github/workflows 없음(main push 로 자동 배포 안 됨).

## 질문별 답 (요지)
| # | 답 | 확신 |
|---|---|---|
| 1 | 됨. 정지선·출구가 재시작 전에 확인. 보유 여부는 화면만 재시작이라 막을 까닭이 아님. 서버 사실은 실행 직전 출력으로 다시 보고, 실계좌 화면은 배포 뒤 휴대폰 실측이 첫 확인 | 높음 |
| 2 | 받아들일 수 있음. 안내 5번이 빠진 시간을 알림. 다음 커밋에 넣는 일로 남김. 사용자 결정으로 올림 | 보통 |
| 3 | 배포 확인(DONE·휴대폰 실측) 직후 곧바로. 1125-01 PDF 와 묶어도 좋음 | 높음 |
| 4 | 출구 20: 새 프로세스의 Traceback·import 오류 또는 curl 5xx → 되돌림 · 옛 프로세스 종료 줄·무해한 ERROR 낱말 → 진행하고 줄을 보고에. 16·17·19 는 바로 되돌림 대상 | 보통 |

## 고쳐야 할 것 (모두 권고)
1. 승인 요청서에 서버 읽은 시각 14:58 · push 와 ssh 를 따로 실행하고 사이에 origin/main 확인
2. 배포 보고에 3점 일치 · 버전 1344 → 1451 · 엔진 11/25 14:37:47 그대로
3. 스크립트 끝 wallet_rows min 이 3분 안인지 · last_mode LIVE 인지 보고 · 넘으면 안내 전에 원인
4. 화면 문구 맞추기 · 모의 전환 틈을 남은 일 표에 → 승인 전 제안이라 ㉠ ㉡ 로 사용자에게(규칙 [4])
5. 안내 뒤 investor-notice-log 한 줄 · 1125-01 PDF 글꼴·렌더 다시 확인
6. 배포 스크립트·안내 초안 저장소에 → docs/plans/2026-11-30-ticker-change/deploy-1130.sh 로 복사(PO)
7. 첫 종목 바꾸기 관찰 문구를 journalctl -u tradebot 기준으로 미리 적음

## 사용자에게 물어야 할 것
- 배포 승인 · 투자자 안내 발송(초안 그대로 · 1125-01 PDF 묶음 · 배포 확인 직후) · 화면 문구 이번엔 안내로 보완(권고)
