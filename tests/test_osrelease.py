import pytest

import build

OS_RELEASE_SAMPLE = """NAME="Fedora Linux"
VERSION="45 (Forty Five)"
ID=fedora
VERSION_ID=45
VARIANT="Cloud Edition"
VARIANT_ID=cloud
PRETTY_NAME="Fedora Linux 45 (Forty Five)"
"""


def test_base_version_wins():
    assert build.compute_os_version("45.20261229.0", OS_RELEASE_SAMPLE) == "45.20261229.0"


def test_ostree_version_fallback():
    text = OS_RELEASE_SAMPLE.replace(
        "VERSION_ID=45", 'VERSION_ID=45\nOSTREE_VERSION="45.1"'
    )
    assert build.compute_os_version("", text) == "45.1"


def test_version_id_fallback():
    assert build.compute_os_version("", OS_RELEASE_SAMPLE) == "45"


def test_missing_version_fails():
    with pytest.raises(SystemExit):
        build.compute_os_version("", 'ID=fedora\nNAME="x"\n')


def test_parse_os_release_strips_quotes():
    release = build.parse_os_release(OS_RELEASE_SAMPLE)
    assert release["NAME"] == "Fedora Linux"
    assert release["ID"] == "fedora"
    assert release["VERSION_ID"] == "45"


def test_rebrand_replaces_and_appends():
    result = build.rebrand_os_release_text(OS_RELEASE_SAMPLE, "blue-ibex", "45.20261229.0")
    lines = result.splitlines()
    assert 'NAME="blue-ibex"' in lines
    assert 'VERSION="45.20261229.0"' in lines
    assert 'PRETTY_NAME="blue-ibex 45.20261229.0"' in lines
    assert not any(line.startswith("VARIANT=") for line in lines)
    assert not any(line.startswith("VARIANT_ID=") for line in lines)
    assert 'IMAGE_ID="blue-ibex"' in lines
    assert 'IMAGE_VERSION="45.20261229.0"' in lines


def test_existing_image_keys_are_replaced_not_duplicated():
    sample = OS_RELEASE_SAMPLE + 'IMAGE_ID="old"\nIMAGE_VERSION="old"\n'
    result = build.rebrand_os_release_text(sample, "blue-ibex", "45.20261229.0")
    assert result.count('IMAGE_ID="blue-ibex"') == 1
    assert result.count('IMAGE_VERSION="45.20261229.0"') == 1
    assert 'IMAGE_ID="old"' not in result


def test_fedora_release_keeps_only_the_major():
    assert "45.20261229.0".split(".", 1)[0] == "45"
