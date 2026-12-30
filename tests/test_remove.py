import build


def test_installed_candidates_are_removed():
    to_remove, skipped = build.plan_removal(["clevis", "socat"], lambda package: package == "clevis")
    assert to_remove == ["clevis"]
    assert skipped == ["socat"]


def test_all_missing_candidates_are_skipped():
    to_remove, skipped = build.plan_removal(["a", "b"], lambda package: False)
    assert to_remove == []
    assert skipped == ["a", "b"]


def test_all_present_candidates_are_removed():
    to_remove, skipped = build.plan_removal(["a", "b"], lambda package: True)
    assert to_remove == ["a", "b"]
    assert skipped == []
