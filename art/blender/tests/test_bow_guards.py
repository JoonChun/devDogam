"""국궁 cmd_bow 의 입력 검사(최종 리뷰): rig JSON 없음·커밋된 파츠 WebP 없음 → 종료 1, 그리고 숨김 역할 단일 정의."""
import json
from pathlib import Path

import pytest
from PIL import Image

import postprocess
import rigkit
from rigkit import build_rig

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
GROUPS = ("body", "head", "armFront", "armBack", "prop")
NAME = "planner-dojeon"
CANVAS = [16, 16]
PARTS = [{"id": "body", "z": 1, "group": "body"},
         {"id": "seal", "z": 2, "group": "prop", "role": "seal"}]


def body_img():
    im = Image.new("RGBA", tuple(CANVAS), (0, 0, 0, 0))
    for x in range(4, 12):
        for y in range(4, 12):
            im.putpixel((x, y), (44, 95, 141, 255))
    return im


def blank():
    return Image.new("RGBA", tuple(CANVAS), (0, 0, 0, 0))


@pytest.fixture
def bow_env(tmp_path, monkeypatch):
    """REPO 를 임시 폴더로, parts 빌드·bow 빌드·커밋된 파츠 WebP·rig JSON 을 갖춘다."""
    repo = tmp_path / "repo"
    monkeypatch.setattr(postprocess, "REPO", str(repo))
    meta = {"name": NAME, "facing": "right", "canvas": CANVAS, "pivots": {g: [0.5, 0.5] for g in GROUPS},
            "parts": PARTS}
    pb = tmp_path / "parts-build"
    pb.mkdir()
    (pb / "meta.json").write_text(json.dumps(meta))
    body_img().save(pb / "body.png")
    blank().save(pb / "seal.png")
    bb = tmp_path / "bow-build"
    bb.mkdir()
    (bb / "meta.json").write_text(json.dumps({**meta, "poses": [k / 12 for k in range(13)]}))
    for k in range(13):
        kd = bb / f"k{k:02d}"
        kd.mkdir()
        body_img().save(kd / "body.png")
        blank().save(kd / "seal.png")
    parts_dir = repo / "public/characters" / NAME / "parts"
    parts_dir.mkdir(parents=True)
    body_img().save(parts_dir / "body.webp", "WEBP", lossless=True)
    blank().save(parts_dir / "seal.webp", "WEBP", lossless=True)
    rigs = repo / "src/data/rigs"
    rigs.mkdir(parents=True)
    rig = build_rig(NAME, "right", tuple(CANVAS), (128, 128), meta["pivots"],
                    [{k: p.get(k) for k in ("id", "z", "group", "role")} for p in PARTS], None)
    (rigs / f"{NAME}.json").write_text(json.dumps(rig))
    argv = ["bow", "--name", NAME, "--build", str(bb), "--parts-build", str(pb)]
    return repo, argv


def test_bow_happy_path_writes_sheet_and_idle_hash(bow_env):
    repo, argv = bow_env
    assert postprocess.main(argv) == 0
    rig = json.loads((repo / "src/data/rigs" / f"{NAME}.json").read_text())
    assert rig["bow"]["idleHash"].startswith("sha256:")
    assert (repo / "public/characters" / NAME / "bow.webp").exists()


def test_bow_missing_rig_json_fails_cleanly(bow_env, capsys):
    repo, argv = bow_env
    (repo / "src/data/rigs" / f"{NAME}.json").unlink()
    assert postprocess.main(argv) == 1  # 트레이스백(FileNotFoundError) 아님
    out = capsys.readouterr().out
    assert "POSTPROCESS_FAIL" in out and f"{NAME}.json" in out
    assert not (repo / "public/characters" / NAME / "bow.webp").exists()  # 시트를 쓰기 전에 멈춘다


@pytest.mark.parametrize("missing", ["one-part", "parts-dir"])
def test_bow_missing_committed_parts_fails(bow_env, capsys, missing):
    repo, argv = bow_env
    parts_dir = repo / "public/characters" / NAME / "parts"
    if missing == "one-part":
        (parts_dir / "seal.webp").unlink()
    else:
        for f in parts_dir.iterdir():
            f.unlink()
        parts_dir.rmdir()
    assert postprocess.main(argv) == 1
    assert "POSTPROCESS_FAIL" in capsys.readouterr().out
    rig = json.loads((repo / "src/data/rigs" / f"{NAME}.json").read_text())
    assert rig["bow"] is None  # idleHash 를 빌드에서 찍지 않는다
    assert not (repo / "public/characters" / NAME / "bow.webp").exists()


def test_hidden_roles_single_definition():
    """_full.png(render_parts)와 합성·rig 합성(postprocess)이 같은 숨김 역할을 쓴다."""
    assert postprocess.HIDDEN_ROLES is rigkit.HIDDEN_ROLES
    assert {"eyes-closed", "eyes-happy", "mouth-open", "scroll", "seal", "seal-mark"} == set(rigkit.HIDDEN_ROLES)
    src = (SCRIPTS / "render_parts.py").read_text(encoding="utf-8")
    assert "HIDDEN_ROLES" in src
    assert "hidden_by_default" not in src  # 따로 정의한 집합이 남아 있지 않다
