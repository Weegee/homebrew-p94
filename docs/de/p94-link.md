Englisch: [../p94-link.md](../p94-link.md)

# Dateien ins Home verlinken: `brew p94-link`

Formeln schreiben nie ins Home. Sie liefern eine Linkliste unter `share/p94-links/FORMULA.links`; `brew p94-link` legt
daraus Verknüpfungen an (Units, Skills, Autostart, Konfiguration) und entfernt veraltete.

## Links anlegen

1. Zeige zuerst, was passieren würde:

   ```bash
   brew p94-link --dry-run
   ```

2. Lege die Links an:

   ```bash
   brew p94-link
   ```

   Erwartet: eine Zeile je Link und zuletzt `✓ 2 Links angelegt, 0 Links entfernt, 0 Konflikte`.

Rufe den Befehl nach `brew install`, nach einem `brew upgrade` mit geänderter Linkliste und nach `brew uninstall` auf.

Mit `FORMULA` wirkt der Befehl nur auf diese Formel. `--remove` entfernt Links (ohne Namen: alle), `--list` zeigt die
verwalteten Links.

Der Befehl überschreibt nie eine Datei, die er nicht selbst angelegt hat: Bei einem Konflikt endet er mit Exit 1. Den
Zustand speichert er in `~/.local/state/p94-link/state.json`.

## Format der Linkliste

Jede Zeile hat die Form `TYPE SOURCE [TARGET] [OPTION]`, Kommentare beginnen mit `#`:

```text
format 1
unit    lib/systemd/user/p94-hello.service  enable
config  share/p94-hello/hello.conf          p94-hello/hello.conf
```

SOURCE liegt im Keg der Formel (`HOMEBREW_PREFIX/opt/FORMULA`). TARGET ist relativ zum Zielordner des Typs, ohne `..`.
Die Option `enable` schaltet eine Unit mit `systemctl --user enable` ein; Timer und Pfad-Units starten dabei sofort (`enable --now`).
Eine schon eingeschaltete, aber inaktive Timer- oder Pfad-Unit wird bei jedem Lauf gestartet, auch eine von Hand gestoppte.
Units, die wegfallen, werden als letzter Schritt gestoppt; eine Unit darf daher `brew p94-link` ausführen und sich dabei selbst entfernen.
Timer und Pfad-Units werden schon früher gestoppt, solange ihre Datei noch da ist. Bei einer Vorlage (`NAME@.service`)
werden die laufenden Instanzen gestoppt, und `reset-failed` räumt weg, was sonst als fehlgeschlagen stehen bliebe.

Wird eine Formel gewechselt oder deinstalliert, entfernt der Befehl auch Unit- und Enable-Links, die in ihrem Keg ins
Leere zeigen, etwa solche, die ein Einrichtungsbefehl des Werkzeugs angelegt hat.

| TYPE | Zielordner | TARGET |
|---|---|---|
| `unit` | `~/.config/systemd/user` | optional |
| `skill` | `~/.claude/skills` | optional |
| `autostart` | `~/.config/autostart` | optional |
| `fontconfig`, `fish-conf` | `~/.config/fontconfig/conf.d`, `~/.config/fish/conf.d` | optional |
| `applications` | `~/.local/share/applications` | optional |
| `config` | `~/.config` | Pflicht |
| `data` | `~/.local/share` | Pflicht |
