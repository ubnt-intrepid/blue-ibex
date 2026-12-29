# Base trimming

fedora-bootc is assembled for server, cloud and VM use cases; this image
is a bare-metal desktop. This feature removes the base's server/cloud
baggage. Names the base no longer ships are skipped at build time
instead of failing it (realmd is the one such no-op today: kept with
the domain stack it pairs with, in case a future compose ships it).

`services.txt` additionally disables the base-preset
`bootc-fetch-apply-updates.timer`: this host updates on demand with
`bootc upgrade`, matching the pre-migration behavior
(rpm-ostreed-automatic was never enabled here either).

## What goes, and why

| Group | Packages | Why |
|---|---|---|
| Cross-arch emulators | the `qemu-user-static` family (18 names) | ~175 MB installed against fedora-bootc 45. Kept at the migration for cross-arch container development (`podman build/run --platform` via the binfmt_misc configs the subpackages drop into `/usr/lib/binfmt.d`); that use never materialized. The removal is unobstructed: the bare name is a license-only metapackage pulling the arch subpackages, `containers-common-extra` only Recommends the family, and its conditional Requires on aarch64/arm/x86 applies only under `fedora-release-identity-server`, which fedora-bootc does not ship. With the subpackages gone, `/usr/lib/binfmt.d` is empty and systemd-binfmt has nothing to register; reinstalling one arch subpackage later restores that path. |
| Network-bound disk unlocking | clevis, clevis-dracut, clevis-luks, clevis-pin-tpm2, clevis-systemd, jose, libjose, luksmeta, libluksmeta | This host unlocks LUKS with a systemd TPM2 token inside systemd-cryptsetup — clevis never participated (zero clevis-luks-askpass invocations across the retained journal). The token path needs no clevis; the initramfs assertions in `build_files/build.sh` pin what it does need. luksmeta/libluksmeta are the LUKS1-era metadata tools the clevis flow used; LUKS2 keeps its metadata in the header itself. |
| Crash dump capture | kdump-utils, kexec-tools, makedumpfile | A desktop does not collect kernel crash dumps. |
| Enterprise domain integration | the sssd stack, adcli, adcli-selinux, realmd, libipa_hbac | A personal, single-user machine. Only the remote backends were dropped at first; the local stack that stayed turned out to be dead weight too: sssd never ran (no domains configured), nothing outside the stack requires what remained, and neither nsswitch.conf nor any PAM file references sss — local logins go through the plain files provider. The remaining sssd-* packages require one another, so they leave in a single transaction. |
| SSH server | openssh-server | A client machine with no plans to accept inbound SSH. The client stack stays: `openssh-clients`, and the `openssh` subpackage it requires — on F45 that name carries the common files and both clients and server depend on it, so it must not be listed here or the client goes with it. The base ships sshd disabled, so removing the server is byte weight plus a guarantee that no future compose can preset-enable the daemon. The emergency deploy (docs/deploy.md) pipes the image into root's podman storage for exactly this reason. |
| Cloud provisioning | WALinuxAgent-udev, NetworkManager-cloud-setup, cloud-utils-growpart | Cloud agents on bare metal. |
| Legacy firewall units | iptables-services, iptables-utils, iproute-tc | firewalld uses the nftables backend; traffic shaping is unused. |
| Server tuning daemons | irqbalance, stalld | No desktop benefit; the host has been running without both since before the migration. |
| Console login hints | console-login-helper-messages (+ issuegen, profile) | Server issue/motd generation. |
| Initramfs builder modules | dracut-network, dracut-squash | The build regenerates the initramfs after this removal (`build_files/build.sh`), so dropping these also keeps network-root and squashfs support out of the early boot environment — intended: the root filesystem is local NVMe. The regenerated module set is pinned by the assertions there. |
| Misc server utilities | socat, sg3_utils, sg3_utils-libs, polkit-pkla-compat, wcurl | Server-side odds and ends with no desktop use. |

## What deliberately stays

- `NetworkManager-tui` — the rescue-kit pins it as the console-side
  network editor (nmtui); the fedora-bootc base already ships it, and
  the pin keeps it user-installed so this feature's sweep cannot drop
  it.
- The retired uBlue base's entries (ujust, browser RPMs, ibus, guest
  agents) were dropped from this list once the fedora-bootc migration
  settled: that base never shipped them, so they only ever printed
  skip lines in the build log (verified against fedora-bootc 45,
  2026-12).
