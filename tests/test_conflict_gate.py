import os
from pathlib import Path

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
    assert set(owner) == {"etc", "etc/a.conf", "etc/b.conf"}


def test_file_directory_type_conflict_fails(tmp_path, capsys):
    first = make_files_feature(tmp_path, "aaa", {"etc/path": "file"})
    second = make_files_feature(tmp_path, "bbb", {})
    (second.dir / "files" / "etc" / "path").mkdir(parents=True)

    with pytest.raises(SystemExit):
        build.scan_feature_files([first, second])
    err = capsys.readouterr().err
    assert "as a file" in err
    assert "as a directory" in err
    assert "different type" in err


def test_directory_mode_conflict_fails(tmp_path, capsys):
    first = make_files_feature(tmp_path, "aaa", {})
    second = make_files_feature(tmp_path, "bbb", {})
    first_dir = first.dir / "files" / "etc" / "shared"
    second_dir = second.dir / "files" / "etc" / "shared"
    first_dir.mkdir(parents=True)
    second_dir.mkdir(parents=True)
    os.chmod(first_dir, 0o750)
    os.chmod(second_dir, 0o700)

    with pytest.raises(SystemExit):
        build.scan_feature_files([first, second])
    err = capsys.readouterr().err
    assert "different modes" in err
    assert "aaa" in err and "bbb" in err


def test_identical_file_with_different_modes_fails(tmp_path, capsys):
    first = make_files_feature(tmp_path, "aaa", {"etc/shared.conf": "same"})
    second = make_files_feature(tmp_path, "bbb", {"etc/shared.conf": "same"})
    os.chmod(first.dir / "files" / "etc" / "shared.conf", 0o600)
    os.chmod(second.dir / "files" / "etc" / "shared.conf", 0o755)

    with pytest.raises(SystemExit):
        build.scan_feature_files([first, second])
    err = capsys.readouterr().err
    assert "different content or modes" in err
    assert "aaa" in err and "bbb" in err


def test_copy_preserves_modes_and_creates_directories(tmp_path):
    feature = make_files_feature(tmp_path, "aaa", {"etc/sub/deep.conf": "content"})
    source = tmp_path / "aaa" / "files" / "etc" / "sub" / "deep.conf"
    os.chmod(source, 0o600)
    build.copy_tree_verbose(tmp_path / "aaa" / "files", tmp_path / "destination")
    copied = tmp_path / "destination" / "etc" / "sub" / "deep.conf"
    assert copied.read_text() == "content"
    assert (copied.stat().st_mode & 0o7777) == 0o600


@pytest.fixture(params=["feature", "signing"])
def copy_files(tmp_path, monkeypatch, request):
    feature = make_files_feature(tmp_path, "aaa", {"etc/test.conf": "content"})
    source = feature.dir / "files" / "etc" / "test.conf"
    destination = tmp_path / "destination"
    if request.param == "feature":
        monkeypatch.setattr(build, "Path", lambda path: destination if path == "/" else Path(path))
        copy = lambda: build.copy_feature_files([feature])
    else:
        copy = lambda: build.copy_tree_verbose(feature.dir / "files", destination)
    return source, destination / "etc" / "test.conf", copy


def test_copy_overwrites_exact_file_preserving_metadata(copy_files):
    source, target, copy = copy_files
    target.parent.mkdir(parents=True)
    target.write_text("old")
    os.chmod(source, 0o600)
    os.utime(source, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))

    copy()

    assert target.read_text() == "content"
    assert target.stat().st_mode & 0o7777 == 0o600
    assert target.stat().st_mtime_ns == source.stat().st_mtime_ns


def test_copy_rejects_directory_at_file_destination(copy_files):
    source, target, copy = copy_files
    target.mkdir(parents=True)

    with pytest.raises(IsADirectoryError):
        copy()
    assert not (target / source.name).exists()
