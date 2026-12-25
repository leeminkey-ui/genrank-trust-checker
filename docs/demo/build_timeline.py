#!/usr/bin/env python3
"""시연 영상 타임라인 계산기.

- 장면별 나레이션(mp3) 길이를 ffprobe로 읽어 장면 길이를 정하고,
- 화면 녹화(record_demo.py)가 쓸 session 타임라인(timeline.json)과
- 자막 파일(captions.ass)을 만든다.

실행:  python3 build_timeline.py
"""
import json
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIO = os.path.join(HERE, "audio")

# 자막 강조(주홍) 대상 표현
ACCENT = ["73점", "노란불", "100점", "40점", "38점", "43%", "0%", "genrank.com",
          "3,379개", "인용 4위", "6곳 모두", "3주 연속 1위", "0계단", "출처: GenRank.com"]

SCENES = [
    {
        "id": "S0", "kind": "card", "audio": "s0_intro.mp3", "lead": 0.8, "tail": 1.2,
        "events": [
            (0.00, 3.09, "AI 여섯 곳이 1위로 추천한 그 브랜드,"),
            (3.41, 5.25, "근거는 어디서 왔을까요?"),
            (5.84, 8.99, "GenRank.com 데이터로 추천의 근거를 역추적하는"),
            (9.36, 11.48, "신뢰도 검증기입니다."),
        ],
    },
    {
        "id": "S1", "kind": "video", "audio": "s1_search.mp3", "lead": 0.8, "tail": 0.5,
        "events": [
            (0.00, 3.14, "지금 보시는 화면은 실제로 배포된 사이트입니다."),
            (3.36, 6.66, "검색창에 ChatGPT를 입력하면,"),
            (6.88, 12.22, "AI 6곳의 답변에서 1위로 꼽힌 ChatGPT가 바로 검색됩니다."),
            (12.82, 14.42, "눌러서 리포트를 열어 보죠."),
        ],
    },
    {
        "id": "S2", "kind": "video", "audio": "s2_report.mp3", "lead": 0.8, "tail": 0.5,
        "events": [
            (0.00, 2.51, "신뢰점수는 73점, 노란불입니다."),
            (2.77, 5.67, "AI 6곳 합의도는 100점 만점인데,"),
            (5.95, 9.56, "출처 품질은 40점, 출처 다양성은 38점이죠."),
            (10.34, 13.20, "만장일치 추천인데도 왜 노란불일까요?"),
            (13.73, 18.74, "요약을 보면 인용의 43%가 네이버 블로그이고,"),
            (18.96, 19.87, "공신력 있는 출처는 0%입니다."),
        ],
    },
    {
        "id": "S3", "kind": "video", "audio": "s3_consensus.mp3", "lead": 0.8, "tail": 0.5,
        "events": [
            (0.30, 2.74, "AI 6곳 합의 탭을 열면,"),
            (2.95, 5.48, "챗GPT부터 네이버 AI 브리핑,"),
            (5.75, 8.43, "클로드, 제미나이, 구글 AI 개요,"),
            (8.81, 13.59, "네이버 AI탭까지 여섯 곳 모두 이 브랜드를 1위로 꼽았습니다."),
            (14.07, 16.87, "히트맵에서도 6곳 모두 1위입니다."),
        ],
    },
    {
        "id": "S4", "kind": "video", "audio": "s4_sources.mp3", "lead": 0.8, "tail": 0.5,
        "events": [
            (0.00, 1.55, "출처 추적 탭이 이 앱의 핵심입니다."),
            (1.74, 7.02, "인용 1위는 네이버 블로그, 2위 유튜브, 3위 chatsmith.io,"),
            (7.24, 13.30, "그리고 4위가 바로 genrank.com입니다."),
            (13.30, 19.90, "GenRank.com의 순위 페이지가 실제로 인용되고 있네요."),
            (20.23, 23.79, "전체 지수에서도 genrank.com은 3,379개 답변으로 인용 4위입니다."),
        ],
    },
    {
        "id": "S5", "kind": "video", "audio": "s5_answers.mp3", "lead": 0.8, "tail": 0.5,
        "events": [
            (0.00, 6.29, "실제 질문·답변 탭에서는 매주 같은 질문에 대한 AI 6곳의 실제 답변을 봅니다."),
            (7.22, 9.89, "가장 좋은 AI 이미지 생성 도구는?"),
            (10.18, 12.75, "이라는 질문에, 클로드와 제미나이는"),
            (13.05, 16.00, "ChatGPT를 1위로 꼽았지만,"),
            (16.00, 18.63, "구글 AI 개요는 다른 브랜드를 1위로 꼽았습니다."),
        ],
    },
    {
        "id": "S6", "kind": "video", "audio": "s6_stability.mp3", "lead": 0.8, "tail": 0.5,
        "events": [
            (0.23, 1.65, "4주 안정성 탭에서"),
            (1.92, 4.43, "ChatGPT는 최근 3주 연속 1위,"),
            (4.72, 6.59, "평균 순위 변동 0계단으로 100점입니다."),
            (6.89, 13.37, "첫 주는 방법론 버전이 바뀌어 비교에서 제외했다고 그대로 표시합니다."),
        ],
    },
    {
        "id": "S7", "kind": "video", "audio": "s7_how.mp3", "lead": 1.2, "tail": 0.9,
        "events": [
            (0.00, 3.32, "점수 공식과 한계는 앱 안에 모두 공개했습니다."),
            (3.81, 9.21, "데이터는 GenRank.com API v2에서 가져왔고,"),
            (9.40, 11.83, "모든 화면에 출처: GenRank.com을 표기했습니다."),
            (12.55, 15.35, "설치도 로그인도 없이 바로 써 볼 수 있습니다."),
        ],
    },
    {
        "id": "S8", "kind": "card", "audio": "s8_outro.mp3", "lead": 0.6, "tail": 1.5,
        "events": [
            (0.00, 3.19, "GenRank.com 개발 공모전 2027,"),
            (3.77, 8.01, "팀 꽃한소담의 AI 추천 신뢰도 검증기였습니다."),
            (8.65, 10.56, "아래 링크에서 바로 써 보세요."),
        ],
    },
]


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def ass_time(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def mark(text):
    """주홍 강조 태그 삽입."""
    # 가장 긴 표현부터 매칭
    tokens = sorted(ACCENT, key=len, reverse=True)
    out, i = [], 0
    while i < len(text):
        hit = None
        for tok in tokens:
            if text.startswith(tok, i):
                hit = tok
                break
        if hit:
            out.append("{\\c&H2B47C8&}" + hit + "{\\c&HFFFFFF&}")
            i += len(hit)
        else:
            ch = text[i]
            if ch in "{}":
                ch = ""
            if ch == "\\":
                ch = "\\\\"
            out.append(ch)
            i += 1
    return "".join(out)


def main():
    t = 0.0
    scenes_out = []
    dialogs = []
    for sc in SCENES:
        narr = duration(os.path.join(AUDIO, sc["audio"]))
        dur = sc["lead"] + narr + sc["tail"]
        start = round(t, 2)
        for (a, b, text) in sc["events"]:
            if sc["id"] == "S8":
                continue  # 아웃트로 카드는 카드 문구만으로 충분하고 자막이 링크를 가려 생략
            style = "CapCard" if sc["kind"] == "card" else "Cap"
            dialogs.append((start + sc["lead"] + a, start + sc["lead"] + min(b, narr), style, mark(text)))
        scenes_out.append({
            "id": sc["id"], "kind": sc["kind"], "start": start, "dur": round(dur, 2),
            "audio": sc["audio"], "narr": round(narr, 2), "lead": sc["lead"], "tail": sc["tail"],
        })
        t += dur
    total = round(t, 2)

    S = {s["id"]: s["start"] for s in scenes_out}
    session = {sid: round(S[sid] - S["S1"], 2) for sid in ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]}
    session["end"] = round(S["S8"] - S["S1"], 2)

    timeline = {"total": total, "scenes": scenes_out, "session": session}
    with open(os.path.join(HERE, "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)

    # ── ASS 자막 ──────────────────────────────────────────
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 0
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans CJK KR,31,&H00FFFFFF,&H00FFFFFF,&H9E20160F,&H00000000,0,0,0,0,100,100,0.2,0,4,14,0,2,140,140,42,1
Style: CapCard,Noto Sans CJK KR,29,&H00FFFFFF,&H00FFFFFF,&H9E20160F,&H00000000,0,0,0,0,100,100,0.2,0,4,14,0,2,160,160,128,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for (a, b, style, text) in sorted(dialogs, key=lambda d: d[0]):
        lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},{style},,0,0,0,,{{\\fad(120,120)}}{text}")
    with open(os.path.join(HERE, "captions.ass"), "w", encoding="utf-8") as f:
        f.write(head + "\n".join(lines) + "\n")

    print(json.dumps({"total": total, "scenes": [(s["id"], s["start"], s["dur"]) for s in scenes_out],
                      "session": session}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
