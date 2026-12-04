#!/bin/bash
# 1204-01 배포 — 주문 체결 조회를 주소(query string) 방식으로. 엔진(tradebot)만 재시작한다. tradebot-v2 는 재시작하지 않는다.
# 사용자 배포 승인 뒤에만 실행한다. 키·비밀 값은 출력하지 않는다. heredoc 을 쓰지 않는다.
#
# 실행 순서 (단계마다 출력을 읽고 다음으로 간다. 출구 코드가 0 이 아니면 멈추고 보고):
#   A. 서버 정지선 + 끄는 파일 + DB 백업:
#        ssh -o BatchMode=yes -o ServerAliveInterval=30 root@orionhunter7.cafe24.com 'bash -s' -- pre no < docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh
#   B. 로컬 main 빨리 감기(이 맥, 저장소 루트에서):
#        bash docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh push
#   C. 서버 받기·재시작·확인·끄는 파일 지움:
#        ssh -o BatchMode=yes -o ServerAliveInterval=30 root@orionhunter7.cafe24.com 'bash -s' -- go no < docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh
#   되돌림(사용자 승인 뒤, 또는 C 의 기동 실패 때 자동 1회):
#        ssh -o BatchMode=yes -o ServerAliveInterval=30 root@orionhunter7.cafe24.com 'bash -s' -- revert no < docs/plans/2026-12-04-order-lookup-fix/deploy-1204.sh
#
# 두 번째 인자 HOLD: no = 봇 종목 보유·묶임 0 일 때만 진행(기본). yes = 보유 중 재시작 허용(사용자가 따로 승인했을 때만).
#   어느 쪽이든 새 미체결 주문(685~688 밖 REQUESTED)이 있으면 멈춘다.
# 출구 코드: 8 인자 · 9 폴더 · 10~19 정지선(바꾼 것 없음 또는 끄는 파일·백업만) · 20~29 받기 실패(재시작 전) ·
#   30~39 재시작 뒤 기동 실패(자동 되돌림 시도) · 40~49 기동은 됐으나 확인 항목 다름(되돌리지 않고 멈춤, 끄는 파일 그대로)
set -u
OLD=16ee17b
NEW=0d0b1de
OLDVER=v1.2026.11.30.1451
NEWVER=v1.2026.12.04.1311
OLD_IDS="685,686,687,688"
STAGE="${1:?STAGE pre|push|go|revert}"
HOLD="${2:-no}"
case "$HOLD" in no|yes) ;; *) echo "FAIL HOLD=$HOLD (no|yes)"; exit 8;; esac
say() { echo "[$(date '+%F %T')] $*"; }

# ---------- B. 로컬 push (이 맥에서만) ----------
if [ "$STAGE" = push ]; then
  L=/Users/gonnim/Project-MVP/Source/upbit-tradebot-mvp
  cd "$L" || exit 9
  git fetch -q origin || { say "FAIL fetch"; exit 20; }
  OM=$(git rev-parse origin/main)
  case "$OM" in 78c966b*) say "OK origin/main=$OM (push 전)";; "$NEW"*) say "OK origin/main 이미 $OM — push 건너뜀"; exit 0;; *) say "FAIL origin/main=$OM (기대 78c966b)"; exit 20;; esac
  git merge-base --is-ancestor origin/main "$NEW" || { say "FAIL origin/main 이 $NEW 의 조상이 아님(빨리 감기 불가)"; exit 21; }
  V=$(git show "$NEW:pages/dashboard.py" | grep -o "v1\.[0-9.]*" | head -1)
  [ "$V" = "$NEWVER" ] || { say "FAIL $NEW 버전 $V (기대 $NEWVER)"; exit 22; }
  say "OK 빨리 감기 가능 · 버전 $V · push 시작(pre-push 게이트가 돈다)"
  git push origin "$NEW:main" || { say "FAIL push — 게이트 출력 확인. 같은 명령 1번만 다시(11/30 선례: 가끔 실패하는 시험)"; exit 23; }
  git fetch -q origin
  OM=$(git rev-parse origin/main)
  case "$OM" in "$NEW"*) say "OK origin/main=$OM";; *) say "FAIL push 뒤 origin/main=$OM"; exit 24;; esac
  say "DONE push"
  exit 0
