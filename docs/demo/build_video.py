#!/usr/bin/env python3
"""시연 영상 최종 합성 (ffmpeg).

구성: 인트로 카드 → 실제 화면 녹화(recording/raw.webm) → 아웃트로 카드
오버레이: 왼쪽 '시연 순서' 단계 레일(1~6), 한글 자막(captions.ass)
소리: 장면별 나레이션(audio/s*.mp3) + 잔잔한 배경음악(audio/bgm.mp3)

출력: docs/demo.mp4  (1920x1080, 25fps, H.264 + AAC)

실행:  python3 build_video.py [--out ../demo.mp4]
"""
import argparse
import json
import os
import subprocess
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
FONTS = "/usr/share/fonts/pickle-hwp"

# 녹화 영상 시각 = 세션(wall_rel) + DELTA  (record_log.json·프레임 대조로 보정)
DELTA = 2.16


def run(cmd, **kw):
    print(" ".join(cmd[:6]), "...")
    sys.stdout.flush()
    return subprocess.run(cmd, **kw)


def make_rails():
    """레일 PNG(1920x1080)을 왼쪽 430px 폭만 남기고 자른다."""
    os.makedirs(BUILD, exist_ok=True)
    outs = []
    for i in range(1, 7):
        src = os.path.join(HERE, "overlays", f"rail{i}.png")
        dst = os.path.join(BUILD, f"rail{i}_crop.png")
        im = Image.open(src).convert("RGBA").crop((0, 0, 432, 1080))
        im.save(dst)
        outs.append(dst)
    return outs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "demo.mp4"))
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--crf", default="19")
    ap.add_argument("--no-bgm", action="store_true")
    args = ap.parse_args()

    tl = json.load(open(os.path.join(HERE, "timeline.json"), encoding="utf-8"))
    S = {s["id"]: s for s in tl["scenes"]}
    SESS = tl["session"]["end"]
    total = tl["total"]
    S0, S8 = S["S0"]["dur"], S["S8"]["dur"]
    S8dur = S["S8"]["dur"]

    os.makedirs(BUILD, exist_ok=True)
    # 카드 클립
    for src, dur, dst in [(os.path.join(HERE, "cards", "intro.png"), S0, os.path.join(BUILD, "intro.mp4")),
                          (os.path.join(HERE, "cards", "outro.png"), S8dur, os.path.join(BUILD, "outro.mp4"))]:
        r = run(["ffmpeg", "-y", "-nostdin", "-hide_banner", "-v", "error",
                 "-loop", "1", "-framerate", "25", "-t", f"{dur:.2f}", "-i", src,
                 "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "17", "-r", "25", "-g", "50", dst])
        if r.returncode != 0:
            sys.exit("card clip failed: " + dst)
    rails = make_rails()

    rec = os.path.join(HERE, "recording", "raw.webm")
    rec_dur = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", rec],
        capture_output=True, text=True, check=True).stdout)
    sess_avail = rec_dur - DELTA
    print(f"raw.webm dur={rec_dur:.2f}  delta={DELTA}  session available={sess_avail:.2f} (need {SESS})")

    inputs = [
        "-threads", "1", "-i", os.path.join(BUILD, "intro.mp4"),
        "-ss", f"{DELTA:.3f}", "-t", f"{SESS:.2f}", "-i", rec,
        "-threads", "1", "-i", os.path.join(BUILD, "outro.mp4"),
    ]
    for rp in rails:
        inputs += ["-threads", "1", "-loop", "1", "-framerate", "25", "-t", f"{total:.2f}", "-i", rp]
    for sid in ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]:
        inputs += ["-i", os.path.join(HERE, "audio", S[sid]["audio"])]
    inputs += ["-i", os.path.join(HERE, "audio", "bgm.mp3")]

    fc = []
    fc.append("[0:v]fps=25,format=yuv420p,trim=duration=" + f"{S0:.2f}" + ",setpts=PTS-STARTPTS[v0]")
    fc.append("[1:v]fps=25,format=yuv420p,trim=duration=" + f"{SESS:.2f}" + ",setpts=PTS-STARTPTS,"
              "tpad=stop_mode=clone:stop_duration=0.8,trim=duration=" + f"{SESS:.2f}" + ",setpts=PTS-STARTPTS[v1]")
    fc.append("[2:v]fps=25,format=yuv420p,trim=duration=" + f"{S8dur:.2f}" + ",setpts=PTS-STARTPTS[v2]")
    fc.append("[v0][v1][v2]concat=n=3:v=1:a=0[base]")

    prev = "base"
    for i, sid in enumerate(["S1", "S2", "S3", "S4", "S5", "S6"]):
        a = S[sid]["start"]
        b = S[sid]["start"] + S[sid]["dur"]
        out = f"r{i + 1}"
        fc.append(f"[{prev}][{i + 3}:v]overlay=0:0:enable='between(t,{a:.2f},{b:.2f})'[{out}]")
        prev = out

    sub = f"subtitles=captions.ass:fontsdir={FONTS}"
    fc.append(f"[{prev}]{sub},fade=t=in:st=0:d=0.5:color=0xF6F1E7,"
              f"fade=t=out:st={total - 0.9:.2f}:d=0.9[vout]")

    amix_in = []
    for k, sid in enumerate(["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]):
        st = S[sid]["lead"] + S[sid]["start"]
        ms = int(round(st * 1000))
        fc.append(f"[{9 + k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                  f"adelay={ms}:all=1,volume=1.15[a{k}]")
        amix_in.append(f"[a{k}]")
    if not args.no_bgm:
        fc.append(f"[18:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                  f"atrim=0:{total:.2f},volume=0.10,afade=t=in:st=0:d=1.8,"
                  f"afade=t=out:st={total - 3.2:.2f}:d=3.2[bgm]")
        amix_in.append("[bgm]")
    fc.append("".join(amix_in) + f"amix=inputs={len(amix_in)}:normalize=0:dropout_transition=0,"
              f"alimiter=limit=0.97:level=0,atrim=0:{total:.2f}[aout]")

    filter_complex = ";".join(fc)
    with open(os.path.join(BUILD, "filter_graph.txt"), "w", encoding="utf-8") as f:
        f.write(filter_complex)

    cmd = ["ffmpeg", "-y", "-nostdin", "-hide_banner", "-v", "warning",
           "-filter_complex_threads", "1"] + inputs + [
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", args.preset, "-crf", args.crf,
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", "50", "-r", "25",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", f"{total:.2f}", "-movflags", "+faststart",
        args.out,
    ]
    print("ffmpeg start; total", total, "->", args.out)
    sys.stdout.flush()
    p = subprocess.run(cmd, cwd=HERE)
    print("ffmpeg exit", p.returncode)
    sys.exit(p.returncode)


if __name__ == "__main__":
    main()
