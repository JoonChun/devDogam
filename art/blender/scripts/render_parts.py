"""인물 한 명의 파츠를 하나씩 단독 렌더해 메타데이터 없는 PNG 와 meta.json 을 쓴다(블렌더 안에서만).

실행:
  setarch -R blender -b --factory-startup --python-exit-code 1 art/blender/managers.blend \
      -P art/blender/scripts/render_parts.py -- --name <ManagerName> --out <dir> [--no-full]

출력(<dir>):
  <part>.png   파츠마다 그 파츠 오브젝트만 보이게(다른 렌더 대상은 hide_render) 렌더한 RGBA
  _full.png    전신 렌더(검수용 차이 비교. 기준 그림은 파츠 합성본 — §5.2 모델링 규칙 1). --no-full 이면 생략
  meta.json    name·facing·canvas·h_px·px_per_unit·pivots(캔버스 px)·parts[{id,z,group,role}]
               ·outline_fills[{hex,label}](첫째 = 몸통)·body_colors — 인물 모듈이 선언한 화풍 검사 색

holdout 을 쓰지 않는다: 가려진 부분까지 다 그려야 파츠가 움직일 때 구멍이 안 생긴다(§5.2 렌더 규칙).
Pillow 가 없으므로 합성·WebP·rig JSON 은 postprocess.py(시스템 python3)가 한다.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import scene_common as sc  # noqa: E402


def parse(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    opts = {"--name": None, "--out": None}
    full = True
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--no-full":
            full = False
            i += 1
        elif a in opts:
            if i + 1 >= len(args):
                raise SystemExit(f"{a} needs a value")
            opts[a] = args[i + 1]
            i += 2
        else:
            raise SystemExit(f"unknown argument {a!r}")
    if not opts["--name"] or not opts["--out"]:
        raise SystemExit("usage: <blend> -P render_parts.py -- --name <ManagerName> --out <dir> [--no-full]")
    return opts["--name"], os.path.abspath(opts["--out"]), full


def main():
    name, out, full = parse(sys.argv)
    scene = bpy.context.scene
    coll = next((c for c in sc.character_collections(scene) if c["rig_character"] == name), None)
    if coll is None:
        raise RuntimeError(f"no character collection {name!r}; have "
                           f"{[c['rig_character'] for c in sc.character_collections(scene)]}")
    cam = sc.find_camera(coll)
    if cam is None:
        raise RuntimeError(f"{name}: no camera")
    if cam.get("rig_facing") != coll.get("rig_facing"):
        raise RuntimeError(f"{name}: camera facing {cam.get('rig_facing')} != {coll.get('rig_facing')}")
    scene.camera = cam
    sc.set_bow_pose(0.0, coll)  # 대기 자세

    face_ink = sc.face_ink_collection(scene, create=False)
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

    canvas = (scene.render.resolution_x, scene.render.resolution_y)
    os.makedirs(out, exist_ok=True)
    for fn in os.listdir(out):  # 이전 실행의 남은 파츠가 섞이지 않게
        if fn.endswith(".png") or fn == "meta.json":
            os.remove(os.path.join(out, fn))
    tmp = os.path.join(out, "_tmp_render.png")
    saved = {o: o.hide_render for o in renderables}
    try:
        for pid in sorted(parts, key=lambda k: parts[k]["z"]):
            show = set(parts[pid]["objects"])
            for o in renderables:
                o.hide_render = o not in show
            rgba = sc.render_rgba(scene, tmp, coll)
            if not rgba[..., 3].any():
                raise RuntimeError(f"{name}: part {pid} rendered empty")
            sc.write_png(os.path.join(out, f"{pid}.png"), rgba)
            print(f"PART {pid} z={parts[pid]['z']} group={parts[pid]['group']} role={parts[pid]['role']}")
        if full:
            hidden_by_default = {"eyes-closed", "eyes-happy", "mouth-open"}
            for o in renderables:
                o.hide_render = not (o in mine and parts[o["rig_part"]]["role"] not in hidden_by_default)
            sc.write_png(os.path.join(out, "_full.png"), sc.render_rgba(scene, tmp, coll))
    finally:
        for o, h in saved.items():
            o.hide_render = h

    style = json.loads(coll["rig_style"]) if "rig_style" in coll else {}
    meta = {
        "name": name,
        "outline_fills": style.get("outline_fills", []),
        "body_colors": style.get("body_colors", []),
        "facing": coll["rig_facing"],
        "canvas": list(canvas),
        "h_px": float(scene["rig_h_px"]),
        "px_per_unit": round(float(cam["rig_px_per_unit"]), 6),
        "pivots": sc.project_pivots(scene, cam, canvas, coll),
        "parts": [{k: parts[p][k] for k in ("id", "z", "group", "role")}
                  for p in sorted(parts, key=lambda k: parts[k]["z"])],
    }
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    print(f"RENDER_PARTS_OK {name} parts={len(parts)} -> {out}")


main()
