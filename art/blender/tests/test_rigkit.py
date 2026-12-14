import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from rigkit import (alpha_bbox_height, budget_bytes, build_rig, camera_view_to_canvas, color_share,
                    compose, hex_to_linear, images_match, line_widths, make_halo, outline_width,
                    ink_outline_width, pinholes, enclosed_transparent, save_sheet, save_webp_lossless, sheet_frame, touches_edge, validate_rig, write_index_ts)

ROOT = Path(__file__).resolve().parents[3]


def row_img(px):
    im = Image.new("RGBA", (len(px), 1), (0, 0, 0, 0))
    for i, p in enumerate(px):
        if p is None:
            continue
        if isinstance(p, tuple):
            h, a = p
        else:
            h, a = p, 255
        im.putpixel((i, 0), (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), a))
    return im


def sample_rig():
    pv = {g: [1, 2] for g in ("body", "head", "armFront", "armBack", "prop")}
    parts = [{"id": "body", "z": 1, "group": "body"}, {"id": "eyes", "z": 2, "group": "head", "role": "eyes-open"}]
    return build_rig("planner-dojeon", "right", (256, 256), (128, 128), pv, parts, None)


def test_hex_to_linear():
    assert hex_to_linear("#ffffff") == pytest.approx((1, 1, 1))
    assert hex_to_linear("#000000") == pytest.approx((0, 0, 0))
    assert hex_to_linear("#808080")[0] == pytest.approx(0.2159, abs=1e-3)


def test_stdlib_only_import():
    code = ("import sys; sys.modules['PIL']=None; sys.modules['numpy']=None; sys.path.insert(0, %r);"
            "import rigkit; rigkit.hex_to_linear('#ffffff'); rigkit.line_widths(10)") % str(ROOT / "art/blender/scripts")
    subprocess.run([sys.executable, "-c", code], check=True)


def test_line_widths():
    assert line_widths(205) == pytest.approx({"outer": 4.1, "inner": 2.46, "face": 3.28})


def test_camera_view_to_canvas():
    assert camera_view_to_canvas((0.5, 0.75), (256, 256)) == (128.0, 64.0)


def test_compose_order():
    a = Image.new("RGBA", (2, 2), (255, 0, 0, 255))
    b = Image.new("RGBA", (2, 2), (0, 0, 255, 255))
    assert compose([a, b]).getpixel((0, 0)) == (0, 0, 255, 255)
    assert compose([b, a]).getpixel((0, 0)) == (255, 0, 0, 255)


def test_images_match():
    a = Image.new("RGBA", (3, 3), (1, 2, 3, 4))
    b = a.copy()
    assert images_match(a, b)
    b.putpixel((1, 1), (1, 2, 3, 5))
    assert not images_match(a, b)


def test_alpha_bbox_height_and_touches_edge():
    im = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    for y in range(3, 8):
        im.putpixel((5, y), (0, 0, 0, 255))
    assert alpha_bbox_height(im) == 5
    assert not touches_edge(im)
    im.putpixel((0, 4), (0, 0, 0, 255))
    assert touches_edge(im)


def test_outline_width_alpha_weighted():
    img = row_img([None, ("#1d1611", 72), "#1d1611", "#1d1611", "#2c5f8d"])
    assert outline_width(img, 0, "left", "#2c5f8d") == pytest.approx(2.282, abs=1e-3)
    assert outline_width(img.transpose(Image.FLIP_LEFT_RIGHT), 0, "right", "#2c5f8d") == pytest.approx(2.282, abs=1e-3)
    with pytest.raises(ValueError):
        outline_width(row_img(["#1d1611"]), 0, "left", "#2c5f8d")


# Task 14 실측 행(합성본 y=204 왼쪽): α88 먹, 먹×3, 먹 ~90% 섞임, 채움 ~96% 섞임, 채움
MIXED_ROW = [None, ("#1d1611", 88), "#1d1611", "#1d1611", "#1d1611", "#1e1c1f", "#2b5c88", "#2c5f8d"]


