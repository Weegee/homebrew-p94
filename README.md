# homebrew-p94

English | [Deutsch](README.de.md)

homebrew-p94 is a Homebrew tap for SteamOS. It ships its own CLI tools (for example `claude-tools`) and a build
toolchain (gcc and clang with the SteamOS headers), so that Homebrew works as a package manager on the read-only system.
It targets SteamOS 3.9 with Homebrew in `/home/linuxbrew/.linuxbrew`. The code was written with the help of AI (Claude
by Anthropic).

## Install a tool

Homebrew must be installed. If it is not, [`p94-brew-bootstrap`](docs/homebrew-einrichten.md) sets it up.

1. Add the tap:

   ```bash
   brew tap weegee/p94
   ```

2. Install a tool, for example `claude-tools`:

   ```bash
   brew install weegee/p94/claude-tools
   ```

3. Check that it runs with `claude-brain --version`. Expect one line, `claude-brain MAJOR.MINOR.PATCH`.

Formulae never write to your home directory. Their caveats name the command `brew p94-link FORMULA`.

| Formula | Content |
|---|---|
| `claude-tools` | Commands for Claude Code: model choice, audits, research and knowledge sync |
| `gamemode-apps` | Steam shortcuts for apps in SteamOS Game Mode, per Steam account |
| `steamos-unattended-upgrades` | Automatic updates for SteamOS, Homebrew and Flatpak, with a status display |
| `steamos-sysroot` | C and kernel headers from the SteamOS packages, so that gcc and clang can build |
| `steamos-tools`, `steamos-pyside` | Programs and Python modules from the SteamOS package mirror |

## Commands

Every command shows an overview with `--help` and all details with `--help all`.

| Command | Purpose | Page |
|---|---|---|
| `brew p94-link` | Link files from formulae into your home directory | [docs/p94-link.md](docs/p94-link.md) |
| `brew p94-toolchain` | Set up and check gcc and clang for SteamOS | [docs/p94-toolchain.md](docs/p94-toolchain.md) |
| `brew p94-sync` | Generate the SteamOS mirror formulae from `steamos/` | [docs/p94-sync.md](docs/p94-sync.md) |
| `p94-brew-bootstrap` | Set up Homebrew with the tap and shell, or undo it | [docs/homebrew-einrichten.md](docs/homebrew-einrichten.md) |
| `p94-brew-migrate` | Move tools from `~/.local` to Homebrew | [docs/homebrew-einrichten.md](docs/homebrew-einrichten.md) |
| `p94-formula-try` | Check a project's formula template | [docs/development/formula-convention.md](docs/development/formula-convention.md) |

## Further reading

- [Changes per version](CHANGELOG.md)
- Bugs and requests: https://github.com/Weegee/p94/issues
- Licence: GPL-3.0-or-later, see [LICENSE](LICENSE)
