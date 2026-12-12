# Upbit Tradebot MVP - 프로젝트 규칙 및 Issue 인덱스

**목적**: REST Reconcile 시스템 구축 중 발견한 핵심 교훈 및 트러블슈팅
**상세 내용**: 기존 CLAUDE.md (1,797줄) → docs/issues/ (Phase 3에서 이동 예정)

---

## 🚨 긴급 상황 대응 우선순위 (3단계)

**Golden Cross 발생했는데 매수 안 됨**:
1. Issue #11 확인 (BACKFILL 지표 오염)
2. `thoughts/20260325-01-BACKFILL-Golden-Cross-Fix.md` 참조
3. 로그에서 "지표 상태 백업/복원" 확인

**REST API 종가 불일치 (DB vs Upbit 차트)**:
1. Issue #8 확인 (미확정 종가 문제)
2. `docs/analysis/close-price-analysis.md` 참조
3. `fetch_confirmed_candle` 사용 확인 (Progressive Retry)

**BACKFILL 실행 후 DB audit 미업데이트**:
1. Issue #9 확인 (중복 봉 체크 문제)
2. `is_new_bar` 로직 확인
3. `is_backfill=True` 플래그 확인

---

## 📋 Issue 인덱스 (15개)

| # | 제목 | 핵심 메시지 | 날짜 |
|---|------|------------|------|
| 1 | pyupbit 컬럼명 대소문자 | 컬럼명은 항상 소문자 (open, high, low, close, volume) | 2026-03-03 |
| 2 | bar_time 9시간 오프셋 | Timezone 명시 필수 (Asia/Seoul 또는 UTC) | 2026-03-03 |
| 4 | REST API 지연 | 현재 봉 조회 시 `count=2`로 이전 봉도 함께 가져오기 | 2026-03-07 |
| 5 | EMA 증분 업데이트 누락 | Reconcile 후 EMA 재계산 필수 (상태 복원) | 2026-03-08 |
| 6 | 정체 포지션 필터 오류 | 시간 기반 필터는 실제 시간(datetime) 사용, 봉 개수 아님 | 2026-03-10 |
| 7 | Trailing Stop 계산 오류 | Peak-based → Profit-based 변경 (현재 수익 기준) | 2026-03-12 |
| 8 | REST API 미확정 종가 | Progressive Retry로 확정 봉 검증 (3회 재시도) | 2026-03-13 |
| 9 | BACKFILL 중복 체크 | 재평가 ≠ 중복, `is_backfill` 플래그로 구분 | 2026-03-16 |
| 10 | Enum 속성 접근 오류 | `action.value` 사용, `action.action` 아님 | 2026-03-18 |
| 11 | BACKFILL 지표 오염 | 지표 상태 백업/복원으로 Golden Cross 보호 | 2026-03-25 |
| 13 | Streamlit query_params | 서버 버전 먼저 확인, 웹 검색은 참고만 | 2026-05-06 |
| 14 | session_state 동기화 | URL 파라미터 읽으면 session_state에도 저장 | 2026-05-06 |
| 15 | 페이지 경로 .py 확장자 | Streamlit 멀티페이지는 확장자 없이 파일명만 | 2026-05-06 |
| 16 | 워크플로우 위반 (2차) | 사용자 승인 없이 서버 배포 절대 금지 | 2026-05-06 |
| 17 | Dead Cross HTS 매수 자동매도 | Dead 상태에서 HTS 매수는 STOP_LOSS 스킵 (hts_buy 플래그) | 2026-05-06 |

---

## ❌ 금지 사항 (CRITICAL)

### 코드 레벨 금지 사항

```python
# ❌ 절대 금지
pyupbit.get_ohlcv(..., count=400)  # 미확정 종가 반환 (Issue #8)
# ✅ 올바른 방법
fetch_confirmed_candle(..., retries=3)  # Progressive Retry

# ❌ 절대 금지
ema_fast = ta.EMA(close, timeperiod=7)  # 전체 재계산 (느림, 부정확)
# ✅ 올바른 방법
ema_fast = prev_ema + alpha * (close - prev_ema)  # 증분 업데이트

# ❌ 절대 금지
bar_time = pd.Timestamp.now()  # Timezone 미지정 (Issue #2)
# ✅ 올바른 방법
bar_time = pd.Timestamp.now(tz='Asia/Seoul')  # KST 명시

# ❌ 절대 금지
if not self.is_new_bar(bar):
    return  # BACKFILL도 차단됨 (Issue #9)
# ✅ 올바른 방법
if not self.is_new_bar(bar) and not is_backfill:
    return  # 재평가는 허용

# ❌ 절대 금지
action_value = action.action  # AttributeError (Issue #10)
# ✅ 올바른 방법
action_value = action.value  # Enum 값 접근
```

