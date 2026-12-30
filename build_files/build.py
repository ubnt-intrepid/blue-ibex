#!/usr/bin/env python3

"""Build the blue-ibex image.

Phase runner over features/. The build context is mounted at /ctx and
every directory under /ctx/features/ is one feature: its feature.toml
declaration, files tree, service actions and (rarely) a build step. The
phases below run in a fixed order, and each consumes every feature
before the next phase starts, so features are order-independent by
construction — no feature may depend on another feature's position:

  1 install          all features' packages, one dnf5 transaction
  2 remove           all features' removals, one transaction
  3 feature scripts  features/*/build.sh
  4 files            features/*/files trees, conflict-checked
  5 dconf update     compile the system dconf database
  6 fontconfig bake  regenerate the caches (last step touching fonts)
  7 initramfs        regeneration + content assertions
  8 signing key      cosign.pub check + install
  9 os-release       rebrand
 10 services         all features' [services] declarations

The ordering contracts that span features live here, not in them:
removals run after installs so the removal transaction matches the
verified end state (base plus this recipe's packages); the files phase
precedes dconf update (it compiles what theming ships), precedes the
initramfs regeneration (dracut must see plymouthd.defaults and the
post-removal package set) and precedes the fontconfig bake (the bake
must be the last step that touches fonts, and it runs after every
feature's files tree — no feature ships font files today, and the phase
order keeps a future one that does on the safe side of the bake).

Image-level work with no feature owner — the initramfs regeneration
and its assertions, the os-release rebrand, the signing-key install,
the fontconfig bake — stays in this runner because it is a contract
spanning features; host-base/ owns boot inputs and build_files/signing/
owns distribution trust policy and documentation.

The runner is standard-library Python only, on purpose. It executes
inside the target image's single RUN, and the fedora-bootc base ships
python3, so no build-time dependency is installed (or removed) into the
image. Should a build-time dependency ever exceed the stdlib, the
documented escalation is a ctx-side toolchain stage (see AGENTS.md) —
not packages in the image.

The last build step, `bootc container lint`, is a separate RUN in the
Containerfile and runs after this script.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, NoReturn

REPO_ROOT = Path("/ctx")
FEATURES_DIR = REPO_ROOT / "features"


def fail(message: str) -> NoReturn:
    print(message, file=sys.stderr)
    sys.exit(1)


def run(command: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(command, check=True, env=env)


# ---------------------------------------------------------------- features


@dataclass
class FeatureConfig:
    """One feature's feature.toml declaration. The file is optional (a
    feature may ship only files/, build.sh or documentation), and every
    key inside it is optional too."""

    name: str
    dir: Path
    packages: list[str] = field(default_factory=list)
    remove: list[str] = field(default_factory=list)
    services_enable: list[str] = field(default_factory=list)
    services_disable: list[str] = field(default_factory=list)
    services_global_enable: list[str] = field(default_factory=list)
    services_global_disable: list[str] = field(default_factory=list)
    set_default: str | None = None

    def service_actions(self) -> list[tuple[str, str]]:
        """Ordered (action, unit) pairs for the services phase.

        The old line format carried ordering in the file itself; the
        declaration carries it per verb, so the verbs apply in this
        fixed order: enable, disable, global-enable, global-disable,
        set-default. No shipped feature mixes verbs over the same unit
        — that would be a feature-authoring error, not an ordering
        contract.
        """
        actions: list[tuple[str, str]] = []
        for unit in self.services_enable:
            actions.append(("enable", unit))
        for unit in self.services_disable:
            actions.append(("disable", unit))
        for unit in self.services_global_enable:
            actions.append(("global-enable", unit))
        for unit in self.services_global_disable:
            actions.append(("global-disable", unit))
        if self.set_default is not None:
            actions.append(("set-default", self.set_default))
        return actions


ALLOWED_TOP_KEYS = ("packages", "remove", "services")
ALLOWED_SERVICE_KEYS = ("enable", "disable", "global-enable", "global-disable", "set-default")


def _string_list(feature: str, key: str, value: object) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        fail(f"{feature}: '{key}' in feature.toml must be a list of non-empty strings")
    return list(value)


def load_feature_config(feature_dir: Path) -> FeatureConfig:
    """Load and validate one feature's feature.toml.

    Unknown keys and type violations fail the build with the feature
    named, so a typo in a declaration is caught before any phase runs
    instead of halfway through a dnf transaction. Duplicate keys are
    rejected by tomllib itself.
    """
    config = FeatureConfig(name=feature_dir.name, dir=feature_dir)
    path = feature_dir / "feature.toml"
    if not path.is_file():
        return config
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        fail(f"{feature_dir.name}: feature.toml is not valid TOML: {exc}")

    unknown = sorted(set(data) - set(ALLOWED_TOP_KEYS))
    if unknown:
        fail(f"{feature_dir.name}: unknown key(s) in feature.toml: {', '.join(unknown)}")

    config.packages = _string_list(config.name, "packages", data.get("packages", []))
    config.remove = _string_list(config.name, "remove", data.get("remove", []))

    services = data.get("services", {})
    if not isinstance(services, dict):
        fail(f"{config.name}: 'services' in feature.toml must be a table")
    unknown = sorted(set(services) - set(ALLOWED_SERVICE_KEYS))
    if unknown:
        fail(f"{config.name}: unknown key(s) under [services]: {', '.join(unknown)}")
    config.services_enable = _string_list(config.name, "services.enable", services.get("enable", []))
    config.services_disable = _string_list(config.name, "services.disable", services.get("disable", []))
    config.services_global_enable = _string_list(
        config.name, "services.global-enable", services.get("global-enable", [])
    )
    config.services_global_disable = _string_list(
        config.name, "services.global-disable", services.get("global-disable", [])
    )
    set_default = services.get("set-default")
    if set_default is not None:
        if not isinstance(set_default, str) or not set_default:
            fail(f"{config.name}: 'services.set-default' in feature.toml must be a non-empty string")
        config.set_default = set_default
    return config


def discover_features(features_dir: Path) -> list[FeatureConfig]:
    """Feature directories, alphabetically. No phase may depend on this
    order; it exists so build logs are stable."""
    if not features_dir.is_dir():
        return []
    return [load_feature_config(entry) for entry in sorted(features_dir.iterdir()) if entry.is_dir()]


# --------------------------------------------------------------- packages


def collect_packages(features: list[FeatureConfig], attribute: str) -> list[str]:
    """Collect a package list across every feature: each feature's
    `packages` (or `remove`) entries contribute. The result is sorted:
    the dnf5 transaction's input must be a pure function of the package
    SET, so feature order, feature names and list ordering inside a
    feature cannot influence the image (dnf5's transaction order — and
    with it sysusers UID allocation — is sensitive to the argument
    sequence). Duplicates are dropped with a note — a package pinned by
    two features is legal, but worth seeing in the log.
    """
    seen: set[str] = set()
    unique: list[str] = []
    for feature in features:
        for package in getattr(feature, attribute):
            if package in seen:
                print(f"Note: {package} is listed more than once; keeping one listing.", file=sys.stderr)
                continue
            seen.add(package)
            unique.append(package)
    return sorted(unique)


def rpm_installed(package: str) -> bool:
    return subprocess.run(["rpm", "-q", "--quiet", package]).returncode == 0


def install_packages(features: list[FeatureConfig]) -> None:
    """Install every collected package as one dnf5 transaction. Remember
    which listed packages the base image already ships: installing those
    is a no-op that keeps their original install reason (typically
    "dependency" or "weak dependency"), and pinning them as
    user-installed keeps the removal transaction's dependency cleanup
    from sweeping a recipe package the base happened to ship as a
    dependency (in the retired uBlue base, fzf was such a case: a weak
    dependency of `just`). User-installed packages are never
    auto-removed.
    """
    packages = collect_packages(features, "packages")
    if not packages:
        return
    preinstalled = [package for package in packages if rpm_installed(package)]
    run(["dnf5", "install", "-y", *packages])
    for package in preinstalled:
        result = subprocess.run(
            ["dnf5", "mark", "-y", "user", package],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode != 0:
            print(f"Note: {package} already user-installed or not markable")


def plan_removal(candidates: list[str], installed: Callable[[str], bool]) -> tuple[list[str], list[str]]:
    """Split removal candidates into (to remove, skipped). Kept as a
    pure function over the installed probe so the skip-vs-fail contract
    is unit-testable."""
    to_remove: list[str] = []
    skipped: list[str] = []
    for package in candidates:
        if installed(package):
            to_remove.append(package)
        else:
            skipped.append(package)
    return to_remove, skipped


def remove_packages(features: list[FeatureConfig]) -> None:
    """Remove every collected removal candidate as one dnf5 transaction.
    Names the base image no longer ships are skipped, not fatal, so an
    upstream change cannot fail the build. This runs after the installs
    so the removal transaction matches the verified end state (base
    image plus this recipe's packages).
    """
    candidates = collect_packages(features, "remove")
    to_remove, skipped = plan_removal(candidates, rpm_installed)
    for package in skipped:
        print(f"Skipping {package}: not installed")
    if to_remove:
        run(["dnf5", "remove", "-y", *to_remove])


# ------------------------------------------------------- feature scripts


def run_feature_scripts(features: list[FeatureConfig]) -> None:
    """Feature-specific build steps. A feature ships build.sh only when
    it needs work beyond packages, files and services (desktop/'s font
    vendoring is the one today). They run after the package transactions
    and before the files phase, with FEATURE_DIR pointing at the
    feature's directory in the build context.
    """
    for feature in features:
        script = feature.dir / "build.sh"
        if not script.is_file():
            continue
        print(f"[feature: {feature.name}] build.sh")
        run(["bash", str(script)], env={**os.environ, "FEATURE_DIR": str(feature.dir)})


# ------------------------------------------------------------------ files


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_feature_files(features: list[FeatureConfig]) -> dict[str, tuple[str, Path]]:
    """Pre-pass over every feature's files tree before anything is
    copied. The copy phase turns the multi-tree layout's failure mode
    into a build failure: two features shipping the same path is only
    legal when the node kind and metadata agree. Files must be
    byte-identical and have identical mode bits; directories must have
    identical mode bits. Only regular files and directories may ship —
    a symlink or device would dodge the content check.

    Returns relative path -> (owning feature name, source node).
    """
    owner: dict[str, tuple[str, Path]] = {}
    for feature in features:
        source = feature.dir / "files"
        if not source.is_dir():
            continue
        for entry in sorted(source.rglob("*")):
            if entry.is_symlink() or not (entry.is_file() or entry.is_dir()):
                fail(f"Refusing to ship non-regular file: {entry}")
        for path in sorted(source.rglob("*")):
            rel = path.relative_to(source).as_posix()
            kind = "directory" if path.is_dir() else "file"
            if rel in owner:
                other_feature, other_path = owner[rel]
                other_kind = "directory" if other_path.is_dir() else "file"
                if kind != other_kind:
                    print(
                        f"{rel} is shipped as a {other_kind} by {other_feature} "
                        f"and as a {kind} by {feature.name};",
                        file=sys.stderr,
                    )
                    print("refusing to shadow a node with a different type.", file=sys.stderr)
                    sys.exit(1)
                if kind == "file" and (
                    file_digest(path) != file_digest(other_path)
                    or path.stat().st_mode & 0o7777 != other_path.stat().st_mode & 0o7777
                ):
                    print(
                        f"{rel} is shipped by both {other_feature} and {feature.name} "
                        "with different content or modes;",
                        file=sys.stderr,
                    )
                    print("refusing to shadow silently; give the file a single owner.", file=sys.stderr)
                    sys.exit(1)
                if kind == "directory" and (
                    path.stat().st_mode & 0o7777 != other_path.stat().st_mode & 0o7777
                ):
                    print(
                        f"{rel} is shipped as a directory by both {other_feature} "
                        f"and {feature.name} with different modes;",
                        file=sys.stderr,
                    )
                    print("refusing to shadow silently; give the directory a single owner.", file=sys.stderr)
                    sys.exit(1)
                # Note only file duplicates, as the bash runner did:
                # shared parent directories (etc, usr, ... tmpfiles.d
                # today) are structural and would note on every build.
                if kind == "file":
                    print(
                        f"Note: {rel} ships identically from {other_feature} and {feature.name}; "
                        "copying once.",
                        file=sys.stderr,
                    )
            else:
                owner[rel] = (feature.name, path)
    return owner


def copy_tree_verbose(source: Path, destination_root: Path) -> None:
    """Copy a files tree over the root — `cp -avf` equivalent: mode bits
    and timestamps are preserved (ownership is a no-op — the build
    context is root-owned and the build runs as root), directories
    included, one log line per entry so the build log shows every
    shipped path.
    """
    for entry in sorted(source.rglob("*")):
        target = destination_root / entry.relative_to(source)
        if entry.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            os.chmod(target, entry.stat().st_mode & 0o7777)
        elif entry.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(entry, target)
            shutil.copystat(entry, target)
            print(f"'{entry}' -> '{target}'")
        else:
            fail(f"Refusing to ship non-regular file: {entry}")


def copy_feature_files(features: list[FeatureConfig]) -> None:
    """Copy every feature's files tree over the package defaults, in
    feature order. Packages are installed first, so our files always
    win. The conflict pre-pass (scan_feature_files) deduplicates
    multi-feature ownership into one entry per shipped path, so the
    copy below walks the owner map grouped per feature — keeping the
    banner-then-entries log structure the bash runner had. Parent
    directories are always owned by an earlier-or-equal feature and
    sort before their children, so every parent exists (with its
    shipped mode) before the files under it land.
    """
    owner = scan_feature_files(features)
    by_feature: dict[str, list[tuple[str, Path]]] = {}
    for rel, (name, entry) in owner.items():
        by_feature.setdefault(name, []).append((rel, entry))
    for feature in features:
        entries = by_feature.get(feature.name)
        if not entries:
            continue
        print(f"[feature: {feature.name}] copying files")
        for rel, entry in sorted(entries):
            target = Path("/") / rel
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                os.chmod(target, entry.stat().st_mode & 0o7777)
            elif entry.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(entry, target)
                shutil.copystat(entry, target)
                print(f"'{entry}' -> '{target}'")
            else:
                fail(f"Refusing to ship non-regular file: {entry}")


def copy_signing_files() -> None:
    """Distribution and signature policy is image infrastructure, not a
    feature: it is owned by the build/distribution pipeline and copied
    independently of the feature runner. This keeps rechunking, signing
    and host trust policy together as release contracts instead of
    treating signing as an image application concern.
    """
    signing = REPO_ROOT / "build_files" / "signing" / "files"
    if signing.is_dir():
        copy_tree_verbose(signing, Path("/"))


# ------------------------------------------------------------- dconf, fonts


def bake_fontconfig_caches() -> None:
    """Bake fontconfig caches that stay valid once the image is deployed.

    fontconfig decides whether a directory's cache is fresh by comparing
    the mtime recorded inside the cache with the directory's mtime on
    disk. A bootc/ostree deployment checks /usr out with every mtime
    normalized to 0, while the container build leaves directories
    created by this script at the build timestamp. The dnf transactions
    regenerate the caches under /usr/lib/fontconfig/cache (the first
    <cachedir> in /etc/fonts/fonts.conf; it lives in /usr, ships with
    the image and is not discarded by the /var/cache build mount) — but
    only up to the state of that moment, so a font directory vendored
    afterwards is missing from them. On the deployed host the shipped
    caches still validate (both sides read mtime 0), fontconfig never
    rescans /usr/share/fonts, and any directory added after the last dnf
    transaction is invisible to every user; applications then silently
    fall back to other fonts. Exactly this hid the Moralerspace font
    from foot, waybar and rofi for freshly created users, while homes
    with a user-installed copy under ~/.local/share/fonts masked the
    breakage.

    Resetting the font directories to the epoch mtime the checkout
    will use and regenerating the caches afterwards ships caches that
    both list the new directory and validate on the host. This must
    stay the last step that touches fonts: package installs, removals,
    vendored files and every feature's files tree all happen above.
    Baking the caches also removes the first-login penalty of every
    user rebuilding a private cache: the shipped caches are trusted
    as-is, so a fresh session does not scan the font tree at all.
    """
    fonts = Path("/usr/share/fonts")
    for directory, _, _ in os.walk(fonts):
        os.utime(directory, (0, 0))
    run(["fc-cache", "-f"])


# -------------------------------------------------------------- initramfs


def regenerate_initramfs() -> str:
    """Regenerate the initramfs on top of this image's own package set.

    The fedora-bootc base bakes an initramfs during its own compose and
    ships it as /usr/lib/modules/<kver>/initramfs.img. That image
    reflects the base's package set, not ours: it carries the clevis
    stack (the base ships clevis for server/cloud automated unlocking)
    even though host-base removes it from the root filesystem, and it
    cannot carry plymouth (the base installs no plymouth), so `rhgb` on
    the kernel command line only brought the splash up after
    switch_root — the whole initrd phase ran on the raw console.
    Regenerating here closes both gaps and, more importantly, makes the
    boot-critical content deliberate: this host unlocks its LUKS root
    with a systemd TPM2 token, which needs systemd-cryptsetup, the
    libcryptsetup TPM2 token plugin and tpm2-tss inside the initramfs —
    until now present only because the base's dracut configuration
    happened to request them.

    Module selection stays with the base's own dracut configuration in
    /usr/lib/dracut/dracut.conf.d/*-bootc-*.conf (hostonly=no;
    add_dracutmodules for ostree, bootc, crypt, lvm, fips and
    tpm2-tss), and the flags below mirror the arguments the base itself
    recorded into its shipped initramfs (--reproducible --no-hostonly
    --add ostree), so this step keeps working even if those conf files
    change shape. Three deltas are ours and intended: plymouth rides
    along automatically (it is installed in the root filesystem, so the
    splash covers the initrd phase too) but renders through simpledrm —
    host-base's plymouthd.defaults
    (features/host-base/files/usr/share/plymouth/plymouthd.defaults) sets
    UseSimpledrm=1, which flips dracut's 45plymouth dependency from the
    drm module to simpledrm; without it the generic drm module would
    ship every KMS driver and ~140 MB of GPU firmware (three quarters of
    it NVIDIA GSP firmware for nouveau) for no visual gain on this host,
    since native amdgpu KMS takes over in the real root anyway. At
    runtime plymouthd also renders the LUKS prompt on simpledrm — safe
    here because the TPM2 token unlocks unattended and the prompt only
    appears as a fallback (the plymouth package's default is to avoid
    simpledrm whenever a prompt may appear). The files phase above must
    therefore precede this step. Network-root support is absent because
    host-base removes dracut-network before this phase (local NVMe root
    only). 50-bootc-clevis.conf goes the same way: it requests the
    clevis dracut modules whose packages this image removes.

    Returns the kernel version string for the assertions below.
    """
    Path("/usr/lib/dracut/dracut.conf.d/50-bootc-clevis.conf").unlink(missing_ok=True)

    # Exactly one kernel: the version query below would be ambiguous
    # with more, so refuse to pick one blindly.
    query = subprocess.run(["rpm", "-q", "kernel-core"], text=True, capture_output=True)
    installed = [line for line in query.stdout.splitlines() if line.strip()]
    if len(installed) != 1:
        fail("Expected exactly one installed kernel-core; refusing to pick one blindly.")
    kernel_version = subprocess.run(
        ["rpm", "-q", "--queryformat", "%{version}-%{release}.%{arch}", "kernel-core"],
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()

    # DRACUT_NO_XATTR=1 skips setting security.selinux xattrs, which
    # fails in container builds (dracut-ng#1561). The base's conf
    # exports it too; this is insurance for a base that stops doing so.
    env = {**os.environ, "DRACUT_NO_XATTR": "1"}

    # The ostree container layout makes /root a symlink to var/roothome.
    # dracut's create_directories sees that and tries to install the
    # symlink, and with the fips module active (the base's conf requests
    # it) every dracut-install call runs in --fips mode, which cannot
    # install a symlink pointing at a directory: the initramfs then
    # ships without the /root directory entry and every build log
    # carries a confusing non-fatal "FAILED" error line. Swap the
    # symlink for a real directory around the dracut run and restore the
    # layout afterwards; the assert below pins the directory entry this
    # produces. If dracut fails, the RUN aborts and no half-swapped
    # state is ever committed.
    os.rename("/root", "/root.blue-ibex-dracut-swap")
    os.mkdir("/root", 0o700)
    run(
        [
            "dracut",
            "--reproducible",
            "--no-hostonly",
            "--add",
            "ostree",
            "--kver",
            kernel_version,
            "-f",
            f"/usr/lib/modules/{kernel_version}/initramfs.img",
        ],
        env=env,
    )
    os.rmdir("/root")
    os.rename("/root.blue-ibex-dracut-swap", "/root")
    os.chmod(f"/usr/lib/modules/{kernel_version}/initramfs.img", 0o644)
    return kernel_version


REQUIRED_DRACUT_MODULES = [
    # The LUKS unlock stack (crypt + systemd-cryptsetup + tpm2-tss for
    # the token), the bootc/ostree boot flow, the root filesystem, and
    # the splash that keeps the initrd phase off the raw console —
    # rendered by plymouth on the kernel's built-in simpledrm
    # framebuffer (see plymouthd.defaults in host-base's files).
    "crypt",
    "systemd-cryptsetup",
    "tpm2-tss",
    "ostree",
    "bootc",
    "btrfs",
    "plymouth",
    "simpledrm",
]

REQUIRED_INITRAMFS_FILES = [
    # The unlock tool itself, the TPM2 token plugin that keeps the
    # unlock unattended, and the splash daemon.
    "usr/bin/systemd-cryptsetup",
    "usr/lib64/cryptsetup/libcryptsetup-token-systemd-tpm2.so",
    "usr/bin/plymouthd",
]

REQUIRED_INITRAMFS_DIRS = [
    # The root-level skeleton dracut lays down. root is here because the
    # ostree /root symlink needs the swap above; sysroot guards the same
    # create_directories pass.
    "root",
    "sysroot",
]

GPU_REGRESSION_PATTERN = r"usr/lib/firmware/(nvidia|amdgpu)/|drivers/gpu/drm/(amd|nouveau|i915|xe)/"


def check_initramfs(listing: str, modules: str) -> list[str]:
    """Pure checks over `lsinitrd` output (the archive listing and the
    image's dracut modules.txt): return every violation, empty when OK.
    Pure so the boot contract is unit-testable against captured
    lsinitrd fixtures."""
    violations: list[str] = []
    module_lines = modules.splitlines()
    for module in REQUIRED_DRACUT_MODULES:
        if module not in module_lines:
            violations.append(f"initramfs is missing dracut module '{module}'")
    for required in REQUIRED_INITRAMFS_FILES:
        if not re.search(rf" {re.escape(required)}$", listing, re.MULTILINE):
            violations.append(f"initramfs is missing '{required}'")
    for directory in REQUIRED_INITRAMFS_DIRS:
        if not re.search(rf"^d.* {re.escape(directory)}$", listing, re.MULTILINE):
            violations.append(f"initramfs is missing the '{directory}' directory entry")
    # And clevis must not ride along: host-base removes its packages
    # from this image, so the initramfs and the root filesystem should
    # agree on its absence.
    if re.search(r"clevis", listing, re.IGNORECASE):
        violations.append(
            "initramfs unexpectedly contains clevis; it must track the root filesystem (removed)"
        )
    # The GPU driver stack must stay out too: plymouth renders on the
    # built-in simpledrm framebuffer (plymouthd.defaults,
    # UseSimpledrm=1), so any KMS driver or GPU firmware riding along
    # means the override stopped reaching dracut and the generic drm
    # module is back — fail loudly instead of shipping a ~140 MB
    # regression.
    if re.search(GPU_REGRESSION_PATTERN, listing):
        violations.append(
            "initramfs unexpectedly contains GPU drivers or firmware; the UseSimpledrm=1 "
            "override in plymouthd.defaults must have stopped reaching dracut"
        )
    return violations


def assert_initramfs_content(kernel_version: str) -> None:
    """Assert the regenerated initramfs carries what booting this host
    needs. These checks turn implicit base-image assumptions into a
    build contract: a base that trims its dracut configuration, or a
    package rename that drops a piece, fails the build here instead of
    the machine quietly losing unattended unlock (or the splash) on the
    next deploy.
    """
    image = f"/usr/lib/modules/{kernel_version}/initramfs.img"
    listing = subprocess.run(["lsinitrd", image], text=True, capture_output=True, check=True).stdout
    modules = subprocess.run(
        ["lsinitrd", image, "usr/lib/dracut/modules.txt"],
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    violations = check_initramfs(listing, modules)
    for violation in violations:
        print(violation, file=sys.stderr)
    if violations:
        sys.exit(1)


# ----------------------------------------------------------- signing key


def install_signing_key() -> None:
    """Ship the cosign public key next to the signature enforcement
    policy in build_files/signing/files/etc/containers/policy.json.
    The Containerfile guarantees the key is part of the build context;
    without it the image would carry a policy that rejects every future
    upgrade, so fail loudly, not silently.
    """
    key = REPO_ROOT / "cosign.pub"
    if not key.is_file():
        fail(
            "cosign.pub is missing from the build context; refusing to build "
            "an image whose policy requires signature verification."
        )
    destination = Path("/etc/pki/containers/blue-ibex.pub")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(key, destination)
    os.chmod(destination, 0o644)


# ------------------------------------------------------------- os-release


def parse_os_release(text: str) -> dict[str, str]:
    """Minimal os-release reader: KEY=VALUE lines, values optionally
    double-quoted."""
    release: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Za-z0-9_]+)=(.*)$", line)
        if not match:
            continue
        value = match.group(2)
        if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        release[match.group(1)] = value
    return release


def compute_os_version(base_version: str, os_release_text: str) -> str:
    """CI passes the base image's version label (e.g. "45.20261217.0")
    as BASE_VERSION, because fedora-bootc's os-release has no
    OSTREE_VERSION — only VERSION_ID. Local builds without the build arg
    fall back to OSTREE_VERSION (the old ostree bases carried it) and
    then to VERSION_ID, so the menu title degrades to "blue-ibex 45"
    instead of failing the build.
    """
    if base_version:
        return base_version
    release = parse_os_release(os_release_text)
    version = release.get("OSTREE_VERSION") or release.get("VERSION_ID") or ""
    if not version:
        fail("Could not determine OS version (BASE_VERSION unset and os-release carries none)")
    return version


def rebrand_os_release_text(text: str, image_name: str, os_version: str) -> str:
    """Rebrand os-release: replace NAME / VERSION / PRETTY_NAME /
    IMAGE_ID / IMAGE_VERSION, drop VARIANT / VARIANT_ID, and append
    IMAGE_ID / IMAGE_VERSION when the file does not carry them (some of
    these keys do not exist in Fedora's generic os-release). Keep
    ID=fedora: changing it affects dnf and GRUB's EFI directory.
    GRUB/BLS builds the boot menu title from PRETTY_NAME, and the base
    image ships Fedora's generic branding (for example, "Fedora Linux
    45... (Forty Five)"), so this replaces it with the image name. The
    window manager is a login-time choice, so no variant/profile suffix
    is claimed.
    """
    replacements = {
        "NAME": f'NAME="{image_name}"',
        "VERSION": f'VERSION="{os_version}"',
        "PRETTY_NAME": f'PRETTY_NAME="{image_name} {os_version}"',
        "IMAGE_ID": f'IMAGE_ID="{image_name}"',
        "IMAGE_VERSION": f'IMAGE_VERSION="{os_version}"',
    }
    lines: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        key = line.split("=", 1)[0] if "=" in line else None
        if key in ("VARIANT", "VARIANT_ID"):
            continue
        if key in replacements:
            lines.append(replacements[key])
            seen.add(key)
        else:
            lines.append(line)
    for key in ("IMAGE_ID", "IMAGE_VERSION"):
        if key not in seen:
            lines.append(replacements[key])
    return "\n".join(lines) + "\n"


def rebrand_os_release() -> None:
    image_name = "blue-ibex"
    os_release_path = Path("/usr/lib/os-release")
    base_version = os.environ.get("BASE_VERSION", "")
    os_release_text = os_release_path.read_text()
    os_version = compute_os_version(base_version, os_release_text)
    os_release_path.write_text(rebrand_os_release_text(os_release_text, image_name, os_version))
    # /etc/system-release is a symlink to this file. Keep the legacy
    # release file in sync so tools that still read it do not report
    # Fedora's codename.
    Path("/usr/lib/fedora-release").write_text(
        f"{image_name} release {os_version.split('.', 1)[0]}\n"
    )


# -------------------------------------------------------------- services


SYSTEMCTL_ARGV: dict[str, Callable[[str], list[str]]] = {
    "enable": lambda unit: ["systemctl", "enable", unit],
    "disable": lambda unit: ["systemctl", "disable", unit],
    "global-enable": lambda unit: ["systemctl", "--global", "enable", unit],
    "global-disable": lambda unit: ["systemctl", "--global", "disable", unit],
    "set-default": lambda unit: ["systemctl", "set-default", unit],
}


def apply_services(features: list[FeatureConfig]) -> None:
    """Apply every feature's service actions. `global-*` maps to
    `systemctl --global` (the user-manager counterpart, which links
    units into every user's default.target). The same offline mechanism
    as the base image's own preset handling; features own the
    declarations, the runner owns the invocation.
    """
    for feature in features:
        for action, unit in feature.service_actions():
            print(f"[feature: {feature.name}] systemctl {action} {unit}")
            run(SYSTEMCTL_ARGV[action](unit))


# ------------------------------------------------------------------- main


def main() -> None:
    # Line-buffer the runner's own prints so they interleave with
    # subprocess output in the build log the way bash's did: Python
    # block-buffers stdout when it is a pipe, which scrambles phase
    # labels against dnf/dracut/systemctl output in CI logs.
    sys.stdout.reconfigure(line_buffering=True)
    print("Building blue-ibex")
    features = discover_features(FEATURES_DIR)
    if not features:
        fail(f"No features found under {FEATURES_DIR}; refusing to build an empty image.")

    install_packages(features)
    remove_packages(features)
    run_feature_scripts(features)
    copy_feature_files(features)
    copy_signing_files()

    # Compile the system dconf database from /etc/dconf/db/local.d. The
    # dconf RPM ships /etc/dconf/profile/user with system-db:local, so
    # gsettings on the host and the xdg-desktop-portal-gtk settings
    # backend (Flatpak apps) read the compiled result at runtime.
    run(["dconf", "update"])

    bake_fontconfig_caches()
    kernel_version = regenerate_initramfs()
    assert_initramfs_content(kernel_version)
    install_signing_key()
    rebrand_os_release()
    apply_services(features)


if __name__ == "__main__":
    main()
