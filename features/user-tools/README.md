# User tools

The per-user baseline: zsh (the login shell users opt into with
`chsh`), chezmoi for dotfile management, git (required by the chezmoi
workflow but neither in the base nor a dependency of the chezmoi RPM),
and podman-compose (podman itself ships in the base).

The repository contract — the one nix's boundaries section also leans
on — is that per-user choices live in the user's chezmoi-managed home,
not in the image: plugins, dotfiles, and convenience tools beyond this
baseline are day-2 concerns.
