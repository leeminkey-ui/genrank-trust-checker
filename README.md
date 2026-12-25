# 🔍 AI 추천 신뢰도 검증기 — 추천 근거 출처 역추적

> “AI가 1위라고 추천한 그 브랜드, 근거는 어디서 왔을까요?”
> **GenRank.com 개발 공모전 2027 · 개발 트랙 · 팀 꽃한소담**

ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭, **AI 서비스 6곳이 같은 질문에 남긴 실제 답변 기록**을 역추적해, 그 추천이 *6곳의 합의*인지 *어떤 출처에 기댄 추천인지* 신뢰도 신호등과 근거 리포트로 보여주는 정적 웹 앱입니다.

**이럴 때 쓰세요** — 병원·보험·가전·사료 고를 때 “AI가 1위라는데 광고 블로그만 베낀 건 아닐까?” 검색 한 번으로 **3초 만에 팩트체크**.

- 배포 주소: `https://leeminkey-ui.github.io/genrank-trust-checker/` (GitHub Pages, 서버·API 키·런타임 빌드 없음)
- **정적 프리렌더링(SSG)**: `scripts/build_static.py`가 첫 HTML(`index.html`의 `#app`)에 이번 주 주목 리포트 6개 카드·AI 6곳 합의 요약·ChatGPT 73점 노란불 예시·26개 카테고리 링크를 미리 베이크합니다. JavaScript 없이 `curl`로 읽어도 완전한 리포트가 보이고, JS가 로드되면 같은 화면에서 검색·탭 전환 SPA로 이어집니다.
- **카테고리별 정적 페이지** `c/{key}/index.html` ×26 — 각 페이지에 1위 브랜드·신뢰점수·AI 6곳 순위·상위 인용 도메인·대표 질문·`출처: GenRank.com` 씰·GenRank 원본 링크, 그리고 고유 `<title>`·`<meta name="description">`·`og:*`+`og:image`·JSON-LD(BreadcrumbList·ItemList)가 들어갑니다.
- **SEO 산출물**: `sitemap.xml`(27 URL) · `robots.txt` · `og-image.png`(1200×630).
- **화면 곳곳에 `출처: GenRank.com` 표기** (헤더 씰, 데이터 카드, 푸터)
- **GenRank.com 원문 연결**: 카테고리 `/ko-kr/c/{key}`, 브랜드 `/ko-kr/e/{slug}`, 질문 `/ko-kr/q/{slug}`, 출처 `/ko-kr/sources`, 방법론 페이지
- 방문자는 API 키 입력·로그인·설치 없이 **검색 한 번으로 바로** 검증 리포트를 볼 수 있습니다.

---

## 스크린샷

| | |
| --- | --- |
| ![홈](docs/screenshots/home.png) | ![검증 리포트](docs/screenshots/report-summary.png) |
| 홈 — 검색·주목 리포트·카테고리 26개 | 검증 리포트 — 신뢰점수·4개 신호·브랜드 비교 |
| ![AI 6곳 합의](docs/screenshots/consensus.png) | ![실제 질문·답변](docs/screenshots/answers.png) |
| AI 6곳 합의 — AI별 1위와 히트맵 | 실제 질문·답변 — AI 6곳의 답변 발췌·인용 |
| ![4주 안정성](docs/screenshots/stability.png) | ![모바일 리포트](docs/screenshots/mobile-report.png) |
| 4주 안정성 — 순위 흐름·방법론 구분 | 모바일 검증 리포트 (390px) |

---

## 무엇을 보여주나요?

| 신호 | 질문 | GenRank.com 데이터 |
| --- | --- | --- |
| ① **AI 합의도** (30%) | AI 6곳이 얼마나 고르게 이 브랜드를 1위로 꼽았나 | `/categories/{key}/matrix` (4주, AI별 언급 수·측정 수) |
| ② **출처 품질** (30%) | 인용된 출처가 공신력 있는 곳인가 | `/entities/{id}/overview`의 `sources` (브랜드 언급 답변의 인용 도메인) · 없으면 `/categories/{key}/citations` |
| ③ **출처 다양성** (15%) | 한쪽 출처에 쏠리지 않았는가 | 같은 출처 데이터의 도메인 비중(실효 출처 수 = 1 ÷ Σp²) |
| ④ **4주 안정성** (25%) | 순위가 일시적이지 않은가 | `/categories/{key}/history` (4개 에디션, 방법론 버전 포함) |

