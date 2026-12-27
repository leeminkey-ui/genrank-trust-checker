# 이 AI 추천, 광고 몇 %일까? — AI 답변 30초 자가진단 & 이번 주 AI 블라인드스팟 챌린지

> **AI 추천 신뢰도 검증기** · GenRank.com 개발 공모전 2027 · 개발 트랙 · 팀 꽃한소담
> 배포: <https://leeminkey-ui.github.io/genrank-trust-checker/> (GitHub Pages, 정적 파일 · API 키·로그인·설치 없음)

## 1. 서비스 소개

AI에게 **“뭐가 좋아?”**라고 물어 답을 받은 직후 — 또는 결제 버튼을 누르기 전 30초에 여는 도구입니다. 두 가지 순간을 한 화면에서 받습니다.

1. **30초 복붙 자가진단** — ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭이 뱉은 답변을 통째로 붙여넣으면, 그 안에 나온 브랜드를 GenRank.com 312개 브랜드와 대조해 **공신력 출처 비중·신호등·최다 인용 도메인**을 표시하고, **그 답변에 다시 물어볼 역질문 프롬프트**를 만들어 줍니다. 붙여넣은 글은 서버로 보내지 않고 브라우저 안에서만 대조합니다.
2. **이번 주 AI 블라인드스팟 챌린지 (Weekly AI Blindspot Challenge)** — 매주 일요일 00:00 KST에 새 GenRank 데이터로 바뀌는 **이번 주 5문제**. 같은 주에는 누가 풀어도 같은 문제이고, 5라운드를 풀면 정답률·틀린 함정 유형에 따라 사람마다 다른 **‘AI 낚시 판별력 등급 카드’**와 **맞춤 역질문 프롬프트**가 나옵니다. `localStorage`에 이번 주 완료·**연속 참여 스트릭**·유형별 방어력이 쌓이고, **다음 주 챌린지 알림(.ics)**으로 재방문합니다.
3. **내 AI 편향 면역 프로필** — 요즘 가장 자주 묻는 AI를 하나 고르면 그 AI가 26개 카테고리에서 실제로 인용한 출처 유형(공신력 vs 블로그·쇼핑몰·SNS), **가장 기대는 분야**, 이번 주 내 방어력, 그 AI 전용 **가드 프롬프트**를 보여 줍니다.

그 아래에는 v4의 검증 도구가 그대로 있습니다: 브랜드/카테고리 검색 → 신뢰도 신호등(합의도 30% · 출처 품질 30% · 다양성 15% · 4주 안정성 25%) → ① 공공데이터·공식 확인처 딥링크 ② 체크리스트(localStorage) ③ 다음 주 재확인 일정(.ics)·요약 공유, 관심 브랜드 저장 & 주간 변동 추적, 나란히 비교, 횡단 인사이트.

- **누구를 위해, 언제**: AI에게 제품 추천을 받은 직후 답변을 복사해 온 사람(붙여넣고 30초) · “AI가 1등이라는데 광고 블로그만 베낀 건 아닐까?” 하며 결제 버튼 앞에 선 사람 · 매주 AI에게 속지 않는 습관을 만들고 싶은 사람(이번 주 5문제·연속 스트릭).
- **문제 유형 (4종, 모두 스냅샷 실데이터)**: ① 광고 블로그 함정형(브랜드의 공신력 출처 비율 %) ② 블라인드 진짜 1위형(이름 가린 두 후보의 출처 분포) ③ AI 편향 주범형(카테고리별로 블로그·쇼핑몰·SNS·커뮤니티 비중이 가장 높은 AI) ④ 4주 급상승 미스터리형(같은 방법론 3주 사이 10계단 이상 급등한 브랜드 해석).
- **데이터**: **출처: GenRank.com** — GenRank.com API v2 (한국어 지수, 2026-52주 · 2026-12-20 측정 · 방법론 v7.2 · 심층 26개 카테고리 · 312개 브랜드 · 전체 카테고리 622개). 문제·선택지·정답·해설·근거·이번 주 챌린지 첫 문제는 모두 `data/genrank_snapshot.json`에서 `scripts/quiz_bank.py`가 자동 생성한 **64문항** 뱅크(`data/quiz_bank.json`)이며, 유형별 정답과 근거는 화면에서 항상 공개합니다. “신뢰점수”·퀴즈 점수/등급·면역 프로필은 GenRank.com 공식 점수가 아닌 자체 산식이며, 산식·한계는 화면에 공개합니다.
- **디자인**: 이모지 아이콘 없이 모노톤 선형 SVG 아이콘만 쓰고, 숫자 상자 격자(KPI 그리드)·색 띠 카드·그라데이션 띠를 없앤 편집(에디토리얼) 레이아웃입니다. 375px 휴대폰과 1280px 데스크톱 모두에서 검증했습니다.

## 2. 로컬 실행 방법

```bash
cd projects/genrank-trust-checker

# ① 정적 서버로 열기 (file:// 은 JSON fetch가 막힘)
python3 -m http.server 8000        # → http://localhost:8000

# ② 퀴즈 뱅크만 만들기 (선택 — build_static.py가 자동으로 함께 생성)
python3 scripts/quiz_bank.py         # → data/quiz_bank.json (64문항)

# ③ 스냅샷으로 정적 HTML 전체 재생성 (data/quiz_bank.json · index.html · c/{key}/ ×26 · insights/index.html · sitemap.xml · og-image.png)
python3 scripts/build_static.py

# ④ GenRank.com API v2 로 스냅샷(data/genrank_snapshot.json) 갱신 — API 키는 환경변수로만
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_data.py            # 캐시 사용
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_data.py --refresh  # 강제 재수집 (주간 갱신)
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_data.py --check-new-week  # 새 주차 확인만 (exit 0 새 주차 / 1 최신 / 2 오류)

# ⑤ 검증
python3 scripts/verify_data.py     # 스냅샷 무결성 + API 키(grk_…) 유출 0 검사
```

> API 키는 `GENRANK_API_KEY` 환경변수에서만 읽고, 저장소·배포물·브라우저 번들 어디에도 넣지 않습니다. `.gitignore`가 `.env*`·`*.key`·`.cache/`를 제외합니다.

## 3. 사용한 GenRank.com API v2 경로 목록

Base: `https://www.genrank.com/api/v2` · 모든 요청에 `language=ko` · `Authorization: Bearer $GENRANK_API_KEY` (서버 스크립트에서만).

