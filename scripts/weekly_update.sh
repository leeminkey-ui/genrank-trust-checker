#!/usr/bin/env bash
# GenRank.com 주간 에디션 자동 갱신 (로컬 cron / 수동 실행용).
#
#   1) scripts/fetch_data.py --check-new-week 로 /runs?language=ko 를 확인
#   2) 새 completed 에디션이 있을 때만: fetch_data.py --refresh → verify_data.py → build_static.py
#   3) data/·정적 HTML 변경을 커밋하고 origin main 으로 푸시 (GitHub Pages 자동 배포)
#
# 왜 GitHub Actions가 아닌가: 이 저장소의 OAuth 토큰에 workflows 권한이 없어 .github/workflows/를
# 푸시할 수 없다. 그래서 로컬 cron으로 이 스크립트를 주기 실행한다.
#
# 사용법:
#   GENRANK_API_KEY=... ./scripts/weekly_update.sh              # 확인 → 갱신 → 커밋 → 푸시
#   GENRANK_API_KEY=... ./scripts/weekly_update.sh --no-push    # 커밋까지만
#   GENRANK_API_KEY=... ./scripts/weekly_update.sh --dry-run    # 새 주차 확인만
#
# cron 예시 (매일 04:00 KST; 새 주차가 없으면 /runs 1회 호출 후 바로 종료):
#   0 4 * * * cd /path/to/genrank-trust-checker && GENRANK_API_KEY=... ./scripts/weekly_update.sh >> .cache/weekly_update.log 2>&1
set -uo pipefail
cd "$(dirname "$0")/.."

PUSH=1
DRY=0
for a in "$@"; do
  case "$a" in
    --no-push) PUSH=0 ;;
    --dry-run) DRY=1 ;;
    *) echo "unknown option: $a" >&2; exit 64 ;;
  esac
done

PY="${PYTHON:-python3}"
LOG() { echo "[$(date '+%F %T %Z')] $*"; }

if [ -z "${GENRANK_API_KEY:-}" ]; then
  echo "✗ GENRANK_API_KEY 가 환경변수에 없어요. (키는 비밀 금고/환경변수로만 주입)" >&2
  exit 2
fi

LOG "check-new-week"
"$PY" scripts/fetch_data.py --check-new-week
rc=$?
if [ "$rc" -eq 1 ]; then
  LOG "새 주차 없음 — 종료"
  exit 0
fi
if [ "$rc" -ne 0 ]; then
  LOG "✗ check-new-week 실패 (exit $rc)"
  exit "$rc"
fi

LOG "새 주차 발견 — 스냅샷 갱신 시작"
if [ "$DRY" -eq 1 ]; then
  LOG "(dry-run) refresh 생략"
  exit 0
fi

"$PY" scripts/fetch_data.py --refresh || { LOG "✗ fetch_data.py --refresh 실패"; exit 1; }
"$PY" scripts/verify_data.py || { LOG "✗ verify_data.py 실패"; exit 1; }
"$PY" scripts/build_static.py || { LOG "✗ build_static.py 실패"; exit 1; }

WEEK=$("$PY" - <<'PYEOF'
import json
print(json.load(open("data/genrank_snapshot.json", encoding="utf-8"))["meta"]["week_start"])
PYEOF
)

git add -A
if git diff --cached --quiet; then
  LOG "커밋할 변경 없음 (${WEEK})"
  exit 0
fi
git commit -m "data: GenRank 주간 에디션 갱신 (${WEEK}주)" || { LOG "✗ git commit 실패"; exit 1; }
if [ "$PUSH" -eq 1 ]; then
  LOG "git push origin main"
  git push origin main || { LOG "✗ push 실패 — 로컬 커밋은 남아 있어요"; exit 1; }
fi
LOG "완료: ${WEEK}"
