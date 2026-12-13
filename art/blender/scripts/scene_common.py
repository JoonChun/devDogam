"""블렌더 공용 씬 도우미: 렌더 설정·카메라·단색 머티리얼·먹선(Freestyle)·얼굴 잉크 커브·파츠 등록·피벗·국궁 포즈.

블렌더 내장 파이썬에서만 쓴다(bpy). 순수 계산(hex_to_linear·line_widths·camera_view_to_canvas)은 rigkit.

규칙(Global Constraints, 관문 뒤 확정 2026-12-14):
- 렌더 = Cycles + BOX 픽셀 필터 폭 1.0. EEVEE 는 Freestyle 선의 필터 꼬리가 채움색을 흐려 스파이크 색·선 검사에
  불합격했다. Cycles 의 필터 설정은 Freestyle 선 씬에도 복사되므로 선도 상자 필터로 그려진다.
- Cycles 는 use_stamp 를 꺼도 PNG tEXt 에 렌더 시간을 넣어 바이트가 매번 달라진다 → 픽셀을 받아
  write_png 로 메타데이터 없는 PNG 를 직접 쓴다(render_rgba + write_png).
- 이름 규칙: 피벗 `pivot.<group>`, 얼굴 컬렉션 `face_ink`. 블렌더 이름은 파일 전체에서 유일하므로 두 번째 인물부터는
  `.001` 이 붙을 수 있다 → 찾을 때는 이름이 아니라 커스텀 속성(rig_pivot·rig_owner·rig_face_ink)으로 찾는다.
"""
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

from rigkit import camera_view_to_canvas, hex_to_linear, line_widths  # noqa: E402

INK = "#1d1611"
CANVAS = (256, 256)
H_PX = 205.0              # 캔버스 안 캐릭터 bbox 높이(px) = 캔버스의 80%
YAW_DEG = 35.0            # 3/4 방향
CAM_ELEV_DEG = 8.0        # 카메라가 살짝 내려다본다
BOW_DEG = 22.5            # 국궁 최저점 허리 각도(20~25° 의 가운데)
CAM_DIST = 10.0


# ── 렌더 ───────────────────────────────────────────────
def setup_render(scene, canvas=CANVAS):
    r = scene.render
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
    r.resolution_x, r.resolution_y = canvas
    r.resolution_percentage = 100
    r.film_transparent = True
    r.dither_intensity = 0
    for p in r.bl_rna.properties:
        if p.identifier.startswith("use_stamp"):
            setattr(r, p.identifier, False)
    im = r.image_settings
    im.file_format = "PNG"
    im.color_mode = "RGBA"
    im.color_depth = "8"
    im.compression = 100
    vs = scene.view_settings
    vs.view_transform = "Standard"
    vs.look = "None"
    vs.exposure = 0.0
    vs.gamma = 1.0


# ── 카메라 ─────────────────────────────────────────────
def _cam_rotation(facing):
    if facing not in ("left", "right"):
        raise ValueError(f"facing must be 'left' or 'right', got {facing!r}")
    # 인물 앞 = 로컬 -Y. 카메라를 -35° 돌리면 인물 앞이 화면 오른쪽을 향한다(facing right).
    yaw = -YAW_DEG if facing == "right" else YAW_DEG
    return Euler((math.radians(90.0 - CAM_ELEV_DEG), 0.0, math.radians(yaw)))


def setup_camera(scene, facing, collection=None, target=(0.0, 0.0, 1.15)):
    """정사영 3/4 카메라. facing 별 고정 회전값 2개(yaw ∓35°, 내려다보기 8°). 크기·중심은 fit_camera 가 맞춘다."""
    data = bpy.data.cameras.new("cam")
    data.type = "ORTHO"
    cam = bpy.data.objects.new("cam", data)
    (collection or scene.collection).objects.link(cam)
    rot = _cam_rotation(facing)
    cam.rotation_euler = rot
    forward = rot.to_matrix() @ Vector((0.0, 0.0, -1.0))
    cam.location = Vector(target) - forward * CAM_DIST
    cam["rig_camera"] = True
    cam["rig_facing"] = facing
    if scene.camera is None:
        scene.camera = cam
    return cam


def _world_points(ob):
    if ob.type == "MESH":
        return [ob.matrix_world @ v.co for v in ob.data.vertices]
    return [ob.matrix_world @ Vector(c) for c in ob.bound_box]


FOOT_MARGIN_PX = 8.0      # 캔버스 바닥 ~ 지오메트리 밑단(외곽선 절반 포함 여유). 발끝 = 표시 박스 바닥(계획 카펫 규칙)


