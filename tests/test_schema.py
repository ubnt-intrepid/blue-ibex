import pytest

import build


def make_feature(tmp_path, name="identity", toml_text=None):
    feature_dir = tmp_path / name
    feature_dir.mkdir()
    if toml_text is not None:
        (feature_dir / "feature.toml").write_text(toml_text)
    return build.load_feature_config(feature_dir)


def test_missing_feature_toml_is_an_empty_feature(tmp_path):
    config = make_feature(tmp_path, toml_text=None)
    assert config.packages == []
    assert config.remove == []
    assert config.set_default is None


def test_valid_declaration(tmp_path):
    config = make_feature(
        tmp_path,
        toml_text="""
packages = ["foot", "waybar"]
remove = ["clevis"]

[services]
enable = ["greetd.service"]
global-enable = ["oo7-daemon.service"]
set-default = "graphical.target"
""",
    )
    assert config.packages == ["foot", "waybar"]
    assert config.remove == ["clevis"]
    assert config.services_enable == ["greetd.service"]
    assert config.services_disable == []
    assert config.services_global_enable == ["oo7-daemon.service"]
    assert config.set_default == "graphical.target"


def test_unknown_top_level_key_fails(tmp_path, capsys):
    with pytest.raises(SystemExit):
        make_feature(tmp_path, toml_text='packges = ["foot"]\n')
    assert "packges" in capsys.readouterr().err


def test_unknown_services_key_fails(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(
            tmp_path,
            toml_text="""
[services]
emable = ["greetd.service"]
""",
        )


def test_non_list_packages_fails(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(tmp_path, toml_text='packages = "foot"\n')


def test_non_string_entries_fail(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(tmp_path, toml_text="packages = [1, 2]\n")


def test_empty_package_name_fails(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(tmp_path, toml_text='packages = [""]\n')


def test_duplicate_key_is_rejected(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(
            tmp_path,
            toml_text="""
packages = ["foot"]
packages = ["waybar"]
""",
        )


def test_set_default_must_be_a_string(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(
            tmp_path,
            toml_text="""
[services]
set-default = ["graphical.target"]
""",
        )


def test_services_must_be_a_table(tmp_path):
    with pytest.raises(SystemExit):
        make_feature(tmp_path, toml_text='services = ["greetd.service"]\n')