fi

# ---------- 서버 쪽 ----------
R=/root/upbit-tradebot-mvp
cd "$R" || exit 9
DB="file:services/data/tradebot_mcmax33.db?mode=ro"
OFF=services/data/.investor_copy_off
q() { sqlite3 -readonly "$DB" "$1"; }

# 봇 종목 보유·미체결 확인. 맞으면 0, 다르면 1. 값은 출력한다.
hold_check() {
  TK=$(q "select ticker from pullback_state where user_id='mcmax33' and mode='LIVE' limit 1")
  [ -n "$TK" ] || TK=KRW-JTO
  PB=$(q "select entry_count||' '||qty||' '||pending_fill from pullback_state where user_id='mcmax33' and mode='LIVE'")
  W=$(q "select coalesce(sum(virtual_coin),0)||' '||coalesce(sum(virtual_coin_locked),0) from account_positions where user_id='mcmax33' and ticker='$TK'")
  WAGE=$(q "select cast((julianday('now','localtime')-julianday(substr(max(updated_at),1,19)))*86400 as int) from account_positions where user_id='mcmax33'")
  NREQ=$(q "select count(*) from orders where state in ('REQUESTED','PARTIALLY_FILLED') and id not in ($OLD_IDS)")
  # 7일 치 journal 은 느리다(1번 약 40초 · 12/04 Fable 실측) — 1번만 읽고, 봉 경계 창을 기다리기 전에만 부른다.
  LASTLINE=$(journalctl -u tradebot --since "-7 days" --no-pager | grep -E "PULLBACK-STATE\] 청산|시장가 주문 접수" | tail -1)
  LASTPB=$(echo "$LASTLINE" | cut -c1-15)
  LASTKIND=$(echo "$LASTLINE" | grep -c "청산")
  say "보유 확인: 종목 $TK · pullback(회차 수량 대기)=$PB · 지갑(보유 묶임)=$W · 지갑 사본 나이 ${WAGE}초 · 새 미체결 $NREQ · 마지막 눌림목 줄 $LASTPB 청산=$LASTKIND"
  [ "${WAGE:-9999}" -le 180 ] || { say "FAIL 지갑 사본이 180초보다 오래됨"; return 1; }
  [ "$NREQ" -eq 0 ] || { say "FAIL 685~688 밖 REQUESTED·PARTIALLY_FILLED $NREQ 건"; return 1; }
  if [ "$HOLD" = yes ]; then say "HOLD=yes — 보유 중 재시작 허용(사용자 승인)"; return 0; fi
  case "$PB" in "0 0.0 0"|"0 0 0") ;; *) say "FAIL 눌림목 회차·수량·대기 0 아님"; return 1;; esac
  case "$W" in "0.0 0.0"|"0 0"|"0.0 0"|"0 0.0") ;; *) say "FAIL 지갑 $TK 보유·묶임 0 아님"; return 1;; esac
  [ "$LASTKIND" -eq 1 ] || { say "FAIL 마지막 눌림목 줄이 청산 뒤 새 주문 접수"; return 1; }
  return 0
}

