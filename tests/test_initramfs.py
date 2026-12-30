import build

MODULES_OK = (
    "\n".join(
        [
            "crypt",
            "systemd-cryptsetup",
            "tpm2-tss",
            "ostree",
            "bootc",
            "btrfs",
            "plymouth",
            "simpledrm",
        ]
    )
    + "\n"
)

LISTING_OK = """Early CPIO
d root
d sysroot
-rw-r--r--   1 root     root  1234 Thu Jan  1 00:00:1970 usr/bin/systemd-cryptsetup
-rw-r--r--   1 root     root  5678 Thu Jan  1 00:00:1970 usr/lib64/cryptsetup/libcryptsetup-token-systemd-tpm2.so
-rwxr-xr-x   1 root     root  2345 Thu Jan  1 00:00:1970 usr/bin/plymouthd
"""


def test_clean_listing_has_no_violations():
    assert build.check_initramfs(LISTING_OK, MODULES_OK) == []


def test_missing_module():
    modules = MODULES_OK.replace("tpm2-tss\n", "")
    assert build.check_initramfs(LISTING_OK, modules) == [
        "initramfs is missing dracut module 'tpm2-tss'"
    ]


def test_missing_file():
    listing = LISTING_OK.replace("usr/bin/plymouthd", "usr/bin/other")
    assert build.check_initramfs(listing, MODULES_OK) == [
        "initramfs is missing 'usr/bin/plymouthd'"
    ]


def test_missing_directory_entry():
    listing = LISTING_OK.replace("d sysroot\n", "")
    assert build.check_initramfs(listing, MODULES_OK) == [
        "initramfs is missing the 'sysroot' directory entry"
    ]


def test_clevis_is_a_violation_even_case_folded():
    listing = LISTING_OK + "-r--r--r-- 1 root root 9 Thu Jan 1 00:00:1970 usr/lib/Clevis.bin\n"
    assert build.check_initramfs(listing, MODULES_OK) == [
        "initramfs unexpectedly contains clevis; it must track the root filesystem (removed)"
    ]


def test_gpu_firmware_is_a_violation():
    listing = LISTING_OK + "-r--r--r-- 1 root root 9 Thu Jan 1 00:00:1970 usr/lib/firmware/nvidia/gsp.bin\n"
    violations = build.check_initramfs(listing, MODULES_OK)
    assert len(violations) == 1
    assert "GPU drivers or firmware" in violations[0]


def test_gpu_drm_drivers_are_a_violation():
    listing = LISTING_OK + "-r--r--r-- 1 root root 9 Thu Jan 1 00:00:1970 usr/lib/modules/6.19/kernel/drivers/gpu/drm/amd/amdgpu.ko.zst\n"
    violations = build.check_initramfs(listing, MODULES_OK)
    assert len(violations) == 1
    assert "GPU drivers or firmware" in violations[0]