### 운영 레벨 금지 사항

```bash
# ❌ 절대 금지
systemctl restart upbit-tradebot  # 지표 상태 손실
# ✅ 올바른 방법
./squad-tradebot.sh restart  # 안전한 재시작 (상태 저장)

# ❌ 절대 금지
rm -rf *.db  # 감사 로그 삭제
# ✅ 올바른 방법
mv mcmax33.db archive/  # 백업 후 보관
```

---

## ✅ 필수 체크리스트

### BACKFILL 실행 전/후 확인

- [ ] 지표 상태 백업 확인 (`prev_ema_fast`, `prev_ema_slow`)
- [ ] `is_backfill=True` 플래그 전달
- [ ] BACKFILL 완료 후 지표 상태 복원 확인
- [ ] DB audit 로그 UPDATE 확인 (`[AUDIT-UPDATE]` 로그)
- [ ] Golden Cross 상태 유지 확인

### REST API 호출 시 확인

- [ ] `fetch_confirmed_candle` 사용 (pyupbit 직접 호출 금지)
- [ ] Progressive Retry 활성화 (retries=3)
- [ ] 봉 일관성 검증 (open[n] ≈ close[n-1], ±0.3% 허용)
- [ ] Timezone 명시 (Asia/Seoul 또는 UTC)

### 지표 계산 시 확인

- [ ] 증분 업데이트 사용 (전체 재계산 금지)
- [ ] `prev` 값 추적 (Golden/Dead Cross 감지용)
- [ ] Reconcile 후 EMA 재계산 (상태 복원)

### 배포 전 확인

- [ ] 로컬 테스트 완료 (백테스팅 포함)
- [ ] systemd 설정 확인 (자동 재시작 활성화)
- [ ] 로그 레벨 설정 (DEBUG → INFO)
- [ ] 감사 로그 백업 (*.db 파일)

---

## 🔄 개발 방법론 (워크플로우)

**순차 진행 필수**:

1. **로컬 구현** → 코드 작성
2. **로컬 테스트** → 백테스팅 (과거 30일 데이터)
3. **완료 보고** → 사용자 승인 대기 ⚠️
4. **GitHub 커밋 준비** → 변경 내용 명시
   - ⚠️ **필수**: `pages/dashboard.py` 버전 업데이트
   - 형식: `v1.YYYY.MM.DD.HHMM` (예: `v1.2026.05.14.1430`)
   - 위치: `st.markdown(f"### 📊 Dashboard ({mode}) : \`{user_id}\`님 --- v1.YYYY.MM.DD.HHMM")`
   - 버전 미업데이트 시 커밋 금지
5. **GitHub 커밋** → 변경 내용 및 버전 포함
6. **서버 배포 전 승인** → 사용자 확인 ⚠️
7. **서버 배포** → systemd 재시작
8. **서버 테스트** → 실시간 로그 확인 (1시간)
9. **완료 보고** → 검증 결과 보고

**⚠️ 사용자 승인 없이 다음 단계 진행 금지**

---

## ⚠️ 커밋 전 필수 체크리스트 (MANDATORY)

**GitHub 커밋 전 반드시 확인** (순서대로 실행):

### 1단계: 코드 수정 완료 확인
- [ ] 모든 코드 수정 완료
- [ ] Syntax 검증 완료 (`python3 -m py_compile`)
- [ ] 로직 테스트 완료

