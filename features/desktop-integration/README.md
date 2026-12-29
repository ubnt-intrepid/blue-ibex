# Desktop integration

The compositor-independent glue a graphical session needs regardless of
which window manager runs it: the notification library (dunst, in sway,
is the renderer), polkit plus the LXQt authentication agent for GUI
privilege prompts, wl-clipboard, XDG user directories, Xwayland for
legacy X11 clients, the gvfs backends (with udisks2 riding along), and
the desktop portal backends — gtk for the compositor-agnostic
interfaces (file chooser, settings), wlr for screenshot and screencast
on wlroots compositors.

A second window manager outside the wlroots family would need its own
portal backend added here (and its own session stack; AGENTS.md records
the recipe). Package rationale lives as comments in `packages.txt`; no
system-side configuration ships — the packaged defaults are correct,
and per-user portal settings take effect through the usual desktop
mechanisms.