def fit_camera(cam, objects, h_px=H_PX, canvas=CANVAS, foot_margin_px=FOOT_MARGIN_PX):
    """objects 의 카메라 평면 bbox 높이가 (h_px - 외곽선 굵기) 가 되도록 ortho_scale 을 정한다.
    외곽선은 가장자리에 중심을 두므로 위아래로 절반씩 bbox 를 키운다. 가로는 가운데, 세로는 밑단을 캔버스 바닥에서
    foot_margin_px 위에 둔다(발이 표시 박스 바닥 = 접지 타원에 닿게; 위쪽 여백은 국궁 때 쓴다).
    반환·저장: px_per_unit."""
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    pts = [inv @ p for ob in objects for p in _world_points(ob)]
    if not pts:
        raise ValueError("fit_camera: no geometry")
    xs, ys = [p.x for p in pts], [p.y for p in pts]
    geo_h = max(ys) - min(ys)
    cam.data.ortho_scale = geo_h * canvas[1] / (h_px - line_widths(h_px)["outer"])
    if canvas[0] != canvas[1]:
        cam.data.sensor_fit = "VERTICAL"
    ppu = canvas[1] / cam.data.ortho_scale
    cx = (max(xs) + min(xs)) / 2
    cy = min(ys) + cam.data.ortho_scale / 2 - foot_margin_px / ppu
    cam.location = cam.matrix_world @ Vector((cx, cy, 0.0))
    bpy.context.view_layer.update()
    if (max(xs) - min(xs)) * ppu > canvas[0] - 8:
        raise ValueError("fit_camera: character too wide for canvas")
    cam["rig_px_per_unit"] = ppu
    return ppu


def find_camera(coll):
    for o in coll.all_objects:
        if o.type == "CAMERA" and o.get("rig_camera"):
            return o
    return None


# ── 머티리얼 ───────────────────────────────────────────
def flat(name, hex):  # noqa: A002
    """Emission 단색(빛에 반응하지 않음). 색은 scene-linear 로 넣는다. 같은 이름·같은 hex 면 재사용.
    같은 이름인데 hex 가 다르면 ValueError — 공용 이름("ink"·"blush" 등)이 앞 인물의 색을 조용히 물려받지 않게."""
    m = bpy.data.materials.get(name)
    if m is not None:
        stored = m.get("rig_hex")
        if stored is None or stored.lower() != hex.lower():
            raise ValueError(f"material {name!r} exists with hex {stored!r}, requested {hex!r}")
        return m
    m = bpy.data.materials.new(name)
    if not m.use_nodes:  # 5.x 에서는 항상 True(설정은 폐기 예정)
        m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*hex_to_linear(hex), 1.0)
    e.inputs["Strength"].default_value = 1.0
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    m["rig_hex"] = hex
    return m


# ── 먹선(Freestyle) ───────────────────────────────────
def face_ink_collection(scene, create=True):
    """씬의 얼굴 잉크 컬렉션(Freestyle 제외 대상). 없으면 만들어 씬에 링크."""
    for c in scene.collection.children_recursive:
        if c.get("rig_face_ink"):
            return c
    if not create:
        return None
    c = bpy.data.collections.new("face_ink")
    c["rig_face_ink"] = True
    scene.collection.children.link(c)
    return c


def _linestyle(name, thickness, alpha):
    st = bpy.data.linestyles.get(name) or bpy.data.linestyles.new(name)
    st.color = hex_to_linear(INK)
    st.alpha = alpha
    st.thickness = thickness
    st.thickness_position = "CENTER"
    st.caps = "ROUND"
    st.chaining = "PLAIN"
    for m in list(st.thickness_modifiers):
        st.thickness_modifiers.remove(m)
    return st


