"""열린 .blend(build_managers.py 산출물)의 씬 규칙 검사. 위반이 하나라도 있으면 종료 코드 1.

실행:
  setarch -R blender -b --factory-startup --python-exit-code 1 <file.blend> -P art/blender/tests/check_scene.py

검사: 렌더 설정(Cycles·BOX 1.0·Standard·dither 0·stamp 끔·투명·PNG RGBA 8bit), 머티리얼(Emission 단독),
Freestyle 라인셋 2개(face_ink 제외·굵기·색·끝 ROUND·Calligraphy 없음), 파츠 속성·z 중복·얼굴 그룹,
그룹마다 피벗, 정사영 카메라, 국궁 포즈 왕복, 메타데이터 없는 PNG 쓰기, 스모크 렌더(캐릭터 높이).
"""
import math
import os
import struct
import sys
import tempfile

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

ERRORS = []


def req(cond, msg):
    if not cond:
        ERRORS.append(msg)
    return cond


def fail_now():
    for e in ERRORS:
        print("CHECK_FAIL:", e)
    print(f"CHECK_SCENE: {len(ERRORS)} error(s)")
    sys.stdout.flush()
    raise RuntimeError(f"check_scene failed with {len(ERRORS)} error(s)")


try:
    import scene_common as sc
    from rigkit import hex_to_linear, line_widths, FACE_ROLES
except Exception as exc:  # noqa: BLE001 — 구현 전(RED)에도 의미 있는 메시지를 낸다
    req(False, f"cannot import scene_common/rigkit: {exc!r}")
    fail_now()

RIG_GROUPS = ("body", "head", "armFront", "armBack", "prop")
RIG_ROLES = FACE_ROLES | {"scroll", "seal", "seal-mark", "halo"}
INK = "#1d1611"


def close(a, b, eps=1e-6):
    return all(abs(x - y) <= eps for x, y in zip(a, b))