### 1-A단계 (UI 파일 수정 시 필수): 브라우저 실측 · 접근성 회귀 방지
**⚠️ pages/*.py 수정 시 이 단계 스킵 = 즉시 회귀 위험. 2026-08-05 6건 사고 근거.**

**적용 대상**: `pages/dashboard.py`, `pages/set_buy_sell_conditions.py`, `pages/set_config.py`, `pages/audit_viewer.py` 등 Streamlit UI 파일.

**필수 검증 3층** ([[feedback_ui_render_measurement]] 원칙):

1. **py_compile 만으로는 부족** — 실행 시점 NameError/AttributeError 는 실제 import·render 시에만 발견
   - `bash scripts/regression_gate.sh` 실행 → UI top-level import 게이트 + typing 심볼 검증 자동 통과 확인 (a8f2a5c 유형 봉쇄)

2. **UI 변경 diff 사용자 브리핑** — "추가" 만 보고 "삭제/이동/접힘" 은 개발자가 놓치기 쉬움
   - 커밋 전 diff 검토: `st.subheader → st.expander`, `st.button 위치 이동`, `expanded=True → False` 등 사용자 관점 사라짐 유발 변화 있으면 사용자에게 명시 보고
   - 접힘 처리(`st.expander(expanded=False)`)는 사실상 삭제와 동급 — 자주 쓰는 액션(설정 페이지 이동, 감사 뷰어 등)은 접힘 대상 제외 (아래 "화이트리스트" 참조)

3. **브라우저 실측 필수** — 배포 후 사용자에게 브라우저 새로고침 요청 → 화면 표시 문구/버튼 위치 확인
   - "코드에 있음" ≠ "사용자가 볼 수 있음" — 개발자 관점 vs 사용자 관점 격차 봉쇄

### 1-B단계 (UI 파일 수정 시 필수): 접힘 화이트리스트 원칙
**모바일 UX 개선 시 다음 액션 버튼·섹션은 접힘 대상 제외 (top-level 노출 유지)**:

| 대상 | 이유 |
|---|---|
| 감사로그 뷰어 열기 버튼 | 사용자 자주 접근 (오늘 f0c291a 회귀 사고) |
| 설정 페이지 이동 버튼 | 파라미터 수정 진입점 |
| 헬스 배지 · 동기화 상태 카드 | 봇 정상 상태 확인 진입점 |
| 강제 매수·매도 버튼 | 사용자 즉시 개입 필요 |

접힘(`expanded=False`) 은 상세 정보(전체 파라미터 표, 감사 필터 옵션 등)에만 적용.

**회귀 봉쇄**: `tests/regressions/test_r_2026_08_05_audit_viewer_accessibility.py` 유형처럼 특정 버튼이 top-level 컬럼(`_audit_hdr_col*`) 안에 있는지 lint 필수.

### 2단계: dashboard.py 버전 업데이트 (필수!)
```bash
# ⚠️ CRITICAL: 이 단계를 빠뜨리면 커밋 금지!
# 1. 현재 시간 확인
date '+%H%M'

# 2. dashboard.py 버전 업데이트
# 형식: v1.2026.05.14.HHMM
# 위치: pages/dashboard.py:318 (대략)
# 예: v1.2026.05.14.1430 → v1.2026.05.14.1845
```

**체크리스트**:
- [ ] `date '+%H%M'` 실행하여 현재 시간 확인
- [ ] `grep "v1.2026" pages/dashboard.py` 실행하여 현재 버전 확인
- [ ] `pages/dashboard.py:318` 라인의 버전을 새 시간으로 업데이트
- [ ] `git add pages/dashboard.py` 실행

### 3단계: Git 커밋
```bash
# ⚠️ 반드시 모든 변경 파일 add
git add <수정한_파일들>
git add pages/dashboard.py  # ← 필수!

# 커밋 (heredoc 사용)
git commit -m "$(cat <<'EOF'
...커밋 메시지...
EOF
)"
```

**체크리스트**:
- [ ] `git status`로 변경 파일 확인
- [ ] `pages/dashboard.py`가 Changes to be committed에 포함되었는지 확인
- [ ] 커밋 메시지에 버전 정보 포함
- [ ] `git push` 실행

### 4단계: 서버 배포 승인 대기
- [ ] 사용자에게 "서버 배포를 진행해도 될까요?" 요청
- [ ] ⚠️ 사용자 승인 없이 절대 배포 금지 (Issue #16 교훈)

### 5단계: 서버 배포 (승인 후)
```bash
# deploy-tradebot 명령어 사용 (권장)
deploy-tradebot
```

**체크리스트**:
- [ ] 사용자 승인 확인됨
- [ ] `deploy-tradebot` 실행
- [ ] 배포 로그 확인 (에러 없음)
- [ ] 서비스 상태 확인 (active running)

---

## ❌ 과거 실수 사례 (반복 금지)

### 실수 #1: dashboard.py 버전 미업데이트
**발생일**: 2026-05-14 (2회)
**문제**: app.py 수정 후 커밋 시도 → 사용자가 "작업 규칙에 따라 진행해야 하는거 아닌가?" 지적
**교훈**:
- 코드 수정 후 **무조건** dashboard.py 버전 업데이트
- `git commit` 전 **반드시** "2단계: dashboard.py 버전 업데이트" 실행

### 실수 #2: 교훈 문서 선행 작성
**발생일**: 2026-05-14
**문제**: Issue #20 교훈을 사용자 요청 전에 작성 → 사용자가 삭제 지시
**사용자 지시**: "기록하라고 요청시에만 기록하기. 절대 먼저 앞서서 생각하기. 모르거나 판단이 안되면 묻기."
**교훈**:
- lessons-learned.md는 **사용자 요청 시에만** 작성
- 선제적 교훈 작성 절대 금지

### 실수 #3: 편협적 수정 (Issue #19)
**발생일**: 2026-05-14
**문제**: set_config.py만 수정, dashboard.py 누락 → 문제 지속
**사용자 지시**: "지금까지 작업 및 검증을 지시하면 편협적으로 해당 부분만 확인한다"
**교훈**:
- 상태 변수 수정 전 **반드시** `grep -r "변수명" --include="*.py" .` 실행
- 모든 관련 파일 함께 수정

### 실수 #4: 사용자 승인 없이 배포 (Issue #16)
**발생일**: 2026-05-06
**문제**: 서버 배포를 사용자 승인 없이 진행
**교훈**:
- "서버 배포를 진행해도 될까요?" 필수 질문
- 승인 전 절대 배포 금지

---

## 📖 상세 문서

### Issue 상세 (필요 시 명시적으로 Read)

**15개 Issue 상세 문서** (문제, 근본 원인, 교훈, 수정):
- `docs/issues/issue-01.md` - pyupbit 컬럼명 대소문자
- `docs/issues/issue-02.md` - bar_time 9시간 오프셋
- `docs/issues/issue-04.md` - REST API 지연
- `docs/issues/issue-05.md` - EMA 증분 업데이트 누락
- `docs/issues/issue-06.md` - 정체 포지션 필터 오류
- `docs/issues/issue-07.md` - Trailing Stop 계산 오류
- `docs/issues/issue-08.md` - REST API 미확정 종가 ⭐
- `docs/issues/issue-09.md` - BACKFILL 중복 체크
- `docs/issues/issue-10.md` - Enum 속성 접근 오류
- `docs/issues/issue-11.md` - BACKFILL 지표 오염 ⭐
- `docs/issues/issue-17.md` - Dead Cross HTS 매수 자동매도 ⭐
- `.claude/lessons-learned.md` - Issue #13~#17 (Streamlit UI + Filter Logic) ⭐

### 분석 보고서 (완료 문서, 필요 시 참조)

- `docs/analysis/close-price-analysis.md` - 미확정 종가 문제 분석
- `docs/work-orders/2026-001-confirmed-candle.md` - 확정 봉 검증 구현

### 설계 문서 (필요 시 명시적으로 Read)

- `thoughts/20260325-01-BACKFILL-Golden-Cross-Fix.md` - BACKFILL 지표 오염 해결
- `thoughts/20260326-01-Post-Exit-Reentry-Strategy.md` - 재진입 전략

---

## 📊 Issue 통계

**총 Issue**: 15개 (Issue #3, #12 없음)
**Critical (🔴)**: 15개 (100%)
**평균 해결 시간**: 3.9시간
**재발 빈도**: 6.7% (교훈 #12 → #16 재발 1건)

---

## 🛑 세션 재개 표준 정지선 (2026-09-12 신설)

**세션 유실·압축 이후 재개할 때는 어떤 계획서보다 먼저 로컬 git log 와 서버 HEAD·기동 시각·로그 표식을 대조해 현재 상태를 확정한다.**

**근거 사례 (2026-09-12)**: FV1~FV3 조사 후 WO-6 구현 계획서 초안이 §1.1 필수 목록 12개 항목을 "구현 지시"로 나열했다. 사용자 승인을 받고 착수 직전에 실행한 사실 확인에서 이 항목 전부가 이미 `bc582a6` (2026-08-29 배포)에 반영되어 있었고 서버는 이 코드로 8일간 무사고 가동 중이었다. 확인 없이 착수했다면 이미 배포된 코드를 재구현하거나 최악의 경우 WO-2 재적용(`da871da` + `57d290e`)까지 되돌릴 뻔했다. 이 확인 절차로 사고를 막았다.

**표준 정지선 절차 (착수 전 필수)**:

1. **로컬 상태 스냅샷**
   ```
   git log --oneline -10
   git rev-parse HEAD
   ```

2. **서버 상태 스냅샷** (SSH 읽기 전용)
   ```
   ssh root@orionhunter7.cafe24.com "git -C /root/upbit-tradebot-mvp log --oneline -10"
   ssh root@orionhunter7.cafe24.com "git -C /root/upbit-tradebot-mvp rev-parse HEAD"
   ssh root@orionhunter7.cafe24.com "systemctl show tradebot -p ExecMainStartTimestamp"
   ssh root@orionhunter7.cafe24.com "grep -n 'v1.2026' /root/upbit-tradebot-mvp/pages/dashboard.py | head -1"
   ```

3. **실 가동 코드 표식 확인** (계획서·문서 내용을 로그로 교차 확증)
   - 제거되었어야 할 태그 부재 확인 (예: `[SKIP-BAR]`, `upbit_ts` 잔재)
   - 반영되었어야 할 태그 존재 확인 (예: `[PENDING-REGISTER]`, `[LIMIT-FILL]`, `[POSITION-SYNC]`)
   - 실측 로그는 코드 배포보다 신뢰도 높음

4. **불일치 시 정지**
   - 계획서가 "미구현"으로 나열한 항목이 실측에서 존재 → 계획서를 "현실 대조표"로 전환
   - 계획서가 "구현 완료"로 나열한 항목이 실측에서 부재 → 실 배포 이력 재조사
   - 이 정지 없이 진행하면 재구현 · 잘못된 revert · 무사고 코드 파괴 위험

**금지 사항**:
- 로컬 `git log`만 보고 "배포됐다"고 단정 금지 → 서버 SSH 대조 필수
- 계획서 문구("확정판 승인 완료")를 근거로 착수 금지 → 계획서 승인 시점과 실 배포 시점이 다를 수 있음
- FV 조사 등 사후 분석 문서의 "서버 HEAD" 기재를 신뢰 금지 → 사후 분석 시점 이후 재배포가 있을 수 있음

**표준 정지선 사례 인용**: `docs/plans/2026-09-12-post-check/coverage-and-critical.md`, `docs/plans/2026-09-12-wo6-implementation-plan/plan.md` 상단 재분류 절.

---

## 📌 배포 보고 규칙 — 버전 문자열 갱신 명시 (2026-09-12 신설)

**배포 관련 보고 규칙**: `pages/dashboard.py`의 `v1.YYYY.MM.DD.HHMM` 버전 문자열을 갱신한 커밋(또는 후속 fixup)이 포함된 배포는 보고 본문에 **"버전: 구 → 신"** 을 의무 기재한다.

**근거 사례 (2026-09-12)**: WO-8 배포 시 `7d75a10 (v1.2026.09.12.1659)` 후속 보완 커밋 `1618030`이 `1659 → 1715`로 갱신했으나 fixup으로 squash되어 최종 커밋 메시지 헤더에는 `1659`만 남고 실 반영본은 `1715`. 재검증 보고에서 이 갱신을 명시하지 않아 운영자 화면 버전(`1715`)과 보고 표기(`1659`) 불일치. 사용자가 정합 확인 절차로 명시 요구.

**표기 형식 (필수)**:
```
버전: v1.2026.09.12.1659 → v1.2026.09.12.1715  (fixup으로 후속 보완 흡수)
```

**관찰 판정의 로그 출처 (2026-10-02 추가)**: 관찰 판정의 로그 출처는 `journalctl -u tradebot` 이다. `mcmax33_engine_debug.log` 는 `log_to_file` 이벤트만 기록하므로 보조 출처로만 쓴다. 관찰 지시에 두 출처를 구분해 적는다 (2026-10-01 WO-17 (S) 배포 관찰 — 지시의 로그 파일에 `[WARMUP]` 줄이 0건이어서 journal 로 판정한 사례).

**로그 집계 '0건' 보고 전 검색어 실재 확인 (2026-09-30 추가)**: 로그 집계로 '0건'을 보고할 때는 검색 대상 문자열이 실제로 로그에 기록되는 문자열인지 먼저 확인한다. 알림 dedupe 키·내부 상수는 로그에 찍히지 않는다 (2026-09-30 `pos_desync_promoted` 집계가 항상 0이었던 사례 — 이 문자열은 notifier dedupe 키에만 있었다. WO-10 에서 `[POS-DESYNC] class=` 로그 신설로 정정).

**여러 줄 텍스트는 파일 도구로만 작성 (2026-09-30 추가)**: 여러 줄 텍스트(문서·스크립트)는 파일 도구로만 쓴다. 셸 heredoc 을 쓰지 않는다. 본문에 EOF 등 종료 표식이 들어 있으면 나머지가 명령으로 실행된다 (2026-09-30 WO-12 계획서 작성 중 발생 — 배포 절차 예시의 `EOF` 줄에서 heredoc 이 끊겨 나머지가 로컬 셸 명령으로 실행됨. 서버 접속·git 변경 없음, 무해 확인).
- 여러 줄 파이썬은 파일로 저장한 뒤 `python3 <파일>` 로 실행한다. 빈 heredoc 도 금지한다 (2026-10-01 3회째 위반, 모두 무해).

**push 전 스테이징 확인 (2026-09-30 추가)**: push 전 `git status` 로 의도한 파일이 전부 스테이징됐는지 확인한다. 명령을 묶어 이어 실행하지 않는다 (2026-09-30 commands.txt 누락 push 사례: 전역 `.gitignore` 의 `*.txt`·`*.json` 규칙에 걸린 `git add` 실패를 확인하지 않고 `;` 로 묶은 commit·push 가 그대로 진행됨).

---

## 📄 사용자 전달용 산출물 검증 규칙 (2026-09-13 신설)

**한 줄 원칙**: 사용자 전달용 PDF·이미지 산출물은 (1) **한글 글꼴을 파일에 임베드**하고 (2) **텍스트 추출 검증에 더해 실제 렌더(픽셀) 검증까지 통과**해야 전달한다.

**근거 사례 (2026-09-12)**: 안내문 PDF가 글꼴 미임베드로 사용자 환경에서 백지 표시. `pdftotext`류 텍스트 추출 검증은 통과했으나 실제 렌더 시 폰트 fallback 실패로 문자가 표시되지 않았다. 텍스트 추출만으로는 렌더 결함을 잡을 수 없다.

**검증 절차 (전달 전 필수)**:
1. **글꼴 임베드 확인**: `pdffonts <파일>` 결과에서 한글 글꼴이 `emb=yes, sub=yes` 상태인지 확인. `emb=no` 또는 시스템 폰트 참조만 있으면 다른 환경에서 백지.
2. **텍스트 추출 검증**: `pdftotext <파일> -` 로 추출한 텍스트가 원본 내용과 일치하는지 확인 (기존 검증).
3. **실제 렌더(픽셀) 검증**: `pdftoppm <파일> /tmp/render -png -r 150` 로 페이지를 이미지로 렌더한 뒤 파일을 실제로 열어 사용자 글자가 눈에 보이는지 확인. 이미지 파일 크기가 이례적으로 작으면(백지 = 압축률 급증) 의심.
4. **모바일 환경 확인**: 데스크톱만이 아니라 모바일 PDF 뷰어(카카오톡·텔레그램 첨부 미리보기 등)에서도 렌더 확인.

**금지 사항**:
- `pdftotext` 통과만으로 "PDF 이상 없음" 판정 금지 → 렌더 결함 놓침
- 시스템 폰트에 의존하는 PDF 생성 (예: HTML → PDF 변환 시 웹폰트 미포함) → 다른 OS·모바일에서 백지
- 사용자 회신 전에 산출물 자체를 열어보지 않고 전달

**적용 조건**:
- `pages/dashboard.py`의 버전 문자열이 배포 세션 안에서 변경된 경우
- squash · fixup · amend로 여러 갱신이 하나로 합쳐진 경우 (특히 이력이 감춰지는 상황)
- 로컬 최종 커밋 메시지 헤더 표기와 실 코드 반영본이 다른 경우

**검증 시점**: 배포 완료 보고에서 다음 3점 일치를 인용해 확정한다.
- 로컬 HEAD 해시 · 로컬 `dashboard.py` 버전
- 서버 HEAD 해시 · 서버 `dashboard.py` 버전
- ExecMainStartTimestamp

**금지 사항**:
- 커밋 메시지 헤더만 인용해 "버전 = X"로 확정 금지 → 실 코드 인용 필수
- fixup으로 squash된 상황에서 초기 커밋 시각 버전을 최종 버전으로 오해 금지

---

## 🔒 외부 주문 공존 시 발주 실패 가시화 규칙 (2026-09-30 신설)

**한 줄 원칙**: 외부(HTS) 주문과 봇이 같은 종목을 다룰 때, 봇의 발주 실패는 반드시 (1) 사용자 알림과 (2) 감사 로그 기록으로 이어져야 하며, 사용자가 감사 로그 페이지에서 직접 확인할 수 있어야 한다.

**근거 사례 (2026-09-30 KRW-JTO)**: 사용자가 봇 밖에서 넣은 지정가 매도 주문(09-29 22:30:18, 775원, 전량)이 수량을 묶어, 봇 매도가 2회(09-30 01:10:10 EMA_DC, 03:00:06 STOP_LOSS) `insufficient_funds_ask`로 거절됐다. 알림은 원인(외부 미체결 주문)을 가리키지 않았고, 거절 기록은 `logs` 테이블에만 있어 감사 로그 페이지에서 보이지 않았다. 그 결과 외부 주문 취소(06:22~06:23)까지 약 6시간 공백과 클레임이 발생했다.
- 상세: `docs/plans/2026-09-30-jto-dc-claim/report.md` (9절 정정 포함), 후속 WO: `docs/plans/2026-09-30-wo9-locked-qty-awareness/plan.md`

**적용 기준**:
- 알림 본문에는 거절 코드와 함께 사용자가 할 일(예: "외부 미체결 매도 주문 확인 요망")을 적는다.
- 거절은 `logs` 테이블만으로 끝내지 않고 감사 로그 페이지에서 보이는 테이블에 기록한다. 손익 집계에는 넣지 않는다.
- 가용 수량과 묶인 수량(locked)을 구분해 읽는다. 묶임 해제를 매수로 오인하지 않는다.

**금지 사항**:
- 발주 실패를 서버 로그(journal)나 `logs` 테이블에만 남기고 끝내기 금지
- 알림 모듈의 "전송 성공 로그 없음"을 "알림 미발송"으로 단정 금지 → 성공은 로그를 남기지 않으므로 `[NOTIFY]` 경고 부재·자격증명 존재로 판단한다

---

## 📦 Fable 검산용 보고 번들 zip 규칙 (2026-10-01 신설)

**한 줄 원칙**: Fable 검산용 보고는 번들 zip 으로 전달한다.

**절차**:
- 조사·구현·관측 보고가 완료되면 `report.md`(본문 전체)와 근거 파일(표 CSV·로그 발췌·스냅샷 JSON·실행 명령 원문 `commands.txt`)을 해당 작업 폴더 아래 `<작업명>-report-<YYYYMMDD>.zip` 으로 묶는다.
- 보고 말미에 zip 의 **절대 경로 · 크기(바이트) · `unzip -l` 출력 원문**을 표기한다.
- `report.md` 만으로 판정을 재구성할 수 있어야 한다. 근거 파일은 보강용이며, 본문이 근거 파일을 전제로만 성립하면 안 된다.
- zip 은 `.gitignore`(`docs/plans/*/*.zip`)로 커밋에서 제외한다. `report.md`·근거 파일 자체는 문서로 커밋한다.

**적용 이력**: 2026-09-30 JTO 클레임 조사에서 처음 적용했고, 이후 모든 Fable 보고에 적용한다.

---

## 🧾 투자자 전략 보고의 설정 대조표 (2026-12-09 신설)

**한 줄 원칙**: 투자자 전략(백테스터 · 바이낸스 실거래)을 분석 · 최적화한 보고는 진행 상황과 결론에 「투자자 설정 대조표」(봉 단위 · 이평 · 레버리지 · 증거금 · 진입 · TP · SL · 체결 방식 · 수수료 | 투자자 화면 값 | 계산에 쓴 값 | 같음/다름)를 넣는다. 받은 자료의 단위(예: 1분봉)만 쓰고 계산 단위(예: 3분봉)를 빼지 않는다.

**근거**: 12/08 Ver29 검증에서 입력칸 기본값을 투자자 전략처럼 설명했고, 12/09 1209-01 진행 설명에 「1분봉 자료」만 적어 3분봉 계산 사실이 빠졌다(사용자 지적 2회 · claude-studio shared/recurring-issues.md).

---

## 📮 투자자 연락 원칙 (2026-10-01 신설, 운영자 결정)

**한 줄 원칙**: 투자자는 클레임이 있을 때만 연락한다. 우리는 회신을 기다리지 않는다.

투자자에게 보내는 연락은 세 종류뿐이다.
1. **클레임 답변** — 원인·손해 여부·근거를 한 번에 보낸다.
2. **체감 변경 통보** — 화면 용어·버튼 동작·알림 형식 등 투자자가 보거나 누르는 것이 바뀔 때만 보낸다.
3. **업비트 키 발급 부탁** (2026-11-22 추가, 운영자 결정 1122-01 ②) — 업비트 Open API 키 만료가 다가오면(만료 30일 전 무렵) 새 키 발급을 부탁한다. 키는 투자자가 발급한다. 키 값은 연락 글에 적지 않고, 받는 방법은 운영자가 따로 정한다.

**적용 기준**:
- 내부 개선(조회·검증·플래그·재시작 경로 등)은 통보하지 않는다.
- 백로그에 '투자자 회신 대기' 항목을 두지 않는다. 투자자 의견이 필요해 보이는 결정은 실측(예: `settings_history` 의 사용자 설정 변경 이력)으로 판단하거나 운영자가 정한다.
- 보낸 연락은 `docs/operations/investor-notice-log.md` 에 한 줄씩 기록한다.

**근거 (2026-10-01)**: WO-3 고정가(현재가) 매수 파라미터 회신 요청(2026-08-21 초안, 2026-09-12 재요청)이 회신 없이 남아 있었으나, 사용자는 설정 페이지에서 직접 조정 중이었다(`settings_history` id 171·172·173·180~182). 회신 대기는 종결하고 사용자 자율 설정으로 갈음했다.

**(2026-11-23 추가, 1122-01 ②, 사용자 지시 「키 만료 알림만이 아니라 프로젝트에서 송출되는 알림을 모두 받을 수 있어야 한다」)**:
- 자동 알림 사본은 이 원칙의 연락이 아니다(사람이 보내는 연락 세 종류와 별개).
- 결정 1028-15 (나)(운영자 전용 알림은 투자자에게 가지 않는다)는 2026-11-23 사용자 지시로 대체됨. 운영자 전용 알림도 사본이 가며, 사본은 운영자 글과 같다.

---

## 🔐 서버 비밀 파일 권한 규칙 (2026-10-04 신설)

**한 줄 원칙**: 서버의 비밀 값이 든 파일은 600 이어야 하고, 백업 파일은 만들지 않는다. 정기 점검에 권한 확인을 포함한다.

**근거 (2026-10-04)**: 1분봉 전환 점검 A6 에서 `/root/upbit-tradebot-mvp/.env.bak` 이 `644`(모두 읽기 가능)이고 실제 키 값이 들어 있는 것을 확인했다. `/root` 가 700 이라 다른 계정의 접근 경로는 없었으나 `chmod 600` 으로 정리했다. `.env` 와 텔레그램 값 2개가 달라 삭제는 운영자 결정으로 남겼다. 같은 기간 외부 스캐너가 Streamlit 미디어 경로로 `.env`·`secrets.toml`·`.git/config` 를 7회 요청했고 모두 거부됐다.
- 상세: `docs/operations/server-optimization.md` "비밀 파일 권한 점검 2026-10-04", `docs/plans/2026-10-04-interval-m1-check/secret-report.md`

**적용 기준**:
- 대상: `.env`, `.streamlit/secrets.toml`, 키·토큰이 든 모든 파일. 권한 `600`, 소유자 root.
- 비밀 파일을 바꿀 때 `.bak`·`.old`·`.orig`·`~` 같은 사본을 서버에 남기지 않는다.
- 세션 시작 정기 점검에 `ls -l .env .streamlit/secrets.toml` (사본이 있으면 그것도)과 `server.enableStaticServing=False` 확인을 넣는다.
- (2026-11-22 추가, 1122-01) 세션 시작 정기 점검에 업비트 키 만료 점검 결과 파일 `services/data/.key_expiry.json` 의 `checked_at`·`expire_at` 날짜 확인을 넣는다(값만 보고 키는 보지 않음). checked_at 이 하루 넘게 지났으면 cron(`deploy/key-expiry.cron`)이 도는지 본다. 투자자 채팅을 등록한 뒤에는 `services/data/key_expiry_cron.log` 끝 줄의 `investor=` 값도 본다(`0/1` 이 이어지면 투자자가 봇을 막았는지 확인).
- (2026-11-22 추가, 1122-01) 업비트 키를 교체하면 tradebot 재시작 뒤 점검 스크립트를 cron 과 같은 줄로 손으로 1번 돌린다: `cd /root/upbit-tradebot-mvp && umask 077 && flock -n /tmp/key_expiry.lock venv/bin/python scripts/key_expiry_check.py`. 출력이 `err=None` 인지(아니면 옛 만료일로 「만료됨」 알림이 투자자에게 계속 나감), 홈 배지가 새 만료일로 바뀌었는지 본다.
- (2026-11-22 추가, 1122-01 ㉠) 투자자 텔레그램 채팅은 `.env` 의 `TELEGRAM_CHAT_ID_INVESTOR` 한 칸에만 둔다. (2026-11-24 사용자 지시) 투자자 채팅에는 이 프로젝트의 모든 텔레그램 알림이 운영자가 받는 글 그대로 사본으로 간다(운영자 전용 알림 포함, 가공·수정 없음 · 두 번 받기를 막느라 사본이 가지 않는 3가지는 `docs/operations/notifications.md` 6.5). 운영자 쪽 알림은 바뀌지 않는다. 끄는 법: 서버 `services/data/.investor_copy_off` 파일(엔진 재시작 없이 바로) · `.env` 의 TELEGRAM_INVESTOR_COPY=0 또는 TELEGRAM_CHAT_ID_INVESTOR 줄 삭제(권한 600·사본 파일 금지·`ls -la .env*` 확인). 로그: `[NOTIFY-COPY]`. 배포·재시작 때는 먼저 끄는 파일을 둔다. 등록·교체는 투자자가 봇 「시작」을 누른 뒤(목록의 이름과 「시작」 시각을 투자자가 알려 온 시각과 맞춰 본 뒤) `scripts/telegram_investor_register.py --pick <번호>` 로만 하고(사본 없이 600 으로 바꿔 넣음), 채팅 번호와 목록 출력(투자자 이름·아이디)은 보고·로그에 적지 않는다. 등록 전후 `ls -la .env*` 로 사본이 없는지 본다. 등록 뒤 `scripts/key_expiry_check.py --test-investor` 로 시험 알림을 보낸다.
- 키 값은 어떤 보고·로그·문서에도 적지 않는다. 비교가 필요하면 키 이름과 "같음/다름" 만 적는다.

---

**마지막 업데이트**: 2026-12-09
**버전**: 2.18 (투자자 전략 보고의 설정 대조표 신설 · 이전 2.17: 투자자 텔레그램 채팅에 모든 알림 사본 — 운영자 글 그대로 · 1122-01 ②, 2026-11-23·24 사용자 지시 · 결정 1028-15 (나) 대체)
