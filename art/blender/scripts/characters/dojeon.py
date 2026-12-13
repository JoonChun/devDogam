"""정도전(planner-dojeon) — 사모 + 흉배 없는 단령(#2C5F8D) + 두루마리. 관문 2 승인 시트(managers-sheet.svg 맨 왼쪽)를
3D 단색·먹선으로 옮긴다. 2~2.5등신, 차분한 얼굴(뜬 타원 눈·안쪽이 낮은 눈썹·작은 입·옅은 볼터치).

계층(대기 자세 = 공수 직전의 두루마리 든 자세):
  root(rig_root) → pivot.body(발) → 단령 몸통·깃·각대
                 → bow_waist(허리, 국궁) → pivot.head(목) → 머리·귀·코 / 사모 / 얼굴(face_ink)
                                         → pivot.armFront(가까운 어깨) → 앞 소매·손 → pivot.prop(손) → 두루마리
                                         → pivot.armBack(먼 어깨) → 뒤 소매(몸 뒤) + 뒤 소매 끝·손(몸 앞)
인물 앞 = 로컬 -Y. facing right 카메라(yaw -35°)에서 가까운 쪽 = 인물 오른쪽 = 로컬 -X(화면 왼쪽).

3/4 방향감(관문 2 보강): 몸통 단면을 납작한 타원으로 하고 깃·각대 매듭·두 손·두루마리를 앞(-Y)에 몰아
몸 자체가 화면 오른쪽을 향해 보이게 한다. 사모는 몸 뒤쪽으로 물린 모체와 앞뒤로 얇은 날개가 원근 없이
돌아가 보인다. 머리(얼굴·사모)는 몸보다 HEAD_YAW 만큼 화면 쪽으로 돌린다(임금=보는 사람을 향함).

모델링 규칙(§5.2): 1 기준은 파츠 합성본 · 2 위 레이어 관절 끝은 둥근 캡(앞 어깨·뒤 소매 끝 팔꿈치) ·
3 겹침 여유는 아래 레이어(몸통 윗단은 머리 밑까지, 뒤 소매는 몸 뒤로 길게) · 4 앞뒤가 엇갈리는 뒤팔은
arm_back(몸 뒤)과 arm_back_cuff(몸 앞)으로 나눈다.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import scene_common as sc  # noqa: E402

NAME = "planner-dojeon"
FACING = "right"

ROBE = "#2C5F8D"
COLLAR = "#f4ecd8"
SKIN = "#f6d9b4"
SAMO = "#221a14"
GOLD = "#d8b13a"
GOLD_DARK = "#b98a2e"
BLUSH = "#e88f7e"
VERMILION = "#b5302a"
PAPER = "#f4ecd8"

HEAD_YAW = math.radians(-13.0)

# 파츠 z(유일). 뒤 → 앞
Z = {"arm_back": 5, "body": 10, "belt": 12, "arm_back_cuff": 15, "head": 20, "blush": 21, "eyes_open": 22,
     "eyes_closed": 23, "eyes_happy": 24, "brows": 25, "mouth": 26, "mouth_open": 27, "hat": 30,
     "arm_front": 40, "scroll": 45}

# 몸통 단면 타원(앞뒤 납작)
BODY_RY = 0.80


# ── 기하 도우미 ─────────────────────────────────────────
def _mesh(coll, name, verts, faces, hexc, mat_name, smooth=True, marks=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if marks:
        att = me.attributes.new("freestyle_edge", "BOOLEAN", "EDGE")
        want = {tuple(sorted(e)) for e in marks}
        for k, e in enumerate(me.edges):
            if tuple(sorted(e.vertices)) in want:
                att.data[k].value = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(sc.flat(mat_name, hexc))
    for poly in me.polygons:
        poly.use_smooth = (len(poly.vertices) == 4) if smooth == "sides" else bool(smooth)
    return ob


def uv_sphere(center, radius, scale=(1, 1, 1), seg=64, rings=32, rot=None):
    """UV 구(극점 정점 1개 — 복제하면 Freestyle 이 테두리로 본다). rot = 3x3 Matrix(스케일 뒤 회전)."""
    verts, faces = [(0.0, 0.0, 1.0)], []
    for i in range(1, rings):
        th = math.pi * i / rings
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            verts.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    verts.append((0.0, 0.0, -1.0))
    south = len(verts) - 1

    def idx(i, j):
        return 0 if i == 0 else south if i == rings else 1 + (i - 1) * seg + j % seg

    for i in range(rings):
        for j in range(seg):
            if i == 0:
                faces.append((0, idx(1, j + 1), idx(1, j)))
            elif i == rings - 1:
                faces.append((idx(i, j), idx(i, j + 1), south))
            else:
                faces.append((idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)))
    out = []
    for x, y, z in verts:
        v = Vector((radius * scale[0] * x, radius * scale[1] * y, radius * scale[2] * z))
        if rot is not None:
            v = rot @ v
        out.append(Vector(center) + v)
    return out, faces


def lathe(profile, seg=72, ry=1.0, cap_bottom=True, cap_top=True):
    """profile = [(z, r)] 아래→위. 단면 = 타원(x 반지름 r, y 반지름 r*ry). 각도 0 = 앞(-Y).
    반환 verts, faces, ring(i, j) → 정점 번호."""
    verts, faces = [], []
    for z, r in profile:
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(Vector((r * math.sin(a), -r * ry * math.cos(a), z)))
    n = len(profile)

    def ring(i, j):
        return i * seg + j % seg

    for i in range(n - 1):
        for j in range(seg):
            faces.append((ring(i, j), ring(i, j + 1), ring(i + 1, j + 1), ring(i + 1, j)))
    if cap_bottom:
        faces.append(tuple(ring(0, j) for j in reversed(range(seg))))
    if cap_top:
        faces.append(tuple(ring(n - 1, j) for j in range(seg)))
    return verts, faces, ring


def _catmull(pts, n):
    """Catmull-Rom 곡선 위 n 개 점(끝점 포함)."""
    P = [pts[0] + (pts[0] - pts[1])] + list(pts) + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    segs = len(pts) - 1
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(int(u), segs - 1)
        t = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    return out


def tube(path, radii, n=24, seg=40, cap_start=True, cap_end=True, round_start=False):
    """path(제어점) 를 따라가는 원 단면 튜브. radii(t) → 반지름, t = 시작점부터의 길이 비율(0..1). 끝은 평면 뚜껑.
    round_start: 시작을 반구로 둥글린다 — path[0] 뒤로 시작 반지름 r0 만큼 늘이고, 처음 r0 구간의 반지름을
    r0·sqrt(1-((r0-d)/r0)²) 로 줄인다. 따로 붙인 캡 구와 달리 튜브와 한 겹의 매끈한 면이라
    이음매의 오목한 꺾임과 그 안쪽 실루엣 선 토막이 생기지 않는다(Task 14 리뷰 2)."""
    ctrl = [Vector(p) for p in path]
    r0 = radii(0.0)
    if round_start:
        ctrl = [ctrl[0] - (ctrl[1] - ctrl[0]).normalized() * r0] + ctrl
    pts = _catmull(ctrl, n)
    dist = [0.0]
    for k in range(1, n):
        dist.append(dist[-1] + (pts[k] - pts[k - 1]).length)
    total = dist[-1]
    lead = dist[min(range(n), key=lambda k: abs(dist[k] - r0))] if round_start else 0.0
    verts, faces = [], []
    prev_n = None
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)]).normalized()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
            nrm = d.cross(ref).normalized()
        else:  # 평행 이동 프레임(비틀림 없음)
            nrm = (prev_n - d * prev_n.dot(d)).normalized()
        prev_n = nrm
        bin_ = d.cross(nrm).normalized()
        if round_start and dist[k] < r0:
            r = r0 * math.sqrt(max(0.0004, 1.0 - ((r0 - dist[k]) / r0) ** 2))
        else:
            r = radii(max(0.0, dist[k] - lead) / max(1e-9, total - lead))
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(p + (nrm * math.cos(a) + bin_ * math.sin(a)) * r)
    for k in range(n - 1):
        for j in range(seg):
            a, b = k * seg + j, k * seg + (j + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    if cap_start:
        faces.append(tuple(reversed(range(seg))))
    if cap_end:
        faces.append(tuple(range((n - 1) * seg, n * seg)))
    return verts, faces, pts


def cylinder(center, axis, radius, half_len, seg=40):
    axis = Vector(axis).normalized()
    rot = axis.to_track_quat("Z", "Y").to_matrix()
    verts = []
    for z in (-half_len, half_len):
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(Vector(center) + rot @ Vector((radius * math.cos(a), radius * math.sin(a), z)))
    faces = [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    faces.append(tuple(reversed(range(seg))))
    faces.append(tuple(range(seg, 2 * seg)))
    return verts, faces


def build(collection):
    coll = collection
    h_px = sc.H_PX

    root = bpy.data.objects.new("root", None)
    coll.objects.link(root)
    root["rig_root"] = True

    pv_body = sc.pivot_empty(NAME, "body", (0.0, 0.0, 0.0), parent=root)

    # ── 몸통: 단령(타원 단면 돌림체). 윗단은 머리 밑으로 들어가 겹침 여유가 된다 ─────────
    profile = [(0.00, 0.60), (0.04, 0.615), (0.30, 0.605), (0.50, 0.575), (0.66, 0.53), (0.78, 0.47),
               (0.87, 0.39), (0.94, 0.29), (0.99, 0.18), (1.02, 0.08)]
    SEG = 72
    rv, rf, ring = lathe(profile, seg=SEG, ry=BODY_RY)
    # 옆트임 주름선(edge mark): 앞에서 ±64°, 밑단~각대(그 위는 소매에 가려 색 비율만 깎는다)
    marks = []
    for jdeg in (-64, 64):
        j = round(jdeg / 360 * SEG) % SEG
        for i in range(0, 2):
            marks.append((ring(i, j), ring(i + 1, j)))
    robe = _mesh(coll, "robe", rv, rf, ROBE, "dojeon.robe", smooth="sides", marks=marks)

    def robe_surface(a, z, lift=0.012):
        """앞(-Y)에서 각도 a(rad), 높이 z 의 몸통 겉면 점(살짝 띄움)."""
        for (z0, r0), (z1, r1) in zip(profile, profile[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
                break
        else:
            r = profile[-1][1]
        return Vector(((r + lift) * math.sin(a), -(r + lift) * BODY_RY * math.cos(a), z))

    # 흰 깃(속옷 깃이 V 로 보임): 몸통 겉면을 따르는 삼각 띠. 오른쪽 섶이 위로 여며져 V 가 약간 왼쪽으로 기운다
    cv, cf = [], []
    ROWS, COLS = 8, 10
    Z_TOP, Z_APEX = 0.985, 0.70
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
    collar = _mesh(coll, "collar", cv, cf, COLLAR, "dojeon.collar")
    for ob in (robe, collar):
        sc.parent_keep(ob, pv_body)
        sc.register_part(ob, "body", "body", Z["body"])

    # 각대(금): 몸통 앞쪽 보이는 반만(뒤쪽 반은 단독 렌더에서 몸 위로 비쳐 보이므로 만들지 않는다)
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
            faces = (b0 + q, b0 + (q + 1) % 4, b1 + (q + 1) % 4, b1 + q)
            bf.append(faces)
    bf.append((3, 2, 1, 0))
    bf.append(tuple(4 * NB + q for q in range(4)))
    belt = _mesh(coll, "belt", bv, bf, GOLD, "dojeon.gold", smooth=False)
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
        """머리 로컬(앞 -Y) → 몸 좌표(HEAD_YAW 만큼 돌린 머리)."""
        return HEAD_C + yaw @ (Vector(v) - HEAD_C)

    pv_head = sc.pivot_empty(NAME, "head", (0.0, -0.03, 0.96), parent=waist)
    hv, hf = uv_sphere(HEAD_C, HEAD_R)
    head = _mesh(coll, "head", [hl(v) for v in hv], hf, SKIN, "dojeon.skin")
    # 귀(가까운 쪽, 인물 오른쪽 = -X): 머리 옆에 반쯤 묻힌 납작 타원체
    ev, ef = uv_sphere(HEAD_C + Vector((-0.635, 0.06, -0.08)), 1.0, (0.10, 0.13, 0.17), seg=32, rings=16)
    ear = _mesh(coll, "ear", [hl(v) for v in ev], ef, SKIN, "dojeon.skin")
    for ob in (head, ear):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "head", "head", Z["head"])

    # ── 사모 ───────────────────────────────────────────
    sv, sf, sring = lathe([(1.765, 0.625), (1.80, 0.63), (1.93, 0.60), (1.97, 0.585)], seg=72, ry=1.0)
    # 띠 윗단 테두리에 edge mark → 모체와 띠 사이 안쪽 선(같은 먹색 사모라 선이 없으면 한 덩어리로 보인다)
    band_marks = [(sring(3, j), sring(3, j + 1)) for j in range(72)]
    band = _mesh(coll, "samo_band", [hl(v) for v in sv], sf, SAMO, "dojeon.samo", smooth="sides",
                 marks=band_marks)
    # 모체: 띠 위로 둥글게 솟는 돌림체(조금 뒤로 물림). 띠보다 좁다.
    prof = [(1.95, 0.53)]
    for k in range(13):
        a = math.pi / 2 * k / 12
        prof.append((2.08 + 0.36 * math.sin(a), 0.51 * math.cos(a) ** 0.9))
    dv, df, _ = lathe(prof, seg=72, ry=0.96, cap_bottom=True, cap_top=False)
    dv = [v + Vector((0.0, 0.06, 0.0)) for v in dv]
    dome = _mesh(coll, "samo_dome", [hl(v) for v in dv], df, SAMO, "dojeon.samo", smooth=True)
    wings = []
    for s in (-1, 1):
        # 날개: X 로 긴 타원체, 끝 쪽이 더 크고(물방울) 앞뒤로 얇다. 뿌리는 모체 안에 묻히고 끝이 살짝 들린다.
        wv, wf = uv_sphere(Vector((0.0, 0.0, 0.0)), 1.0, seg=48, rings=24)
        out = []
        for v in wv:
            x = v.x * s                         # 끝(+1) / 뿌리(-1)
            grow = 0.62 + 0.38 * (x + 1) / 2
            p = Vector((v.x * 0.33, v.y * 0.035, v.z * 0.125 * grow))
            p = Matrix.Rotation(math.radians(-7) * s, 3, "Y") @ p
            out.append(p + Vector((s * 0.66, 0.17, 2.04)))
        wings.append(_mesh(coll, f"samo_wing{s:+d}", [hl(v) for v in out], wf, SAMO, "dojeon.samo"))
    for ob in (band, dome, *wings):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "hat", "head", Z["hat"])

    # ── 팔: 넓은 소매. 두 소매는 몸 양옆으로 늘어지고, 두 손은 몸 정면 가운데(각대 바로 위)에서 만나
    #    두루마리를 낮게 가로로 든다(승인 시트). 아래팔은 앞으로 뻗지 않고 몸에 붙여 거의 늘어뜨린 채 안으로 모은다
    #    — 임금 앞에서 팔짱 낀 듯 보이지 않게(Task 14 리뷰 1, 품위).
    HANDS_Z = 0.47
    # 두 손 위에 얹듯 쥔다(아래팔 윗선이 두루마리 뒤로 숨는다). 먼 쪽 끝이 실루엣에 닿지 않게 몸 가운데보다 약간 안쪽
    scroll_c = Vector((-0.08, -0.61, HANDS_Z + 0.05))
    HAND_X = {-1: -0.20, 1: 0.02}       # 앞손·뒷손(뒷손 소맷부리가 먼 쪽 실루엣에 겹쳐 먹선이 뭉치지 않게 안쪽)
    CUFF_SCALE = {-1: 1.0, 1: 0.80}     # 먼 소맷부리는 작게(카메라를 향해 원으로 보이는 면적을 줄임)

    def sleeve_r(t):
        # 어깨 0.13 → 팔꿈치 쪽 늘어진 소매 0.21 → 아래팔 0.14 → 소맷부리 0.155 (단령 통소매가 아래로 처진 모양)
        knots = [(0.0, 0.13), (0.45, 0.21), (0.80, 0.14), (1.0, 0.155)]
        for (t0, r0), (t1, r1) in zip(knots, knots[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                u = u * u * (3 - 2 * u)
                return r0 + (r1 - r0) * u
        return knots[-1][1]

    def arm_path(side):
        # 소매는 몸 옆(조금 뒤)으로 곧게 늘어지고, 아래팔만 각대 바로 위에서 앞 가운데로 모인다.
        # 위팔이 몸통 앞을 덮지 않아 깃 V·앞섶이 두 소매 사이로 보인다(승인 시트).
        sh = Vector((side * 0.38, 0.03, 0.86))
        hx = HAND_X[side]
        return [sh, Vector((side * 0.51, 0.04, 0.68)), Vector((side * 0.52, -0.10, 0.50)),
                Vector((side * 0.45, -0.30, 0.41)), Vector(((side * 0.45 + hx) / 2, -0.48, 0.43)),
                Vector((hx, -0.56, HANDS_Z))]

    # 앞팔(인물 오른쪽 -X, 카메라 쪽): 통째로 몸 위(z 40). 어깨 끝은 튜브 자체를 반구로 둥글린다.
    path_f = arm_path(-1)
    pv_front = sc.pivot_empty(NAME, "armFront", tuple(path_f[0]), parent=waist)
    tv, tf, tpts = tube(path_f, sleeve_r, n=56, seg=40, cap_start=True, cap_end=True, round_start=True)
    sleeve_f = _mesh(coll, "arm_front_sleeve", tv, tf, ROBE, "dojeon.robe", smooth="sides")
    # 손: 두루마리 축 위(두루마리에 가려 거의 안 보임 — 시트도 손이 드러나지 않는다)
    hand_f_c = Vector((HAND_X[-1] + 0.02, scroll_c.y + 0.03, scroll_c.z))
    hv2, hf2 = uv_sphere(hand_f_c, 0.075, seg=32, rings=16)
    hand_f = _mesh(coll, "arm_front_hand", hv2, hf2, SKIN, "dojeon.skin")
    for ob in (sleeve_f, hand_f):
        sc.parent_keep(ob, pv_front)
        sc.register_part(ob, "arm_front", "armFront", Z["arm_front"])

    # 뒤팔(인물 왼쪽 +X): 몸 뒤로 지나는 위쪽(arm_back, z 5)과 몸 앞으로 나오는 소맷부리(arm_back_cuff, z 15)
    path_b = arm_path(1)
    pv_back = sc.pivot_empty(NAME, "armBack", tuple(path_b[0]), parent=waist)
    # 소맷부리(arm_back_cuff, 위 레이어): 아래팔 끝쪽(몸 앞으로 나오는 부분) + 손. 시작은 반구(규칙 2).
    # arm_back(아래 레이어)은 소맷부리 밑으로 겹침 여유(K0~0.92)를 갖되 그 구간 반지름을 82% 로 줄여, 두 파츠의
    # 외곽선이 나란히 겹쳐 먹선이 두 겹(6px)으로 뭉치지 않게 아래 레이어 선을 소맷부리 채움 밑으로 숨긴다.
    K0 = 0.74
    _, _, tpts_b = tube(path_b, sleeve_r, n=56, seg=40)

    def back_r(t):
        u = min(1.0, max(0.0, (t - 0.70) / 0.10))
        return sleeve_r(t) * (1 - 0.18 * u * u * (3 - 2 * u))

    upper = [p for k, p in enumerate(tpts_b) if k / (len(tpts_b) - 1) <= 0.92]
    tv, tf, _ = tube(upper, lambda t: back_r(0.92 * t), n=48, seg=40, cap_start=True, cap_end=True,
                     round_start=True)
    sleeve_b = _mesh(coll, "arm_back_sleeve", tv, tf, ROBE, "dojeon.robe", smooth="sides")
    sc.parent_keep(sleeve_b, pv_back)
    sc.register_part(sleeve_b, "arm_back", "armBack", Z["arm_back"])
    sub = [p for k, p in enumerate(tpts_b) if k / (len(tpts_b) - 1) >= K0]
    cv3, cf3, cpts = tube(sub, lambda t: sleeve_r(K0 + (1 - K0) * t) * (1 - (1 - CUFF_SCALE[1]) * t), n=32,
                          seg=40, cap_start=True, cap_end=True, round_start=True)
    cuff = _mesh(coll, "arm_back_cuff_sleeve", cv3, cf3, ROBE, "dojeon.robe", smooth="sides")
    hand_b_c = Vector((HAND_X[1] - 0.02, scroll_c.y + 0.03, scroll_c.z))
    hv3, hf3 = uv_sphere(hand_b_c, 0.075, seg=32, rings=16)
    hand_b = _mesh(coll, "arm_back_hand", hv3, hf3, SKIN, "dojeon.skin")
    for ob in (cuff, hand_b):
        sc.parent_keep(ob, pv_back)
        sc.register_part(ob, "arm_back_cuff", "armBack", Z["arm_back_cuff"])

    # ── 소품: 두루마리(두 손 앞, 가로) ─────────────────
    pv_prop = sc.pivot_empty(NAME, "prop", tuple(hand_f_c), parent=pv_front)
    axis = Vector((1.0, 0.10, 0.0))
    paper_v, paper_f = cylinder(scroll_c, axis, 0.08, 0.27)
    paper = _mesh(coll, "scroll_paper", paper_v, paper_f, PAPER, "dojeon.paper", smooth="sides")
    knobs = []
    for s in (-1, 1):
        kv, kf = cylinder(scroll_c + axis.normalized() * s * 0.30, axis, 0.092, 0.03, seg=40)
        knobs.append(_mesh(coll, f"scroll_knob{s:+d}", kv, kf, GOLD_DARK, "dojeon.gold_dark", smooth="sides"))
    tv4, tf4 = cylinder(scroll_c + axis.normalized() * 0.03, axis, 0.084, 0.02, seg=40)
    tie = _mesh(coll, "scroll_tie", tv4, tf4, VERMILION, "dojeon.vermilion", smooth="sides")
    for ob in (paper, *knobs, tie):
        sc.parent_keep(ob, pv_prop)
        # role 없음: 정도전의 두루마리는 늘 보이는 소품(role "scroll" 은 반려 때만 나타나는 이순신 두루마리)
        sc.register_part(ob, "scroll", "prop", Z["scroll"])

    # ── 공수 포즈 등록(국궁) ───────────────────────────
    sc.register_bow(waist, [
        (pv_front, tuple(pv_front.location), (math.radians(-20), 0.0, math.radians(-12))),
        (pv_back, tuple(pv_back.location), (math.radians(-20), 0.0, math.radians(12))),
    ])

    # ── 얼굴(face_ink: Freestyle 제외, 그룹 head) ──────
    face_coll = sc.face_ink_collection(bpy.context.scene)

    def on_head(lon, lat, lift=1.012):
        dvec = Vector((math.sin(lon) * math.cos(lat), -math.cos(lon) * math.cos(lat), math.sin(lat)))
        dvec = yaw @ dvec
        return HEAD_C + dvec * (HEAD_R * lift), dvec

    def disc(name, lon, lat, rx, ry, hexc, mat_name, seg=32):
        c, n = on_head(lon, lat, 1.006)
        t1 = Vector((0, 0, 1)).cross(n).normalized()
        t2 = n.cross(t1).normalized()
        verts = [tuple(c)] + [tuple(c + t1 * (rx * math.cos(2 * math.pi * j / seg))
                                    + t2 * (ry * math.sin(2 * math.pi * j / seg))) for j in range(seg)]
        faces = [(0, j + 1, (j + 1) % seg + 1) for j in range(seg)]
        ob = _mesh(face_coll, name, verts, faces, hexc, mat_name, smooth=False)
        ob.parent = head  # head 의 월드 행렬 = 단위(대기 자세) → 점은 head 로컬 = 월드
        return ob

    def arc(lon0, lon1, lat0, lat1, sag, n=9):
        pts = []
        for k in range(n):
            t = k / (n - 1)
            lat = lat0 + (lat1 - lat0) * t - sag * 4 * t * (1 - t)
            pts.append(on_head(lon0 + (lon1 - lon0) * t, lat, 1.016)[0])
        return pts

    EYE_LON, EYE_LAT = 0.36, -0.20
    for s in (-1, 1):
        lon = s * EYE_LON
        sc.register_part(disc(f"eye_open{s:+d}", lon, EYE_LAT, 0.046, 0.068, sc.INK, "ink"),
                         "eyes_open", "head", Z["eyes_open"], role="eyes-open")
        sc.register_part(sc.ink_curve(f"eye_closed{s:+d}", arc(lon - 0.085, lon + 0.085, EYE_LAT - 0.01,
                                                                EYE_LAT - 0.01, 0.022), head, h_px),
                         "eyes_closed", "head", Z["eyes_closed"], role="eyes-closed")
        sc.register_part(sc.ink_curve(f"eye_happy{s:+d}", arc(lon - 0.095, lon + 0.095, EYE_LAT - 0.03,
                                                               EYE_LAT - 0.03, -0.05), head, h_px),
                         "eyes_happy", "head", Z["eyes_happy"], role="eyes-happy")
        # 눈썹: 거의 수평, 안쪽(코 쪽) 끝이 약간 낮다(결연·차분)
        inner, outer = s * (EYE_LON - 0.15), s * (EYE_LON + 0.13)
        sc.register_part(sc.ink_curve(f"brow{s:+d}", arc(inner, outer, 0.035, 0.0, 0.0, n=5), head, h_px),
                         "brows", "head", Z["brows"])
        sc.register_part(disc(f"blush{s:+d}", s * 0.64, -0.50, 0.085, 0.048, BLUSH, "blush"),
                         "blush", "head", Z["blush"])
    sc.register_part(sc.ink_curve("mouth", arc(-0.085, 0.085, -0.63, -0.63, 0.0, n=5), head, h_px),
                     "mouth", "head", Z["mouth"], role="mouth")
    sc.register_part(disc("mouth_open", 0.0, -0.63, 0.06, 0.038, sc.INK, "ink"),
                     "mouth_open", "head", Z["mouth_open"], role="mouth-open")
    sc.register_part(sc.ink_curve("nose", [on_head(0.035, -0.37, 1.016)[0], on_head(-0.01, -0.46, 1.016)[0]],
                                  head, h_px), "head", "head", Z["head"])
    return root
