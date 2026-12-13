#!/usr/bin/env python3
"""매니저 4인 2D 시트 생성기 (관문 2용).

card_b.svg 와 같은 방식: 코드로 그린 SVG, 그라데이션 없는 단색 채움 + 먹선 #1d1611.
노이즈·붓 필터는 쓰지 않는다(스펙 §5.0 "붓 떨림: 대시보드 에셋에는 넣지 않는다").

좌표계: 인물마다 로컬 좌표를 쓴다. x=0 이 몸 중앙선, y 는 card_b 와 같은 눈금
(사모 꼭대기 ≈56, 옷 밑단 ≈238). 방향(d=+1 오른쪽, d=-1 왼쪽)은 좌표 계산으로만
반영한다(x → d·x). SVG 의 scale(-1,1) 같은 뒤집기 변환은 쓰지 않는다.

실행: python3 art/reference/gen_sheet.py  → managers-sheet.svg 를 같은 폴더에 쓰고
관복 바탕색과 먹선의 WCAG 대비비를 출력한다(2.5 미만이면 예외).
"""
import os
import re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "managers-sheet.svg")

# ── 팔레트 (Global Constraints / 스펙 §5.0) ─────────────────────────────
INK = "#1d1611"
HANJI = "#efe4c8"
SKIN = "#f6d9b4"
SAMO = "#221a14"
GOLD = "#d8b13a"
GOLD_DK = "#b98a2e"
COLLAR = "#f4ecd8"
BLUSH = "#e88f7e"
VERMILION = "#b5302a"

# 이순신 그림 색: UI hex #1A2B47 은 먹선 대비 1.26 이라 선이 사라진다(§5.0).
# 같은 남색 계열을 밝힌 두정갑 바탕. 대비는 아래 검사에서 출력.
SUNSIN_ARMOR = "#5f80a8"

# ── 선 굵기: H = 사모(투구) 꼭대기 ~ 옷 밑단, 로컬 단위 ─────────────────
H = 238 - 56
W_OUT = round(0.020 * H, 2)   # 외곽선 2.0%·H
W_IN = round(0.012 * H, 2)    # 안쪽 선 1.2%·H (농도 80%)
W_FACE = round(0.016 * H, 2)  # 얼굴 선 1.6%·H


def darker(hexc, k=0.86):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))


CHARS = [
    # id, 이름, d(방향), 관복 바탕색
    ("planner-dojeon", "정도전", +1, "#2C5F8D"),
    ("implementer-yeongsil", "장영실", -1, "#B8651E"),
    ("reviewer-sunsin", "이순신", -1, SUNSIN_ARMOR),
    ("ideator-yagyong", "정약용", +1, "#7BA05B"),
]


# ── WCAG 대비 ──────────────────────────────────────────────────────────
def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexc):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ── 방향 좌표 도우미 ────────────────────────────────────────────────────
_TOK = re.compile(r"[MLQCZ]|-?\d+(?:\.\d+)?")


def P(d, s):
    """절대 명령(M L Q C Z)만 쓴 path 문자열의 x 좌표에 d 를 곱한다."""
    out, cmd, idx = [], None, 0
    for t in _TOK.findall(s):
        if t.isalpha():
            cmd, idx = t, 0
            out.append(t)
            continue
        v = float(t)
        if idx % 2 == 0:  # x 좌표
            v *= d
        idx += 1
        out.append(("%g" % v))
    return " ".join(out)


def path(d, s, fill="none", **kw):
    attrs = "".join(' %s="%s"' % (k.replace("_", "-"), v) for k, v in kw.items())
    return '<path d="%s" fill="%s"%s/>' % (P(d, s), fill, attrs)


def ellipse(d, cx, cy, rx, ry, fill, **kw):
    attrs = "".join(' %s="%s"' % (k.replace("_", "-"), v) for k, v in kw.items())
    return '<ellipse cx="%g" cy="%g" rx="%g" ry="%g" fill="%s"%s/>' % (d * cx, cy, rx, ry, fill, attrs)


def rect(d, x, y, w, h, fill, rx=0, **kw):
    attrs = "".join(' %s="%s"' % (k.replace("_", "-"), v) for k, v in kw.items())
    x0 = x if d > 0 else -(x + w)
    return '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"%s/>' % (x0, y, w, h, rx, fill, attrs)


