from pathlib import Path
def edit(path, pairs):
    p = Path(path); t = p.read_text()
    for a, b in pairs:
        assert t.count(a) >= 1, (path, a)
        t = t.replace(a, b)
    p.write_text(t)
edit("tests/unit/test_runner.py", [("würde ausführen: /bin/false", "would run: /bin/false")])
edit("tests/unit/test_formula_edit.py", [('"tag: und revision:"', '"tag: and revision:"')])
edit("tests/unit/test_steamos.py", [
 ("PySide6 aus dem SteamOS-Spiegel für /usr/bin/python3", "PySide6 from the SteamOS mirror for /usr/bin/python3"),
 ('"unbekannter Schlüssel \'bogus\'"', '"unknown key \'bogus\'"'),
 ("Kernel-Header aus SteamOS", "Kernel headers from SteamOS"),
 ('root = "ja"', 'root = "yes"'),
 ("braucht 'headers', 'bin' oder 'root'", "needs 'headers', 'bin' or 'root'"),
 ('"Paket nope steht in keiner Paketdatenbank (core-3.9, extra-3.9)"', '"package nope is in no package database (core-3.9, extra-3.9)"'),
 ('''"glibc: Paketdatenbank hat 2.43+r37-1, das System 2.42-1; "
            "erst SteamOS-Update abschließen oder neu starten"''', '''"glibc: the package database has 2.43+r37-1, the system has 2.42-1; "
            "finish the SteamOS update or restart first"'''),
 ('''"needs-more braucht missing-lib, das weder im Abbild noch in der Liste steht; "
            "missing-lib zur Liste hinzufügen"''', '''"needs-more needs missing-lib, which is neither in the image nor in the list; "
            "add missing-lib to the list"'''),
])
edit("tests/unit/test_formula_try.py", [
 ('"VERSION fehlt in"', '"VERSION is missing in"'),
 ('"Vorlage nope.rb fehlt"', '"template nope.rb is missing"'),
 ('"keine Vorlage unter packaging/homebrew/"', '"no template under packaging/homebrew/"'),
])
