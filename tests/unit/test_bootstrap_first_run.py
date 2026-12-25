"""First run of p94-brew-bootstrap: brew is not in PATH yet; the sysroot upgrade needs bin/clang."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from .test_gitsrc import GIT_ENV, commit_file, make_repo

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "bin" / "p94-brew-bootstrap"

# p94-sync looks up "brew" in PATH like the real chain. Installing or upgrading the sysroot fails
# without bin/clang, and an upgrade removes bin/gcc first.
FAKE_BREW = """#!/bin/sh
printf '%s\\n' "$*" >>"$FAKE_LOG"
case "$1" in
    --version) echo 'Homebrew 0' ;;
    --repository) printf '%s\\n' "$FAKE_REPO" ;;
    p94-sync) command -v brew >>"$FAKE_LOG" || { echo 'brew not in PATH' >&2; exit 1; } ;;
    list)
        case "$2 $3" in
            '--versions gcc') echo 'gcc 16' ;;
            '--versions steamos-sysroot') [ -z "$FAKE_SYSROOT" ] || echo 'steamos-sysroot 1' ;;
            '--pinned ') echo gcc ;;
        esac
        ;;
    outdated) [ -z "$FAKE_OUTDATED" ] || { echo steamos-sysroot; exit 1; } ;;
    install | upgrade)
        [ "$1" = upgrade ] && rm -f "$FAKE_PREFIX/bin/gcc"
        [ -e "$FAKE_PREFIX/bin/clang" ] || { echo 'no compiler' >&2; exit 1; }
        ;;
esac
"""

HARNESS = """
source "$SCRIPT"
PREFIX=$FAKE_PREFIX BREW=$FAKE_PREFIX/bin/brew DRY_RUN=$TEST_DRY
step_homebrew
step_toolchain
printf '%s|%s\\n' "$STATE" "$RESULT"
"""


class FirstRunTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.prefix = self.tmp / "prefix"
        (self.prefix / "bin").mkdir(parents=True)
        (self.prefix / "opt/gcc/bin").mkdir(parents=True)
        (self.prefix / "opt/gcc/bin/gcc-16").touch()
        brew = self.prefix / "bin/brew"
        brew.write_text(FAKE_BREW)
        brew.chmod(0o755)
        self.repo = self.tmp / "repo"
        tap = make_repo(self.repo / "Library/Taps/weegee/homebrew-p94")
        commit_file(tap, "Formula/a.rb", "a\n")
        self.log = self.tmp / "brew.log"

    def run_steps(self, sysroot="", outdated="", dry_run=False) -> list[str]:
        env = {
            **os.environ,
            **GIT_ENV,
            "PATH": "/usr/bin:/bin",
            "LANGUAGE": "en",
            "LC_ALL": "C.UTF-8",
            "SCRIPT": str(SCRIPT),
            "FAKE_PREFIX": str(self.prefix),
            "FAKE_REPO": str(self.repo),
            "FAKE_LOG": str(self.log),
            "FAKE_SYSROOT": sysroot,
            "FAKE_OUTDATED": outdated,
            "TEST_DRY": str(int(dry_run)),
        }
        done = subprocess.run(
            ["bash", "-c", HARNESS], capture_output=True, text=True, env=env, check=False
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((self.prefix / "bin/clang").is_symlink(), "temporary link left behind")
        self.result = done.stdout.strip()
        return self.log.read_text().splitlines()

    def test_commands_started_by_the_bootstrap_find_brew(self):
        calls = self.run_steps(sysroot="1")
        self.assertIn(str(self.prefix / "bin/brew"), calls)

    def test_fresh_sysroot_is_installed_with_a_temporary_clang(self):
        calls = self.run_steps()
        self.assertIn("install weegee/p94/steamos-sysroot", calls)

    def test_outdated_sysroot_is_upgraded_although_gcc_is_linked(self):
        (self.prefix / "bin/gcc").symlink_to("../opt/gcc/bin/gcc-16")
        calls = self.run_steps(sysroot="1", outdated="1")
        self.assertIn("upgrade weegee/p94/steamos-sysroot", calls)
        self.assertIn("steamos-sysroot upgraded", self.result)

    def test_current_sysroot_stays(self):
        calls = self.run_steps(sysroot="1")
        self.assertFalse([c for c in calls if c.startswith(("install", "upgrade"))])

    def test_dry_run_names_the_upgrade_and_does_not_run_it(self):
        calls = self.run_steps(sysroot="1", outdated="1", dry_run=True)
        self.assertIn("upgrade steamos-sysroot", self.result)
        self.assertFalse([c for c in calls if c.startswith("upgrade")])

    def test_an_existing_clang_is_kept(self):
        (self.prefix / "bin/clang").write_text("llvm\n")
        self.run_steps()
        self.assertEqual((self.prefix / "bin/clang").read_text(), "llvm\n")


if __name__ == "__main__":
    unittest.main()
