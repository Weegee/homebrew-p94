# Changelog

English | [Deutsch](CHANGELOG.de.md)

## Unreleased

- `brew p94-sync` and `p94-formula-try` accept release tags `vMAJOR.MINOR.PATCH` besides date tags, and take them as newer than any date.

## 20261225.01 (2026-12-25)

- A first run of `p94-brew-bootstrap` no longer stops in step 6 with `No such file or directory: 'brew'`: the commands it starts find Homebrew before a new shell does.
- `p94-brew-bootstrap` upgrades `steamos-sysroot` when the tap has a newer version, with the temporary `bin/clang` link that the upgrade needs.
- `brew p94-sync` commits on a device without a git user name or email, with a placeholder author and a warning; your git config stays unchanged.
- A second `brew p94-sync` before `git push` no longer fails.
- When the headers do not match the system, `brew p94-toolchain` names `bin/p94-brew-bootstrap --tap-from-project` as the fix.

## 20261223.01 (2026-12-23)

- `brew p94-link` no longer ends with an error when a template unit (`NAME@.service`) goes away: it stops the running instances.
- Removed timers and paths are stopped while their files still exist, so they no longer stay as "not-found failed".
- When a formula is switched or uninstalled, `brew p94-link` also removes its unit and enable links that lead nowhere.
- `brew p94-sync` updates the formulae again when Homebrew cannot build the gems of `brew style`: it reports the missing check tool instead of `error: style or audit reports findings`. Homebrew had changed the message the tool waits for. The warning names the command that shows why the gems do not build.
- `p94-formula-try` builds the gems of `brew style` and `brew audit` with the compiler from the Homebrew prefix again when Homebrew finds none; since the changed message it reported this as a failed check.

## 20261222.02 (2026-12-22)

- `brew p94-link` starts a `.timer` or `.path` unit with the `enable` option that is already on but inactive, also one you stopped by hand. A unit that cannot be started is named in a warning and the exit code is 1.

## 20261222.01 (2026-12-22)

- `brew p94-link` no longer stops the unit it runs in: links and state are written first, and units that go away are stopped last, without waiting. Before, a service that removed itself from a link list was killed in the middle of the run and left the links half swapped.
- A linked `.timer` or `.path` unit with the `enable` option now starts at once (`enable --now`) instead of waiting for the next start of the user manager.

## 20261209.01 (2026-12-09)

- `brew p94-sync` on SteamOS no longer fails when `brew style` cannot build its gems for lack of a C compiler: it warns once, commits the formulae unchecked and exits with 0. CI now checks the mirror formulae.
- `p94-formula-try` no longer stops at `brew style` or `brew audit` on SteamOS when Homebrew cannot build the json gem for lack of a C compiler: `brew` resets `PATH` to `/usr/bin:/bin:…`, where SteamOS has no `gcc`. The script builds the gems once with `$HOMEBREW_PREFIX/bin` on `PATH` and repeats the step; if that fails it names the output and the next step.

## 20261202.02 (2026-12-02)

- All messages, help texts and the German catalog: the commands and scripts speak German when the language is German; English stays the default. Commands and options are English in every language.
- The documentation is English; the German versions are `README.de.md`, `CHANGELOG.de.md` and `docs/de/`.
- `p94-brew-bootstrap` and `p94-brew-migrate` print their usage and errors through the same catalog.

## 20261124.01 (2026-11-24)

- All commands show extra details with `--help all`; `-h` and `--help` stay short.
- The documentation is split by reader: the README is the overview, each command has a page under `docs/`, and the
  formula convention lives under `docs/development/`.

## 20261121.01 (2026-11-21)

- **Incompatible:** `p94-brew-bootstrap` adds the tap `weegee/p94` from GitHub (`https://github.com/Weegee/homebrew-p94.git`)
  and switches a tap from the project folder to GitHub. To use the tap from the project folder, pass
  `--tap-from-project`. Before, it used the project folder that holds the script and switched a GitHub tap to that
  folder. If `origin` of the tap clone points to another source, `--dry-run` says so and the run switches it to GitHub.

## 20261115.01 (2026-11-15)

First public version: the tap `weegee/p94` is now on GitHub (`brew tap weegee/p94`).

- **Incompatible:** The formulae `claude-tools`, `gamemode-apps` and `steamos-unattended-upgrades` download sanitized
  source tarballs from the releases of Weegee/p94 instead of Git tags of private repositories. If you installed them
  already, update with `brew update && brew upgrade`; the old download needed access to the private repositories.
- **Incompatible:** `brew p94-sync` no longer fetches source projects. `p94-sync.toml` has no `[[source]]` any more,
  because the CI of Weegee/p94 writes the tool formulae into the tap after each release. The command still generates the
  SteamOS mirror formulae. A `[[source]]` without `url` is now an error; before, the Git address of a private
  repository named after the source was the default.
