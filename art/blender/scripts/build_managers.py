"""매니저 인물들을 빈 씬에서 절차적으로 만들어 .blend 로 저장한다. 스크립트가 원본, .blend 는 확인용 산출물.

실행:
  setarch -R blender -b --factory-startup --python-exit-code 1 \
      -P art/blender/scripts/build_managers.py -- <out.blend> [--only <ManagerName>]

인물마다 컬렉션(<ManagerName>, 커스텀 속성 rig_character·rig_facing)과 정사영 카메라를 만든다.
--only 가 없으면 characters/ 에 모듈 파일이 있는 인물만 만든다.
"""
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import scene_common as sc  # noqa: E402
from characters import MODULES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def parse(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    only = None
    if "--only" in args:
        i = args.index("--only")
        if i + 1 >= len(args):
            raise SystemExit("--only needs a ManagerName")
        only = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        raise SystemExit("usage: ... -P build_managers.py -- <out.blend> [--only <ManagerName>]")
    return os.path.abspath(args[0]), only


def main():
    out, only = parse(sys.argv)
    if only is not None and only not in MODULES:
        raise SystemExit(f"unknown ManagerName {only!r}; known: {sorted(MODULES)}")
    names = [only] if only else [n for n in MODULES
                                 if os.path.exists(os.path.join(HERE, "characters", MODULES[n] + ".py"))]
    if not names:
        raise SystemExit("no character modules found")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "managers"
    sc.setup_render(scene, sc.CANVAS)
    sc.setup_freestyle(scene, sc.H_PX)
    face_ink = sc.face_ink_collection(scene)

    first_cam = None
    for name in names:
        mod = importlib.import_module("characters." + MODULES[name])
        coll = bpy.data.collections.new(name)
        scene.collection.children.link(coll)
        coll["rig_character"] = name
        coll["rig_facing"] = mod.FACING
        # 화풍 검사용 색(render_parts → meta.json → postprocess). 문자열 배열은 IDProperty 로 못 넣어 JSON 문자열로 둔다.
        coll["rig_style"] = json.dumps({
            "outline_fills": [{"hex": h, "label": lab} for h, lab in mod.OUTLINE_FILLS],
            "body_colors": list(mod.BODY_COLORS),
        }, sort_keys=True)
        before = set(bpy.data.objects)
        mod.build(coll)
        new = set(bpy.data.objects) - before
        for o in new:
            o["rig_owner"] = name
        cam = sc.setup_camera(scene, mod.FACING, collection=coll)
        cam["rig_owner"] = name
        geo = [o for o in coll.all_objects if o.type in ("MESH", "CURVE")]
        ppu = sc.fit_camera(cam, geo, sc.H_PX, sc.CANVAS)
        sc.update_ink_widths([o for o in new if o.name in face_ink.all_objects], ppu)
        first_cam = first_cam or cam
        print(f"BUILT {name}: parts={len({o['rig_part'] for o in new if 'rig_part' in o})} "
              f"px_per_unit={ppu:.3f}")
    scene.camera = first_cam

    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("BUILD_MANAGERS_OK", out)


main()
