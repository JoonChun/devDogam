"""rigkit.core — 함수 목록은 __all__ 참고. PIL/numpy 는 함수 안에서 지연 import."""
import json
import os
import re

__all__ = [
    "hex_to_linear", "line_widths", "camera_view_to_canvas", "compose", "images_match",
    "alpha_bbox_height", "touches_edge", "outline_width", "ink_outline_width", "color_share", "make_halo",
    "pinholes", "enclosed_transparent",
    "build_rig", "write_index_ts", "save_webp_lossless", "save_sheet", "sheet_frame", "budget_bytes",
    "validate_rig", "image_hash", "FACE_ROLES", "HIDDEN_ROLES", "MAX_WEBP_DIM",
]

MAX_WEBP_DIM = 16383
FACE_ROLES = {"eyes-open", "eyes-closed", "eyes-happy", "mouth", "mouth-open"}
# 기본 표시 상태에서 숨기는 역할(앱 CSS 기본 숨김과 같음). 대기 합성본(postprocess)·전신 렌더 _full.png
# (render_parts)·rig 합성이 모두 이 하나를 쓴다.
HIDDEN_ROLES = frozenset({"eyes-closed", "eyes-happy", "mouth-open", "scroll", "seal", "seal-mark"})
RIG_GROUPS = ("body", "head", "armFront", "armBack", "prop")
INDEX_HEADER = (
    "// 자동 생성: art/blender/scripts/postprocess.py — 직접 고치지 말 것\n"
    '// 항목 형식: import j from "./<name>.json" 뒤 RIGS 에 `"<name>": j as RigData`\n\n'
)


def _rgb(hex_str):
    h = hex_str.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hex_to_linear(hex):  # noqa: A002
    """sRGB hex → scene-linear (표준 sRGB 전달 함수)."""
    def f(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(c) for c in _rgb(hex))


def line_widths(h_px):
    return {"outer": 0.020 * h_px, "inner": 0.012 * h_px, "face": 0.016 * h_px}


def camera_view_to_canvas(v, canvas):
    return (v[0] * canvas[0], (1 - v[1]) * canvas[1])


def compose(layers):
    """낮은 z 부터 순서대로 주어진 레이어를 알파 합성."""
    from PIL import Image
    out = Image.new("RGBA", layers[0].size, (0, 0, 0, 0))
    for im in layers:
        out = Image.alpha_composite(out, im.convert("RGBA"))
    return out


def images_match(a, b):
    import numpy as np
    return a.size == b.size and np.array_equal(np.asarray(a.convert("RGBA")), np.asarray(b.convert("RGBA")))


def image_hash(img):
    """RGBA 픽셀 해시 "sha256:<64 hex>". 크기도 넣는다(같은 바이트라도 모양이 다르면 다른 그림).
    국궁 시트가 어느 대기 합성본으로 만들어졌는지 rig JSON bow.idleHash 에 남길 때 쓴다."""
    import hashlib
    import numpy as np
    a = np.ascontiguousarray(np.asarray(img.convert("RGBA"), dtype=np.uint8))
    h = hashlib.sha256(f"{img.size[0]}x{img.size[1]}:".encode())
    h.update(a.tobytes())
    return "sha256:" + h.hexdigest()


def _alpha(img):
    import numpy as np
    return np.asarray(img.convert("RGBA"))[:, :, 3]


def alpha_bbox_height(img):
    import numpy as np
    ys = np.nonzero((_alpha(img) >= 1).any(axis=1))[0]
    return int(ys.max() - ys.min() + 1) if len(ys) else 0


def touches_edge(img, margin=1):
    a = _alpha(img) >= 1
    m = margin
    return bool(a[:m].any() or a[-m:].any() or a[:, :m].any() or a[:, -m:].any())


def outline_width(img, row, side, fill_hex):
    """row 줄을 바깥(side)에서 안쪽으로 훑어, 채움색(α255·오차 0)이 처음 나오기 직전까지의 α/255 합.
    art/spike/check_spike.py check_line 과 같은 정의. 채움색이 없으면 ValueError."""
    import numpy as np
    a = np.asarray(img.convert("RGBA"))[row]
    if side == "right":
        a = a[::-1]
    elif side != "left":
        raise ValueError("side must be 'left' or 'right'")
    fill = _rgb(fill_hex)
    width = 0.0
    for px in a:
        if px[3] == 255 and tuple(int(c) for c in px[:3]) == fill:
            return float(width)
        width += px[3] / 255.0
    raise ValueError("fill color not found in row")


