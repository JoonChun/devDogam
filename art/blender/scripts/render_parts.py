"""인물 한 명의 파츠를 하나씩 단독 렌더해 메타데이터 없는 PNG 와 meta.json 을 쓴다(블렌더 안에서만).

실행:
  setarch -R blender -b --factory-startup --python-exit-code 1 art/blender/managers.blend \
      -P art/blender/scripts/render_parts.py -- --name <ManagerName> --out <dir> [--no-full]

출력(<dir>):
  <part>.png   파츠마다 그 파츠 오브젝트만 보이게(다른 렌더 대상은 hide_render) 렌더한 RGBA
  _full.png    전신 렌더(검수용 차이 비교. 기준 그림은 파츠 합성본 — §5.2 모델링 규칙 1). --no-full 이면 생략.
               기본 표시 상태 = rigkit.HIDDEN_ROLES 제외(postprocess 합성본과 같은 집합). 빌드 폴더에만 남고
               커밋되지 않으며, postprocess parts 의 INFO 차이 로그에만 쓰인다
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
from rigkit import HIDDEN_ROLES  # noqa: E402  (postprocess 대기 합성본과 같은 기본 숨김 역할)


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
    coll, cam = sc.character_and_camera(scene, name)
    sc.set_bow_pose(0.0, coll)  # 대기 자세

    parts, mine, renderables = sc.collect_parts(scene, coll)

    canvas = (scene.render.resolution_x, scene.render.resolution_y)
    os.makedirs(out, exist_ok=True)
    for fn in os.listdir(out):  # 이전 실행의 남은 파츠가 섞이지 않게
        if fn.endswith(".png") or fn == "meta.json":
            os.remove(os.path.join(out, fn))
    tmp = os.path.join(out, "_tmp_render.png")
    sc.render_part_pngs(scene, coll, parts, renderables, out, tmp)
    if full:
        saved = {o: o.hide_render for o in renderables}
        try:
            for o in renderables:
                o.hide_render = not (o in mine and parts[o["rig_part"]]["role"] not in HIDDEN_ROLES)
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
