# Base trimming

fedora-bootc is assembled for server, cloud and VM use cases; this image
is a bare-metal desktop. This feature removes the base's server/cloud
baggage: the clevis network-unlocking stack (this host unlocks LUKS with
a systemd TPM2 token instead), kdump, the sssd domain stack, the SSH
server (the client stays), cloud agents, legacy iptables units, server
tuning daemons, console login hints, the qemu-user-static cross-arch
emulator family (~175 MB), and the dracut network/squash modules (the
root filesystem is local NVMe — the regenerated initramfs deliberately
carries neither; the assertions in `build_files/build.sh` pin that).

`services.txt` additionally disables the base-preset
`bootc-fetch-apply-updates.timer`: this host updates on demand with
`bootc upgrade`, matching the pre-migration behavior
(rpm-ostreed-automatic was never enabled here either).

Names the base no longer ships are skipped at build time instead of
failing it; the per-package rationale lives as comments in
`packages-remove.txt`, including the deliberate non-removals
(NetworkManager-tui stays — the rescue-kit pins it; the openssh
subpackage that both clients and server require is not listed, or the
client would go with the server).
