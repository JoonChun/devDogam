"""스파이크 후처리(시스템 python3): 한지색 후광 PNG, 비교용 SVG 복사, 합성 미리보기.

  python3 art/spike/post_spike.py art/spike/out
"""
import os
import shutil
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
PARTS = ["body", "head", "hat", "arm", "eyes_open", "eyes_closed", "mouth"]
# 합성(레이어) 순서: 아래 → 위. compare.html·check_spike.py 와 같다.
STACK = ["body", "arm", "head", "eyes_open", "mouth", "hat"]
HANJI = (0xEF, 0xE4, 0xC8)
HALO_PX = 5  # 캔버스 5px = 표시 2.5px


def load(out, name):
    return Image.open(os.path.join(out, "parts", name + ".png")).convert("RGBA")


def composite(out, names=STACK, override=None):
    """override: {name: Image} 로 특정 파츠를 바꿔 끼운다(회전 검사용)."""
    base = None
    for n in names:
        im = (override or {}).get(n) or load(out, n)
        base = im.copy() if base is None else Image.alpha_composite(base, im)
    return base


def dilate_disc(alpha, radius):
    """원판 구조요소로 그레이스케일 팽창(안티에일리어스 가장자리 유지)."""
    a = alpha.astype(np.int16)
    h, w = a.shape
    pad = np.pad(a, radius)
    outa = np.zeros_like(a)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= radius * radius:
                outa = np.maximum(outa, pad[radius + dy:radius + dy + h, radius + dx:radius + dx + w])
    return outa.astype(np.uint8)


def main(out):
    os.makedirs(os.path.join(out, "halo"), exist_ok=True)
    for n in PARTS:
        a = np.asarray(load(out, n))[:, :, 3]
        halo = np.zeros(a.shape + (4,), np.uint8)
        halo[:, :, :3] = HANJI
        halo[:, :, 3] = dilate_disc(a, HALO_PX)
        Image.fromarray(halo, "RGBA").save(os.path.join(out, "halo", n + ".png"), optimize=True)

    ref = os.path.join(out, "ref")
    os.makedirs(ref, exist_ok=True)
    shutil.copyfile(os.path.join(REPO, "art", "reference", "card_b.svg"), os.path.join(ref, "card_b.svg"))
    shutil.copyfile(os.path.join(REPO, "public", "characters", "planner-dojeon.svg"),
                    os.path.join(ref, "planner-dojeon.svg"))

    composite(out).save(os.path.join(out, "composite.png"), optimize=True)
    print("POST_OK", out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: post_spike.py <out>")
    main(os.path.abspath(sys.argv[1]))
