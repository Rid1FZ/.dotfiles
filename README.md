# .dotfiles

Personal configuration for a keyboard-driven Linux desktop. It covers the shell, terminal, tmux, Neovim,
Neovide, Zed, Git and a long tail of CLI tools, all themed with
[Catppuccin](https://github.com/catppuccin/catppuccin) Mocha. It also ships a small,
dependency-free Python bootstrapper (`setup.py`) and a set of Fedora setup guides.

---

## Requirements

**Installer:** Python **3.12 or newer** (it uses `Path.walk()` and `match`) and `git`.
There are no third-party Python dependencies.

**Runtime tools** referenced by the configs. Most degrade gracefully when missing (the
matching alias, keybinding or integration simply stops working), but note that the `rm`
function needs `trash-put` from `trash-cli`.

| Area | Tools |
|---|---|
| Shell | `zsh` (with `zsh-autosuggestions`, `zsh-syntax-highlighting`), `bash`, `direnv` |
| Terminal | `alacritty`, `tmux`, `xdg-utils` |
| Editors | `neovim` ≥ 0.12 (optionally via [`bob`](https://github.com/MordechaiHadad/bob)), `neovide`, `zed` |
| Git | `git`, `git-delta`, `gh`, `lazygit` |
| CLI utilities | `fzf`, `fd`, `ripgrep`, `bat`, `eza`, `gdu`, `ov`, `colordiff`, `trash-cli`, `tree`, `jq`, `file`, `exiftool`, `htop`, `fastfetch` |
| Viewers | `zathura`, `feh` |
| Fonts | JetBrainsMono Nerd Font, Ubuntu Nerd Font, Symbols Nerd Font, Li Ador Noirrit (Bengali), Noto Color Emoji |

LSP servers and formatters can be installed with the bundled Mason plugin (`:Mason`) or
from your package manager. Neovim prepends `$XDG_DATA_HOME/nvim/mason/bin` to its own `PATH`.

## Installation

```sh
# 1. Clone to the default location
git clone https://github.com/Rid1FZ/.dotfiles.git ~/Projects/dotfiles
cd ~/Projects/dotfiles

# 2. Preview every change without touching anything
./setup.py --dry-run --verbose

# 3. Apply
./setup.py --verbose

# 4. Open a new shell (or log out and back in so the session environment reloads)
```

### Customising the installer (`SPECS`)

`SPECS` at the top of `setup.py` is validated against typed schemas before anything runs,
so a typo produces a readable error listing every violation instead of a half-applied
install. Each entry in `SETUP` has exactly one action key:

```python
{"COPY": {"SRC_GLOBS": [...], "SRC_ROOT": "home", "IGNORE_GLOBS": [...], "IF_EXISTS": "backup"}}
{"LINK": {"SRC_GLOBS": [...], "SRC_ROOT": "home", "IGNORE_GLOBS": [...], "RECURSIVE": False, "IF_EXISTS": "backup"}}
{"CMD":  "some shell command"}
```

- `SRC_GLOBS` / `IGNORE_GLOBS` are evaluated relative to `SRC_ROOT` inside the dotfiles directory.
- `RECURSIVE: True` links individual files instead of whole directories, which is useful
  when you want to share a directory such as `~/.config/foo` with files the repo does not own.
- `DOTFILES_REMOTE` is part of the schema but is not currently used by any step.

## Tools

| Tool | Notes |
|---|---|
| **Git** | `delta` as pager with a Catppuccin theme, default branch `master`, `push.autoSetupRemote`, credentials via `gh auth git-credential`, and an `nccommit` alias for an empty-message commit. |
| **lazygit** | Rounded borders, Nerd Font v3 icons, Catppuccin colours, `nvim` as editor, auto-fetch, startup popups disabled. |
| **bat** | Catppuccin Mocha and Macchiato themes included; `style=changes,numbers`, paging off. |
| **fzf** | Options file with Catppuccin colours, cycling, and `Tab`/`Shift-Tab` to toggle selection. |
| **ripgrep** | Hidden files on (except `.git`), smart-case, long lines truncated, coloured output. |
| **ov** | Pager used as `PAGER` and, through bat, as `MANPAGER`; vi-like keys, markdown view mode by default. |
| **gdu** | Behind the `du` alias; ignores `/proc`, `/dev`, `/sys`, `/run`. |
| **htop** | Stored config. htop rewrites `htoprc` itself, so it can show as modified in `git status`. |
| **fastfetch** | Trimmed module list. |
| **zathura** | Vi-style scrolling, recolour on, `Tab` toggles the index, Catppuccin theme. |
| **IPython** | Catppuccin Mocha colours, no banner, `nvim` as editor, column completions. The directory's own `.gitignore` tracks only the config and theme, since IPython keeps history and caches there too. |
| **fontconfig** | Ubuntu Nerd Font for sans/serif, JetBrainsMono Nerd Font for monospace, with Bengali and emoji fallbacks. |
| **Neovim** | Full fledge `Neovim` config for `C`, `C++`, `Rust`, `Python` development and note taking with `Typst` |
| **Neovide** | Setup for `Neovim` GUI frontend `Neovide |`
| **Zed** | Vim mode with `jk`/`jj`, Catppuccin Mocha (dark) and Frappé (light), format on save, AI and telemetry disabled, `ty` + `ruff` for Python, plus a Neovim-like `space`-leader keymap. |

## Guides

Long-form notes live in [`guides/`](guides/). They target a modest laptop (Intel Core 3
100U, 8 GB RAM, NVMe) and were revalidated against Fedora 45, GNOME 51 and Plasma 6.8
in November 2026. Sections are tagged **[GNOME]** or **[KDE]** where they differ.

*Note*: Even though these guides are generated using LLM, I tested these on my machine
and kept them for future references.

| Guide | Covers |
|---|---|
| [`fedora-setup.md`](guides/fedora-setup.md) | Fedora 45 changes, `auto-cpufreq`/`thermald`, zram and sysctl, OOM handling, `ananicy-cpp`, sudo, zsh, session variables, locale, fonts, display managers, indexers, package removal, PipeWire, SSH, Podman 6, Android udev, ptrace for debuggers, plus a 23-item checklist. |
| [`fedora-memory-optimization.md`](guides/fedora-memory-optimization.md) | Measuring first, shell extensions and widgets, PackageKit, ABRT, SSSD, geoclue, VM guest tools, services to disable, recovering a bloated shell, `vm.drop_caches`, and a safe-vs-risky summary. |
| [`rclone-gdrive.md`](guides/rclone-gdrive.md) | Mounting Google Drive with rclone as a persistent FUSE mount and as a WebDAV server, using your own OAuth client ID, `tmpfiles.d`, systemd user services, Dolphin/Nautilus integration, SELinux and troubleshooting. |

## Troubleshooting

- **Icons render as boxes.** Install the Nerd Fonts (see the Requirements section) and run
  `fc-cache -f`. Verify with `fc-match monospace`.
- **`rm` does not delete, it moves to the trash.** That is the `rm` function in
  `profile.d/functions.sh`. Use `command rm`, or empty the trash.
- **tmux has no default bindings.** This is deliberate (`unbind-key -a`). Add what you
  need to `tmux/configs/keybindings.tmux`.
- **Variables missing in GUI apps.** Log out and back in; `environment.d` is only read at
  session start. Check with `systemctl --user show-environment`.
- **`setup.py` says it is resuming.** A previous run failed. Fix the reported problem and
  re-run, or pass `-1` to start over.
- **`:checkhealth utils` warns about missing formatters or parsers.** Install them with
  `:Mason` or your package manager, and install Tree-sitter parsers through
  `tree-sitter-manager` (`auto_install` is off).
- **Neovim errors on startup about `vim._core.ui2` or `vim.pack`.** You are on a Neovim
  older than 0.12.
- **Neovide shows no blur behind floating windows.** Check that the
  `neovide_floating_blur_amount_x/y` variables are set for your Neovide version, and that
  `BACKDROP_BLEND` in `utils/floattui/init.lua` is above 0.

## Credits and license

- Colours from [Catppuccin](https://github.com/catppuccin). The bundled bat themes are
  Catppuccin's.
- `tmux/plugins/tmux-yank` and `tmux/plugins/tmux-navigator` are vendored from their
  upstream projects; consult those projects for their licenses.
- Neovim plugins are installed from the repositories listed in
  [`nvim-pack-lock.json`](home/.config/nvim/nvim-pack-lock.json) and are not part of this
  repository.
- `setup.py` is released under the [WTFPL](http://www.wtfpl.net/), as stated in its header.
  The repository has no separate license file, so treat the rest as "use it as inspiration,
  and check anything you copy".
