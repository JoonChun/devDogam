"""장영실(implementer-yeongsil) — 사모 + 흉배 없는 단령(#B8651E, 소매는 한 톤 짙은 #9e5619) + 앙부일구.
관문 2 승인 시트(managers-sheet.svg 두 번째)를 3D 단색·먹선으로 옮긴다. 2~2.5등신, 차분하고 집중한 얼굴
(정도전과 같은 얼굴 파츠 구성). facing left — 정도전의 좌우 거울(카메라 yaw +35°, scaleX(-1) 아님).

계층(대기 자세 = 앙부일구를 몸 앞 가운데에 낮게 받쳐 든 자세):
  root(rig_root) → pivot.body(발) → 단령 몸통·깃·각대
                 → bow_waist(허리, 국궁) → pivot.head(목) → 머리·귀·코 / 사모 / 얼굴(face_ink)
                                         → pivot.armFront(가까운 어깨) → 앞 소매·손 → pivot.prop(손) → 앙부일구
                                         → pivot.armBack(먼 어깨) → 뒤 소매(몸 뒤) + 뒤 소맷부리·손(몸 앞)
인물 앞 = 로컬 -Y. facing left 카메라(yaw +35°)에서 가까운 쪽 = 인물 왼쪽 = 로컬 +X(화면 오른쪽).

3/4 방향감(관문 2 보강): 정도전과 같은 방법을 좌우로 뒤집어 쓴다 — 납작한 타원 몸통, 깃 V·각대 처짐·두 손·
소품을 몸 앞(-Y)에, 사모 모체는 뒤로 물리고 날개는 앞뒤로 얇게, 머리는 몸보다 HEAD_YAW 만큼 화면 쪽으로.

앙부일구(관문 2 보강: 그냥 그릇이 아니라 해시계로 읽히게): 반구 솥(바깥 짙은 금, 테두리 윗면·안쪽 밝은 금) +
안쪽의 시각선·절기선(먹 커브) + 테두리에서 가운데로 뻗은 영침(먹 커브) + 받침 네 다리와 십자 받침대.
보는 쪽(임금)으로 TILT 만큼 기울여 들어 솥 안쪽의 선이 보이게 한다. 두 손은 솥 양옆을 받친다(팔짱처럼
읽히지 않게 소매는 몸 옆으로 늘어뜨리고 아래팔만 앞 가운데로 모은다 — Task 14 교훈).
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

NAME = "implementer-yeongsil"
FACING = "left"

ROBE = "#B8651E"
SLEEVE = "#9e5619"
COLLAR = "#f4ecd8"
SKIN = "#f6d9b4"
SAMO = "#221a14"
GOLD = "#d8b13a"
GOLD_DARK = "#b98a2e"
BLUSH = "#e88f7e"

# postprocess 화풍 검사용(meta.json 으로 넘긴다). 몸통 중간 줄의 실루엣은 한 톤 짙은 소매라 소매색도 외곽 채움색.
OUTLINE_FILLS = [(ROBE, "robe"), (SLEEVE, "sleeve")]
BODY_COLORS = [ROBE, COLLAR, sc.INK]

N = 1.0                                 # 가까운 쪽 부호(+X). 정도전은 -1
HEAD_YAW = math.radians(13.0)           # 정도전 -13° 의 거울

# 파츠 z(유일). 뒤 → 앞
Z = {"arm_back": 5, "body": 10, "belt": 12, "arm_back_cuff": 15, "head": 20, "blush": 21, "eyes_open": 22,
     "eyes_closed": 23, "eyes_happy": 24, "brows": 25, "mouth": 26, "mouth_open": 27, "hat": 30,
     "arm_front": 40, "angbu": 45}

BODY_RY = 0.80

# 카메라(facing left, yaw +35°) 기준 방향: 화면 오른쪽, 카메라 쪽 수평 방향
_YAW = math.radians(sc.YAW_DEG)
SCREEN_RIGHT = Vector((math.cos(_YAW), math.sin(_YAW), 0.0))
TO_CAMERA = Vector((math.sin(_YAW), -math.cos(_YAW), 0.0))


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
    robe = _mesh(coll, "robe", rv, rf, ROBE, "yeongsil.robe", smooth="sides", marks=marks)

    def robe_surface(a, z, lift=0.012):
        for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                break
        else:
            r = profile[-1][1]
        return Vector(((r + lift) * math.sin(a), -(r + lift) * BODY_RY * math.cos(a), z))

    # 흰 깃 V: 여밈 쪽으로 약간 기운다(정도전의 거울)
    cv, cf = [], []
    ROWS, COLS = 8, 10
    Z_TOP, Z_APEX = 0.985, 0.70
    for i in range(ROWS + 1):
        t = i / ROWS
        z = Z_TOP + (Z_APEX - Z_TOP) * t
        half = 0.50 * (1 - t) + 0.001
        mid = 0.02 * N * t
        for j in range(COLS + 1):
            a = mid - half + 2 * half * j / COLS
            cv.append(robe_surface(a, z, 0.010))
    for i in range(ROWS):
        for j in range(COLS):
            a = i * (COLS + 1) + j
            cf.append((a, a + COLS + 1, a + COLS + 2, a + 1))
    collar = _mesh(coll, "collar", cv, cf, COLLAR, "yeongsil.collar")
    for ob in (robe, collar):
        sc.parent_keep(ob, pv_body)
        sc.register_part(ob, "body", "body", Z["body"])

    # 각대(짙은 금, 시트 #b98a2e): 보이는 앞쪽 반만. 처짐 중심은 카메라 쪽(+35°)
    bv, bf = [], []
    A0, A1, NB = math.radians(-58), math.radians(128), 48
    SAG_C = math.radians(35) * N
    BELT_Z, BELT_H = 0.27, 0.085
    for k in range(NB + 1):
        a = A0 + (A1 - A0) * k / NB
        sag = -0.05 * math.cos(a - SAG_C) ** 2 if abs(a - SAG_C) < math.pi / 2 else 0.0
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
    belt = _mesh(coll, "belt", bv, bf, GOLD_DARK, "yeongsil.gold_dark", smooth=False)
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
    head = _mesh(coll, "head", [hl(v) for v in hv], hf, SKIN, "yeongsil.skin")
    ev, ef = uv_sphere(HEAD_C + Vector((0.635 * N, 0.06, -0.08)), 1.0, (0.10, 0.13, 0.17), seg=32, rings=16)
    ear = _mesh(coll, "ear", [hl(v) for v in ev], ef, SKIN, "yeongsil.skin")
    for ob in (head, ear):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "head", "head", Z["head"])

    # ── 사모(정도전과 같은 모양) ────────────────────────
    sv, sf, sring = lathe([(1.765, 0.625), (1.80, 0.63), (1.93, 0.60), (1.97, 0.585)], seg=72, ry=1.0)
    band_marks = [(sring(3, j), sring(3, j + 1)) for j in range(72)]
    band = _mesh(coll, "samo_band", [hl(v) for v in sv], sf, SAMO, "yeongsil.samo", smooth="sides",
                 marks=band_marks)
    prof = [(1.95, 0.53)]
    for k in range(13):
        a = math.pi / 2 * k / 12
        prof.append((2.08 + 0.36 * math.sin(a), 0.51 * math.cos(a) ** 0.9))
    dv, df, _ = lathe(prof, seg=72, ry=0.96, cap_bottom=True, cap_top=False)
    dv = [v + Vector((0.0, 0.06, 0.0)) for v in dv]
    dome = _mesh(coll, "samo_dome", [hl(v) for v in dv], df, SAMO, "yeongsil.samo", smooth=True)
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
        wings.append(_mesh(coll, f"samo_wing{s:+d}", [hl(v) for v in out], wf, SAMO, "yeongsil.samo"))
    for ob in (band, dome, *wings):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "hat", "head", Z["hat"])

    # ── 앙부일구 자리와 두 손 ───────────────────────────
    BOWL_R = 0.22
    BOWL_TH = 0.028                       # 테두리 두께
    TILT = math.radians(20.0)             # 보는 쪽으로 기울임(솥 안이 보이게)
    bowl_c = Vector((0.30 * N, -0.62, 0.66))   # 테두리 면 가운데(= 반구 중심)
    tilt = Matrix.Rotation(TILT, 3, Vector((0, 0, 1)).cross(TO_CAMERA).normalized())

    def bw(v):
        """솥 로컬(테두리 가운데 원점, 위 +Z) → 몸 좌표."""
        return bowl_c + tilt @ Vector(v)

    HAND_OFF = 0.225
    HAND_DZ = -0.10
    hand_pos = {s: bowl_c + SCREEN_RIGHT * (HAND_OFF * s * N) + Vector((0, 0.02, HAND_DZ)) for s in (-1, 1)}
    CUFF_SCALE = {N: 1.0, -N: 0.80}
    WRIST_BACK = 0.13

    def sleeve_r(t):
        knots = [(0.0, 0.13), (0.45, 0.21), (0.80, 0.14), (1.0, 0.155)]
        for (t0, r0), (t1, r1) in zip(knots, knots[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                u = u * u * (3 - 2 * u)
                return r0 + (r1 - r0) * u
        return knots[-1][1]

    def arm_path(side):
        # 소매는 몸 옆(조금 뒤)으로 곧게 늘어지고, 아래팔만 각대 바로 위에서 앞 가운데로 모여 솥 옆을 받친다.
        sh = Vector((side * 0.38, 0.03, 0.86))
        hp = hand_pos[side]
        low = Vector((side * 0.45, -0.30, 0.41))
        # 소맷부리 끝(손목)은 손에서 팔꿈치 쪽으로 WRIST_BACK 만큼 물린다 — 손이 소매에 묻히지 않고 솥 옆에 드러나게
        hand = hp + (low - hp).normalized() * WRIST_BACK
        return [sh, Vector((side * 0.51, 0.04, 0.68)), Vector((side * 0.52, -0.10, 0.50)), low,
                Vector(((low.x + hand.x) / 2, (low.y + hand.y) / 2 - 0.04, (low.z + hand.z) / 2)), hand]

    # 앞팔(인물 왼쪽 +X, 카메라 쪽)
    path_f = arm_path(N)
    pv_front = sc.pivot_empty(NAME, "armFront", tuple(path_f[0]), parent=waist)
    tv, tf, _ = tube(path_f, sleeve_r, n=56, seg=40, cap_start=True, cap_end=True, round_start=True)
    sleeve_f = _mesh(coll, "arm_front_sleeve", tv, tf, SLEEVE, "yeongsil.sleeve", smooth="sides")
    hv2, hf2 = uv_sphere(hand_pos[N], 0.075, seg=32, rings=16)
    hand_f = _mesh(coll, "arm_front_hand", hv2, hf2, SKIN, "yeongsil.skin")
    for ob in (sleeve_f, hand_f):
        sc.parent_keep(ob, pv_front)
        sc.register_part(ob, "arm_front", "armFront", Z["arm_front"])

    # 뒤팔(인물 오른쪽 -X): 몸 뒤(arm_back, z 5) + 몸 앞 소맷부리·손(arm_back_cuff, z 15)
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
    sleeve_b = _mesh(coll, "arm_back_sleeve", tv, tf, SLEEVE, "yeongsil.sleeve", smooth="sides")
    sc.parent_keep(sleeve_b, pv_back)
    sc.register_part(sleeve_b, "arm_back", "armBack", Z["arm_back"])
    sub = [p for k, p in enumerate(tpts_b) if k / (len(tpts_b) - 1) >= K0]
    cv3, cf3, _ = tube(sub, lambda t: sleeve_r(K0 + (1 - K0) * t) * (1 - (1 - CUFF_SCALE[-N]) * t), n=32,
                       seg=40, cap_start=True, cap_end=True, round_start=True)
    cuff = _mesh(coll, "arm_back_cuff_sleeve", cv3, cf3, SLEEVE, "yeongsil.sleeve", smooth="sides")
    hv3, hf3 = uv_sphere(hand_pos[-N], 0.075, seg=32, rings=16)
    hand_b = _mesh(coll, "arm_back_hand", hv3, hf3, SKIN, "yeongsil.skin")
    for ob in (cuff, hand_b):
        sc.parent_keep(ob, pv_back)
        sc.register_part(ob, "arm_back_cuff", "armBack", Z["arm_back_cuff"])

    # ── 소품: 앙부일구 ─────────────────────────────────
    pv_prop = sc.pivot_empty(NAME, "prop", tuple(hand_pos[N]), parent=pv_front)
    R, Ri = BOWL_R, BOWL_R - BOWL_TH
    NPH = 18
    # 바깥 솥(짙은 금): 밑 → 테두리 바깥. 위는 열림(안쪽 메시와 테두리에서 만난다)
    outer_prof = [(-R * math.cos(math.radians(2 + 88 * k / NPH)), R * math.sin(math.radians(2 + 88 * k / NPH)))
                  for k in range(NPH + 1)]
    ov, of, _ = lathe(outer_prof, seg=64, cap_bottom=True, cap_top=False)
    bowl_out = _mesh(coll, "angbu_outer", [bw(v) for v in ov], of, GOLD_DARK, "yeongsil.gold_dark")
    # 테두리 윗면 + 안쪽 솥(밝은 금): 테두리 바깥 → 테두리 안 → 안쪽 반구 → 밑
    inner_prof = [(0.0, R), (0.0, Ri)] + [(-Ri * math.cos(math.radians(88 - 86 * k / NPH)),
                                           Ri * math.sin(math.radians(88 - 86 * k / NPH)))
                                          for k in range(NPH + 1)]
    iv, inf, iring = lathe(inner_prof, seg=64, cap_bottom=False, cap_top=True)
    # 안쪽 선은 Freestyle edge mark(안쪽 선 1.2%·H, 먹 80%)로 긋는다: 안쪽 테두리(솥 입) + 절기선(가로 고리 1) +
    # 시각선(보이는 뒤쪽 벽의 세로선 3). 보이지 않는 부분은 Freestyle 이 그리지 않는다.
    marks = [(iring(1, j), iring(1, j + 1)) for j in range(64)]
    i_season = 2 + 8                                   # φ ≈ 50°
    marks += [(iring(i_season, j), iring(i_season, j + 1)) for j in range(64)]
    back = tilt.inverted() @ (-TO_CAMERA)              # 솥 로컬에서 카메라 반대쪽(보이는 안쪽 벽)
    a_back = math.atan2(back.x, -back.y)               # lathe 각도(0 = -Y, 정점 = (sin a, -cos a))
    for az in (-40, 0, 40):
        j = round((a_back + math.radians(az)) / (2 * math.pi) * 64) % 64
        marks += [(iring(i, j), iring(i + 1, j)) for i in range(2, 2 + 15)]
    bowl_in = _mesh(coll, "angbu_inner", [bw(v) for v in iv], inf, GOLD, "yeongsil.gold", marks=marks)
    G_DIR = Matrix.Rotation(math.radians(55), 3, "Z") @ Vector((back.x, back.y, 0.0)).normalized()
    # 받침: 네 다리(가늘어서 먹선 한 획으로 보인다 — 시트도 다리를 먹 획으로 그렸다)
    # 다리는 솥 밑에서 바깥으로 조금 벌어진다(솥 다리 — 仰釜). 위 반지름 LEG_X0, 아래 LEG_X1.
    LEG_R, LEG_X0, LEG_X1 = 0.009, 0.10, 0.16
    z_top = -math.sqrt(R * R - LEG_X0 * LEG_X0) + 0.02
    z_base = -R - 0.06
    stand = []
    a_cam = math.atan2(TO_CAMERA.y, TO_CAMERA.x)     # 다리를 카메라 방향에서 ±45° 로 돌려 앞 두 다리가 양옆으로 벌어져 보이게
    for k in range(4):
        a = a_cam + math.radians(45 + 90 * k)
        u = Vector((math.cos(a), math.sin(a), 0.0))
        p0, p1 = u * LEG_X0 + Vector((0, 0, z_top)), u * LEG_X1 + Vector((0, 0, z_base))
        lv, lf = cylinder((p0 + p1) / 2, p1 - p0, LEG_R, (p1 - p0).length / 2, seg=24)
        stand.append(_mesh(coll, f"angbu_leg{k}", [bw(v) for v in lv], lf, GOLD_DARK, "yeongsil.gold_dark",
                           smooth="sides"))
    for ob in (bowl_out, bowl_in, *stand):
        sc.parent_keep(ob, pv_prop)
        sc.register_part(ob, "angbu", "prop", Z["angbu"])

    # 영침(해시계 바늘): 테두리 옆 뒤쪽에서 반구 중심을 향해 뻗은 가는 먹색 막대. 얼굴 선이 아니므로 face_ink 에
    # 넣지 않는다(face_ink = 그룹 head·얼굴 선 굵기 전용, check_scene). 가늘어서 실루엣 두 줄 + 먹 채움이 한 획으로 보인다.
    g0 = bw(Vector((G_DIR.x, G_DIR.y, 0.0)) * (Ri * 0.97) + Vector((0, 0, 0.015)))
    g1 = bw(Vector((0, 0, -0.03)))
    gv, gf = cylinder((g0 + g1) / 2, g1 - g0, 0.007, (g1 - g0).length / 2, seg=16)
    gnomon = _mesh(coll, "angbu_gnomon", gv, gf, sc.INK, "ink", smooth="sides")
    sc.parent_keep(gnomon, pv_prop)
    sc.register_part(gnomon, "angbu", "prop", Z["angbu"])

    # ── 공수 포즈 등록(국궁) ───────────────────────────
    sc.register_bow(waist, [
        (pv_front, tuple(pv_front.location), (math.radians(-20), 0.0, math.radians(12) * N)),
        (pv_back, tuple(pv_back.location), (math.radians(-20), 0.0, math.radians(-12) * N)),
    ])

    # ── 얼굴(face_ink: Freestyle 제외, 그룹 head) ──────
    build_face(head, HEAD_C, HEAD_R, yaw, Z, h_px, BLUSH, nose_sign=-1.0)
    return root
