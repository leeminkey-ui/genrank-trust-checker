#!/usr/bin/env bash
# GenRank.com API v2 주간 자동 갱신 — 매주 월·화 07:30 KST 실행용.
#
# 하는 일
#   1) scripts/fetch_genrank_api.py 가 /runs?language=ko 로 새 주 측정(completed)을 확인하고,
#      새 에디션일 때만 /categories/{key}/rankings?language=ko 로 9개 분야 순위를 다시 읽는다.
#      (API 키는 환경변수 GENRANK_API_KEY 에서만 읽고 파일·로그·화면에 쓰지 않는다.)
#   2) data/course_data.json · .js · 정적 HTML 전체 재생성, verify_v9.py 무결성 검사
#   3) data/ 나 정적 산출물이 바뀌었을 때만 커밋하고 main 에 푸시 → GitHub Pages 자동 재배포
#
# 실행
#   GENRANK_API_KEY=... bash scripts/weekly_refresh.sh            # 새 에디션일 때만 갱신
#   GENRANK_API_KEY=... bash scripts/weekly_refresh.sh --force    # 같은 에디션이어도 다시 읽음
#   bash scripts/weekly_refresh.sh --check                        # /runs 만 호출해 새 에디션 확인(쓰기 없음)
#
# GitHub Actions 에서는 .github/workflows/refresh-genrank.yml (내용: docs/refresh-genrank.workflow.yml) 이
# 같은 일을 한다. 저장소 Settings → Secrets → Actions 에 GENRANK_API_KEY 를 넣으면 된다.
set -euo pipefail
cd "$(dirname "$0")/.."

MODE="${1:-}"
if [ "$MODE" = "--check" ]; then
  python3 scripts/fetch_genrank_api.py --check
  exit 0
fi

python3 scripts/fetch_genrank_api.py ${MODE:+$MODE}
python3 scripts/build_course_data.py
python3 scripts/build_v9.py
python3 scripts/verify_v9.py

if git diff --quiet -- data/ index.html c/ e/ course/ insights/ sitemap.xml og-image.png app.js styles.css 2>/dev/null; then
  echo "변경 없음 — 커밋하지 않습니다. (최신 에디션 유지)"
  exit 0
fi

STAMP="$(TZ=Asia/Seoul date '+%Y-%m-%d %H:%M KST')"
EDITION="$(python3 -c 'import json;print(json.load(open("data/genrank_v9_rankings.json"))["edition"]["week_start"])')"
git add -A data/ index.html c/ e/ course/ insights/ sitemap.xml og-image.png app.js styles.css 2>/dev/null || true
git -c user.name="꽃한소담 (주간 자동 갱신)" -c user.email="leeminkey@gmail.com" \
  commit -q -m "data: GenRank.com API v2 주간 자동 갱신 — ${EDITION} 에디션 (${STAMP})"
git push origin main
echo "✓ ${EDITION} 에디션 갱신·푸시 완료 (${STAMP})"