# ── 1. 렌더 설정 ───────────────────────────────────────
characters = []  # (scene, collection)
for scene in bpy.data.scenes:
    s = scene.name
    r = scene.render
    req(r.engine == "CYCLES", f"[{s}] engine {r.engine} != CYCLES")
    cy = scene.cycles
    req(cy.pixel_filter_type == "BOX", f"[{s}] pixel filter {cy.pixel_filter_type} != BOX")
    req(abs(cy.filter_width - 1.0) < 1e-9, f"[{s}] filter width {cy.filter_width} != 1.0")
    req(not cy.use_denoising, f"[{s}] denoising on")
    req(not cy.use_adaptive_sampling, f"[{s}] adaptive sampling on")
    req(not cy.use_animated_seed and cy.seed == 0, f"[{s}] seed not fixed 0")
    req(cy.device == "CPU", f"[{s}] cycles device {cy.device} != CPU")
    req((r.resolution_x, r.resolution_y, r.resolution_percentage) == (256, 256, 100),
        f"[{s}] resolution {r.resolution_x}x{r.resolution_y}@{r.resolution_percentage}%")
    req(r.dither_intensity == 0, f"[{s}] dither {r.dither_intensity} != 0")
    stamps_on = [p.identifier for p in r.bl_rna.properties
                 if p.identifier.startswith("use_stamp") and getattr(r, p.identifier)]
    req(not stamps_on, f"[{s}] stamps on: {stamps_on}")
    req(r.film_transparent, f"[{s}] film_transparent off")
    vs = scene.view_settings
    req(vs.view_transform == "Standard", f"[{s}] view transform {vs.view_transform}")
    req(vs.look in ("None", ""), f"[{s}] look {vs.look}")
    req(vs.exposure == 0.0 and vs.gamma == 1.0, f"[{s}] exposure/gamma not neutral")
    im = r.image_settings
    req((im.file_format, im.color_mode, im.color_depth) == ("PNG", "RGBA", "8"),
        f"[{s}] image {im.file_format}/{im.color_mode}/{im.color_depth}")
    req(r.use_freestyle, f"[{s}] freestyle off")
    req(r.line_thickness_mode == "ABSOLUTE" and r.line_thickness == 1.0, f"[{s}] line thickness mode")
    h_px = scene.get("rig_h_px")
    req(isinstance(h_px, float) and h_px > 0, f"[{s}] scene rig_h_px missing")

    # ── 2. Freestyle ───────────────────────────────────
    face_ink = sc.face_ink_collection(scene, create=False)
    req(face_ink is not None, f"[{s}] no face_ink collection in scene")
    widths = line_widths(h_px or 205.0)
    for vl in scene.view_layers:
        req(vl.use_freestyle, f"[{s}/{vl.name}] view layer freestyle off")
        fs = vl.freestyle_settings
        names = sorted(ls.name for ls in fs.linesets)
        req(names == ["inner", "outer"], f"[{s}/{vl.name}] linesets {names} != ['inner','outer']")
        req([ls.name for ls in fs.linesets] == ["inner", "outer"],
            f"[{s}/{vl.name}] lineset order must be inner then outer (outer drawn on top)")
        for ls in fs.linesets:
            tag = f"[{s}/{vl.name}/{ls.name}]"
            req(ls.select_by_collection, f"{tag} select_by_collection off")
            req(ls.collection is not None and ls.collection == face_ink, f"{tag} collection is not face_ink")
            req(ls.collection_negation == "EXCLUSIVE", f"{tag} collection_negation {ls.collection_negation}")
            st = ls.linestyle
            if not req(st is not None, f"{tag} no linestyle"):
                continue
            req(close(st.color, hex_to_linear(INK)), f"{tag} color {tuple(st.color)} != linear {INK}")
            req(st.caps == "ROUND", f"{tag} caps {st.caps}")
            req(st.thickness_position == "CENTER", f"{tag} thickness position {st.thickness_position}")
            calli = [m.type for m in st.thickness_modifiers if m.type == "CALLIGRAPHY"]
            req(not calli, f"{tag} calligraphy modifier present")
            req(len(st.thickness_modifiers) == 0, f"{tag} unexpected thickness modifiers")
            want = widths["outer"] if ls.name == "outer" else widths["inner"]
            req(abs(st.thickness - want) < 1e-4, f"{tag} thickness {st.thickness} != {want}")
            want_a = 1.0 if ls.name == "outer" else 0.8
            req(abs(st.alpha - want_a) < 1e-6, f"{tag} alpha {st.alpha} != {want_a}")
            if ls.name == "outer":
                req(ls.select_external_contour, f"{tag} external contour not selected")
            else:
                req(ls.select_silhouette and ls.select_border and ls.select_edge_mark,
                    f"{tag} inner must select silhouette+border+edge_mark")
                req(not ls.select_external_contour, f"{tag} inner must not select external contour")

    for coll in scene.collection.children:
        if coll.get("rig_character"):
            characters.append((scene, coll))

req(characters, "no character collection (custom prop rig_character) found")

# ── 3. 머티리얼 ────────────────────────────────────────
for m in bpy.data.materials:
    tag = f"[material {m.name}]"
    req(not m.is_grease_pencil, f"{tag} grease pencil material")
    req(m.name != "Material" and not m.name.startswith("Material."), f"{tag} default material present")
    nt = m.node_tree
    if not req(nt is not None, f"{tag} no node tree"):
        continue
    kinds = sorted(n.bl_idname for n in nt.nodes)
    req(kinds == ["ShaderNodeEmission", "ShaderNodeOutputMaterial"], f"{tag} nodes {kinds}")
    links = [(l.from_node.bl_idname, l.to_node.bl_idname, l.to_socket.name) for l in nt.links]
    req(links == [("ShaderNodeEmission", "ShaderNodeOutputMaterial", "Surface")], f"{tag} links {links}")
req(not [o for o in bpy.data.objects if o.type in ("GPENCIL", "GREASEPENCIL")], "grease pencil objects present")

