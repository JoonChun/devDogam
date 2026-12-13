"""정도전(planner-dojeon) — 최소 모델(관문 1 스파이크 수준 형태). Task 14 가 실제 모델로 바꾼다.

계층: root → pivot.body(발) → 몸(단령·깃)
           → bow_waist(허리, 국궁) → pivot.head → 머리·사모 → 얼굴(face_ink)
                                   → pivot.armFront → 소매·손 → pivot.prop → 두루마리
                                   → pivot.armBack → 뒤 소매·손
인물 앞 = 로컬 -Y, 가까운 팔(카메라 쪽, facing right) = 인물 오른쪽 = 로컬 -X.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import scene_common as sc  # noqa: E402

NAME = "planner-dojeon"
FACING = "right"

ROBE = "#2C5F8D"
ROBE_DARK = "#285579"
COLLAR = "#f4ecd8"
SKIN = "#f6d9b4"
SAMO = "#221a14"
BLUSH = "#e88f7e"
SCROLL = "#f4ecd8"
SCROLL_ROD = "#b98a2e"

# 파츠 z(유일). 뒤 → 앞
Z = {"arm_back": 5, "body": 10, "head": 20, "blush": 21, "eyes_open": 22, "eyes_closed": 23,
     "brows": 24, "mouth": 25, "hat": 30, "scroll": 38, "arm_front": 40}


def _mesh(coll, name, verts, faces, hexc, mat_name, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(sc.flat(mat_name, hexc))
    for poly in me.polygons:
        # smooth="sides": 옆면(사각형)만 매끈하게, 뚜껑은 평면
        poly.use_smooth = (len(poly.vertices) == 4) if smooth == "sides" else bool(smooth)
    return ob


def uv_sphere(center, radius, scale=(1, 1, 1), seg=64, rings=32, zmin=None):
    """UV 구(극점 정점 1개 — 복제하면 Freestyle 이 테두리로 본다). zmin 이면 그 아래를 지운 열린 반구."""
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
    if zmin is not None:
        keep = [k for k, v in enumerate(verts) if v[2] >= zmin - 1e-9]
        remap = {k: n for n, k in enumerate(keep)}
        faces = [tuple(remap[k] for k in f) for f in faces if all(k in remap for k in f)]
        verts = [verts[k] for k in keep]
    verts = [(center[0] + radius * scale[0] * x, center[1] + radius * scale[1] * y,
              center[2] + radius * scale[2] * z) for x, y, z in verts]
    return verts, faces


def frustum(r_bottom, r_top, z0, z1, seg=64):
    verts = []
    for z, rr in ((z0, r_bottom), (z1, r_top)):
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            verts.append((rr * math.cos(ph), rr * math.sin(ph), z))
    faces = [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    faces.append(tuple(reversed(range(seg))))
    faces.append(tuple(range(seg, 2 * seg)))
    return verts, faces


def _oriented(verts, origin, direction):
    """로컬 +Z 를 direction 으로 돌려 origin 에 놓는다."""
    rot = Vector(direction).normalized().to_track_quat("Z", "Y").to_matrix()
    return [tuple(Vector(origin) + rot @ Vector(v)) for v in verts]


def build(collection):
    coll = collection
    h_px = sc.H_PX

    root = bpy.data.objects.new("root", None)
    coll.objects.link(root)

    # ── 몸(단령 + 깃) ─────────────────────────────────
    ROBE_H, R_BOT, R_TOP = 1.0, 0.64, 0.34
    pv_body = sc.pivot_empty(NAME, "body", (0.0, 0.0, 0.0), parent=root)
    robe = _mesh(coll, "robe", *frustum(R_BOT, R_TOP, 0.0, ROBE_H), ROBE, "dojeon.robe", smooth="sides")

    def robe_r(z):
        return R_BOT + (R_TOP - R_BOT) * z / ROBE_H

    cv, cf = [], []
    ROWS, COLS, Z_TOP, Z_APEX, W_TOP, EPS = 6, 8, 0.97, 0.60, 0.40, 0.02
    for i in range(ROWS):
        z = Z_TOP + (Z_APEX - Z_TOP) * i / ROWS
        w = W_TOP * (1 - i / ROWS)
        rr = robe_r(z) + EPS
        for j in range(COLS + 1):
            phi = (-w / 2 + w * j / COLS) / rr
            cv.append((rr * math.sin(phi), -rr * math.cos(phi), z))
    for i in range(ROWS - 1):
        for j in range(COLS):
            a = i * (COLS + 1) + j
            cf.append((a, a + COLS + 1, a + COLS + 2, a + 1))
    cv.append((0.0, -(robe_r(Z_APEX) + EPS), Z_APEX))
    apex, last = len(cv) - 1, (ROWS - 1) * (COLS + 1)
    for j in range(COLS):
        cf.append((last + j, apex, last + j + 1))
    collar = _mesh(coll, "collar", cv, cf, COLLAR, "dojeon.collar")
    for ob in (robe, collar):
        sc.parent_keep(ob, pv_body)
        sc.register_part(ob, "body", "body", Z["body"])

    # ── 허리(국궁) ─────────────────────────────────────
    waist = bpy.data.objects.new("bow_waist", None)
    coll.objects.link(waist)
    waist.location = (0.0, 0.0, 0.35)
    sc.parent_keep(waist, root)

    # ── 머리·사모 ──────────────────────────────────────
    HEAD_C, HEAD_R = Vector((0.0, -0.02, 1.45)), 0.58
    pv_head = sc.pivot_empty(NAME, "head", (0.0, -0.02, 0.93), parent=waist)
    head = _mesh(coll, "head", *uv_sphere(HEAD_C, HEAD_R), SKIN, "dojeon.skin")
    sc.parent_keep(head, pv_head)
    sc.register_part(head, "head", "head", Z["head"])

    band = _mesh(coll, "samo_band", *frustum(0.49, 0.47, 1.79, 1.90), SAMO, "dojeon.samo", smooth="sides")
    dome = _mesh(coll, "samo_dome", *uv_sphere(Vector((0, 0.05, 1.89)), 0.42, (1, 1, 0.92), zmin=0.0),
                 SAMO, "dojeon.samo")
    wings = [_mesh(coll, f"samo_wing{s:+d}",
                   *uv_sphere(Vector((s * 0.66, 0.16, 1.97)), 1.0, (0.24, 0.035, 0.085), seg=48, rings=24),
                   SAMO, "dojeon.samo") for s in (-1, 1)]
    for ob in (band, dome, *wings):
        sc.parent_keep(ob, pv_head)
        sc.register_part(ob, "hat", "head", Z["hat"])

    # ── 팔 ─────────────────────────────────────────────
    SLEEVE_LEN, R_TOP_S, R_END = 0.56, 0.13, 0.19

    def arm(side, group, part):
        shoulder = Vector((side * 0.36, -0.04, 0.84))
        d = Vector((-side * 0.22, -0.30, -1.0)).normalized()
        pv = sc.pivot_empty(NAME, group, tuple(shoulder), parent=waist)
        cap = _mesh(coll, f"{part}_cap", *uv_sphere(shoulder, R_TOP_S, seg=48, rings=24), ROBE_DARK,
                    "dojeon.sleeve")
        sv, sf = frustum(R_END, R_TOP_S, -SLEEVE_LEN, 0.0, seg=48)
        sleeve = _mesh(coll, f"{part}_sleeve", _oriented(sv, shoulder, -d), sf, ROBE_DARK, "dojeon.sleeve",
                       smooth="sides")
        hand_c = shoulder + d * (SLEEVE_LEN + 0.03) + Vector((-side * 0.03, -0.02, 0.0))
        hand = _mesh(coll, f"{part}_hand", *uv_sphere(hand_c, 0.095, seg=32, rings=16), SKIN, "dojeon.skin")
        for ob in (cap, sleeve, hand):
            sc.parent_keep(ob, pv)
            sc.register_part(ob, part, group, Z[part])
        return pv, hand_c

    pv_front, hand_front = arm(-1, "armFront", "arm_front")
    pv_back, _ = arm(1, "armBack", "arm_back")

    # ── 소품: 두루마리(앞손) ───────────────────────────
    pv_prop = sc.pivot_empty(NAME, "prop", tuple(hand_front), parent=pv_front)
    axis = Vector((1.0, -0.2, 0.15))
    body_v, body_f = frustum(0.07, 0.07, -0.16, 0.16, seg=32)
    scroll = _mesh(coll, "scroll", _oriented(body_v, hand_front + Vector((0, -0.08, 0)), axis), body_f,
                   SCROLL, "dojeon.scroll", smooth="sides")
    rod_v, rod_f = frustum(0.035, 0.035, -0.2, 0.2, seg=24)
    rod = _mesh(coll, "scroll_rod", _oriented(rod_v, hand_front + Vector((0, -0.08, 0)), axis), rod_f,
                SCROLL_ROD, "dojeon.scroll_rod", smooth="sides")
    for ob in (scroll, rod):
        sc.parent_keep(ob, pv_prop)
        sc.register_part(ob, "scroll", "prop", Z["scroll"], role="scroll")

    # ── 공수 포즈 등록(국궁) ───────────────────────────
    sc.register_bow(waist, [
        (pv_front, tuple(pv_front.location), (math.radians(-35), 0.0, math.radians(-25))),
        (pv_back, tuple(pv_back.location), (math.radians(-35), 0.0, math.radians(25))),
    ])

    # ── 얼굴(face_ink: Freestyle 제외, 그룹 head) ──────
    face_coll = sc.face_ink_collection(bpy.context.scene)

    def on_head(lon, lat, lift=1.012):
        dvec = Vector((math.sin(lon) * math.cos(lat), -math.cos(lon) * math.cos(lat), math.sin(lat)))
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

    EYE_LON, EYE_LAT = 0.30, -0.02
    for s in (-1, 1):
        sc.register_part(disc(f"eye_open{s:+d}", s * EYE_LON, EYE_LAT, 0.034, 0.052, sc.INK, "ink"),
                         "eyes_open", "head", Z["eyes_open"], role="eyes-open")
        sc.register_part(sc.ink_curve(f"eye_closed{s:+d}",
                                      arc(s * EYE_LON - 0.075, s * EYE_LON + 0.075, EYE_LAT, EYE_LAT, 0.018),
                                      head, h_px),
                         "eyes_closed", "head", Z["eyes_closed"], role="eyes-closed")
        sc.register_part(sc.ink_curve(f"brow{s:+d}",
                                      arc(s * (EYE_LON - 0.10), s * (EYE_LON + 0.10), 0.172, 0.182, 0.0, n=5),
                                      head, h_px),
                         "brows", "head", Z["brows"])
        sc.register_part(disc(f"blush{s:+d}", s * 0.50, -0.25, 0.07, 0.04, BLUSH, "blush"),
                         "blush", "head", Z["blush"])
    sc.register_part(sc.ink_curve("mouth", arc(-0.07, 0.07, -0.40, -0.40, 0.012), head, h_px),
                     "mouth", "head", Z["mouth"], role="mouth")
    return root
