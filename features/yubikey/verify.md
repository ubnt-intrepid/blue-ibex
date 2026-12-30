# YubiKey: change-specific checks

Run these when changing this feature. Login integration is covered by
[identity/verify.md](../identity/verify.md).

## Container

```bash
rpm -q pam-u2f pamu2fcfg yubikey-manager opensc pcsc-lite-ccid
```

## Host

At the greetd/tuigreet prompt, pick an enrolled user and confirm the
`pam_u2f` cue and PIN prompt render, then touch the key. The login must
complete without a password. Confirm the fallback password still works
for users without an enrolled token.

With a YubiKey inserted, verify pcscd sees the reader and that PIV and
OpenPGP applications are reachable:

```bash
ykman info
ykman piv info
ykman openpgp info
```
