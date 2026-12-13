"""파츠 렌더 후처리(시스템 python3 + Pillow + numpy). 블렌더 내장 파이썬에는 Pillow 가 없어 여기서 한다.

  python3 art/blender/scripts/postprocess.py parts --name <ManagerName> --build <dir>
      [--verify <dir2>] [--preview <png>] [--no-write]

순서(하나라도 실패하면 종료 코드 1, 산출물을 쓰기 전에 멈춘다):
  1. meta.json·파츠 PNG 읽기 → compose 로 합성 미리보기(기본 표시 상태: 감은 눈·^^ 눈·벌린 입 제외)
  2. --verify: 두 빌드 폴더의 PNG 이름 집합·모든 PNG(images_match + 바이트)·meta.json 이 같아야 한다(결정성)
  3. 화풍 수치(§5.0, 계획 Step 3): 캐릭터 bbox 높이 = 캔버스의 0.75~0.85, 몸통 중간 줄 외곽선 폭 =
     line_widths(H)["outer"] ±20%(먹 비율 보정 폭, 가운데 ±2줄 평균, 양쪽), color_share(body, [단령, 깃, 먹선]) ≥ 0.9, 가장자리 안 닿음
  4. ±8° 구멍 검사(관문 뒤 확정 정의): 회전 그룹(head ±4°, armFront·armBack·prop ±8°)마다 그 그룹 파츠만
     피벗 기준 BICUBIC 회전 → 전체 합성 → 피벗 반경 16px 안에서
       (a) α<128 이면서 4방향 이웃이 모두 α≥128 인 픽셀
       (b) 회전 전 α≥128 → 회전 후 α<128 이면서 합집합 실루엣에 둘러싸인 픽셀
           (캔버스 테두리에서 α<128 위로 채우기를 해도 닿지 않는 픽셀)
     이 하나라도 있으면 실패
  5. 파츠 WebP 무손실(public/characters/<name>/parts/<id>.webp, 다시 읽어 PNG 와 같은지 확인)
  6. build_rig → validate_rig(오류 있으면 실패) → src/data/rigs/<name>.json, index.ts(있는 rig 이름 정렬)
--no-write 면 5·6 의 파일 쓰기를 건너뛴다(검사만; 일부러 망가뜨린 빌드로 검사가 실패하는지 볼 때).
배경은 관문 1 결정 (a) 한지라 후광 파츠를 만들지 않는다(--halo 는 거부).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from rigkit import (alpha_bbox_height, build_rig, budget_bytes, color_share, compose, images_match,  # noqa: E402
                    line_widths, outline_width, save_webp_lossless, touches_edge, validate_rig,
                    write_index_ts)

DISPLAY = (128, 128)  # DISPLAY_BOX (src/lib/rig/constants.ts)
HIDDEN_ROLES = {"eyes-closed", "eyes-happy", "mouth-open", "scroll", "seal", "seal-mark"}  # CSS 기본 숨김
ROTATIONS = {"head": 4.0, "armFront": 8.0, "armBack": 8.0, "prop": 8.0}
HOLE_RADIUS = 16
BBOX_RANGE = (0.75, 0.85)
LINE_TOL = 0.20
SHARE_MIN = 0.90
# 인물별 body 파츠 색(단령·깃·먹선)
BODY_COLORS = {
    "planner-dojeon": ["#2C5F8D", "#f4ecd8", "#1d1611"],
}
INK = "#1d1611"


class Fail(Exception):
    pass


def log(msg):
    print(msg, flush=True)


def load_build(d):
    with open(os.path.join(d, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    imgs = {p["id"]: Image.open(os.path.join(d, p["id"] + ".png")).convert("RGBA") for p in meta["parts"]}
    for pid, im in imgs.items():
        if list(im.size) != meta["canvas"]:
            raise Fail(f"part {pid} size {im.size} != canvas {meta['canvas']}")
    return meta, imgs


def visible_parts(meta):
    return [p for p in sorted(meta["parts"], key=lambda p: p["z"]) if p.get("role") not in HIDDEN_ROLES]


def composite(meta, imgs, override=None):
    override = override or {}
    return compose([override.get(p["id"], imgs[p["id"]]) for p in visible_parts(meta)])


# ── 2. 결정성 ──────────────────────────────────────────
def verify(a, b):
    pa = sorted(f for f in os.listdir(a) if f.endswith(".png"))
    pb = sorted(f for f in os.listdir(b) if f.endswith(".png"))
    if pa != pb:
        raise Fail(f"verify: PNG sets differ: {sorted(set(pa) ^ set(pb))}")
    bad_px, bad_bytes = [], []
    for f in pa:
        with Image.open(os.path.join(a, f)) as ia, Image.open(os.path.join(b, f)) as ib:
            if not images_match(ia, ib):
                bad_px.append(f)
        if open(os.path.join(a, f), "rb").read() != open(os.path.join(b, f), "rb").read():
            bad_bytes.append(f)
    ma = open(os.path.join(a, "meta.json"), "rb").read()
    mb = open(os.path.join(b, "meta.json"), "rb").read()
    log(f"VERIFY pngs={len(pa)} pixel_mismatch={bad_px} byte_mismatch={bad_bytes} meta_equal={ma == mb}")
    if bad_px or bad_bytes or ma != mb:
        raise Fail("verify: builds differ (non-deterministic render)")


# ── 3. 화풍 수치 ───────────────────────────────────────
def _bbox(alpha):
    ys, xs = np.nonzero(alpha >= 1)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def ink_outline_width(img, row, side, fill_hex, ink_hex=INK):
    """outline_width 와 같이 바깥에서 채움색(α255·오차 0)까지 훑되, 각 픽셀을 α/255 × 먹 비율로 센다.
    먹 비율 = 색을 채움→먹 선분에 투영한 값(0..1). 순수 먹 픽셀(가장자리의 반투명 포함)은 α/255 그대로."""
    a = np.asarray(img.convert("RGBA"))[row].astype(float)
    if side == "right":
        a = a[::-1]
    f = np.array([int(fill_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
    k = np.array([int(ink_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
    d = k - f
    width = 0.0
    for px in a:
        if px[3] == 255 and np.array_equal(px[:3], f):
            return float(width)
        t = float(np.clip(np.dot(px[:3] - f, d) / np.dot(d, d), 0.0, 1.0))
        width += px[3] / 255.0 * t
    raise ValueError("fill color not found in row")


def style_metrics(name, meta, imgs, preview):
    errs = []
    canvas_h = meta["canvas"][1]
    H = alpha_bbox_height(preview)
    ratio = H / canvas_h
    log(f"STYLE bbox_height={H}px canvas={canvas_h} ratio={ratio:.4f} (range {BBOX_RANGE})")
    if not BBOX_RANGE[0] <= ratio <= BBOX_RANGE[1]:
        errs.append(f"bbox height ratio {ratio:.4f} outside {BBOX_RANGE}")

    colors = BODY_COLORS.get(name)
    if colors is None:
        raise Fail(f"no BODY_COLORS for {name}")
    fill = colors[0]
    target = line_widths(H)["outer"]
    # 몸통 중간 줄 = body 파츠 bbox 의 가운데 줄(±2 줄, 양쪽).
    # 단언 = 먹 비율 보정 폭(ink_outline_width) 5줄 평균. rigkit.outline_width(브리프가 든 함수, 스파이크 정의)는
    # 채움색과 정확히 같지 않은 α255 픽셀을 통째로 1px 로 센다 — 선과 채움 사이 섞인 픽셀 1~2개(채움 97% 짜리 포함)
    # 때문에 실제 폭 4.1~4.3px 이 4.8~5.4px 로 읽혀 위상에 따라 합격·불합격이 갈린다(Task 14 보고서 실측).
    # 그래서 같은 목표·같은 ±20% 를 먹 비율로 재고, rigkit 값은 참고로 함께 출력한다.
    _, by0, _, by1 = _bbox(np.asarray(imgs["body"])[:, :, 3])
    mid = (by0 + by1) // 2
    lo, hi = target * (1 - LINE_TOL), target * (1 + LINE_TOL)
    for side in ("left", "right"):
        try:
            raw = [round(outline_width(preview, r, side, fill), 3) for r in range(mid - 2, mid + 3)]
            ws = [ink_outline_width(preview, r, side, fill) for r in range(mid - 2, mid + 3)]
        except ValueError as exc:
            errs.append(f"outline rows {mid - 2}..{mid + 2} {side}: {exc}")
            continue
        w = sum(ws) / len(ws)
        ok = lo <= w <= hi
        log(f"STYLE outline rows={mid - 2}..{mid + 2} side={side} ink_weighted={[round(x, 3) for x in ws]} "
            f"mean={w:.3f}px target={target:.3f} range=[{lo:.3f},{hi:.3f}] {'ok' if ok else 'FAIL'} "
            f"(info rigkit.outline_width={raw})")
        if not ok:
            errs.append(f"outline width {side} mean {w:.3f} not within ±{LINE_TOL:.0%} of {target:.3f}")

    share = color_share(imgs["body"], colors)
    log(f"STYLE color_share(body, {colors})={share:.4f} (>= {SHARE_MIN})")
    if share < SHARE_MIN:
        errs.append(f"body color share {share:.4f} < {SHARE_MIN}")

    edge = touches_edge(preview)
    log(f"STYLE touches_edge={edge}")
    if edge:
        errs.append("preview touches canvas edge")
    for pid, im in imgs.items():
        if touches_edge(im):
            errs.append(f"part {pid} touches canvas edge")
    return errs


# ── 4. 회전 구멍 ───────────────────────────────────────
def _enclosed(transparent):
    """transparent(bool) 중 캔버스 테두리에서 transparent 위로 4방향 채우기를 해도 닿지 않는 픽셀."""
    h, w = transparent.shape
    m = np.zeros((h + 2, w + 2), np.uint8)
    m[1:-1, 1:-1] = np.where(transparent, 255, 0)
    m[0, :] = m[-1, :] = 255
    m[:, 0] = m[:, -1] = 255
    im = Image.fromarray(m, "L").copy()  # fromarray 는 읽기 전용 버퍼를 공유해 floodfill 이 반영되지 않는다
    ImageDraw.floodfill(im, (0, 0), 128)
    return np.asarray(im)[1:-1, 1:-1] == 255


def pinholes(alpha):
    """α<128 이면서 4방향 이웃이 모두 α≥128."""
    o = alpha >= 128
    p = np.pad(o, 1, constant_values=False)
    nb = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return (~o) & nb


def hole_check(meta, imgs, base_alpha):
    h, w = base_alpha.shape
    yy, xx = np.mgrid[0:h, 0:w]
    vis_ids = {p["id"] for p in visible_parts(meta)}
    errs, rows = [], []
    for group, deg in ROTATIONS.items():
        members = [p["id"] for p in meta["parts"] if p["group"] == group and p["id"] in vis_ids]
        if not members:
            continue
        piv = meta["pivots"][group]
        near = (xx + 0.5 - piv[0]) ** 2 + (yy + 0.5 - piv[1]) ** 2 <= HOLE_RADIUS ** 2
        for d in (deg, -deg):
            override = {pid: imgs[pid].rotate(d, resample=Image.BICUBIC, center=(piv[0], piv[1]))
                        for pid in members}
            after = np.asarray(composite(meta, imgs, override))[:, :, 3]
            a = int((near & pinholes(after)).sum())
            lost = (base_alpha >= 128) & (after < 128)
            b = int((near & lost & _enclosed(after < 128)).sum())
            rows.append(f"HOLES group={group} deg={d:+.0f} pivot=({piv[0]:.1f},{piv[1]:.1f}) r={HOLE_RADIUS} "
                        f"pinholes={a} enclosed_uncovered={b} (info: uncovered_near={int((near & lost).sum())})")
            if a or b:
                errs.append(f"rotation holes: {group} {d:+.0f}deg pinholes={a} enclosed={b}")
    for r in rows:
        log(r)
    return errs


# ── 5·6. 산출물 ────────────────────────────────────────
def write_outputs(name, meta, imgs):
    part_dir = os.path.join(REPO, "public", "characters", name, "parts")
    os.makedirs(part_dir, exist_ok=True)
    keep = {p["id"] + ".webp" for p in meta["parts"]}
    for fn in os.listdir(part_dir):
        if fn.endswith(".webp") and fn not in keep:
            os.remove(os.path.join(part_dir, fn))
    for p in meta["parts"]:
        path = os.path.join(part_dir, p["id"] + ".webp")
        save_webp_lossless(imgs[p["id"]], path)
        with Image.open(path) as back:
            if not images_match(back, imgs[p["id"]]):
                raise Fail(f"webp round trip mismatch: {p['id']}")
    parts = [{"id": p["id"], "z": p["z"], "group": p["group"], "role": p.get("role")}
             for p in sorted(meta["parts"], key=lambda p: p["z"])]
    rig = build_rig(name, meta["facing"], tuple(meta["canvas"]), DISPLAY, meta["pivots"], parts, None)
    errs = validate_rig(rig)
    if errs:
        for e in errs:
            log(f"VALIDATE_FAIL {e}")
        raise Fail(f"validate_rig: {len(errs)} error(s)")
    rig_dir = os.path.join(REPO, "src", "data", "rigs")
    with open(os.path.join(rig_dir, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(rig, f, indent=2, ensure_ascii=False)
        f.write("\n")
    names = sorted(fn[:-5] for fn in os.listdir(rig_dir) if fn.endswith(".json"))
    write_index_ts(names, os.path.join(rig_dir, "index.ts"))
    char_dir = os.path.join(REPO, "public", "characters", name)
    log(f"WROTE {len(parts)} webp -> {os.path.relpath(part_dir, REPO)}, rig -> src/data/rigs/{name}.json, "
        f"index.ts names={names}, budget_bytes={budget_bytes(char_dir)}")
    for p in parts:
        size = os.path.getsize(os.path.join(part_dir, p["id"] + ".webp"))
        log(f"  part {p['id']:<14} z={p['z']:<3} group={p['group']:<9} role={p['role']} bytes={size}")


def cmd_parts(args):
    if args.halo:
        raise Fail("--halo: gate 1 chose background (a) hanji — halo parts are not produced")
    build = os.path.abspath(args.build)
    meta, imgs = load_build(build)
    if meta["name"] != args.name:
        raise Fail(f"meta name {meta['name']} != --name {args.name}")
    if "body" not in imgs:
        raise Fail("no body part")
    errs = []
    preview = composite(meta, imgs)
    if args.preview:
        os.makedirs(os.path.dirname(os.path.abspath(args.preview)), exist_ok=True)
        preview.save(args.preview)
        log(f"PREVIEW {args.preview}")
    full = os.path.join(build, "_full.png")
    if os.path.exists(full):  # 참고값: 전신 렌더와의 차이(기준은 합성본 — 같을 필요 없음)
        fa = np.asarray(Image.open(full).convert("RGBA")).astype(int)
        pa = np.asarray(preview).astype(int)
        diff = np.abs(fa - pa).max(axis=2) > 8
        union = (fa[:, :, 3] > 0) | (pa[:, :, 3] > 0)
        log(f"INFO composite vs full render: {diff.sum()} px differ ({diff.sum() / max(1, union.sum()):.2%} of union)")
    if args.verify:
        verify(build, os.path.abspath(args.verify))
    errs += style_metrics(args.name, meta, imgs, preview)
    errs += hole_check(meta, imgs, np.asarray(preview)[:, :, 3])
    if errs:
        for e in errs:
            log(f"CHECK_FAIL {e}")
        raise Fail(f"{len(errs)} check(s) failed")
    if args.no_write:
        log("NO_WRITE: checks passed, outputs not written")
    else:
        write_outputs(args.name, meta, imgs)
    log(f"POSTPROCESS_OK {args.name}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="postprocess.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parts")
    p.add_argument("--name", required=True)
    p.add_argument("--build", required=True)
    p.add_argument("--verify")
    p.add_argument("--preview")
    p.add_argument("--halo", action="store_true")
    p.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "parts":
            cmd_parts(args)
    except Fail as exc:
        log(f"POSTPROCESS_FAIL {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
