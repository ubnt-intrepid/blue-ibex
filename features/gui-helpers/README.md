# GUI helpers

Compositor-independent GUI utilities — the removable tail of the
desktop: delete this feature (or a line in it) and the image gets
leaner with nothing else to unwind.

- `blueman` — Bluetooth device management.
- `nautilus` — the file manager; rides on the gvfs stack
  ([desktop-integration](../desktop-integration/README.md)), which
  brings udisks2 with it.
- `network-manager-applet` + `nm-connection-editor` — the tray applet
  and its connection editing dialogs, pairing with nmtui from
  [rescue-kit](../rescue-kit/README.md) as the GUI-side network editor.
- pavucontrol moved to [audio](../audio/README.md) — it is the volume
  GUI, not a generic helper.
