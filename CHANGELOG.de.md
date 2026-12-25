# Änderungsprotokoll

[English](CHANGELOG.md) | Deutsch

## Unveröffentlicht

- `brew p94-sync` und `p94-formula-try` nehmen neben Datums-Tags auch Release-Tags `vMAJOR.MINOR.PATCH` an und halten sie für neuer als jedes Datum.

## 20261225.01 (2026-12-25)

- Ein erster Lauf von `p94-brew-bootstrap` bricht in Schritt 6 nicht mehr mit `No such file or directory: 'brew'` ab: Die gestarteten Befehle finden Homebrew schon vor einer neuen Shell.
- `p94-brew-bootstrap` aktualisiert `steamos-sysroot`, wenn der Tap eine neuere Version hat, mit dem vorübergehenden Link `bin/clang`, den das Upgrade braucht.
- `brew p94-sync` committet auch auf einem Gerät ohne git-Namen oder -E-Mail, mit einem Platzhalter als Autor und einer Warnung; deine git-Konfiguration bleibt unverändert.
- Ein zweites `brew p94-sync` vor dem `git push` schlägt nicht mehr fehl.
- Passen die Header nicht zum System, nennt `brew p94-toolchain` als Abhilfe `bin/p94-brew-bootstrap --tap-from-project`.

## 20261223.01 (2026-12-23)

- `brew p94-link` endet nicht mehr mit einem Fehler, wenn eine Vorlagen-Unit (`NAME@.service`) wegfällt: Es stoppt die laufenden Instanzen.
- Entfernte Timer und Pfad-Units werden gestoppt, solange ihre Datei noch da ist, und bleiben nicht mehr als „not-found failed“ stehen.
- Wird eine Formel gewechselt oder deinstalliert, entfernt `brew p94-link` auch ihre Unit- und Enable-Links, die ins Leere zeigen.
- `brew p94-sync` aktualisiert die Formeln wieder, wenn Homebrew die Gems von `brew style` nicht bauen kann: Es meldet das fehlende Prüfwerkzeug statt `error: style or audit reports findings`. Homebrew hatte die Meldung geändert, auf die das Werkzeug wartet. Die Warnung nennt den Befehl, der zeigt, warum die Gems nicht bauen.
- `p94-formula-try` baut die Gems von `brew style` und `brew audit` wieder mit dem Compiler aus dem Homebrew-Prefix, wenn Homebrew keinen findet; seit der geänderten Meldung galt das als fehlgeschlagene Prüfung.

## 20261222.02 (2026-12-22)

- `brew p94-link` startet eine `.timer`- oder `.path`-Unit mit der Option `enable`, die schon eingeschaltet, aber inaktiv ist, auch eine von Hand gestoppte. Lässt sich eine Unit nicht starten, nennt eine Warnung sie, und der Exit-Code ist 1.

## 20261222.01 (2026-12-22)

- `brew p94-link` stoppt die Unit nicht mehr, in der es selbst läuft: Erst werden Links und Zustand geschrieben, wegfallende Units stoppen zuletzt und ohne Warten. Vorher wurde ein Dienst, der sich aus einer Link-Liste entfernte, mitten im Lauf beendet und ließ die Links halb getauscht zurück.
- Eine verlinkte `.timer`- oder `.path`-Unit mit der Option `enable` startet jetzt sofort (`enable --now`), statt auf den nächsten Start des Benutzer-Managers zu warten.

## 20261209.01 (2026-12-09)

- `brew p94-sync` scheitert auf SteamOS nicht mehr, wenn `brew style` seine Gems ohne C-Compiler nicht bauen kann: Es warnt einmal, committet die Formeln ungeprüft und endet mit 0. Die CI prüft jetzt die Spiegel-Formeln.
- `p94-formula-try` bricht auf SteamOS nicht mehr bei `brew style` oder `brew audit` ab, wenn Homebrew das json-Gem ohne C-Compiler nicht bauen kann: `brew` setzt `PATH` auf `/usr/bin:/bin:…` zurück, und dort gibt es auf SteamOS kein `gcc`. Das Skript baut die Gems einmal mit `$HOMEBREW_PREFIX/bin` im `PATH` und wiederholt den Schritt; scheitert das, nennt es die Ausgabe und den nächsten Schritt.

## 20261202.02 (2026-12-02)