def ink_outline_width(img, row, side, fill_hex, ink_hex="#1d1611"):
    """outline_width 처럼 바깥(side)에서 채움색(α255·오차 0)까지 훑되, 각 픽셀을 α/255 × 먹 비율로 센다.
    먹 비율 = 색을 채움→먹 선분에 투영한 값(0..1). 순수 먹 픽셀(가장자리의 반투명 포함)은 α/255 그대로라
    outline_width 와 같고, 선과 채움 사이의 섞인 α255 픽셀만 먹 비율만큼 센다(outline_width 는 1 로 센다 —
    채움 97% 짜리 픽셀까지 1px 로 세어 실제 4.3px 선을 5.3px 로 읽는다, Task 14 실측). 값 ≤ outline_width.
    채움색이 없으면 ValueError."""
    import numpy as np
    a = np.asarray(img.convert("RGBA"))[row].astype(float)
    if side == "right":
        a = a[::-1]
    elif side != "left":
        raise ValueError("side must be 'left' or 'right'")
    f = np.array(_rgb(fill_hex), float)
    d = np.array(_rgb(ink_hex), float) - f
    width = 0.0
    for px in a:
        if px[3] == 255 and np.array_equal(px[:3], f):
            return float(width)
        t = float(np.clip(np.dot(px[:3] - f, d) / np.dot(d, d), 0.0, 1.0))
        width += px[3] / 255.0 * t
    raise ValueError("fill color not found in row")


def pinholes(alpha):
    """bool 배열: α<128 이면서 4방향 이웃이 모두 α≥128 인 픽셀(캔버스 밖 이웃은 투명으로 본다)."""
    import numpy as np
    o = np.asarray(alpha) >= 128
    p = np.pad(o, 1, constant_values=False)
    nb = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return (~o) & nb


def enclosed_transparent(transparent):
    """bool 배열 transparent 중, 캔버스 테두리에서 transparent 위로 4방향 채우기를 해도 닿지 않는 픽셀(둘러싸인 구멍).
    주의: Image.fromarray 이미지는 numpy 버퍼를 읽기 전용으로 공유해 ImageDraw.floodfill 결과가 반영되지 않는다
    (Task 14 에서 겪음) → .copy() 한 이미지에 채운다."""
    import numpy as np
    from PIL import Image, ImageDraw
    t = np.asarray(transparent, dtype=bool)
    h, w = t.shape
    m = np.zeros((h + 2, w + 2), np.uint8)
    m[1:-1, 1:-1] = np.where(t, 255, 0)
    m[0, :] = m[-1, :] = 255
    m[:, 0] = m[:, -1] = 255
    im = Image.fromarray(m, "L").copy()
    ImageDraw.floodfill(im, (0, 0), 128)
    return np.asarray(im)[1:-1, 1:-1] == 255


def color_share(img, hexes):
    import numpy as np
    a = np.asarray(img.convert("RGBA"))
    opaque = a[:, :, 3] == 255
    n = int(opaque.sum())
    if n == 0:
        return 0.0
    hit = np.zeros(opaque.shape, dtype=bool)
    for h in hexes:
        hit |= np.all(a[:, :, :3] == np.array(_rgb(h), dtype=a.dtype), axis=2)
    return int((opaque & hit).sum()) / n


def make_halo(img, radius_px, color="#efe4c8"):
    """img 알파를 radius_px 만큼 부풀린(원형 커널) 단색 후광 이미지. 원본은 합성하지 않는다."""
    import numpy as np
    from PIL import Image
    src = _alpha(img) >= 1
    a = np.zeros(src.shape, dtype=bool)
    if radius_px > 0:
        yy, xx = np.mgrid[-radius_px:radius_px + 1, -radius_px:radius_px + 1]
        disk = (xx * xx + yy * yy) <= radius_px * radius_px
        pad = np.pad(src, radius_px)
        h, w = src.shape
        for dy, dx in zip(*np.nonzero(disk)):
            a |= pad[dy:dy + h, dx:dx + w]
    else:
        a = src
    a = (a * 255).astype(np.uint8)
    r, g, b = _rgb(color)
    res = np.zeros(a.shape + (4,), dtype=np.uint8)
    res[:, :, 0], res[:, :, 1], res[:, :, 2], res[:, :, 3] = r, g, b, a
    return Image.fromarray(res, "RGBA")


