"""스파이크 합격 검사(시스템 python3). 하나라도 어기면 종료 코드 1.

  python3 art/spike/check_spike.py art/spike/out art/spike/out2

1. 결정성: out/parts 와 out2/parts 의 PNG(및 pivots.json) sha256 이 모두 같다.
2. 색: body.png 에 #2C5F8D·#f4ecd8·#1d1611 이 오차 0 으로 있고, 셋이 불투명 픽셀의 ≥90%.
3. 선 굵기: 합성본의 몸통 높이 중간 가로줄에서 왼쪽 외곽선 폭(α/255 합)이 0.020×H ±20%.
4. ±8° 회전 구멍: 팔 피벗 반경 12px 안에서 회전 전 α≥128 → 회전 후 α<128 인 픽셀 0개
   (회전 전에 팔만 덮던 픽셀, 즉 몸 파츠 α<128 인 픽셀은 뺀다).
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from post_spike import PARTS, composite, load  # noqa: E402

COLORS = {"robe": (0x2C, 0x5F, 0x8D), "collar": (0xF4, 0xEC, 0xD8), "ink": (0x1D, 0x16, 0x11)}
# 외곽선 안쪽에서 처음 만나는 "채움색" 후보(먹선이 아닌 머티리얼 단색)
FILLS = [(0x2C, 0x5F, 0x8D), (0x28, 0x55, 0x79), (0xF4, 0xEC, 0xD8), (0xF6, 0xD9, 0xB4), (0x22, 0x1A, 0x14)]
OUTER_RATIO, TOL = 0.020, 0.20
ARM_DEG, HOLE_R = 8, 12


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def check_determinism(out, out2):
    files = [os.path.join("parts", p + ".png") for p in PARTS] + ["pivots.json"]
    diff = [f for f in files if sha(os.path.join(out, f)) != sha(os.path.join(out2, f))]
    return not diff, f"{len(files) - len(diff)}/{len(files)} identical" + (f" DIFF={diff}" if diff else "")


def check_colors(out):
    a = np.asarray(load(out, "body"))
    opaque = a[:, :, 3] == 255
    n = int(opaque.sum())
    rgb = a[:, :, :3]
    counts = {k: int((opaque & np.all(rgb == c, axis=2)).sum()) for k, c in COLORS.items()}
    share = sum(counts.values()) / n if n else 0.0
    ok = all(v > 0 for v in counts.values()) and share >= 0.90
    return ok, f"counts={counts} opaque={n} share={share:.4f} (>=0.90)"


def bbox(alpha, thr=1):
    ys, xs = np.nonzero(alpha >= thr)
    return xs.min(), ys.min(), xs.max(), ys.max()


def check_line(out):
    comp = np.asarray(composite(out))
    _, y0, _, y1 = bbox(comp[:, :, 3])
    H = y1 - y0 + 1
    _, by0, _, by1 = bbox(np.asarray(load(out, "body"))[:, :, 3])
    row = (by0 + by1) // 2
    line = comp[row]
    width = 0.0
    hit = None
    for x in range(line.shape[0]):
        px = line[x]
        if px[3] == 255 and tuple(int(c) for c in px[:3]) in FILLS:
            hit = x
            break
        width += px[3] / 255.0
    target = OUTER_RATIO * H
    ok = hit is not None and abs(width - target) <= TOL * target
    return ok, (f"H={H} row={row} fill_at_x={hit} width={width:.3f} target={target:.3f} "
                f"range=[{target * (1 - TOL):.3f},{target * (1 + TOL):.3f}]")


def check_holes(out):
    piv = json.load(open(os.path.join(out, "pivots.json")))["arm"]
    arm = load(out, "arm")
    before = np.asarray(composite(out))[:, :, 3]
    body_a = np.asarray(load(out, "body"))[:, :, 3]
    h, w = before.shape
    yy, xx = np.mgrid[0:h, 0:w]
    near = (xx + 0.5 - piv[0]) ** 2 + (yy + 0.5 - piv[1]) ** 2 <= HOLE_R ** 2
    res = []
    total = 0
    for deg in (ARM_DEG, -ARM_DEG):
        # PIL rotate: 양수 = 반시계. center 는 픽셀 좌표(px 중심 보정 없이 피벗 그대로)
        rot = arm.rotate(deg, resample=Image.BICUBIC, center=tuple(piv))
        after = np.asarray(composite(out, override={"arm": rot}))[:, :, 3]
        lost = near & (before >= 128) & (after < 128)
        holes = lost & (body_a >= 128)
        # 참고값: 제외 전(팔만 덮던 픽셀 포함) 드러난 픽셀 수. 판정에는 쓰지 않는다.
        res.append(f"{deg:+d}deg holes={int(holes.sum())} (info: arm-only uncovered={int(lost.sum())})")
        total += int(holes.sum())
    return total == 0, f"pivot={piv} r={HOLE_R} " + " ".join(res)


def main(out, out2):
    checks = [
        ("1 determinism", lambda: check_determinism(out, out2)),
        ("2 colors", lambda: check_colors(out)),
        ("3 outline width", lambda: check_line(out)),
        ("4 rotation holes", lambda: check_holes(out)),
    ]
    all_ok = True
    for name, fn in checks:
        ok, msg = fn()
        all_ok &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {msg}")
    print("ALL PASS" if all_ok else "FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_spike.py <out> <out2>")
    sys.exit(main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])))