# 봉 경계 창 안에서 쓰는 빠른 확인(DB + 최근 10분 journal 만, 몇 초 안). 맞으면 0.
hold_fast() {
  PB=$(q "select entry_count||' '||qty||' '||pending_fill from pullback_state where user_id='mcmax33' and mode='LIVE'")
  W=$(q "select coalesce(sum(virtual_coin),0)||' '||coalesce(sum(virtual_coin_locked),0) from account_positions where user_id='mcmax33' and ticker='$TK'")
  NREQ=$(q "select count(*) from orders where state in ('REQUESTED','PARTIALLY_FILLED') and id not in ($OLD_IDS)")
  NNEW=$(journalctl -u tradebot --since "-10 min" --no-pager | grep -c "시장가 주문 접수")
  say "빠른 확인: pullback=$PB · 지갑=$W · 새 미체결 $NREQ · 최근 10분 주문 접수 $NNEW"
  WAGE=$(q "select cast((julianday('now','localtime')-julianday(substr(max(updated_at),1,19)))*86400 as int) from account_positions where user_id='mcmax33'")
  [ "${WAGE:-9999}" -le 180 ] || { say "FAIL 지갑 사본 ${WAGE}초 — 180초보다 오래됨"; return 1; }
  [ "$NREQ" -eq 0 ] || { say "FAIL 새 미체결 $NREQ"; return 1; }
  [ "$HOLD" = yes ] && return 0
  case "$PB" in "0 0.0 0"|"0 0 0") ;; *) say "FAIL 눌림목 0 아님"; return 1;; esac
  case "$W" in "0.0 0.0"|"0 0"|"0.0 0"|"0 0.0") ;; *) say "FAIL 지갑 0 아님"; return 1;; esac
  [ "$NNEW" -eq 0 ] || { say "FAIL 최근 10분 새 주문 접수"; return 1; }
  return 0
}

# 3분 봉 경계를 피함: 분%3==1 이고 5~45초. 봇 주문은 경계 뒤 약 10초에 나간다.
in_window() {
  M=$((10#$(date +%M))); S=$((10#$(date +%S)))
  [ $((M % 3)) -eq 1 ] && [ "$S" -ge 5 ] && [ "$S" -le 45 ]
}
# 창이 열릴 때 돌아옴(최대 약 3분 20초 기다림).
wait_window() {
  for i in $(seq 1 200); do in_window && return 0; sleep 1; done
  return 1
}
# 창 기다림 → 빠른 확인 → 재시작 바로 앞에서 아직 창 안인지 다시 봄. 벗어났으면 다음 창(최대 3번).
# 0 = 지금 재시작 가능 · 1 = 창 못 찾음 · 2 = 보유·미체결 다름
ready_to_restart() {
  for t in 1 2 3; do
    wait_window || return 1
    hold_fast || return 2
    if in_window; then say "OK 창 안($(date '+%T')) — 바로 재시작"; return 0; fi
    say "창 벗어남($(date '+%T')) — 다음 창 기다림"
  done
  return 1
}

# 엔진 재시작 + 기동 확인. 맞으면 0.
restart_engine() {
  RS=$(date '+%F %T')   # 이 시각 뒤 journal 만 본다(PID 재사용으로 옛 줄이 섞이지 않게)
  systemctl restart tradebot
  sleep 5
  [ "$(systemctl is-active tradebot)" = active ] || { say "FAIL 5초 뒤 tradebot not active"; return 1; }
  NP=$(systemctl show tradebot -p MainPID --value)
  say "OK tradebot active · 기동 $(systemctl show tradebot -p ExecMainStartTimestamp --value) · PID $NP · NRestarts $(systemctl show tradebot -p NRestarts --value) · 재시작 시각 $RS"
  for i in $(seq 1 36); do
    if journalctl -u tradebot _PID="$NP" --since "$RS" --no-pager | grep -q "BOOT-RESUME\] success user=mcmax33 mode=LIVE"; then
      say "OK BOOT-RESUME success"; return 0
    fi
    if journalctl -u tradebot _PID="$NP" --since "$RS" --no-pager | grep -q "BOOT-RESUME\] fail"; then say "FAIL BOOT-RESUME fail"; return 1; fi
    sleep 5
  done
  say "FAIL 180초 안에 BOOT-RESUME success 없음"; return 1
}

do_revert() {
  say "되돌림 시작: 끄는 파일 두고 git checkout $OLD (detached) → tradebot 재시작"
  touch "$OFF" && chmod 600 "$OFF"
  git checkout -q "$OLD" </dev/null || { say "🚨 FAIL checkout $OLD — 재시작하지 않고 멈춤"; return 1; }
  V=$(grep -o "v1\.[0-9.]*" pages/dashboard.py | head -1)
  say "되돌림 HEAD $(git rev-parse HEAD) · 버전 $V"
  if restart_engine; then
    say "OK 되돌림 기동. 서버는 detached HEAD — 다음 배포 전 git checkout main 필요. 끄는 파일은 둔 채 보고(지우기는 확인 뒤)"
    return 0
  fi
  say "🚨 되돌림 뒤에도 기동 실패 — 손으로 확인 필요"; journalctl -u tradebot -n 40 --no-pager | cut -c1-240; return 1
}

say "STAGE=$STAGE HOLD=$HOLD"

# ---------- 되돌림 ----------
if [ "$STAGE" = revert ]; then
  hold_check || { say "STOP 보유·미체결 조건 다름 — 되돌림 재시작 안 함(HOLD=yes 는 사용자 승인 뒤)"; exit 10; }
  ready_to_restart; RR=$?
  [ "$RR" -eq 0 ] || { say "STOP 되돌림 재시작 안 함(창 못 찾음=1 · 보유 다름=2 : $RR)"; exit 11; }
  do_revert; exit $?
fi

# ---------- 0. 정지선 (pre · go 공통) ----------
H=$(git rev-parse HEAD)
case "$H" in "$OLD"*) say "OK HEAD=$H";; *) say "FAIL HEAD=$H (기대 $OLD)"; exit 10;; esac
T=$(git status --porcelain --untracked-files=no | wc -l)
[ "$T" -eq 0 ] || { say "FAIL 추적 변경 $T 줄"; git status --porcelain --untracked-files=no; exit 11; }
V=$(grep -o "v1\.[0-9.]*" pages/dashboard.py | head -1)
[ "$V" = "$OLDVER" ] || { say "FAIL 버전 $V (기대 $OLDVER)"; exit 12; }
ENG0=$(systemctl show tradebot -p ExecMainStartTimestamp --value)
ENGR0=$(systemctl show tradebot -p NRestarts --value)
say "엔진 $(systemctl is-active tradebot) 기동 $ENG0 · NRestarts $ENGR0 · v2 $(systemctl is-active tradebot-v2) 기동 $(systemctl show tradebot-v2 -p ExecMainStartTimestamp --value)"
ls -l .env .streamlit/secrets.toml | awk '{print "비밀 파일", $1, $3, $9}'
NB=$(ls -a | grep -cE '^\.env.+')
[ "$NB" -eq 0 ] || say "주의 .env 사본 $NB 개(내용 출력 안 함)"
q "select 'REQUESTED', id, side, provider_uuid, requested_at from orders where id in ($OLD_IDS) order by id"
hold_check || exit 13