def build_rig(name, facing, canvas, display, pivots, parts, bow):
    """types.ts 의 RigData 와 같은 키·형식. parts: [{id,z,group,role?}] (src 는 여기서 채운다)."""
    out_parts = []
    for p in parts:
        d = {"id": p["id"], "src": f"/characters/{name}/parts/{p['id']}.webp", "z": p["z"], "group": p["group"]}
        if p.get("role") is not None:
            d["role"] = p["role"]
        out_parts.append(d)
    return {
        "name": name,
        "facing": facing,
        "canvas": {"w": canvas[0], "h": canvas[1]},
        "display": {"w": display[0], "h": display[1]},
        "pivots": {k: [pivots[k][0], pivots[k][1]] for k in pivots},
        "parts": out_parts,
        "bow": None if bow is None else {
            "src": bow["src"], "frames": bow["frames"], "frameW": bow["frameW"], "frameH": bow["frameH"],
            **({"idleHash": bow["idleHash"]} if "idleHash" in bow else {}),
        },
    }


def write_index_ts(names, path):
    names = sorted(names)
    lines = [INDEX_HEADER]
    if names:
        for n in names:
            lines.append(f'import {_ident(n)} from "./{n}.json";\n')
        lines.append("\n")
    lines.append('import type { ManagerName, RigData } from "@/lib/rig/types";\n\n')
    if names:
        body = "".join(f'  "{n}": {_ident(n)} as RigData,\n' for n in names)
        lines.append("export const RIGS: Partial<Record<ManagerName, RigData>> = {\n" + body + "};\n")
    else:
        lines.append("export const RIGS: Partial<Record<ManagerName, RigData>> = {};\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(lines))


def _ident(name):
    return "rig_" + name.replace("-", "_")


def save_webp_lossless(img, path):
    img.save(path, "WEBP", lossless=True, exact=True, method=6)


def save_sheet(frames, path, quality=82):
    from PIL import Image
    if not 80 <= quality <= 85:
        raise ValueError(f"quality {quality} outside 80..85")
    fw, fh = frames[0].size
    if fw * len(frames) > MAX_WEBP_DIM:
        raise ValueError(f"sheet width {fw * len(frames)} > {MAX_WEBP_DIM}")
    sheet = Image.new("RGBA", (fw * len(frames), fh), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f.convert("RGBA"), (i * fw, 0))
    sheet.save(path, "WEBP", quality=quality, method=6)


def sheet_frame(sheet, i, fw):
    """가로 스트립 시트에서 i번째(0부터) 프레임 = 상자 (i·fw, 0, (i+1)·fw, 시트 높이)."""
    n = sheet.size[0] // fw
    if sheet.size[0] % fw:
        raise ValueError(f"sheet width {sheet.size[0]} is not a multiple of {fw}")
    if not 0 <= i < n:
        raise ValueError(f"frame {i} outside 0..{n - 1}")
    return sheet.crop((i * fw, 0, (i + 1) * fw, sheet.size[1]))


def budget_bytes(char_dir):
    total = 0
    for root, _, files in os.walk(char_dir):
        for fn in files:
            total += os.path.getsize(os.path.join(root, fn))
    return total


def validate_rig(rig):
    errs = []
    parts = rig.get("parts", [])
    ids = [p["id"] for p in parts]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        errs.append(f"duplicate part id: {i}")
    zs = [p["z"] for p in parts]
    for z in sorted({z for z in zs if zs.count(z) > 1}):
        errs.append(f"duplicate z: {z}")
    for p in parts:
        if p["group"] == "prop" and "sword" in p["id"]:
            errs.append(f"sword part in prop group: {p['id']}")
        if p.get("role") in FACE_ROLES and p["group"] != "head":
            errs.append(f"face part {p['id']} (role {p['role']}) must be in group head, got {p['group']}")
    pivots = rig.get("pivots", {})
    for g in sorted({p["group"] for p in parts} | set(RIG_GROUPS)):
        if g not in pivots:
            errs.append(f"missing pivot: {g}")
    bow = rig.get("bow")
    if bow is not None:
        if bow["frames"] != 12:
            errs.append(f"bow.frames must be 12, got {bow['frames']}")
        if bow["frames"] * bow["frameW"] > MAX_WEBP_DIM:
            errs.append(f"bow sheet width {bow['frames'] * bow['frameW']} > {MAX_WEBP_DIM}")
        h = bow.get("idleHash")
        if h is not None and not (isinstance(h, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", h)):
            errs.append(f"bow.idleHash must be 'sha256:<64 hex>', got {h!r}")
    return errs