def setup_freestyle(scene, h_px):
    """먹선 라인셋 2개(그리는 순서 inner → outer, 외곽선이 겹치는 안쪽 선을 덮는다). 둘 다 face_ink 제외.
    - inner: 실루엣 + 테두리 + edge mark, 1.2%·H, 농도 0.8 (인물 안쪽 선: 머리·팔이 몸 위에 겹친 선, 깃 테두리 등)
    - outer: external contour, 2.0%·H (인물 바깥 윤곽)
    스파이크(관문 1 통과)의 배분을 따른다. 브리프의 'outer = silhouette+border+external' 배분은 안쪽 겹침선과
    깃 테두리까지 2.0% 로 그리게 되어 화풍 수치와 어긋난다."""
    scene["rig_h_px"] = float(h_px)
    w = line_widths(h_px)
    face_ink = face_ink_collection(scene)
    r = scene.render
    r.use_freestyle = True
    r.line_thickness_mode = "ABSOLUTE"
    r.line_thickness = 1.0
    for vl in scene.view_layers:
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        fs.crease_angle = math.radians(120)
        for ls in list(fs.linesets):
            fs.linesets.remove(ls)
        for name, thickness, alpha in (("inner", w["inner"], 0.8), ("outer", w["outer"], 1.0)):
            ls = fs.linesets.new(name)
            ls.select_by_visibility = True
            ls.visibility = "VISIBLE"
            ls.select_by_edge_types = True
            ls.edge_type_combination = "OR"
            for k in ("select_silhouette", "select_border", "select_crease", "select_contour",
                      "select_external_contour", "select_material_boundary", "select_edge_mark",
                      "select_suggestive_contour", "select_ridge_valley"):
                setattr(ls, k, False)
            if name == "outer":
                ls.select_external_contour = True
            else:
                ls.select_silhouette = True
                ls.select_border = True
                ls.select_edge_mark = True
            ls.select_by_collection = True
            ls.collection = face_ink
            ls.collection_negation = "EXCLUSIVE"
            ls.linestyle = _linestyle("ink_" + name, thickness, alpha)
    orphan = bpy.data.linestyles.get("LineStyle")
    if orphan is not None and orphan.users == 0:
        bpy.data.linestyles.remove(orphan)


def ink_curve(name, points, parent, h_px):
    """얼굴 선용 잉크 Emission 커브. points 는 parent 로컬 좌표(parent 의 matrix_parent_inverse 는 단위행렬).
    굵기 = line_widths(h_px)["face"] px 를 월드 단위로 바꾼 값. px→월드 환산은 카메라의 rig_px_per_unit 가
    필요하므로, 카메라를 맞춘 뒤 update_ink_widths 가 bevel 을 다시 정한다(지금 씬 카메라가 맞춰져 있으면 바로 정함)."""
    scene = bpy.context.scene
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    pts = [Vector(p) for p in points]
    sp.points.add(len(pts) - 1)
    for k, p in enumerate(pts):
        sp.points[k].co = (p.x, p.y, p.z, 1.0)
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    cu.materials.append(flat("ink", INK))
    ob = bpy.data.objects.new(name, cu)
    face_ink_collection(scene).objects.link(ob)
    ob.parent = parent
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob["rig_ink_px"] = float(line_widths(h_px)["face"])
    ppu = scene.camera.get("rig_px_per_unit") if scene.camera else None
    cu.bevel_depth = ob["rig_ink_px"] / 2.0 / ppu if ppu else 0.01
    return ob


def update_ink_widths(objects, px_per_unit):
    for ob in objects:
        if ob.type == "CURVE" and "rig_ink_px" in ob:
            ob.data.bevel_depth = ob["rig_ink_px"] / 2.0 / px_per_unit


# ── 파츠·피벗 ──────────────────────────────────────────
def parent_keep(child, parent):
    """월드 위치를 유지한 채 부모를 붙인다(Ctrl+P 'Keep Transform' 과 같다)."""
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


def register_part(obj, part_id, group, z, role=None):
    obj["rig_part"] = part_id
    obj["rig_group"] = group
    obj["rig_z"] = int(z)
    if role is not None:
        obj["rig_role"] = role
    elif "rig_role" in obj:
        del obj["rig_role"]
    return obj


def _character_collection(scene, name):
    for c in scene.collection.children:
        if c.get("rig_character") == name:
            return c
    return None


def pivot_empty(name, group, location, parent=None):
    """관절 엠프티 `pivot.<group>`. name = 소유 인물(ManagerName). 그 인물의 컬렉션이 있으면 거기에 링크."""
    scene = bpy.context.scene
    e = bpy.data.objects.new(f"pivot.{group}", None)
    (_character_collection(scene, name) or scene.collection).objects.link(e)
    if parent is not None:
        e.parent = parent
        bpy.context.view_layer.update()
        e.matrix_parent_inverse = parent.matrix_world.inverted()
    e.location = location
    e["rig_pivot"] = group
    e["rig_owner"] = name
    return e


def find_pivots(coll):
    out = {}
    for o in coll.all_objects:
        if o.type == "EMPTY" and "rig_pivot" in o:
            if o["rig_pivot"] in out:
                raise ValueError(f"find_pivots: duplicate pivot {o['rig_pivot']!r} in {coll.name}")
            out[o["rig_pivot"]] = o
    return out


def _update(scene):
    bpy.context.view_layer.update()
    for vl in scene.view_layers:
        vl.update()