# ---------- A. 끄는 파일 + DB 백업 ----------
if [ "$STAGE" = pre ]; then
  touch "$OFF" && chmod 600 "$OFF" && say "OK 끄는 파일 $(ls -l $OFF | awk '{print $1}')"
  [ -f "$OFF" ] || { say "FAIL 끄는 파일 없음"; exit 14; }
  FREE=$(df --output=avail -B1 /root | tail -1)
  SZ=$(stat -c %s services/data/tradebot_mcmax33.db)
  [ "$FREE" -gt $((SZ * 3)) ] || { say "FAIL 디스크 여유 $FREE < DB 크기 3배"; exit 15; }
  BK=/root/backup/tradebot_mcmax33-$(date '+%Y%m%d-%H%M')-pre1204.db
  ( umask 077; timeout 900 sqlite3 "file:services/data/tradebot_mcmax33.db?mode=ro" ".backup '$BK'" ) || { say "FAIL 백업(900초 상한) — 덜 쓴 백업 지움"; rm -f "$BK"; exit 16; }
  chmod 600 "$BK"
  QC=$(sqlite3 -readonly "file:$BK?mode=ro" "pragma quick_check" | head -1)
  [ "$QC" = ok ] || { say "FAIL 백업 quick_check=$QC"; exit 17; }
  say "OK 백업 $(ls -l "$BK" | awk '{print $1, $5, $9}') · quick_check ok"
  say "DONE pre — 다음: 로컬 push 단계"
  exit 0
fi

