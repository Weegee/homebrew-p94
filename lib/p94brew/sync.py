"""``brew p94-sync``: generate the SteamOS mirror formulae and, if configured, source formulae.

The tap is a clone of the project repository. Commits made in the clone would run away from the
project (``brew update`` resets it), so the formulae are committed in the project repository and
the tap fast-forwards afterwards. The project is ``$P94_TAP_PROJECT`` (the old name
``P94_TAP_PROJEKT`` still works), else the local path in the
tap's ``origin``, else ``~/Projects/Linux/homebrew-p94``. Pushing stays manual. The source formulae
of the tools (claude-tools and others) are written by the CI of Weegee/p94 after each release, so
``p94-sync.toml`` has no ``[[source]]`` entries by default; the code still reads them.
"""

from __future__ import annotations

import fcntl
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn

from . import __version__, cli, env, formula_edit, gitsrc, steamos
from .cli import CliError, Output
from .gems import cannot_build
from .i18n import _, ngettext
from .runner import Runner

PROG = "brew p94-sync"
DEFAULT_TAP = "weegee/p94"
PROJECT_ENV = "P94_TAP_PROJECT"
LEGACY_PROJECT_ENV = "P94_TAP_PROJEKT"
PROJECT_DEFAULT = "Projects/Linux/homebrew-p94"
SOURCE_KEYS = {"name", "url", "formulae"}
# Author of a commit where git has no identity; .invalid is reserved, never a real address.
FALLBACK_NAME = "brew p94-sync"
FALLBACK_EMAIL = "p94-sync@homebrew.invalid"


@dataclass
class Source:
    name: str
    url: str
    formulae: list[str] | None = None


def load_config(path: Path) -> tuple[list[Source], list[str]]:
    """Read ``p94-sync.toml``: the source projects and the SteamOS mirror lists."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise CliError(
            _("%(file)s is unreadable: %(error)s") % {"file": path.name, "error": exc}
        ) from exc
    unknown = set(data) - {"source", "steamos"}
    if unknown:
        raise CliError(
            _("%(file)s: unknown key '%(key)s'") % {"file": path.name, "key": sorted(unknown)[0]}
        )
    sources: list[Source] = []
    for item in data.get("source", []):
        name = item.get("name")
        if not isinstance(name, str) or not name:
            raise CliError(_("%s: [[source]] without name") % path.name)
        for key in item:
            if key not in SOURCE_KEYS:
                raise CliError(
                    _("%(file)s: unknown key '%(key)s' in [[source]] %(name)s")
                    % {"file": path.name, "key": key, "name": name}
                )
        formulae = item.get("formulae")
        url = item.get("url")
        if not isinstance(url, str) or not url:
            raise CliError(
                _("%(file)s: [[source]] %(name)s without url") % {"file": path.name, "name": name}
            )
        sources.append(Source(name, url, formulae))
    steamos = data.get("steamos", {})
    for key in steamos:
        if key != "lists":
            raise CliError(
                _("%(file)s: unknown key '%(key)s' in [steamos]") % {"file": path.name, "key": key}
            )
    return sources, list(steamos.get("lists", []))


@dataclass
class TapInfo:
    name: str
    path: Path
    source_repo: Path
    branch: str
    check_unavailable: bool = False  # set once brew style or audit cannot run on this system
    ci_noted: bool = False  # the CI hint was printed
    ident_noted: bool = False  # the placeholder author was announced


def _git(runner: Runner, repo: Path, *args: str, check: bool = True) -> str:
    return runner.run(["git", "-C", str(repo), *args], check=check).stdout.strip()


def _is_git_repo(path: Path) -> bool:
    return (path / ".git").exists()


def _project_dir(tap: str, clone: Path, runner: Runner) -> Path:
    """The repository that gets the commits: env, local origin or default dir."""
    configured = os.environ.get(PROJECT_ENV) or os.environ.get(LEGACY_PROJECT_ENV)
    if configured:
        project = Path(configured).expanduser()
        if not _is_git_repo(project):
            raise CliError(
                _(
                    "%(var)s=%(value)s is not a Git repository; "
                    "set the path of the project: export %(var)s=PATH"
                )
                % {"var": PROJECT_ENV, "value": configured}
            )
        return project
    origin = runner.run(["git", "-C", str(clone), "remote", "get-url", "origin"])
    url = origin.stdout.strip() if origin.returncode == 0 else ""
    if not url:
        return clone
    if url.startswith("/"):
        return Path(url)
    default = env.home() / PROJECT_DEFAULT
    if _is_git_repo(default):
        return default
    raise CliError(
        _(
            "no project directory found for tap %(tap)s: origin is %(url)s, and commits in the "
            "clone would be lost on brew update; clone the project to %(default)s or "
            "set the path: export %(var)s=PATH"
        )
        % {"tap": tap, "url": url, "default": default, "var": PROJECT_ENV}
    )


def tap_info(tap: str, runner: Runner) -> TapInfo:
    """Locate the tap clone and the repository its commits belong to."""
    result = runner.run([str(env.brew_bin()), "--repository", tap], check=True)
    path = Path(result.stdout.strip())
    if not path.is_dir():
        raise CliError(_("tap %s is not tapped; tap it with: bin/p94-brew-bootstrap") % tap)
    source_repo = _project_dir(tap, path, runner)
    head = runner.run(
        ["git", "-C", str(path), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"]
    )
    if head.returncode == 0 and head.stdout.strip():
        branch = head.stdout.strip().removeprefix("origin/")
    else:
        branch = _git(runner, path, "rev-parse", "--abbrev-ref", "HEAD")
    return TapInfo(tap, path, source_repo, branch)


def check_source_repo(info: TapInfo, runner: Runner) -> None:
    """The project repository must be on the tap's branch and have a clean ``Formula/``."""
    branch = _git(runner, info.source_repo, "rev-parse", "--abbrev-ref", "HEAD")
    if branch != info.branch:
        raise CliError(
            _(
                "project %(repo)s is on branch %(branch)s, the tap follows %(tap_branch)s; "
                "switch with: git -C %(repo)s switch %(tap_branch)s"
            )
            % {"repo": info.source_repo, "branch": branch, "tap_branch": info.branch}
        )
    dirty = _git(runner, info.source_repo, "status", "--porcelain", "--", "Formula")
    if dirty:
        raise CliError(
            _(
                "Formula/ in project %(repo)s has uncommitted changes; "
                "commit or discard them first (git -C %(repo)s status)"
            )
            % {"repo": info.source_repo}
        )


