# blue-ibex

A personal bootc OS image, built with GitHub Actions and deployed to the
host with `bootc`.

The image is a thin customization layer on top of the official Fedora
bootc base (`quay.io/fedora/fedora-bootc:45` — kernel, boot chain,
NetworkManager, podman, no desktop environment): the whole OS is defined
in this repository instead of being tweaked on the machine by hand. Sway
is the window manager shipped today; the greeter offers a login-time
session menu, so more window managers can be added to the same image
rather than built as separate variants.

## What this image changes

| Area | Change |
|---|---|
| Desktop | Sway built on Fedora's `sway-config-fedora` defaults (waybar, foot, rofi, dunst) |
| Login manager | `greetd` + `tuigreet` on VT 1, with a login-time session menu |
| Japanese input | `fcitx5` + `fcitx5-skk`, autostarted; new users get SKK as the default ([docs](docs/japanese-input.md)) |
| Fonts | Noto Sans CJK as the UI font; Moralerspace Argon HW for the shell, vendored and sha256-pinned by the build |
| Theming | Breeze Dark for applications, Ayu Mirage for the compositor shell ([docs](docs/theming.md)) |
| Keyboard | `jp106` with Caps Lock remapped to Control, console and X11/Wayland alike |
| Security keys | `pam-u2f` and `yubikey-manager` for FIDO2/U2F login |
| User tools | `zsh`, `chezmoi`, `git`, `ripgrep`, `podman-compose`, TUI management tools (nmtui, lazygit, podman-tui, gdu…), minimal GUI helpers |
| OS identity | `os-release` rebranded so GRUB/BLS shows `blue-ibex <version>` |
| Signature enforcement | cosign key and a scoped policy shipped in the image; unsigned updates rejected ([docs](docs/signing.md)) |
| Base trimming | fedora-bootc's server/cloud baggage dropped: qemu-user-static, clevis, kdump, sssd domain backends, cloud agents; uBlue-era removals (ujust, Firefox RPMs, ibus, guest agents) kept as self-skipping no-ops |

The authoritative details for each row live with the code: the package
lists, `build_files/build.sh`, and the header comments of the files in
`system_files/`.

## Repository layout

```text
Containerfile              # build entrypoint: FROM fedora-bootc:<major>, runs build.sh
build_files/               # build.sh, packages.txt, packages-remove.txt
system_files/              # copied over package defaults, by absolute path
.github/workflows/         # build, registry cleanup, lockfile verification
cosign.pub                 # signature verification key shipped in the image
docs/                      # deep dives — see the index below
```

Every build is published to two public registries —
`ghcr.io/ubnt-intrepid/blue-ibex` and `quay.io/ubnt-intrepid/blue-ibex` —
with an identical digest, under a single tag set: `:latest` moves with
every build; `:YYYYMMDD` / `:<sha>` immutable tags are added on manual
workflow runs. The `:sway` tag of the earlier per-profile layout is
retired and superseded by `:latest` — selecting a window manager is a
login-time choice, not a deployment-time one.

## Deploying to a host

> These commands change the booted OS. Reboot afterwards; a rollback
> entry is kept automatically.

The published image is a **plain** bootc image, so the host needs `bootc`
1.1 or later (every Fedora Atomic release since F41). Both publishing
registries are public, so hosts need no registry login; pull from
whichever you prefer. CI rebuilds weekly against the pinned Fedora
release tag, so hosts pick up Fedora point updates (kernel, firmware,
security fixes) with `bootc upgrade` without manual pushes; Fedora
release bumps are a one-line `FROM` tag change (see
[AGENTS.md](AGENTS.md)).

```bash
sudo bootc switch ghcr.io/ubnt-intrepid/blue-ibex:latest
# or the identical image from quay.io:
# sudo bootc switch quay.io/ubnt-intrepid/blue-ibex:latest
sudo systemctl reboot
```

Updating and rolling back:

```bash
sudo bootc upgrade     # apply a newer build of the same tag
sudo bootc rollback    # go back to the previous deployment
sudo systemctl reboot
```

Default-branch images are cosign-signed, and the image itself ships the
verification key and a scoped policy, so **after the first deployment**
`bootc upgrade` rejects unsigned images before downloading them. Only
the initial `bootc switch` happens before the policy exists on the host.
Details: [docs/signing.md](docs/signing.md).

## Documentation

| Document | Covers |
|---|---|
| [AGENTS.md](AGENTS.md) | How to change the image: packages, config, window managers, local verification builds, emergency deploys |
| [docs/rechunking.md](docs/rechunking.md) | Why every CI build rechunks, and the published image format |
| [docs/signing.md](docs/signing.md) | Cosign signing and the enforcement policy shipped in the image |
| [docs/ci.md](docs/ci.md) | Build workflow mechanics, the actions lockfile, registry setup, image cleanup |
| [docs/theming.md](docs/theming.md) | Theme mechanism per toolkit and the user-level override for each |
| [docs/japanese-input.md](docs/japanese-input.md) | fcitx5/SKK setup, including the one-time step for existing users |
| [docs/homed.md](docs/homed.md) | Creating interactive users with systemd-homed (day-2 host operation) |

## License

Apache License 2.0. See [LICENSE](LICENSE).
