"""검증 스파이크(버림 가능): 정도전 6파츠를 블렌더 프리미티브로 만들어 파츠별 PNG 와 pivots.json 을 낸다.

실행:
  setarch -R blender -b --factory-startup --python-exit-code 1 -P art/spike/spike_dojeon.py -- <out>

출력: <out>/parts/{body,head,hat,arm,eyes_open,eyes_closed,mouth}.png, <out>/pivots.json
블렌더 내장 파이썬에는 Pillow 가 없으므로 합성·후광은 post_spike.py(시스템 python3)가 맡는다.
"""
import json
import math
import os
import struct
import sys
import zlib

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(ARGV) != 1:
    raise SystemExit("usage: ... -P spike_dojeon.py -- <out>")
OUT = os.path.abspath(ARGV[0])

# ── 고정값 ──────────────────────────────────────────────
CANVAS = 256
H_TARGET = 205.0          # 캔버스 안 캐릭터 bbox 높이(px) = 캔버스의 80%
OUTER = 0.020             # 외곽선 = 2.0%·H
INNER = 0.012             # 안쪽 선 = 1.2%·H (농도 80%)
FACE = 0.016              # 얼굴 선 = 1.6%·H
YAW_DEG = 35.0            # 3/4 방향. +는 화면 오른쪽(facing:"right")을 향한다
CAM_ELEV_DEG = 8.0        # 카메라가 살짝 내려다본다

INK = "#1d1611"
ROBE = "#2C5F8D"
ROBE_DARK = "#285579"     # 소매: 같은 색의 약간 어두운 판
COLLAR = "#f4ecd8"
SKIN = "#f6d9b4"
SAMO = "#221a14"
BLUSH = "#e88f7e"


def hex_to_linear(h):
    """sRGB hex → scene-linear RGB. Emission·Freestyle 색은 linear 로 넣어야 출력 hex 가 맞는다."""
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = h.lstrip("#")
    return tuple(ch(int(h[i:i + 2], 16)) for i in (0, 2, 4))


# ── 씬 ─────────────────────────────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
r = scene.render
# Cycles + 1px 상자 필터: EEVEE 의 Freestyle 선은 필터 꼬리(약 1%)가 채움색을 1단계씩 흐려
# 단색 판정(오차 0)을 깨뜨린다. Cycles 설정은 Freestyle 선 씬으로 복사되므로 선도 상자 필터를 쓴다.
r.engine = "CYCLES"
cy = scene.cycles
cy.device = "CPU"
cy.samples = 64
cy.use_adaptive_sampling = False
cy.use_denoising = False
cy.seed = 0
cy.use_animated_seed = False
cy.pixel_filter_type = "BOX"
cy.filter_width = 1.0
r.resolution_x = r.resolution_y = CANVAS
r.resolution_percentage = 100
r.film_transparent = True
r.dither_intensity = 0
for p in r.bl_rna.properties:
    if p.identifier.startswith("use_stamp"):
        setattr(r, p.identifier, False)
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA"
r.image_settings.color_depth = "8"
r.image_settings.compression = 100
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0

_mats = {}


def mat(hexc):
    """Emission 단색 머티리얼(빛에 반응하지 않는다)."""
    if hexc in _mats:
        return _mats[hexc]
    m = bpy.data.materials.new("m" + hexc)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*hex_to_linear(hexc), 1.0)
    e.inputs["Strength"].default_value = 1.0
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    _mats[hexc] = m
    return m


face_ink = bpy.data.collections.new("face_ink")
scene.collection.children.link(face_ink)

root = bpy.data.objects.new("root", None)
scene.collection.objects.link(root)
root.rotation_euler = (0.0, 0.0, math.radians(YAW_DEG))


def finish(obj, hexc, parent, name, smooth=True):
    obj.name = name
    obj.data.materials.clear()
    obj.data.materials.append(mat(hexc))
    if smooth and obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True
    obj.parent = parent
    return obj