| # | 경로 (정확한 API v2 경로) | 이 앱에서 쓰는 곳 |
| --- | --- | --- |
| 1 | `GET /categories?language=ko&limit=1000` | 전체 카테고리 622개 인덱스(이름·질문 수·브랜드 수·상위 3 브랜드) → “전체 카테고리 찾기”·`#/ext/{key}` 미리보기 |
| 2 | `GET /models?language=ko` | AI 6곳 패널(가중치 25/23/19/16/9/8%) |
| 3 | `GET /runs?language=ko&weeks=4` | 에디션 목록·방법론 버전·`--check-new-week` 새 주차 판정 |
| 4 | `GET /sources?language=ko&limit=20` | 전체 GenRank 지수 인용 유형·도메인(genrank.com 전체 인용 4위 콜아웃) |
| 5 | `GET /methodology?language=ko` | 현재·다음 방법론 버전 (`methodology_next`) |
| 6 | `GET /categories/{key}/rankings?language=ko&limit=15` | 카테고리 순위 15개 브랜드(순위·점수·지난주 순위) |
| 7 | `GET /categories/{key}/matrix?language=ko&limit=12` | 상위 12개 브랜드 × AI 6곳 × 4주 언급/측정 → AI 합의도(30%)·히트맵 |
| 8 | `GET /categories/{key}/citations?language=ko&limit=20&urls=3` | 카테고리 인용 도메인·유형·인용 페이지 URL → 출처 품질(30%)·다양성(15%)·AI별 출처 편향 |
| 9 | `GET /categories/{key}/history?language=ko&weeks=4&top=20` | 4개 에디션 순위·점수·방법론 버전 → 4주 안정성(25%)·순위 흐름 |
| 10 | `GET /categories/{key}/questions?language=ko&limit=12` | 카테고리 실제 질문 목록 |
| 11 | `GET /questions/{slug}/results?language=ko` | 대표 질문에 대한 AI 6곳의 실제 답변 발췌·등장 브랜드·인용 출처 |
| 12 | `GET /entities/{id}/overview?language=ko` | 상위 3개 브랜드의 엔티티 개요(설명·공식 사이트·브랜드 언급 답변의 인용 출처·함께 언급되는 브랜드·주간 추이) |

- API는 26개 심층 카테고리에 대해 첫 구축 시 약 239회 호출합니다(응답은 `.cache/api/`에 캐시, 호출 간격 2.1초). GenRank.com 안내대로 **CORS 헤더가 없어 브라우저에서 직접 호출하지 않습니다**.

---

## v6에서 새로 만든 것 — AI 답변 30초 자가진단 · 이번 주 AI 블라인드스팟 챌린지 · 내 AI 편향 면역 프로필 · 에디토리얼 재설계 (2026-12-27)

v5 재심사(47.0/80) 심사평에서 감점된 **디자인과 만듦새(1.8/10 — 이모지 아이콘·통계 숫자 상자 격자)** 와 **독창성(0.8)·사용자와 문제(3.8) — 특정 사용자 순간과 재방문 이유 부재**, **핵심 기능(6.7 — 결과 뒤 이어 할 행동)** 을 정면으로 고쳤습니다. 안정성 10.0 · GenRank.com 연결 9.2 · 검색 노출 8.5 의 기존 요소는 그대로 유지·검증했습니다.

### ① 특정 사용자 순간 — “AI 답변을 복사한 직후 30초” 복붙 자가진단 (`#diagnose`)
- **누가 언제**: AI에게 “뭐가 좋아?”라고 물어 답을 받은 직후(또는 결제 버튼을 누르기 전 30초). 방금 받은 AI 답변을 그대로 `<textarea id="paste-input">`에 붙여넣고 **[이 답변 점검하기]**.
- **무엇을 하나**: 브라우저 안에서(`brandIndex()` — 26개 카테고리·312개 브랜드) 답변 속 브랜드 이름을 찾아(긴 이름 우선·겹침 제거, 영문은 단어 경계) **찾은 브랜드마다** ① 신뢰도 신호등 ② AI 6곳 중 1위 지목 수 ③ **공신력 출처 비중** ④ 최다 인용 도메인·비중 ⑤ 4주 범위를 표시하고, **공신력 출처 10% 미만** 브랜드를 먼저 경고합니다. 각 브랜드에 **30초 팩트체크(리포트)·GenRank 브랜드 원문 `/ko-kr/e/{slug}`·GenRank 카테고리 원문 `/ko-kr/c/{key}`** 링크.
- **이어서 할 행동**: 결과 아래 **“이 답변에 다시 물어볼 역질문”** 프롬프트를 자동 생성(발견한 브랜드 이름이 들어감)하고 **[프롬프트 복사]** — 그대로 AI에 붙여넣으면 출처 비중을 다시 따지게 합니다. **[예시 답변 넣어보기]** 로 1클릭 시연(정수기 추천 → 5개 브랜드 매칭: 코웨이 아이콘 정수기 3·SK매직 초소형 플러스 직수 정수기·청호나이스·쿠쿠 인스퓨어 MINI100 정수기·브리타).
- **프라이버시**: 붙여넣은 글은 서버로 보내지 않고 이 브라우저 안에서만 대조합니다(화면·코드 모두 명시). 브랜드가 없으면 `“찾지 못했어요”` 안내와 검색 링크.

### ② 재방문 이유 — 이번 주 AI 블라인드스팟 챌린지 (주간 5문제 · 스트릭 · .ics)
- **매주 새 문제**: `scripts/quiz_bank.py`가 스냅샷 주차(`meta.week_start`, 예: 2026-12-20 → **2026-52주**)마다 분야별 첫 문제(`weekly_starters`)를 만들고, 앱은 `weekly:{week_start}:{field}` 시드로 **같은 주에는 누가 풀어도 같은 5문제**(4유형 모두 포함)를 출제합니다. 스냅샷이 새 주차로 갱신되면(일요일 00:00 KST · `scripts/weekly_update.sh`) 이번 주 챌린지도 새 문제로 바뀝니다.
- **상단 주간 스트립(`#weekly-strip`)**: `이번 주 AI 블라인드스팟 챌린지 2026-52주 · 2026년 12월 20일 측정` · `연속 N주 · 이번 주 완료/미완료` · `새 문제 D-N(또는 새 주차 시작)` · `내 AI: 고르기 → 편향 면역 프로필`.
- **스트릭·기록 (`localStorage` `genrank.quiz.v1`)**: `weekly[week_start]`에 완료한 주차(정답 수·점수·등급·약점·최고 점수·도전 횟수), `types`에 유형별 누적 정답/오답, `model`에 내 AI, `best`·`history`·`plays`를 저장합니다. 주차가 연속으로 완료되면 **연속 참여 스트릭**이 늘고, 이번 주를 아직 안 풀었어도 지난주까지의 스트릭은 유지됩니다.
- **다음 주 알림(.ics)**: 결과 카드의 **[다음 주 챌린지 알림(.ics)]** → 다음 일요일 09:00 KST VEVENT+VALARM `genrank-weekly-challenge-{날짜}.ics` 다운로드.
- **자유 연습 모드**: 이번 주 문제와 별개로 무작위 5문제 연습(`data-quiz-set-mode="practice"`) — 기록에는 남지만 연속 주차에는 세지 않음.

