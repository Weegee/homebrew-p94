import sys
from pathlib import Path
p = Path("lib/p94brew/steamos.py")
t = p.read_text()
pairs = [
("from .cli import CliError\nfrom .pacmandb", "from .cli import CliError\nfrom .i18n import _\nfrom .pacmandb"),
("return Fehler(f", "return CliError(f"),
('_list_error(path, f"unlesbar: {exc}")', '_list_error(path, _("unreadable: %s") % exc)'),
('''_list_error(path, f"unbekannter Schlüssel '{key}'")''', '''_list_error(path, _("unknown key '%s'") % key)'''),
('''_list_error(path, "Schlüssel 'formula' fehlt oder passt nicht zu [a-z0-9-]+")''',
 '''_list_error(path, _("key 'formula' is missing or does not match [a-z0-9-]+"))'''),
('''        raise _list_error(
            path, "Schlüssel 'desc' fehlt, ist 80 Zeichen oder länger oder endet mit einem Punkt"
        )''', '''        raise _list_error(
            path,
            _("key 'desc' is missing, 80 characters or longer, or ends with a period"),
        )'''),
('''_list_error(path, "Schlüssel 'gcc_links' muss true oder false sein")''',
 '''_list_error(path, _("key 'gcc_links' must be true or false"))'''),
('''_list_error(path, "[[package]] ohne 'name'")''', '''_list_error(path, _("[[package]] without 'name'"))'''),
('''                raise _list_error(path, f"unbekannter Schlüssel '{key}' in [[package]] {name}")''',
 '''                raise _list_error(
                    path,
                    _("unknown key '%(key)s' in [[package]] %(name)s") % {"key": key, "name": name},
                )'''),
('''            raise _list_error(path, f"'headers' in [[package]] {name} muss true oder false sein")''',
 '''            raise _list_error(
                path,
                _("'%(key)s' in [[package]] %(name)s must be true or false")
                % {"key": "headers", "name": name},
            )'''),
('''            raise _list_error(path, f"'root' in [[package]] {name} muss true oder false sein")''',
 '''            raise _list_error(
                path,
                _("'%(key)s' in [[package]] %(name)s must be true or false")
                % {"key": "root", "name": name},
            )'''),
('''                raise _list_error(
                    path, f"'{key}' in [[package]] {name} muss eine Liste von Texten sein"
                )''', '''                raise _list_error(
                    path,
                    _("'%(key)s' in [[package]] %(name)s must be a list of strings")
                    % {"key": key, "name": name},
                )'''),
('''            raise _list_error(path, f"[[package]] {name} braucht 'headers', 'bin' oder 'root'")''',
 '''            raise _list_error(
                path, _("[[package]] %s needs 'headers', 'bin' or 'root'") % name
            )'''),
('''            raise _list_error(
                path, f"'test' in [[package]] {name} muss mit einem Befehl aus 'bin' beginnen"
            )''', '''            raise _list_error(
                path,
                _("'test' in [[package]] %s must start with a command from 'bin'") % name,
            )'''),
('''_list_error(path, "keine [[package]]-Einträge")''', '''_list_error(path, _("no [[package]] entries"))'''),
('''            raise CliError(
                f"Paket {package.name} steht in keiner Paketdatenbank ({', '.join(repos)})"
            )''', '''            raise CliError(
                _("package %(name)s is in no package database (%(repos)s)")
                % {"name": package.name, "repos": ", ".join(repos)}
            )'''),
('''            raise CliError(
                f"{package.name}: Paketdatenbank hat {found.version}, das System {installed.version}; "
                "erst SteamOS-Update abschließen oder neu starten"
            )''', '''            raise CliError(
                _(
                    "%(name)s: the package database has %(db)s, the system has %(system)s; "
                    "finish the SteamOS update or restart first"
                )
                % {"name": package.name, "db": found.version, "system": installed.version}
            )'''),
('''            raise CliError(
                f"{package.name} braucht {name}, das weder im Abbild noch in der Liste steht; "
                f"{name} zur Liste hinzufügen"
            )''', '''            raise CliError(
                _(
                    "%(package)s needs %(dep)s, which is neither in the image nor in the list; "
                    "add %(dep)s to the list"
                )
                % {"package": package.name, "dep": name}
            )'''),
('''raise "#{cmd} fehlt im Paket" if''', '''raise "#{cmd} is missing in the package" if'''),
('''raise "gcc fehlt: brew install''', '''raise "gcc is missing: brew install'''),
]
for a, b in pairs:
    assert t.count(a) == 1, a
    t = t.replace(a, b)
p.write_text(t)
