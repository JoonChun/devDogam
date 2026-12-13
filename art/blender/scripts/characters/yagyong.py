"""정약용(ideator-yagyong) — 사모 + 단령(#7BA05B, 소매는 한 톤 짙은 #69894e) + 학 흉배 + 서책·붓.
관문 2 승인 시트(managers-sheet.svg 맨 오른쪽)를 3D 단색·먹선으로 옮긴다. 2~2.5등신, 차분하고 학자다운 얼굴
(정도전과 같은 얼굴 파츠 구성, 옅은 볼터치). facing right — 정도전과 같은 구성(카메라 yaw -35°).

계층(대기 자세 = 서책을 몸 앞 가운데에 낮게 두 손으로 든 자세, 붓은 먼 손이 서책 옆에 함께 쥔다):
  root(rig_root) → pivot.body(발) → 단령 몸통·깃 / 흉배(badge) / 각대
                 → bow_waist(허리, 국궁) → pivot.head(목) → 머리·귀·코 / 사모 / 얼굴(face_ink)
                                         → pivot.armFront(가까운 어깨) → 앞 소매 / 앞 손(hand_front, 서책 위 레이어)
                                                                         → pivot.prop(서책 가까운 끝) → 서책·붓
                                         → pivot.armBack(먼 어깨) → 뒤 소매(몸 뒤) + 뒤 소맷부리(몸 앞)
                                                                  + 뒤 손(hand_back, 서책·붓 위 레이어)
손을 소매 파츠에 넣으면 앞으로 모인 소맷부리(반지름 0.155)에 파묻혀 보이지 않는다 — 시트처럼 서책 양 끝을 쥔 손이
보이도록 손만 따로 파츠로 서책 위에 둔다(같은 팔 그룹이라 함께 움직인다).
인물 앞 = 로컬 -Y. facing right 카메라(yaw -35°)에서 가까운 쪽 = 인물 오른쪽 = 로컬 -X(화면 왼쪽).

학 흉배(관문 2 보강: 덩어리가 아니라 학으로 읽히게): 가슴의 네모 판(짙은 남색) 위에 흰 학 실루엣을 면 칠로 넣는다
— 날개를 위로 편 몸, 길게 뻗은 목(윗목은 검정), 붉은 정수리, 검은 꽁지·날개 끝. 재질 경계는 Freestyle 선이 아니라
선 없이 색만 바뀐다. 흉배는 따로 파츠(badge, 그룹 body)로 둔다: body 파츠 color_share 기대 색은 계획대로
[단령, 깃, 먹선] 그대로이고 흉배 색으로 넓히지 않는다(이순신 hem 과 같은 방식).

품위(CLAUDE.md 성역): 차분·단정. 소매는 몸 옆으로 늘어뜨리고 아래팔만 앞 가운데로 모아 서책을 낮게 든다
(팔짱처럼 읽히지 않게 — Task 14 교훈). 붓은 끝을 위로 세워 쥐었을 뿐 휘두르지 않는다. 표준영정·교과서 그림의
포즈·얼굴을 따르지 않는다(매니저 공통 얼굴 + 서책을 든 손).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import scene_common as sc  # noqa: E402
from characters._common import build_face, lathe, paint, tube, uv_sphere  # noqa: E402
from characters._common import mesh as _mesh  # noqa: E402

NAME = "ideator-yagyong"
FACING = "right"

ROBE = "#7BA05B"
SLEEVE = "#69894e"      # 시트 소매(한 톤 짙게)
COLLAR = "#f4ecd8"
SKIN = "#f6d9b4"
SAMO = "#221a14"
GOLD = "#d8b13a"
BLUSH = "#e88f7e"
BADGE = "#2d4a6b"       # 시트 흉배 바탕(짙은 남색)
CRANE = "#f4ecd8"       # 학 몸(흰)
CROWN = "#b5302a"       # 학 정수리(朱)
BOOK = "#c9a35a"        # 시트 서책 표지
PAPER = "#f4ecd8"       # 서책 제첨(제목 종이)
BRUSH = "#8a5a2e"       # 붓대(시트 #5a3a26 은 먹선과 대비 1.76 이라 128px 에서 먹 막대로 보여 한 톤 밝힘)

# postprocess 화풍 검사용(meta.json 으로 넘긴다). 몸통 중간 줄의 실루엣은 한 톤 짙은 소매라 소매색도 외곽 채움색.
# BODY_COLORS 는 계획(Task 14 Step 3)의 [단령, 깃, 먹선] 그대로 — 흉배는 따로 파츠라 body 에 섞이지 않는다.
OUTLINE_FILLS = [(ROBE, "robe"), (SLEEVE, "sleeve")]
BODY_COLORS = [ROBE, COLLAR, sc.INK]

N = -1.0                                # 가까운 쪽 부호(-X). 정도전과 같다
HEAD_YAW = math.radians(-13.0)          # 정도전과 같다

# 파츠 z(유일). 뒤 → 앞
Z = {"arm_back": 5, "body": 10, "badge": 11, "belt": 12, "arm_back_cuff": 15, "head": 20, "blush": 21,
     "eyes_open": 22, "eyes_closed": 23, "eyes_happy": 24, "brows": 25, "mouth": 26, "mouth_open": 27,
     "hat": 30, "arm_front": 40, "book": 45, "brush": 46, "hand_front": 47, "hand_back": 48}

BODY_RY = 0.80

# 카메라(facing right, yaw -35°) 기준 방향: 화면 오른쪽, 카메라 쪽 수평 방향
_YAW = math.radians(-sc.YAW_DEG)
SCREEN_RIGHT = Vector((math.cos(_YAW), math.sin(_YAW), 0.0))
TO_CAMERA = Vector((math.sin(_YAW), -math.cos(_YAW), 0.0))


# ── 학 그림(흉배 판의 uv: u 오른쪽·v 위, 각각 -1..1) ─────────
def _in_poly(p, poly):
    x, y = p
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _near_seg(p, a, b, r):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return (p[0] - ax - t * dx) ** 2 + (p[1] - ay - t * dy) ** 2 <= r * r


def _in_ellipse(p, c, rx, ry, rot_deg=0.0):
    a = math.radians(rot_deg)
    x, y = p[0] - c[0], p[1] - c[1]
    xr, yr = x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)
    return (xr / rx) ** 2 + (yr / ry) ** 2 <= 1.0


# 날아오르는 학(왼쪽 아래 꽁지 → 오른쪽 위 머리). 128px 에서도 읽히게 굵은 덩어리로만 짓는다.
CRANE_BODY = ((-0.08, -0.22), 0.36, 0.19, 28.0)
CRANE_WING = [(-0.30, -0.14), (-0.72, 0.30), (-0.62, 0.66), (-0.30, 0.50), (0.10, 0.04)]
CRANE_WINGTIP = [(-0.72, 0.30), (-0.62, 0.66), (-0.48, 0.58), (-0.60, 0.30)]
CRANE_NECK = ((0.18, -0.06), (0.46, 0.46), 0.10)
CRANE_NECK_BLACK = ((0.36, 0.28), (0.48, 0.50), 0.105)
CRANE_HEAD = ((0.52, 0.56), 0.12)
CRANE_CROWN = ((0.55, 0.65), 0.075)
CRANE_BEAK = ((0.58, 0.54), (0.80, 0.44), 0.035)
CRANE_TAIL = [(-0.38, -0.30), (-0.80, -0.62), (-0.66, -0.30), (-0.44, -0.14)]


def crane_color(u, v):
    """흉배 판 위 점(u, v)의 색 이름: crown·black·white·None(바탕)."""
    p = (u, v)
    (cx, cy), cr = CRANE_CROWN
    if (u - cx) ** 2 + (v - cy) ** 2 <= cr * cr:
        return "crown"
    if _in_poly(p, CRANE_TAIL) or _in_poly(p, CRANE_WINGTIP) or _near_seg(p, *CRANE_NECK_BLACK):
        return "black"
    (hx, hy), hr = CRANE_HEAD
    c, rx, ry, rot = CRANE_BODY
    if ((u - hx) ** 2 + (v - hy) ** 2 <= hr * hr or _in_ellipse(p, c, rx, ry, rot)
            or _in_poly(p, CRANE_WING) or _near_seg(p, *CRANE_NECK) or _near_seg(p, *CRANE_BEAK)):
        return "white"
    return None


def build(collection):
    coll = collection
    h_px = sc.H_PX

    root = bpy.data.objects.new("root", None)
    coll.objects.link(root)
    root["rig_root"] = True

    pv_body = sc.pivot_empty(NAME, "body", (0.0, 0.0, 0.0), parent=root)

    # ── 몸통: 단령(정도전과 같은 돌림체) ─────────────────
    profile = [(0.00, 0.60), (0.04, 0.615), (0.30, 0.605), (0.50, 0.575), (0.66, 0.53), (0.78, 0.47),
               (0.87, 0.39), (0.94, 0.29), (0.99, 0.18), (1.02, 0.08)]
    SEG = 72
    rv, rf, ring = lathe(profile, seg=SEG, ry=BODY_RY)
    marks = []
    for jdeg in (-64, 64):
        j = round(jdeg / 360 * SEG) % SEG
        for i in range(0, 2):
            marks.append((ring(i, j), ring(i + 1, j)))
    robe = _mesh(coll, "robe", rv, rf, ROBE, "yagyong.robe", smooth="sides", marks=marks)

    def robe_surface(a, z, lift=0.012):
        """앞(-Y)에서 각도 a(rad), 높이 z 의 몸통 겉면 점(살짝 띄움)."""
        for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                break
        else:
            r = profile[-1][1]
        return Vector(((r + lift) * math.sin(a), -(r + lift) * BODY_RY * math.cos(a), z))

    def surface_at_x(x, z, lift):
        """몸통 앞면에서 가로 위치 x(로컬), 높이 z 인 점 — 흉배를 네모 판으로 펴 붙이려고 각도 대신 x 로 잡는다."""
        for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                break
        else:
            r = profile[-1][1]
        a = math.asin(max(-0.99, min(0.99, x / (r + lift))))
        return robe_surface(a, z, lift)

    # 흰 깃: 흉배 바로 위에서 V 가 끝난다(시트)
    cv, cf = [], []
    ROWS, COLS = 8, 10
    Z_TOP, Z_APEX = 0.985, 0.76
    for i in range(ROWS + 1):
        t = i / ROWS
        z = Z_TOP + (Z_APEX - Z_TOP) * t
        half = 0.50 * (1 - t) + 0.001
        mid = -0.02 * t
        for j in range(COLS + 1):
            a = mid - half + 2 * half * j / COLS
            cv.append(robe_surface(a, z, 0.010))
    for i in range(ROWS):
        for j in range(COLS):
            a = i * (COLS + 1) + j
            cf.append((a, a + COLS + 1, a + COLS + 2, a + 1))
    collar = _mesh(coll, "collar", cv, cf, COLLAR, "yagyong.collar")
    for ob in (robe, collar):
        sc.parent_keep(ob, pv_body)
        sc.register_part(ob, "body", "body", Z["body"])

    # ── 학 흉배: 가슴 앞 네모 판(몸통 겉면을 따라 살짝 휨) + 학 면 칠 ──
    BX, BZ, BW, BH = 0.0, 0.600, 0.215, 0.180       # 가운데 x·z, 반폭·반높이
    GR = 44                                         # 판 격자(면 칠 해상도)
    gv, gf = [], []
    for i in range(GR + 1):
        v = -1 + 2 * i / GR
        for j in range(GR + 1):
            u = -1 + 2 * j / GR
            gv.append(surface_at_x(BX + BW * u, BZ + BH * v, 0.016))
    cols = {"white": [], "black": [], "crown": []}
    for i in range(GR):
        for j in range(GR):
            a = i * (GR + 1) + j
            gf.append((a, a + 1, a + GR + 2, a + GR + 1))
            c = crane_color(-1 + 2 * (j + 0.5) / GR, -1 + 2 * (i + 0.5) / GR)
            if c:
                cols[c].append(len(gf) - 1)
    badge = _mesh(coll, "badge", gv, gf, BADGE, "yagyong.badge", smooth=False)
    paint(badge, cols["white"], CRANE, "yagyong.crane")
    paint(badge, cols["black"], sc.INK, "yagyong.crane_ink")
    paint(badge, cols["crown"], CROWN, "yagyong.crown")
    sc.parent_keep(badge, pv_body)
    sc.register_part(badge, "badge", "body", Z["badge"])

    # 각대(금): 몸통 앞쪽 보이는 반만
    bv, bf = [], []
    A0, A1, NB = math.radians(-128), math.radians(58), 48
    BELT_Z, BELT_H = 0.27, 0.085
    for k in range(NB + 1):
        a = A0 + (A1 - A0) * k / NB
        sag = -0.05 * math.cos(a + math.radians(35)) ** 2 if abs(a + math.radians(35)) < math.pi / 2 else 0.0
        for dz, lift in ((-BELT_H / 2, 0.022), (BELT_H / 2, 0.022)):
            bv.append(robe_surface(a, BELT_Z + sag + dz, lift))
        for dz in (BELT_H / 2, -BELT_H / 2):
            bv.append(robe_surface(a, BELT_Z + sag + dz, -0.02))
    for k in range(NB):
        b0, b1 = 4 * k, 4 * (k + 1)
        for q in range(4):
            bf.append((b0 + q, b0 + (q + 1) % 4, b1 + (q + 1) % 4, b1 + q))
    bf.append((3, 2, 1, 0))
    bf.append(tuple(4 * NB + q for q in range(4)))
    belt = _mesh(coll, "belt", bv, bf, GOLD, "yagyong.gold", smooth=False)
    sc.parent_keep(belt, pv_body)
    sc.register_part(belt, "belt", "body", Z["belt"])

    # ── 허리(국궁) ─────────────────────────────────────
    waist = bpy.data.objects.new("bow_waist", None)
    coll.objects.link(waist)
    waist.location = (0.0, 0.0, 0.35)
    sc.parent_keep(waist, root)

    # ── 머리 ───────────────────────────────────────────
    HEAD_C, HEAD_R = Vector((0.0, -0.03, 1.55)), 0.64
    yaw = Matrix.Rotation(HEAD_YAW, 3, "Z")

    def hl(v):
        return HEAD_C + yaw @ (Vector(v) - HEAD_C)

    pv_head = sc.pivot_empty(NAME, "head", (0.0, -0.03, 0.96), parent=waist)
    hv, hf = uv_sphere(HEAD_C, HEAD_R)
    head = _mesh(coll, "head", [hl(v) for v in hv], hf, SKIN, "yagyong.skin")
    ev, ef = uv_sphere(HEAD_C + Vector((0.635 * N, 0.06, -0.08)), 1.0, (0.10, 0.13, 0.17), seg=32, rings=16)
    ear = _mesh(coll, "ear", [hl(v) for v in ev], ef, SKIN, "yagyong.skin")
    for ob in (head, ear):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "head", "head", Z["head"])

    # ── 사모(정도전과 같은 구성) ─────────────────────────
    sv, sf, sring = lathe([(1.765, 0.625), (1.80, 0.63), (1.93, 0.60), (1.97, 0.585)], seg=72, ry=1.0)
    band_marks = [(sring(3, j), sring(3, j + 1)) for j in range(72)]
    band = _mesh(coll, "samo_band", [hl(v) for v in sv], sf, SAMO, "yagyong.samo", smooth="sides",
                 marks=band_marks)
    prof = [(1.95, 0.53)]
    for k in range(13):
        a = math.pi / 2 * k / 12
        prof.append((2.08 + 0.36 * math.sin(a), 0.51 * math.cos(a) ** 0.9))
    dv, df, _ = lathe(prof, seg=72, ry=0.96, cap_bottom=True, cap_top=False)
    dv = [v + Vector((0.0, 0.06, 0.0)) for v in dv]
    dome = _mesh(coll, "samo_dome", [hl(v) for v in dv], df, SAMO, "yagyong.samo", smooth=True)
    wings = []
    for s in (-1, 1):
        wv, wf = uv_sphere(Vector((0.0, 0.0, 0.0)), 1.0, seg=48, rings=24)
        out = []
        for v in wv:
            x = v.x * s
            grow = 0.62 + 0.38 * (x + 1) / 2
            p = Vector((v.x * 0.33, v.y * 0.035, v.z * 0.125 * grow))
            p = Matrix.Rotation(math.radians(-7) * s, 3, "Y") @ p
            out.append(p + Vector((s * 0.66, 0.17, 2.04)))
        wings.append(_mesh(coll, f"samo_wing{s:+d}", [hl(v) for v in out], wf, SAMO, "yagyong.samo"))
    for ob in (band, dome, *wings):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "hat", "head", Z["hat"])

    # ── 팔: 소매는 몸 옆으로 늘어지고 아래팔만 앞 가운데로 모여 서책 양옆을 낮게 받친다 ──
    # 서책 좌표계: 표지가 보는 쪽(임금)을 향하고 위로 조금 젖힌다. 두 손은 서책 양 끝을 반쯤 드러나게 쥔다(시트).
    book_c = Vector((-0.09, -0.66, 0.385))
    face_dir = (Vector((0, -1, 0)) * 0.25 + TO_CAMERA * 0.75).normalized()
    n_ax = (face_dir * math.cos(math.radians(14)) + Vector((0, 0, 1)) * math.sin(math.radians(14))).normalized()
    u_ax = Vector((0, 0, 1)).cross(n_ax).normalized()        # 표지 가로(화면 오른쪽 쪽)
    if u_ax.dot(SCREEN_RIGHT) < 0:
        u_ax = -u_ax
    v_ax = n_ax.cross(u_ax).normalized()
    if v_ax.z < 0:
        v_ax = -v_ax
    BW2, BH2, BT = 0.24, 0.135, 0.04                         # 반폭·반높이·반두께

    def bp(u, v, d):
        return book_c + u_ax * u + v_ax * v + n_ax * d

    HAND = {N: bp(-(BW2 + 0.015), -0.03, 0.02), -N: bp(BW2 + 0.015, -0.03, 0.02)}
    HAND_X = {s: HAND[s].x for s in (N, -N)}
    WRIST_BACK = 0.085      # 소맷부리는 손 뒤에서 끝난다(손이 소매 밖으로 드러남 — 시트)
    CUFF_SCALE = {N: 1.0, -N: 0.80}

    def sleeve_r(t):
        knots = [(0.0, 0.13), (0.45, 0.21), (0.80, 0.14), (1.0, 0.155)]
        for (t0, r0), (t1, r1) in zip(knots, knots[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                u = u * u * (3 - 2 * u)
                return r0 + (r1 - r0) * u
        return knots[-1][1]

    def wrist(side):
        low = Vector(((side * 0.46 + HAND_X[side]) / 2, -0.50, 0.37))
        return HAND[side] + (low - HAND[side]).normalized() * WRIST_BACK

    def arm_path(side):
        sh = Vector((side * 0.38, 0.03, 0.86))
        hx = HAND_X[side]
        return [sh, Vector((side * 0.51, 0.04, 0.68)), Vector((side * 0.52, -0.10, 0.48)),
                Vector((side * 0.46, -0.30, 0.37)), Vector(((side * 0.46 + hx) / 2, -0.50, 0.37)),
                wrist(side)]

    path_f = arm_path(N)
    pv_front = sc.pivot_empty(NAME, "armFront", tuple(path_f[0]), parent=waist)
    tv, tf, _ = tube(path_f, sleeve_r, n=56, seg=40, cap_start=True, cap_end=True, round_start=True)
    sleeve_f = _mesh(coll, "arm_front_sleeve", tv, tf, SLEEVE, "yagyong.sleeve", smooth="sides")
    sc.parent_keep(sleeve_f, pv_front)
    sc.register_part(sleeve_f, "arm_front", "armFront", Z["arm_front"])
    # 손은 서책 끝을 앞에서 감싸 쥔다: 소매 안으로 파묻히지 않게 서책 위 레이어의 따로 파츠(시트도 손이 서책 위)
    hand_f_c = bp(-(BW2 - 0.02), -0.035, BT + 0.03)
    hv2, hf2 = uv_sphere(hand_f_c, 0.068, (1.0, 1.0, 0.92), seg=32, rings=16)
    hand_f = _mesh(coll, "arm_front_hand", hv2, hf2, SKIN, "yagyong.skin")
    sc.parent_keep(hand_f, pv_front)
    sc.register_part(hand_f, "hand_front", "armFront", Z["hand_front"])

    path_b = arm_path(-N)
    pv_back = sc.pivot_empty(NAME, "armBack", tuple(path_b[0]), parent=waist)
    K0 = 0.74
    _, _, tpts_b = tube(path_b, sleeve_r, n=56, seg=40)

    def back_r(t):
        u = min(1.0, max(0.0, (t - 0.70) / 0.10))
        return sleeve_r(t) * (1 - 0.18 * u * u * (3 - 2 * u))

    upper = [p for k, p in enumerate(tpts_b) if k / (len(tpts_b) - 1) <= 0.92]
    tv, tf, _ = tube(upper, lambda t: back_r(0.92 * t), n=48, seg=40, cap_start=True, cap_end=True,
                     round_start=True)
    sleeve_b = _mesh(coll, "arm_back_sleeve", tv, tf, SLEEVE, "yagyong.sleeve", smooth="sides")
    sc.parent_keep(sleeve_b, pv_back)
    sc.register_part(sleeve_b, "arm_back", "armBack", Z["arm_back"])
    sub = [p for k, p in enumerate(tpts_b) if k / (len(tpts_b) - 1) >= K0]
    cv3, cf3, _ = tube(sub, lambda t: sleeve_r(K0 + (1 - K0) * t) * (1 - (1 - CUFF_SCALE[-N]) * t), n=32,
                       seg=40, cap_start=True, cap_end=True, round_start=True)
    cuff = _mesh(coll, "arm_back_cuff_sleeve", cv3, cf3, SLEEVE, "yagyong.sleeve", smooth="sides")
    sc.parent_keep(cuff, pv_back)
    sc.register_part(cuff, "arm_back_cuff", "armBack", Z["arm_back_cuff"])
    hand_b_c = bp(BW2 - 0.02, -0.035, BT + 0.03)
    hv3, hf3 = uv_sphere(hand_b_c, 0.064, (1.0, 1.0, 0.92), seg=32, rings=16)
    hand_b = _mesh(coll, "arm_back_hand", hv3, hf3, SKIN, "yagyong.skin")
    sc.parent_keep(hand_b, pv_back)
    sc.register_part(hand_b, "hand_back", "armBack", Z["hand_back"])

    # ── 소품: 서책(두 손 앞, 표지가 보는 쪽을 향함) + 붓(먼 손이 서책 옆에 세워 쥠) ──
    pv_prop = sc.pivot_empty(NAME, "prop", tuple(HAND[N]), parent=pv_front)
    # 앞 표지는 실 매는 쪽(왼쪽) 세로줄에서 둘로 나눈다(edge mark = 장정선). 표지 테두리도 edge mark —
    # 표지와 옆면 사이 모서리는 실루엣이 아니라 선이 안 생긴다.
    SPINE = -BW2 + 0.07
    xs = (-BW2, SPINE, BW2)
    fv = [bp(x, y, BT) for y in (-BH2, BH2) for x in xs]          # 0..2 아래, 3..5 위
    bk = [bp(x, y, -BT) for y in (-BH2, BH2) for x in (-BW2, BW2)]  # 6,7 아래, 8,9 위
    verts = fv + bk
    faces = [(0, 1, 4, 3), (1, 2, 5, 4),                           # 앞 표지
             (7, 6, 8, 9),                                         # 뒤 표지
             (3, 4, 5, 9, 8), (0, 6, 7, 2, 1),                     # 위·아래 옆면(책머리·책꼬리)
             (0, 3, 8, 6), (2, 7, 9, 5)]                           # 왼·오른 옆면
    book_marks = [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (2, 5), (1, 4)]
    book = _mesh(coll, "book_cover", verts, faces, BOOK, "yagyong.book", smooth=False, marks=book_marks)
    # 제첨(제목 종이): 표지 가운데 얇은 흰 띠(시트)
    LW, LH = 0.075, 0.032
    lc = (0.03, 0.01)
    lv = [bp(lc[0] + du * LW, lc[1] + dv * LH, BT + dd) for dd in (0.004, 0.012)
          for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    lf = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    label = _mesh(coll, "book_label", lv, lf, PAPER, "yagyong.paper", smooth=False)
    for ob in (book, label):
        sc.parent_keep(ob, pv_prop)
        sc.register_part(ob, "book", "prop", Z["book"])

    # 붓: 먼 손(서책 먼 끝) 옆에서 위·바깥으로 비스듬히. 붓대(갈색) + 먹 묻은 붓촉(먹색, 끝이 뾰족)
    b_dir = (SCREEN_RIGHT * 0.20 + Vector((0, 0, 1)) * 0.98).normalized()
    b0 = HAND[-N] + n_ax * 0.05 + b_dir * -0.08
    BL, TIP = 0.42, 0.10
    sv2, sf2, _ = tube([b0, b0 + b_dir * BL], lambda t: 0.036, n=8, seg=24, round_start=False)
    shaft = _mesh(coll, "brush_shaft", sv2, sf2, BRUSH, "yagyong.brush", smooth="sides")
    t0 = b0 + b_dir * BL
    tv2, tf2, _ = tube([t0, t0 + b_dir * TIP], lambda t: 0.040 * (1 - t) ** 0.8 + 0.004, n=10, seg=24,
                       round_start=False)
    tip = _mesh(coll, "brush_tip", tv2, tf2, sc.INK, "yagyong.brush_ink", smooth="sides")
    for ob in (shaft, tip):
        sc.parent_keep(ob, pv_prop)
        sc.register_part(ob, "brush", "prop", Z["brush"])

    # ── 공수 포즈 등록(국궁) ───────────────────────────
    sc.register_bow(waist, [
        (pv_front, tuple(pv_front.location), (math.radians(-20), 0.0, math.radians(12) * N)),
        (pv_back, tuple(pv_back.location), (math.radians(-20), 0.0, math.radians(-12) * N)),
    ])

    # ── 얼굴(face_ink: Freestyle 제외, 그룹 head) ──────
    build_face(head, HEAD_C, HEAD_R, yaw, Z, h_px, BLUSH)
    return root
