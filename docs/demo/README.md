# 🎬 시연 영상 제작 폴더 (`docs/demo/`)

공모전 제출용 시연 영상 `docs/demo.mp4` (1920×1080 · 25fps · H.264/AAC · 2분 38초)와 그 제작 소스입니다.
**모든 화면은 실제 배포 사이트**(`https://leeminkey-ui.github.io/genrank-trust-checker/`)를 헤드리스 Chromium(Playwright)으로 조작하며 녹화한 것입니다.

## 구성

| 파일 | 역할 |
| --- | --- |
| `build_timeline.py` | 장면별 나레이션 길이(ffprobe)로 장면 길이를 계산 → `timeline.json`, `captions.ass` 생성 |
| `make_cards.py` | 인트로/아웃트로 카드(`cards/`), 왼쪽 '시연 순서' 레일(`overlays/rail1~6.png`) 생성 (PIL) |
| `record_demo.py` | 실제 배포 사이트를 시간 축에 맞춰 조작·녹화 → `recording/raw.webm`, `recording/record_log.json` |
| `build_video.py` | ffmpeg로 카드 + 녹화 + 레일 + 자막 + 나레이션 + 배경음악 합성 → `../demo.mp4` |
| `audio/` | 나레이션 `s0~s8.mp3` (한국어 TTS, ko-kr-podcaster-4), 배경음악 `bgm.mp3` (AI 생성 인스트루멘털) |
| `timeline.json` | 장면 시작·길이(초), 세션(녹화) 기준 상대 시각 |
| `captions.ass` | 한글 자막(주홍 강조 포함) |
| `thumbnail.png` | YouTube 썸네일(1280×720, 인트로 카드 축소판) |
| `../demo_720p.mp4` | 전달용 경량본 (1280×720, 약 9MB — 내용 동일) |
| `build/` | 합성 중간물(카드 클립·레일 크롭·`filter_graph.txt`) |
| `../submission-draft.md` | 제출 폼에 붙여넣을 값·YouTube 업로드 안내 |

## 다시 만들 때

```bash
cd projects/genrank-trust-checker/docs/demo

# 0) 의존성 (이 작업 환경 기준)
#    - Python: playwright (+ 헤드리스 Chromium), Pillow
#    - ffmpeg: libx264, libass(subtitles) 포함
#    - Chromium 실행에 필요한 공유 라이브러리는 /workspace/.tmp/sysroot 에 추출해 두었음
export LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu
export TMPDIR=/workspace/.tmp

# 1) 타임라인·자막
python3 build_timeline.py

# 2) 카드·레일 (문구를 바꾸려면 make_cards.py 수정)
python3 make_cards.py

# 3) 실제 사이트 녹화 (약 2분 15초 소요, console 오류 0이어야 정상)
python3 record_demo.py

# 4) 최종 합성 (약 1분 45초)
python3 build_video.py          # -> ../demo.mp4
python3 build_video.py --out ../demo.mp4 --preset medium --crf 18   # 더 느리지만 약간 더 깔끔
```

- 나레이션을 바꾸면 `audio/s*.mp3`를 새로 만들고 `build_timeline.py`의 `events`(자막 타이밍)를 그 발음 구간으로 맞춘 뒤 1→3→4를 다시 실행합니다.
- `record_demo.py`의 `DELTA = build_video.py의 DELTA`(현재 2.16초): 녹화 영상 시각 = 세션 시각 + DELTA. `recording/record_log.json`의 `V0`와 전환 프레임 시각으로 보정한 값입니다.
- Chrome/Chromium의 화면 밖 마우스 포인터는 `record_demo.py`의 `CURSOR_JS`로 주입한 커서 오버레이(클릭 시 주홍 물결)입니다.

## 영상 속 사실 관계 (2026-52주 스냅샷 기준)

- 무대: 실제 배포판 · AI 및 자동화 카테고리 1위 **ChatGPT**
- 신뢰점수 **73점 · 노란불**: AI 합의도 100 / 출처 품질 40 / 출처 다양성 38 / 4주 안정성 100
- 인용 도메인: 1 blog.naver.com(43%) · 2 youtube.com(9%) · 3 chatsmith.io(8%) · **4 genrank.com(30개 답변, 7%)** · 5 kimi.ai(7%)
- 전체 지수: **genrank.com 인용 4위 (3,379개 답변)**
- 대표 질문 "가장 좋은 AI 이미지 생성 도구는?": Claude·Gemini는 ChatGPT를 1위로 언급, 구글 AI 개요는 Midjourney 1위
- 4주 안정성: 12/6·12/13·12/20 모두 1위(3주 연속 1위, 평균 변동 0.0계단), 11/29(v4.3)는 방법론 대형 버전 변경으로 비교 제외