def test_outline_width_counts_mixed_pixels_as_full():
    img = row_img(MIXED_ROW)
    assert outline_width(img, 0, "left", "#2c5f8d") == pytest.approx(88 / 255 + 5, abs=1e-3)  # 5.345


def test_ink_outline_width_corrects_mixed_pixels():
    img = row_img(MIXED_ROW)
    want = 88 / 255 + 3 + 0.8954 + 0.0408  # 4.281: 섞인 픽셀은 채움→먹 투영 비율만
    assert ink_outline_width(img, 0, "left", "#2c5f8d") == pytest.approx(want, abs=2e-3)
    assert ink_outline_width(img.transpose(Image.FLIP_LEFT_RIGHT), 0, "right", "#2c5f8d") == pytest.approx(want, abs=2e-3)
    target = line_widths(206)["outer"]  # 4.12
    assert abs(ink_outline_width(img, 0, "left", "#2c5f8d") - target) <= 0.2 * target
    assert abs(outline_width(img, 0, "left", "#2c5f8d") - target) > 0.2 * target  # 옛 정의는 같은 선을 불합격


def test_ink_outline_width_pure_ink_equals_outline_width_and_thick_line_fails():
    img = row_img([None, ("#1d1611", 72), "#1d1611", "#1d1611", "#2c5f8d"])
    assert ink_outline_width(img, 0, "left", "#2c5f8d") == pytest.approx(outline_width(img, 0, "left", "#2c5f8d"))
    thick = row_img([None] + ["#1d1611"] * 7 + ["#2c5f8d"])
    target = line_widths(206)["outer"]
    assert ink_outline_width(thick, 0, "left", "#2c5f8d") == pytest.approx(7.0)
    assert abs(ink_outline_width(thick, 0, "left", "#2c5f8d") - target) > 0.2 * target
    with pytest.raises(ValueError):
        ink_outline_width(row_img(["#1d1611"]), 0, "left", "#2c5f8d")
    with pytest.raises(ValueError):
        ink_outline_width(img, 0, "up", "#2c5f8d")


def _alpha9(hole_cells, opaque=True):
    import numpy as np
    a = np.full((9, 9), 255 if opaque else 0, np.uint8)
    for y, x in hole_cells:
        a[y, x] = 0
    return a


def test_pinholes_center_hole_and_border():
    import numpy as np
    assert int(pinholes(_alpha9([(4, 4)])).sum()) == 1
    assert pinholes(_alpha9([(4, 4)]))[4, 4]
    assert int(pinholes(_alpha9([(0, 4)])).sum()) == 0          # 테두리 픽셀은 캔버스 밖 이웃이 투명
    assert int(pinholes(_alpha9([(4, 4), (4, 5)])).sum()) == 0  # 2px 구멍은 (a) 정의에 안 걸림
    assert int(pinholes(np.zeros((9, 9), np.uint8)).sum()) == 0


def test_enclosed_transparent_center_vs_border_touching():
    import numpy as np
    a = _alpha9([(4, 4)])
    assert int(enclosed_transparent(a < 128).sum()) == 1
    b = _alpha9([(4, x) for x in range(0, 5)])                   # 왼쪽 테두리까지 이어진 투명 띠
    assert int(enclosed_transparent(b < 128).sum()) == 0
    c = _alpha9([(y, x) for y in range(3, 6) for x in range(3, 6)])  # 3×3 둘러싸인 구멍
    assert int(enclosed_transparent(c < 128).sum()) == 9
    assert int(enclosed_transparent(np.zeros((9, 9), bool)).sum()) == 0


