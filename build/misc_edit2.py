from pathlib import Path
def edit(path, pairs):
    p = Path(path); t = p.read_text()
    for a, b in pairs:
        assert t.count(a) == 1, (path, a)
        t = t.replace(a, b)
    p.write_text(t)

edit("lib/p94brew/formula_edit.py", [
 ("from .cli import CliError\n", "from .cli import CliError\nfrom .i18n import _\n"),
 ('raise CliError("Vorlage ohne url-Anweisung")', 'raise CliError(_("template without a url statement"))'),
 ("    _, _, statement = _statement(text)", "    _start, _end, statement = _statement(text)"),
 ('''raise CliError(f"Tag '{tag}' passt nicht zu vJJJJMMTT.NN")''',
  '''raise CliError(_("tag '%s' does not match vYYYYMMDD.NN") % tag)'''),
 ('''        raise CliError(f"revision '{revision}' ist kein 40-stelliger Commit-Hash")
    start, end, statement''', '''        raise CliError(_("revision '%s' is not a 40-character commit hash") % revision)
    start, end, statement'''),
 ('raise CliError("Vorlage ohne tag: und revision: in der url-Anweisung")',
  'raise CliError(_("template without tag: and revision: in the url statement"))'),
 ('''        raise CliError(f"revision '{revision}' ist kein 40-stelliger Commit-Hash")
    start, end, _ = _statement(text)''', '''        raise CliError(_("revision '%s' is not a 40-character commit hash") % revision)
    start, end, _statement_text = _statement(text)'''),
])
edit("lib/p94brew/gitsrc.py", [
 ("from .cli import CliError\n", "from .cli import CliError\nfrom .i18n import _\n"),
 ('else "keine Fehlerausgabe"', 'else _("no error output")'),
 ('''RepoNotFound(f"Repository nicht gefunden: {clean_url}")''', '''RepoNotFound(_("repository not found: %s") % clean_url)'''),
 ('''raise CliError(f"git ls-remote endete mit {result.returncode}: {_last_line(err)}")''',
  '''raise CliError(
            _("git ls-remote exited with %(code)d: %(error)s")
            % {"code": result.returncode, "error": _last_line(err)}
        )'''),
 ('sha, _, ref = line.partition', 'sha, _sep, ref = line.partition'),
])
edit("lib/p94brew/runner.py", [
 ("from .cli import CliError, Output\n", "from .cli import CliError, Output\nfrom .i18n import _\n"),
 ('self.output.info(f"würde ausführen: {shlex.join(args)}")', 'self.output.info(_("would run: %s") % shlex.join(args))'),
])
p = Path("lib/p94brew/runner.py"); t = p.read_text()
old = '''            last = lines[-1] if lines else "keine Fehlerausgabe"
            raise CliError(f"{shlex.join(args)} endete mit {result.returncode}: {last}")'''
new = '''            raise _command_failed(args, result.returncode, lines)'''
assert t.count(old) == 2
t = t.replace(old, new)
t = t.replace('''@dataclass
class Result:''', '''def _command_failed(args: list[str], returncode: int, stderr_lines: list[str]) -> CliError:
    last = stderr_lines[-1] if stderr_lines else _("no error output")
    return CliError(
        _("%(command)s exited with %(code)d: %(error)s")
        % {"command": shlex.join(args), "code": returncode, "error": last}
    )


@dataclass
class Result:''')
p.write_text(t)