- `brew p94-sync` commits in the project folder even when `origin` of the tap is an address and not a local path
  (before, that was an error). The folder comes from the environment variable `P94_TAP_PROJECT` (the old name
  `P94_TAP_PROJEKT` is still read), else from `~/Projects/Linux/homebrew-p94` if that is a Git repository. If both are
  missing, the error message names the fix. Publishing with `git push` stays manual.
- `p94-brew-migrate`: The gh login check runs `gh auth status` instead of `git ls-remote` on a private repository. It
  still checks that the gh of Homebrew is logged in, but needs no private repository.
- The README is rewritten for the public tap; the formula convention moved to `docs/formula-convention.md`. The internal
  acceptance report `docs/abnahme.md` is gone.
- New: `.github/workflows/test.yml` builds `claude-tools` from source and runs `brew test` (on push to `main`, pull
  requests and by hand).
- Comments and texts name SteamOS instead of a specific machine; the example repositories of the tests live under
  `example/`.

## 20261104.04 (2026-11-04)

- `brew p94-link`: Enable links in `~/.config/systemd/user/*.wants` now point to the unit link instead of the versioned
  keg. Before, they were dead after an upgrade with `brew cleanup`, and `systemctl --user is-enabled` still reported
  `enabled`. Every run repairs such links for each linked unit, even without `enable` in the link list.
- Brewfile: gh, neovim, chezmoi, diff-so-fancy, steamos-tools, steamos-pyside and the cask claude-code@latest are
  included, and so are claude-tools and steamos-unattended-upgrades once their formulae are in the tap. `brew bundle
  cleanup` no longer removes them.
- Tests: The throwaway repositories no longer start `git maintenance` in the background; it sometimes still wrote to
  `.git` while the test deleted the folder.

## 20261104.03 (2026-11-04)

- `p94-brew-migrate`: graft now lands in the Homebrew prefix, even when `~/.npmrc` sets `prefix=~/.local`. npm runs with
  the node of Homebrew and with `CXX=c++`, because the `make` of Homebrew would look for `g++-11` otherwise; graft builds
  natively instead of with `--ignore-scripts`.
- `p94-brew-migrate`: A `~/.npmrc` that holds only `prefix=~/.local` moves into the backup with the old node. If it holds
  more, it stays, and a warning names the line.
- `p94-brew-migrate`: `~/.claude/settings.json` is applied only when the graft hooks are missing. The hooks do not depend
  on where node lives; local changes to the file survive, and without a terminal the run no longer stops at the chezmoi
  prompt.

## 20261104.02 (2026-11-04)

- Package lists under `steamos/` know the key `root = true`: packages without commands, such as Python modules, go
  entirely into `libexec/root`.
- New mirror formula steamos-pyside: PySide6 and Shiboken6 from the SteamOS mirror for /usr/bin/python3.

## 20261104.01 (2026-11-04)

- Scaffold: Makefile with `check-basic`, `check`, `check-formulae`; shared library `lib/p94brew`.
- New command bin/p94-brew-bootstrap: installs Homebrew to /home/linuxbrew/.linuxbrew and adds the tap weegee/p94.
- Shell setup for bash and fish through chezmoi; Homebrew goes last in environment.d for units, Plasma and Game Mode.
- New command brew p94-link: links units, skills, autostart, fontconfig and more from formulae into your home directory.
- New command brew p94-sync: fetches formula templates from the latest tags of the source projects, checks and commits them.
- Mirror formulae steamos-sysroot and steamos-tools, generated from the SteamOS package database; the list is extendable.
- New command brew p94-toolchain: makes the gcc and clang of Homebrew usable with the SteamOS headers and checks them
  after updates.
- Brewfile with base-devel, python@3.14, node@24, rust, llvm and the check and runtime tools of the p94 projects.
- The bootstrap also sets up the toolchain, the Brewfile and the check tools of Homebrew (nine steps).
- Formula convention in the README: template, source, Python, completions, snippets, link list, tests.
- New command bin/p94-formula-try: checks a formula template from a source project in a throwaway tap.
- brew p94-link: Removing the links of an uninstalled formula no longer fails on a unit that is not loaded.
- New command bin/p94-brew-migrate: moves gh, Node.js with graft, Neovim, diff-so-fancy, chezmoi and the SteamOS tools
  to Homebrew, with a backup and a way back.
- The help texts of all commands wrap at the terminal width (`COLUMNS`); `brew p94-toolchain` shows `[ACTION] [OPTIONS]`
  as its usage.
- New check script tests/hig/check-cli.sh: checks the output of all commands against the test recipes of p94-hig (80
  checks).
- Acceptance report docs/abnahme.md: finding per acceptance criterion marked as proven, derived or not checked.
