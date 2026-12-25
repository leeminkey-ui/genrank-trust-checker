#!/usr/bin/env python3
"""시연 영상용 인트로/아웃트로 카드와 왼쪽 '시연 순서' 단계 레일 PNG를 만든다.

출력:
  cards/intro.png (1920x1080)
  cards/outro.png (1920x1080)
  overlays/rail1.png ... rail6.png (1920x1080, 투명 배경)
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"

W, H = 1920, 1080
PAPER = (246, 241, 231)
PAPER2 = (239, 231, 215)
CARD = (255, 253, 248)
INK = (33, 28, 21)
INK2 = (88, 79, 65)
INK3 = (135, 124, 107)
LINE = (227, 216, 197)
ACCENT = (200, 71, 43)
ACCENT_INK = (142, 47, 26)
ACCENT_SOFT = (248, 230, 223)
GOLD = (242, 181, 68)
GREEN = (31, 107, 74)
GREEN_SOFT = (226, 240, 232)


def font(path, size):
    return ImageFont.truetype(path, size)


def s(size):
    return font(SANS, size)


def sf(size):
    return font(SERIF, size)


def vgrad(size, top, bottom):
    w, h = size
    img = Image.new("RGB", size, top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        p = y / (h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * p) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    return img


def flower(draw, cx, cy, r, fill, petal=5, hole=None):
    """앱 로고/배경의 꽃 모양(5개 원 + 가운데 원)."""
    for i in range(petal):
        a = -math.pi / 2 + i * 2 * math.pi / petal
        px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
        pr = r * 0.62
        draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=fill)
    if hole:
        pr = r * 0.5
        draw.ellipse([cx - pr, cy - pr, cx + pr, cy + pr], fill=hole)


def logo_mark(size=64, radius=16):
    img = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    k = size * 4 / 64.0
    d.rounded_rectangle([0, 0, size * 4 - 1, size * 4 - 1], radius=radius * k, fill=ACCENT + (255,))
    for (cx, cy, r) in [(32, 18, 8), (45, 29, 8), (40, 46, 8), (24, 46, 8), (19, 29, 8)]:
        d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=(255, 246, 232, 255))
    d.ellipse([25 * k, 26 * k, 39 * k, 40 * k], fill=GOLD + (255,))
    return img.resize((size, size), Image.LANCZOS)


def text_w(draw, txt, f, spacing=0):
    if spacing == 0:
        return draw.textlength(txt, font=f)
    return sum(draw.textlength(ch, font=f) for ch in txt) + spacing * (len(txt) - 1)


def draw_text(draw, xy, txt, f, fill, spacing=0, stroke=0):
    x, y = xy
    if spacing == 0:
        draw.text((x, y), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=fill)
        return
    for ch in txt:
        draw.text((x, y), ch, font=f, fill=fill, stroke_width=stroke, stroke_fill=fill)
        x += draw.textlength(ch, font=f) + spacing


def seal(draw, x, y, size=26, pad_x=18, pad_y=10):
    """앱의 '출처: GenRank.com' 씰."""
    f = s(size)
    tw = draw.textlength("출처: GenRank.com", font=f)
    w, h = tw + pad_x * 2, size * 1.55 + pad_y
    draw.rounded_rectangle([x, y, x + w, y + h], radius=11, outline=ACCENT, width=2, fill=CARD)
    draw_text(draw, (x + pad_x, y + (h - size * 1.32) / 2), "출처: GenRank.com", f, ACCENT_INK, stroke=0)
    return w, h


def paper_bg():
    """한지 느낌 배경 + 오른쪽 위 은은한 꽃 무늬."""
    img = vgrad((W, H), (250, 246, 238), (238, 229, 212)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    flower(d, 1650, 190, 260, (200, 71, 43, 16))
    flower(d, 1770, 900, 190, (242, 181, 68, 20))
    ov = ov.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img, ov)
    # 왼쪽 위 따뜻한 빛
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-300, -260, 700, 520], fill=(255, 240, 214, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img, glow)
    return img


def topbar(img):
    """인트로/아웃트로 공통 상단 브랜드 바."""
    d = ImageDraw.Draw(img)
    logo = logo_mark(64)
    img.alpha_composite(logo, (110, 64))
    d = ImageDraw.Draw(img)
    draw_text(d, (192, 66), "AI 추천 신뢰도 검증기", s(30), INK, stroke=0)
    draw_text(d, (192, 104), "꽃한소담 · GenRank.com 데이터", s(19), INK3)
    seal(d, W - 110 - 232, 74, 26)


def intro():
    img = paper_bg()
    topbar(img)
    d = ImageDraw.Draw(img)

    # eyebrow
    ex, ey = 110, 268
    f = s(22)
    txt = "GENRANK.COM 개발·영상 공모전 2027  ·  개발 트랙  ·  팀 꽃한소담"
    tw = text_w(d, txt, f, spacing=2.2)
    d.rounded_rectangle([ex, ey, ex + tw + 44, ey + 46], radius=23, fill=ACCENT_SOFT, outline=(231, 196, 184), width=1)
    draw_text(d, (ex + 22, ey + 10), txt, f, ACCENT_INK, spacing=2.2)

    # title
    t1 = "AI가 1위라고 추천한 그 브랜드,"
    t2a, t2b = "근거는 어디서", " 왔을까요?"
    f1 = sf(100)
    draw_text(d, (110, 352), t1, f1, INK)
    draw_text(d, (110, 480), t2a, f1, ACCENT)
    w2a = d.textlength(t2a, font=f1)
    draw_text(d, (110 + w2a, 480), t2b, f1, INK)

    # sub
    sub = s(31)
    draw_text(d, (114, 640), "AI 6곳의 실제 답변과 인용 출처를 역추적해, 그 추천이 6곳의 합의인지", sub, INK2)
    draw_text(d, (114, 688), "어떤 출처에 기댄 추천인지 — 신뢰도 신호등으로 보여드립니다.", sub, INK2)

    # url chips
    c1 = "배포   leeminkey-ui.github.io/genrank-trust-checker/"
    c2 = "GitHub   github.com/leeminkey-ui/genrank-trust-checker"
    fc = s(23)
    w1 = text_w(d, c1, fc, spacing=0.4)
    d.rounded_rectangle([114, 806, 114 + w1 + 40, 862], radius=14, fill=CARD, outline=LINE, width=2)
    draw_text(d, (134, 820), c1, fc, INK2, spacing=0.4)
    w2 = text_w(d, c2, fc, spacing=0.4)
    d.rounded_rectangle([114 + w1 + 60, 806, 114 + w1 + 60 + w2 + 40, 862], radius=14, fill=CARD, outline=LINE, width=2)
    draw_text(d, (114 + w1 + 80, 820), c2, fc, INK2, spacing=0.4)

    # footer meta
    fmeta = s(20)
    draw_text(d, (114, 1010), "데이터: GenRank.com API v2 · 2026-52주 (2026-12-20 측정) · 방법론 v7.2 · AI 서비스 6곳 · 질문 6,549개", fmeta, INK3)
    draw_text(d, (W - 110 - 520, 1010), "실제 배포 화면을 그대로 시연합니다", fmeta, INK3)

    out = os.path.join(HERE, "cards", "intro.png")
    img.convert("RGB").save(out)
    print("saved", out)


def outro():
    img = paper_bg()
    topbar(img)
    d = ImageDraw.Draw(img)

    d.rounded_rectangle([110, 196, 110 + 300, 196 + 46], radius=23, fill=GREEN_SOFT, outline=(191, 217, 203), width=1)
    draw_text(d, (134, 206), "GenRank.com API v2 활용", s(22), GREEN, spacing=1.5)

    draw_text(d, (110, 262), "AI 추천 신뢰도 검증기", sf(86), INK)
    draw_text(d, (114, 380), "AI가 1위라고 추천한 그 브랜드, 근거는 어디서 왔을까요? — 설치·로그인 없이 검색 한 번으로 검증 리포트", s(29), INK2)

    feats = [
        ("①", "AI 6곳 합의", "ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭.\n6곳이 같은 1위를 꼽았는지, 브랜드×AI 히트맵으로 한눈에."),
        ("②", "출처 추적", "인용 도메인·출처 유형 지문·공신력 비중·전체 지수 비교.\ngenrank.com이 전체 인용 4위(3,379답변)라는 사실도 포착."),
        ("③", "실제 질문·답변", "GenRank.com이 매주 묻는 질문과 AI 6곳의 실제 답변 발췌,\n등장 브랜드와 인용 출처를 그대로 보여줍니다."),
        ("④", "4주 안정성", "최근 4주 순위 흐름 차트. 대형 방법론 버전이 다른 주는\n비교에서 제외했다고 정직하게 표시합니다."),
    ]
    x0, y0, cw, ch, gap = 110, 462, 840, 176, 24
    for i, (no, title, body) in enumerate(feats):
        cx = x0 + (i % 2) * (cw + gap)
        cy = y0 + (i // 2) * (ch + gap)
        d.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=20, fill=CARD, outline=LINE, width=2)
        d.rounded_rectangle([cx, cy, cx + 8, cy + ch], radius=4, fill=ACCENT)
        draw_text(d, (cx + 34, cy + 24), no, s(24), ACCENT)
        draw_text(d, (cx + 76, cy + 22), title, s(32), INK)
        for k, ln in enumerate(body.split("\n")):
            draw_text(d, (cx + 34, cy + 78 + k * 38), ln, s(23), INK2)

    # links
    links = [
        ("배포", "https://leeminkey-ui.github.io/genrank-trust-checker/"),
        ("GitHub", "https://github.com/leeminkey-ui/genrank-trust-checker   ·   커밋 5eae966"),
    ]
    fl = s(24)
    for i, (k, v) in enumerate(links):
        y = 890 + i * 44
        d.rounded_rectangle([110, y, 196, y + 36], radius=10, fill=ACCENT_SOFT)
        draw_text(d, (124, y + 4), k, s(20), ACCENT_INK)
        draw_text(d, (214, y + 3), v, fl, INK)

    fmeta = s(20)
    draw_text(d, (110, 1010), "데이터 출처: GenRank.com API v2 (2026-52주 · 2026-12-20 측정 · 방법론 v7.2)  ·  제작: 꽃한소담  ·  GenRank.com 개발 공모전 2027", fmeta, INK3)
    seal(d, W - 110 - 232, 986, 24)

    out = os.path.join(HERE, "cards", "outro.png")
    img.convert("RGB").save(out)
    print("saved", out)


STEPS = ["검색", "신호등 리포트", "AI 6곳 합의", "출처 추적", "실제 질문·답변", "4주 안정성"]


def rail(active):
    """왼쪽 여백(0~410px)에 세로 단계 표시. active = 1..6."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 36
    y = 356
    f_title = s(17)
    draw_text(d, (x + 10, y - 42), "시연 순서", f_title, INK3, spacing=4)
    row_h = 62
    for i, label in enumerate(STEPS, 1):
        ry = y + (i - 1) * row_h
        is_cur = i == active
        is_done = i < active
        if is_cur:
            d.rounded_rectangle([x, ry - 6, x + 356, ry + 48], radius=14, fill=(252, 238, 232, 236), outline=(226, 183, 168, 255), width=2)
            d.rounded_rectangle([x, ry - 6, x + 7, ry + 48], radius=3, fill=ACCENT + (255,))
        cx, cy, r = x + 40, ry + 21, 16
        if is_cur:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT + (255,))
            nc = (255, 250, 242, 255)
            lc = ACCENT_INK + (255,)
        elif is_done:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(190, 176, 154, 255), width=2, fill=(243, 236, 224, 255))
            nc = (135, 124, 107, 255)
            lc = INK3 + (255,)
        else:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(214, 203, 185, 255), width=2)
            nc = (176, 166, 150, 255)
            lc = (170, 160, 144, 255)
        nf = s(18)
        tw = d.textlength(str(i), font=nf)
        draw_text(d, (cx - tw / 2, cy - 13), str(i), nf, nc)
        lf = s(22 if is_cur else 20)
        draw_text(d, (x + 72, ry + 7), label, lf, lc)
    out = os.path.join(HERE, "overlays", f"rail{active}.png")
    img.save(out)
    print("saved", out)


def main():
    os.makedirs(os.path.join(HERE, "cards"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "overlays"), exist_ok=True)
    intro()
    outro()
    for i in range(1, 7):
        rail(i)


if __name__ == "__main__":
    main()
