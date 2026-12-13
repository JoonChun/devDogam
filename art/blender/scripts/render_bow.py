"""인물 한 명의 국궁 포즈 13개(t = k/12, k = 0..12)마다 파츠를 하나씩 단독 렌더한다(블렌더 안에서만).

실행:
  setarch -R blender -b --factory-startup --python-exit-code 1 art/blender/managers.blend \
      -P art/blender/scripts/render_bow.py -- --name <ManagerName> --out <dir>

출력(<dir>):
  k<kk>/<part>.png  포즈 k 에서 그 파츠 오브젝트만 보이게 렌더한 RGBA(메타데이터 없는 PNG). k00 = 대기 자세
  meta.json         name·facing·canvas·poses[k/12]·parts[{id,z,group,role}] (z 순)

포즈는 scene_common.set_bow_pose(t)(easeInOut = CSS cubic-bezier(0.42,0,0.58,1), 허리 22.5°×e, 팔 공수 보간)이다.
기본 숨김 파츠(감은 눈·벌린 입·반려 두루마리 등)도 그대로 렌더한다 — 어떤 파츠를 합성할지는 postprocess.py bow 가
대기 합성과 같은 규칙(visible_parts)으로 고른다. 합성·시트 WebP·rig JSON 은 postprocess.py(시스템 python3)가 한다.
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import scene_common as sc  # noqa: E402

POSES = 13  # k = 0..12 (k=0 은 대기 파츠 그대로, 시트에는 k=1..12)


def parse(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    opts = {"--name": None, "--out": None}
    i = 0
    while i < len(args):
        a = args[i]
        if a in opts:
            if i + 1 >= len(args):
                raise SystemExit(f"{a} needs a value")
            opts[a] = args[i + 1]
            i += 2
        else:
            raise SystemExit(f"unknown argument {a!r}")
    if not opts["--name"] or not opts["--out"]:
        raise SystemExit("usage: <blend> -P render_bow.py -- --name <ManagerName> --out <dir>")
    return opts["--name"], os.path.abspath(opts["--out"])


def main():
    name, out = parse(sys.argv)
    scene = bpy.context.scene
    coll, _cam = sc.character_and_camera(scene, name)
    parts, _mine, renderables = sc.collect_parts(scene, coll)

    os.makedirs(out, exist_ok=True)
    for fn in os.listdir(out):  # 이전 실행의 남은 포즈가 섞이지 않게
        path = os.path.join(out, fn)
        if fn.startswith("k") and os.path.isdir(path):
            shutil.rmtree(path)
        elif fn == "meta.json":
            os.remove(path)
    tmp = os.path.join(out, "_tmp_render.png")
    poses = [k / (POSES - 1) for k in range(POSES)]
    try:
        for k, t in enumerate(poses):
            sc.set_bow_pose(t, coll)
            kdir = os.path.join(out, f"k{k:02d}")
            os.makedirs(kdir)
            print(f"POSE k={k:02d} t={t:.6f} ease={sc.ease_in_out(t):.6f}")
            sc.render_part_pngs(scene, coll, parts, renderables, kdir, tmp)
    finally:
        sc.set_bow_pose(0.0, coll)

    canvas = (scene.render.resolution_x, scene.render.resolution_y)
    meta = {
        "name": name,
        "facing": coll["rig_facing"],
        "canvas": list(canvas),
        "poses": [round(t, 6) for t in poses],
        "parts": [{k: parts[p][k] for k in ("id", "z", "group", "role")}
                  for p in sorted(parts, key=lambda k: parts[k]["z"])],
    }
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    print(f"RENDER_BOW_OK {name} poses={POSES} parts={len(parts)} -> {out}")


main()
