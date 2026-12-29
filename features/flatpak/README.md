# Flatpak

GUI applications come from Flathub rather than the image: the uBlue
base shipped flatpak, fedora-bootc does not, so this feature pins it
back in. Users add per-user remotes and installs; nothing is wired
system-side, and no default remote ships (add Flathub with
`flatpak remote-add --user --if-not-exists flathub`).