### ③ 내 AI 편향 면역 프로필 (`#myai`)
- 요즘 가장 자주 묻는 AI 6곳 중 하나를 고르면(칩 6개, `localStorage` 저장) **GenRank.com 26개 카테고리 인용 유형 합산**으로 계산한 프로필을 보여 줍니다: **공신력 출처 비중·6곳 중 순위**, **블로그·쇼핑몰·SNS·커뮤니티 비중**(의존도 순위), **이 AI가 가장 기대는 분야**(예: ChatGPT → 뷰티 및 퍼스널케어, 인용의 32%가 블로그·쇼핑몰·SNS) + 리포트/GenRank 카테고리 링크, **이번 주 내 방어력**(유형별 정답률 + 가장 약한 함정), 그 AI 전용 **가드 프롬프트** 복사.
- 결과 카드 안에도 같은 프로필(`#quiz-my-ai`)이 붙고, 공유 링크 토큰 8번째 칸에 내 AI가 들어가(`?result=v1_S_5_5_all_none_1000_gpt#quiz`) 공유 배너에 “내 AI ChatGPT”로 보입니다.

### ④ 결과 뒤 이어 할 행동 (핵심 기능)
- 라운드 피드백마다 **[이 함정 역질문 프롬프트 복사]** — 그 문제 유형의 역질문을 바로 복사.
- 결과 카드: 등급 카드 → 약점 처방·역질문 프롬프트 → **내 AI 면역 프로필** → **“이제 이렇게 하세요” 3단계**(① 내 AI에게 역질문 ② 틀린 함정의 실제 브랜드 GenRank 원문 링크 ③ 다음 주 챌린지 .ics) → 등급 카드 링크 복사·공유·다시 풀기·자유 연습 전환.

### ⑤ 디자인과 만듦새 전면 쇄신
- **이모지 0개**: UI·정적 HTML(`index.html`, `c/*/index.html` 26개, `insights/index.html`)에서 이모지 아이콘을 모두 제거하고, `ICONS`(Python `build_static.py`·JS `app.js` 동일 경로)의 **모노톤 선형 인라인 SVG**(달력·불꽃·클립보드·방패·타깃·메시지·공유·외부링크·검색·차트·비교·분야 5종·유형 4종 등 30종)로 교체했습니다. 외부 인용 제목에 섞인 이모지도 `plain_title`로 제거합니다.
- **숫자 상자 격자 제거**: 히어로 `stat-strip`(4칸 KPI) 삭제, 인사이트 페이지 `insight-stats` 4칸 격자 → 한 문단 `lede-facts`, 카테고리·리포트 `quality-cards` 4칸 격자 → 한 줄 `qledger`, 퀴즈 등급 카드 5칸 격자 → 한 줄 등급표(`.quiz-grade-list`).
- **흔한 AI 디자인 제거**: 카드 상단 그라데이션 띠(`.quiz-card::before`, `.verdict-card::before`), 왼쪽 색 띠(`border-left` 4px — hype·factcheck·action-next·callout·result-rx·compare-row·banner 등), 빛나는 신호등 그림자, 카드 격자의 배경·그림자 → **괘선(위 1px/2px 실선)과 활자 위계**의 신문형 칼럼으로 바꿨습니다. `featured-grid`·`hype-grid`·`how-grid`·`grade-grid`·`finding-grid`·`signal`·`model-cards` 모두 상자 없는 지면으로.
- **타이포그래피·여백**: 히어로 62px까지 커진 세리프 제목(모바일 30~34px), 섹션마다 굵은 상단 괘선+번호, `word-break: keep-all`·`text-wrap: balance`, 본문 16.5px/1.62, 촘촘한 칩 대신 여백 있는 조판. 버튼·패널·카드는 각진 4~6px 반경으로 통일.
- **모바일 375px**: 상단 바 아래 **가로 스크롤 주요 메뉴(`.topbar-mobile`)** 추가(이전에는 960px 이하에서 상단 링크가 숨겨져 이동이 어려웠음), 375px에서 가로 넘침 0 — 첫 화면·퀴즈·결과·자가진단·면역 프로필·인사이트·카테고리 페이지 모두 검증.

---

## v5에서 만든 것 — "이 AI 추천, 광고 몇 %일까?" 퀴즈형 팩트체크 게임 (2026-12-26, 독창성 개편)

v3 재심사에서 독창성 0/10점(“브랜드 검색→리포트 형식이 다른 참가작과 겹침 · 누가 들어와도 같은 결과 · 공유할 반전이 없음”)이었던 점을 뒤집기 위해, **첫 화면 자체를 퀴즈 게임으로 바꿨습니다.** v4의 검색·팩트체크·인사이트·보관함은 퀴즈 아래 `#brands` 이하에 그대로 남아 있습니다.

### ① 첫 화면 = 퀴즈 게임 (정적 HTML에도 프리렌더링)
- `<title>`·`<h1>`: **“이 AI 추천, 광고 몇 %일까? — AI 낚시 판별력 퀴즈 & 팩트체크 게임”**. 히어로 아래 `#quiz-app`에 **첫 번째 실제 문제(‘ChatGPT’ 공신력 출처 비율 %)와 선택지 4개**, 분야 선택 칩 5개, 규칙 5개, 등급 체계 5장, `<details>` 정답·해설 미리보기(근거 막대 + GenRank 원문 링크)가 **정적 HTML에 그대로** 들어 있습니다. JSON-LD에 `Quiz`/`Question` 스키마 추가.
- **분야 선택 → 5라운드**: `전체 믹스(64문항)` / `병원·건강(15)` / `금융·보험(14)` / `가전·쇼핑(17)` / `카페·외식·서비스(16)`. 분야 칩을 누르면 미리보기 문제가 그 분야 문제로 바뀌고, 선택지를 누르면 바로 시작해 4개 유형을 모두 포함한 5문제 덱을 출제합니다(1라운드 = 미리보기 문제, 2~5라운드 셔플).
- **문제 유형 4종** (모두 스냅샷 실데이터에서 자동 생성, 정답 위치는 섞음):
  - **광고 블로그 함정형** — 브랜드 엔티티 출처 `sources`(최근 4주·상위 10개 도메인)로 공신력(공공·언론·백과·공식) 비율을 % 선택지 4개로 맞히기. 공식 홈페이지 도메인은 v4와 같은 규칙으로 ‘공식 사이트’로 재분류.
  - **블라인드 진짜 1위형** — 같은 카테고리 상위 3개 브랜드 중 공신력 비율 차이가 5%p 이상인 두 후보를 A/B로 가려 이름·%를 숨기고, AI 1위 지목 수·출처 분포 막대만 보여 준 뒤 “공신력 출처가 더 두터운 쪽”을 고르게 함.
  - **AI 편향 주범형** — 카테고리 `citations.types`로 AI 6곳 각각의 블로그·쇼핑몰·SNS·커뮤니티(portal+shopping+social+community) 비중을 계산해, 보기 4곳 중 가장 높은 AI를 맞히기(1·2위 차이 3%p 미만 카테고리는 출제 제외).
  - **4주 급상승 미스터리형** — `history`에서 **같은 방법론 대버전으로 비교 가능한 최근 3주**(v7.0~7.2) 사이 10계단 이상 급등한 브랜드(예: 한경희 HEVS-D100 66위→12위, 54계단)의 순위 흐름 막대와 4주 안정성 산식(예: 0점)·카테고리 인용 편중을 보여 주고 “반짝 급등인가 진짜 상승인가”를 고르게 함. 4주 전(v4.3) 주는 비교에서 제외했다고 해설에 명시.

