import os

import pytest

import build
from build import FeatureConfig


def make_files_feature(tmp_path, name, files):
    feature_dir = tmp_path / name
    feature_dir.mkdir()
    files_dir = feature_dir / "files"
    files_dir.mkdir()
    for rel, content in files.items():
        target = files_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    return FeatureConfig(name=name, dir=feature_dir)


def test_identical_content_is_allowed_and_logged(tmp_path, capsys):
    first = make_files_feature(tmp_path, "aaa", {"etc/shared.conf": "same"})
    second = make_files_feature(tmp_path, "bbb", {"etc/shared.conf": "same"})
    owner = build.scan_feature_files([second, first])
    assert owner["etc/shared.conf"][0] == "bbb"
    err = capsys.readouterr().err
    assert "ships identically from bbb and aaa; copying once." in err


def test_conflicting_content_fails_with_both_owners(tmp_path, capsys):
    first = make_files_feature(tmp_path, "aaa", {"etc/shared.conf": "one"})
    second = make_files_feature(tmp_path, "bbb", {"etc/shared.conf": "two"})
    with pytest.raises(SystemExit):
        build.scan_feature_files([first, second])
    err = capsys.readouterr().err
    assert "refusing to shadow silently; give the file a single owner." in err
    assert "aaa" in err and "bbb" in err


def test_symlink_is_refused(tmp_path):
    feature = make_files_feature(tmp_path, "aaa", {"etc/real.conf": "x"})
    os.symlink("real.conf", tmp_path / "aaa" / "files" / "etc" / "link.conf")
    with pytest.raises(SystemExit):
        build.scan_feature_files([feature])


def test_fifo_is_refused(tmp_path):
    feature = make_files_feature(tmp_path, "aaa", {})
    os.mkfifo(tmp_path / "aaa" / "files" / "pipe")
    with pytest.raises(SystemExit):
        build.scan_feature_files([feature])


def test_disjoint_features_do_not_conflict(tmp_path):
    first = make_files_feature(tmp_path, "aaa", {"etc/a.conf": "a"})
    second = make_files_feature(tmp_path, "bbb", {"etc/b.conf": "b"})
    owner = build.scan_feature_files([first, second])
    assert set(owner) == {"etc/a.conf", "etc/b.conf"}


def test_copy_preserves_modes_and_creates_directories(tmp_path):
    feature = make_files_feature(tmp_path, "aaa", {"etc/sub/deep.conf": "content"})
    source = tmp_path / "aaa" / "files" / "etc" / "sub" / "deep.conf"
    os.chmod(source, 0o600)
    build.copy_tree_verbose(tmp_path / "aaa" / "files", tmp_path / "destination")
    copied = tmp_path / "destination" / "etc" / "sub" / "deep.conf"
    assert copied.read_text() == "content"
    assert (copied.stat().st_mode & 0o7777) == 0o600
