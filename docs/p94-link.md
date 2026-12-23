Deutsch: [docs/de/p94-link.md](de/p94-link.md)

# Link files into the home directory: `brew p94-link`

Formulae never write into the home directory. They ship a link list at `share/p94-links/FORMULA.links`, and
`brew p94-link` creates the links from it (units, skills, autostart, configuration) and removes stale ones.

## Create the links

1. Show what would happen first:

   ```bash
   brew p94-link --dry-run
   ```

2. Create the links:

   ```bash
   brew p94-link
   ```

   Expected: one line per link and, last, `✓ 2 links created, 0 links removed, 0 conflicts`.

Run the command after `brew install`, after a `brew upgrade` that changes a link list and after `brew uninstall`.

With `FORMULA` the command acts on that formula only. `--remove` removes links (without names: all), `--list` shows
the managed links.

The command never overwrites a file it did not create: on a conflict it exits with 1. It keeps its state in
`~/.local/state/p94-link/state.json`.

## Link list format

Each line has the form `TYPE SOURCE [TARGET] [OPTION]`; comments start with `#`:

```text
format 1
unit    lib/systemd/user/p94-hello.service  enable
config  share/p94-hello/hello.conf          p94-hello/hello.conf
```

SOURCE is inside the keg of the formula (`HOMEBREW_PREFIX/opt/FORMULA`). TARGET is relative to the target folder of
the type, without `..`. The `enable` option turns a unit on with `systemctl --user enable`; timers and paths also start at once (`enable --now`).
A timer or path unit that is already on but inactive is started again on every run, also one you stopped by hand.
Units that go away are stopped as the last step, so a unit may run `brew p94-link` and remove itself. Timers and paths
are stopped earlier, while their files still exist. For a template (`NAME@.service`) the running instances are stopped,
and `reset-failed` clears what would stay as failed.

When a formula is switched or uninstalled, the command also removes unit and enable links that lead nowhere in its keg,
such as those made by a setup command of the tool.

| TYPE | Target folder | TARGET |
|---|---|---|
| `unit` | `~/.config/systemd/user` | optional |
| `skill` | `~/.claude/skills` | optional |
| `autostart` | `~/.config/autostart` | optional |
| `fontconfig`, `fish-conf` | `~/.config/fontconfig/conf.d`, `~/.config/fish/conf.d` | optional |
| `applications` | `~/.local/share/applications` | optional |
| `config` | `~/.config` | required |
| `data` | `~/.local/share` | required |