def ink_group(parts, w=W_OUT, extra=""):
    return ('<g stroke="%s" stroke-width="%g" stroke-linejoin="round" stroke-linecap="round"%s>\n%s\n</g>'
            % (INK, w, extra, "\n".join(parts)))


# ── 공통 파츠 ──────────────────────────────────────────────────────────
def robe(d, color, hem=238):
    """단령 몸통 + 안쪽 주름선."""
    return [
        path(d, "M-47 %d Q-49 182 -24 160 L24 160 Q49 182 47 %d Z" % (hem, hem), color),
    ]


def robe_folds(d, hem=238):
    return [
        path(d, "M-36 %d Q-38 200 -26 178" % hem),
        path(d, "M37 %d Q39 204 30 186" % hem),
    ]


def collar(d):
    # 단령의 둥근 깃 + 안쪽 흰 깃(3/4 이라 앞섶이 진행 방향으로 치우친다)
    return [
        path(d, "M-24 160 Q2 176 24 160", COLLAR),
        path(d, "M-10 162 L6 186 L22 162", COLLAR),
    ]


def belt(d, color=GOLD):
    return [path(d, "M-45 216 Q0 224 45 216 L46 223 Q0 231 -46 223 Z", color)]


def sleeves(d, color):
    """공수: 두 소매가 몸 앞 가운데로 모인다. 뒤쪽 소매를 먼저."""
    dk = darker(color)
    return [
        path(d, "M-40 174 Q-60 196 -48 218 L-4 218 Q-2 204 -14 198 Q-30 190 -40 174 Z", dk),
        path(d, "M40 174 Q62 198 50 220 L6 220 Q4 206 16 198 Q30 190 40 174 Z", dk),
    ]


def hands(d, y=208, gap=7):
    return [ellipse(d, -gap, y, 6, 5.5, SKIN), ellipse(d, gap, y, 6, 5.5, SKIN)]


def head(d, blush=0.45):
    """뒤쪽 귀 → 얼굴. 3/4 이라 귀는 진행 반대쪽에만 보인다."""
    parts = [
        ellipse(d, -42, 124, 6, 9, SKIN),
        ellipse(d, 0, 118, 44, 42, SKIN),
    ]
    return parts


def samo(d):
    return [
        path(d, "M-34 92 Q-33 60 -2 57 Q30 58 34 92 Z", SAMO),
        path(d, "M-37 91 L37 91 L37 100 L-37 100 Z", SAMO),
        path(d, "M-34 80 Q-64 69 -73 83 Q-60 92 -34 88 Z", SAMO),
        path(d, "M34 80 Q60 70 68 83 Q56 91 34 88 Z", SAMO),
    ]


def face(d, mood="default", blush=0.45):
    """§5.0 얼굴 기본값: 뜬 눈(세로 타원), 안쪽 끝이 약간 낮은 눈썹, 작은 입."""
    out = []
    if blush > 0:
        out.append(ellipse(d, 30, 135, 6.5, 3.6, BLUSH, opacity=blush))
        out.append(ellipse(d, -20, 135, 4.8, 3.2, BLUSH, opacity=blush))
    g = []
    if mood == "done":
        # 순간 표정(done): ∩ 눈(^^) + 작은 미소
        g.append(path(d, "M15 124 Q22 116 29 124"))
        g.append(path(d, "M-18 124 Q-12 117 -6 124"))
        g.append(path(d, "M2 140 Q8 145 14 140", stroke_width=round(W_FACE * 0.85, 2)))
        g.append(path(d, "M13 109 L31 107"))
        g.append(path(d, "M-4 109 L-19 107"))
    else:
        g.append(path(d, "M14 110.5 L31 109.2"))   # 앞쪽 눈썹: 안쪽(코 쪽) 끝이 낮다
        g.append(path(d, "M-3 110.5 L-18 109.2"))  # 뒤쪽 눈썹: 원근으로 짧게
        g.append(path(d, "M3 141 L13 141", stroke_width=round(W_FACE * 0.85, 2)))
        g.append(path(d, "M9 128 L7 133", stroke_width=round(W_FACE * 0.7, 2), opacity="0.7"))
    out.append('<g stroke="%s" stroke-width="%g" stroke-linecap="round" fill="none">%s</g>'
               % (INK, W_FACE, "".join(g)))
    if mood != "done":
        out.append(ellipse(d, 22, 122, 3.1, 4.3, INK))
        out.append(ellipse(d, -11, 122, 2.7, 4.0, INK))
    return out


