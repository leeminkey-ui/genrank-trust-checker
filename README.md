# AI 주말 코스 동선 검증기 — AI 추천 카페·맛집·명소·숙소를 동선·예산·영업조건으로 검증하는 주말 코스 플래너

> **AI 주말 코스 동선 검증기** (v9.1) · GenRank.com 개발 공모전 2027 · 개발 트랙 · 팀 꽃한소담
> 배포: <https://leeminkey-ui.github.io/genrank-trust-checker/> (GitHub Pages, 정적 파일 · 사용자는 로그인·설치·API 키 불필요)
> **순위 데이터는 서버(GitHub Actions 주간 작업)가 GenRank.com API v2를 실제로 호출해 주간 자동 갱신합니다** → [3-A. GenRank.com API v2 호출·주간 자동 갱신](#3-a-genrankcom-api-v2-호출주간-자동-갱신)

**v9 한 줄 요약** — GenRank.com의 AI 추천 순위(2026-12-27 에디션 · 방법론 v7.3)와 실제 권역별 지점 좌표·영업정보(OpenStreetMap)를 엮어, **AI가 추천한 카페·맛집·명소·숙소를 타임라인·동선 지도·예상 지출·영업 조건(체크인 15:00·브레이크타임·피크타임)으로 검증**하는 주말 코스 플래너입니다. 첫 화면에서 권역·일정·인원·예산·기준을 고르면 즉시 타임라인과 동선 지도가 바뀌고, 정류장을 같은 권역의 다른 GenRank 후보로 교체하면 이동 시간·예상 지출·영업 조건 충돌이 실시간으로 다시 계산됩니다. `.ics` 일정표 다운로드, 공유 URL(`?c=…`), 주말 코스 보관함(localStorage), 주간 에디션 갱신으로 다시 찾을 이유를 만듭니다.

---

## 1. 무엇을, 왜

**질문**: “AI가 1위라는데, 그 카페·맛집·숙소를 주말 코스로 짜면 실제로 돌아다닐 만할까? 이동 시간·예산·영업시간은?”

**이 서비스가 아니면 알 수 없던 사실** — GenRank.com 순위 데이터와 지리·시간·요금 데이터를 교차해야만 나오는 계산을 첫 화면에서 바로 보여 줍니다.

| 권역 · 조건 | AI 최다 추천 그대로 | 검증 결과 (앱이 고친 코스) |
| --- | --- | --- |
| 서울 성수·서울숲 · 당일치기 | 빽다방(4위) → **하남돼지집(7위) 12:30** → 서울숲(2위) → 뚜레쥬르(8위) → 백채(10위)<br>**“16:00 오픈 전 도착 · 210분 대기” 충돌 1건** | 점심에 백채김치찌개(10위) 배치, 하남돼지집은 저녁 18:00으로 이동 → **충돌 0건** · 6.5km · 59분 · 교통비 3,000원 · 1인 38,500원 |
| 서울 연남·홍대 · 당일치기 | ‘AI 최다 추천’ 명소 **서울식물원(5위)은 권역 중심에서 8.0km** → 대중교통 39분 · 2,000원 | 같은 명소 슬롯의 권역 안 후보 **경의선 숲길(159위) 0.3km**로 바꾸면 이동 24.4km·118분 → **동선 최단 기준 6.1km·56분** |
| 인천 송도 · 당일치기 | 해변 9위 **인천 을왕리해수욕장은 24.6km** → **택시 57분 · 34,100원** (왕복 기준 교통비 총 70,300원) | 같은 슬롯 **송도 센트럴파크(77위) 0.4km** → 동선 최단 기준 **9.8km · 73분 · 4,500원** |
| 부산 해운대 · 1박 2일 | AI 최다 추천: 14.8km · 114분 · 교통비 4,500원 · 1인 217,000원 | **동선 최단: 6.8km · 62분 · 3,000원 · 1인 204,000원** (그랜드 조선 부산 69위 → 그랜드 조선 0.1km 거리) |
| 서울 성수·서울숲 · 기준 비교 | **AI 최다 추천** 6.5km·59분·1인 38,500원 | **동선 최단** 1.6km·26분·0원·1인 51,500원 / **가성비** 3.4km·49분·0원·**1인 31,500원(–7,000원)** |

그 밖에 첫 화면의 “이 서비스가 아니면 알 수 없던 사실” 패널이 즉시 계산하는 것:

1. **AI 1위 그대로 vs 검증 통과 코스** — 이동 km·분, 교통비, 1인 지출, 영업조건 충돌 건수 비교.
2. **영업 조건 충돌** — 도착~종료 시간이 오픈 전·마감 후·브레이크타임·체크인 전에 걸리는 후보를 찾아내고, 앱이 어떤 후보로 대체했는지 보여 줍니다. (예: 점심 12:30에 하남돼지집 16:00 오픈 → 210분 대기 → 백채김치찌개로 대체, 하남돼지집은 저녁 18:00 배치)
3. **권역 밖 후보** — GenRank 백분위(순위÷전체)가 높아도 6km 밖이면 동선이 꼬입니다. 같은 슬롯·같은 권역의 대안과 이동·교통비를 나란히 보여 줍니다.
4. **숙소 동선 검증** — 1박 2일로 바꾸면 붙는 GenRank 숙소(체크인 15:00·강릉 세인트존스 주말·성수기 16:00)와 권역 중심 거리·1박 요금. 성수·연남처럼 권역 안에 상위 숙소가 없는 경우 가장 가까운 숙소(예: 성수 → 반얀트리 클럽 앤 스파 서울 81위 4.5km)와 이동 시간을 솔직하게 보여 줍니다.
5. **이번 주 순위 변동** — 2026-12-27 에디션에서 성수 후보 16곳 중 15곳의 순위가 지난주와 달라졌습니다(예: 백채김치찌개 20위→10위, 서울숲 3위→2위). 다음 에디션(2027-01-03)이 나오면 보관한 코스에 “새 에디션 반영” 배지가 붙습니다.

**누구를 위해, 언제**: 주말에 어디 갈지 AI에게 물어보고 그대로 움직이려는 사람 · 카페·맛집·숙소를 한 동선으로 묶고 싶은 사람 · AI가 추천한 1위만 따라가면 이동·대기·지출이 어떻게 새는지 눈으로 확인하고 싶은 사람. 로그인·설치·API 키가 필요 없고, 기본 코스는 JavaScript 없이 첫 HTML에 그대로 들어 있습니다.

---

## 2. 첫 화면 사용법 (설치·설명 없이 3초)

1. **권역** — 서울 성수·서울숲 / 서울 연남·홍대 / 인천 송도 / 부산 해운대 / 강릉 경포·안목 (5개 권역, 91개 실제 지점·장소)
2. **일정** — 당일치기(5개 정류장) / 1박 2일(8개 정류장 · 숙소 포함)
3. **인원** (1·2·4인) · **1인 예산** (5만·10만·20만·30만 원)
4. **코스 기준** — AI 최다 추천 / 동선 최단 / 가성비
5. 결과: **세로 타임라인**(도착–출발 시각·이동 구간·GenRank 순위 칩·지난주 대비 ▲▼·영업 OK/충돌/피크타임 플래그·가격) + **동선 지도**(SVG 좌표 투영, 권역 밖 후보는 가장자리 칩) + **요약 바**(총 이동·교통비·1인 예상 지출·예산 대비·영업조건)
6. **정류장 교체** — 각 정류장의 “다른 후보로 교체”를 누르면 같은 권역·같은 슬롯 후보 전부가 **GenRank 순위·이동 거리/시간·도착 시각 영업 OK 여부·1인 예산 증감**과 함께 나옵니다. 하나 고르면 나머지 슬롯은 남은 후보 중 기준에 맞는 곳으로 자동 재선택됩니다.
7. **저장·공유·캘린더** — `.ics` 일정표(이번 주 토요일·일요일 날짜, TZID Asia/Seoul, LOCATION·DESCRIPTION·VALARM), 공유 URL(`?c=…` 로 코스·교체 상태 그대로 재현), 주말 코스 보관함(localStorage, 최대 12개, 저장 당시 에디션 기록).

---

## 3. 데이터 — 출처: GenRank.com

- **순위·점수·지난주 순위**: **출처: GenRank.com** — GenRank.com API v2 (한국어 지수, **2026-12-27 에디션 · 방법론 v7.3**, 이전 에디션 2026-12-20), 2026-12-31 `scripts/fetch_genrank_api.py` 가 실제로 호출해 `data/genrank_v9_rankings.json` 에 그대로 저장했고 보정하지 않았습니다(호출 기록: `data/genrank_api_status.json`).

### 3-A. GenRank.com API v2 호출·주간 자동 갱신

**호출하는 GenRank.com API v2 경로** (Base `https://www.genrank.com/api/v2`, 문서 `https://www.genrank.com/api/v2/docs.md`):

| 메서드·경로 | 파라미터 | 하는 일 |
| --- | --- | --- |
| `GET /runs` | `language=ko`, `weeks=4` | 주간 측정 상태 확인. `scope=national`·`status=completed` 인 **최신 완료 에디션**을 고른다. 새 주 측정이 아직 `running` 이면 갱신을 미룬다. |
| `GET /categories/{key}/rankings` ×9 분야 | `language=ko`, `week=<에디션>`, `limit`, `offset` | 새 에디션일 때만 9개 분야 순위를 다시 읽는다(`places-travel-attractions` 는 offset 0·100·200 페이지). `rank·slug·name·score·previous_rank` 를 그대로 저장. |

- **호출 코드**: `scripts/fetch_genrank_api.py` (실제 HTTP 호출·재시도·검증) → `data/genrank_v9_rankings.json` · `data/genrank_api_status.json`. 옛 이름 `scripts/fetch_rankings_v9.py` 는 같은 구현을 부르는 래퍼다.
- **API 키**: 환경변수 `GENRANK_API_KEY`(GitHub Actions 에서는 `secrets.GENRANK_API_KEY`)로만 읽고, 파일·로그·저장소·화면·브라우저 어디에도 쓰지 않는다. `git grep -n "grk_"` · `verify_v9.py` 로 키 유출 0 을 검사한다.
- **주간 자동 갱신 절차**
  1. `docs/refresh-genrank.workflow.yml` — GitHub Actions 워크플로 내용. 저장소의 `.github/workflows/refresh-genrank.yml` 로 두면 **매주 월요일·화요일 07:30 KST**(`cron: '30 22 * * 0'`, `'30 22 * * 1'`)와 `workflow_dispatch` 로 실행된다: 체크아웃 → `fetch_genrank_api.py` → `build_course_data.py` → `build_v9.py` → `verify_v9.py` → `data/`·정적 페이지가 바뀌면 자동 커밋·`main` 푸시(GitHub Pages 자동 재배포).
     - **지금 상태**: 연결된 GitHub App 토큰에 `workflows` 쓰기 권한이 없어 `.github/workflows/` 에 푸시할 수 없어, 워크플로 내용을 `docs/refresh-genrank.workflow.yml` 로 저장소에 커밋해 두었다. 활성화 방법(관리자 `leeminkey-ui`): ① GitHub 저장소 **Settings → Secrets and variables → Actions → New repository secret** 에 이름 `GENRANK_API_KEY`, 값은 본인 GenRank.com API 키 → ② **Settings → Actions → General → Workflow permissions: Read and write** → ③ **Add file → Create new file** 로 경로 `.github/workflows/refresh-genrank.yml` 를 만들고 `docs/refresh-genrank.workflow.yml` 내용을 붙여넣어 커밋 → ④ **Actions → refresh-genrank → Run workflow** 로 첫 실행 확인.
  2. `scripts/weekly_refresh.sh` — 같은 절차를 로컬·예약 작업(Pickle 주간 예약: 월·화 07:30 KST)에서 실행: `GENRANK_API_KEY=… bash scripts/weekly_refresh.sh` (또는 `--force` / `--check`). API 호출 → 데이터·정적 페이지 재생성 → 검증 → 변경 시 커밋·푸시까지 한 번에 한다.
- **안정성 처리(API·화면 공통)**
  - 요청 타임아웃 20초(브라우저는 8초), 요청 간 2.2초 간격(분당 30회 제한 안에서). **1.5초 넘게 걸린 요청은 `slow_requests` 에 기록**.
  - `429`·`500`·`503`: `Retry-After`(없으면 지수 백오프)만큼 기다렸다가 최대 4회 재시도. `401`·`403`·`404` 는 원인 코드만 남기고 바로 실패. `ETag`/`If-None-Match` 로 `304` 이면 이전 캐시를 사용.
  - **빈 응답 거부**: `rankings=[]`·`total=0`·`week_start` 없음·요청 주와 응답 주 불일치는 `EmptyResultError` 로 거부하고 기존 스냅샷을 덮어쓰지 않는다.
  - 모든 호출 결과는 `data/genrank_api_status.json`(확인 시각·에디션·요청 수·재시도·느린 요청·최장 응답 ms·남은 쿼터·마지막 오류)에 남는다.
- **화면(app.js)의 GenRank.com API v2 연동과 폴백**
  - GenRank.com API v2 는 **CORS 헤더를 보내지 않아 브라우저에서 직접 호출할 수 없고, 키를 페이지에 넣으면 공개**된다(문서: “Call the API from a server”). 그래서 키는 서버에만 두고, 화면은 ① “API 새로고침” 시 실제 엔드포인트 `https://www.genrank.com/api/v2/runs?language=ko&weeks=2` 를 키 없이 호출해 보고(CORS·401 로 차단되면 그 사실을 안내) ② 서버 주간 작업이 갱신한 같은 출처 스냅샷 `data/genrank_api_status.json`·`data/genrank_v9_rankings.json` 을 `cache: 'no-store'` 로 다시 읽어 새 에디션 여부를 확인한다. 새 에디션이 배포돼 있으면 “새 에디션 배포됨 — 페이지 새로 고침” 안내를 띄운다.
  - **느린 응답**: 1.5초 넘게 걸리면 `#slow-loading-banner`(“응답이 느립니다 — 캐시 스냅샷 먼저 표시”) → 끝나면 실제 소요 시간과 함께 유지.
  - **API 오류**: `#error-banner` 에 원인(HTTP 상태·타임아웃·네트워크 등) + **다시 시도** 버튼 + “대신 캐시 스냅샷(2026-12-27 에디션·빌드 2026-12-31)으로 표시 중” 폴백 안내.
  - **빈 결과**: `#empty-banner`(“빈 결과 — 순위 0건”) + **다시 불러오기**·**조건 초기화** 버튼. 정류장 교체 패널의 후보 검색(`.swap-filter`)이 0건이면 `#empty-state`(“검색 결과 0곳” + 검색 지우기·조건 초기화), 코스 후보가 0곳이면 타임라인에 `#empty-state` 안내.
  - 테스트·시연용 상태 재현: `?sim=slow` / `?sim=error` / `?sim=empty` / `?sim=ok` (외부 요청 없이 같은 상태를 재현).
- **결과 옆 GenRank.com 원문 링크**: 타임라인의 각 정류장에 `{브랜드} GenRank 원문 보기`(`/ko-kr/e/{slug}`) · `{분야} 순위 원문`(`/ko-kr/c/{key}`), 교체 후보 한 줄마다와 발견 카드 5개에도 `원문 보기` 링크가 붙는다. 분야(`/c/{key}/`)·브랜드(`/e/{slug}/`) 정적 페이지에도 원문 링크가 있다.

| 분야 (GenRank category key) | 이 앱에서 쓰는 곳 | 가져온 순위 |
| --- | --- | --- |
| `places-cafes` 카페·베이커리 | 오전/오후 카페 후보 | 상위 100 |
| `services-restaurant-brands` 외식 프랜차이즈 | 맛집 후보(맘스터치·샐러디·버거킹·BBQ·bhc·교촌치킨·맥도날드 등) | 상위 100 |
| `places-dining-korean` 한식당 | 맛집 후보(하남돼지집·백채김치찌개·오봉집·한솥도시락·본죽&비빔밥·두찜·명륜진사갈비) | 상위 40 |
| `places-dining-western` 양식당 | 맛집 후보(애슐리 퀸즈·아웃백·미도인 성수) | 상위 40 |
| `places-dining-japanese` 일식당 | 맛집 후보(스시로) | 상위 40 |
| `places-dining` 식당 | 교차 확인(탕화쿵푸마라탕 1위·스시로 2위 등) | 상위 40 |
| `places-travel-attractions` 관광 명소 | 오후 산책 후보(서울숲 2위·서울식물원 5위·블루라인파크 66위·더베이101 73위·해동 용궁사 147위·경의선 숲길 159위 등) | 상위 300 |
| `places-travel-beaches` 해변 | 해변 후보(강릉 경포대해수욕장 1위·부산 해운대해수욕장 5위·인천 을왕리해수욕장 9위·안목해변 18위) | 상위 40 |
| `places-accommodations` 호텔·숙박 | 1박 2일 숙소 후보(파라다이스 호텔 부산 5위·강릉 세인트존스 호텔 6위·시그니엘 부산 10위·소피텔 앰배서더 서울 18위·신라스테이 마포 40위 등) | 상위 100 |

- **좌표·주소·일부 영업시간**: **OpenStreetMap contributors (ODbL)** — Nominatim·Overpass로 2026-12-30 조회, 일부는 공개 안내(공식 홈페이지·관광공사·공개 지도 정보)로 확인. 영업시간은 확인된 곳을 우선 표시하고 나머지는 브랜드 표준값이며 화면에 “(OSM)”·“(공개 안내)”로 출처를 구분했습니다.
- **예상 지출·이동 시간**: 공개 메뉴·요금 기준 **추정치**이며 GenRank.com 공식 지표가 아닙니다 (화면·README에 산식 공개).
- 기존 스냅샷 `data/genrank_snapshot.json`(2026-12-20 · 26개 분야)은 정적 분야/브랜드 페이지(`c/*`, `e/*`)의 나머지 17개 분야에 그대로 쓰고, 9개 주말 코스 분야는 최신 2026-12-27 에디션으로 덮어썼습니다.

---

## 4. 산식 (화면에 그대로 공개)

- **거리**: Haversine 직선거리 × 1.28 (도로 우회 계수)
- **이동 수단·시간·요금**
  - 도보: 직선거리 ≤ 1.25km → 도로거리 ÷ 4.3km/h, 요금 0
  - 대중교통: ≤ 12km → 8분 + 도로거리 ÷ 20km/h, 1,500원(≤6km) / 2,000원
  - 택시: > 12km → 5분 + 도로거리 ÷ 40km/h, 4,800원 + (도로거리 − 1.6km) × 900원 (100원 단위 반올림)
- **영업 조건 검사** (도착~종료 시간 기준)
  - 오픈 전 도착 · 마감 후 종료 · 브레이크타임 겹침 · 숙소 체크인 전 도착 → **충돌(hard)**: ‘AI 최다 추천’·‘동선 최단’·‘가성비’ 자동 선택에서 제외하고 다음 후보 사용
  - 피크타임 겹침 → **경고(soft)**: 표시만 함
- **AI 최다 추천**: 슬롯별 권역 내 후보를 해당 분야 **백분위(순위 ÷ 전체 브랜드 수)** 오름차순으로 정렬(동률이면 이동시간) → 1순위
- **동선 최단**: 이전 정류장에서 이동 시간이 가장 짧은 후보 → 1순위
- **가성비**: (1인 가격 + 이동 요금)이 가장 낮은 후보 → 1순위
- **예상 지출**: 슬롯별 1인 추정가 합. 숙박은 1박 2인 1실 요금을 인원수로 나눈 값(2인 초과 시 방 2개).
- **일정 창**: 당일치기 10:30 카페(60분) → 12:30 점심(80) → 14:30 산책(90) → 16:30 카페(50) → 18:00 저녁(80) / 1박 2일은 숙소 체크인 16:30·저녁 18:30 + 2일차 09:30 카페(60)·11:00 산책(60)·12:30 점심(80). 창보다 늦게 도착하면 그만큼 뒤 일정이 밀립니다.

---

## 5. 로컬 실행·갱신

```bash
cd projects/genrank-trust-checker
python3 -m http.server 8000          # → http://localhost:8000

# ① GenRank.com API v2 호출 — 새 에디션일 때만 갱신 (키는 환경변수로만, 파일·로그에 쓰지 않음)
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_genrank_api.py            # /runs 확인 → 새 에디션이면 9개 분야 재조회
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_genrank_api.py --force    # 같은 에디션이어도 다시 읽음
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_genrank_api.py --check    # /runs 만 호출해 새 에디션 확인

# ①-대안: 주간 자동 갱신 한 번에 (API 호출 → 재빌드 → 검증 → 변경 시 커밋·푸시)
GENRANK_API_KEY="<발급 키>" bash scripts/weekly_refresh.sh

# ② 코스 데이터 재생성 (curated 지점 + 순위 → data/course_data.json · .js)
python3 scripts/build_course_data.py

# ③ 정적 HTML 전체 재생성 (index.html · course/{area}/ ×5 · c/{key}/ ×32 · e/{slug}/ ×419 · insights/ · sitemap.xml(458 URL) · robots.txt · og-image.png)
python3 scripts/build_v9.py

# ④ 무결성 검사 (순위·좌표·정합, API 연동·오류 안내, 이모지 0, API 키 유출 0)
python3 scripts/verify_v9.py

# ④-2 API 호출 단위 테스트 (네트워크 없이 재시도·304 캐시·빈 응답 거부 검증)
python3 scripts/test_fetch_api.py

# ⑤ 브라우저 E2E (Playwright Chromium 필요 · 1280/375 · 정상/느린 응답/오류/빈 결과/인라인 원문 링크)
python3 scripts/test_v9_e2e.py
```

- 파일: `scripts/course_core.py`(이동·영업조건·코스 산식, `app.js`와 1:1) · `scripts/build_course_data.py`(91개 지점 큐레이션 + GenRank 순위 연결) · `scripts/build_v9.py`(정적 프리렌더) · **`scripts/fetch_genrank_api.py`**(GenRank.com API v2 호출·재시도·빈 응답 거부·상태 기록) · `scripts/fetch_rankings_v9.py`(호환 래퍼) · **`scripts/weekly_refresh.sh`** · **`docs/refresh-genrank.workflow.yml`** · `scripts/verify_v9.py` · `scripts/test_v9_e2e.py`.
- `data/genrank_v9_rankings.json`은 API 응답의 순위만 담은 공개 데이터, `data/genrank_api_status.json`은 API 호출 기록이고, **API 키는 어디에도 저장하지 않습니다** (`.gitignore`가 `.env*`·`*.key`·`.cache/` 제외, `verify_v9.py`가 저장소 전체에서 `grk_…` 문자열 0건 확인).

---

## 6. 검증 결과 (2026-12-31 · Playwright 헤드리스 Chromium · 99개 체크 통과 + 단위 테스트 9개)

- **GenRank.com API v2 실제 호출**: `scripts/fetch_genrank_api.py --force`로 2026-12-31 실제 호출 성공 — `/runs?language=ko&weeks=4` 1회 + `/categories/{key}/rankings?language=ko&week=2026-12-27` 11회 = 12요청, 재시도 0, 최장 1.4초, 9개 분야 100/100/40/40/40/40/300/40/100행을 `data/genrank_v9_rankings.json` 에 저장, `data/genrank_api_status.json` 에 기록(호출 후 쿼터 잔여: 일 986 · 월 9,865).
- **단위 테스트** `scripts/test_fetch_api.py` 9개 통과: 1.5초 초과 느린 요청 기록 · ETag 304 캐시 사용 · 429 Retry-After 준수 후 재시도 · 401 재시도 없음 · 503/네트워크 오류 최대 4회 후 실패 · 빈 응답(`rankings=[]`/`total=0`/필드 누락) `EmptyResultError` 거부 · 빈 응답 시 기존 스냅샷 유지·상태 파일에 키 미기록 · `/runs` 완료 에디션 판정.
- **키 유출 0**: `git grep`·`verify_v9.py` 로 저장소 전체 텍스트 파일에서 `grk_…` 문자열 0건. 워크플로·스크립트에는 `secrets.GENRANK_API_KEY`/`GENRANK_API_KEY` 환경변수 참조만 있음.
- **API 상태 바·정상 연동**: `#api-bar` 에 실제 경로(`/runs?language=ko` → `/categories/{key}/rankings?language=ko`)·에디션 2026-12-27·방법론 v7.3·최근 확인 2026-12-31 10:48 KST·매주 월·화 07:30 KST 갱신 표시, `#api-info-banner` “스냅샷 최신”. `WCP.api.base === 'https://www.genrank.com/api/v2'`.
- **API 새로고침 버튼**: 실제 `https://www.genrank.com/api/v2/runs?language=ko&weeks=2` 호출 시도 → 브라우저에서 CORS로 차단됨을 확인(서버 호출 전용 API) → “CORS 또는 401 차단 → 서버 주간 갱신 스냅샷 사용” 안내와 함께 폴백.
- **느린 응답(`?sim=slow`)**: 1.5초에 `#slow-loading-banner` “응답이 느립니다 — 캐시 스냅샷 먼저 표시” → 완료 후 “2.1초 걸렸습니다” 안내, 코스 5정류장 유지, 콘솔 오류 0.
- **API 오류(`?sim=error`)**: `#error-banner` “GenRank.com API 오류 — 원인: HTTP 503 UNAVAILABLE … 대신 캐시 스냅샷(2026-12-27 에디션·방법론 v7.3·빌드 2026-12-31)으로 표시 중” + **다시 시도** 버튼. 실제 네트워크 차단 → '다시 시도' → `#api-info-banner` 복귀도 확인. 콘솔 오류 0.
- **빈 결과(`?sim=empty`)**: `#empty-banner` “빈 결과 — rankings 0건” + **다시 불러오기**·**조건 초기화** 버튼, 코스 5정류장은 캐시 스냅샷으로 유지. 후보 검색 0건 → `#empty-state` “검색 결과 0곳” + **검색 지우기**·**조건 초기화**, '검색 지우기' 로 목록 복귀. 콘솔 오류 0.
- **인라인 GenRank 원문 링크**: 정류장 5곳 모두 `{브랜드} GenRank 원문 보기`(`/ko-kr/e/{slug}`) + `{분야} 순위 원문`(`/ko-kr/c/{key}`), 교체 후보 5줄 모두 원문 링크 2개, 발견 카드 원문 링크 15개.
- **정적(JS 끔) ↔ JS 렌더 일치**: 요약 바 5칸·정류장 5곳의 이름·도착 시각·요약 숫자가 완전히 같음. 정적 HTML에 기본 코스 타임라인·지도 핀 5개·발견 카드 4개·FAQ JSON-LD 3블록·`출처: GenRank.com` 포함.
- **인터랙션**: 권역 변경(연남 → 서울식물원 ‘권역 밖 8.0km’ 감지·지도 가장자리 칩), 기준 변경(동선 최단 1.6km·26분 / 가성비 1인 31,500원), 1박 2일(8정류장·숙소·2일차 구분선), 정류장 교체(카페 어니언 → 1인 42,000원, 남은 슬롯 자동 재선택), 충돌 후보(강릉 점심 하남돼지집 → “16:00 오픈 전 도착 · 210분 대기”, 충돌 1, has-hard 표시).
- **`.ics`**: VEVENT 5개 · `DTSTART;TZID=Asia/Seoul:20270102T103000`(이번 주 토요일) · LOCATION·DESCRIPTION·VALARM·`출처: GenRank.com` 포함.
- **공유 링크**: 복사한 `?c=…` URL을 새 탭에서 열면 같은 코스(정류장·교체 상태) 재현.
- **보관함**: 저장 → 새로고침 후 유지(localStorage) → 열기 → 삭제.
- **30조합 전수**: 5권역 × 2일정 × 3기준 모두 정상 정류장 수(5/8)와 발견 카드 4개 이상, 오류 0.
- **모바일 375px**: 가로 스크롤 없음(scrollWidth 375), 하단 고정 요약 바(총 이동·1인 지출·충돌·저장·.ics), 교체 패널 후에도 375px 유지, API 상태 바·오류 배너에서도 375px 유지, 콘솔 오류 0.
- **정적 페이지**: `/course/seongsu/` `/course/haeundae/` `/c/places-cafes/` `/e/빽다방/` `/e/서울숲/` `/insights/` `/sitemap.xml` `/robots.txt` 모두 HTTP 200 · 콘솔 오류 0. 권역 페이지의 “플래너에서 열기” 링크(`?c=…`)로 해당 권역 코스 로드 확인.
- **디자인 규칙**: 이모지 0개(모노톤 선형 SVG 아이콘만), 보라/파랑 그라데이션·색 띠 카드·숫자 격자·유리 효과 없음. 한지 질감 + 잉크 + 단청 주홍의 편집 톤.

---

## 7. 스크린샷

### v9.1 — GenRank.com API v2 연동·오류 안내·원문 링크 (2026-12-31)

**API v2 상태 바·스냅샷 최신 안내 (정상)**

![v9.1 API 상태 바](docs/screenshots/v91-desktop-api-bar.png)

**느린 응답 안내 (1.5초 초과 시 `#slow-loading-banner`)**

![v9.1 느린 응답](docs/screenshots/v91-desktop-slow.png)

**API 오류 안내 + 다시 시도 + 캐시 스냅샷 폴백 (`#error-banner`)**

![v9.1 API 오류](docs/screenshots/v91-desktop-error.png)

**빈 결과 안내 + 다시 불러오기·조건 초기화 (`#empty-banner`)**

![v9.1 빈 결과](docs/screenshots/v91-desktop-empty.png)

**교체 후보의 인라인 GenRank 원문 보기 링크·후보 검색**

![v9.1 교체 후보 원문 링크](docs/screenshots/v91-desktop-swap-links.png)

**모바일 375px — API 상태 바 · 오류 배너**

![v9.1 모바일 API 상태 바](docs/screenshots/v91-mobile-api-bar.png)

![v9.1 모바일 오류 배너](docs/screenshots/v91-mobile-error.png)

### 데스크톱 (1280px) — v9 본문

**첫 화면 — 조건을 고르는 즉시 타임라인·동선 지도·요약·발견이 갱신**

![v9 데스크톱 첫 화면](docs/screenshots/v9-home.png)

**전체 페이지(타임라인 → 동선 지도 → 발견 카드 → 보관함 → 산식 → FAQ)**

![v9 데스크톱 전체](docs/screenshots/v9-desktop-full.png)

**정류장 교체 — 같은 권역 후보의 순위·이동·도착 시각 영업 OK·예산 증감 비교 (강릉 점심, 하남돼지집은 “16:00 오픈 전 도착 · 210분 대기” 충돌로 표시)**

![v9 교체 패널](docs/screenshots/v9-swap-panel.png)

**충돌 후보로 교체했을 때 — 요약 “충돌 1”, 타임라인 경고 플래그, 발견 카드 갱신**

![v9 영업조건 충돌](docs/screenshots/v9-conflict.png)

**1박 2일 · 동선 최단 (부산 해운대) — 숙소 포함 8정류장, 6.8km·62분·1인 204,000원(예산 4,000원 초과 경고)**

![v9 1박2일 해운대](docs/screenshots/v9-2day-haeundae.png)

![v9 1박2일 해운대 전체](docs/screenshots/v9-2day-haeundae-full.png)

**연남·홍대 — ‘권역 밖 후보 1곳’ 발견 카드(서울식물원 8.0km vs 경의선 숲길 0.3km)**

![v9 발견 카드](docs/screenshots/v9-findings-yeonnam.png)

**권역 정적 페이지(`/course/seongsu/`) · 분야 순위 페이지(`/c/places-cafes/`)**

![v9 권역 페이지](docs/screenshots/v9-area-page.png)

![v9 분야 페이지](docs/screenshots/v9-category-page.png)

### 모바일 (375px)

**첫 화면 (하단 고정 요약 바: 6.5km·59분 · 1인 38,500원 · 충돌 0 · 저장 · .ics)**

![v9 모바일 첫 화면](docs/screenshots/v9-mobile-home.png)

**세로 타임라인 · 동선 지도 · 발견 카드 · 교체 패널**

![v9 모바일 타임라인](docs/screenshots/v9-mobile-timeline.png)

![v9 모바일 지도](docs/screenshots/v9-mobile-map.png)

![v9 모바일 발견](docs/screenshots/v9-mobile-findings.png)

![v9 모바일 교체](docs/screenshots/v9-mobile-swap.png)

**OG 이미지 (1200×630)**

![v9 OG 이미지](docs/screenshots/v9-og-image.png)

---

## 8. 정적 프리렌더링·SEO

- `index.html` — JS 없이도 기본 코스(서울 성수·서울숲 · 당일치기 · 2인 · AI 최다 추천)의 타임라인·요약 바·SVG 동선 지도·발견 카드·FAQ가 그대로 보입니다. `WebApplication` + `FAQPage` + `BreadcrumbList` JSON-LD, OpenGraph/Twitter, canonical, 1200×630 `og-image.png`.
- `course/{area}/` ×5 — “서울 성수·서울숲 주말 코스”, “부산 해운대 주말 코스” 등 권역별 정적 코스 페이지(타임라인·지도·발견·플래너로 여는 `?c=` 링크).
- `c/{key}/` ×32 — GenRank 분야별 AI 추천 순위 페이지(상위 20개 브랜드·점수·지난주 대비·주말 코스 등장 권역).
- `e/{slug}/` ×419 — 브랜드/장소 페이지(GenRank 분야별 순위 + 주말 코스에 나오는 실제 지점·주소·영업시간·가격 + 플래너 링크). 기존 `e/` 305개 URL 유지 + v9 신규 후보 추가.
- `insights/` — 데이터·산식·한계 문서. `sitemap.xml` 458 URL · `robots.txt` · `og-image.png`.
- 모든 페이지 푸터에 **`출처: GenRank.com`** 과 좌표 출처(OpenStreetMap, ODbL)를 표기합니다.

---

## 9. 버전 이력

- **v9.1 (2026-12-31)** — v9 디자인·레이아웃·핵심 기능은 그대로 두고 제출 지적 항목만 보완: ① `scripts/fetch_genrank_api.py` GenRank.com API v2 실제 호출(`/runs` → `/categories/{key}/rankings`)·재시도·빈 응답 거부·호출 기록(`data/genrank_api_status.json`) ② 주간 자동 갱신 — `docs/refresh-genrank.workflow.yml`(GitHub Actions, 매주 월·화 07:30 KST, `secrets.GENRANK_API_KEY`) + `scripts/weekly_refresh.sh` ③ 화면 API v2 상태 바·느린 응답(1.5초+)·API 오류(다시 시도)·빈 결과(다시 불러오기·조건 초기화) 안내와 캐시 스냅샷 폴백 ④ 정류장·교체 후보·발견 카드 인라인 `GenRank 원문 보기` 링크 ⑤ 후보 검색·빈 상태.
- **v9 (2026-12-30)** — ‘광고·협찬·신뢰도 점검’ 프레임을 접고 **AI 주말 코스 동선·예산·영업조건 검증 플래너**로 전면 개편. 5개 권역 91개 실제 지점, GenRank 2026-12-27 에디션 9개 분야, 타임라인·SVG 동선 지도·이동/지출/영업조건 산식·정류장 교체·`.ics`·공유 URL·보관함·주간 변동. 정적 페이지 전면 재생성(`course/*` 신설, `c/*` `e/*` 새 브랜드로 정리).
- v8 (2026-12-29) — AI 현장 판독 북마클릿 + AI 질문 세탁기 (49.5/80 · 독창성 0.8).
- v7 — AI 광고세 연말정산 영수증. v6 — 30초 자가진단·주간 챌린지·면역 프로필. v5 — 퀴즈형 팩트체크 게임. v4 — 3단계 팩트체크·.ics. v3 — 횡단 인사이트(38.9). v2 — 정적 프리렌더링·26개 분야 페이지(37.2). v1 — 신뢰도 검증기(20.8).

---

## 10. 팀·라이선스

- 팀 **꽃한소담** · GenRank.com 개발 공모전 2027 · 개발 트랙 (참가 번호 0678)
- 코드: MIT (`LICENSE`) · 좌표·주소: © OpenStreetMap contributors (ODbL) · 순위·점수: **출처: GenRank.com**
