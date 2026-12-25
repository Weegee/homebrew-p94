# Set up and remove Homebrew

Deutsch: [docs/de/homebrew-einrichten.md](de/homebrew-einrichten.md)

## Set up: `p94-brew-bootstrap`

The script installs Homebrew into `/home/linuxbrew/.linuxbrew`, adds the tap and the shell integration, and sets up
the toolchain and the Brewfile. Requirements: SteamOS 3.9, a normal user (not root), `git`, `curl`, `bsdtar` and
`/usr/bin/python3` from the system image. It needs `sudo` once, to create `/home/linuxbrew`. With
`--tap-from-project` it adds the tap from the project folder, for example to test your own changes, or when the
formulas on GitHub are older than the system.

1. Clone the project and change into it:

   ```bash
   git clone https://github.com/Weegee/homebrew-p94.git ~/Projects/Linux/homebrew-p94
   cd ~/Projects/Linux/homebrew-p94
   ```

2. Check first what would happen with `bin/p94-brew-bootstrap --dry-run`.
3. Run it; the first run takes ten to twenty minutes (estimate, mostly the Brewfile):

   ```bash
   bin/p94-brew-bootstrap
   ```

4. Check the result:

   ```bash
   /home/linuxbrew/.linuxbrew/bin/brew --version
   ```

   Expected: one line `Homebrew 7.…`. A second run changes nothing and ends with
   `✓ Finished: 0 steps changed, 7 already done.`

The shell integration creates three files (`~/.config/bash/homebrew.bash`, `~/.config/fish/conf.d/homebrew.fish`,
`~/.config/environment.d/60-homebrew.conf`); Homebrew goes at the **end** of `PATH`, so system commands keep priority.
Then open a new shell with `exec bash -l`.

The messages follow your language (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`); English and German exist.

## Move tools from `~/.local` to Homebrew: `p94-brew-migrate`

It moves manually installed tools to Homebrew (gh, Node.js, Neovim, diff-so-fancy, chezmoi, ethtool, turbostat,
vainfo) and needs a chezmoi source. Old files go to `~/.local/state/homebrew-umstieg/`; `--rollback` restores them.
Show the preview with `bin/p94-brew-migrate --dry-run`.

## Remove Homebrew

Check first what would be removed with `bin/p94-brew-bootstrap --uninstall --dry-run`.

> **Warning:** `--uninstall` removes Homebrew with all formulas and deletes `/home/linuxbrew`, including data under
> `/home/linuxbrew/.linuxbrew/var`. Back it up first.

Then remove it (it asks once, `-y` skips the question). The project folder stays. The real run is not tested.

```bash
bin/p94-brew-bootstrap --uninstall
```