- **종합 신뢰점수** = `0.30×합의도 + 0.30×출처품질 + 0.15×다양성 + 0.25×안정성` (계산 불가 신호는 가중치 재분배)
- **신뢰도 신호등**: 75점↑ 초록불(근거 탄탄) · 60~74점 노랑불(교차 확인 필요) · 60점↓ 빨강불(근거 취약)
- 점수는 브라우저에서 이 앱의 순수 함수로 계산합니다. **GenRank.com의 공식 점수가 아닌 자체 산식**이며, 산식과 한계는 앱의 “신뢰도는 이렇게 판단해요” 섹션과 리포트 하단에 항상 공개됩니다.

### 화면 구성

1. **홈** — 검색(26개 심층 카테고리 + 상위 브랜드 + 622개 전체 카테고리), 이럴 때 쓰세요 배너, 바로 검증해보기 칩, 이번 주 주목 리포트 6개(AI·은행·보험·건강검진·정수기·강아지 사료), AI 6곳 합의 요약 테이블, ChatGPT 73점 노란불·genrank.com 인용 4위 역인용 예시, 26개 심층 카테고리 링크, 전체 카테고리 찾기, 산식·한계 설명
   - 스냅샷 로딩 실패·오프라인 시 정적 리포트를 유지한 채 상단에 오류 안내 + **‘다시 시도’ 버튼**을 표시합니다.
2. **검증 리포트** (카테고리별 상위 12개 브랜드)
   - 히어로: 신뢰점수 링 + 신호등 + 4개 신호 타일 + 자동 요약 문장 + 지난주 대비 순위
   - `① 요약 & 비교`: 브랜드 팩트(4주 언급률, 공식 홈페이지 인용 횟수, 다른 카테고리 순위, 함께 언급되는 브랜드) · **두 브랜드 나란히 비교**
   - `② AI 6곳 합의`: AI별 1위 브랜드 카드 · **브랜드 × AI 히트맵 매트릭스** (행 클릭으로 브랜드 전환)
   - `③ 출처 추적`: 출처 유형 지문(스택 바), 공신력 비중·전체 지수 평균 대비·실효 출처 수, 도메인별 인용 페이지 링크, **AI별 인용 유형 비교**, 전체 GenRank 지수 참고
   - `④ 실제 질문·답변`: 카테고리 질문 목록, 대표 질문에 대한 **AI 6곳의 실제 답변 발췌·등장 브랜드·인용 출처**
   - `⑤ 4주 안정성`: 순위 흐름 차트(A + 상위 3개 브랜드), **방법론 대형 버전이 다른 주는 비교 제외 표시**, 주간 순위표
3. **카테고리 미리보기** (`#/ext/{key}`) — 스냅샷에 없는 나머지 GenRank 카테고리는 상위 3개 브랜드와 GenRank.com 원문 링크를 보여줍니다.

URL 해시 라우팅(`#/c/{categoryKey}/{brandSlug}/{tab}`)을 지원해 특정 브랜드·탭을 공유할 수 있습니다.

**정적 카테고리 페이지** `/c/{key}/`는 JavaScript 없이도 1위 브랜드·신뢰점수·신호등·AI 6곳 순위·브랜드×AI 히트맵·상위 인용 도메인·대표 질문·4주 안정성 표를 보여주는 SEO 진입점입니다. JavaScript가 로드되면 같은 URL에서 해시 라우트(`#/c/{key}/summary`)로 이어져 인터랙티브 리포트가 됩니다.

---

## 데이터 스냅샷

`data/genrank_snapshot.json` (약 1.6MB, gzip 약 450KB)에는 GenRank.com API v2 (한국어 인덱스, `language=ko`)에서 2026-12-24(UTC) 기준으로 내려받은 **제52주(2026-12-20) 에디션** 데이터가 들어 있습니다.

| 항목 | 수 |
| --- | --- |
| 심층 분석 카테고리 | 26개 (8개 주제군 · 소비 생활 밀착형) |
| 전체 카테고리 목록 | 622개 (`/categories`, 이름·상위 3개 브랜드 포함) |
| 카테고리별 순위 | 상위 15개 브랜드 × 26 |
| 매트릭스 | 상위 12개 브랜드 × AI 6곳 × 4주 |
| 인용 출처 | 카테고리별 상위 20개 도메인 + 인용 페이지(최대 3개) + AI별 유형 구성 |
| 순위 이력 | 4개 에디션 × 상위 20개 브랜드 (방법론 버전 포함) |
| 질문 | 카테고리별 질문 목록 + 대표 질문 1개에 대한 AI 6곳의 실제 답변(발췌·브랜드·인용) |
| 브랜드 개요 | 카테고리 상위 3개 브랜드 × 26 (설명, 공식 사이트, 인용 출처, 함께 언급되는 브랜드, 주간 추이) |
| 기준 데이터 | AI 서비스 6곳(가중치 25/23/19/16/9/8), 방법론 v7.2, 질문 6,549개 |