def shadow(rx=60):
    return '<ellipse cx="0" cy="241" rx="%d" ry="8" fill="%s" opacity=".12"/>' % (rx, INK)


# ── 인물별 ─────────────────────────────────────────────────────────────
def draw_dojeon(d, color, mood="default"):
    """정도전: 사모 + 단령(흉배 없음), 두 손으로 든 두루마리."""
    body = robe(d, color) + collar(d) + belt(d) + sleeves(d, color) + hands(d, 206, 15)
    scroll = [
        path(d, "M-22 200 L22 196 L23 207 L-21 211 Z", "#efe1c0"),
        ellipse(d, -22, 205.5, 3.6, 6, "#8a5a2e"),
        ellipse(d, 23, 201.5, 3.6, 6, "#8a5a2e"),
        path(d, "M-2 198 L-1 209", stroke=VERMILION, stroke_width=W_IN),
    ]
    out = [shadow()]
    out.append(ink_group(body + scroll + head(d) + samo(d)))
    out.append(ink_group(robe_folds(d), W_IN, ' fill="none" opacity="0.8"'))
    out += face(d, mood)
    return out


def draw_yeongsil(d, color):
    """장영실: 흉배 없는 단령 + 사모, 앙부일구(작은 그릇형 해시계)."""
    body = robe(d, color) + collar(d) + belt(d, GOLD_DK) + sleeves(d, color) + hands(d, 206, 17)
    sundial = [
        path(d, "M-10 214 L-13 222 M10 214 L13 222 M0 215 L0 223"),          # 다리
        path(d, "M-17 198 Q-17 216 0 216 Q17 216 17 198 Z", GOLD_DK),          # 반구 그릇
        ellipse(d, 0, 198, 17, 4.6, GOLD),                                     # 테
        path(d, "M-13 198.5 Q0 203 13 198.5", stroke_width=W_IN),             # 오목한 안쪽
        path(d, "M-9 197 L6 200", stroke_width=W_IN),                         # 영침(그림자 바늘)
    ]
    out = [shadow()]
    out.append(ink_group(body + sundial + head(d) + samo(d)))
    out.append(ink_group(robe_folds(d), W_IN, ' fill="none" opacity="0.8"'))
    out += face(d)
    return out


def sunsin_sword(d):
    """칼집에 꽂힌 칼. 몸 뒤쪽(진행 반대)으로 비스듬히. 손은 닿지 않는다."""
    return [
        path(d, "M-52 225 L-88 236 L-87 242 L-50 231 Z", "#3b2a1f"),            # 칼집
        path(d, "M-66 230 L-65 236 M-78 233 L-77 239", stroke=GOLD, stroke_width=W_IN),  # 칼집 장식
        path(d, "M-46 220 L-52 222 L-50 234 L-44 232 Z", GOLD),                  # 코등이
        path(d, "M-34 222 L-46 224 L-45 230 L-33 228 Z", "#5a3a26"),            # 손잡이
    ]


