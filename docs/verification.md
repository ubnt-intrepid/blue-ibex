# Local verification

CI is the canonical build path; a local build exists to verify a
change before pushing. Build the image, run the container checks
against it, then — after deploying — the host checks. The rules for
working on this repository live in [AGENTS.md](../AGENTS.md); this
document is the checklist.

## Build

```bash
podman build --pull=always -t localhost/blue-ibex:latest .
```

The build ends with `bootc container lint`, so a successful build is a
rough sanity check. If rootless podman cannot create the build storage,
run the same command with `sudo`.

## Container checks

Inspect the result without booting it:

```bash
podman run --rm -it localhost/blue-ibex:latest bash

# inside the container:
rpm -q sway fcitx5 fcitx5-skk zsh chezmoi git nautilus
rpm -q kmscon kmscon-freetype   # console stack: kmscon rides in the base, freetype is our pin
rpm -q NetworkManager-tui                              # nmtui: the one kept convenience TUI
rpm -q rsync zip strace lm_sensors                     # console rescue kit (2026-12 inventory)
rpm -q podman-tui lazygit gdu pamixer nload iftop fzf sysstat   # -> all "not installed": day-2 nix installs
# lm_sensors.service is a preset-enabled boot oneshot — stock behavior
# for the package, recorded so a preset change is caught here.
systemctl is-enabled lm_sensors.service
# Host-side native build baseline (2026-12): the toolchain, CPython's
# link set, and libatomic ride in (the packages.txt block comment owns
# the rationale); the smoke build proves the headers resolve and the
# compiler actually links. kernel-devel, tk-devel and libyaml-devel
# are the deliberate exclusions — checked so an accidental inclusion
# via a future dependency change shows up here.
rpm -q libatomic gcc gcc-c++ make patch glibc-devel openssl-devel zlib-ng-compat-devel readline-devel sqlite-devel bzip2-devel xz-devel libffi-devel gdbm-devel libuuid-devel ncurses-devel
rpm -q kernel-devel tk-devel libyaml-devel   # -> all "not installed"
echo 'int main(void){return 0;}' | cc -x c - -o /tmp/cc-smoke && /tmp/cc-smoke && echo cc-ok
rpm -q breeze-gtk-gtk3 breeze-gtk-gtk4 breeze-cursor-theme papirus-icon-theme qt6ct
rpm -q fontawesome-7-free-fonts
ls -l /usr/share/fonts/moralerspace-argon-hw/
# Regression check for the baked fontconfig caches (the long comment in
# build_files/build.sh explains why they exist): simulate the epoch
# mtimes of an ostree checkout, then confirm that a user with an empty
# HOME still enumerates the vendored font through the shipped caches.
find /usr/share/fonts -type d -exec touch -d @0 {} +
env HOME=/tmp/fresh fc-list | grep -i moralerspace
# Login front-end (docs/login.md): greetd + tuigreet on VT 1, the
# console fallback on VT 2+, and the PAM deltas that route the entry
# points into the PIN-requiring stack.
rpm -q greetd tuigreet
systemctl is-enabled greetd.service               # -> enabled (display-manager alias)
systemctl is-enabled kmsconvt@tty1.service        # -> disabled: greetd owns VT 1
grep 'substack *password-auth' /etc/pam.d/greetd /etc/pam.d/login
! grep pam_oo7 /etc/pam.d/login
cat /etc/greetd/config.toml
cat /usr/lib/tmpfiles.d/tuigreet.conf             # the remember-features cache dir
cat /etc/kmscon/kmscon.conf
# YubiKey login factor (docs/users.md): the module and the enrollment
# tool ride in; the authselect wiring itself is day-2 host state,
# invisible to a container.
rpm -q pam-u2f pamu2fcfg
rpm -q pam_yubico                                      # -> "not installed": challenge-response dropped
rpm -q opensc gnupg2-scdaemon pcsc-lite-ccid            # other interfaces + the CCID reader driver
# Secret Service (docs/login.md): the daemon and its portal backend
# ride in, the daemon's user unit is enabled globally and carries the
# ImportCredential line the keyring unlock rides on; the PAM module is
# gone for good.
rpm -q oo7-daemon oo7-portal
rpm -q pam_oo7                                    # -> "not installed"
grep ImportCredential= /usr/lib/systemd/user/oo7-daemon.service
ls /etc/systemd/user/default.target.wants/        # -> oo7-daemon.service
# SELinux tools for host-side policy state (docs/nix.md).
rpm -q policycoreutils-python-utils libselinux-utils
# Multi-user Nix (docs/nix.md): the daemon set rides in, and the
# /var/nix bind mount and the daemon service are enabled.
rpm -q nix nix-daemon nix-legacy
systemctl is-enabled nix.mount var-nix.service nix-daemon.service
cat /etc/vconsole.conf
# Regression check: the custom TTY keymap must actually load. Its include
# directive resolves against kbd-misc's jp106.map.gz in the same
# directory, so a kbd data relocation fails here loudly instead of the
# console silently reverting to the default layout.
loadkeys -b jp106-nocaps >/dev/null && echo keymap-ok
cat /etc/gtk-3.0/settings.ini
cat /etc/dconf/db/local.d/00-theme
ls -l /etc/dconf/db/local   # compiled by `dconf update` during the build
cat /etc/sway/config.d/20-appearance.conf
cat /etc/xdg/foot/foot.ini
# Migration sanity (fedora-bootc base): the desktop essentials the old
# uBlue base used to carry are explicit pins now, and the new base's
# server/cloud baggage is gone.
rpm -q flatpak pipewire wireplumber pipewire-pulseaudio NetworkManager-wifi wpa_supplicant
rpm -q kernel-modules-extra glibc-langpack-ja glibc-langpack-en google-noto-color-emoji-fonts zram-generator-defaults
systemctl is-enabled firewalld
systemctl is-enabled bootc-fetch-apply-updates.timer   # -> disabled: updates stay manual
rpm -q clevis kdump-utils realmd openssh-server sssd-common   # -> all "not installed"
rpm -q openssh openssh-clients   # -> installed: outbound ssh stays
# The initramfs is regenerated by the build (build_files/build.sh) and
# its assertions ran there; this re-checks the shipped artifact. Expect
# all eight modules, all three files, both directory entries, and no
# clevis or GPU firmware output.
IMG=/usr/lib/modules/*/initramfs.img
lsinitrd $IMG usr/lib/dracut/modules.txt | grep -xE 'crypt|systemd-cryptsetup|tpm2-tss|ostree|bootc|btrfs|plymouth|simpledrm'
lsinitrd $IMG | grep -E 'usr/bin/(systemd-cryptsetup|plymouthd)$|libcryptsetup-token-systemd-tpm2.so$'
lsinitrd $IMG | grep -E '^d.* (root|sysroot)$'
! lsinitrd $IMG | grep -qi clevis
! lsinitrd $IMG | grep -E 'firmware/(nvidia|amdgpu)/'
# The qemu-user-static family is removed as well (the cross-arch
# container dev it was kept for at the migration never happened); the
# note in build_files/packages-remove.txt records the decision.
rpm -q qemu-user-static qemu-user-static-aarch64       # -> "not installed"
```

