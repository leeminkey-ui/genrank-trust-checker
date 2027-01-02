# AI 주말 코스 동선 검증기 — AI 추천 카페·맛집·명소·숙소를 동선·예산·영업조건으로 검증하는 주말 코스 플래너

**금요일 밤, AI가 짜 준 주말 코스. 그대로 나서도 될까요?**
토요일 12:30에 하남돼지집 가자는 AI 추천 — 그대로 움직이면 “16:00 오픈 전 도착 · 210분 대기”입니다.
**AI가 추천한 카페·맛집·명소·숙소를 실제 지점 좌표·영업시간과 엮어 타임라인·동선 지도·1인 예산·영업 조건 충돌을 바로 검증**하는 무료 주말 코스 플래너입니다. 로그인·설치·API 키가 필요 없습니다.

[**라이브에서 바로 쓰기**](https://leeminkey-ui.github.io/genrank-trust-checker/) · [시연 영상](https://youtu.be/God7tdzIkQw) · [GenRank.com 작품 페이지](https://www.genrank.com/ko-kr/contest/works/dev/0678) · **출처: GenRank.com**

> GenRank.com 개발 공모전 2027 · 개발 트랙 · 참가 번호 0678 · 팀 꽃한소담

---

## v9.3 미리보기 (2027-01-02) — 편집 매거진 × 트래블 플래너 디자인 업그레이드

| 데스크톱 첫 화면 (1440×900) | 모바일 첫 화면 (375×812) |
| --- | --- |
| ![v9.3 데스크톱 첫 화면](docs/screenshots/v93-desktop.png) | ![v9.3 모바일 첫 화면](docs/screenshots/v93-mobile.png) |

**주말 코스 타임라인 · SVG 동선 지도 · 스티키 요약 바** — 따뜻한 오프화이트 페이퍼 + 딥 네이비 잉크 + 청량한 티얼 포인트 1종 + 충돌/절약 시맨틱 컬러

![v9.3 타임라인과 동선 지도](docs/screenshots/v93-timeline.png)

**주간 AI 추천 검증 리포트** — 5개 권역 × 2일정 10개 코스(정류장 65곳) 전수 계산 · 전수 표 펼침

![v9.3 주간 AI 추천 검증 리포트](docs/screenshots/v93-report.png)

**v9.3에서 바꾼 것**

- **컬러 시스템 재정비** — 종전 주홍 단색을 포인트(액션·링크·활성)와 충돌(레드)·절약(그린)·주의(앰버) 시맨틱으로 분리해, “빨간색 = 위험”으로 의미가 섞이지 않게 했습니다. 배경 `#F4EFE4` · 잉크 `#12233A` · 포인트 `#0C6B82`.
- **타이포그래피 스케일** — Noto Serif KR(헤드라인·숫자) + Pretendard(본문, Noto Sans KR 폴백) 조합. H1 30~42px → 섹션 23~32px → 패널 21px → 정류장 21px → 본문 16px → 메타 12px로 위계를 정리하고, 한국어 단어가 중간에서 끊기지 않게 `word-break: keep-all`을 적용했습니다.
- **첫 화면 재구성** — 헤드라인 2줄 + 구체적 상황 리드 + 주 CTA **“내 주말 코스 바로 검증하기”** + 보조 CTA(주간 검증 리포트)를 한 화면에 두고, 오른쪽에 **내 코스 보관함 + 주간 순위 변동 알림** 카드를 배치했습니다. 첫 화면 안에 주간 리포트 핵심 수치 4개가 들어옵니다.
- **카드 위계와 여백** — 22px 라운드·소프트 섀도 3단계(`sm/md/lg`)·넉넉한 패딩으로 카드/패널/타일을 구분하고, 테두리 남발을 줄였습니다. 플래너는 “내 주말 조건” 컨트롤 도크 → 스티키 요약 바(플래너 영역에서만 고정) → 타임라인 + 동선 지도 → 발견 카드 순서로 읽히도록 정리했습니다.
- **타임라인·SVG 지도** — 정류장 카드를 흰 카드 + 종류별 컬러 태그 + 플래그 배지로 정돈하고, 타임라인 레일·도트·이동 칩(도보/대중교통/택시)을 다시 그렸습니다. SVG 지도는 잉크 핀(흰 숫자)·티얼 대중교통 점선·레드 택시 파선·권역 반경 링을 적용하고 범례를 2열 그리드로 정리했습니다.
- **모바일 완성도** — 375 / 480 / 768px 브레이크포인트, 375px 가로 스크롤 0px, 터치 타깃 44px 이상(버튼·칩·요약·주요 링크 실측 미달 0), 하단 고정 요약 바, 모바일에서는 지도를 1열 범례로 표시합니다.
- **하위 458개 페이지 일관성** — 정적 빌드 템플릿을 함께 수정해 `course/*` 5 · `c/*` 32 · `e/*` 419 · `insights/` 페이지에도 같은 헤더 키커·버튼·표·다크 푸터를 적용했습니다. OG 이미지 38종도 새 팔레트로 다시 생성했습니다.
- **README 정리** — 상단은 사용자 관점 서비스 소개와 v9.3 스크린샷으로 구성하고, 데이터 갱신 구조·오류 처리·로컬 실행 같은 기술 상세는 [맨 아래 기술 섹션](#7-기술-상세-개발자운영)으로 옮겼습니다.

**더 많은 v9.3 화면** — 발견 카드 · 정류장 교체 · 영업조건 충돌 · 저장 상태 · API 오류 · 태블릿 · 모바일은 [3-F절 스크린샷](#3-f-v93-스크린샷)에 있습니다.

---

## 1. 무엇을, 왜

**질문**: “AI가 1위라는데, 그 카페·맛집·숙소를 주말 코스로 짜면 실제로 돌아다닐 만할까? 이동 시간·예산·영업시간은?”

**이 서비스가 아니면 알 수 없던 사실** — GenRank.com AI 추천 순위와 실제 지점 좌표·영업시간·요금 데이터를 교차해야만 나오는 계산을 첫 화면에서 바로 보여 줍니다.

| 권역 · 조건 | AI 최다 추천 그대로 | 검증 결과 (앱이 고친 코스) |
| --- | --- | --- |
| 서울 성수·서울숲 · 당일치기 | 빽다방(4위) → **하남돼지집(7위) 12:30** → 서울숲(2위) → 뚜레쥬르(8위) → 백채(10위)<br>**“16:00 오픈 전 도착 · 210분 대기” 충돌 1건** | 점심에 백채김치찌개(10위) 배치, 하남돼지집은 저녁 18:00으로 이동 → **충돌 0건** · 6.5km · 59분 · 교통비 3,000원 · 1인 38,500원 |
| 서울 연남·홍대 · 당일치기 | ‘AI 최다 추천’ 명소 **서울식물원(5위)은 권역 중심에서 8.0km** → 대중교통 39분 · 2,000원 | 같은 슬롯의 권역 안 후보 **경의선 숲길(159위) 0.3km**로 바꾸면 이동 24.4km·118분 → **동선 최단 기준 6.1km·56분** |
| 인천 송도 · 당일치기 | 해변 9위 **인천 을왕리해수욕장은 24.6km** → **택시 57분 · 34,100원** (왕복 기준 교통비 총 70,300원) | 같은 슬롯 **송도 센트럴파크(77위) 0.4km** → 동선 최단 기준 **9.8km · 73분 · 4,500원** |
| 부산 해운대 · 1박 2일 | AI 최다 추천: 14.8km · 114분 · 교통비 4,500원 · 1인 217,000원 | **동선 최단: 6.8km · 62분 · 3,000원 · 1인 204,000원** (그랜드 조선 부산 69위 → 그랜드 조선 0.1km 거리) |
| 서울 성수·서울숲 · 기준 비교 | **AI 최다 추천** 6.5km·59분·1인 38,500원 | **동선 최단** 1.6km·26분·0원·1인 51,500원 / **가성비** 3.4km·49분·0원·**1인 31,500원(–7,000원)** |

첫 화면의 “이 서비스가 아니면 알 수 없던 사실” 패널이 즉시 계산하는 것:

1. **AI 1위 그대로 vs 검증 통과 코스** — 이동 km·분, 교통비, 1인 지출, 영업조건 충돌 건수 비교.
2. **영업 조건 충돌** — 도착~종료 시간이 오픈 전·마감 후·브레이크타임·체크인 전에 걸리는 후보를 찾아내고, 앱이 어떤 후보로 대체했는지 보여 줍니다. (예: 점심 12:30에 하남돼지집 16:00 오픈 → 210분 대기 → 백채김치찌개로 대체, 하남돼지집은 저녁 18:00 배치)
3. **권역 밖 후보** — GenRank 백분위(순위÷전체)가 높아도 6km 밖이면 동선이 꼬입니다. 같은 슬롯·같은 권역의 대안과 이동·교통비를 나란히 보여 줍니다.
4. **숙소 동선 검증** — 1박 2일로 바꾸면 붙는 GenRank 숙소(체크인 15:00·강릉 세인트존스 주말·성수기 16:00)와 권역 중심 거리·1박 요금. 성수·연남처럼 권역 안에 상위 숙소가 없는 경우 가장 가까운 숙소(예: 성수 → 반얀트리 클럽 앤 스파 서울 81위 4.5km)와 이동 시간을 솔직하게 보여 줍니다.
5. **이번 주 순위 변동** — 2026-12-27 에디션에서 성수 후보 16곳 중 15곳의 순위가 지난주와 달라졌습니다(예: 백채김치찌개 20위→10위, 서울숲 3위→2위). 다음 에디션(2027-01-03)이 나오면 보관한 코스에 “새 에디션 반영” 배지가 붙습니다.

### 주간 AI 추천 검증 리포트 (실데이터 전수 계산)

첫 화면 히어로 바로 아래 `#weekly-report` 섹션은 **GenRank.com 2026-12-27 에디션 순위 + OpenStreetMap 91개 지점 좌표·영업시간**만으로 빌드할 때마다 다시 계산한 집계입니다(지어낸 수치 0 — 무결성 검사가 모든 수치를 원본 데이터에서 재계산해 일치를 확인합니다).

| 지표 | 값 | 근거 |
| --- | --- | --- |
| 권역 밖 후보 포함 | **4 / 10 코스** | AI 그대로 코스: 송도 인천 을왕리해수욕장 24.6km(당일·1박) · 연남·홍대 서울식물원 8.0km(당일·1박) — GenRank 백분위 1위라서 |
| 최악 1개 코스 | **73.7km · 70,300원** (인천 송도 당일치기) | 권역 중심 24.6km 밖 을왕리해수욕장 · 직전 정류장에서 택시 57분·34,100원·34.1km 구간 포함. 같은 권역 ‘동선 최단’은 9.8km · 73분 · 4,500원 |
| 도착 시각 영업시간 충돌 | **2건 · 420분 대기** (정류장 65곳 중 2곳, 3.1%) | 하남돼지집 성수(한식당 7위) 16:00 오픈을 점심 12:30에 → “16:00 오픈 전 도착 · 210분 대기” × 2일정 |
| ‘동선 최단’으로 바꾸면 (10개 코스 합) | **328.4 → 148.2km (−55%)** | 이동 1,337 → 923분(−414분) · 교통비 193,100 → 49,500원(−74%) · 가성비 기준 1인 지출 합계 1,135,000 → 959,500원(−175,500원) |

- 계산 정의: **AI 그대로(naive)** = 영업시간을 무시하고 GenRank 백분위 1위만 고른 코스 · **검증 코스(ai)** = 영업조건(오픈 전·마감 후·브레이크타임·체크인 전)을 검증해 고친 ‘AI 최다 추천’ 코스 · **동선 최단(route)** · **가성비(value)**. 10개 코스 = 5개 권역 × (당일치기 · 1박 2일), 2인 · 예산 100,000원(1박 2일은 200,000원).
- 섹션에는 `근거 원문`으로 GenRank.com 브랜드(`e/…`)·분야(`c/…`) 링크 6개가 바로 붙고, `<details>` “10개 코스 전수 계산표 보기”를 펼치면 10행 × 4기준(km·분·교통비·충돌·권역 밖)을 그대로 볼 수 있습니다. 스크린샷: `docs/screenshots/v93-report.png` · `v93-mobile-table.png`.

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
8. **첫 화면 보관함 & 주간 순위 변동 알림** — 히어로 오른쪽(모바일에서는 히어로 아래) `#saved` 카드에 ① 저장한 코스 목록(없으면 빈 상태 안내) ② **주간 순위 변동 알림** — 후보 91곳 중 64곳(70%) 순위 변동, 최대 상승 인천 개항장 438→228위, 최대 하락 씨마크호텔 39→83위, 다음 에디션 2027-01-03(일) 00:00 KST ③ **다음 측정일 재점검 알림 `.ics`** 버튼(2027-01-03 09:00 KST 시작 · `RRULE:FREQ=WEEKLY;COUNT=8` 주간 반복 · 30분 전 VALARM · 보관함 코스로 바로 가는 URL)이 한 카드에 들어갑니다.

---

## 3. 디자인 시스템 (v9.3) — 편집 매거진 × 트래블 플래너

### 3-A. 컬러 — 따뜻한 종이 위의 딥 네이비 + 청량한 티얼

| 역할 | 토큰 | 값 | 쓰임 |
| --- | --- | --- | --- |
| 배경 | `--paper` / `--paper-2` | `#F4EFE4` / `#ECE5D4` | 따뜻한 오프화이트 페이퍼(미세 종이 질감), 구분선·칩 배경 |
| 카드 | `--card` / `--card-2` | `#FFFEFB` / `#FAF6EC` | 카드·패널 표면, 보조 타일 |
| 텍스트 | `--ink` / `--ink-2` / `--ink-3` | `#12233A` / `#41526A` / `#5C6C81` | 딥 네이비 제목 · 본문 · 메타(본문 대비 4.5:1 이상) |
| 포인트 | `--accent` / `--accent-ink` / `--accent-soft` | `#0C6B82` / `#075064` / `#E1F0F3` | 액션·링크·활성 칩·강조 숫자 1종 |
| 충돌 | `--red` / `--red-soft` | `#B3261E` / `#FBE8E4` | 영업조건 충돌 배지·충돌 카드·예산 초과 |
| 절약·정상 | `--green` / `--green-soft` | `#146C43` / `#E2F1E8` | 예산 여유·영업 OK·절약 수치 |
| 주의 | `--amber` / `--amber-soft` | `#855605` / `#FBF1D8` | 피크타임 경고·주간 변동 알림·지연 안내 |

- 종전에는 포인트 컬러와 충돌 컬러가 같은 주홍이어서 “빨강 = 위험” 의미가 섞였습니다. v9.3은 포인트를 티얼로 옮기고 레드·그린·앰버는 시맨틱 전용으로 분리했습니다.
- 그림자 위계 3단계(`--shadow-sm` / `--shadow-md` / `--shadow-lg`) + 22px 카드 라운드로 표면 깊이를 만들고, 푸터는 딥 네이비로 마감해 편집물의 끝맺음을 만들었습니다.

### 3-B. 타이포그래피

- **헤드라인·숫자**: Noto Serif KR 900 (H1 `clamp(30px, 3.05vw, 42px)` · 섹션 23~32px · 주간 리포트 제목 24~35px · 정류장 이름 21px · 요약 숫자 20px).
- **본문·UI**: Pretendard Variable → Pretendard → Noto Sans KR → Apple SD Gothic Neo 폴백. 본문 16px / 1.62, 메타 11.5~13px.
- **모노**: 시각·거리·순위 변동 배지·`code` — `ui-monospace` 스택.
- `word-break: keep-all` + `overflow-wrap: anywhere`로 한국어 단어가 줄바꿈 중간에서 끊기지 않게 하고, 긴 URL·코드는 필요할 때만 줄바꿈합니다. 제목에는 `text-wrap: balance`를 적용했습니다.

### 3-C. 레이아웃·카드 위계

1. **상단 바** — 반투명 종이 바 + 티얼 브랜드 마크 + 에디션 필(`GenRank 2026-12-27 에디션`).
2. **히어로 2단** — 왼쪽: 키커 → H1 2줄 → 구체적 상황 리드 → 주 CTA **“내 주말 코스 바로 검증하기”** → 보조 CTA(주간 검증 리포트) → 메타 칩. 오른쪽: **내 코스 보관함 + 주간 순위 변동 알림** 카드(상단 4px 잉크 바).
3. **주간 AI 추천 검증 리포트** — 티얼 상단 바 카드, 큰 세리프 제목, 시맨틱 상단 보더가 있는 4개 통계 타일(레드 3 · 그린 1), 계산 근거·원문 링크·`<details>` 전수 표.
4. **컨트롤 도크 “내 주말 조건”** — 권역 카드 칩(활성 = 티얼) + 일정·인원·예산·기준 세그먼트 칩(활성 = 잉크). 데스크톱에서는 한 줄, 모바일에서는 2열 카드.
5. **스티키 요약 바** — 5칸 그리드(총 이동·교통비·1인 예상 지출·예산·영업 조건). `planner-body` 안에서만 고정되어 지도·발견 카드 뒤 섹션을 가리지 않습니다. 980px 이하에서는 고정 대신 하단 모바일 바로 전환.
6. **타임라인 + 동선 지도** — 좌: 정류장 카드(흰 카드 + 종류 태그 + 플래그 배지 + 교체 버튼), 우: SVG 동선 지도(잉크 핀·티얼 대중교통·레드 택시·권역 반경 링·2열 범례)와 발견 카드(종류 배지 + 결론 강조 바 + 원문 링크).
7. **방법론 · FAQ · 다크 푸터**.

### 3-D. SVG 동선 지도·배지 디테일

- 지도: 50px 격자 + 권역 중심 기준 반경 링 2개(82/138), 정류장 핀은 잉크 원 + 흰 숫자(충돌 정류장은 레드), 중심은 티얼 점, 권역 밖 후보는 가장자리 칩. 도보 = 실선 잉크, 대중교통 = 점선 티얼, 택시 = 파선 레드.
- 배지: 영업 OK·상시 개방(그린), 피크타임(앰버), 충돌(레드), 권역 밖(티얼 소프트). 정류장 종류 태그는 카페(티얼)·맛집(앰버)·명소(그린)·숙소(블루)로 구분합니다.
- 발견 카드: `비교` · `충돌` · `권역 밖` · `숙소` · `주간 변동` 종류 배지를 제목 위에 붙이고, 결론 줄(`find-line`)을 왼쪽 보더가 있는 강조 바로 표시합니다.

### 3-E. 모바일·접근성

- 브레이크포인트: `@media (max-width: 980px)`(2단→1단, 하단 고정 요약 바) · `@media (max-width: 768px)`(통계 2열, 터치 타깃 44px, 범례 1열) · `@media (max-width: 640px)`(컨트롤 세로 배치, 타임라인 레일 축소) · `@media (max-width: 480px)`(통계 1열, CTA 세로 배치).
- **가로 스크롤 0px**: 1440 / 768 / 480 / 375px 모두 `scrollWidth == viewport` (전수 표 펼침·교체 패널·오류 배너 포함).
- **터치 타깃 44px 이상**: 375 / 480 / 768px에서 버튼·칩·요약·주요 링크 실측 미달 0건.
- 키보드 `:focus-visible` 골드 링, `aria-live` 요약·배너, `aria-pressed` 칩, `aria-expanded` 교체 버튼, `prefers-reduced-motion` 시 전환 최소화.

### 3-F. v9.3 스크린샷

| 화면 | 스크린샷 |
| --- | --- |
| 태블릿 첫 화면 (768×1024) | ![v9.3 태블릿](docs/screenshots/v93-tablet.png) |
| 발견 카드 — 종류 배지·결론 강조 바·GenRank 원문 링크 | ![v9.3 발견 카드](docs/screenshots/v93-findings.png) |
| 정류장 교체 패널 — 후보 검색·순위 변동·도착 OK·예산 증감 | ![v9.3 교체 패널](docs/screenshots/v93-swap.png) |
| 영업조건 충돌 — 강릉 점심 하남돼지집 “16:00 오픈 전 도착 · 210분 대기”, 충돌 1 | ![v9.3 충돌](docs/screenshots/v93-conflict.png) |
| 보관함 1개 저장 상태 + 주간 순위 변동 알림 | ![v9.3 저장](docs/screenshots/v93-saved.png) |
| API 오류 상태 (`?sim=error`) — 원인·다시 시도·캐시 스냅샷 폴백 | ![v9.3 API 오류](docs/screenshots/v93-error.png) |

**모바일 375px — 주간 리포트 · 타임라인 · 동선 지도 · 전수 표 · 교체 패널 · 보관함**

![v9.3 모바일 주간 리포트](docs/screenshots/v93-mobile-report.png)
![v9.3 모바일 타임라인](docs/screenshots/v93-mobile-timeline.png)
![v9.3 모바일 동선 지도](docs/screenshots/v93-mobile-map.png)
![v9.3 모바일 전수 계산표](docs/screenshots/v93-mobile-table.png)
![v9.3 모바일 교체 패널](docs/screenshots/v93-mobile-swap.png)
![v9.3 모바일 보관함](docs/screenshots/v93-mobile-saved.png)

**OG 이미지 38종 (새 팔레트) — 기본 1200×630 · 권역별 · 분야별**

![v9.3 OG 기본](docs/screenshots/v93-og-image.png)
![v9.3 OG 권역](docs/screenshots/v93-og-area-seongsu.png)
![v9.3 OG 분야](docs/screenshots/v93-og-cat-places-cafes.png)

---

## 4. 데이터 — 출처: GenRank.com

- **순위·점수·지난주 순위**: **출처: GenRank.com** — GenRank.com API v2 (한국어 지수, **2026-12-27 에디션 · 방법론 v7.3**, 이전 에디션 2026-12-20). 서버 주간 작업이 API v2를 실제로 호출해 순위·점수·지난주 순위를 그대로 저장했고 보정하지 않았습니다.
- **좌표·주소·일부 영업시간**: **OpenStreetMap contributors (ODbL)** — 2026-12-30 조회, 일부는 공개 안내(공식 홈페이지·관광공사·공개 지도)로 확인. 영업시간은 확인된 곳 우선, 나머지는 브랜드 표준값(화면에 출처 구분).
- **예상 지출·이동 시간**: 공개 메뉴·요금 기준 **추정치**이며 GenRank.com 공식 지표가 아닙니다 (산식은 화면·[5절](#5-산식-화면에-그대로-공개)에 공개).
- **결과 옆 GenRank.com 원문 링크**: 타임라인 정류장마다 `{브랜드} GenRank 원문 보기`(브랜드 `e/…`)와 `{분야} 순위 원문`(분야 `c/…`), 교체 후보·발견 카드·주간 리포트에도 원문 링크가 붙고, **JS를 끈 정적 HTML에도 그대로 들어 있습니다**.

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

- 이전 에디션(2026-12-20 · 26개 분야) 스냅샷은 정적 분야/브랜드 페이지(`c/*`, `e/*`)의 나머지 17개 분야에 그대로 쓰고, 9개 주말 코스 분야는 최신 2026-12-27 에디션으로 덮어썼습니다.

---

## 5. 산식 (화면에 그대로 공개)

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

## 6. 검증 결과 (2027-01-02 · v9.3 · Playwright 헤드리스 Chromium)

| 검사 | 결과 |
| --- | --- |
| 무결성 검사 `verify_v9.py` — 데이터·정적 산출물·SEO·키 유출 | **63 PASS / ALL PASS** |
| API 호출 단위 테스트 `test_fetch_api.py` | **9 tests OK** |
| 브라우저 E2E `test_v9_e2e.py` (1280 · 375) | **122 PASS / ALL PASS** |
| 실제 렌더링 스크린샷·시각·접근성 검사 `shoot_v93.py` | **15 PASS / ALL PASS** |

**v9.3 디자인·반응형 실측**

- 가로 스크롤 0px: 1440 · 768 · 480 · 375px 모두 `scrollWidth == viewport` (전수 계산표 펼침·교체 패널·오류 배너 상태 포함).
- 터치 타깃 44px 이상: 375 · 480 · 768px에서 버튼·칩·필터·`summary`·주요 링크 실측 미달 **0건**.
- 콘솔 오류 **0건** (데스크톱·모바일·오류 상태·교체·저장 포함) · 이미지 깨짐 0 · 웹폰트 `loaded`(Noto Serif KR + Pretendard).
- 첫 화면 배치(1280×900): 주간 리포트 `y=460`(< 520) · 보관함 `y=93`(< 900) · 주 CTA “내 주말 코스 바로 검증하기”. 모바일 375×812 첫 화면 안에 보관함 카드(`y=569`)가 들어옵니다.
- 스크린샷 19장: `docs/screenshots/v93-*.png` (데스크톱·태블릿·모바일·리포트·타임라인·발견·교체·충돌·저장·오류·모바일 6종·OG 3종).

**기능 회귀 없음 (v9.2 강점 유지)**

- **주간 리포트 재계산 일치**: 무결성 검사가 주간 리포트의 모든 수치를 `course_core`로 다시 계산해 비교 — 불일치 0. E2E 수치 7/7(`10개 중 4개` · `73.7km · 70,300원` · `2건 · 420분 대기` · `328.4 → 148.2km` · `24.6km` · `하남돼지집 성수 7위` · `−55%`), 원문 링크 6개, 전수 표 10행.
- **보관함·주간 변동 알림·재점검 `.ics`**: 저장/유지/열기/삭제, `64곳(70%)`·`2027-01-03`, `genrank-recheck-2027-01-03.ics`(VEVENT 1 · `DTSTART;TZID=Asia/Seoul:20270103T090000` · `RRULE:FREQ=WEEKLY;COUNT=8` · VALARM · 출처 표기).
- **정적(JS 끔) 인라인 링크**: 타임라인 정류장 5곳 모두 브랜드·분야 원문 링크, 발견 카드 4개 모두 원문 링크 — 정적 index 전체 브랜드 23개 · 분야 23개.
- **458개 페이지 SEO·OG 38종**: 페이지별 고유 `<title>`·`<meta description>` 458/458, `og:title`=`title`·`og:description`=`description`·`twitter:image`=`og:image`·`canonical`=실제 URL, OG 이미지 38종 실존.
- **인터랙션**: 권역 변경(연남 → 서울식물원 권역 밖 8.0km), 기준 변경(동선 최단 1.6km·26분 / 가성비 1인 31,500원), 1박 2일(8정류장·숙소), 정류장 교체(어니언 → 1인 42,000원), 충돌 후보(강릉 하남돼지집 → 충돌 1·has-hard), `.ics` 5 VEVENT, 공유 URL `?c=…` 재현, 30조합 전수 정상.
- **오류·지연·빈 결과**: `?sim=slow`(1.5초 지연 안내) · `?sim=error`(원인 + 다시 시도 + 캐시 스냅샷 폴백) · `?sim=empty`(다시 불러오기·조건 초기화) · 후보 검색 0건 빈 상태 · 실제 네트워크 차단 후 재시도 성공.
- **키 유출 0**: 저장소 전체 텍스트 파일에서 `grk_…` 문자열 0건 (무결성 검사).

---

## 7. 기술 상세 (개발자·운영)

### 7-A. 데이터 갱신 구조 — 서버 주간 작업

- **순위 데이터**는 서버(GitHub Actions 주간 작업, 매주 월·화 07:30 KST)가 **GenRank.com API v2**(한국어)를 실제로 호출해 새 주 측정이 완료된 에디션을 확인하고, 새 에디션일 때만 9개 분야 순위를 다시 읽어 `data/genrank_v9_rankings.json`에 저장합니다. 호출 결과(확인 시각·에디션·요청 수·재시도·느린 요청·남은 쿼터)는 `data/genrank_api_status.json`에 남습니다.
- **API 키는 저장소 Secrets에만** 두고 페이지·브라우저·저장소 파일 어디에도 넣지 않습니다. (저장소 전체 `grk_…` 문자열 0건을 `verify_v9.py`가 검사합니다.)
- **호출 코드**: `scripts/fetch_genrank_api.py` (실제 HTTP 호출·재시도·빈 응답 거부·상태 기록). 요청 타임아웃 20초, 요청 간 2.2초 간격, 1.5초 초과 요청은 `slow_requests`에 기록, 429/5xx는 `Retry-After`(없으면 지수 백오프) 후 최대 4회 재시도, 401/403/404는 즉시 실패, ETag 304는 캐시 사용, 빈 응답(`rankings=[]`·`total=0`·필드 누락)은 기존 스냅샷을 덮어쓰지 않고 거부합니다.
- **자동 갱신 실행**: `docs/refresh-genrank.workflow.yml`(GitHub Actions 워크플로 내용 · cron `매주 월·화 07:30 KST` + `workflow_dispatch`) · `scripts/weekly_refresh.sh`(같은 절차를 로컬·예약 실행). 흐름: 데이터 호출 → `build_course_data.py` → `build_v9.py` → `verify_v9.py` → 변경 시 커밋·`main` 푸시 → GitHub Pages 자동 배포.
  - 저장소의 연결 토큰에 `workflows` 쓰기 권한이 없어 `.github/workflows/` 대신 `docs/refresh-genrank.workflow.yml`로 보관합니다. 활성화: 저장소 **Settings → Secrets and variables → Actions**에 GenRank.com API 키를 `GENRANK_API_KEY` 이름으로 등록 → **Settings → Actions → General → Workflow permissions: Read and write** → `.github/workflows/refresh-genrank.yml`에 해당 파일 내용을 커밋 → **Actions → Run workflow**.
- **화면(app.js)의 폴백**: GenRank.com API v2는 CORS 헤더가 없어 브라우저에서 직접 호출할 수 없습니다. 화면의 “API 새로고침”은 실제 엔드포인트 호출을 시도해 보고(차단되면 그 사실을 안내) 서버 주간 작업이 갱신한 같은 출처 스냅샷(`data/genrank_api_status.json`·`data/genrank_v9_rankings.json`)을 `cache: 'no-store'`로 다시 읽어 새 에디션 여부를 확인합니다. 새 에디션이 배포돼 있으면 “새 에디션 배포됨 — 페이지 새로 고침” 안내를 띄웁니다.

### 7-B. 오류·지연·빈 결과 안내 — 구현 위치

| 상태 | 화면 마크업 (`index.html`) | 코드 (`app.js`) | 스타일 (`styles.css`) | 재현·검증 | 스크린샷 |
| --- | --- | --- | --- | --- | --- |
| 정상(스냅샷 최신) | `#api-bar` › `#api-notices` › `#api-info-banner.banner.banner-info[role=status]` | `apiRefresh()` → `checkDeployedSnapshot()` → `setBanner(els.info, …)` | `.banner-info` | 기본 로드 · `?sim=ok` | `docs/screenshots/v93-error.png`(오류 상태) |
| 느린 응답 (1.5초+) | `#slow-loading-banner.banner.banner-slow[role=status][hidden]` | `apiRefresh()`의 `slowTimer` → “응답이 느립니다 — 캐시 스냅샷 먼저 표시”, 완료 후 “N초 걸렸습니다” | `.banner-slow` · `--amber-soft` | `?sim=slow` · `simulatedSnapshotCheck()` | `v91-desktop-slow.png` |
| API 오류 | `#error-banner.banner.banner-error[role=alert][hidden]` (원인 + `button[data-act=api_refresh]` “다시 시도” + 캐시 스냅샷 폴백) | `apiRefresh()` rejection → `apiErrorText(err)`(`timeout`·`empty`·`http`·`cors`·`network`) → `setBanner(els.error, …)` | `.banner-error` · `--red-soft` | `?sim=error` · 실제 네트워크 차단 → 다시 시도 → `#api-info-banner` 복귀 | `docs/screenshots/v93-error.png` |
| 빈 결과 (API 0건) | `#empty-banner.banner.banner-empty[role=status][hidden]` (“다시 불러오기” · “조건 초기화”) | `checkDeployedSnapshot()` → `throw {kind:'empty'}` → `apiRefresh()` 빈 결과 분기 | `.banner-empty` | `?sim=empty` | `v91-desktop-empty.png` |
| 빈 결과 (후보 검색 0곳 / 코스 0곳) | `#empty-state` (교체 패널 `.cand-empty` · 타임라인 `.course-empty`) | `renderSlotCandidates()`의 `if (!rows)` → “검색 결과 0곳” + `clear_filter`·`reset_all` / `render()`의 `!c.stops.length` 분기 | `.cand-empty` · `.course-empty` | 후보 검색 “존재하지않는후보xyz” → 검색 지우기 복귀 | `v91-desktop-swap-links.png` |
| 직접 호출 시도(CORS·401) | `#api-info-banner` 안 “브라우저 직접 호출은 CORS 또는 401 차단 → 서버 주간 갱신 스냅샷 사용” | `tryLiveApiCall()` → 실패 시 `checkDeployedSnapshot()` 폴백 | — | `#api-bar button[data-act=api_refresh]` 클릭 | `v91-desktop-api-bar.png` |
| 네트워크 타임아웃 | 위 오류 배너와 동일 | `fetchWithTimeout()`의 `AbortController` + 8초 타이머 → `{kind:'timeout'}` | `.banner-error` | 단위 테스트 `test_fetch_api.py` | — |

- 모든 배너는 `aria-live="polite"` 컨테이너 `#api-notices` 안에 있고 `hidden` 속성으로 토글됩니다.
- 상태 재현 쿼리: `?sim=slow` · `?sim=error` · `?sim=empty` · `?sim=ok`.
- 검증: `scripts/test_v9_e2e.py` 14·17·18·19·20·21번 단계에서 실제 Chromium으로 확인합니다(콘솔 오류 0 포함).

### 7-C. 로컬 실행·빌드·검증

```bash
cd projects/genrank-trust-checker
python3 -m http.server 8000            # → http://localhost:8000

# ① GenRank.com API v2 호출 — 새 에디션일 때만 갱신 (키는 환경변수로만 전달, 파일·로그에 쓰지 않음)
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_genrank_api.py           # 새 에디션 확인 → 9개 분야 재조회
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_genrank_api.py --force   # 같은 에디션이어도 다시 읽음
GENRANK_API_KEY="<발급 키>" python3 scripts/fetch_genrank_api.py --check   # 새 에디션 여부만 확인
GENRANK_API_KEY="<발급 키>" bash scripts/weekly_refresh.sh                 # 호출 → 재빌드 → 검증 → 변경 시 커밋·푸시

# ② 코스 데이터 재생성 (지점 + 순위 → data/course_data.json · .js)
python3 scripts/build_course_data.py

# ③ 정적 HTML 전체 재생성 (index · course×5 · c×32 · e×419 · insights · sitemap 458 URL · OG 38종 · weekly_report.json)
python3 scripts/build_v9.py

# ④ 무결성 검사 · API 단위 테스트 · 브라우저 E2E · 스크린샷
python3 scripts/verify_v9.py
python3 scripts/test_fetch_api.py
python3 scripts/test_v9_e2e.py          # Playwright Chromium 필요
python3 scripts/shoot_v93.py            # docs/screenshots/v93-*.png + 시각·터치·스크롤 검사
```

- **파일**: `scripts/course_core.py`(이동·영업조건·코스 산식, `app.js`와 1:1) · `scripts/build_course_data.py`(91개 지점 + GenRank 순위 연결) · `scripts/build_v9.py`(정적 프리렌더 + 주간 리포트 + OG 이미지) · `scripts/fetch_genrank_api.py`(API v2 호출·재시도·빈 응답 거부·상태 기록) · `scripts/weekly_refresh.sh` · `docs/refresh-genrank.workflow.yml` · `scripts/verify_v9.py` · `scripts/test_fetch_api.py` · `scripts/test_v9_e2e.py` · `scripts/shoot_v93.py`.
- **공개 데이터**: `data/course_data.json`(.js) · `data/genrank_v9_rankings.json`(순위만) · `data/genrank_api_status.json`(호출 기록) · `data/weekly_report.json`(빌드마다 재계산) · `data/genrank_snapshot.json`(이전 에디션 26개 분야). **API 키는 어디에도 저장하지 않습니다** (`.gitignore`가 `.env*`·`*.key`·`.cache/` 제외).

### 7-D. 정적 프리렌더링·SEO (458개 페이지)

- `index.html` — JS 없이도 기본 코스(서울 성수·서울숲 · 당일치기 · 2인 · AI 최다 추천)의 타임라인·요약 바·SVG 동선 지도·발견 카드(GenRank `e/`·`c/` 원문 링크 포함)·주간 검증 리포트·보관함/주간 변동 알림·FAQ가 그대로 보입니다. `WebApplication` + `FAQPage` + `BreadcrumbList` JSON-LD, OpenGraph/Twitter, canonical, 1200×630 `og-image.png`.
- `course/{area}/` ×5 — 권역별 정적 코스 페이지(타임라인·지도·발견·플래너로 여는 `?c=` 링크). `og:image` = `og/area-{id}.png`.
- `c/{key}/` ×32 — GenRank 분야별 AI 추천 순위 페이지(상위 20개 브랜드·점수·지난주 대비·주말 코스 등장 권역). `og:image` = `og/cat-{key}.png`.
- `e/{slug}/` ×419 — 브랜드/장소 페이지(GenRank 분야별 순위 + 주말 코스 실제 지점·주소·영업시간·가격 + 플래너 링크). 기존 `e/` 305개 URL 유지 + v9 신규 후보 추가.
- `insights/` — 데이터·산식·한계 문서. `sitemap.xml` 458 URL · `robots.txt` · `og-image.png` · `og/` 37장(합계 38종).
- **페이지별 고유 태그(458/458)** — `<title>` 458종 · `<meta name="description">` 458종 모두 달라 중복 0, `og:title`=`<title>` · `og:description`=`description` · `og:image`=`twitter:image` · `og:url`=`canonical`=실제 배포 URL.
- 모든 페이지 푸터에 **`출처: GenRank.com`** 과 좌표 출처(OpenStreetMap, ODbL)를 표기합니다.

---

## 8. 이전 버전 스크린샷 보관

<details>
<summary>v9.2 — 주간 검증 리포트 · 보관함/주간 변동 알림 · 첫 반응형 (2027-01-01)</summary>

![v9.2 데스크톱 첫 화면](docs/screenshots/v92-desktop.png)
![v9.2 모바일 첫 화면](docs/screenshots/v92-mobile.png)
![v9.2 주간 검증 리포트](docs/screenshots/v92-discovery.png)
![v9.2 발견 카드](docs/screenshots/v92-findings.png)
![v9.2 보관함·주간 변동 알림](docs/screenshots/v92-saved-alert.png)
![v9.2 API 오류 상태](docs/screenshots/v92-error-state.png)
![v9.2 모바일 주간 리포트](docs/screenshots/v92-mobile-report.png)
![v9.2 모바일 보관함](docs/screenshots/v92-mobile-saved.png)
![v9.2 OG 기본](docs/screenshots/v92-og-image.png)
![v9.2 OG 권역](docs/screenshots/v92-og-area-seongsu.png)
![v9.2 OG 분야](docs/screenshots/v92-og-cat-places-cafes.png)

</details>

<details>
<summary>v9.1 — API v2 연동·오류/지연/빈 결과 안내·원문 링크 (2026-12-31)</summary>

![v9.1 API 상태 바](docs/screenshots/v91-desktop-api-bar.png)
![v9.1 느린 응답](docs/screenshots/v91-desktop-slow.png)
![v9.1 API 오류](docs/screenshots/v91-desktop-error.png)
![v9.1 빈 결과](docs/screenshots/v91-desktop-empty.png)
![v9.1 교체 후보 원문 링크](docs/screenshots/v91-desktop-swap-links.png)
![v9.1 모바일 API 상태 바](docs/screenshots/v91-mobile-api-bar.png)
![v9.1 모바일 오류 배너](docs/screenshots/v91-mobile-error.png)

</details>

<details>
<summary>v9 본문 — 데스크톱·모바일 (2026-12-30)</summary>

![v9 데스크톱 첫 화면](docs/screenshots/v9-home.png)
![v9 데스크톱 전체](docs/screenshots/v9-desktop-full.png)
![v9 교체 패널](docs/screenshots/v9-swap-panel.png)
![v9 영업조건 충돌](docs/screenshots/v9-conflict.png)
![v9 1박2일 해운대](docs/screenshots/v9-2day-haeundae.png)
![v9 1박2일 해운대 전체](docs/screenshots/v9-2day-haeundae-full.png)
![v9 발견 카드](docs/screenshots/v9-findings-yeonnam.png)
![v9 권역 페이지](docs/screenshots/v9-area-page.png)
![v9 분야 페이지](docs/screenshots/v9-category-page.png)
![v9 모바일 첫 화면](docs/screenshots/v9-mobile-home.png)
![v9 모바일 타임라인](docs/screenshots/v9-mobile-timeline.png)
![v9 모바일 지도](docs/screenshots/v9-mobile-map.png)
![v9 모바일 발견](docs/screenshots/v9-mobile-findings.png)
![v9 모바일 교체](docs/screenshots/v9-mobile-swap.png)
![v9 OG 이미지](docs/screenshots/v9-og-image.png)

</details>

---

## 9. 버전 이력

- **v9.3 (2027-01-02)** — 편집 매거진 × 트래블 플래너 디자인 업그레이드: ① 새 컬러 시스템(오프화이트 페이퍼 + 딥 네이비 잉크 + 티얼 포인트 1종 + 충돌/절약/주의 시맨틱 분리) ② Noto Serif KR + Pretendard 타이포 스케일·`keep-all` ③ 첫 화면 재구성(헤드라인 2줄 · 주 CTA “내 주말 코스 바로 검증하기” · 보관함 카드 · 첫 화면 안 주간 리포트 수치) ④ 카드 위계·여백·섀도 3단계, 컨트롤 도크 “내 주말 조건”, 플래너 영역에서만 고정되는 스티키 요약 바 ⑤ 타임라인 카드·레일·종류 태그·플래그 배지, SVG 지도(잉크 핀·티얼 대중교통·레드 택시·권역 반경 링·2열 범례), 발견 카드 종류 배지·결론 강조 바 ⑥ 375/480/768px 반응형·터치 타깃 44px·가로 스크롤 0·`prefers-reduced-motion` ⑦ 458개 하위 페이지 템플릿 일관 적용 + OG 38종 새 팔레트 ⑧ README 상단을 서비스 소개·스크린샷 중심으로 개편하고 기술 상세를 하단으로 이동.
- **v9.2 (2027-01-01)** — 주말 코스 틀 유지 + 심사평 잔여 감점 집중 보완: ① 히어로 안 **내 코스 보관함 & 주간 순위 변동 알림**(91곳 중 64곳 변동 · 다음 에디션 2027-01-03 재점검 `.ics`) ② **주간 AI 추천 검증 리포트** — 5권역×2일정 10개 코스 65정류장 전수 계산을 `data/weekly_report.json`으로 저장하고 첫 화면에 수치·근거·원문 링크·전수 표로 표시 ③ JS 없는 정적 HTML 타임라인·발견 카드에 GenRank `e/`·`c/` 원문 링크 ④ 458개 페이지 고유 title·description·og:image·canonical + OG 이미지 38종 ⑤ `@media 768px`·`@media 480px` 반응형 + 스크린샷 `docs/screenshots/v92-*.png` 12장 ⑥ 오류·지연·빈 결과 안내 구현 위치 정리.
- **v9.1 (2026-12-31)** — GenRank.com API v2 실제 호출·주간 자동 갱신·호출 기록, 화면 API 상태 바와 느린 응답(1.5초+)·오류(다시 시도)·빈 결과(다시 불러오기·조건 초기화) 안내, 정류장·교체 후보·발견 카드 인라인 `GenRank 원문 보기` 링크, 후보 검색·빈 상태.
- **v9 (2026-12-30)** — ‘광고·협찬·신뢰도 점검’ 프레임을 접고 **AI 주말 코스 동선·예산·영업조건 검증 플래너**로 전면 개편. 5개 권역 91개 실제 지점, GenRank 2026-12-27 에디션 9개 분야, 타임라인·SVG 동선 지도·이동/지출/영업조건 산식·정류장 교체·`.ics`·공유 URL·보관함·주간 변동. 정적 페이지 전면 재생성(`course/*` 신설, `c/*` `e/*` 새 브랜드로 정리).
- v8 (2026-12-29) — AI 현장 판독 북마클릿 + AI 질문 세탁기. v7 — AI 광고세 연말정산 영수증. v6 — 30초 자가진단·주간 챌린지·면역 프로필. v5 — 퀴즈형 팩트체크 게임. v4 — 3단계 팩트체크·.ics. v3 — 횡단 인사이트. v2 — 정적 프리렌더링·26개 분야 페이지. v1 — 신뢰도 검증기.

---

## 10. 팀·라이선스

- 팀 **꽃한소담** · GenRank.com 개발 공모전 2027 · 개발 트랙 (참가 번호 0678)
- 코드: MIT (`LICENSE`) · 좌표·주소: © OpenStreetMap contributors (ODbL) · 순위·점수: **출처: GenRank.com**
