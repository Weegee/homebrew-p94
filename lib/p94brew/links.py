"""``brew p94-link``: link files from formulae into the home directory.

A formula ships ``share/p94-links/<formula>.links``; this module reads these lists, plans the
changes against the state file and applies them. Formulae never write into the home directory
themselves; everything the tool creates is recorded in the state file, so it never
touches a file it did not create. The one exception: a unit or enable link that leads nowhere
once a formula was switched or uninstalled is removed (``_stale_links``).
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn

from . import __version__, cli, env
from .cli import CliError, Output
from .i18n import _, ngettext
from .runner import Result, Runner

PROG = "brew p94-link"

# type -> (base, subfolder, target required); base is "home", "config" (XDG_CONFIG_HOME) or
# "data" (XDG_DATA_HOME).
TYPES: dict[str, tuple[str, str, bool]] = {
    "unit": ("config", "systemd/user", False),
    "skill": ("home", ".claude/skills", False),
    "autostart": ("config", "autostart", False),
    "fontconfig": ("config", "fontconfig/conf.d", False),
    "fish-conf": ("config", "fish/conf.d", False),
    "applications": ("data", "applications", False),
    "config": ("config", "", True),
    "data": ("data", "", True),
}
OPTIONS: dict[str, set[str]] = {"unit": {"enable"}}
ALL_OPTIONS = {opt for opts in OPTIONS.values() for opt in opts}
STATE_VERSION = 1


class LinkListError(CliError):
    """Problem in a link list; the message starts with ``file:line``."""


@dataclass(frozen=True)
class Entry:
    formula: str
    type: str
    source: str
    target_rel: str
    options: tuple[str, ...]
    line: int


@dataclass(frozen=True)
class Link:
    formula: str
    type: str
    source: Path  # path below prefix/opt/<formula>, not resolved
    target: Path
    options: tuple[str, ...]
    sha256: str | None

    def to_state(self) -> dict:
        return {
            "formula": self.formula,
            "type": self.type,
            "source": str(self.source),
            "target": str(self.target),
            "options": list(self.options),
            "sha256": self.sha256,
        }


@dataclass
class Plan:
    create: list[Link] = field(default_factory=list)
    replace: list[Link] = field(default_factory=list)
    remove: list[dict] = field(default_factory=list)
    conflicts: list[Link] = field(default_factory=list)
    daemon_reload: bool = False
    enable: list[str] = field(default_factory=list)
    units: list[str] = field(default_factory=list)  # all linked units, enabled or not
    disable: list[str] = field(default_factory=list)
    stale: list[Path] = field(default_factory=list)  # dead unit links that are not in the state
    new_state: list[dict] = field(default_factory=list)
    current: int = 0  # links that are already correct


# --- parsing --------------------------------------------------------------------------------


def _check_relative(value: str, what: str, where: str, allow_dotdot: bool = False) -> None:
    parts = value.split("/")
    if value.startswith("/"):
        raise LinkListError(
            _("%(where)s: %(what)s '%(value)s' must not be absolute")
            % {"where": where, "what": what, "value": value}
        )
    if not allow_dotdot and ".." in parts:
        raise LinkListError(
            _("%(where)s: %(what)s '%(value)s' must not contain '..'")
            % {"where": where, "what": what, "value": value}
        )


def parse_link_list(path: Path, formula: str) -> list[Entry]:
    """Parse one ``.links`` file (format 1); raise ``LinkListError`` on the first problem."""
    entries: list[Entry] = []
    seen_format = False
    text = path.read_text(encoding="utf-8")
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        where = f"{path}:{number}"
        if not seen_format:
            if line.split() != ["format", "1"]:
                raise LinkListError(_("%s: the first line must be 'format 1'") % where)
            seen_format = True
            continue
        fields = line.split()
        kind = fields[0]
        if kind not in TYPES:
            raise LinkListError(
                _("%(where)s: unknown type '%(kind)s'; allowed: %(allowed)s")
                % {"where": where, "kind": kind, "allowed": ", ".join(sorted(TYPES))}
            )
        if len(fields) < 2:
            raise LinkListError(_("%s: SOURCE is missing") % where)
        source = fields[1]
        _check_relative(source, "SOURCE", where)
        target = None
        options: list[str] = []
        for item in fields[2:]:
            if item in ALL_OPTIONS:
                if item not in OPTIONS.get(kind, set()):
                    raise LinkListError(
                        _("%(where)s: option '%(option)s' is not allowed for type %(kind)s")
                        % {"where": where, "option": item, "kind": kind}
                    )
                options.append(item)
            elif target is None:
                target = item
            else:
                raise LinkListError(
                    _("%(where)s: unknown option or second target '%(item)s'")
                    % {"where": where, "item": item}
                )
        if target is None:
            if TYPES[kind][2]:
                raise LinkListError(
                    _("%(where)s: TARGET is missing (required for type %(kind)s)")
                    % {"where": where, "kind": kind}
                )
            target = source.rstrip("/").rsplit("/", 1)[-1]
        _check_relative(target, "TARGET", where)
        if target.startswith("."):
            raise LinkListError(
                _("%(where)s: TARGET '%(target)s' must not start with '.'")
                % {"where": where, "target": target}
            )
        entries.append(Entry(formula, kind, source, target, tuple(options), number))
    if not seen_format:
        raise LinkListError(_("%s: the first line must be 'format 1' (the file is empty)") % path)
    return entries


# --- resolving ------------------------------------------------------------------------------


def type_root(kind: str, home: Path, config_home: Path, data_home: Path) -> Path:
    """Target folder of a type (links are never created outside it)."""
    base, sub, _ = TYPES[kind]
    root = {"home": home, "config": config_home, "data": data_home}[base]
    return root / sub if sub else root


def _under(path: str, parent: str) -> bool:
    return path == parent or path.startswith(parent.rstrip("/") + "/")


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve(
    entries: list[Entry], prefix: Path, home: Path, config_home: Path, data_home: Path
) -> list[Link]:
    """Turn entries into links: the source must exist inside the keg of the formula."""
    links: list[Link] = []
    for entry in entries:
        keg = prefix / "opt" / entry.formula
        where = f"{entry.formula}.links:{entry.line}"
        source = keg / entry.source
        if not source.exists():
            raise LinkListError(
                _("%(where)s: source %(source)s is missing in %(keg)s")
                % {"where": where, "source": entry.source, "keg": keg}
            )
        if not _under(os.path.realpath(source), os.path.realpath(keg)):
            raise LinkListError(
                _("%(where)s: source %(source)s is outside the keg of %(formula)s")
                % {"where": where, "source": entry.source, "formula": entry.formula}
            )
        target = type_root(entry.type, home, config_home, data_home) / entry.target_rel
        sha = _sha256_of(source) if entry.type == "unit" else None
        links.append(Link(entry.formula, entry.type, source, target, entry.options, sha))
    return links


# --- state ----------------------------------------------------------------------------------


def load_state(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CliError(
            _("state file %(path)s is unreadable: %(error)s; check or delete the file")
            % {"path": path, "error": exc}
        ) from exc
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        raise CliError(_("state file %s has an unknown version; check the file") % path)
    return list(data.get("links", []))


def save_state(path: Path, links: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps({"version": STATE_VERSION, "links": links}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


# Dependency folders that ``systemctl enable`` fills from [Install].
_DEPENDENCY_SUFFIXES = (".wants", ".requires", ".upholds")


def _dependency_folders(unit_dir: Path) -> list[Path]:
    """``unit_dir/*.wants`` and its siblings."""
    if not unit_dir.is_dir():
        return []
    return [
        folder
        for folder in sorted(unit_dir.iterdir())
        if folder.name.endswith(_DEPENDENCY_SUFFIXES)
        and folder.is_dir()
        and not folder.is_symlink()
    ]


def _template_name(name: str) -> str:
    """``NAME@.service`` for the instance ``NAME@x.service``, else ``name`` itself."""
    stem, at, rest = name.partition("@")
    return f"{stem}@{Path(rest).suffix}" if at else name


def _stale_links(
    unit_dir: Path, prefix: Path, formulae: set[str], removed: set[str], wanted: set[str]
) -> list[Path]:
    """Unit links that lead nowhere after the switch of ``formulae``.

    A unit link is stale when it points into the keg of one of them and that file is gone; an
    enable link also when it points at such a unit link. It stays while a unit file for its name
    exists: systemd only uses the name of an enable link, so a dead one still enables the unit.
    ``removed`` are the targets that p94-link removes anyway, ``wanted`` the unit names that
    stay linked.
    """
    if not formulae or not unit_dir.is_dir():
        return []
    kegs = [str(prefix / sub / name) for sub in ("opt", "Cellar") for name in sorted(formulae)]
    found: list[Path] = []
    stale: set[str] = set()
    # unit links first: the enable links may point at them
    for folder in [unit_dir, *_dependency_folders(unit_dir)]:
        for path in sorted(folder.iterdir()):
            current = _readlink(path)
            if current is None or str(path) in removed:
                continue
            names = {path.name, _template_name(path.name)}
            if names & wanted or any((unit_dir / name).exists() for name in names):
                continue
            destination = os.path.normpath(os.path.join(folder, current))
            dead = any(_under(destination, keg) for keg in kegs) and not os.path.exists(destination)
            if dead or destination in stale:
                found.append(path)
                stale.add(str(path))
    return found


# --- planning -------------------------------------------------------------------------------


def _readlink(path: Path) -> str | None:
    try:
        return os.readlink(path)
    except OSError:
        return None


def _unit_name(target: str | Path) -> str:
    return Path(target).name


def make_plan(
    links: list[Link],
    state: list[dict],
    selected: set[str] | None,
    remove_mode: bool,
    *,
    prefix: Path | None = None,
    protected: frozenset[str] | set[str] = frozenset(),
    unit_dir: Path | None = None,
) -> Plan:
    """Compare wanted links with the file system and the state.

    ``selected``: formula names given on the command line or ``None`` for all.
    ``protected``: formulae whose list is broken; their state entries stay untouched.
    ``unit_dir``: where to look for stale unit links; ``None`` skips that.
    """
    prefix = prefix or env.brew_prefix()
    plan = Plan()

    def chosen(formula: str) -> bool:
        return selected is None or formula in selected

    wanted = {str(link.target): link for link in links if chosen(link.formula)}
    old = {entry["target"]: entry for entry in state}

    if remove_mode:
        for entry in state:
            if chosen(entry["formula"]):
                plan.remove.append(entry)
        for target, link in wanted.items():
            if target not in old and _readlink(link.target) == str(link.source):
                plan.remove.append(link.to_state())
    else:
        for entry in state:
            if not chosen(entry["formula"]) or entry["formula"] in protected:
                continue
            if entry["target"] not in wanted:
                plan.remove.append(entry)

    removed = {entry["target"] for entry in plan.remove}
    new_state = [
        entry
        for entry in state
        if entry["target"] not in removed and (remove_mode or entry["target"] not in wanted)
    ]

    if not remove_mode:
        for target, link in wanted.items():
            current = _readlink(link.target)
            if current is None and not os.path.lexists(link.target):
                plan.create.append(link)
            elif current == str(link.source):
                plan.current += 1
                previous = old.get(target)
                if link.type == "unit" and (
                    previous is None or previous.get("sha256") != link.sha256
                ):
                    plan.daemon_reload = True
            elif current is not None and any(
                _under(current, str(prefix / sub / link.formula)) for sub in ("opt", "Cellar")
            ):
                plan.replace.append(link)
            else:
                plan.conflicts.append(link)
                continue
            new_state.append(link.to_state())
            if link.type == "unit":
                plan.units.append(_unit_name(link.target))
            if "enable" in link.options:
                plan.enable.append(_unit_name(link.target))

    for link in plan.create + plan.replace:
        if link.type == "unit":
            plan.daemon_reload = True
    for entry in plan.remove:
        if entry.get("type") == "unit":
            plan.daemon_reload = True
            plan.disable.append(_unit_name(entry["target"]))
    if unit_dir is not None:
        switched = {entry["formula"] for entry in plan.remove}
        switched |= {link.formula for link in plan.replace}
        wanted_units = set(plan.units)
        wanted_units |= {_unit_name(link.target) for link in plan.conflicts}
        plan.stale = _stale_links(unit_dir, prefix, switched, removed, wanted_units)
        plan.daemon_reload = plan.daemon_reload or bool(plan.stale)
    plan.new_state = new_state
    return plan


# --- applying -------------------------------------------------------------------------------


def _tilde(path: str | Path, home: Path) -> str:
    text = str(path)
    prefix = str(home).rstrip("/") + "/"
    return "~/" + text[len(prefix) :] if text.startswith(prefix) else text


def _prune_empty_dirs(target: Path, root: Path) -> None:
    """Remove empty parent folders of ``target`` up to, but excluding, ``root``."""
    parent = target.parent
    while parent != root and _under(str(parent), str(root)):
        try:
            parent.rmdir()
        except OSError:
            return
        parent = parent.parent


def _atomic_symlink(source: str | Path, target: Path) -> None:
    """Create or replace the symlink ``target`` -> ``source`` in one step."""
    tmp = target.with_name(f".{target.name}.p94-link")
    if os.path.lexists(tmp):
        tmp.unlink()
    os.symlink(source, tmp)
    os.replace(tmp, target)


def _dependency_links(unit_dir: Path, name: str) -> list[Path]:
    """Symlinks named ``name`` in ``unit_dir/*.wants`` and its siblings."""
    candidates = [folder / name for folder in _dependency_folders(unit_dir)]
    return [candidate for candidate in candidates if candidate.is_symlink()]


def _systemctl(runner: Runner, *args: str) -> None:
    runner.change(["systemctl", "--user", *args], check=True)


# Texts of systemctl for a unit that is gone with its formula; nothing is left to stop.
_UNIT_GONE = ("not loaded", "does not exist", "No such file")


def _unit_command(runner: Runner, *args: str) -> None:
    """Run ``systemctl --user ARGS``; a unit that is not loaded (its file is gone) is fine."""
    command = ["systemctl", "--user", *args]
    result = runner.change(command)
    if result.returncode == 0:
        return
    text = f"{result.stderr}\n{result.stdout}"
    if any(hint in text for hint in _UNIT_GONE):
        return
    raise CliError(_failure(command, result))


def _loaded_units(name: str) -> str:
    """What to stop or reset for unit ``name``: a template stands for all of its instances.

    systemctl refuses to stop ``NAME@.service`` itself; the pattern matches the loaded instances
    and is fine when there are none.
    """
    return name.replace("@.", "@*.")


def _failure(command: list[str], result: Result) -> str:
    lines = result.stderr.strip().splitlines()
    last = lines[-1] if lines else _("no error output")
    return _("%(command)s exited with %(code)s: %(last)s") % {
        "command": shlex.join(command),
        "code": result.returncode,
        "last": last,
    }


# Unit types that do nothing until they run; an enabled but inactive one is started.
_WAITING_UNITS = (".timer", ".path")


def _enable_args(name: str) -> tuple[str, ...]:
    """``enable``, plus ``--now`` for timers and paths, which otherwise wait for the next login."""
    return ("enable", "--now", name) if name.endswith(_WAITING_UNITS) else ("enable", name)


def _is_idle(runner: Runner, name: str) -> bool:
    """A timer or path unit that is inactive; a template cannot be started by its own name."""
    if not name.endswith(_WAITING_UNITS) or "@." in name:
        return False
    return runner.run(["systemctl", "--user", "is-active", name]).stdout.strip() == "inactive"


def _verbs() -> dict[str, str]:
    """The translated state words of the result lines, keyed by their English text."""
    return {
        "linked": _("linked"),
        "would link": _("would link"),
        "removed": _("removed"),
        "would remove": _("would remove"),
        "repointed": _("repointed"),
        "would repoint": _("would repoint"),
        "started": _("started"),
        "would start": _("would start"),
        "conflict": _("conflict"),
    }


def apply_plan(
    plan: Plan,
    state: list[dict],
    runner: Runner,
    output: Output,
    dry_run: bool,
    *,
    state_path: Path | None = None,
    home: Path | None = None,
    config_home: Path | None = None,
    data_home: Path | None = None,
    prefix: Path | None = None,
) -> int:
    """Carry out the plan; returns the exit code (1 with conflicts)."""
    prefix = prefix or env.brew_prefix()
    home = home or env.home()
    config_home = config_home or env.xdg_config_home()
    data_home = data_home or env.xdg_data_home()
    verbs = _verbs()
    width = max(len(word) for word in verbs.values())
    verb_link = verbs["would link"] if dry_run else verbs["linked"]
    verb_remove = verbs["would remove"] if dry_run else verbs["removed"]
    sym = output.ok_sym

    # 1. take units that go away out of the boot targets while their files still exist. Timers
    #    and paths are also stopped now: one that loses its file while active ends up as
    #    "not-found failed". All other units are stopped only at the very end: when the unit that
    #    runs p94-link is among them, systemd ends the whole cgroup, p94-link included.
    for name in plan.disable:
        _unit_command(runner, "disable", name)
    unit_dir = type_root("unit", home, config_home, data_home)
    stale_units = [path.name for path in plan.stale if path.parent == unit_dir]
    gone = list(dict.fromkeys(plan.disable + stale_units))
    waiting = [name for name in gone if name.endswith(_WAITING_UNITS)]
    for name in waiting:
        _unit_command(runner, "stop", _loaded_units(name))

    # 2. remove links
    removed = 0
    for entry in plan.remove:
        target = Path(entry["target"])
        root = type_root(entry["type"], home, config_home, data_home)
        current = _readlink(target)
        own = current is not None and (current == entry["source"] or _under(current, str(prefix)))
        if not _under(str(target), str(root)):
            output.warn(
                _("%(target)s is outside %(root)s; removed from the state, nothing deleted")
                % {"target": target, "root": root}
            )
            continue
        if current is None:
            if os.path.lexists(target):
                output.warn(
                    _("%s is not a link made by p94-link; removed from the state")
                    % _tilde(target, home)
                )
            continue
        if not own:
            output.warn(
                _("%s no longer points to Homebrew; removed from the state, nothing deleted")
                % _tilde(target, home)
            )
            continue
        output.result(f"{sym} {verb_remove.ljust(width)} {_tilde(target, home)}")
        removed += 1
        if not dry_run:
            target.unlink()
            _prune_empty_dirs(target, root)

    for path in plan.stale:
        # systemctl disable (step 1) may have removed it already; in a dry run it has not run
        if not path.is_symlink():
            continue
        if dry_run and path.parent != unit_dir and path.name in plan.disable:
            continue
        output.result(f"{sym} {verb_remove.ljust(width)} {_tilde(path, home)}")
        removed += 1
        if not dry_run:
            path.unlink()
            _prune_empty_dirs(path, unit_dir)

    # 3. create and replace links
    created = 0
    for link in plan.create + plan.replace:
        output.result(f"{sym} {verb_link.ljust(width)} {_tilde(link.target, home)} → {link.source}")
        created += 1
        if not dry_run:
            link.target.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
            _atomic_symlink(link.source, link.target)

    for link in plan.conflicts:
        output.result(
            f"{output.fail_sym} {verbs['conflict'].ljust(width)} {_tilde(link.target, home)}: "
            + _("the file does not belong to p94-link; move or delete it, then run again")
        )

    # 4. state
    if not dry_run and state_path is not None and (plan.new_state != state):
        save_state(state_path, plan.new_state)

    # 5. systemd
    reloaded = False
    if plan.daemon_reload:
        _systemctl(runner, "daemon-reload")
        reloaded = not dry_run
    verb_start = verbs["would start"] if dry_run else verbs["started"]
    started = 0
    not_started = 0
    for name in plan.enable:
        result = runner.run(["systemctl", "--user", "is-enabled", name])
        if result.stdout.strip() != "enabled":
            _systemctl(runner, *_enable_args(name))
        elif _is_idle(runner, name):
            # a warning, not an abort: steps 6 and 7 must still run on every call
            command = ["systemctl", "--user", "start", name]
            result = runner.change(command)
            if result.returncode != 0:
                not_started += 1
                output.warn(_failure(command, result))
                output.warn(_("check it with: systemctl --user status %s") % shlex.quote(name))
                continue
            output.result(f"{sym} {verb_start.ljust(width)} {name}")
            started += 1

    # 6. systemctl enable follows the unit link through opt/ to Cellar/<version>/, and brew
    #    cleanup deletes that folder after an upgrade. systemd only uses the link name, so point
    #    the link at the unit link instead; it then survives upgrades. is-enabled still says
    #    "enabled" for a dangling link, so this check runs on every call, and for every linked
    #    unit: a setup command of the tool may have enabled it without the enable option.
    verb_fix = verbs["would repoint"] if dry_run else verbs["repointed"]
    fixed = 0
    for name in plan.units:
        unit = unit_dir / name
        for dependency in _dependency_links(unit_dir, name):
            current = _readlink(dependency)
            if current is None or current == str(unit) or not _under(current, str(prefix)):
                continue
            output.result(
                f"{sym} {verb_fix.ljust(width)} {_tilde(dependency, home)} → {_tilde(unit, home)}"
            )
            fixed += 1
            if not dry_run:
                _atomic_symlink(unit, dependency)

    # summary (ERF-2)
    conflicts = len(plan.conflicts)
    if dry_run:
        parts = [
            ngettext("%d link would be created", "%d links would be created", created) % created,
            ngettext("%d link would be removed", "%d links would be removed", removed) % removed,
        ]
    else:
        parts = [
            ngettext("%d link created", "%d links created", created) % created,
            ngettext("%d link removed", "%d links removed", removed) % removed,
        ]
    parts.append(ngettext("%d conflict", "%d conflicts", conflicts) % conflicts)
    if fixed and dry_run:
        parts.append(
            ngettext(
                "%d enable link would be repointed", "%d enable links would be repointed", fixed
            )
            % fixed
        )
    elif fixed:
        parts.append(
            ngettext("%d enable link repointed", "%d enable links repointed", fixed) % fixed
        )
    if started and dry_run:
        parts.append(
            ngettext("%d unit would be started", "%d units would be started", started) % started
        )
    elif started:
        parts.append(ngettext("%d unit started", "%d units started", started) % started)
    if not_started:
        parts.append(
            ngettext("%d unit not started", "%d units not started", not_started) % not_started
        )
    text = ", ".join(parts)
    if dry_run:
        output.info(_("Dry run: %s") % text)
    elif created or removed or conflicts or fixed or started or not_started:
        if reloaded:
            text = _("%s; ran systemctl --user daemon-reload") % text
        (output.warn if conflicts or not_started else output.note)(text)
    else:
        output.note(_("all links are up to date (%d)") % plan.current)

    # 7. last step, after links and state are final: stop removed units without waiting; this
    #    may end the process itself when it runs inside one of them. reset-failed clears what
    #    would otherwise stay as "not-found failed".
    for name in waiting:
        _unit_command(runner, "reset-failed", _loaded_units(name))
    others = [name for name in gone if name not in waiting]
    for name in others:
        _unit_command(runner, "stop", "--no-block", _loaded_units(name))
    # a stale enable link without a unit file is not stopped, only its failed state is cleared
    for name in dict.fromkeys(others + [path.name for path in plan.stale]):
        if name not in waiting:
            _unit_command(runner, "reset-failed", _loaded_units(name))
    return cli.EXIT_ERROR if conflicts or not_started else cli.EXIT_OK


# --- command line ---------------------------------------------------------------------------


def _build_parser():
    parser = cli.make_parser(
        PROG,
        _("Link files from Homebrew formulae into the home directory and remove stale links."),
        epilog=(
            _("Examples:") + "\n  brew p94-link\n"
            "  brew p94-link --dry-run p94-hello\n"
            "  brew p94-link --remove p94-hello\n"
            "  brew p94-link --list\n\n"
            + _("Exit status: 0 success, 1 error or conflict, 2 usage error.")
        ),
        details=_(
            "Link list format: share/p94-links/FORMULA.links, lines TYPE SOURCE [TARGET] "
            "[OPTION]. Types: unit, skill, autostart, fontconfig, fish-conf, applications, "
            "config, data. The command never overwrites a file it did not create: on a "
            "conflict it exits with 1. State: ~/.local/state/p94-link/state.json. Page: "
            "docs/p94-link.md."
        ),
    )
    parser.usage = PROG + " " + _("[OPTIONS] [FORMULA ...]")
    args = parser.add_argument_group(_("Arguments"))
    args.add_argument(
        "formulas",
        nargs="*",
        metavar=_("FORMULA"),
        help=_("only these formulae (default: all)"),
    )
    opts = parser.add_argument_group(_("Actions"))
    opts.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help=_("show links and systemctl calls, change nothing"),
    )
    opts.add_argument(
        "--remove",
        action="store_true",
        help=_("remove the links of the named formulae (without names: all)"),
    )
    opts.add_argument("--list", action="store_true", help=_("show the managed links"))
    cli.add_common_options(parser, __version__)
    return parser


def _collect(prefix: Path, selected: set[str] | None, home, config_home, data_home, output):
    """Read and resolve all link lists; returns (links, protected formulae, failures)."""
    links: list[Link] = []
    protected: set[str] = set()
    failures = 0
    list_dir = prefix / "share" / "p94-links"
    for path in sorted(list_dir.glob("*.links")) if list_dir.is_dir() else []:
        formula = path.name[: -len(".links")]
        if selected is not None and formula not in selected:
            continue
        if not (prefix / "opt" / formula).exists():
            continue
        try:
            entries = parse_link_list(path, formula)
            links.extend(resolve(entries, prefix, home, config_home, data_home))
        except LinkListError as exc:
            output.error(str(exc))
            protected.add(formula)
            failures += 1
    return links, protected, failures


def main(argv: list[str] | None = None) -> int:
    env.restore_user_env()
    args = _build_parser().parse_args(argv)
    output = Output(PROG, color=args.color, quiet=args.quiet, verbose=args.verbose)
    prefix = env.brew_prefix()
    home, config_home, data_home = env.home(), env.xdg_config_home(), env.xdg_data_home()
    state_path = env.xdg_state_home() / "p94-link" / "state.json"
    state = load_state(state_path)
    selected = set(args.formulas) if args.formulas else None

    if args.list:
        rows = [
            [e["formula"], e["type"], _tilde(e["target"], home)]
            for e in state
            if selected is None or e["formula"] in selected
        ]
        if rows:
            output.table([_("FORMULA"), _("TYPE"), _("TARGET")], rows)
        else:
            output.info(_("no managed links"))
        return cli.EXIT_OK

    if selected:
        known = {e["formula"] for e in state} | {
            p.name[: -len(".links")] for p in (prefix / "share" / "p94-links").glob("*.links")
        }
        for name in sorted(selected - known):
            output.warn(_("formula %s has no link list and no managed links") % name)

    links, protected, failures = _collect(prefix, selected, home, config_home, data_home, output)
    if not links and not state and not failures:
        output.note(_("no link lists found (%s)") % (prefix / "share" / "p94-links"))
        return cli.EXIT_OK

    plan = make_plan(
        links,
        state,
        selected,
        args.remove,
        prefix=prefix,
        protected=protected,
        unit_dir=type_root("unit", home, config_home, data_home),
    )
    needs_systemd = plan.daemon_reload or plan.enable or plan.disable
    if needs_systemd and not args.dry_run and not os.environ.get("XDG_RUNTIME_DIR"):
        raise CliError(
            _("systemd user manager not reachable (XDG_RUNTIME_DIR is missing); run in a session")
        )
    runner = Runner(dry_run=args.dry_run, output=output)
    code = apply_plan(
        plan,
        state,
        runner,
        output,
        args.dry_run,
        state_path=state_path,
        home=home,
        config_home=config_home,
        data_home=data_home,
        prefix=prefix,
    )
    return cli.EXIT_ERROR if failures else code


def main_entry() -> NoReturn:
    cli.run_main(PROG, main)


if __name__ == "__main__":
    main_entry()
    sys.exit(0)