### API 호출 절약

`scripts/fetch_data.py`는 첫 구축 시 **약 239회**의 요청만 사용합니다 (인덱스 5회 + 카테고리당 9회 × 26). 개발 트랙 일일 한도 1,000회, 월 10,000회 안에서 충분하며, 응답을 `.cache/api/`에 캐시해 중단 후 재실행해도 이미 받은 요청은 다시 부르지 않습니다. 호출 간격은 기본 2.1초(분당 30회 미만)로 제한합니다.

### 새 주간 데이터로 갱신하기

```bash
# 프로젝트 루트에서
GENRANK_API_KEY="$GENRANK_API_KEY" python3 scripts/fetch_data.py --refresh
python3 scripts/verify_data.py
python3 scripts/build_static.py   # 정적 HTML 26개 페이지·index.html·sitemap·robots·og-image 재생성
```

- API 키는 **환경변수 `GENRANK_API_KEY`에서만** 읽습니다. 이 저장소에는 키가 없고, 브라우저로 전달되는 번들(HTML/CSS/JS/JSON)에도 절대 넣지 않습니다.
- 키(문장 `grk_…`)는 비밀 금고에 저장되어 있으며, 셸 명령에서 이름으로 참조(`$GENRANK_API_KEY`)할 때만 주입됩니다. 키를 파일·문서·커밋·화면에 적지 마세요. `.gitignore`가 `.env*`, `*.key`, `.cache/`를 제외합니다.
- 부분 실행이 필요하면 `--categories key1,key2`, 시간 제한은 `--max-seconds 240`을 쓸 수 있습니다(캐시 덕분에 이어서 재개).

---

## 구조

```
genrank-trust-checker/
├── index.html                  # 정적 프리렌더된 홈 (헤더·푸터·출처: GenRank.com 씰)
├── c/{key}/index.html          # 26개 카테고리 정적 SEO 페이지 (제목·og:image·JSON-LD)
├── styles.css                  # 한지·단청 주홍 테마의 반응형 스타일
├── app.js                      # 라우터, 신뢰도 산식, 리포트·차트 렌더링 (의존성 0)
├── og-image.png                # 공유 썸네일 1200×630
├── sitemap.xml · robots.txt    # 검색 노출용
├── data/
│   └── genrank_snapshot.json   # GenRank.com API v2 스냅샷 (빌드 산출물)
├── scripts/
│   ├── fetch_data.py           # GENRANK_API_KEY로 스냅샷 생성 (캐시·속도 제한·재개)
│   ├── build_static.py         # SSG: 홈·카테고리 26p·sitemap·robots·og-image 생성
│   ├── verify_data.py          # 스냅샷 무결성·키 유출 검사
│   └── explore.py              # 탐색용 축소 캐시 클라이언트 (개발 보조)
├── LICENSE (MIT)
├── .gitignore
└── README.md
```

### 로컬에서 실행

```bash
cd projects/genrank-trust-checker
python3 -m http.server 8000
# 브라우저에서 http://localhost:8000 접속
```

`file://`로 직접 열면 JSON fetch가 막히므로 꼭 정적 서버로 열어 주세요.

### 배포

- **GitHub Pages**: 저장소 루트 기준 `Projects/genrank-trust-checker`를 그대로 올리거나, 해당 폴더를 `docs/`·별도 저장소로 푸시한 뒤 Pages 설정에서 폴더를 지정합니다. (저장소 전체를 올리면 이 폴더 경로로 접근)
- **Vercel / Cloudflare Pages**: 빌드 명령 없이 이 폴더를 정적 루트로 지정하면 됩니다.
- 서버 코드·API 키·외부 CDN 의존(폰트 CDN 제외)이 없어 비용이 들지 않습니다.

---

## 공모전 요구사항 체크

