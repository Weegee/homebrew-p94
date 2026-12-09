"""``p94-formula-try``: check formula templates of a source project in a throw-away tap.

The templates under ``packaging/homebrew/`` are taken from a commit of the project (no tag needed),
pointed at the local repository and run through ``brew style``, ``audit``, ``install
--build-from-source``, ``test`` and ``p94-link --dry-run``. Tap, formulae and trust are removed
afterwards, also after a failure, unless ``--keep`` is given.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from . import __version__, cli, env, formula_edit, gems
from .cli import CliError, Output
from .i18n import _, ngettext
from .runner import Runner

PROG = "p94-formula-try"
TRY_TAP = "p94try/try"
TEMPLATE_DIR = "packaging/homebrew"


def _git(runner: Runner, repo: Path, *args: str) -> str:
    return runner.run(["git", "-C", str(repo), *args], check=True).stdout.strip()


def resolve_commit(repo: Path, rev: str, runner: Runner) -> str:
    result = runner.run(["git", "-C", str(repo), "rev-parse", "--verify", f"{rev}^{{commit}}"])
    sha = result.stdout.strip()
    if result.returncode != 0 or not sha:
        raise CliError(
            _("commit %(rev)s not found in %(repo)s; check the name or hash")
            % {"rev": rev, "repo": repo}
        )
    return sha


def read_version(repo: Path, rev: str, runner: Runner) -> str:
    result = runner.run(["git", "-C", str(repo), "show", f"{rev}:VERSION"])
    version = result.stdout.strip()
    if result.returncode != 0 or not version:
        raise CliError(
            _("VERSION is missing in %(repo)s (commit %(rev)s); create and commit the file VERSION")
            % {"repo": repo, "rev": rev[:7]}
        )
    return version


def list_templates(repo: Path, rev: str, runner: Runner) -> list[str]:
    result = runner.run(["git", "-C", str(repo), "ls-tree", "--name-only", rev, f"{TEMPLATE_DIR}/"])
    if result.returncode != 0:
        return []
    return sorted(
        Path(line.strip()).stem for line in result.stdout.splitlines() if line.endswith(".rb")
    )


def read_template(repo: Path, rev: str, formula: str, runner: Runner) -> str:
    return runner.run(
        ["git", "-C", str(repo), "show", f"{rev}:{TEMPLATE_DIR}/{formula}.rb"], check=True
    ).stdout


def _installed_tap(brew: str, formula: str, runner: Runner) -> str | None:
    """The tap an installed formula of this name comes from; ``None`` if it is not installed."""
    listed = runner.run([brew, "list", "--formula", "--versions", formula])
    if listed.returncode != 0 or not listed.stdout.strip():
        return None
    info = runner.run([brew, "info", "--json=v2", "--formula", formula])
    try:
        return json.loads(info.stdout)["formulae"][0].get("tap") or _("unknown")
    except (ValueError, KeyError, IndexError):
        return _("unknown")


def _gem_setup(brew: str, command: str, runner: Runner, output: Output) -> bool:
    """Build the gems of ``brew style`` or ``brew audit`` after a missing compiler stopped them."""
    output.info(
        _(
            "brew has no C compiler on its PATH to build the gems of brew %(command)s; "
            "building them with %(prefix)s/bin on PATH ..."
        )
        % {"command": command, "prefix": env.brew_prefix()}
    )
    ok, tail = gems.setup_with_prefix_path(brew, command, runner)
    if not ok:
        for line in tail.splitlines():
            output.info(f"  {line}")
        output.info(
            _(
                "Check that brew's gcc is installed (brew install gcc), "
                "then run p94-formula-try again"
            )
        )
    return ok


def _tail(text: str, lines: int = 8) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def run_try(
    repo: Path,
    formulae: Sequence[str],
    rev: str | None,
    keep: bool,
    runner: Runner,
    output: Output,
    brew: str,
) -> int:
    if not (repo / ".git").exists():
        raise CliError(_("%s is not a Git repository") % repo)
    commit = resolve_commit(repo, rev or "HEAD", runner)
    version = read_version(repo, commit, runner)
    available = list_templates(repo, commit, runner)
    if not available:
        raise CliError(
            _("no template under %(dir)s/ in %(repo)s (commit %(rev)s)")
            % {"dir": TEMPLATE_DIR, "repo": repo, "rev": commit[:7]}
        )
    wanted = list(formulae) or available
    for name in wanted:
        if name not in available:
            raise CliError(
                _("template %(name)s.rb is missing under %(dir)s/ (available: %(available)s)")
                % {"name": name, "dir": TEMPLATE_DIR, "available": ", ".join(available)}
            )
    for name in wanted:
        tap = _installed_tap(brew, name, runner)
        if tap is not None:
            raise CliError(
                _("%(name)s is already installed from %(tap)s; run brew uninstall %(name)s first")
                % {"name": name, "tap": tap}
            )
    tapped = runner.run([brew, "tap"]).stdout.split()
    if TRY_TAP in tapped:
        raise CliError(
            _("tap %(tap)s already exists; remove it with: brew untap %(tap)s") % {"tap": TRY_TAP}
        )

    failed = 0
    created = False
    installed: list[str] = []
    try:
        runner.run([brew, "tap-new", "--no-git", TRY_TAP], check=True)
        created = True
        runner.run([brew, "trust", "--tap", TRY_TAP], check=True)
        tap_path = Path(runner.run([brew, "--repository", TRY_TAP], check=True).stdout.strip())
        (tap_path / "Formula").mkdir(parents=True, exist_ok=True)
        for name in wanted:
            text = formula_edit.set_try_source(
                read_template(repo, commit, name, runner), str(repo), commit, version
            )
            (tap_path / "Formula" / f"{name}.rb").write_text(text, encoding="utf-8")
        output.info(
            ngettext(
                "Checking %(count)d formula from %(repo)s (commit %(rev)s)",
                "Checking %(count)d formulas from %(repo)s (commit %(rev)s)",
                len(wanted),
            )
            % {"count": len(wanted), "repo": repo, "rev": commit[:7]}
        )
        for name in wanted:
            full = f"{TRY_TAP}/{name}"
            steps = [
                ("brew style", [brew, "style", "--formula", full]),
                ("brew audit", [brew, "audit", "--formula", full]),
                (
                    "brew install --build-from-source",
                    [brew, "install", "--build-from-source", full],
                ),
                ("brew test", [brew, "test", full]),
                ("brew p94-link --dry-run", [brew, "p94-link", "--dry-run", name]),
            ]
            for label, command in steps:
                output.info(f"{name}: {label} ...")
                result = runner.run(command)
                gem_command = command[1] if command[1] in gems.GEM_GROUPS else None
                if (
                    result.returncode != 0
                    and gem_command
                    and gems.lacks_compiler(result.stdout + result.stderr)
                    and _gem_setup(brew, gem_command, runner, output)
                ):
                    result = runner.run(command)
                if label.startswith("brew install"):
                    installed.append(name)
                ok = result.returncode == 0
                output.check(ok, f"{name}: {label}")
                if not ok:
                    failed += 1
                    for line in _tail(result.stdout + "\n" + result.stderr).splitlines():
                        output.info(f"  {line}")
                    break
    finally:
        if keep:
            output.info(
                _("Throwaway tap %(tap)s stays; remove it with: brew untap %(tap)s")
                % {"tap": TRY_TAP}
            )
        elif created:
            for name in installed:
                runner.run([brew, "uninstall", "--force", f"{TRY_TAP}/{name}"])
            runner.run([brew, "untap", TRY_TAP])
            runner.run([brew, "untrust", "--tap", TRY_TAP])
    output.out.flush()  # keep the summary after the result lines on one terminal
    if failed:
        count = ngettext("%d check failed", "%d checks failed", failed) % failed
        print(f"{output.fail_sym} {count}", file=output.err)
        return cli.EXIT_ERROR
    output.note(_("All checks passed"))
    return cli.EXIT_OK


def _build_parser():
    parser = cli.make_parser(
        PROG,
        _("Check formula templates of a project (packaging/homebrew/*.rb) in a throwaway tap."),
        epilog=(
            _("Examples:") + "\n  p94-formula-try ~/Projects/Linux/claude-tools\n"
            "  p94-formula-try --rev v20261104.01 ~/Projects/Linux/claude-tools claude-tools\n\n"
            + _(
                "REPO is the folder of the source project; the templates come from a commit,\n"
                "not from the working folder."
            )
            + "\n"
            + _("Exit status: 0 all checks passed, 1 check failed or error,\n2 wrong usage.")
        ),
        details=_(
            "Runs brew style, brew audit, brew install --build-from-source, brew test and "
            "brew p94-link --dry-run in the throwaway tap p94try/try; --keep leaves it in place "
            "(brew untap p94try/try cleans up). Page: docs/development/formula-convention.md."
        ),
    )
    parser.usage = f"{PROG} " + _("[OPTIONS] REPO [FORMULA ...]")
    args = parser.add_argument_group(_("Arguments"))
    args.add_argument("repo", metavar=_("REPO"), help=_("folder of the source project"))
    args.add_argument(
        "formulae",
        nargs="*",
        metavar=_("FORMULA"),
        help=_("only these templates (default: all)"),
    )
    opts = parser.add_argument_group(_("Actions"))
    opts.add_argument("--rev", metavar=_("REV"), help=_("commit instead of HEAD"))
    opts.add_argument("--keep", action="store_true", help=_("keep the throwaway tap and formulas"))
    cli.add_common_options(parser, __version__)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    env.restore_user_env()
    args = _build_parser().parse_args(argv)
    output = Output(PROG, color=args.color, quiet=args.quiet, verbose=args.verbose)
    runner = Runner(output=output)
    repo = Path(args.repo).expanduser().resolve()
    return run_try(repo, args.formulae, args.rev, args.keep, runner, output, str(env.brew_bin()))


def main_entry() -> NoReturn:
    cli.run_main(PROG, main)


if __name__ == "__main__":
    main_entry()
    sys.exit(0)
