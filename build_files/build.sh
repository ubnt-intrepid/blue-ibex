#!/bin/bash

set -ouex pipefail

### Install packages

# Packages can be installed from any enabled yum repo on the image.
# RPMfusion repos are available by default in ublue main images
# List of rpmfusion packages can be found here:
# https://mirrors.rpmfusion.org/mirrorlist?path=free/fedora/updates/43/x86_64/repoview/index.html&protocol=https&redirect=1

# this installs a package from fedora repos
dnf5 install -y \
    pam-u2f \
    pamu2fcfg \
    yubikey-manager

### Sway desktop + Japanese input
#
# Based on the Fedora Sway Atomic package set (Fedora 45 branch):
# https://forge.fedoraproject.org/atomic-desktops/config/src/branch/f45/packages/sway-atomic.yaml
# The only intentional differences are:
#   - sddm + sddm-wayland-sway are replaced by greetd + tuigreet
#   - fcitx5/SKK and a CJK font are added

sway_packages=(
    # Sway session and Fedora's recommended configuration
    sway
    sway-config-fedora
    sway-systemd
    swaybg
    swayidle
    swaylock
    waybar
    foot
    rofi
    dunst
    xdg-user-dirs
    libnotify

    # Fedora Sway Atomic desktop integration
    NetworkManager-openconnect-gnome
    NetworkManager-openvpn-gnome
    Thunar
    blueman
    bolt
    fprintd-pam
    grim
    gvfs
    gvfs-smb
    imv
    kanshi
    lxqt-policykit
    mesa-dri-drivers
    mesa-vulkan-drivers
    network-manager-applet
    pam_oo7
    pavucontrol
    pinentry-gnome3
    playerctl
    plymouth-system-theme
    polkit
    pulseaudio-utils
    slurp
    system-config-printer
    thunar-archive-plugin
    tuned-ppd
    tuned-switcher
    wev
    wl-clipboard
    wlr-randr
    wlsunset
    xarchiver
    xdg-desktop-portal-gtk
    xdg-desktop-portal-wlr
    xorg-x11-server-Xwayland

    # Login manager (instead of sddm)
    greetd
    tuigreet

    # Japanese input
    # fcitx5-autostart is intentionally not used: its /etc/profile.d script
    # exports GTK_IM_MODULE, which is discouraged on Wayland. We ship our own
    # XDG autostart entry in system_files/etc/xdg/autostart/ instead.
    fcitx5
    fcitx5-skk
    fcitx5-configtool
    fcitx5-gtk
    fcitx5-qt
    google-noto-sans-cjk-fonts
)

dnf5 install -y "${sway_packages[@]}"

# Copy the contents of system_files/ of the git repo to /. This runs after the
# package installation so our files win over package defaults, e.g.
# /etc/greetd/config.toml (owned by greetd as %config(noreplace)).
cp -avf "/ctx/system_files"/. /

# Boot into the graphical session; greetd starts the Sway session.
systemctl enable greetd.service
systemctl set-default graphical.target

# Use a COPR Example:
#
# dnf5 -y copr enable ublue-os/staging
# dnf5 -y install package
# Disable COPRs so they don't end up enabled on the final image:
# dnf5 -y copr disable ublue-os/staging

#### Example for enabling a System Unit File
# systemctl enable podman.socket
