# Graphics drivers

The Mesa stack: `mesa-dri-drivers` (OpenGL) and `mesa-vulkan-drivers`
(Vulkan) for this host's AMD graphics. The kernel-side driver
(amdgpu) and its firmware ship in the fedora-bootc base already; the
initramfs deliberately carries none of this — plymouth renders on
simpledrm and native KMS takes over in the real root (see
[boot](../boot/README.md)).