# ── 4. 파츠·피벗·카메라 (인물별) ───────────────────────
for scene, coll in characters:
    name = coll["rig_character"]
    tag = f"[{name}]"
    req(coll.get("rig_facing") in ("left", "right"), f"{tag} rig_facing {coll.get('rig_facing')}")
    face_ink = sc.face_ink_collection(scene, create=False)
    face_objs = set(face_ink.all_objects) if face_ink else set()
    objs = set(coll.all_objects) | {o for o in face_objs if o.get("rig_owner") == name}
    parts = {}
    for o in sorted(objs, key=lambda o: o.name):
        if o.type not in ("MESH", "CURVE"):
            continue
        if not req("rig_part" in o and "rig_group" in o and "rig_z" in o,
                   f"{tag} renderable {o.name} lacks rig_part/rig_group/rig_z"):
            continue
        pid, grp, z, role = o["rig_part"], o["rig_group"], o["rig_z"], o.get("rig_role")
        req(grp in RIG_GROUPS, f"{tag} {o.name} group {grp!r} not in {RIG_GROUPS}")
        req(isinstance(z, int), f"{tag} {o.name} rig_z {z!r} not int")
        req(role is None or role in RIG_ROLES, f"{tag} {o.name} role {role!r} not a RigRole")
        if role in FACE_ROLES or o in face_objs:
            req(grp == "head", f"{tag} face part {o.name} ({pid}) must be group head, got {grp}")
        req(len(o.material_slots) > 0 and all(s.material for s in o.material_slots),
            f"{tag} {o.name} has no material")
        prev = parts.setdefault(pid, (grp, z, role))
        req(prev == (grp, z, role), f"{tag} part {pid} inconsistent across objects: {prev} vs {(grp, z, role)}")
    req(parts, f"{tag} no parts")
    zs = [v[1] for v in parts.values()]
    dup = sorted({z for z in zs if zs.count(z) > 1})
    req(not dup, f"{tag} duplicate z: {dup}")
    req(face_objs & objs, f"{tag} no face curve in face_ink")
    for o in face_objs & objs:
        req(o.get("rig_owner") == name, f"{tag} face object {o.name} rig_owner {o.get('rig_owner')}")

    pivots = sc.find_pivots(coll)
    for g in sorted(set(RIG_GROUPS) | {v[0] for v in parts.values()}):
        p = pivots.get(g)
        if req(p is not None, f"{tag} missing pivot.{g}"):
            req(p.type == "EMPTY" and p.name.startswith(f"pivot.{g}"), f"{tag} pivot {p.name} bad type/name")

    cam = sc.find_camera(coll)
    if req(cam is not None, f"{tag} no camera"):
        req(cam.data.type == "ORTHO", f"{tag} camera {cam.data.type} != ORTHO")
        req(cam.get("rig_px_per_unit", 0) > 0, f"{tag} camera rig_px_per_unit missing")
        req(cam.get("rig_facing") == coll.get("rig_facing"),
            f"{tag} camera rig_facing {cam.get('rig_facing')!r} != collection {coll.get('rig_facing')!r}")
        # 인물 앞(-Y, 루트 기준)이 화면에서 facing 쪽으로 투영되어야 한다
        roots = [o for o in coll.all_objects if o.get("rig_root")]
        if req(len(roots) == 1, f"{tag} expected exactly one root (rig_root), got {len(roots)}"):
            bpy.context.view_layer.update()
            mw = roots[0].matrix_world
            o0 = mw @ Vector((0.0, 0.0, 1.0))
            o1 = mw @ Vector((0.0, -1.0, 1.0))
            dx = world_to_camera_view(scene, cam, o1).x - world_to_camera_view(scene, cam, o0).x
            want = 1 if coll.get("rig_facing") == "right" else -1
            req(dx * want > 0.05, f"{tag} forward (-Y) projects dx={dx:+.3f} (view units), "
                                  f"not toward facing {coll.get('rig_facing')!r}")
        for o in face_objs & objs:
            if o.type == "CURVE":
                want = o["rig_ink_px"] / 2.0 / cam["rig_px_per_unit"]
                req(abs(o.data.bevel_depth - want) < 1e-6,
                    f"{tag} ink {o.name} bevel {o.data.bevel_depth} != {want}")
                req(abs(o["rig_ink_px"] - line_widths(scene["rig_h_px"])["face"]) < 1e-6,
                    f"{tag} ink {o.name} width {o['rig_ink_px']} != face width")

    # 국궁 포즈 왕복: t=1 에서 머리 피벗이 움직이고 t=0 에서 원위치
    req(sc.find_bow_waist(coll) is not None, f"{tag} no bow waist registered")
    if cam is not None and pivots.get("head") is not None and sc.find_bow_waist(coll) is not None:
        canvas = (scene.render.resolution_x, scene.render.resolution_y)
        scene.camera = cam
        p0 = sc.project_pivots(scene, cam, canvas, coll)
        sc.set_bow_pose(1.0, coll)
        p1 = sc.project_pivots(scene, cam, canvas, coll)
        sc.set_bow_pose(0.0, coll)
        p2 = sc.project_pivots(scene, cam, canvas, coll)
        moved = math.dist(p0["head"], p1["head"])
        req(moved > 3.0, f"{tag} bow pose moves head pivot only {moved:.2f}px")
        req(all(math.dist(p0[k], p2[k]) < 1e-3 for k in p0), f"{tag} bow pose t=0 does not restore pivots")
        req(set(p0) == set(RIG_GROUPS), f"{tag} project_pivots keys {sorted(p0)}")
        for k, (x, y) in p0.items():
            req(0 <= x <= canvas[0] and 0 <= y <= canvas[1], f"{tag} pivot {k} off canvas {(x, y)}")