### ② 매 라운드 즉시 반전 해설 + 근거 막대 + 개별 GenRank.com 원문 링크
- 답을 고르면 즉시 정답/오답(아이콘), **콤보 점수**(정답 100점 + 연속 정답마다 +50, 최대 1,000점), 정답 위치 표시, 해설 문단, **근거 막대그래프**(출처 유형 비중 / 두 후보 비교 / AI별 비중 / 3주 순위 흐름), **GenRank.com 원문 링크**(브랜드 `/ko-kr/e/{slug}`, 카테고리 `/ko-kr/c/{key}`, 질문 `/ko-kr/q/{slug}`)와 이 앱의 브랜드 팩트체크 링크를 표시합니다.
- 라운드 진행 막대(정답 초록·오답 빨강), 남은 라운드/점수/콤보 칩, 키보드 접근 가능한 `<button>` 선택지.

### ③ 개인화된 결과 — 사람마다 다른 ‘AI 낚시 판별력 등급 카드’
- 등급 5종: **S 인간 팩트체커**(5/5) · **A 깐깐한 의심러**(4/5) · **B 블로그 반신반의러**(3/5) · **C AI 순수 맹신러**(1~2/5) · **D AI 추천 순정파**(0/5).
- 정답률·점수·최고 콤보·선택 분야 + **유형별 정답률**(광고 블로그 함정형/블라인드 진짜 1위형/AI 편향 주범 찾기형/4주 급상승 미스터리형)을 바 차트로 보여 주고, **가장 많이 틀린 유형**을 기준으로 약점 설명·처방·**그 유형에 맞는 역질문 프롬프트**(복사 버튼)를 생성합니다. 5/5 만점이면 “완벽 방어형” 처방과 방어용 프롬프트를 줍니다.
- **공유**: `?result=v1_{등급}_{정답수}_5_{분야}_{약점유형|none}_{점수}#quiz` 링크 복사, Web Share(없으면 클립보드), 같은 판 5문제·해설 다시 보기. 공유 링크를 열면 상단에 **등급 요약 배너**(등급·분야·정답 수·점수·약점)와 **“나도 이번 주 챌린지 도전하기”** 버튼이 뜨고, 누르면 그 분야로 새 게임이 시작됩니다.
- **기록**: `localStorage` `genrank.quiz.v1`에 최고 점수·등급, 누적 판 수, 최근 10판 기록을 저장하고 첫 화면·결과 카드에 “내 최고 기록”으로 표시합니다.
- **딥링크**: `?field=health#quiz`처럼 분야를 지정해 열 수 있고, 26개 카테고리 정적 페이지의 `이 분야 이번 주 챌린지 풀어보기` 버튼이 해당 분야로 연결합니다.