- Alle Meldungen, Hilfetexte und der deutsche Katalog: Die Befehle und Skripte sprechen Deutsch, wenn die Sprache Deutsch ist; Englisch bleibt die Vorgabe. Befehle und Optionen sind in jeder Sprache englisch.
- Die Dokumentation ist englisch; die deutschen Fassungen sind `README.de.md`, `CHANGELOG.de.md` und `docs/de/`.
- `p94-brew-bootstrap` und `p94-brew-migrate` geben Aufruf und Fehler über denselben Katalog aus.

## 20261124.01 (2026-11-24)

- Alle Befehle zeigen mit `--help all` zusätzlich Einzelheiten; `-h` und `--help` bleiben kurz.
- Die Dokumentation liegt nach Lesern getrennt: README als Überblick, je Befehl eine Seite unter `docs/`, die
  Formel-Konvention unter `docs/development/`.

## 20261121.01 (2026-11-21)

- **Inkompatibel:** `p94-brew-bootstrap` bindet den Tap `weegee/p94` von GitHub ein
  (`https://github.com/Weegee/homebrew-p94.git`) und stellt einen Tap aus dem Projektordner auf GitHub um. Wenn du den
  Tap aus dem Projektordner willst, rufe ihn mit `--tap-from-project` auf.
  Vorher nahm er den Projektordner, auf dem das Skript liegt, und stellte einen Tap von GitHub auf diesen Ordner um.
  Zeigt `origin` des Tap-Klons auf eine andere Quelle, nennt `--dry-run` das und stellt der Lauf auf GitHub um.

## 20261115.01 (2026-11-15)

Erster öffentlicher Stand: Der Tap `weegee/p94` liegt jetzt auf GitHub (`brew tap weegee/p94`).

- **Inkompatibel:** Die Formeln `claude-tools`, `gamemode-apps` und `steamos-unattended-upgrades` laden bereinigte
  Quell-Tarballs aus den Releases von Weegee/p94 statt Git-Tags privater Repositories. Wer sie schon installiert hat,
  aktualisiert mit `brew update && brew upgrade`; vorher brauchte der Abruf einen Zugang zu den privaten Repositories.
- **Inkompatibel:** `brew p94-sync` holt keine Quellprojekte mehr. `p94-sync.toml` enthält keine `[[source]]` mehr, weil
  die CI von Weegee/p94 die Formeln der Werkzeuge nach jedem Release in den Tap schreibt. Der Befehl erzeugt weiter die
  SteamOS-Spiegelformeln. Ein `[[source]]` ohne `url` ist jetzt ein Fehler; vorher galt die Git-Adresse eines privaten
  Repositories mit dem Namen der Quelle als Vorgabe.
- `brew p94-sync` committet im Projektordner, auch wenn `origin` des Taps eine Adresse und kein lokaler Pfad ist (vorher
  ein Fehler). Der Ordner kommt aus der Umgebungsvariable `P94_TAP_PROJEKT` (inzwischen `P94_TAP_PROJECT`; der alte Name gilt weiter), sonst aus
  `~/Projects/Linux/homebrew-p94`, sofern das ein Git-Repository ist. Fehlt beides, nennt die Fehlermeldung die
  Abhilfe. Das Veröffentlichen mit `git push` bleibt Handarbeit.
- `p94-brew-migrate`: Die Prüfung der gh-Anmeldung ruft `gh auth status` statt `git ls-remote` auf ein privates
  Repository auf. Sie prüft damit weiter, dass das gh von Homebrew angemeldet ist, braucht aber kein privates Repository.
- README neu für den öffentlichen Tap geschrieben; die Formel-Konvention steht jetzt in `docs/formula-convention.md`.
  Der interne Abnahmebericht `docs/abnahme.md` entfällt.
- Neu: `.github/workflows/test.yml` baut `claude-tools` aus dem Quelltext und führt `brew test` aus (bei Push auf
  `main`, Pull Requests und von Hand).
- Kommentare und Texte nennen keinen bestimmten Rechner mehr, sondern SteamOS; die Beispiel-Repositories der Tests liegen
  unter `example/`.

## 20261104.04 (2026-11-04)

- `brew p94-link`: Aktivierungslinks in `~/.config/systemd/user/*.wants` zeigen jetzt auf den Unit-Link statt auf den
  versionierten Keg. Vorher waren sie nach einem Upgrade mit `brew cleanup` tot, und `systemctl --user is-enabled`
  meldete trotzdem `enabled`. Jeder Aufruf repariert solche Links, für jede verlinkte Unit, auch ohne `enable` in der
  Linkliste.