- [x] **출처: GenRank.com 표기** — 헤더 씰, 카테고리/리포트 카드, 푸터, 스냅샷 메타(`meta.source_notice`)
- [x] **GenRank.com API 사용** — GenRank.com API v2 전용 엔드포인트 (`/categories`, `/rankings`, `/matrix`, `/citations`, `/history`, `/questions`, `/questions/{slug}/results`, `/entities/{id}/overview`, `/sources`, `/runs`, `/models`, `/methodology`)
- [x] **GenRank.com 연결** — 카테고리·브랜드·질문·출처·방법론 페이지로 직접 링크
- [x] **설명 없이 바로 쓸 수 있음** — 첫 화면에서 검색/예시 칩으로 즉시 리포트 진입, 키 입력 없음
- [x] **반응형 한국어 UI** — 모바일 1열 ~ 데스크톱 3열, 인쇄 가능한 정적 HTML
- [x] **키 보안** — `$GENRANK_API_KEY`는 빌드 스크립트의 환경변수로만 존재; `verify_data.py`가 스냅샷과 프로젝트 파일에 `grk_` 문자열이 없는지 검사
- [x] **AI 코딩 도구 활용 고지** — 아래 참고

### AI 코딩 도구 활용 고지 (공모전 안내에 따른 표기)

이 작품은 공모전이 공식 허용한 AI 코딩 도우미(Pickle)와 함께 기획·개발했습니다. 데이터는 전부 GenRank.com 공개 API v2에서 가져왔고, **신뢰점수 산식·UI·문구는 공개된 규칙(위 README 및 앱 내 ‘신뢰도는 이렇게 판단해요’)에 따라 결정론적으로 동작**합니다. API 키는 코드·배포물 어디에도 포함되지 않았습니다.

---

## 검증

- `python3 scripts/verify_data.py` — 스냅샷 구조(26개 카테고리 × 순위·매트릭스·출처·이력·질문·답변·브랜드 개요)와 키 문자열(`grk_…`) 부재 확인
- `python3 scripts/build_static.py` — 홈·26개 카테고리 정적 HTML·sitemap·robots·og-image 생성, `index.html`에 `불러오는 중` 대신 실제 리포트 베이크
- 헤드리스 Chromium(Playwright, JavaScript 끈 상태 포함) 검증 — 정적 홈의 6개 카드·합의 요약·ChatGPT 73점 노란불 예시·26개 링크, `c/software-ai/` 정적 페이지의 og:image·canonical·JSON-LD, 검색→리포트 이동, 탭 전환, 카테고리 페이지 JS 인계, **26개 카테고리 정적 점수 = JS 점수 일치(불일치 0)**, 로딩 실패 배너+‘다시 시도’ 복구, 콘솔 오류 0
- jsdom DOM 스모크 테스트 — 홈·검색·필터·전체 카테고리, **26개 카테고리 × 5개 탭 = 130개 뷰** 렌더링, 브랜드 전환·비교 선택·답변 펼치기·외부 카테고리 미리보기 모두 오류 0
- 헤드리스 Chromium(Playwright) 실제 브라우저 확인 — 데스크톱 1300px / 모바일 390px 스크린샷, 검색→리포트 이동, 탭 전환, 히트맵 행 클릭으로 브랜드 전환, 비교 브랜드 변경, 답변 펼치기, 콘솔 오류 0

## 한계와 다음 단계

- **스냅샷 기반**: AI 답변은 매주 달라지므로 이 앱은 2026-12-20 에디션을 보여줍니다. 새 주간 데이터는 `scripts/fetch_data.py --refresh`로 갱신 후 재배포하세요.
- **26개 카테고리 심층 분석**: 622개 전체 카테고리 중 소비 생활 밀착형 26개만 스냅샷에 담았습니다. 나머지는 `#/ext/{key}` 미리보기 + GenRank.com 원문 링크로 연결됩니다.
- **인용 출처의 범위**: 브랜드별 인용 출처는 GenRank API가 상위 3개 브랜드에만 제공합니다(4주·상위 10개 도메인). 그 외 브랜드는 카테고리 전체 최신 1주·상위 20개 도메인 기준으로 대신 계산하며, 어느 범위인지 항상 표시합니다.
- **방법론 버전**: 최근 4주 중 첫 주는 방법론 v4.3으로 현재 v7.x와 대형 버전이 달라 순위 비교에서 제외했습니다. GenRank 안내(“대형 버전이 다른 순위는 비교 불가”)를 그대로 따릅니다.
- **출처 유형 ‘기타’**: GenRank 분류상 브랜드 공식 홈페이지와 미분류 사이트가 섞여 있습니다. 확인 가능한 공식 홈페이지 도메인은 ‘공식 사이트’로 따로 가중했습니다.
- 다음 단계: 새 주간 데이터로 `fetch_data.py --refresh` → `verify_data.py` → `build_static.py` 실행 후 커밋·푸시. (2026-12-25 1차 심사 피드백 반영: SSG·SEO·오류 처리·구체적 사용 순간 강화)

## 라이선스

[MIT](./LICENSE) © 2026 꽃한소담