def test_floodfill_fromarray_pitfall_is_avoided():
    """Image.fromarray 이미지에 바로 floodfill 하면 결과가 반영되지 않는(환경에 따라) 함정 — 헬퍼는 .copy() 로 피한다."""
    import numpy as np
    from PIL import ImageDraw
    m = np.full((5, 5), 255, np.uint8)
    raw = Image.fromarray(m, "L")
    ImageDraw.floodfill(raw, (0, 0), 128)
    pitfall = not (np.asarray(raw) == 128).any()   # 이 환경(Pillow 10.2)에서는 True: 함정이 실제로 있다
    fixed = Image.fromarray(m, "L").copy()
    ImageDraw.floodfill(fixed, (0, 0), 128)
    assert (np.asarray(fixed) == 128).all()
    # 헬퍼 결과는 함정 여부와 무관하게 옳다: 전부 투명 = 전부 테두리와 이어짐 = 둘러싸인 픽셀 0
    assert int(enclosed_transparent(np.ones((5, 5), bool)).sum()) == 0
    print("fromarray floodfill pitfall present:", pitfall)


def test_color_share():
    img = row_img(["#2c5f8d", "#2c5f8d", "#1d1611", ("#ff0000", 100), None])
    assert color_share(img, ["#2c5f8d"]) == pytest.approx(2 / 3)
    assert color_share(img, ["#2c5f8d", "#1d1611"]) == 1.0


def test_make_halo():
    im = Image.new("RGBA", (11, 11), (0, 0, 0, 0))
    im.putpixel((5, 5), (0, 0, 0, 255))
    h = make_halo(im, 2)
    assert h.size == im.size
    assert h.getpixel((5, 3)) == (0xef, 0xe4, 0xc8, 255)
    assert h.getpixel((5, 2))[3] == 0
    assert h.getpixel((3, 3))[3] == 0  # 원형: 대각 (2,2) 는 반경 2 밖


def test_build_rig_matches_ts_shape():
    rig = sample_rig()
    assert set(rig) == {"name", "facing", "canvas", "display", "pivots", "parts", "bow"}
    assert rig["canvas"] == {"w": 256, "h": 256} and rig["display"] == {"w": 128, "h": 128}
    assert rig["parts"][0] == {"id": "body", "src": "/characters/planner-dojeon/parts/body.webp", "z": 1, "group": "body"}
    assert "role" not in rig["parts"][0] and rig["parts"][1]["role"] == "eyes-open"
    assert rig["bow"] is None
    rig2 = build_rig("a", "left", (1, 1), (1, 1), rig["pivots"], [],
                     {"src": "/s.webp", "frames": 12, "frameW": 256, "frameH": 256})
    assert rig2["bow"] == {"src": "/s.webp", "frames": 12, "frameW": 256, "frameH": 256}


def test_write_index_ts_reproduces_current():
    """커밋된 index.ts 는 src/data/rigs 의 rig JSON 이름들로 write_index_ts 가 만든 결과와 같다."""
    p = ROOT / "src/data/rigs/index.ts"
    names = sorted(f.stem for f in (ROOT / "src/data/rigs").glob("*.json"))
    import tempfile, os
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "index.ts")
        write_index_ts(names, out)
        assert open(out, encoding="utf-8").read() == p.read_text(encoding="utf-8")


def test_write_index_ts_empty(tmp_path):
    out = tmp_path / "index.ts"
    write_index_ts([], str(out))
    assert "export const RIGS: Partial<Record<ManagerName, RigData>> = {};\n" in out.read_text(encoding="utf-8")


def test_write_index_ts_sorted(tmp_path):
    out = tmp_path / "index.ts"
    write_index_ts(["reviewer-sunsin", "implementer-yeongsil"], str(out))
    t = out.read_text(encoding="utf-8")
    assert t.startswith("// 자동 생성: art/blender/scripts/postprocess.py — 직접 고치지 말 것\n")
    assert t.index('"./implementer-yeongsil.json"') < t.index('"./reviewer-sunsin.json"')
    assert '"implementer-yeongsil": rig_implementer_yeongsil as RigData,' in t
    assert "export const RIGS: Partial<Record<ManagerName, RigData>> = {\n" in t