def character_collections(scene):
    return [c for c in scene.collection.children if c.get("rig_character")]


def project_pivots(scene, camera, canvas=CANVAS, coll=None):
    """피벗 월드 위치 → 캔버스 px(원점 좌상단). coll 이 없으면 씬의 모든 피벗 — 단, 인물이 2명 이상이면
    그룹 키(`head` 등)가 인물마다 겹치므로 coll 을 반드시 줘야 한다(ValueError). 같은 키가 두 번 나오면 ValueError."""
    _update(scene)
    if coll is None and len(character_collections(scene)) > 1:
        raise ValueError("project_pivots: scene has more than one character; pass coll")
    objs = coll.all_objects if coll is not None else scene.objects
    out = {}
    for o in objs:
        if o.type == "EMPTY" and "rig_pivot" in o:
            key = o["rig_pivot"]
            if key in out:
                raise ValueError(f"project_pivots: duplicate pivot key {key!r} ({o.name})")
            v = world_to_camera_view(scene, camera, o.matrix_world.translation)
            x, y = camera_view_to_canvas((v.x, v.y), canvas)
            out[key] = [round(x, 2), round(y, 2)]
    return out


# ── 국궁 포즈 ──────────────────────────────────────────
def ease_in_out(t):
    """CSS ease-in-out = cubic-bezier(0.42, 0, 0.58, 1). x(s)=t 를 이분법으로 풀어 y(s)."""
    t = min(1.0, max(0.0, float(t)))

    def bez(s, p1, p2):
        return 3 * (1 - s) ** 2 * s * p1 + 3 * (1 - s) * s * s * p2 + s ** 3

    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if bez(mid, 0.42, 0.58) < t:
            lo = mid
        else:
            hi = mid
    return bez((lo + hi) / 2, 0.0, 1.0)


def register_bow(waist, arm_poses):
    """인물 모듈이 부른다. waist = 허리 엠프티(윗몸의 부모, 로컬 +X 축으로 숙인다).
    arm_poses = [(obj, gongsu_location, gongsu_rotation_euler)] — 공수 자세에서의 로컬 위치·회전.
    값은 커스텀 속성으로 .blend 에 저장되므로 render_parts.py(다른 프로세스)에서도 set_bow_pose 가 동작한다."""
    waist["rig_bow_waist"] = True
    waist["rig_rest_rot"] = list(waist.rotation_euler)
    for obj, loc, rot in arm_poses:
        obj["rig_rest_loc"] = list(obj.location)
        obj["rig_rest_rot"] = list(obj.rotation_euler)
        obj["rig_gongsu_loc"] = [float(c) for c in loc]
        obj["rig_gongsu_rot"] = [float(c) for c in rot]


def find_bow_waist(coll):
    for o in coll.all_objects:
        if o.get("rig_bow_waist"):
            return o
    return None


def set_bow_pose(t, coll=None):
    """국궁 포즈 t∈[0,1]: 허리를 22.5°×easeInOut(t) 숙이고 팔을 공수 자세로 보간. t=0 은 대기 자세 그대로.
    coll 이 없으면 현재 씬의 모든 인물(포즈만 바꾸고 키를 돌려주지 않으므로 여러 명이어도 덮어쓸 값이 없다)."""
    e = ease_in_out(t)
    objs = coll.all_objects if coll is not None else bpy.context.scene.objects
    for o in objs:
        if o.get("rig_bow_waist"):
            rx, ry, rz = o["rig_rest_rot"]
            o.rotation_euler = (rx + math.radians(BOW_DEG) * e, ry, rz)
        if "rig_gongsu_loc" in o:
            a, b = o["rig_rest_loc"], o["rig_gongsu_loc"]
            o.location = [a[i] + (b[i] - a[i]) * e for i in range(3)]
            a, b = o["rig_rest_rot"], o["rig_gongsu_rot"]
            o.rotation_euler = [a[i] + (b[i] - a[i]) * e for i in range(3)]
    bpy.context.view_layer.update()


# ── 파츠 렌더 공용(render_parts.py·render_bow.py) ──────────
def character_and_camera(scene, name):
    """이름으로 인물 컬렉션과 카메라를 찾아 씬 카메라로 정한다(facing 이 다르면 오류)."""
    coll = next((c for c in character_collections(scene) if c["rig_character"] == name), None)
    if coll is None:
        raise RuntimeError(f"no character collection {name!r}; have "
                           f"{[c['rig_character'] for c in character_collections(scene)]}")
    cam = find_camera(coll)
    if cam is None:
        raise RuntimeError(f"{name}: no camera")
    if cam.get("rig_facing") != coll.get("rig_facing"):
        raise RuntimeError(f"{name}: camera facing {cam.get('rig_facing')} != {coll.get('rig_facing')}")
    scene.camera = cam
    return coll, cam


