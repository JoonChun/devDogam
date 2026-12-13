"""파츠 렌더 후처리(시스템 python3 + Pillow + numpy). 블렌더 내장 파이썬에는 Pillow 가 없어 여기서 한다.

  python3 art/blender/scripts/postprocess.py parts --name <ManagerName> --build <dir>
      [--verify <dir2>] [--preview <png>] [--no-write]

순서(하나라도 실패하면 종료 코드 1, 산출물을 쓰기 전에 멈춘다):
  1. meta.json·파츠 PNG 읽기 → compose 로 합성 미리보기(기본 표시 상태: 감은 눈·^^ 눈·벌린 입 제외)
  2. --verify: 두 빌드 폴더의 PNG 이름 집합·모든 PNG(images_match + 바이트)·meta.json 이 같아야 한다(결정성)
  3. 화풍 수치(§5.0, 계획 Step 3): 캐릭터 bbox 높이 = 캔버스의 0.75~0.85, 몸통 중간 줄 외곽선 폭 =
     line_widths(H)["outer"] ±20%(rigkit.ink_outline_width, 가운데에서 가까운 외곽 5줄 평균, 양쪽 — 외곽 채움색은 meta.json outline_fills),
     color_share(body, meta.json body_colors) ≥ 0.9, 가장자리 안 닿음
  4. ±8° 구멍 검사(관문 뒤 확정 정의): 회전 그룹(head ±4°, armFront·armBack·prop ±8°)마다 그 그룹 파츠만
     피벗 기준 BICUBIC 회전 → 전체 합성 → 피벗 반경 16px 안에서
       (a) α<128 이면서 4방향 이웃이 모두 α≥128 인 픽셀
       (b) 회전 전 α≥128 → 회전 후 α<128 이면서 합집합 실루엣에 둘러싸인 픽셀
           (캔버스 테두리에서 α<128 위로 채우기를 해도 닿지 않는 픽셀)
     이 하나라도 있으면 실패
  5. 파츠 WebP 무손실(public/characters/<name>/parts/<id>.webp, 다시 읽어 PNG 와 같은지 확인)
  6. build_rig → validate_rig(오류 있으면 실패) → src/data/rigs/<name>.json, index.ts(있는 rig 이름 정렬)

  python3 art/blender/scripts/postprocess.py bow --name <ManagerName> --build <render_bow 폴더>
      --parts-build <render_parts 폴더> [--quality 82] [--preview <png>] [--no-write]

  국궁 시트(계획 Task 18): 포즈 k = 0..12 마다 대기 합성과 같은 파츠(visible_parts, rig z 순)를 합성한다.
  0. rig JSON(src/data/rigs/<name>.json)이 없거나 커밋된 파츠 WebP(public/characters/<name>/parts)가 하나라도
     없으면 실패(종료 1) — parts 를 먼저 돌린다.
  1. k=0 합성본이 --parts-build 의 대기 합성본과 images_match 가 아니면 실패(종료 1). 커밋된 파츠 WebP
     합성본과도 같아야 한다(앱이 그리는 그림과 시트가 같은 자리).
  2. 모든 프레임 touches_edge False(캔버스 여백).
  3. k=1..12 의 12프레임을 save_sheet(quality) → public/characters/<name>/bow.webp, rig JSON 의 bow 만
     {src, frames:12, frameW, frameH} 로 바꾼다(파츠·피벗은 그대로, validate_rig 통과해야 함).
  bow 는 rig JSON bow.idleHash 에 그 시트를 만든 대기 합성본의 image_hash 를 남긴다.
  parts 하위 명령은 rig JSON 을 다시 쓸 때 이미 있는 bow 를 지우지 않는다(bow.webp 가 있을 때). 단, 새 대기
  합성본의 해시가 bow.idleHash 와 다르면(또는 idleHash 가 없으면) 낡은 시트라 bow 를 null 로 내리고
  STALE_BOW 경고를 찍는다(종료 0). 실패(종료 1)로 막지 않는 까닭: bow 는 커밋된 파츠 WebP 와 k=0 이 같아야
  하므로, parts 가 막히면 bow 도 돌 수 없는 교착이 된다. bow 가 null 이면 앱은 국궁 동안 파츠를 그대로
  보여 준다(data-bow="false") — 다른 그림의 시트가 섞이는 일은 없다. 경고를 보면 bow 를 다시 돌린다.

  python3 art/blender/scripts/postprocess.py stamp-bow --name <ManagerName>
  idleHash 가 생기기 전에 만든 bow 에 커밋된 파츠 WebP 합성본의 해시를 적는다(이행용, WebP 는 안 건드림).
  그 시트가 지금 커밋된 파츠로 만들어졌다는 것을 확인했을 때만 쓴다. 이미 다른 idleHash 가 있으면 실패.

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
from PIL import Image  # noqa: E402

from rigkit import (HIDDEN_ROLES, alpha_bbox_height, build_rig, budget_bytes, color_share, compose,  # noqa: E402
                    enclosed_transparent, images_match, ink_outline_width, line_widths, outline_width, pinholes,
                    image_hash, save_sheet, save_webp_lossless, sheet_frame, touches_edge, validate_rig,
                    write_index_ts)

DISPLAY = (128, 128)  # DISPLAY_BOX (src/lib/rig/constants.ts)
BOW_FRAMES = 12  # BOW_FRAMES (src/lib/rig/constants.ts) — 시트에는 포즈 1..12, 포즈 0 은 대기 파츠
# HIDDEN_ROLES(CSS 기본 숨김)는 rigkit 에 하나로 정의 — render_parts 의 _full.png 와 같은 집합
ROTATIONS = {"head": 4.0, "armFront": 8.0, "armBack": 8.0, "prop": 8.0}
HOLE_RADIUS = 16
BBOX_RANGE = (0.75, 0.85)
LINE_TOL = 0.20
SHARE_MIN = 0.90
# 인물별 화풍 검사 색은 인물 모듈이 선언하고(OUTLINE_FILLS·BODY_COLORS) render_parts 가 meta.json 에 쓴다:
#   body_colors   = body 파츠 color_share 기대 색(첫째 = 몸통 바탕)
#   outline_fills = 외곽선 폭을 잴 때 '외곽'으로 인정하는 채움색 [{hex,label}] (첫째 = 몸통). 없으면 body_colors[0].
# 소매·갑주 테두리처럼 몸통 중간 줄의 실루엣이 되는 다른 채움색도 넣는다 — 짙은 채움색은 먹↔몸통색 선분 근처라
# 몸통색만으로 재면 그 면 전체를 먹으로 센다. 대신 채움색은 먹과 충분히 달라야 한다(FILL_MIN_CONTRAST).
FILL_MIN_CONTRAST = 2.5  # 관문 2 기준(먹선 대비 ≥2.5:1). 먹에 가까운 색을 채움으로 넣어 검사를 느슨하게 하지 못하게
INK = "#1d1611"


def _lum(hexc):
    def ch(v):
        c = v / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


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


def style_metrics(name, meta, imgs, preview):
    errs = []
    canvas_h = meta["canvas"][1]
    H = alpha_bbox_height(preview)
    ratio = H / canvas_h
    log(f"STYLE bbox_height={H}px canvas={canvas_h} ratio={ratio:.4f} (range {BBOX_RANGE})")
    if not BBOX_RANGE[0] <= ratio <= BBOX_RANGE[1]:
        errs.append(f"bbox height ratio {ratio:.4f} outside {BBOX_RANGE}")

    colors = meta.get("body_colors")
    if not colors:
        raise Fail(f"meta.json has no body_colors for {name} (character module BODY_COLORS)")
    fill = colors[0]
    target = line_widths(H)["outer"]
    # 몸통 중간 줄 = body 파츠 bbox 의 가운데 줄에서 가까운 5줄(양쪽 따로). 그 줄의 바깥 끝이 단령(몸통·소매)의
    # 외곽선일 때만 잰다: 바깥에서 채움색까지 지나는 픽셀이 모두 먹↔채움 섞임이어야 한다(두루마리·손 같은 다른 파츠가
    # 실루엣 끝이면 그 줄은 몸통 외곽선이 아니다). 두꺼운 먹선은 먹↔채움 위에 있으므로 이 선택으로 걸러지지 않는다.
    # 단언 = rigkit.ink_outline_width(섞인 픽셀은 먹 비율만) 5줄 평균. rigkit.outline_width 는 섞인 α255 픽셀을
    # 통째로 1px 로 세어 실제 4.1~4.3px 를 4.8~5.4px 로 읽으므로 참고로만 출력한다(Task 14 보고서 실측).
    _, by0, _, by1 = _bbox(np.asarray(imgs["body"])[:, :, 3])
    mid = (by0 + by1) // 2
    lo, hi = target * (1 - LINE_TOL), target * (1 + LINE_TOL)
    pa = np.asarray(preview).astype(float)
    k_rgb = np.array([int(INK[i:i + 2], 16) for i in (1, 3, 5)], float)

    decl = meta.get("outline_fills") or [{"hex": fill, "label": "body(fallback)"}]
    fills = [d["hex"] for d in decl]
    labels = {d["hex"]: d["label"] for d in decl}
    for d in decl:
        c = contrast(d["hex"], INK)
        log(f"STYLE outline fill {d['hex']} ({d['label']}) contrast_vs_ink={c:.2f}")
        if c < FILL_MIN_CONTRAST:
            raise Fail(f"outline fill {d['hex']} ({d['label']}) contrast {c:.2f} < {FILL_MIN_CONTRAST} — too close to ink")
    f_rgbs = [np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) for h in fills]

    def robe_edge(row, side):
        """이 줄의 바깥 끝이 단령(몸통·소매) 외곽선이면 그 채움색 hex, 아니면 None. 바깥에서 처음 만나는 채움색
        (α255·오차 0, fills 중 하나)까지 지나는 픽셀이 모두 먹↔그 채움색 섞임이어야 한다."""
        line = pa[row] if side == "left" else pa[row][::-1]
        for k, px in enumerate(line):
            if px[3] == 0:
                continue
            hit = next((i for i, f in enumerate(f_rgbs) if px[3] == 255 and np.array_equal(px[:3], f)), None)
            if hit is None:
                continue
            f_rgb = f_rgbs[hit]
            seg = k_rgb - f_rgb
            prior = [q for q in line[:k] if q[3] > 0]
            if not prior:
                return None
            for q in prior:
                t = np.clip(np.dot(q[:3] - f_rgb, seg) / np.dot(seg, seg), 0, 1)
                if np.linalg.norm(q[:3] - (f_rgb + t * seg)) > 16:
                    return None
            return fills[hit]
        return None

    order = [mid + d for k in range(0, 25) for d in ((0,) if k == 0 else (-k, k))]
    for side in ("left", "right"):
        picked = [(r, robe_edge(r, side)) for r in order]
        picked = sorted([(r, f) for r, f in picked if f is not None][:5])
        if len(picked) < 5:
            errs.append(f"outline {side}: fewer than 5 robe-edge rows within ±24 of {mid}")
            continue
        rows = [r for r, _ in picked]
        raw = [round(outline_width(preview, r, side, f), 3) for r, f in picked]
        ws = [ink_outline_width(preview, r, side, f) for r, f in picked]
        w = sum(ws) / len(ws)
        ok = lo <= w <= hi
        log(f"STYLE outline body_mid={mid} rows={rows} side={side} fills={[f'{f}({labels[f]})' for _, f in picked]} "
            f"ink_weighted={[round(x, 3) for x in ws]} "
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
            b = int((near & lost & enclosed_transparent(after < 128)).sum())
            rows.append(f"HOLES group={group} deg={d:+.0f} pivot=({piv[0]:.1f},{piv[1]:.1f}) r={HOLE_RADIUS} "
                        f"pinholes={a} enclosed_uncovered={b} (info: uncovered_near={int((near & lost).sum())})")
            if a or b:
                errs.append(f"rotation holes: {group} {d:+.0f}deg pinholes={a} enclosed={b}")
    for r in rows:
        log(r)
    return errs


# ── 5·6. 산출물 ────────────────────────────────────────
def write_outputs(name, meta, imgs, idle_hash):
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
    rig_dir = os.path.join(REPO, "src", "data", "rigs")
    rig = build_rig(name, meta["facing"], tuple(meta["canvas"]), DISPLAY, meta["pivots"], parts,
                    fresh_bow(existing_bow(name, rig_dir), idle_hash))
    errs = validate_rig(rig)
    if errs:
        for e in errs:
            log(f"VALIDATE_FAIL {e}")
        raise Fail(f"validate_rig: {len(errs)} error(s)")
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


def existing_bow(name, rig_dir):
    """이미 쓴 rig JSON 의 bow(시트 파일이 실제로 있을 때만). parts 를 다시 써도 국궁 시트를 잃지 않게."""
    path = os.path.join(rig_dir, f"{name}.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        bow = json.load(f).get("bow")
    if bow and os.path.exists(os.path.join(REPO, "public", bow["src"].lstrip("/"))):
        return bow
    return None


def fresh_bow(bow, idle_hash):
    """bow 가 이 대기 합성본(idle_hash)으로 만든 시트면 그대로, 아니면 None(STALE_BOW 경고)."""
    if bow is None:
        return None
    if bow.get("idleHash") == idle_hash:
        return bow
    log(f"STALE_BOW WARNING: idle composite {idle_hash} != bow.idleHash {bow.get('idleHash')} — "
        f"bow set to null (app falls back to parts). Re-run `postprocess.py bow` for this manager.")
    return None


def rig_composite(name, rig):
    """커밋된 파츠 WebP 를 rig parts 의 기본 표시 상태(HIDDEN_ROLES 제외, z 순)로 합성."""
    layers = []
    for p in sorted(rig["parts"], key=lambda p: p["z"]):
        if p.get("role") in HIDDEN_ROLES:
            continue
        path = os.path.join(REPO, "public", p["src"].lstrip("/"))
        if not os.path.exists(path):
            raise Fail(f"missing part webp {p['src']}")
        with Image.open(path) as im:
            layers.append(im.convert("RGBA"))
    return compose(layers)


def cmd_stamp_bow(args):
    rig_path = os.path.join(REPO, "src", "data", "rigs", f"{args.name}.json")
    with open(rig_path, encoding="utf-8") as f:
        rig = json.load(f)
    bow = rig.get("bow")
    if bow is None or not os.path.exists(os.path.join(REPO, "public", bow["src"].lstrip("/"))):
        raise Fail("no bow sheet to stamp")
    h = image_hash(rig_composite(args.name, rig))
    if bow.get("idleHash") == h:
        log(f"STAMP unchanged {args.name} idleHash={h}")
        return
    if bow.get("idleHash") is not None:
        raise Fail(f"bow.idleHash {bow['idleHash']} != committed parts {h}: stale sheet, re-run bow")
    bow["idleHash"] = h
    errs = validate_rig(rig)
    if errs:
        raise Fail(f"validate_rig: {errs}")
    with open(rig_path, "w", encoding="utf-8") as f:
        json.dump(rig, f, indent=2, ensure_ascii=False)
        f.write("\n")
    log(f"STAMP {args.name} idleHash={h}")


# ── 국궁 시트 ─────────────────────────────────────────
def load_webp_parts(name, meta):
    d = os.path.join(REPO, "public", "characters", name, "parts")
    if not os.path.isdir(d):
        return None
    out = {}
    for p in meta["parts"]:
        path = os.path.join(d, p["id"] + ".webp")
        if not os.path.exists(path):
            return None
        with Image.open(path) as im:
            out[p["id"]] = im.convert("RGBA")
    return out


def cmd_bow(args):
    build = os.path.abspath(args.build)
    rig_path = os.path.join(REPO, "src", "data", "rigs", f"{args.name}.json")
    if not os.path.exists(rig_path):  # 시트를 쓰기 전에 멈춘다(parts 를 먼저 돌려야 rig 가 생긴다)
        raise Fail(f"missing rig JSON {os.path.relpath(rig_path, REPO)} — run `postprocess.py parts` first")
    meta, idle_imgs = load_build(os.path.abspath(args.parts_build))
    if meta["name"] != args.name:
        raise Fail(f"parts meta name {meta['name']} != --name {args.name}")
    with open(os.path.join(build, "meta.json"), encoding="utf-8") as f:
        bmeta = json.load(f)
    if bmeta["name"] != args.name:
        raise Fail(f"bow meta name {bmeta['name']} != --name {args.name}")
    if bmeta["parts"] != meta["parts"] or bmeta["canvas"] != meta["canvas"]:
        raise Fail("bow build parts/canvas differ from parts build (rebuild one of them)")
    if len(bmeta["poses"]) != BOW_FRAMES + 1:
        raise Fail(f"bow build has {len(bmeta['poses'])} poses, need {BOW_FRAMES + 1}")
    vis = [p["id"] for p in visible_parts(meta)]
    log(f"BOW compose parts (z order, default-visible only)={vis}")

    frames = []
    for k in range(BOW_FRAMES + 1):
        kdir = os.path.join(build, f"k{k:02d}")
        imgs = {}
        for pid in vis:
            with Image.open(os.path.join(kdir, pid + ".png")) as im:
                imgs[pid] = im.convert("RGBA")
                if list(im.size) != meta["canvas"]:
                    raise Fail(f"k{k:02d}/{pid} size {im.size} != canvas")
        frames.append(compose([imgs[pid] for pid in vis]))

    errs = []
    idle = composite(meta, idle_imgs)
    ok0 = images_match(frames[0], idle)
    log(f"BOW k00 == idle composite (parts build): {ok0}")
    if not ok0:
        errs.append("k=0 composite != idle composite")
    webp = load_webp_parts(args.name, meta)
    if webp is None:  # 검사를 건너뛰고 빌드 해시를 찍으면 앱 그림과 다른 시트가 낡지 않은 것처럼 남는다
        raise Fail(f"committed part webp missing under public/characters/{args.name}/parts "
                   f"(need every part of the parts build) — run `postprocess.py parts` first")
    okw = images_match(frames[0], composite(meta, webp))
    log(f"BOW k00 == idle composite (committed parts webp): {okw}")
    if not okw:
        errs.append("k=0 composite != composite of committed parts webp")
    for k, fr in enumerate(frames):
        a = np.asarray(fr)[:, :, 3]
        x0, y0, x1, y1 = _bbox(a)
        edge = touches_edge(fr)
        log(f"BOW k{k:02d} t={bmeta['poses'][k]:.4f} bbox=({x0},{y0})-({x1},{y1}) touches_edge={edge}")
        if edge:
            errs.append(f"k{k:02d} touches canvas edge")
    a0 = np.asarray(frames[0]).astype(int)
    a1 = np.asarray(frames[1]).astype(int)
    log(f"BOW info k00→k01 changed px (max channel diff > 8) = {int((np.abs(a1 - a0).max(axis=2) > 8).sum())}")
    if errs:
        for e in errs:
            log(f"CHECK_FAIL {e}")
        raise Fail(f"{len(errs)} check(s) failed")

    sheet_frames = frames[1:]
    fw, fh = sheet_frames[0].size
    if args.preview:
        os.makedirs(os.path.dirname(os.path.abspath(args.preview)), exist_ok=True)
        strip = Image.new("RGBA", (fw * len(frames), fh), (239, 228, 200, 255))  # 한지 바탕, k00..k12
        for k, fr in enumerate(frames):
            strip.alpha_composite(fr, (k * fw, 0))
        strip.save(args.preview)
        log(f"PREVIEW {args.preview} (k00..k12 on hanji)")
    if args.no_write:
        log("NO_WRITE: checks passed, outputs not written")
        log(f"POSTPROCESS_OK {args.name}")
        return

    char_dir = os.path.join(REPO, "public", "characters", args.name)
    sheet_path = os.path.join(char_dir, "bow.webp")
    save_sheet(sheet_frames, sheet_path, quality=args.quality)
    with Image.open(sheet_path) as back:
        back = back.convert("RGBA")
        if back.size != (fw * BOW_FRAMES, fh):
            raise Fail(f"sheet size {back.size} != {(fw * BOW_FRAMES, fh)}")
        for i in range(BOW_FRAMES):
            d = np.abs(np.asarray(sheet_frame(back, i, fw)).astype(int) - np.asarray(sheet_frames[i]).astype(int))
            log(f"BOW sheet frame {i} (pose {i + 1}) lossy error: mean={d.mean():.3f} max={int(d.max())}")
    rig_dir = os.path.dirname(rig_path)
    with open(rig_path, encoding="utf-8") as f:
        rig = json.load(f)
    rig["bow"] = {"src": f"/characters/{args.name}/bow.webp", "frames": BOW_FRAMES, "frameW": fw, "frameH": fh,
                  "idleHash": image_hash(idle)}
    errs = validate_rig(rig)
    if errs:
        for e in errs:
            log(f"VALIDATE_FAIL {e}")
        raise Fail(f"validate_rig: {len(errs)} error(s)")
    with open(rig_path, "w", encoding="utf-8") as f:
        json.dump(rig, f, indent=2, ensure_ascii=False)
        f.write("\n")
    names = sorted(fn[:-5] for fn in os.listdir(rig_dir) if fn.endswith(".json"))
    write_index_ts(names, os.path.join(rig_dir, "index.ts"))
    log(f"WROTE {os.path.relpath(sheet_path, REPO)} bytes={os.path.getsize(sheet_path)} q={args.quality}, "
        f"rig bow={rig['bow']}, budget_bytes={budget_bytes(char_dir)}")
    log(f"POSTPROCESS_OK {args.name}")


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
        write_outputs(args.name, meta, imgs, image_hash(preview))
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
    b = sub.add_parser("bow")
    b.add_argument("--name", required=True)
    b.add_argument("--build", required=True)
    b.add_argument("--parts-build", required=True)
    b.add_argument("--quality", type=int, default=82)
    b.add_argument("--preview")
    b.add_argument("--no-write", action="store_true")
    st = sub.add_parser("stamp-bow")
    st.add_argument("--name", required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "parts":
            cmd_parts(args)
        elif args.cmd == "bow":
            cmd_bow(args)
        elif args.cmd == "stamp-bow":
            cmd_stamp_bow(args)
    except Fail as exc:
        log(f"POSTPROCESS_FAIL {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