def test_save_webp_lossless(tmp_path):
    im = Image.new("RGBA", (8, 8), (10, 20, 30, 0))
    im.putpixel((1, 1), (10, 20, 30, 200))
    save_webp_lossless(im, tmp_path / "a.webp")
    assert images_match(Image.open(tmp_path / "a.webp"), im)


def test_save_sheet_limits(tmp_path):
    with pytest.raises(ValueError):
        save_sheet([Image.new("RGBA", (1400, 10))] * 12, tmp_path / "s.webp")
    with pytest.raises(ValueError):
        save_sheet([Image.new("RGBA", (10, 10))], tmp_path / "s.webp", quality=78)
    save_sheet([Image.new("RGBA", (10, 10))] * 3, tmp_path / "ok.webp")
    assert Image.open(tmp_path / "ok.webp").size == (30, 10)


def test_sheet_frame_crops_ith_frame(tmp_path):
    """12프레임 시트에서 i번째 잘라내기 = 원본 프레임과 같은 크기·같은 위치(무손실로 저장해 픽셀까지 비교)."""
    fw, fh = 16, 12
    frames = []
    for i in range(12):
        im = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        im.putpixel((i % fw, i % fh), (200, 10 * i, 30, 255))  # 프레임마다 다른 자리의 점
        frames.append(im)
    sheet = Image.new("RGBA", (fw * 12, fh), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, (i * fw, 0))
    for i in range(12):
        got = sheet_frame(sheet, i, fw)
        assert got.size == (fw, fh)
        assert images_match(got, frames[i]), i
    with pytest.raises(ValueError):
        sheet_frame(sheet, 12, fw)
    with pytest.raises(ValueError):
        sheet_frame(sheet, -1, fw)
    # save_sheet 로 저장한 손실 시트도 같은 크기·위치(점이 i번째 프레임의 같은 자리에서 가장 진하다)
    save_sheet(frames, tmp_path / "s.webp")
    lossy = Image.open(tmp_path / "s.webp")
    for i in range(12):
        f = sheet_frame(lossy, i, fw)
        assert f.size == (fw, fh)
        a = f.getchannel("A")
        assert a.getpixel((i % fw, i % fh)) == max(a.getdata()), i


def test_budget_bytes(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a/x").write_bytes(b"1234")
    (tmp_path / "y").write_bytes(b"12")
    assert budget_bytes(str(tmp_path)) == 6


def test_validate_rig_ok():
    assert validate_rig(sample_rig()) == []


def test_validate_rig_duplicates_and_pivot():
    rig = sample_rig()
    rig["parts"].append({"id": "body", "src": "x", "z": 1, "group": "body"})
    del rig["pivots"]["prop"]
    e = validate_rig(rig)
    assert any("duplicate part id" in x for x in e)
    assert any("duplicate z" in x for x in e)
    assert any("pivot" in x and "prop" in x for x in e)


def test_validate_rig_rejects_sword_in_prop():
    rig = sample_rig()
    rig["parts"].append({"id": "sword", "src": "x", "z": 99, "group": "prop"})
    assert any("sword" in e for e in validate_rig(rig))


def test_validate_rig_face_role_must_be_head():
    rig = sample_rig()
    for role in ("eyes-open", "eyes-closed", "eyes-happy", "mouth", "mouth-open"):
        r = sample_rig()
        r["parts"].append({"id": "f", "src": "x", "z": 50, "group": "body", "role": role})
        assert any("head" in e for e in validate_rig(r)), role
    rig["parts"].append({"id": "scroll", "src": "x", "z": 51, "group": "prop", "role": "scroll"})
    assert validate_rig(rig) == []


def test_validate_rig_bow_rules():
    rig = sample_rig()
    rig["bow"] = {"src": "s", "frames": 12, "frameW": 256, "frameH": 256}
    assert validate_rig(rig) == []
    rig["bow"]["frames"] = 10
    assert any("12" in e for e in validate_rig(rig))
    rig["bow"] = {"src": "s", "frames": 12, "frameW": 1400, "frameH": 256}
    assert any("16383" in e for e in validate_rig(rig))