def collect_parts(scene, coll):
    """인물의 렌더 대상(컬렉션 + 그 인물의 face_ink 커브)을 파츠 id 로 묶는다.
    돌려줌: (parts {id: {id,z,group,role,objects}}, mine 집합, 씬의 모든 렌더 대상 목록)."""
    name = coll["rig_character"]
    face_ink = face_ink_collection(scene, create=False)
    mine = set(coll.all_objects) | {o for o in (face_ink.all_objects if face_ink else []) if o.get("rig_owner") == name}
    renderables = [o for o in scene.objects if o.type in ("MESH", "CURVE")]
    parts = {}
    for o in sorted(mine, key=lambda o: o.name):
        if o.type not in ("MESH", "CURVE"):
            continue
        if "rig_part" not in o:
            raise RuntimeError(f"{name}: renderable {o.name} has no rig_part")
        info = {"id": o["rig_part"], "z": int(o["rig_z"]), "group": o["rig_group"], "role": o.get("rig_role")}
        prev = parts.setdefault(info["id"], dict(info, objects=[]))
        if {k: prev[k] for k in info} != info:
            raise RuntimeError(f"{name}: part {info['id']} inconsistent: {prev} vs {info}")
        prev["objects"].append(o)
    return parts, mine, renderables


def render_part_pngs(scene, coll, parts, renderables, out, tmp, only=None):
    """parts 의 각 파츠를 그 파츠 오브젝트만 보이게 렌더해 <out>/<id>.png 로 쓴다(z 순). only 가 있으면 그 id 만.
    끝나면 hide_render 를 되돌린다."""
    name = coll["rig_character"]
    saved = {o: o.hide_render for o in renderables}
    try:
        for pid in sorted(parts, key=lambda k: parts[k]["z"]):
            if only is not None and pid not in only:
                continue
            show = set(parts[pid]["objects"])
            for o in renderables:
                o.hide_render = o not in show
            rgba = render_rgba(scene, tmp, coll)
            if not rgba[..., 3].any():
                raise RuntimeError(f"{name}: part {pid} rendered empty")
            write_png(os.path.join(out, f"{pid}.png"), rgba)
            print(f"PART {pid} z={parts[pid]['z']} group={parts[pid]['group']} role={parts[pid]['role']}")
    finally:
        for o, h in saved.items():
            o.hide_render = h


# ── 픽셀 → 메타데이터 없는 PNG ─────────────────────────
def write_png(path, rgba):
    """uint8 (H, W, 4) 위→아래 배열을 메타데이터 없는 RGBA PNG 로 쓴다(청크: IHDR·sRGB·IDAT·IEND).
    같은 픽셀이면 같은 바이트(렌더 시간 tEXt 없음)."""
    import numpy as np
    a = np.ascontiguousarray(rgba, dtype=np.uint8)
    if a.ndim != 3 or a.shape[2] != 4:
        raise ValueError(f"write_png expects (H, W, 4) uint8, got {a.shape}")
    h, w, _ = a.shape
    raw = b"".join(b"\x00" + a[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"sRGB", b"\x00"))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


def render_rgba(scene, tmp_path, coll=None):
    """씬을 렌더해 uint8 (H, W, 4) 위→아래 배열을 돌려준다(임시 PNG 는 지운다). 8비트 PNG 의 픽셀은
    바이트/255 그대로 읽히므로 색 변환이 없다. coll 을 주면 그 인물 카메라로, 다른 인물은 잠시 숨기고 렌더."""
    import numpy as np
    hidden = []
    if coll is not None:
        cam = find_camera(coll)
        if cam is None:
            raise ValueError(f"no camera in {coll.name}")
        scene.camera = cam
        owner = coll.get("rig_character")
        mine = set(coll.all_objects)
        for o in scene.objects:
            if o.type in ("MESH", "CURVE") and o not in mine and o.get("rig_owner") != owner and not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    r = scene.render
    old = r.filepath
    try:
        r.filepath = tmp_path
        bpy.ops.render.render(write_still=True, scene=scene.name)
        img = bpy.data.images.load(tmp_path)
        w, h = img.size
        buf = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(buf)
        bpy.data.images.remove(img)
    finally:
        r.filepath = old
        for o in hidden:
            o.hide_render = False
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return np.ascontiguousarray(np.round(buf.reshape(h, w, 4)[::-1] * 255.0).astype(np.uint8))