def draw_sunsin(d, armor, scene="default"):
    """이순신: 두정갑 + 투구, 칼은 칼집에 꽂힌 채 몸 뒤. 볼터치 없음."""
    dk = darker(armor, 0.84)
    flaps = [  # 투구 드림(귀·목가리개): 얼굴 뒤로 둘러 내려온다
        path(d, "M-46 96 L-54 146 Q0 158 50 146 L44 96 Z", dk),
        path(d, "M-50 120 L-46 146 M44 120 L46 144", stroke_width=W_IN),
    ]
    coat = [
        path(d, "M-48 238 Q-50 182 -24 160 L24 160 Q50 182 48 238 Z", armor),
        path(d, "M-48 230 Q0 238 48 230 L48 238 Q0 245 -48 238 Z", GOLD_DK),   # 밑단 테두리
        path(d, "M6 166 L10 236", stroke_width=W_IN),                         # 앞여밈
        path(d, "M-22 160 Q-38 168 -46 186 L-30 190 Q-24 174 -12 164 Z", dk),  # 뒤 어깨 갑
        path(d, "M22 160 Q40 168 48 188 L32 192 Q26 176 14 164 Z", dk),        # 앞 어깨 갑
        path(d, "M-24 160 Q2 174 24 160", GOLD_DK),                            # 목 테
    ]
    studs = []
    for row, y in enumerate((178, 192, 206)):
        for x in (-34, -22, -10, 18, 30) if row else (-22, -10, 18, 28):
            studs.append(ellipse(d, x, y, 2.6, 2.6, GOLD, stroke_width=1))
    for x in (-38, -24, -10, 20, 34):
        studs.append(ellipse(d, x, 226, 2.6, 2.6, GOLD, stroke_width=1))
    beltp = [path(d, "M-46 213 Q0 221 46 213 L47 220 Q0 228 -47 220 Z", "#7a2a22")]
    if scene == "reject":
        arms = sleeves(d, armor)
        prop = [
            path(d, "M-24 170 L22 170 L22 214 L-24 214 Z", COLLAR),        # 펼친 두루마리
            rect(d, -27, 166, 52, 6, "#8a5a2e", 2),
            rect(d, -27, 212, 52, 6, "#8a5a2e", 2),
            path(d, "M12 178 L12 206 M4 178 L4 200 M-4 178 L-4 196", stroke_width=W_IN, opacity="0.7"),
            rect(d, -19, 192, 14, 14, VERMILION, 1.5),                     # 朱 도장
            rect(d, -16.5, 194.5, 9, 9, "none", 0, stroke=COLLAR, stroke_width=1.4),
        ]
        hnd = [ellipse(d, -24, 192, 5.5, 5.5, SKIN), ellipse(d, 22, 192, 5.5, 5.5, SKIN)]
    else:
        arms = sleeves(d, armor)
        prop = []
        hnd = [path(d, "M-4 218 L6 220", stroke_width=W_IN)]  # 공수: 손은 소매 안
    helmet = [
        path(d, "M-2 38 Q8 42 4 54 L-4 54 Q-10 44 -2 38 Z", VERMILION),       # 적색 술
        path(d, "M-3 54 L3 54 L2 62 L-2 62 Z", GOLD),                          # 정수리 장식
        path(d, "M-36 94 Q-34 62 0 60 Q34 62 36 94 Z", armor),                 # 투구 발
        path(d, "M-14 62 Q-18 78 -18 93 M14 62 Q18 78 18 93 M0 60 L0 93", stroke=GOLD_DK, stroke_width=W_IN),
        path(d, "M-40 92 L42 92 L44 101 L-42 101 Z", GOLD_DK),                 # 테
    ]
    out = [shadow(62)]
    out.append(ink_group(flaps + coat + studs + beltp + sunsin_sword(d) + arms + hnd + prop
                         + head(d) + helmet))
    out += face(d, blush=0)
    return out


def draw_yagyong(d, color):
    """정약용: 사모 + 단령 + 학 흉배, 서책과 붓."""
    body = robe(d, color) + collar(d) + belt(d) + sleeves(d, color)
    hyungbae = [
        rect(d, -12, 186, 26, 24, "#2d4a6b"),
        path(d, "M-7 202 Q0 193 9 197 Q4 199 2 205 Q-3 204 -7 202 Z", COLLAR, stroke_width=W_IN),  # 학
        path(d, "M9 197 L11 191", stroke_width=W_IN),
        ellipse(d, 11, 190.5, 1.5, 1.5, VERMILION, stroke="none"),
    ]
    book = [
        path(d, "M-22 214 L16 211 L17 231 L-21 234 Z", "#c9a35a"),          # 서책(선장본)
        path(d, "M-16 214 L-15 233", stroke_width=W_IN),                    # 묶은 쪽
        rect(d, -2, 216, 12, 5, COLLAR, 0, stroke_width=W_IN),              # 제첨
    ]
    brush = [
        path(d, "M24 228 L38 206", stroke="#5a3a26", stroke_width=W_OUT + 1.2),
        path(d, "M38 206 L42 199 L40.5 205 Z", INK, stroke_width=W_IN),
    ]
    hnd = [ellipse(d, -21, 224, 6, 5.5, SKIN), ellipse(d, 22, 223, 6, 5.5, SKIN)]
    out = [shadow()]
    out.append(ink_group(body + hyungbae + book + brush + hnd + head(d) + samo(d)))
    out.append(ink_group(robe_folds(d), W_IN, ' fill="none" opacity="0.8"'))
    out += face(d)
    return out