def _note_ci(info: TapInfo, output: Output) -> None:
    """Say once that CI covers the unchecked mirror formulae; it checks only those of weegee/p94."""
    if info.name == DEFAULT_TAP and not info.ci_noted:
        info.ci_noted = True
        output.info(_("CI checks the mirror formulae after git push"))


def verify(
    info: TapInfo, formula: str, text: str, runner: Runner, output: Output, mirror: bool = False
) -> bool:
    """Write the candidate into the tap clone, run style and audit, always restore the clone.

    If Homebrew cannot build its gems, the check is skipped for the whole run, with one warning.
    """
    if info.check_unavailable:
        if mirror:
            _note_ci(info, output)
        return True
    target = info.path / "Formula" / f"{formula}.rb"
    existed = target.exists()
    ok = True
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        name = f"{info.name}/{formula}"
        for command in (["style", "--formula", name], ["audit", "--formula", name]):
            result = runner.run([str(env.brew_bin()), *command])
            if result.returncode != 0:
                if cannot_build(result.stdout + result.stderr):
                    # Audit needs the same gems, so there is nothing left to try.
                    info.check_unavailable = True
                    output.warn(
                        _(
                            "formula check skipped: check tool missing, brew cannot build the gems "
                            "of brew style and brew audit"
                        )
                    )
                    output.info(
                        _("details: %s") % "brew install-bundler-gems --add-groups=audit,style"
                    )
                    if mirror:
                        _note_ci(info, output)
                    break
                ok = False
                output.error(
                    _("brew %(command)s reports findings for %(formula)s:")
                    % {"command": " ".join(command), "formula": formula}
                )
                for line in (result.stdout + result.stderr).strip().splitlines():
                    output.info(f"  {line}")
                break
    finally:
        if existed:
            runner.run(["git", "-C", str(info.path), "checkout", "--", f"Formula/{formula}.rb"])
        else:
            target.unlink(missing_ok=True)
    return ok


