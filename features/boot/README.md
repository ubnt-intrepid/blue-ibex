# Boot chain

This feature owns the boot-time inputs: the `dracut` and
`plymouth-system-theme` packages (pinned so a base change cannot
silently drop the tools the build depends on) and
`files/usr/share/plymouth/plymouthd.defaults`, which sets
`UseSimpledrm=1`.

The rest of the boot chain is an image-level contract that spans
features, so it lives in the global phase in `build_files/build.sh`:

- The initramfs is regenerated on top of this image's own package set
  (`--reproducible --no-hostonly --add ostree`, mirroring the flags the
  base recorded into its own initramfs), so the splash covers the initrd
  phase (the base installs no plymouth) and the clevis modules the base
  baked in are gone (base-trim removes their packages).
- `UseSimpledrm=1` flips dracut's plymouth dependency from the generic
  drm module to simpledrm, keeping every KMS driver and ~140 MB of GPU
  firmware out of the initramfs: plymouth renders on the kernel's
  built-in framebuffer, and native amdgpu KMS takes over in the real
  root. At runtime plymouthd also renders the LUKS prompt on simpledrm —
  safe here because the TPM2 token unlocks unattended and the prompt is
  only a fallback.
- The regeneration is followed by content assertions (crypt,
  systemd-cryptsetup, tpm2-tss, ostree, bootc, btrfs, plymouth,
  simpledrm; the unlock binaries; no clevis; no GPU drivers or
  firmware). They turn implicit base-image assumptions into a build
  contract: a trimmed dracut configuration or a renamed package fails
  the build instead of the machine quietly losing unattended unlock or
  the splash on the next deploy.

Read the comments in `build_files/build.sh` before changing anything
here — that script is the single owner of the ordering and the
assertions.
