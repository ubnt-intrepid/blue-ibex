# Quickshell (on trial)

Quickshell ships for experimentation only: nothing in the image uses it
yet — no session wiring and no system config ship with it. The packages
are here so users can experiment from the running Sway session:
`qs -c <name>` with a config under `~/.config/quickshell/<name>/`.

The F45 package is a pre-1.0 git snapshot (0.2.1^git20260209) and
upstream promises API breaks before 1.0; configs written against the
latest upstream docs (v0.3.x) may need adjusting. Ending the trial is
deleting this feature directory — the optionality is the point of it
being its own feature.

The QML module packages follow upstream's install recommendations:
`qt6-qt5compat` for gaussian-blur effects (MultiEffect suffices for
most panels), `qt6-qtimageformats` for WEBP and other less common
image formats, and `qt6-qtmultimedia` for media playback / album art
in shell components (it pulls the ffmpeg-free stack and qt6-qtquick3d;
the whole block adds about 57 MiB installed, dependencies included).
`qt6-qtsvg` is a hard dependency of quickshell itself and needs no
line in `packages.txt`.