def _identity_env(info: TapInfo, runner: Runner, output: Output) -> dict[str, str]:
    """A placeholder author for this one commit where git has none; no git config is written."""
    extra: dict[str, str] = {}
    for role in ("AUTHOR", "COMMITTER"):
        probe = ["git", "-C", str(info.source_repo), "var", f"GIT_{role}_IDENT"]
        if runner.run(probe).returncode != 0:
            extra[f"GIT_{role}_NAME"] = FALLBACK_NAME
            extra[f"GIT_{role}_EMAIL"] = FALLBACK_EMAIL
    if extra and not info.ident_noted:
        info.ident_noted = True
        output.warn(
            _(
                "git has no user name or email: committing as %s, git config unchanged; "
                "check the author before you push"
            )
            % f"{FALLBACK_NAME} <{FALLBACK_EMAIL}>"
        )
    return extra


def commit(
    info: TapInfo, formula: str, text: str, version: str, runner: Runner, output: Output
) -> None:
    """Write the formula into the project repository and commit it there.

    A formula the project already holds (an earlier run that was not pushed) needs no commit.
    """
    target = info.source_repo / "Formula" / f"{formula}.rb"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    rel = f"Formula/{formula}.rb"
    runner.run(["git", "-C", str(info.source_repo), "add", "--", rel], check=True)
    staged = ["git", "-C", str(info.source_repo), "diff", "--cached", "--quiet", "--", rel]
    if runner.run(staged).returncode == 0:
        return
    runner.run(
        [
            "git",
            "-C",
            str(info.source_repo),
            "commit",
            "-q",
            "-m",
            f"{formula} {version}",
            "--",
            rel,
        ],
        check=True,
        env_extra=_identity_env(info, runner, output),
    )


def fast_forward(info: TapInfo, runner: Runner) -> None:
    if info.source_repo.resolve() != info.path.resolve():
        runner.run(["git", "-C", str(info.path), "pull", "-q", "--ff-only"], check=True)


@dataclass
class Row:
    source: str
    formula: str = "-"
    old: str = "-"
    new: str = "-"
    result: str = ""
    changed: bool = False
    skipped: bool = False
    error: bool = False
    text: str = ""
    installed_hint: bool = field(default=False, repr=False)


def _error_text(exc: Exception) -> str:
    return _("error: %s") % exc


def _would_text(old_text: str | None) -> str:
    return _("would update") if old_text is not None else _("would add")


def _version_of(tag: str | None) -> str:
    return tag[1:] if tag and tag.startswith("v") else "-"


def process_source(
    source: Source,
    info: TapInfo,
    runner: Runner,
    output: Output,
    dry_run: bool,
    cache_root: Path,
) -> list[Row]:
    """Check one source: fetch the newest tag, build candidates, verify and commit changes."""
    try:
        tag = gitsrc.newest(gitsrc.list_tags(source.url, runner))
    except gitsrc.RepoNotFound:
        return [Row(source.name, result=_("skipped: repository not found"), skipped=True)]
    except CliError as exc:
        return [Row(source.name, result=_error_text(exc), error=True)]
    if tag is None:
        return [Row(source.name, result=_("skipped: no tag vYYYYMMDD.NN"), skipped=True)]
    new_version = _version_of(tag.name)
    try:
        cache = cache_root / f"{source.name}.git"
        gitsrc.fetch_tag(source.url, tag.name, cache, runner)
        available = gitsrc.list_templates(cache, tag.name, runner)
    except CliError as exc:
        return [Row(source.name, result=_error_text(exc), error=True)]
    wanted = source.formulae if source.formulae is not None else available
    if not wanted:
        return [
            Row(
                source.name,
                new=new_version,
                result=_("skipped: no template in %s") % tag.name,
                skipped=True,
            )
        ]
    rows: list[Row] = []
    for formula in wanted:
        row = Row(source.name, formula=formula, new=new_version)
        rows.append(row)
        if formula not in available:
            row.result = _("skipped: no template in %s") % tag.name
            row.skipped = True
            continue
        existing = info.path / "Formula" / f"{formula}.rb"
        old_text = existing.read_text(encoding="utf-8") if existing.exists() else None
        if old_text is not None:
            row.old = _version_of(formula_edit.get_source(old_text)[1])
        try:
            template = gitsrc.read_template(cache, tag.name, formula, runner)
            text = formula_edit.set_source(template, source.url, tag.name, tag.commit)
        except CliError as exc:
            row.result = _error_text(exc)
            row.error = True
            continue
        if text == old_text:
            row.result = _("current")
            continue
        row.text = text
        row.changed = True
        if dry_run:
            row.result = _would_text(old_text)
            continue
        if not verify(info, formula, text, runner, output):
            row.result = _("error: style or audit reports findings")
            row.error = True
            row.changed = False
            continue
        try:
            commit(info, formula, text, new_version, runner, output)
        except CliError as exc:
            row.result = _error_text(exc)
            row.error = True
            row.changed = False
            continue
        row.result = _("updated") if old_text is not None else _("new")
    return rows