# ── 5. 메타데이터 없는 PNG ─────────────────────────────
import numpy as np  # noqa: E402

tmpdir = tempfile.mkdtemp(prefix="check_scene_")
arr = np.zeros((3, 5, 4), np.uint8)
arr[..., 0] = np.arange(5, dtype=np.uint8)[None, :] * 40
arr[..., 1] = np.arange(3, dtype=np.uint8)[:, None] * 70
arr[..., 3] = 255
arr[1, 2] = (29, 22, 17, 128)
pa, pb = os.path.join(tmpdir, "a.png"), os.path.join(tmpdir, "b.png")
sc.write_png(pa, arr)
sc.write_png(pb, arr.copy())
ba, bb = open(pa, "rb").read(), open(pb, "rb").read()
req(ba == bb, "write_png not byte-deterministic")
tags, pos = [], 8
while pos < len(ba):
    ln = struct.unpack(">I", ba[pos:pos + 4])[0]
    tags.append(ba[pos + 4:pos + 8].decode("ascii"))
    pos += 12 + ln
req(tags == ["IHDR", "sRGB", "IDAT", "IEND"], f"write_png chunks {tags}")
img = bpy.data.images.load(pa)
buf = np.empty(5 * 3 * 4, np.float32)
img.pixels.foreach_get(buf)
bpy.data.images.remove(img)
back = np.round(buf.reshape(3, 5, 4)[::-1] * 255).astype(np.uint8)
req(np.array_equal(back, arr), "write_png round trip mismatch")

# ── 6. 스모크 렌더: 인물 높이 ≈ rig_h_px, 가장자리 안 닿음 ────────
if not ERRORS:
    scene, coll = characters[0]
    rgba = sc.render_rgba(scene, os.path.join(tmpdir, "smoke.png"), coll)
    a = rgba[..., 3]
    ys = np.nonzero((a >= 1).any(axis=1))[0]
    h = int(ys.max() - ys.min() + 1) if len(ys) else 0
    want = scene["rig_h_px"]
    req(abs(h - want) <= 0.04 * want, f"smoke render bbox height {h} not within 4% of {want}")
    req(not (a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any()), "smoke render touches edge")
    print(f"CHECK_SCENE smoke: {coll['rig_character']} bbox height {h}px (target {want})")

if ERRORS:
    fail_now()
print(f"CHECK_SCENE_OK characters={[c['rig_character'] for _, c in characters]}")
