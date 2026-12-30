import build
from build import FeatureConfig


def make_config(name, packages=(), remove=()):
    return FeatureConfig(name=name, dir=None, packages=list(packages), remove=list(remove))


def test_collect_is_sorted_and_deduplicated(capsys):
    first = make_config("aaa", packages=["zsh", "foot"])
    second = make_config("bbb", packages=["foot", "sway"])
    result = build.collect_packages([second, first], "packages")
    assert result == ["foot", "sway", "zsh"]
    err = capsys.readouterr().err
    assert "Note: foot is listed more than once; keeping one listing." in err


def test_collect_is_a_pure_function_of_the_package_set():
    # Feature order, feature names and in-feature ordering must not
    # influence the transaction input (sysusers UID allocation is
    # sensitive to the argument sequence).
    first = make_config("aaa", packages=["zsh", "foot"])
    second = make_config("bbb", packages=["foot"])
    third = make_config("ccc", packages=["sway"])
    assert build.collect_packages([first, second, third], "packages") == [
        "foot",
        "sway",
        "zsh",
    ]
    assert build.collect_packages([third, second, first], "packages") == [
        "foot",
        "sway",
        "zsh",
    ]
    assert build.collect_packages([second, third, first], "packages") == [
        "foot",
        "sway",
        "zsh",
    ]


def test_collect_empty_features():
    assert build.collect_packages([], "packages") == []


def test_collect_remove_uses_the_same_path():
    first = make_config("aaa", remove=["clevis"])
    second = make_config("bbb", remove=["clevis", "jose"])
    assert build.collect_packages([first, second], "remove") == ["clevis", "jose"]
