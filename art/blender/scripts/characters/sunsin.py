"""이순신(reviewer-sunsin) — 두정갑(#5F80A8, 관문 2 결정 · 먹선 대비 4.37) + 투구(금 테·골, 붉은 술, 드림) +
칼집에 꽂힌 칼. 반려용 두루마리·朱 도장·인영은 기본 숨김 파츠(CSS role scroll·seal·seal-mark).
관문 2 승인 시트(managers-sheet.svg 세 번째)를 3D 단색·먹선으로 옮긴다. 차분하고 결연한 얼굴(눈썹 안쪽을 낮춤,
볼터치 없음). facing left — 장영실과 같은 거울 구성(카메라 yaw +35°, scaleX(-1) 아님).

품위(CLAUDE.md 성역): 슬랩스틱·과장 없음. 두 손은 몸 앞 가운데 낮은 곳에서 가지런히 모은다(팔짱처럼 읽히지
않게 소매는 몸 옆으로 늘어뜨리고 아래팔만 앞 가운데로 — Task 14 교훈). 칼은 칼집에 꽂혀 허리에 찬 채이고 손이
닿지 않는다. 칼은 그룹 body(어떤 파츠 그룹 애니메이션에도 속하지 않음): 칼집 뒤쪽은 가까운 소매 밑을 지나고
(sword_back), 칼자루·코등이는 소매 앞으로 나온다(sword_front) — 엇갈림은 앞뒤 분리(§5.2 규칙 4).
광화문 동상·표준영정·박물관 그림의 포즈·얼굴을 따르지 않는다(매니저 공통 얼굴 + 가지런히 모은 손).

계층:
  root(rig_root) → pivot.body(발) → 갑옷 몸통(징·금 테·목둘레) · 띠 · 칼(뒤·앞)
                 → bow_waist(허리) → pivot.head(목) → 머리·귀·코 / 투구 / 드림(머리 뒤) / 얼굴(face_ink)
                                   → pivot.armFront(가까운 어깨) → 앞 소매·손 / 도장(role seal)
                                   → pivot.armBack(먼 어깨) → 뒤 소매(몸 뒤) + 뒤 소맷부리·손(몸 앞)
                                   → pivot.prop(두루마리 아래 가운데) → 두루마리(role scroll) · 인영(role seal-mark)
인물 앞 = 로컬 -Y. 가까운 쪽 = 로컬 +X(화면 오른쪽).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import scene_common as sc  # noqa: E402
from characters._common import build_face, cylinder, lathe, tube, uv_sphere  # noqa: E402
from characters._common import mesh as _mesh  # noqa: E402

NAME = "reviewer-sunsin"
FACING = "left"

ARMOR = "#5F80A8"        # 관문 2 결정
SLEEVE = "#516e90"       # 시트 소매(한 톤 짙게)
GOLD = "#d8b13a"         # 징·목둘레·코등이·술 받침(금속)
GOLD_DARK = "#b98a2e"    # 판 테두리·투구 테·골(금속)
BELT = "#7a2a22"         # 시트 띠
SKIN = "#f6d9b4"
TASSEL = "#b5302a"       # 붉은 술(朱)
VERMILION = "#b5302a"    # 인영·도장 손잡이(朱)
SCABBARD = "#3b2a1f"     # 시트 칼집
GRIP = "#5a3a26"         # 시트 칼자루
WOOD = "#8a5a2e"         # 시트 두루마리 축·도장 몸
PAPER = "#f4ecd8"

# postprocess 화풍 검사용(meta.json 으로 넘긴다). 외곽 채움색: 갑옷 몸통(첫째) · 소매 · 판 테두리 · 금속.
# 모두 먹선과 대비 2.5 이상(postprocess 가 단언) — 먹에 가까운 색(칼집·칼자루·띠)은 넣지 않는다.
OUTLINE_FILLS = [(ARMOR, "armor"), (SLEEVE, "sleeve"), (GOLD_DARK, "rim"), (GOLD, "metal")]
BODY_COLORS = [ARMOR, sc.INK, GOLD, GOLD_DARK]

N = 1.0                                 # 가까운 쪽 부호(+X)
HEAD_YAW = math.radians(13.0)

# 파츠 z(유일). 뒤 → 앞
Z = {"arm_back": 5, "body": 10, "hem": 11, "belt": 12, "sword_back": 13, "arm_back_cuff": 15, "hat_back": 18, "head": 20,
     "eyes_open": 22, "eyes_closed": 23, "eyes_happy": 24, "brows": 25, "mouth": 26, "mouth_open": 27,
     "hat": 30, "arm_front": 40, "sword_front": 42, "reject_scroll": 50, "seal_mark": 52, "seal": 55}

BODY_RY = 0.80

_YAW = math.radians(sc.YAW_DEG)
SCREEN_RIGHT = Vector((math.cos(_YAW), math.sin(_YAW), 0.0))
TO_CAMERA = Vector((math.sin(_YAW), -math.cos(_YAW), 0.0))


def paint(ob, faces, hexc, mat_name):
    """메시의 일부 면에 두 번째 단색 머티리얼을 칠한다(선 없이 색만 바뀐다 — 재질 경계는 Freestyle 선이 아니다)."""
    me = ob.data
    me.materials.append(sc.flat(mat_name, hexc))
    k = len(me.materials) - 1
    for f in faces:
        me.polygons[f].material_index = k


def build(collection):
    coll = collection
    h_px = sc.H_PX

    root = bpy.data.objects.new("root", None)
    coll.objects.link(root)
    root["rig_root"] = True

    pv_body = sc.pivot_empty(NAME, "body", (0.0, 0.0, 0.0), parent=root)

    # ── 몸통: 두정갑(정도전·장영실과 같은 돌림체 비례, 밑단은 조금 더 벌어짐) ──
    knots = [(0.00, 0.62), (0.07, 0.63), (0.30, 0.61), (0.50, 0.58), (0.66, 0.53), (0.78, 0.47),
             (0.87, 0.39), (0.94, 0.29), (0.99, 0.18), (1.02, 0.08)]
    # 징·금 테를 선 없이 '면 칠'로 넣으려고 촘촘한 돌림체를 쓴다(따로 붙인 징 메시는 안쪽 실루엣 선이 먹 고리로
    # 둘러 128px 에서 먹 점이 되고, 몸통 색 비율도 무너진다). 모양은 같은 꺾은선 단면.
    profile = []
    for (z0, r0), (z1, r1) in zip(knots, knots[1:]):
        steps = max(1, round((z1 - z0) / 0.01))
        profile += [(z0 + (z1 - z0) * k / steps, r0 + (r1 - r0) * k / steps) for k in range(steps)]
    profile.append(knots[-1])
    SEG = 288
    rv, rf, ring = lathe(profile, seg=SEG, ry=BODY_RY)
    COLLAR_Z = 0.90                   # 이 위(목 아래 테 ~ 맨 위)는 금 목둘레 테
    # 앞 여밈선은 긋지 않는다: 안쪽 선(먹 80%)은 몸통 색 비율 검사에서 바탕색으로 세지 않아 가슴까지 그으면
    # color_share 가 0.86 으로 떨어진다(실측). 앞 가운데는 여밈 양쪽 징 두 줄 사이 틈과 띠 처짐으로 읽힌다.
    armor = _mesh(coll, "armor", rv, rf, ARMOR, "sunsin.armor", smooth="sides")

    def surface(a, z, lift=0.012):
        for (z0, r0), (z1, r1) in zip(knots, knots[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                break
        else:
            r = knots[-1][1]
        p = Vector(((r + lift) * math.sin(a), -(r + lift) * BODY_RY * math.cos(a), z))
        nrm = Vector((math.sin(a), -math.cos(a) / BODY_RY, 0.0)).normalized()
        return p, nrm

    # 징(금): 가슴 두 줄 × 여밈 양쪽 두 칸, 치마 한 줄(띠와 밑단 테 사이) + 목둘레 테(금).
    STUD_R = 0.040
    spots = [(z, s * d) for z in (0.80, 0.66) for s in (-1, 1) for d in (17, 36)]
    spots += [(0.155, d) for d in (-36, -12, 12, 36, 60)]
    stud_pts = [surface(math.radians(d), z, 0.0)[0] for z, d in spots]
    gold_f = []
    for i in range(len(profile) - 1):
        zc = (profile[i][0] + profile[i + 1][0]) / 2
        for j in range(SEG):
            f = i * SEG + j
            if zc >= COLLAR_Z:
                gold_f.append(f)
            else:
                pc = surface(2 * math.pi * (j + 0.5) / SEG, zc, 0.0)[0]
                if any((pc - q).length < STUD_R for q in stud_pts):
                    gold_f.append(f)
    paint(armor, gold_f, GOLD, "sunsin.gold")
    sc.parent_keep(armor, pv_body)
    sc.register_part(armor, "body", "body", Z["body"])

    # 띠(짙은 붉은 갈색, 시트): 보이는 앞쪽 반만. 처짐 중심은 카메라 쪽
    bv, bf = [], []
    A0, A1, NB = math.radians(-58), math.radians(128), 48
    SAG_C = math.radians(35) * N
    BELT_Z, BELT_H = 0.30, 0.08
    for k in range(NB + 1):
        a = A0 + (A1 - A0) * k / NB
        sag = -0.04 * math.cos(a - SAG_C) ** 2 if abs(a - SAG_C) < math.pi / 2 else 0.0
        for dz, lift in ((-BELT_H / 2, 0.022), (BELT_H / 2, 0.022)):
            bv.append(surface(a, BELT_Z + sag + dz, lift)[0])
        for dz in (BELT_H / 2, -BELT_H / 2):
            bv.append(surface(a, BELT_Z + sag + dz, -0.02)[0])
    for k in range(NB):
        b0, b1 = 4 * k, 4 * (k + 1)
        for q in range(4):
            bf.append((b0 + q, b0 + (q + 1) % 4, b1 + (q + 1) % 4, b1 + q))
    bf.append((3, 2, 1, 0))
    bf.append(tuple(4 * NB + q for q in range(4)))
    belt = _mesh(coll, "belt", bv, bf, BELT, "sunsin.belt", smooth=False)
    sc.parent_keep(belt, pv_body)
    sc.register_part(belt, "belt", "body", Z["belt"])

    # 밑단 금 테(판 테두리): 몸통 밑단을 두른 띠. 몸통 면 칠로 넣으면 경계 한 줄이 몸통 색 비율을 깎고,
    # 시트도 밑단 테를 먹선으로 두른 띠로 그렸다 → 띠처럼 따로 파츠(hem, 그룹 body)
    HEM_H = 0.10
    # 띠처럼 보이는 앞쪽 반만(단독 렌더에는 몸통이 없어 뒤 반이 비쳐 보인다). 밑단은 몸통 밑단과 같은 높이
    hv0, hf0 = [], []
    for k in range(NB + 1):
        a = A0 + (A1 - A0) * k / NB
        for z, lift in ((0.0, 0.016), (HEM_H, 0.016), (HEM_H, -0.02), (0.0, -0.02)):
            hv0.append(surface(a, z, lift)[0])
    for k in range(NB):
        b0, b1 = 4 * k, 4 * (k + 1)
        for q in range(4):
            hf0.append((b0 + q, b0 + (q + 1) % 4, b1 + (q + 1) % 4, b1 + q))
    hf0.append((3, 2, 1, 0))
    hf0.append(tuple(4 * NB + q for q in range(4)))
    hem = _mesh(coll, "armor_hem", hv0, hf0, GOLD_DARK, "sunsin.gold_dark", smooth=False)
    sc.parent_keep(hem, pv_body)
    sc.register_part(hem, "hem", "body", Z["hem"])

    # ── 칼(칼집에 꽂힌 채, 가까운 허리): 칼자루는 앞 위, 칼집 끝은 뒤 아래 ──
    hilt_end = Vector((0.65, -0.33, 0.32))
    guard_c = Vector((0.66, -0.09, 0.26))
    tip = Vector((0.70, 0.62, 0.05))
    axis = (tip - guard_c).normalized()
    # 칼집: 끝으로 갈수록 조금 가늘어지는 튜브 + 금 띠 두 개(면 칠)
    SC_SEG, SC_N = 24, 40
    sv, sf, _ = tube([guard_c + axis * 0.03, guard_c + axis * 0.6, tip], lambda t: 0.040 - 0.008 * t,
                     n=SC_N, seg=SC_SEG, cap_start=True, cap_end=True, round_start=False)
    scab = _mesh(coll, "sword_scabbard", sv, sf, SCABBARD, "sunsin.scabbard", smooth="sides")
    bands = [k * SC_SEG + j for k in (5, 6, 19, 20) for j in range(SC_SEG)]
    paint(scab, bands, GOLD, "sunsin.gold")
    sc.parent_keep(scab, pv_body)
    sc.register_part(scab, "sword_back", "body", Z["sword_back"])
    # 코등이(금 원판) + 칼자루
    gv, gf = cylinder(guard_c, axis, 0.075, 0.014, seg=32)
    guard = _mesh(coll, "sword_guard", gv, gf, GOLD, "sunsin.gold", smooth="sides")
    hv, hf, _ = tube([guard_c - axis * 0.012, hilt_end], lambda t: 0.034, n=12, seg=24, round_start=False)
    grip = _mesh(coll, "sword_grip", hv, hf, GRIP, "sunsin.grip", smooth="sides")
    for ob in (guard, grip):
        sc.parent_keep(ob, pv_body)
        sc.register_part(ob, "sword_front", "body", Z["sword_front"])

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
    head = _mesh(coll, "head", [hl(v) for v in hv], hf, SKIN, "sunsin.skin")
    ev, ef = uv_sphere(HEAD_C + Vector((0.635 * N, 0.06, -0.08)), 1.0, (0.10, 0.13, 0.17), seg=32, rings=16)
    ear = _mesh(coll, "ear", [hl(v) for v in ev], ef, SKIN, "sunsin.skin")
    for ob in (head, ear):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "head", "head", Z["head"])

    # ── 투구: 금 테(이마) + 둥근 모체(골 = 짙은 금 면 칠) + 금 받침 + 붉은 술 ──
    tv, tf, _ = lathe([(1.765, 0.635), (1.80, 0.645), (1.87, 0.635), (1.90, 0.62)], seg=72, ry=1.0)
    brim = _mesh(coll, "helmet_brim", [hl(v) for v in tv], tf, GOLD_DARK, "sunsin.gold_dark", smooth="sides")
    DSEG = 96
    prof = [(1.88, 0.60)]
    for k in range(1, 15):
        a = math.pi / 2 * k / 14
        prof.append((1.88 + 0.44 * math.sin(a), 0.60 * math.cos(a) ** 0.85 + 0.0001))
    dv, df, _ = lathe(prof, seg=DSEG, ry=0.97, cap_bottom=True, cap_top=True)
    dv = [v + Vector((0.0, 0.05, 0.0)) for v in dv]
    dome = _mesh(coll, "helmet_dome", [hl(v) for v in dv], df, ARMOR, "sunsin.armor", smooth=True)
    # 골: 앞 가운데와 ±40°, ±80° 의 세로 한 줄(위 끝 두 칸은 술 받침에 가려 비움)
    ribs = [round(d / 360 * DSEG) % DSEG for d in (0, 40, -40, 80, -80)]
    paint(dome, [i * DSEG + j for i in range(0, len(prof) - 3) for j in ribs], GOLD_DARK, "sunsin.gold_dark")
    top = hl(Vector((0.0, 0.05, 2.32)))
    kv, kf = cylinder(top + Vector((0, 0, 0.03)), (0, 0, 1), 0.035, 0.045, seg=24)
    stem = _mesh(coll, "helmet_stem", kv, kf, GOLD, "sunsin.gold", smooth="sides")
    # 술: 아래가 둥글고 위가 뾰족한 물방울(시트의 불꽃 모양), 살짝 뒤로 기움
    qprof = [(0.0, 0.0001)]
    for k in range(1, 13):
        u = k / 12
        qprof.append((0.20 * u, 0.072 * math.sin(math.pi * min(1.0, u * 1.25)) ** 0.8 * (1 - 0.35 * u)
                      + 0.0001))
    qprof.append((0.205, 0.0001))
    qv, qf, _ = lathe(qprof, seg=32, ry=1.0)
    lean = Matrix.Rotation(math.radians(-12), 3, "X")
    qv = [top + Vector((0, 0, 0.065)) + lean @ v for v in qv]
    tassel = _mesh(coll, "helmet_tassel", qv, qf, TASSEL, "sunsin.tassel")
    for ob in (brim, dome, stem, tassel):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "hat", "head", Z["hat"])

    # 드림(목 가리개): 테 밑에서 머리 옆·뒤로 늘어지는 얇은 판(얼굴 쪽은 열림). 머리 뒤 레이어
    GSEG = 72
    gprof = [(1.14, 0.80), (1.18, 0.79), (1.32, 0.76), (1.55, 0.71), (1.78, 0.66)]
    a0, a1 = math.radians(58), math.radians(302)
    gv2, gf2 = [], []
    for z, r in gprof:
        for j in range(GSEG + 1):
            a = a0 + (a1 - a0) * j / GSEG
            gv2.append(hl(Vector((r * math.sin(a), -r * math.cos(a) + 0.02, z))))
    for i in range(len(gprof) - 1):
        for j in range(GSEG):
            a = i * (GSEG + 1) + j
            gf2.append((a, a + 1, a + GSEG + 2, a + GSEG + 1))
    guard_flap = _mesh(coll, "helmet_drim", gv2, gf2, ARMOR, "sunsin.armor", smooth=True)
    # 드림 밑단 금 테(판 테두리)
    paint(guard_flap, [j for j in range(GSEG)], GOLD_DARK, "sunsin.gold_dark")
    sc.parent_keep(guard_flap, pv_head)
    sc.register_part(guard_flap, "hat_back", "head", Z["hat_back"])

    # ── 두 손: 몸 앞 가운데 낮은 곳에 가지런히 ─────────
    hands_c = Vector((0.32 * N, -0.58, 0.47))
    HAND_OFF = 0.085
    hand_pos = {s: hands_c + SCREEN_RIGHT * (HAND_OFF * s * N) for s in (-1, 1)}
    CUFF_SCALE = {N: 1.0, -N: 0.80}
    WRIST_BACK = 0.10

    def sleeve_r(t):
        knots = [(0.0, 0.13), (0.45, 0.21), (0.80, 0.14), (1.0, 0.155)]
        for (t0, r0), (t1, r1) in zip(knots, knots[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                u = u * u * (3 - 2 * u)
                return r0 + (r1 - r0) * u
        return knots[-1][1]

    def arm_path(side):
        sh = Vector((side * 0.38, 0.03, 0.86))
        hp = hand_pos[side]
        if side == N:
            # 가까운 소매: 몸 옆으로 늘어졌다가 완만하게 앞 가운데로 굽는다. 팔꿈치를 꺾지 않아 안쪽에 오목한 홈·선
            # 토막이 생기지 않고, 아래팔이 보는 쪽으로 짧아 보여 몸 앞을 가로지르지 않는다(팔짱처럼 안 읽힘)
            low = Vector((side * 0.40, -0.40, 0.42))
            hand = hp + (low - hp).normalized() * WRIST_BACK
            return [sh, Vector((side * 0.50, 0.02, 0.68)), Vector((side * 0.49, -0.20, 0.49)), low, hand]
        low = Vector((side * 0.45, -0.30, 0.41))
        hand = hp + (low - hp).normalized() * WRIST_BACK
        return [sh, Vector((side * 0.51, 0.04, 0.68)), Vector((side * 0.52, -0.10, 0.50)), low,
                Vector(((low.x + hand.x) / 2, (low.y + hand.y) / 2 - 0.04, (low.z + hand.z) / 2)), hand]

    path_f = arm_path(N)
    pv_front = sc.pivot_empty(NAME, "armFront", tuple(path_f[0]), parent=waist)
    tv, tf, _ = tube(path_f, sleeve_r, n=56, seg=40, cap_start=True, cap_end=True, round_start=True)
    sleeve_f = _mesh(coll, "arm_front_sleeve", tv, tf, SLEEVE, "sunsin.sleeve", smooth="sides")
    hv2, hf2 = uv_sphere(hand_pos[N], 0.075, seg=32, rings=16)
    hand_f = _mesh(coll, "arm_front_hand", hv2, hf2, SKIN, "sunsin.skin")
    for ob in (sleeve_f, hand_f):
        sc.parent_keep(ob, pv_front)
        sc.register_part(ob, "arm_front", "armFront", Z["arm_front"])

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
    sleeve_b = _mesh(coll, "arm_back_sleeve", tv, tf, SLEEVE, "sunsin.sleeve", smooth="sides")
    sc.parent_keep(sleeve_b, pv_back)
    sc.register_part(sleeve_b, "arm_back", "armBack", Z["arm_back"])
    sub = [p for k, p in enumerate(tpts_b) if k / (len(tpts_b) - 1) >= K0]
    cv3, cf3, _ = tube(sub, lambda t: sleeve_r(K0 + (1 - K0) * t) * (1 - (1 - CUFF_SCALE[-N]) * t), n=32,
                       seg=40, cap_start=True, cap_end=True, round_start=True)
    cuff = _mesh(coll, "arm_back_cuff_sleeve", cv3, cf3, SLEEVE, "sunsin.sleeve", smooth="sides")
    hv3, hf3 = uv_sphere(hand_pos[-N], 0.075, seg=32, rings=16)
    hand_b = _mesh(coll, "arm_back_hand", hv3, hf3, SKIN, "sunsin.skin")
    for ob in (cuff, hand_b):
        sc.parent_keep(ob, pv_back)
        sc.register_part(ob, "arm_back_cuff", "armBack", Z["arm_back_cuff"])

    # ── 반려 두루마리(기본 숨김): 모은 두 손 바로 위, 가슴 앞에 펼쳐 보는 이(임금)에게 보인다 ──
    PW, PH = 0.24, 0.21                        # 종이 반폭·반높이
    scroll_c = hands_c + Vector((0.0, -0.10, 0.30))
    u_ax = SCREEN_RIGHT                        # 종이 가로(화면 오른쪽)
    n_ax = (TO_CAMERA * math.cos(math.radians(12)) + Vector((0, 0, 1)) * math.sin(math.radians(12))).normalized()
    v_ax = n_ax.cross(u_ax).normalized()       # 종이 세로(위)
    if v_ax.z < 0:
        v_ax = -v_ax

    def pp(u, v, d=0.0):
        return scroll_c + u_ax * u + v_ax * v + n_ax * d

    pv_prop = sc.pivot_empty(NAME, "prop", tuple(pp(0.0, -PH)), parent=waist)
    COLS, ROWS = 8, 8
    pv3, pf3 = [], []
    for i in range(ROWS + 1):
        for j in range(COLS + 1):
            pv3.append(pp(-PW + 2 * PW * j / COLS, -PH + 2 * PH * i / ROWS))
    for i in range(ROWS):
        for j in range(COLS):
            a = i * (COLS + 1) + j
            pf3.append((a, a + 1, a + COLS + 2, a + COLS + 1))
    # 글줄: 왼쪽 세 줄(세로, 시트처럼 길이가 다르게) — 안쪽 선(edge mark)
    text = []
    for col, (r0, r1) in ((2, (2, 7)), (3, (3, 7)), (4, (4, 7))):
        text += [(i * (COLS + 1) + col, (i + 1) * (COLS + 1) + col) for i in range(r0, r1)]
    paper = _mesh(coll, "scroll_paper", pv3, pf3, PAPER, "sunsin.paper", smooth=False, marks=text)
    rods = []
    for v in (-PH, PH):
        rv2, rf2 = cylinder(pp(0.0, v, 0.012), u_ax, 0.036, PW + 0.045, seg=24)
        rods.append(_mesh(coll, f"scroll_rod{'+' if v > 0 else '-'}", rv2, rf2, WOOD, "sunsin.wood",
                          smooth="sides"))
    for ob in (paper, *rods):
        sc.parent_keep(ob, pv_prop)
        sc.register_part(ob, "reject_scroll", "prop", Z["reject_scroll"], role="scroll")

    # 인영(朱): 종이 오른쪽 아래 네모(얇은 판)
    MARK = 0.075
    mark_c = (PW * 0.22, -PH * 0.38)
    mv, mf = [], []
    for d in (0.004, 0.010):
        for du, dv_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            mv.append(pp(mark_c[0] + du * MARK, mark_c[1] + dv_ * MARK, d))
    mf = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    mark = _mesh(coll, "seal_mark", mv, mf, VERMILION, "sunsin.vermilion", smooth=False)
    sc.parent_keep(mark, pv_prop)
    sc.register_part(mark, "seal_mark", "prop", Z["seal_mark"], role="seal-mark")

    # 도장(기본 숨김, 그룹 armFront): 인영 자리에 세워 찍는 금빛 관인 몸 + 朱 손잡이
    s_axis = (n_ax * 0.45 + Vector((0, 0, 1)) * 0.89).normalized()
    s_base = pp(mark_c[0], mark_c[1] - MARK * 0.3, 0.06)
    bv2, bf2 = cylinder(s_base + s_axis * 0.05, s_axis, 0.10, 0.05, seg=4)
    rot4 = Matrix.Rotation(math.radians(45), 3, s_axis)
    bv2 = [s_base + s_axis * 0.05 + rot4 @ (Vector(v) - (s_base + s_axis * 0.05)) for v in bv2]
    stamp = _mesh(coll, "seal_block", bv2, bf2, GOLD, "sunsin.gold", smooth=False)
    kv2, kf2 = uv_sphere(s_base + s_axis * 0.16, 0.06, (1.0, 1.0, 1.0), seg=24, rings=12)
    knob = _mesh(coll, "seal_knob", kv2, kf2, VERMILION, "sunsin.vermilion")
    for ob in (stamp, knob):
        sc.parent_keep(ob, pv_front)
        sc.register_part(ob, "seal", "armFront", Z["seal"], role="seal")

    # ── 공수 포즈 등록(국궁) ───────────────────────────
    sc.register_bow(waist, [
        (pv_front, tuple(pv_front.location), (math.radians(-20), 0.0, math.radians(12) * N)),
        (pv_back, tuple(pv_back.location), (math.radians(-20), 0.0, math.radians(-12) * N)),
    ])

    # ── 얼굴: 눈썹 안쪽을 낮춰 결연하게, 볼터치 없음 ────
    build_face(head, HEAD_C, HEAD_R, yaw, Z, h_px, None, nose_sign=-1.0, brow_lat=(0.012, 0.042))
    return root