[ "$STAGE" = go ] || { say "FAIL STAGE=$STAGE"; exit 8; }
[ -f "$OFF" ] || { say "FAIL 끄는 파일 없음 — pre 단계부터"; exit 14; }
ls /root/backup/*-pre1204.db >/dev/null 2>&1 || { say "FAIL pre1204 백업 없음 — pre 단계부터"; exit 16; }

# ---------- ④ 받기 (빨리 감기만) ----------
git fetch -q origin </dev/null || { say "FAIL fetch"; exit 20; }
OM=$(git rev-parse origin/main)
case "$OM" in "$NEW"*) say "OK origin/main=$OM";; *) say "FAIL origin/main=$OM (기대 $NEW) — push 단계 확인"; exit 21;; esac
git merge -q --ff-only origin/main </dev/null || { say "FAIL ff-only"; exit 22; }
H=$(git rev-parse HEAD)
case "$H" in "$NEW"*) say "OK 새 HEAD=$H";; *) say "FAIL 새 HEAD=$H — git checkout -q $OLD 하고 재시작 없이 멈춤"; git checkout -q "$OLD"; exit 23;; esac
V=$(grep -o "v1\.[0-9.]*" pages/dashboard.py | head -1)
[ "$V" = "$NEWVER" ] || { say "FAIL 버전 $V — git checkout -q $OLD 하고 재시작 없이 멈춤"; git checkout -q "$OLD"; exit 24; }
[ -f services/upbit_query_client.py ] || { say "FAIL upbit_query_client.py 없음 — checkout $OLD"; git checkout -q "$OLD"; exit 25; }
venv/bin/python -c "import services.upbit_query_client, engine.reconciler_singleton" >/dev/null 2>&1 \
  || { say "FAIL 새 모듈 import 실패 — checkout $OLD 하고 재시작 없이 멈춤"; git checkout -q "$OLD"; exit 26; }
say "OK 버전 $V · 새 모듈 import 됨"

# ---------- ⑤ 엔진만 재시작 ----------
# 재시작 직전에 멈출 때도 디스크 코드를 옛 것으로 되돌린다(엔진이 스스로 다시 뜨면 확인 없이 새 코드로 뜨지 않게 ·
# 같은 pre/go 를 다시 돌릴 수 있게). 끄는 파일은 둔 채 보고 — 지우기는 사용자 결정.
# 느린 확인(7일 journal)은 위 0) 정지선의 hold_check 에서 이미 했다. 여기서는 창 안의 빠른 확인만 한다.
ready_to_restart; RR=$?
[ "$RR" -ne 1 ] || { say "FAIL 봉 경계 창 못 찾음 — git checkout -q $OLD 하고 재시작 없이 멈춤(끄는 파일 그대로)"; git checkout -q "$OLD" </dev/null; say "HEAD $(git rev-parse HEAD)"; exit 27; }
[ "$RR" -ne 2 ] || { say "STOP 재시작 직전 보유·미체결 다름 — git checkout -q $OLD 하고 재시작 없이 멈춤(끄는 파일 그대로)"; git checkout -q "$OLD" </dev/null; say "HEAD $(git rev-parse HEAD)"; exit 28; }
V2S0=$(systemctl show tradebot-v2 -p ExecMainStartTimestamp --value)
if ! restart_engine; then
  journalctl -u tradebot -n 40 --no-pager | cut -c1-240
  do_revert
  exit 30
fi
NP=$(systemctl show tradebot -p MainPID --value)
J() { journalctl -u tradebot _PID="$NP" --since "$RS" --no-pager; }

# ---------- ⑥ 확인 ----------
FAIL=0
bad() { say "DIFF $*"; FAIL=1; }
J | grep -E "NOTIFY-COPY\] off|OR\] recovered pending|PULLBACK-RESTORE\] 결과|BOOT-RESUME\] success" | cut -c1-240
J | grep -q "NOTIFY-COPY\] off reason=파일" || bad "기동 줄에 [NOTIFY-COPY] off reason=파일 없음"
J | grep -q "OR\] recovered pending: 4" || bad "[OR] recovered pending: 4 아님"
UUIDS=$(q "select provider_uuid from orders where id in ($OLD_IDS)")
for i in $(seq 1 36); do
  NF=0; for u in $UUIDS; do J | grep -q "OR\] final .*uuid=$u" && NF=$((NF+1)); done
  [ "$NF" -ge 4 ] && break
  sleep 5
done
say "[OR] final 옛 주문 $NF/4 (최대 180초 기다림)"
J | grep "PULLBACK-RESTORE\] 결과" | cut -c1-240   # 기동 뒤 몇 초 늦게 찍힐 수 있어 다시 출력
[ "$NF" -eq 4 ] || bad "[OR] final 4줄 아님"
NA=0; for u in $UUIDS; do J | grep -q "OR\] audit_trades inserted: uuid=$u" && NA=$((NA+1)); done
say "audit_trades inserted 옛 주문 $NA/4"
[ "$NA" -eq 4 ] || bad "audit_trades inserted 4줄 아님"
NS=0; for u in $UUIDS; do NS=$((NS + $(J | grep "SPLIT-FILL\] applied" | grep -c "$u"))); done
[ "$NS" -eq 0 ] || bad "옛 주문 [SPLIT-FILL] applied $NS"
# [NOTIFY] sent 줄에는 uuid 가 없을 수 있어(notifier.py:222 kind·dedupe 만) 자동 판정하지 않는다 — 목록을 눈으로 확인.
say "재시작 뒤 [NOTIFY] sent 전체 $(J | grep -c 'NOTIFY\] sent') 줄(아래 목록을 읽어 옛 주문 관련인지 사람이 판단 · 기대: 기동 알림 말고 체결 알림 0)"
J | grep "NOTIFY\] sent" | cut -c1-200 | tail -5
C_Q=$(J | grep -c "UPBIT-QUERY\]")
C_E=$(J | grep -c "empty info from get_order")
C_JD=$(J | grep -c "JSONDecodeError")
C_ERR=$(J | grep -cE " ERROR | CRITICAL |Traceback")
C_429=$(J | grep -cE "status=429| 429 |Too Many")
say "[UPBIT-QUERY] $C_Q · empty info $C_E · JSONDecodeError $C_JD · ERROR/CRITICAL/Traceback $C_ERR · 429 $C_429"
[ "$C_Q" -eq 0 ] || bad "[UPBIT-QUERY] 실패 줄 $C_Q"
[ "$C_E" -eq 0 ] || bad "새 empty info $C_E"
[ "$C_ERR" -eq 0 ] || { bad "ERROR 줄 $C_ERR"; J | grep -E " ERROR | CRITICAL |Traceback" | tail -10 | cut -c1-240; }
[ "$C_429" -eq 0 ] || bad "429 $C_429"
q "select 'orders', id, side, state, executed_volume, executed_at from orders where id in ($OLD_IDS) order by id"
NR=$(q "select count(*) from orders where state in ('REQUESTED','PARTIALLY_FILLED')")
[ "$NR" -eq 0 ] || bad "orders REQUESTED·PARTIALLY_FILLED $NR"
q "select 'audit', id, timestamp, ticker, type, reason, price, qty from audit_trades where id>1565 order by id"
V=$(grep -o "v1\.[0-9.]*" pages/dashboard.py | head -1)
[ "$(systemctl show tradebot-v2 -p ExecMainStartTimestamp --value)" = "$V2S0" ] || bad "tradebot-v2 기동 시각이 바뀜"
say "3점: 서버 HEAD $(git rev-parse HEAD) · 버전 $V · tradebot 기동 $(systemctl show tradebot -p ExecMainStartTimestamp --value) NRestarts $(systemctl show tradebot -p NRestarts --value) · tradebot-v2 기동 $V2S0(그대로)"
[ "$(systemctl is-active tradebot)" = active ] || bad "tradebot not active"

if [ "$FAIL" -ne 0 ]; then
  say "STOP 확인 항목 다름 — 되돌리지 않음 · 끄는 파일 그대로 둠. 출력과 함께 사용자에게 보고"
  exit 40
fi

# ---------- ⑦ 끄는 파일 지움 ----------
rm -f "$OFF" && [ ! -f "$OFF" ] && say "OK 끄는 파일 지움 — 투자자 사본 다시 켜짐"
say "DONE go — 1시간 관찰은 따로(읽기 전용)"