def process_list(
    rel: str,
    info: TapInfo,
    runner: Runner,
    output: Output,
    dry_run: bool,
    system: steamos.SystemInfo,
) -> Row:
    """Generate the mirror formula of one package list; verify and commit it when it changed."""
    row = Row(rel)
    try:
        lst = steamos.load_list(info.path / rel)
        lst.path = rel
        row.formula = lst.formula
        sync_dbs, repo_order, local, mirror, build_id = system.load()
        resolved = steamos.resolve_list(lst, sync_dbs, repo_order, local, mirror)
        existing = info.path / "Formula" / f"{lst.formula}.rb"
        old_text = existing.read_text(encoding="utf-8") if existing.exists() else None
        row.old = steamos.version_label(old_text)
        text = steamos.generate(lst, resolved, build_id, old_text)
        if text is None:
            row.new = row.old
            row.result = _("current")
            return row
        row.new = steamos.version_label(text)
        row.text = text
        row.changed = True
        if dry_run:
            row.result = _would_text(old_text)
        elif not verify(info, lst.formula, text, runner, output, mirror=True):
            row.result = _("error: style or audit reports findings")
            row.error = True
            row.changed = False
        else:
            commit(info, lst.formula, text, row.new, runner, output)
            row.result = _("updated") if old_text is not None else _("new")
    except (CliError, OSError, ValueError) as exc:
        row.result = _error_text(exc)
        row.error = True
        row.changed = False
    return row


def _acquire_lock():
    path = env.runtime_dir() / "p94-sync.lock"
    handle = open(path, "w")  # noqa: SIM115 - held until the process ends
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise CliError(_("already running (lock %s)") % path) from None
    return handle


def _build_parser():
    parser = cli.make_parser(
        PROG,
        _(
            "Generate the SteamOS mirror formulae from the lists in steamos/, check and\n"
            "commit them in the project directory of the tap, and upgrade installed formulae.\n"
            "It also fetches the source projects from p94-sync.toml."
        ),
        epilog=(
            _("Examples:") + "\n  brew p94-sync --dry-run\n"
            "  brew p94-sync\n"
            "  brew p94-sync --no-upgrade claude-tools\n\n"
            + _("Environment:")
            + "\n  "
            + _("%(var)s  project directory of the tap (default: ~/%(default)s)")
            % {"var": PROJECT_ENV, "default": PROJECT_DEFAULT}
            + "\n\n"
            + _("Exit status: 0 success, 1 error, 2 usage error.")
        ),
        details=_(
            "The lists live in steamos/*.toml and the command generates the formulae; never edit "
            "a formula. It only commits in the project directory; git push stays manual. It "
            "reports sources without a tag, without a template or without access as skipped. "
            "Page: docs/p94-sync.md."
        ),
    )
    parser.usage = f"{PROG} " + _("[OPTIONS] [SOURCE ...]")
    args = parser.add_argument_group(_("Arguments"))
    args.add_argument(
        "sources", nargs="*", metavar=_("SOURCE"), help=_("only these sources (default: all)")
    )
    opts = parser.add_argument_group(_("Actions"))
    opts.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help=_("show new tags and changes, write nothing"),
    )
    opts.add_argument(
        "--no-upgrade", action="store_true", help=_("commit, but do not run brew upgrade")
    )
    opts.add_argument(
        "--steamos-only",
        action="store_true",
        help=_("generate only the mirror formulae from the lists"),
    )
    opts.add_argument("--no-steamos", action="store_true", help=_("skip the mirror formulae"))
    opts.add_argument(
        "--tap",
        default=DEFAULT_TAP,
        metavar=_("NAME"),
        help=_("another tap (default: %s)") % DEFAULT_TAP,
    )
    cli.add_common_options(parser, __version__)
    return parser