## Host checks

The console login only engages on a booted host — a container has no
DRM device and no logind sessions — so finish on the host after one
console login:

```bash
systemctl status greetd.service                    # active, tuigreet on VT 1
# The greeter is the verification point for the YubiKey factor's UX
# (docs/users.md): pick the user, and the pam_u2f cue and PIN prompt
# must render inside tuigreet; touch completes the login with no
# password typed.
# The fallback console: Ctrl-Alt-F2 spawns the kmscon console (logind
# autovt). It must render the Ayu Mirage background (#242936, not
# black) — palette=custom silently falling back to the legacy palette
# is the failure mode to catch by eye — and starting sway from there
# still takes `kmscon-launch-gui start-sway` (kmscon owns the GPU
# while it runs; docs/login.md). Expect a lid-close suspend to land on
# swaylock (swayidle's before-sleep hook) after resume.
# Keyring unlocked with no password typed: after a YubiKey login
# (docs/users.md) the daemon logs "Unlocking session keyring with
# systemd credential"; the login collection must read unlocked.
busctl --user get-property org.freedesktop.secrets \
    /org/freedesktop/secrets/collection/login \
    org.freedesktop.Secret.Collection Locked      # -> "b false"
# Boot-console noise, expected and harmless: dracut's 90crypt module
# logs one "Failed to start systemd-cryptsetup@luks\x2d…" per boot
# (a double-escaped unit name in the udev rule it generates; dracut
# issue #723). The unlock itself succeeds, and plymouth in the
# regenerated initramfs keeps the console copy off the panel; only the
# journal line remains.
journalctl -b | grep 'Failed to start systemd-cryptsetup'
# Nix daemon: running since boot, and any user reaches the store
# through its socket (docs/nix.md).
systemctl status nix-daemon.service
nix store info                                    # as any user: "Store URL: daemon"
# The pcsc-lite-ccid pin, end to end (docs/users.md): with a YubiKey
# inserted, pcscd must see the reader and the OpenPGP application must
# list. Without the driver this fails with "no smart card readers".
ykman openpgp info
# AVC triage path on this image: no auditd, so grep the journal
# (docs/nix.md records the mechanism).
journalctl -b -g avc
```

## Local build vs published image

CI publishes a different format from a local build: the rechunk step
prunes `/sysroot` and re-splits the rootfs into per-package layers, so
the published image is plain (non-OSTree) — deployable with `bootc`
1.1+ and consumable by `rpm-ostree`, but not byte-comparable to a
local layered build. Unchanged packages reuse identical layers across
builds, and removed-package bytes stop shipping in the published
image. The mechanics and measured effect live in
[deploy.md](deploy.md); if a registry-less deploy of a local build is
ever needed, the procedure is there too
([Emergency deploy without registry access](deploy.md#emergency-deploy-without-registry-access)).