### ④ v4 기능 유지 + 모드 탭
- 상단·홈의 모드 탭: `주간 챌린지`(#quiz) · `30초 진단`(#diagnose) · `브랜드 팩트체크`(#brands) · `횡단 인사이트`(#/insights) · `비교 보관함`(#/compare). `#brands` 이하에 v4의 검색창·`#empty-state`·`#slow-loading-banner`·`#error-banner`·`#retry-load`·`#hype`·`#track`·주목 리포트·합의 요약·3단계 팩트체크·인사이트·비교 가이드·26개 카테고리·Action Next·판단 기준이 그대로 있습니다.
- `scripts/fetch_data.py --check-new-week`, `scripts/weekly_update.sh`, `c/{key}/index.html` 26개, `insights/index.html` 유지.

---

## v4에서 새로 고친 것 (v3 재심사 38.9/80 → 반영)

### ① GenRank.com 개별 원문 링크를 데이터가 보이는 모든 곳에
- **홈 주목 리포트 카드**(`#featured`)·**26개 카테고리 카드**·**홈 검색 결과**·**AI 6곳 합의 요약 표**·**실제 검증 예시**·**횡단 인사이트 표**·**비교 표**(`#/compare`·예시 비교)·**리포트 각 탭**(합의·출처·질문·안정성)·**정적 `c/{key}/index.html`**·**`insights/index.html`**에 그 데이터에 맞는 **카테고리 `/ko-kr/c/{key}` · 브랜드 `/ko-kr/e/{slug}` · 질문 `/ko-kr/q/{slug}`** 링크를 직접 붙였습니다. (예: 카드마다 “1위 ChatGPT GenRank ↗ · AI 및 자동화 카테고리 ↗ · 질문: … ↗”, 비교 표에는 ‘GenRank 원문’ 행과 열 머리 링크, 인용 도메인은 실제 인용 원문 URL로 연결)
- 스냅샷의 실제 `slug`/`key`/질문 slug로 링크를 생성하며, 링크가 없는 데이터에는 링크를 만들지 않습니다.

### ② 새 주차 측정 자동 갱신 절차 (로컬 cron — GitHub Actions 아님)
- **`scripts/fetch_data.py --check-new-week`** — `/runs?language=ko`를 불러와 스냅샷 `meta.week_start`와 최신 `completed` 에디션을 비교. exit 0(새 주차 있음) / 1(최신) / 2(확인 실패). 오늘(2026-12-26) 실행 결과 `UP_TO_DATE snapshot=2026-12-20 latest_completed=2026-12-20` (exit 1).
- **`scripts/weekly_update.sh`** — 새 주차가 있을 때만 `fetch_data.py --refresh` → `verify_data.py` → `build_static.py` → `git commit` → `git push origin main`. 새 주차가 없으면 `/runs` 1회 호출 후 종료.
  ```bash
  # cron 예시: 매일 04:00 KST 실행 (새 주차가 없으면 바로 종료)
  0 4 * * * cd /path/to/genrank-trust-checker && GENRANK_API_KEY=... ./scripts/weekly_update.sh >> .cache/weekly_update.log 2>&1
  ```
- **프론트엔드 ‘최신 주차 확인’** (`app.js` `runEditionCheck` / `editionCheckHTML`) — 페이지 로드 시와 버튼 클릭 시 ① 스냅샷 JSON을 `no-store`로 다시 읽어 서버 스냅샷의 `meta.week_start`와 대조하고 ② GenRank 한국 지수 주차 달력(일요일 00:00 KST 시작, 에디션은 +2일 완료)으로 지금 기준 최신 주차를 계산해 스냅샷 주차와 비교합니다. 최신이면 “최신 주차예요”, 앞서면 “새 주차 데이터가 나왔을 수 있어요 — `scripts/weekly_update.sh`로 갱신” 안내를 `#edition-status`에 표시합니다.
- **정직하게**: GitHub Actions 워크플로는 토큰의 `workflows` 권한 제약으로 추가하지 않았고, 자동으로 돈다고 주장하지 않습니다. 브라우저는 API 키 없이·CORS 없이 GenRank API를 부를 수 없어서 **주차 달력 + 스냅샷 메타데이터 대조**만 합니다(화면에도 그렇게 적혀 있음).

### ③ 구매 전 3단계 팩트체크 워크플로우 (정적 HTML + 동적 리포트 모두)
`index.html`의 `#example`, 각 `c/{key}/index.html`, 동적 리포트(요약 바로 아래)에 같은 `[data-factcheck]` 패널이 들어갑니다.
1. **공공데이터·공식 확인처 딥링크** — 선택한 브랜드명이 자동 쿼리로 들어간 실제 클릭 버튼:
   - 소비자24 리콜·피해구제 `https://www.consumer.go.kr/user/ftc/consumer/totsearch/441/selectTotSearch.do?q={브랜드}`
   - 식품안전나라 회수·판매중지 `https://www.foodsafetykorea.go.kr/portal/search/searchSelect.do?query={브랜드}`
   - 금감원 파인(FSS 통합검색) `https://www.fss.or.kr/fss/search/search/list.do?query={브랜드}&siteIdKey=fine%40`
   - 심평원 병원평가·통합검색 `https://www.hira.or.kr/co/search.do?query={브랜드}`
   - 다나와 최저가 `https://search.danawa.com/dsearch.php?query={브랜드}` · 네이버 쇼핑 최저가 `https://search.shopping.naver.com/search/all?query={브랜드}` · 네이버 지도 방문자 리뷰 `https://map.naver.com/p/search/{브랜드}`
   - 2단계에서는 AI가 인용한 1위 도메인·실제 인용 원문 URL·GenRank.com 인용 출처/질문 페이지로 연결합니다.
2. **체크리스트 상태 저장(`localStorage` `genrank.checklist.v1`)** — 3단계 체크박스를 누르면 `n / 3` 진행률·막대·최종 판단이 실시간 반영되고 저장됩니다(새로고침 유지). 판단 규칙: 0개 → 노랑·빨강은 “광고 편향 주의”, 초록은 “교차확인 필요” / 1~2개 → “교차확인 필요” / 3개 → “안심 구매”.
3. **기기 기능·일정 연동** — **‘다음 주 AI 추천 변동 재확인 일정(.ics) 저장’** 버튼이 iCalendar(VEVENT·VALARM 포함) 파일 `genrank-recheck-{slug}-{날짜}.ics`를 실제로 내려받습니다(다음 주 에디션 예상일 화요일 09:00 KST, 예: 스냅샷 2026-12-20 → 2026-12-29). **‘검증 요약 복사/공유’** 버튼은 `navigator.share`(Web Share)가 있으면 공유 창을, 없으면 클립보드 복사를 사용합니다.

### ④ 첫 화면 즉시 사용성 & 독창성 프레이밍
- 정체성: **“AI가 1위라는데 살까 말까? — 구매·방문 전 30초 광고 편향 팩트체크 & 교차검증 도구”** (title·h1·og·JSON-LD·첫 화면).
- 첫 화면 최상단: **검색창**(정적 HTML에도 실제 `<input id="search-input">`), 바로 검증 칩, **`#edition-check` 최신 주차 확인**.
- 바로 아래 **`#hype` 이번 주 AI 과대포장 주의 브랜드** — AI 6곳 중 3곳 이상이 1위로 꼽았는데 공신력 출처 비중이 10% 미만인 브랜드(312개 중 22개, 상위 6개: ChatGPT·KT·LG유플러스·맘스터치·현대해상·Jaksim Study Cafe). 각 항목에 30초 팩트체크·GenRank 브랜드/카테고리 링크·‘+ 관심 브랜드 저장’.
- 이어서 **`#track` 관심 브랜드 저장 & 주간 변동 추적** — 저장한 브랜드의 **지난주 → 이번 주 순위 변동**(`▲/▼`, 예: ChatGPT 지난주와 같은 1위)을 보여주고, 보관함 바의 칩에도 변동을 표시합니다.
- 보관함 비교 표에는 **‘주간 변동 (지난주 → 이번 주)’** 행이 추가됐습니다.

### ⑤ 안정성 UI — 정적 DOM과 코드 양쪽에
| 상태 | DOM 요소 | 동작 |
| --- | --- | --- |
| 검색 0건 | `#empty-state` (홈 `#search-results` 안, `index.html` 정적 HTML에도 존재) | 추천 키워드 칩 7개 + ‘검색어 지우기’ + ‘ChatGPT 검증해 보기’ |
| 느린 응답 | `#slow-loading-banner` (`index.html`·모든 정적 페이지에 존재, `data-slow-threshold-ms="1200"`) | 스냅샷 응답이 1.2초를 넘기면 표시(경과 초 갱신), 로딩 완료 시 숨김, ‘다시 시도’ 버튼 |
| 로드 실패·오프라인 | `#error-banner` + `#retry-load` (+ `#error-json-link`) | 실패 이유·오프라인 안내 표시, ‘다시 시도’로 재요청, 정적 리포트는 유지 |

`index.html`, `c/{key}/index.html` ×26, `insights/index.html` 모두 `#app-status`(위 배너 2개)를 정적 HTML에 포함하고 `app.js`가 같은 ID를 제어합니다.

### ⑥ README 보완
- 이 문서 맨 위에 **서비스 소개 · 로컬 실행 방법 · 정확한 API v2 경로 목록**을 넣었습니다.

---

## 이전 버전(v3) 기능 요약

- **정적 프리렌더링(SSG)** — `scripts/build_static.py`가 `index.html` `#app`에 실제 리포트 HTML을 베이크. 26개 `c/{key}/index.html`, `insights/index.html`, `sitemap.xml`(28 URL), `robots.txt`, `og-image.png`(1200×630). 고유 title·description·canonical·og:image·JSON-LD.
- **검증 리포트** (카테고리별 상위 12개 브랜드) — 신뢰점수 링·신호등·4개 신호·자동 요약, ① 요약&비교(두 브랜드 비교) ② AI 6곳 합의(히트맵) ③ 출처 추적(도메인·인용 원문 URL·AI별 출처 유형) ④ 실제 질문·답변(대표 질문 AI 6곳 발췌) ⑤ 4주 안정성(순위 흐름·방법론 대형 버전 다른 주 제외).
- **내 관심 브랜드 보관함 & 나란히 비교** (`#/compare`, `?compare=키:슬러그,…`) — 최대 3개, localStorage `genrank.tray.v1`, 공유 링크.
- **횡단 인사이트** (`#/insights`, 정적 `insights/index.html`) — 만장일치의 역설(312개 중 2개), 4주 사이 가장 흔들린 카테고리, AI별 출처 편향.
- **Action Next** — 신호등 등급별 3단계 행동 가이드 + 카테고리별 공식 확인처(브랜드명 쿼리 딥링크) + 한 줄 요약 복사.
- **신뢰도 산식** — `0.30×합의도 + 0.30×출처품질 + 0.15×다양성 + 0.25×안정성`(계산 불가 신호는 가중치 재분배). 신호등: 75↑ 초록불(근거 탄탄) · 60~74 노랑불(교차 확인 필요) · 60↓ 빨강불(근거 취약). 점수는 GenRank.com 공식 점수가 아닌 자체 산식입니다.

---

## 스크린샷

### v6 (2026-12-27) — 에디토리얼 재설계 · 주간 챌린지 · 30초 복붙 자가진단 · 내 AI 면역 프로필

| | |
| --- | --- |
| ![v6 홈](docs/screenshots/v6-home.png) | ![30초 복붙 자가진단](docs/screenshots/v6-diagnose.png) |
| 홈 — 이번 주 챌린지 스트립 + 이번 주 5문제(2026-52주) | 30초 복붙 자가진단 — AI 답변에서 찾은 브랜드 5곳과 역질문 |
| ![내 AI 편향 면역 프로필](docs/screenshots/v6-ai-profile.png) | ![결과 카드](docs/screenshots/v6-result.png) |
| 내 AI 편향 면역 프로필 — ChatGPT 출처 편향·방어력·가드 프롬프트 | 결과 카드 — 등급·약점 처방·면역 프로필·이어 할 행동 3단계 |
| ![횡단 인사이트](docs/screenshots/v6-insights.png) | ![카테고리 리포트](docs/screenshots/v6-category.png) |
| 인사이트 — 숫자 상자 격자 대신 한 문단 사실 요약 | 카테고리 리포트 — 4개 신호는 괘선 원장으로 |
| ![모바일 홈](docs/screenshots/v6-mobile-home.png) | ![모바일 결과](docs/screenshots/v6-mobile-result.png) |
| 모바일 390px — 상단 가로 메뉴·주간 스트립·퀴즈 | 모바일 390px — 결과 카드·내 AI 면역 프로필 |

### 이전 버전(v3~v5) 스크린샷

| | |
| --- | --- |
| ![홈](docs/screenshots/home.png) | ![검증 리포트](docs/screenshots/report-summary.png) |
| (v3) 홈 — 검색·과대포장 주의 브랜드·주목 리포트 | (v3) 검증 리포트 — 신뢰점수·4개 신호·3단계 팩트체크 |
| ![AI 6곳 합의](docs/screenshots/consensus.png) | ![실제 질문·답변](docs/screenshots/answers.png) |
| AI 6곳 합의 — AI별 1위와 히트맵 | 실제 질문·답변 — AI 6곳의 답변 발췌·인용 |
| ![4주 안정성](docs/screenshots/stability.png) | ![모바일 리포트](docs/screenshots/mobile-report.png) |
| 4주 안정성 — 순위 흐름·방법론 구분 | 모바일 검증 리포트 (390px) |
| ![나란히 비교](docs/screenshots/compare.png) | ![횡단 인사이트](docs/screenshots/insights.png) |
| 보관함 · 나란히 비교 — 신뢰점수·출처 구조·주간 변동 | 데이터의 새로운 발견 — 만장일치 역설·4주 변동·AI별 출처 편향 |

---

## 데이터 스냅샷

`data/genrank_snapshot.json` (약 1.6MB) — GenRank.com API v2 (한국어 지수) **제52주(2026-12-20) 에디션**.

| 항목 | 수 |
| --- | --- |
| 심층 분석 카테고리 | 26개 (8개 주제군) |
| 전체 카테고리 목록 | 622개 |
| 카테고리별 순위 | 상위 15개 브랜드 × 26 |
| 매트릭스 | 상위 12개 브랜드 × AI 6곳 × 4주 |
| 인용 출처 | 카테고리별 상위 20개 도메인 + 인용 페이지(최대 3개) + AI별 유형 구성 |
| 순위 이력 | 4개 에디션 × 상위 20개 브랜드 (방법론 버전 포함) |
| 질문 | 카테고리별 질문 목록 + 대표 질문 1개에 대한 AI 6곳 실제 답변 |
| 브랜드 개요 | 상위 3개 브랜드 × 26 |
| 기준 데이터 | AI 6곳(가중치 25/23/19/16/9/8), 방법론 v7.2, 질문 6,549개 |

### 새 주간 데이터로 갱신하기

```bash
# 방법 A — 자동 (로컬 cron 권장): 새 주차일 때만 전체 갱신 + 커밋 + 푸시
GENRANK_API_KEY=... ./scripts/weekly_update.sh

# 방법 B — 수동
GENRANK_API_KEY=... python3 scripts/fetch_data.py --refresh
python3 scripts/verify_data.py
python3 scripts/build_static.py
git add -A && git commit -m "data: GenRank 주간 에디션 갱신" && git push origin main
```

- 프론트엔드의 ‘최신 주차 확인’은 위 스크립트가 만든 스냅샷과 주차 달력을 대조합니다(브라우저에서 API 직접 호출 없음).

---

## 구조

```
genrank-trust-checker/
├── index.html                  # 정적 프리렌더 홈 (첫 퀴즈 문제·선택지·규칙·등급 체계 + 검색·팩트체크·상태 배너)
├── insights/index.html         # 횡단 인사이트 정적 페이지 (개별 GenRank 링크)
├── c/{key}/index.html          # 26개 카테고리 정적 페이지 (퀴즈 CTA·팩트체크·Action Next·개별 링크·JSON-LD)
├── styles.css                  # 한지·단청 주홍 에디토리얼 반응형 스타일 (+ v5 퀴즈 · v6 주간 챌린지·자가진단·면역 프로필 컴포넌트)
├── app.js                      # 라우터·주간 챌린지·복붙 자가진단·내 AI 면역 프로필·신뢰도 산식·보관함·인사이트·3단계 팩트체크·.ics·최신 주차 확인 (의존성 0, 이모지 0·SVG ICONS)
├── og-image.png                # 공유 썸네일 1200×630
├── sitemap.xml · robots.txt    # 검색 노출용 (28 URL)
├── data/
│   ├── genrank_snapshot.json   # GenRank.com API v2 스냅샷 (meta.schedule 포함)
│   └── quiz_bank.json          # 퀴즈 뱅크 64문항 (분야 5 · 유형 4 · 등급 5 · 처방/프롬프트 · weekly_starters) — 스냅샷에서 자동 생성
├── scripts/
│   ├── fetch_data.py           # 스냅샷 생성 (--refresh, --check-new-week, 캐시·속도 제한·재개)
│   ├── quiz_bank.py            # 스냅샷 → data/quiz_bank.json 생성 (문제·정답·근거·GenRank 링크)
│   ├── weekly_update.sh        # 주간 자동 갱신 (새 주차일 때만 refresh→verify→build→commit→push)
│   ├── build_static.py         # SSG: quiz_bank.json·홈·인사이트·카테고리 26p·sitemap·robots·og-image 생성
│   ├── verify_data.py          # 스냅샷 무결성·키 유출 검사
│   └── explore.py              # 탐색용 축소 캐시 클라이언트 (개발 보조)
├── LICENSE (MIT)
└── README.md
```

---

## 검증 (v6, 2026-12-27 KST)

- `python3 scripts/quiz_bank.py` — `data/quiz_bank.json` 64문항 + 분야별 주간 시작 문제 `weekly_starters["2026-12-20"]` (all 현대해상 / health 연세대학교 치과대학병원 / money 카카오뱅크 / devices LG 그램 / food 스카이스캐너). 경고 0.
- `python3 scripts/verify_data.py` — snapshot OK (API 키 0). `python3 scripts/build_static.py` — `index.html` 107KB(주간 챌린지 첫 문제·자유 연습 전환·30초 자가진단·내 AI 6칩 포함) · `c/{key}/` ×26 · `insights/index.html` 39KB · sitemap 28 URL · og-image(새 문구).
- 이모지 검사 — `app.js`·`styles.css`·`index.html`·`insights/index.html`·`c/*/index.html` 26개 전체에서 UI 이모지 **0개** (외부 인용 제목은 `plain_title`로 제거). `.stat-strip`·`.insight-stats`·`.quality-cards`·`.quiz-grade-grid` **0개**.
- **Playwright 헤드리스 Chromium v6 테스트** (`.cache/test_v6.py`, 150여 체크, 데스크톱 1280px·모바일 375/390px, 콘솔·페이지 오류 0) — **ALL PASS**:
  - 정적 HTML(JS 끔): 새 title·h1, 이번 주 첫 문제(현대해상)·분야 5·등급표 5·정적 해설 details·주간 스트립·`#paste-input/#paste-go/#paste-sample`·`#myai` 6칩, v4/v5 유지 DOM(`#empty-state`·`#slow-loading-banner`·`#error-banner`·`#retry-load`·`#search-wrap`·`#hype`·`#track`·`#featured`·`#example`·`#insights`·`#compare-guide`·`#browse`·`#action`·`#how`), 출처 씰, JSON-LD Quiz, 상단 그라데이션 띠 제거 확인.
  - 정적 `c/software-ai/`: `.quality-cards` 0 · `.qledger` 1 · 이모지 0. 정적 `insights/`: `.insight-stats` 0 · `.lede-facts` 1 · 이모지 0.
  - JS 홈: 콘솔 오류 0, JS 주간 시작 문제 = 정적 문제, 주간 칩, 자유 연습 전환 버튼. **내 AI**: ChatGPT 선택 → “공신력 출처 비중 6곳 중 2위” 프로필(인용 비중·가장 기대는 분야·방어력·가드 프롬프트) + 스트립 표시 + 프롬프트 복사 + `localStorage.model`.
  - **30초 복붙 자가진단**: 빈 입력 안내 → 예시 답변 → **브랜드 5곳** 매칭(코웨이 아이콘 정수기 3·SK매직 초소형 플러스 직수 정수기·청호나이스·쿠쿠 인스퓨어 MINI100 정수기·브리타), 브랜드별 30초 팩트체크·GenRank 브랜드 `/ko-kr/e/`·카테고리 `/ko-kr/c/` 링크 ≥15개, 역질문 프롬프트 복사, 미매칭 안내, 지우기.
  - **이번 주 챌린지**: 5라운드 완주(4유형 출제) · 라운드마다 정답/오답·콤보·근거 막대·GenRank 원문 링크·역질문 프롬프트 버튼 · 결과 카드 “2026-52주 이번 주 챌린지 결과 카드”·S등급·연속 1주·이어 할 행동 3단계·결과 안 내 AI 프로필 · `localStorage.weekly[2026-12-20].correct=5`·`types` 누적 · 스트립 “연속 1 · 이번 주 완료” · **다음 주 챌린지 .ics 다운로드(VEVENT·VALARM)** · 공유 링크 `?result=v1_S_5_5_all_none_1000_gpt#quiz` · 다시 풀기 → “이번 주 완료” 표시 · 분야 전환(금융·보험 → 카카오뱅크) · 자유 연습 전환.
  - 공유 링크: 배너(등급·분야·내 AI ChatGPT) → “나도 이번 주 챌린지 도전하기” → 배너 제거·새 퀴즈. 예전 v5 토큰(`?result=v1_B_3_5_health_blind-top_450#quiz`)도 그대로 동작.
  - 회귀: 검색 결과·0건 `#empty-state`→Escape, 리포트 `sources` 탭 `.qledger`, `summary` 탭 verdict+신호 4개+챌린지 CTA, `#/insights`(lede-facts·stat grid 없음), `#/compare`·보관함 담기→비교 표.
  - 엣지: 스냅샷 실패 → `#error-banner` 표시(정적 대체 안내), 응답 지연 → 1.2초 뒤 `#slow-loading-banner` 표시.
  - 모바일 375px: 홈·자가진단·프로필·퀴즈 결과 가로 넘침 0, `.topbar-mobile` 노출, 인사이트·카테고리 정적 페이지 넘침 0, 콘솔 오류 0.

## 검증 (v5, 2026-12-26 KST)

- `python3 scripts/quiz_bank.py` — OK `data/quiz_bank.json` 64문항 (전체 64 / 병원·건강 15 / 금융·보험 14 / 가전·쇼핑 17 / 카페·외식·서비스 16 · 유형 4종 모두 분야별 1문항 이상 · 경고 0).
- `python3 scripts/verify_data.py` — OK snapshot OK (API 키 0). `python3 scripts/build_static.py` — `data/quiz_bank.json` · index.html 94KB(첫 문제·선택지 4·규칙·등급 5 포함) · `c/{key}/` ×26 · `insights/index.html` 39KB · sitemap 28 URL · og-image.
- `python3 scripts/fetch_data.py --check-new-week` — 실제 `/runs` 호출 `UP_TO_DATE snapshot=2026-12-20 latest_completed=2026-12-20` (exit 1, v4와 동일).
- **Playwright 헤드리스 Chromium v5 테스트** (`.cache/test_v5.py`, 257개 체크, 데스크톱 1280px·모바일 390px, 콘솔/페이지 오류 0) — **ALL PASS**:
  - 정적 HTML(JS 끔): 새 title·h1, `#quiz` 첫 실제 문제(‘ChatGPT’ 공신력 출처 %)·선택지 4·분야 칩 5·규칙 5·등급 5장·`<details>` 정답 해설·근거 막대·GenRank 브랜드/카테고리 링크, 모드 탭 4, JSON-LD `WebApplication`+`Quiz`+`Question`+`ItemList`, v4 섹션 전부 유지(검색창·`#empty-state`·배너 2종·`#hype` 6·`#track`·`#featured` 6·합의 표·3단계 팩트체크 딥링크 7종·체크박스 3·`.ics`·`#insights` 3·비교 표 11행·카테고리 26·`#action` 3·`#how`).
  - 정적 `c/services-health-checkup/`: `이 분야 퀴즈 풀어보기` → `?field=health#quiz`; `c/software-ai/` → `?field=all#quiz`; `insights/` 유지.
  - JS 퀴즈: 분야 칩 선택→미리보기 문제 교체, 5라운드 완주(문제 유형 4종 모두 출제·고유 5문제), 매 라운드 정답/오답 피드백·콤보 점수·근거 막대·GenRank 원문 링크·블라인드 비교 2그룹, S등급(5/5·1,000점·완벽 방어형)·D등급(0/5·약점 처방)·A등급(병원·건강 4/5·AI 편향 주범 찾기형 처방+전용 프롬프트) 3판이 서로 다른 결과 카드와 공유 토큰 생성, 프롬프트 복사·공유 링크 복사(`?result=v1_S_5_5_all_none_1000#quiz`), `localStorage` 최고 기록·누적 판수 유지, 결과 카드 5문제 해설 다시 보기(GenRank 링크 15개).
  - 공유 링크 `?result=v1_A_4_5_health_ai-bias_750#quiz`: 등급 요약 배너(등급·분야·4/5·750점·약점 유형·설명) + `나도 도전하기` → 배너 제거·URL 파라미터 정리·병원·건강 분야로 새 게임 시작. `?field=money#quiz` 딥링크도 동작.
  - v4 회귀: 검색·0건 `#empty-state`→초기화, 체크리스트 3/3 ‘안심 구매’ 저장, `.ics` 다운로드(`DTSTART:20261229T000000Z`·`VEVENT`·`VALARM`), 요약 복사, 보관함 저장→`#track`→`#/compare`, 느린 응답 시 `#slow-loading-banner` 표시→숨김, 로드 실패 시 `#error-banner`→`다시 시도` 복구.
  - 모바일 390px: 퀴즈 첫 화면·결과 카드 가로 넘침 0, 콘솔 오류 0.

## 한계와 다음 단계

- **스냅샷 기반**: 이 앱은 2026-12-20 에디션을 보여줍니다. 새 주간 데이터는 위 갱신 절차로 반영합니다.
- **26개 카테고리 심층 분석**: 622개 전체 카테고리 중 소비 생활 밀착형 26개만 스냅샷에 담았고, 나머지는 `#/ext/{key}` 미리보기 + GenRank.com 원문 링크로 연결합니다.
- **인용 출처의 범위**: 브랜드별 인용 출처는 GenRank API가 상위 3개 브랜드에만 제공합니다. 그 외 브랜드는 카테고리 전체 최신 1주·상위 20개 도메인 기준이며, 범위를 항상 표시합니다.
- **방법론 버전**: 최근 4주 중 첫 주는 v4.3으로 대형 버전이 달라 순위 비교에서 제외했습니다.
- **딥링크는 각 기관의 검색 URL 규격에 의존**: 기관이 검색 URL을 바꾸면 링크가 기본 페이지로 열릴 수 있습니다(버튼은 항상 클릭 가능한 공식 도메인 링크).
- **자동 배포 없음**: GitHub Actions 워크플로를 추가하지 않았으므로 갱신은 로컬 cron/수동 실행으로 합니다.
- **복붙 자가진단의 범위 (v6)**: 312개 브랜드(카테고리별 상위 12개)의 **이름이 글 안에 그대로 나온 경우만** 찾습니다(줄임말·오타·새 브랜드는 못 찾음). 글이 브라우저 밖으로 나가지 않는 대신 서버 분석·요약은 없고, 신호등·비중은 그 브랜드의 GenRank.com 인용 데이터를 이 앱 산식으로 계산한 값입니다.
- **주간 챌린지·스트릭 (v6)**: 이번 주 5문제는 스냅샷 주차(`week_start`)로 정해지며, 새 주차 데이터가 `scripts/weekly_update.sh`로 반영돼야 다음 주 문제로 바뀝니다. 스트릭·완료 기록·내 AI 선택은 이 브라우저(`localStorage`)에만 저장되고 서버 계정은 없습니다. 다음 주 알림은 `.ics` 파일 다운로드 방식입니다(푸시 알림 아님).
- **내 AI 편향 면역 프로필 (v6)**: 26개 심층 카테고리의 AI 답변 인용 유형을 단순 합산한 값이며(응답 가중 아님), 모델별 가중치는 GenRank.com 방법론 기준입니다. “가장 기대는 분야”는 카테고리 답변 20건 이상인 것 중 블로그·쇼핑몰·SNS·커뮤니티 비중이 가장 높은 곳입니다.
- **퀴즈 뱅크의 범위**: 64문항은 2026-52주 스냅샷의 상위 3개 브랜드 엔티티 출처(브랜드별), 최신 1주 카테고리 인용 유형(AI 편향), 같은 대버전 최근 3주 순위(급등)에서만 생성합니다. 브랜드별 출처가 없는 브랜드는 블라인드·블로그 함정 문제로 출제하지 않습니다. 점수(콤보)·등급은 게임용 자체 산식이며 GenRank.com 공식 점수가 아닙니다.

## 라이선스

[MIT](./LICENSE) © 2026 꽃한소담