def mesh_obj(name, verts, faces, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    (coll or scene.collection).objects.link(ob)
    return ob


def uv_sphere(center, radius, scale=(1, 1, 1), seg=64, rings=32, zmin=None):
    """UV 구. zmin 을 주면 (스케일 전 단위구 기준) 그 아래 정점을 지운 열린 반구."""
    verts, faces = [(0.0, 0.0, 1.0)], []    # 극점은 정점 1개(복제하면 Freestyle 이 테두리로 본다)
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
    """닫힌 원뿔대(원기둥 변형)."""
    verts = []
    for z, rr in ((z0, r_bottom), (z1, r_top)):
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            verts.append((rr * math.cos(ph), rr * math.sin(ph), z))
    faces = [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    faces.append(tuple(reversed(range(seg))))
    faces.append(tuple(range(seg, 2 * seg)))
    return verts, faces


# ── 몸(단령) ──────────────────────────────────────────
ROBE_H, R_BOT, R_TOP = 1.0, 0.64, 0.34


def robe_r(z):
    return R_BOT + (R_TOP - R_BOT) * z / ROBE_H


robe = finish(mesh_obj("robe", *frustum(R_BOT, R_TOP, 0.0, ROBE_H)), ROBE, root, "robe", smooth=False)
for poly in robe.data.polygons:
    poly.use_smooth = len(poly.vertices) == 4  # 옆면만 매끈하게

# 깃: 앞가슴 V 판. 원뿔대 표면을 따라 조금 띄운 열린 메시(테두리 = 안쪽 선)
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
apex = len(cv) - 1
last = (ROWS - 1) * (COLS + 1)
for j in range(COLS):
    cf.append((last + j, apex, last + j + 1))
collar = finish(mesh_obj("collar", cv, cf), COLLAR, root, "collar")

# ── 머리 ───────────────────────────────────────────────
HEAD_C, HEAD_R = Vector((0.0, -0.02, 1.45)), 0.58
head = finish(mesh_obj("head", *uv_sphere(HEAD_C, HEAD_R)), SKIN, root, "head")

PX_PER_UNIT = None  # 카메라 맞춘 뒤 채운다(얼굴 선 굵기 계산용)


def on_head(lon, lat, lift=1.012):
    """머리 구 표면 점(로컬 앞 = -Y). lon + = 캐릭터 왼쪽."""
    d = Vector((math.sin(lon) * math.cos(lat), -math.cos(lon) * math.cos(lat), math.sin(lat)))
    return HEAD_C + d * (HEAD_R * lift), d


def ink_curve(name, pts, width_px, coll=face_ink):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for k, p in enumerate(pts):
        sp.points[k].co = (p.x, p.y, p.z, 1.0)
    cu.bevel_depth = (width_px / 2.0) / PX_PER_UNIT
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    cu.materials.append(mat(INK))
    ob.parent = head
    ob.matrix_parent_inverse = Matrix.Identity(4)
    # head 는 원점에 있고 root 의 자식이므로, 점은 root 로컬(= head 로컬) 좌표다
    return ob


def disc(name, lon, lat, rx, ry, hexc, coll=face_ink, seg=32):
    """구 표면에 붙인 납작한 타원판(눈동자·볼터치)."""
    c, n = on_head(lon, lat, 1.006)
    up = Vector((0, 0, 1))
    t1 = up.cross(n).normalized()       # 가로
    t2 = n.cross(t1).normalized()       # 세로
    verts = [tuple(c)]
    for j in range(seg):
        a = 2 * math.pi * j / seg
        p = c + t1 * (rx * math.cos(a)) + t2 * (ry * math.sin(a))
        verts.append(tuple(p))
    faces = [(0, j + 1, (j + 1) % seg + 1) for j in range(seg)]
    ob = mesh_obj(name, verts, faces, coll)
    ob.data.materials.append(mat(hexc))
    ob.parent = head
    return ob


# ── 사모 ───────────────────────────────────────────────
band = finish(mesh_obj("samo_band", *frustum(0.49, 0.47, 1.79, 1.90)), SAMO, root, "samo_band", smooth=False)
for poly in band.data.polygons:
    poly.use_smooth = len(poly.vertices) == 4
dome = finish(mesh_obj("samo_dome", *uv_sphere(Vector((0, 0.05, 1.89)), 0.42, (1, 1, 0.92), zmin=0.0)),
              SAMO, root, "samo_dome")
wings = []
for side in (-1, 1):
    w = finish(mesh_obj(f"samo_wing{side:+d}",
                        *uv_sphere(Vector((side * 0.66, 0.16, 1.97)), 1.0, (0.24, 0.035, 0.085), seg=48, rings=24)),
               SAMO, root, f"samo_wing{side:+d}")
    wings.append(w)

# ── 팔(가까운 쪽 = 캐릭터 오른쪽 = 로컬 -X) ────────────
SHOULDER = Vector((-0.36, -0.04, 0.84))
SLEEVE_LEN, SLEEVE_R_TOP, SLEEVE_R_END = 0.56, 0.13, 0.19
arm_dir = Vector((0.22, -0.30, -1.0)).normalized()
cap = finish(mesh_obj("arm_cap", *uv_sphere(SHOULDER, SLEEVE_R_TOP, seg=48, rings=24)), ROBE_DARK, root, "arm_cap")
sv, sf = frustum(SLEEVE_R_END, SLEEVE_R_TOP, -SLEEVE_LEN, 0.0, seg=48)
rot = (-arm_dir).to_track_quat("Z", "Y").to_matrix()   # 로컬 +Z(어깨 쪽)를 -arm_dir 로
sv = [tuple(SHOULDER + rot @ Vector(v)) for v in sv]
sleeve = finish(mesh_obj("arm_sleeve", sv, sf), ROBE_DARK, root, "arm_sleeve", smooth=False)
for poly in sleeve.data.polygons:
    poly.use_smooth = len(poly.vertices) == 4
hand_c = SHOULDER + arm_dir * (SLEEVE_LEN + 0.03) + Vector((0.03, -0.02, 0.0))
hand = finish(mesh_obj("arm_hand", *uv_sphere(hand_c, 0.095, seg=32, rings=16)), SKIN, root, "arm_hand")

# ── 관절 엠프티 ────────────────────────────────────────
pivots = {}
for name, loc in (("head", Vector((0.0, -0.02, 0.93))), ("arm", SHOULDER)):
    e = bpy.data.objects.new("pivot." + name, None)
    scene.collection.objects.link(e)
    e.parent = root
    e.location = loc
    pivots[name] = e

# ── 카메라: 정사영, 캐릭터 bbox 높이를 H_TARGET 에 맞춘다 ─────────
cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
el = math.radians(CAM_ELEV_DEG)
cam.rotation_euler = (math.radians(90) - el, 0.0, 0.0)
cam.location = Vector((0.0, -10 * math.cos(el), 1.15 + 10 * math.sin(el)))
bpy.context.view_layer.update()

geo = [robe, collar, head, band, dome, *wings, cap, sleeve, hand]
inv = cam.matrix_world.inverted()
xs, ys = [], []
for ob in geo:
    for v in ob.data.vertices:
        p = inv @ (ob.matrix_world @ v.co)
        xs.append(p.x)
        ys.append(p.y)
geo_h = max(ys) - min(ys)
line_outer = OUTER * H_TARGET
# 외곽선은 가장자리에 중심을 두므로 위아래로 절반씩 bbox 를 키운다
cam_data.ortho_scale = geo_h * CANVAS / (H_TARGET - line_outer)
PX_PER_UNIT = CANVAS / cam_data.ortho_scale
cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
cam.location = cam.matrix_world @ Vector((cx, cy, 0.0))
bpy.context.view_layer.update()
if (max(xs) - min(xs)) * PX_PER_UNIT > CANVAS - 8:
    raise SystemExit("character too wide for canvas")

# ── 얼굴(잉크 커브·판, face_ink 컬렉션 → Freestyle 제외) ─────────
face_w = FACE * H_TARGET
EYE_LON, EYE_LAT = 0.30, -0.02
eyes_open = [disc(f"eye_open{s:+d}", s * EYE_LON, EYE_LAT, 0.034, 0.052, INK) for s in (-1, 1)]


def arc(lon0, lon1, lat0, lat1, sag, n=9):
    pts = []
    for k in range(n):
        t = k / (n - 1)
        lat = lat0 + (lat1 - lat0) * t - sag * 4 * t * (1 - t)
        pts.append(on_head(lon0 + (lon1 - lon0) * t, lat, 1.016)[0])
    return pts


eyes_closed = [ink_curve(f"eye_closed{s:+d}", arc(s * EYE_LON - 0.075, s * EYE_LON + 0.075, EYE_LAT, EYE_LAT, 0.018),
                         face_w) for s in (-1, 1)]
mouth = [ink_curve("mouth", arc(-0.07, 0.07, -0.40, -0.40, 0.012), face_w)]
# 눈썹: 수평에 가깝고 안쪽 끝이 약간 낮다(결연)
brows = [ink_curve(f"brow{s:+d}", arc(s * (EYE_LON - 0.10), s * (EYE_LON + 0.10), 0.172, 0.182, 0.0, n=5), face_w)
         for s in (-1, 1)]
blush = [disc(f"blush{s:+d}", s * 0.50, -0.25, 0.07, 0.04, BLUSH) for s in (-1, 1)]

# ── Freestyle: 외곽선(2.0%·H) + 안쪽 선(1.2%·H, 80%) / face_ink 제외 ─────
r.use_freestyle = True
r.line_thickness_mode = "ABSOLUTE"
r.line_thickness = 1.0
vl = bpy.context.view_layer
vl.use_freestyle = True
fs = vl.freestyle_settings
fs.crease_angle = math.radians(120)
for ls in list(fs.linesets):
    fs.linesets.remove(ls)


def lineset(name, thickness, alpha, ext_only):
    ls = fs.linesets.new(name)
    ls.select_by_visibility = True
    ls.visibility = "VISIBLE"
    ls.select_by_edge_types = True
    ls.edge_type_combination = "OR"
    for k in ("select_silhouette", "select_border", "select_crease", "select_contour",
              "select_external_contour", "select_material_boundary", "select_edge_mark",
              "select_suggestive_contour", "select_ridge_valley"):
        setattr(ls, k, False)
    if ext_only:
        ls.select_external_contour = True
    else:
        ls.select_silhouette = True
        ls.select_border = True
    ls.select_by_collection = True
    ls.collection = face_ink
    ls.collection_negation = "EXCLUSIVE"
    st = bpy.data.linestyles.new(name)
    st.color = hex_to_linear(INK)
    st.alpha = alpha
    st.thickness = thickness
    st.thickness_position = "CENTER"
    st.caps = "ROUND"
    st.chaining = "PLAIN"
    ls.linestyle = st
    return ls


# 순서 = 그리는 순서. 외곽선을 나중에 그려 겹치는 안쪽 선을 덮는다.
lineset("inner", INNER * H_TARGET, 0.8, ext_only=False)
lineset("outer", line_outer, 1.0, ext_only=True)

# ── 파츠별 단독 렌더 ───────────────────────────────────
PARTS = {
    "body": [robe, collar],
    "head": [head, *brows, *blush],
    "hat": [band, dome, *wings],
    "arm": [cap, sleeve, hand],
    "eyes_open": eyes_open,
    "eyes_closed": eyes_closed,
    "mouth": mouth,
}
renderables = [o for objs in PARTS.values() for o in objs]


def write_png(path, rgba):
    """메타데이터 없는 RGBA PNG. Cycles 는 use_stamp 를 꺼도 렌더 시간을 tEXt 로 넣어 바이트가 매번 달라진다."""
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"sRGB", b"\x00"))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


