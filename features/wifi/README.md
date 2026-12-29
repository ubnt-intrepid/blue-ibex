# Wi-Fi

fedora-bootc ships no wireless userspace at all — no NetworkManager wifi
plugin, no supplicant, no regulatory database. This feature pins them
back in. The host radio (Realtek RTL8852BE) is covered by the stock
rtw89_8852be driver and by realtek-firmware, which the base already
ships, so no driver package belongs here.

Connection state is host-side (NetworkManager profiles under
`/etc/NetworkManager/system-connections`, preserved by the three-way
merge); editing from the console is nmtui
([rescue-kit](../rescue-kit/README.md)).
