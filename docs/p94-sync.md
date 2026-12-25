Deutsch: [docs/de/p94-sync.md](de/p94-sync.md)

# Generate the SteamOS mirror formulae: `brew p94-sync`

The formulae `steamos-sysroot`, `steamos-tools` and `steamos-pyside` are generated: they download packages from the
SteamOS mirror and unpack them in the keg. Change the list under `steamos/`, never the formula. `brew p94-sync`
generates the formulae from the lists, checks them with `brew style` and `brew audit` and commits them in the project
directory of the tap. The formulae of the tools (`claude-tools` and others) are written by the CI of Weegee/p94 after
each release.

## Add a program from the SteamOS mirror

1. Clone the tap as the project directory. `brew p94-sync` commits there; the tap clone of Homebrew does not work for
   this, because `brew update` resets it. If it lives elsewhere, set `P94_TAP_PROJECT` (the old name
   `P94_TAP_PROJEKT` still works):

   ```bash
   git clone https://github.com/Weegee/homebrew-p94.git ~/Projects/Linux/homebrew-p94
   ```

2. Find the package name (`NAME`) in the package database of the image:

   ```bash
   bsdtar -tf /usr/lib/holo/pacmandb/sync/extra-3.9.db | grep '^NAME-'
   ```

3. Add an entry at the end of `steamos/steamos-tools.toml`. `test` is optional: a call that ends with exit 0 without
   root and without a display. Packages without a program, such as Python modules, get `root = true` instead of `bin`.

   ```toml
   [[package]]
   name = "NAME"
   bin = ["COMMAND"]
   test = ["COMMAND", "--version"]
   ```

4. Show the change, then generate the formula:

   ```bash
   brew p94-sync --dry-run
   brew p94-sync --steamos-only
   ```

5. Install it and check that the command is there:

   ```bash
   brew install weegee/p94/steamos-tools
   command -v COMMAND
   ```

You run `git push` yourself. A tap that comes from GitHub gets the new formulas only after that push. If git has no user
name or email, the commit carries the placeholder `brew p94-sync <p94-sync@homebrew.invalid>`; your git config stays
unchanged. The command exits with 1 on an error, for example when `brew style` or `brew audit`
report findings. If a library is missing in both the image and the list, the command stops and names it. If a SteamOS
update is running, finish it and restart.

If Homebrew cannot build the Ruby gems of `brew style` and `brew audit` (on SteamOS it finds no C compiler),
`brew p94-sync` warns once, commits the formulae unchecked and exits with 0. CI checks the mirror formulae after
`git push`.

## Result column

The table lists one row per source and formula. `RESULT` is one of `new`, `updated`, `current`, `would add` and
`would update` (with `--dry-run`), `skipped: ...` or `error: ...`.