# ── 시트 조립 ──────────────────────────────────────────────────────────
FONT = "Noto Serif CJK KR, serif"


def text(x, y, s, size=13, anchor="middle", fill=INK, weight="normal"):
    return ('<text x="%g" y="%g" font-size="%g" text-anchor="%s" fill="%s" font-family="%s" font-weight="%s">%s</text>'
            % (x, y, size, anchor, fill, FONT, weight, s))


def build():
    cell = 270
    sw = cell * 4
    sh = 640
    out = ['<svg viewBox="0 0 %d %d" xmlns="http://www.w3.org/2000/svg" width="%d" height="%d">' % (sw, sh, sw, sh),
           '<rect width="%d" height="%d" fill="%s"/>' % (sw, sh, HANJI),
           text(sw / 2, 30, "매니저 4인 2D 시트 — 관문 2 (먹선·한지)", 18, weight="bold")]
    draw = {
        "planner-dojeon": lambda d, c: draw_dojeon(d, c),
        "implementer-yeongsil": draw_yeongsil,
        "reviewer-sunsin": draw_sunsin,
        "ideator-yagyong": draw_yagyong,
    }
    for i, (cid, name, d, color) in enumerate(CHARS):
        cx = cell * i + cell / 2
        out.append('<g transform="translate(%g 20)">' % cx)
        out += draw[cid](d, color)
        out.append("</g>")
        facing = "right" if d > 0 else "left"
        out.append(text(cx, 292, "%s · %s" % (name, cid), 14, weight="bold"))
        out.append(text(cx, 310, "facing:%s · 바탕 %s · 대비 %.2f" % (facing, color.upper(), contrast(color, INK)), 11.5))

    # 아래 줄: 정도전 done 얼굴, 이순신 reject 도장 장면 (작게)
    out.append('<path d="M20 330 L%d 330" stroke="%s" stroke-width="1" opacity=".35"/>' % (sw - 20, INK))
    out.append(text(40, 356, "순간 표정·장면 (축소)", 13, anchor="start", weight="bold"))

    # 정도전 기본 vs done (얼굴만, 0.8배)
    for j, mood in enumerate(("default", "done")):
        x = 120 + j * 150
        out.append('<g transform="translate(%g 330) scale(0.8)">' % x)
        out.append(ink_group(collar(+1)[:0] + head(+1) + samo(+1)))
        out += face(+1, mood)
        out.append("</g>")
        out.append(text(x, 470, "정도전 · %s" % ("기본 얼굴" if mood == "default" else "done (^^)"), 12))

    # 이순신 reject: 펼친 두루마리 + 朱 도장 (0.75배)
    rx = 560
    out.append('<g transform="translate(%g 380) scale(0.8)">' % rx)
    out += draw_sunsin(-1, SUNSIN_ARMOR, scene="reject")
    out.append("</g>")
    out.append(text(rx, 600, "이순신 · reject (두루마리 + 朱 도장, 칼은 칼집에)", 12))

    out.append(text(sw - 30, sh - 16, "선 굵기 H=%d: 외곽 %.2f · 안쪽 %.2f(80%%) · 얼굴 %.2f · 노이즈 필터 없음"
                    % (H, W_OUT, W_IN, W_FACE), 10.5, anchor="end", fill="#5a4a3a"))
    # 낙관
    out.append('<rect x="%d" y="%d" width="24" height="24" fill="%s" opacity=".9"/>' % (sw - 50, sh - 70, VERMILION))
    out.append(text(sw - 38, sh - 52, "錄", 14, fill=COLLAR))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def check_contrast():
    bad = []
    for cid, name, _d, color in CHARS:
        c = contrast(color, INK)
        ok = c >= 2.5
        print("%-22s %s %s vs %s  contrast %.2f  %s" % (cid, name, color.upper(), INK, c, ">= 2.5" if ok else "< 2.5 FAIL"))
        if not ok:
            bad.append(cid)
    if bad:
        raise SystemExit("contrast below 2.5: %s" % ", ".join(bad))


if __name__ == "__main__":
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(build())
    print("wrote", OUT)
    check_contrast()