os.makedirs(os.path.join(OUT, "parts"), exist_ok=True)
tmp = os.path.join(OUT, "parts", ".render_tmp.png")
for part, objs in PARTS.items():
    for o in renderables:
        o.hide_render = o not in objs
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    buf = np.empty(CANVAS * CANVAS * 4, np.float32)
    img.pixels.foreach_get(buf)   # 8비트 PNG 는 바이트/255 그대로(색 변환 없음)
    bpy.data.images.remove(img)
    px = np.round(buf.reshape(CANVAS, CANVAS, 4)[::-1] * 255.0).astype(np.uint8)
    write_png(os.path.join(OUT, "parts", part + ".png"), np.ascontiguousarray(px))
os.remove(tmp)

# ── 피벗(캔버스 px) ────────────────────────────────────
bpy.context.view_layer.update()
pv = {}
for name, e in pivots.items():
    v = world_to_camera_view(scene, cam, e.matrix_world.translation)
    pv[name] = [round(v.x * CANVAS, 2), round((1.0 - v.y) * CANVAS, 2)]
with open(os.path.join(OUT, "pivots.json"), "w") as f:
    json.dump(pv, f, sort_keys=True)
    f.write("\n")
print("SPIKE_OK", json.dumps(pv), "px_per_unit=%.3f" % PX_PER_UNIT)
