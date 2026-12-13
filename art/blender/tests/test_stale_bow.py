"""국궁 시트 낡음 방지(Task 19): bow.idleHash 와 parts 재실행 때의 비교."""
import json
from pathlib import Path

import pytest
from PIL import Image

import postprocess
from rigkit import build_rig, image_hash, validate_rig

ROOT = Path(__file__).resolve().parents[3]
GROUPS = ("body", "head", "armFront", "armBack", "prop")


def solid(color, size=(8, 8)):
    return Image.new("RGBA", size, color)


def test_image_hash_tracks_pixels_and_size():
    a = solid((1, 2, 3, 255))
    assert image_hash(a) == image_hash(solid((1, 2, 3, 255)))
    assert image_hash(a).startswith("sha256:") and len(image_hash(a)) == 7 + 64
    b = a.copy()
    b.putpixel((0, 0), (1, 2, 4, 255))
    assert image_hash(a) != image_hash(b)
    assert image_hash(solid((0, 0, 0, 0), (4, 16))) != image_hash(solid((0, 0, 0, 0), (16, 4)))


def test_build_and_validate_rig_carry_idle_hash():
    pv = {g: [1, 2] for g in GROUPS}
    h = image_hash(solid((9, 9, 9, 255)))
    bow = {"src": "/s.webp", "frames": 12, "frameW": 256, "frameH": 256, "idleHash": h}
    rig = build_rig("a", "left", (1, 1), (1, 1), pv, [], bow)
    assert rig["bow"]["idleHash"] == h
    assert validate_rig(rig) == []
    rig["bow"]["idleHash"] = "md5:abc"
    assert any("idleHash" in e for e in validate_rig(rig))
    del rig["bow"]["idleHash"]  # 없어도 형식 오류는 아니다(parts 가 낡은 것으로 보고 내린다)
    assert validate_rig(rig) == []


def test_fresh_bow_keeps_only_matching_sheet(capsys):
    bow = {"src": "/s.webp", "frames": 12, "frameW": 256, "frameH": 256, "idleHash": "sha256:" + "a" * 64}
    assert postprocess.fresh_bow(None, "sha256:" + "b" * 64) is None
    assert postprocess.fresh_bow(bow, "sha256:" + "a" * 64) is bow
    assert capsys.readouterr().out == ""
    assert postprocess.fresh_bow(bow, "sha256:" + "b" * 64) is None
    assert "STALE_BOW WARNING" in capsys.readouterr().out
    legacy = {k: v for k, v in bow.items() if k != "idleHash"}
    assert postprocess.fresh_bow(legacy, "sha256:" + "a" * 64) is None
    assert "STALE_BOW WARNING" in capsys.readouterr().out


@pytest.fixture
def fake_repo(tmp_path, monkeypatch):
    """REPO 를 임시 폴더로 바꾸고, 파츠 2장·rig JSON·bow.webp 가 있는 매니저 하나를 만든다."""
    monkeypatch.setattr(postprocess, "REPO", str(tmp_path))
    name = "planner-dojeon"
    (tmp_path / "src/data/rigs").mkdir(parents=True)
    char = tmp_path / "public/characters" / name
    (char / "parts").mkdir(parents=True)
    solid((0, 0, 0, 0), (24, 8)).save(char / "bow.webp", "WEBP")
    meta = {"name": name, "facing": "right", "canvas": [8, 8], "pivots": {g: [0.5, 0.5] for g in GROUPS},
            "parts": [{"id": "body", "z": 1, "group": "body"},
                      {"id": "eyes", "z": 2, "group": "head", "role": "eyes-open"}]}
    imgs = {"body": solid((44, 95, 141, 255)), "eyes": solid((0, 0, 0, 0))}

    def write_rig(idle_hash):
        bow = {"src": f"/characters/{name}/bow.webp", "frames": 12, "frameW": 2, "frameH": 8}
        if idle_hash:
            bow["idleHash"] = idle_hash
        rig = build_rig(name, "right", (8, 8), (128, 128), meta["pivots"],
                        [{k: p.get(k) for k in ("id", "z", "group", "role")} for p in meta["parts"]], bow)
        (tmp_path / "src/data/rigs" / f"{name}.json").write_text(json.dumps(rig))

    def read_bow():
        return json.loads((tmp_path / "src/data/rigs" / f"{name}.json").read_text())["bow"]

    return name, meta, imgs, write_rig, read_bow


def test_parts_rewrite_keeps_bow_when_idle_unchanged(fake_repo):
    name, meta, imgs, write_rig, read_bow = fake_repo
    h = image_hash(postprocess.composite(meta, imgs))
    write_rig(h)
    postprocess.write_outputs(name, meta, imgs, h)
    assert read_bow()["idleHash"] == h
    # stamp-bow 는 커밋된(방금 쓴) WebP 합성본으로 같은 해시를 계산해 아무것도 바꾸지 않는다
    assert postprocess.main(["stamp-bow", "--name", name]) == 0
    assert read_bow()["idleHash"] == h


def test_parts_rewrite_drops_stale_bow(fake_repo, capsys):
    name, meta, imgs, write_rig, read_bow = fake_repo
    old = image_hash(postprocess.composite(meta, imgs))
    write_rig(old)
    imgs = {**imgs, "body": solid((44, 95, 142, 255))}  # 파츠 그림이 바뀌었다
    new = image_hash(postprocess.composite(meta, imgs))
    postprocess.write_outputs(name, meta, imgs, new)
    assert read_bow() is None
    assert "STALE_BOW WARNING" in capsys.readouterr().out


def test_stamp_bow_migrates_legacy_and_refuses_stale(fake_repo):
    name, meta, imgs, write_rig, read_bow = fake_repo
    h = image_hash(postprocess.composite(meta, imgs))
    write_rig(h)
    postprocess.write_outputs(name, meta, imgs, h)  # 파츠 WebP 를 쓴다
    write_rig(None)  # idleHash 이전 형식
    assert postprocess.main(["stamp-bow", "--name", name]) == 0
    assert read_bow()["idleHash"] == h
    write_rig("sha256:" + "0" * 64)  # 다른 파츠로 만든 시트
    assert postprocess.main(["stamp-bow", "--name", name]) == 1
    assert read_bow()["idleHash"] == "sha256:" + "0" * 64


@pytest.mark.parametrize("name", ["planner-dojeon", "implementer-yeongsil", "reviewer-sunsin", "ideator-yagyong"])
def test_committed_bow_matches_committed_parts(name):
    """커밋된 rig 의 bow.idleHash == 커밋된 파츠 WebP 대기 합성본 해시(시트가 낡지 않았다)."""
    rig = json.loads((ROOT / "src/data/rigs" / f"{name}.json").read_text())
    assert rig["bow"] is not None
    assert rig["bow"]["idleHash"] == image_hash(postprocess.rig_composite(name, rig))
