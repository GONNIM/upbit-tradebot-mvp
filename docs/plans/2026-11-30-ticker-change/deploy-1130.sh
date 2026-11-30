#!/bin/bash
# 1130-01·02 (+1125-01) 배포 — tradebot-v2 만 재시작. 엔진(tradebot)은 건드리지 않는다.
# 실행(배포):   ssh root@orionhunter7.cafe24.com 'bash -s' -- eb79132 16ee17b v1.2026.11.30.1451 new < deploy-1130.sh
# 실행(되돌림): ssh root@orionhunter7.cafe24.com 'bash -s' -- 16ee17b <되돌림커밋> <되돌림버전> revert < deploy-1130.sh
#   MODE=new    → v2/ticker_change.py 가 있어야 함 · save.js 에 ticker_unknown 이 있어야 함
#   MODE=revert → 두 검사를 건너뜀(되돌림 커밋은 그 파일을 지우므로)
# 0~1단계에서 실패하면 서버 코드는 바뀌지 않았거나(0·12) 빨리 감기 전후(13~15) 상태다. 15 이후 실패는 화면 서비스가 옛 코드로 도는 중이니 출력을 보고 판단.
set -u
OLD="${1:?OLD}"; NEW="${2:?NEW}"; NEWVER="${3:?NEWVER}"; MODE="${4:?MODE new|revert}"
case "$MODE" in new|revert) ;; *) echo "FAIL MODE=$MODE"; exit 8;; esac
R=/root/upbit-tradebot-mvp
cd "$R" || exit 9
say() { echo "[$(date '+%F %T')] $*"; }

# 0. 정지선
H=$(git rev-parse HEAD)
case "$H" in "$OLD"*) say "OK HEAD=$H";; *) say "FAIL HEAD=$H (기대 $OLD)"; exit 10;; esac
T=$(git status --porcelain --untracked-files=no | wc -l)
[ "$T" -eq 0 ] || { say "FAIL 추적 변경 $T 줄"; git status --porcelain --untracked-files=no; exit 11; }
ENG0=$(systemctl show tradebot -p ExecMainStartTimestamp --value)
ENGR0=$(systemctl show tradebot -p NRestarts --value)
say "엔진 기동 $ENG0 · NRestarts $ENGR0 · tradebot-v2 $(systemctl is-active tradebot-v2) · 기동 $(systemctl show tradebot-v2 -p ExecMainStartTimestamp --value)"
sqlite3 -readonly "file:services/data/tradebot_mcmax33.db?mode=ro" \
  "select 'pullback_state', ticker, interval, entry_count, qty, pending_fill from pullback_state where user_id='mcmax33'"

# 1. 코드 받기(빨리 감기만)
git fetch -q origin || { say "FAIL fetch"; exit 12; }
OM=$(git rev-parse origin/main)
case "$OM" in "$NEW"*) say "OK origin/main=$OM";; *) say "FAIL origin/main=$OM (기대 $NEW)"; exit 12;; esac
git merge -q --ff-only origin/main || { say "FAIL ff-only"; exit 13; }
H=$(git rev-parse HEAD)
case "$H" in "$NEW"*) say "OK 새 HEAD=$H";; *) say "FAIL 새 HEAD=$H"; exit 14;; esac
V=$(grep -o "v1\.[0-9.]*" pages/dashboard.py | head -1)
[ "$V" = "$NEWVER" ] || { say "FAIL 버전 $V (기대 $NEWVER)"; exit 15; }
say "OK 버전 $V"
if [ "$MODE" = new ]; then
  [ -f v2/ticker_change.py ] || { say "FAIL v2/ticker_change.py 없음"; exit 15; }
fi

# 2. 화면 서비스만 재시작
RS=$(date '+%Y-%m-%d %H:%M:%S')
systemctl restart tradebot-v2
sleep 4
[ "$(systemctl is-active tradebot-v2)" = active ] || { say "FAIL v2 4초 뒤 not active"; journalctl -u tradebot-v2 -n 30 --no-pager; exit 16; }
sleep 10
[ "$(systemctl is-active tradebot-v2)" = active ] || { say "FAIL v2 14초 뒤 not active"; journalctl -u tradebot-v2 -n 30 --no-pager; exit 17; }
say "OK v2 active · 기동 $(systemctl show tradebot-v2 -p ExecMainStartTimestamp --value) · NRestarts $(systemctl show tradebot-v2 -p NRestarts --value)"

# 3. 엔진 그대로인지
ENG1=$(systemctl show tradebot -p ExecMainStartTimestamp --value)
[ "$ENG1" = "$ENG0" ] || { say "FAIL 엔진 기동 시각이 바뀜 $ENG0 → $ENG1"; exit 18; }
say "OK 엔진 그대로 $ENG1 · NRestarts $(systemctl show tradebot -p NRestarts --value)"

# 4. 응답 확인(서버 안 · 세션 없이) — 기대값과 다르면 출구 19
chk() {  # 경로 기대코드
  c=$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:8502$1")
  if [ "$c" = "$2" ]; then say "OK HTTP $1 → $c"; else say "FAIL HTTP $1 → $c (기대 $2)"; exit 19; fi
}
chk /v2/ 401
chk /v2/static/save.js 200
chk /v2/static/backtester.html 200
if [ "$MODE" = new ]; then
  chk "/v2/api/params/ticker-check?source=upbit&symbol=KRW-PROM" 401
  n=$(curl -s "http://127.0.0.1:8502/v2/static/save.js" | grep -c "ticker_unknown")
  [ "$n" -ge 1 ] || { say "FAIL save.js 에 ticker_unknown 없음(옛 파일)"; exit 19; }
  say "OK save.js ticker_unknown $n 줄"
fi

# 5. 오류 줄(재시작 시각 뒤만) — 0 이 아니면 출구 20
E=$(journalctl -u tradebot-v2 --since "$RS" --no-pager | grep -cE "Traceback|ERROR| 5[0-9][0-9] ")
[ "$E" -eq 0 ] || { say "FAIL v2 오류 줄 $E (재시작 $RS 뒤)"; journalctl -u tradebot-v2 --since "$RS" --no-pager | tail -20; exit 20; }
say "OK v2 오류 줄 0 (재시작 $RS 뒤)"
sqlite3 -readonly "file:services/data/tradebot_mcmax33.db?mode=ro" \
  "select 'wallet_rows', count(*), min(updated_at), max(updated_at) from account_positions where user_id='mcmax33'; select 'engine_status', is_running, last_mode from engine_status where user_id='mcmax33'"
say "DONE"