- Brewfile: gh, neovim, chezmoi, diff-so-fancy, steamos-tools, steamos-pyside und der Cask claude-code@latest gehören
  dazu, claude-tools und steamos-unattended-upgrades, sobald ihre Formeln im Tap stehen. `brew bundle cleanup` würde
  sie so nicht mehr entfernen.
- Tests: Die Wegwerf-Repositories starten kein `git maintenance` mehr im Hintergrund; es schrieb gelegentlich noch in
  `.git`, während der Test den Ordner löschte.

## 20261104.03 (2026-11-04)

- `p94-brew-migrate`: graft landet jetzt im Homebrew-Prefix, auch wenn `~/.npmrc` `prefix=~/.local` setzt. npm läuft mit
  dem node von Homebrew und mit `CXX=c++`, weil Homebrews `make` sonst `g++-11` sucht; graft baut damit nativ statt mit
  `--ignore-scripts`.
- `p94-brew-migrate`: Eine `~/.npmrc`, die nur `prefix=~/.local` enthält, wandert mit dem alten node in die Sicherung.
  Enthält sie mehr, bleibt sie, und eine Warnung nennt die Zeile.
- `p94-brew-migrate`: `~/.claude/settings.json` wird nur angewendet, wenn die graft-Hooks fehlen. Die Hooks hängen nicht
  vom Ort von node ab; lokale Änderungen an der Datei bleiben so erhalten, und ohne Terminal bricht der Lauf nicht mehr an
  der Rückfrage von chezmoi ab.

## 20261104.02 (2026-11-04)

- Paketlisten unter `steamos/` kennen den Schlüssel `root = true`: Pakete ohne Befehle, etwa Python-Module, landen ganz in `libexec/root`.
- Neue Spiegel-Formel steamos-pyside: PySide6 und Shiboken6 aus dem SteamOS-Spiegel für /usr/bin/python3.

## 20261104.01 (2026-11-04)

- Gerüst: Makefile mit `check-basic`, `check`, `check-formulae`; gemeinsame Bibliothek `lib/p94brew`.
- Neuer Befehl bin/p94-brew-bootstrap: installiert Homebrew nach /home/linuxbrew/.linuxbrew und bindet den Tap weegee/p94 ein.
- Shell-Einbindung für bash und fish über chezmoi; Homebrew in environment.d hinten für Units, Plasma und Game Mode.
- Neuer Befehl brew p94-link: verlinkt Units, Skills, Autostart, fontconfig und mehr aus Formeln ins Home.
- Neuer Befehl brew p94-sync: holt Formelvorlagen aus den neuesten Tags der Quellprojekte, prüft und committet sie.
- Spiegel-Formeln steamos-sysroot und steamos-tools, erzeugt aus der SteamOS-Paketdatenbank; Liste erweiterbar.
- Neuer Befehl brew p94-toolchain: macht Homebrews gcc und clang mit den SteamOS-Headern nutzbar und prüft sie nach Updates.
- Brewfile mit base-devel, python@3.14, node@24, rust, llvm und den Prüf- und Laufzeitwerkzeugen der p94-Projekte.
- Der Bootstrap richtet auch Toolchain, Brewfile und die Prüfwerkzeuge von Homebrew ein (neun Schritte).
- Formel-Konvention im README: Vorlage, Quelle, Python, Vervollständigungen, Snippets, Linkliste, Tests.
- Neuer Befehl bin/p94-formula-try: prüft eine Formelvorlage aus einem Quellprojekt in einem Wegwerf-Tap.
- brew p94-link: Das Entfernen der Links einer deinstallierten Formel scheitert nicht mehr an einer Unit, die nicht geladen ist.
- Neuer Befehl bin/p94-brew-migrate: stellt gh, Node.js mit graft, Neovim, diff-so-fancy, chezmoi und die SteamOS-Werkzeuge auf Homebrew um, mit Sicherung und Rückweg.
- Hilfetexte aller Befehle brechen an der Terminalbreite um (`COLUMNS`); `brew p94-toolchain` zeigt als Aufruf `[AKTION] [OPTIONEN]`.
- Neues Prüfskript tests/hig/check-cli.sh: prüft die Ausgabe aller Befehle gegen die Testrezepte von p94-hig (80 Prüfungen).
- Abnahmebericht docs/abnahme.md: Befund je Abnahmekriterium mit Kennzeichnung belegt, abgeleitet oder nicht geprüft.