def main(
    argv: list[str] | None = None,
    runner: Runner | None = None,
    system: steamos.SystemInfo | None = None,
) -> int:
    env.restore_user_env()
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.steamos_only and args.no_steamos:
        parser.error(_("--steamos-only and --no-steamos cannot be combined"))
    output = Output(PROG, color=args.color, quiet=args.quiet, verbose=args.verbose)
    runner = runner or Runner(output=output)
    lock = _acquire_lock()
    try:
        return _run(args, output, runner, system or steamos.SystemInfo())
    finally:
        lock.close()


def _run(args, output: Output, runner: Runner, system: steamos.SystemInfo) -> int:
    info = tap_info(args.tap, runner)
    sources, steamos_lists = load_config(info.path / "p94-sync.toml")
    if args.steamos_only:
        sources = []
    elif args.sources:
        names = {s.name for s in sources}
        for unknown in sorted(set(args.sources) - names):
            output.warn(_("source %s is not in p94-sync.toml") % unknown)
        sources = [s for s in sources if s.name in args.sources]
    if not args.dry_run:
        check_source_repo(info, runner)
    cache_root = env.xdg_cache_home() / "p94-sync"
    rows: list[Row] = []
    for source in sources:
        output.detail(_("source %(name)s: %(url)s") % {"name": source.name, "url": source.url})
        rows.extend(process_source(source, info, runner, output, args.dry_run, cache_root))
    if steamos_lists and not args.sources and not args.no_steamos:
        for rel in steamos_lists:
            rows.append(process_list(rel, info, runner, output, args.dry_run, system))

    output.table(
        [_("SOURCE"), _("FORMULA"), _("OLD"), _("NEW"), _("RESULT")],
        [[r.source, r.formula, r.old, r.new, r.result] for r in rows],
    )

    changed = [r for r in rows if r.changed and not r.error]
    if changed and not args.dry_run:
        fast_forward(info, runner)
        if not args.no_upgrade:
            _upgrade(info, changed, runner, output)

    names = {r.source for r in rows}
    updated = {r.source for r in rows if r.changed and not r.error}
    skipped = {n for n in names if all(r.skipped for r in rows if r.source == n)}
    errors = sum(1 for r in rows if r.error)
    counts = {"count": len(names), "updated": len(updated), "skipped": len(skipped)}
    if errors:
        output.warn(
            ngettext(
                "%(count)d source checked: %(updated)d updated, %(skipped)d skipped, "
                "%(errors)d with errors",
                "%(count)d sources checked: %(updated)d updated, %(skipped)d skipped, "
                "%(errors)d with errors",
                len(names),
            )
            % {**counts, "errors": errors}
        )
        return cli.EXIT_ERROR
    output.note(
        ngettext(
            "%(count)d source checked: %(updated)d updated, %(skipped)d skipped",
            "%(count)d sources checked: %(updated)d updated, %(skipped)d skipped",
            len(names),
        )
        % counts
    )
    return cli.EXIT_OK


def _upgrade(info: TapInfo, changed: list[Row], runner: Runner, output: Output) -> None:
    upgraded = False
    for row in changed:
        name = f"{info.name}/{row.formula}"
        listed = runner.run([str(env.brew_bin()), "list", "--formula", "--versions", name])
        if listed.returncode == 0 and listed.stdout.strip():
            output.info(_("Upgrading %s ...") % name)
            runner.run([str(env.brew_bin()), "upgrade", name], check=True, capture=False)
            upgraded = True
        else:
            output.info(
                _("%(formula)s: not installed; install with: brew install %(name)s")
                % {"formula": row.formula, "name": name}
            )
    if upgraded:
        output.info(_("Next step: brew p94-link"))


def main_entry() -> NoReturn:
    cli.run_main(PROG, main)
