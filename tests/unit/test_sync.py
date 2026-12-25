import contextlib
import fcntl
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p94brew import sync
from p94brew.cli import CliError
from p94brew.runner import FakeRunner, Result

from .steamos_fixture import desc_text, make_system
from .test_gitsrc import GIT_ENV, commit_file, git, make_repo

TEMPLATE = """\
class P94Demo < Formula
  desc "Demo"
  homepage "https://example.org"
  url "https://github.com/example/p94-demo.git",
      tag:      "v00000000.00",
      revision: "0000000000000000000000000000000000000000"
  license "GPL-3.0-or-later"
end
"""


# Shortened from the output of brew style on SteamOS 3.9.5.
NO_COMPILER_OUTPUT = """Installing json 3.2.0 with native extensions
Gem::Ext::BuildError: ERROR: Failed to build gem native extension.
mkmf.rb:528:in 'MakeMakefile#try_do': The compiler failed to generate an executable file.
(RuntimeError)
You have to install development tools first.
Error: failed to run `/home/linuxbrew/.linuxbrew/Homebrew/vendor/portable-ruby/bin/bundle install`
"""


class SyncFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        # source project with a template and a tag
        self.src = make_repo(self.root / "p94-demo")
        commit_file(self.src, "packaging/homebrew/p94-demo.rb", TEMPLATE)
        git(self.src, "tag", "-a", "-m", "r", "v20261104.01")
        self.commit1 = git(self.src, "rev-parse", "HEAD")
        # the project that is the tap, and the tap clone
        self.proj = make_repo(self.root / "project")
        (self.proj / "Formula").mkdir()
        (self.proj / "Formula/.gitkeep").write_text("")
        (self.proj / "p94-sync.toml").write_text(
            f'[[source]]\nname = "p94-demo"\nurl = "{self.src}"\n\n'
            '[[source]]\nname = "gone"\nurl = "' + str(self.root / "gone") + '"\n\n'
            '[[source]]\nname = "untagged"\nurl = "' + str(self.root / "untagged") + '"\n'
        )
        git(self.proj, "add", "-A")
        git(self.proj, "commit", "-q", "-m", "init")
        self.untagged = make_repo(self.root / "untagged")
        commit_file(self.untagged, "README", "x\n")
        self.tap = self.root / "tap"
        git(self.root, "clone", "-q", str(self.proj), str(self.tap))
        self.cache = self.root / "cache"
        self.environ = {
            **GIT_ENV,
            "XDG_CACHE_HOME": str(self.cache),
            "XDG_RUNTIME_DIR": str(self.root / "run"),
            "HOME": str(self.root),
            "TERM": "dumb",
            "LANG": "de_DE.UTF-8",
            "HOMEBREW_BREW_FILE": "brew",
        }
        (self.root / "run").mkdir()
        self.patch = mock.patch.dict(os.environ, self.environ)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def runner(self, installed=False, audit_fails=False, dry_run=False):
        fake = FakeRunner(passthrough=("git",), dry_run=dry_run)
        fake.add(("brew", "--repository"), Result([], 0, f"{self.tap}\n", ""))
        if installed:
            fake.add(("brew", "list"), Result([], 0, "p94-demo 20261101.01\n", ""))
        else:
            fake.add(("brew", "list"), Result([], 1, "", "Error: No such keg"))
        if audit_fails:
            fake.add(("brew", "audit"), Result([], 1, "p94-demo: * bad desc\n", ""))
        return fake

    def run_sync(self, *argv, **kw):
        system = kw.pop("system", None)
        runner = kw.pop("runner", None) or self.runner(**kw)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync.main(list(argv), runner=runner, system=system)
        return code, out.getvalue(), err.getvalue(), runner

    def project_log(self):
        return git(self.proj, "log", "--format=%s").splitlines()


class SyncTest(SyncFixture):
    def test_new_formula_is_committed_and_tap_fast_forwarded(self):
        code, out, err, runner = self.run_sync()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.project_log()[0], "p94-demo 20261104.01")
        formula = (self.proj / "Formula/p94-demo.rb").read_text()
        self.assertIn(f'url "{self.src}"', formula)
        self.assertIn("using:    :git", formula)
        self.assertIn('tag:      "v20261104.01"', formula)
        self.assertIn(f'revision: "{self.commit1}"', formula)
        self.assertEqual((self.tap / "Formula/p94-demo.rb").read_text(), formula)
        self.assertEqual(git(self.tap, "status", "--porcelain"), "")
        self.assertIn(["brew", "style", "--formula", "weegee/p94/p94-demo"], runner.calls)
        self.assertIn(["brew", "audit", "--formula", "weegee/p94/p94-demo"], runner.calls)
        row = [line.split() for line in out.splitlines() if line.startswith("p94-demo")][0]
        self.assertEqual(row, ["p94-demo", "p94-demo", "-", "20261104.01", "new"])
        self.assertIn("not installed; install with: brew install", err)

    def test_second_run_is_current(self):
        self.run_sync()
        git(self.tap, "pull", "-q", "--ff-only")
        code, out, _, _ = self.run_sync()
        self.assertEqual(code, 0)
        self.assertIn("current", out)
        self.assertEqual(len([m for m in self.project_log() if m.startswith("p94-demo")]), 1)

    def test_new_tag_updates_formula(self):
        self.run_sync()
        commit_file(self.src, "packaging/homebrew/p94-demo.rb", TEMPLATE + "# v2\n")
        git(self.src, "tag", "v20261105.01")
        code, out, _, _ = self.run_sync()
        self.assertEqual(code, 0)
        self.assertEqual(self.project_log()[0], "p94-demo 20261105.01")
        self.assertIn("20261104.01", out)
        self.assertIn("20261105.01", out)
        self.assertIn("updated", out)

    def test_audit_failure_leaves_no_commit_and_no_file(self):
        code, out, err, _ = self.run_sync(audit_fails=True)
        self.assertEqual(code, 1)
        self.assertEqual(self.project_log(), ["init"])
        self.assertFalse((self.tap / "Formula/p94-demo.rb").exists())
        self.assertFalse((self.proj / "Formula/p94-demo.rb").exists())
        self.assertIn("error: style or audit reports findings", out)
        self.assertIn("bad desc", err)

    def test_check_is_skipped_when_gems_need_a_compiler(self):
        runner = self.runner()
        runner.add(("brew", "style"), Result([], 1, "", NO_COMPILER_OUTPUT))
        code, out, err, _ = self.run_sync(runner=runner)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.project_log()[0], "p94-demo 20261104.01")
        self.assertEqual(git(self.tap, "status", "--porcelain"), "")
        self.assertEqual(err.count("formula check skipped"), 1)
        self.assertIn("details: brew install-bundler-gems --add-groups=audit,style", err)
        self.assertNotIn("CI checks", err)  # CI covers only the mirror formulae
        self.assertNotIn("Gem::Ext::BuildError", err)
        self.assertNotIn(["brew", "audit", "--formula", "weegee/p94/p94-demo"], runner.calls)

    def test_check_is_skipped_for_the_older_message_and_a_compile_error(self):
        older = NO_COMPILER_OUTPUT.replace("install`", "install`!")
        compile_error = (
            "Gem::Ext::BuildError: ERROR: Failed to build gem native extension.\n"
            "An error occurred while installing json (3.2.0), and Bundler cannot continue.\n"
            "Error: failed to run `/x/bin/bundle install`\n"
        )
        for output in (older, compile_error):
            with self.subTest(output=output):
                runner = self.runner(dry_run=False)
                runner.add(("brew", "style"), Result([], 1, "", output))
                info = sync.TapInfo("weegee/p94", self.tap, self.proj, "main")
                self.assertTrue(sync.verify(info, "p94-demo", TEMPLATE, runner, mock.Mock()))
                self.assertTrue(info.check_unavailable)

    def test_failed_gem_setup_for_another_reason_stays_an_error(self):
        runner = self.runner()
        output = "Could not reach rubygems.org\nError: failed to run `/x/bin/bundle install`\n"
        runner.add(("brew", "style"), Result([], 1, "", output))
        code, out, err, _ = self.run_sync(runner=runner)
        self.assertEqual(code, 1)
        self.assertEqual(self.project_log(), ["init"])
        self.assertNotIn("formula check skipped", err)

    def test_missing_source_and_untagged_source_are_skipped(self):
        code, out, _, _ = self.run_sync()
        self.assertEqual(code, 0)
        self.assertIn("skipped: repository not found", out)
        self.assertIn("skipped: no tag vYYYYMMDD.NN", out)

    def test_tag_without_template(self):
        commit_file(self.untagged, "README", "y\n")
        git(self.untagged, "tag", "v20261104.01")
        code, out, _, _ = self.run_sync()
        self.assertEqual(code, 0)
        self.assertIn("skipped: no template in v20261104.01", out)

    def test_uncommitted_formula_changes_in_project(self):
        (self.proj / "Formula/other.rb").write_text("# draft\n")
        with self.assertRaises(CliError) as ctx:
            self.run_sync()
        self.assertIn("has uncommitted changes", str(ctx.exception))

    def test_brew_outside_path_is_called_by_its_file(self):
        brew = "/elsewhere/bin/brew"
        fake = FakeRunner(passthrough=("git",))
        fake.add((brew, "--repository"), Result([], 0, f"{self.tap}\n", ""))
        with mock.patch.dict(os.environ, {"HOMEBREW_BREW_FILE": brew}):
            code, _, err, runner = self.run_sync(runner=fake)
        self.assertEqual(code, 0, err)
        self.assertFalse(any(c[0] == "brew" for c in runner.calls))

    def test_no_git_identity_commits_with_a_placeholder_and_writes_no_config(self):
        # useConfigOnly stops git from guessing an identity from the host name
        fresh = {
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_1": "user.useConfigOnly",
            "GIT_CONFIG_VALUE_1": "true",
        }
        config = (self.proj / ".git/config").read_text()
        with mock.patch.dict(os.environ, fresh):
            for name in [n for n in os.environ if n.startswith(("GIT_AUTHOR", "GIT_COMMITTER"))]:
                del os.environ[name]
            code, _, err, runner = self.run_sync(runner=self.runner())
        self.assertEqual(code, 0, err)
        commit_env = runner.envs[[c[3:4] for c in runner.calls].index(["commit"])]
        self.assertEqual(commit_env["GIT_COMMITTER_EMAIL"], "p94-sync@homebrew.invalid")
        author = git(self.proj, "log", "-1", "--format=%an <%ae>")
        self.assertEqual(author, "brew p94-sync <p94-sync@homebrew.invalid>")
        self.assertEqual(err.count("p94-sync@homebrew.invalid"), 1)
        self.assertEqual((self.proj / ".git/config").read_text(), config)

    def test_configured_identity_is_used_unchanged(self):
        _, _, err, _ = self.run_sync()
        self.assertEqual(git(self.proj, "log", "-1", "--format=%ae"), "t@example.org")
        self.assertNotIn("homebrew.invalid", err)

    def test_rerun_before_a_push_needs_no_second_commit(self):
        # the tap follows another repository, so it does not get the commit of the project
        published = self.root / "published"
        git(self.root, "clone", "-q", "--bare", str(self.proj), str(published))
        git(self.tap, "remote", "set-url", "origin", str(published))
        with mock.patch.dict(os.environ, {"P94_TAP_PROJECT": str(self.proj)}):
            self.assertEqual(self.run_sync()[0], 0)
            code, _, err, _ = self.run_sync()
        self.assertEqual(code, 0, err)
        self.assertEqual(self.project_log(), ["p94-demo 20261104.01", "init"])

    def test_wrong_branch_in_project(self):
        git(self.proj, "switch", "-q", "-c", "other")
        with self.assertRaises(CliError) as ctx:
            self.run_sync()
        self.assertIn("is on branch other", str(ctx.exception))

    def test_dry_run_writes_nothing(self):
        code, out, _, runner = self.run_sync("--dry-run", dry_run=True)
        self.assertEqual(code, 0)
        self.assertIn("would add", out)
        self.assertEqual(self.project_log(), ["init"])
        self.assertFalse((self.tap / "Formula/p94-demo.rb").exists())
        self.assertFalse(any(c[:2] == ["brew", "upgrade"] for c in runner.calls))

    def test_dry_run_tolerates_dirty_project(self):
        (self.proj / "Formula/other.rb").write_text("# draft\n")
        code, _, _, _ = self.run_sync("--dry-run", dry_run=True)
        self.assertEqual(code, 0)

    def test_installed_formula_is_upgraded(self):
        _, _, err, runner = self.run_sync(installed=True)
        self.assertIn(["brew", "upgrade", "weegee/p94/p94-demo"], runner.calls)
        self.assertIn("Next step: brew p94-link", err)

    def test_no_upgrade(self):
        _, _, _, runner = self.run_sync("--no-upgrade", installed=True)
        self.assertFalse(any(c[:2] == ["brew", "upgrade"] for c in runner.calls))

    def test_source_filter(self):
        code, out, _, _ = self.run_sync("p94-demo")
        self.assertEqual(code, 0)
        self.assertNotIn("untagged", out)
        self.assertNotIn("gone", out)

    def test_lock_held(self):
        path = Path(self.root / "run" / "p94-sync.lock")
        with open(path, "w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            with self.assertRaises(CliError) as ctx:
                self.run_sync()
        self.assertIn("already running", str(ctx.exception))


SYSROOT_LIST = """\
formula = "steamos-sysroot"
desc = "C library and kernel headers from SteamOS"
gcc_links = true

[[package]]
name = "glibc"
headers = true

[[package]]
name = "linux-api-headers"
headers = true
"""

TOOLS_LIST = """\
formula = "steamos-tools"
desc = "Tools from the SteamOS mirror"

[[package]]
name = "ethtool"
bin = ["ethtool"]
test = ["ethtool", "--version"]
"""


class SteamosSyncTest(SyncFixture):
    def setUp(self):
        super().setUp()
        (self.proj / "steamos").mkdir()
        (self.proj / "steamos/steamos-sysroot.toml").write_text(SYSROOT_LIST)
        (self.proj / "steamos/steamos-tools.toml").write_text(TOOLS_LIST)
        config = (self.proj / "p94-sync.toml").read_text()
        config += (
            '\n[steamos]\nlists = ["steamos/steamos-sysroot.toml", "steamos/steamos-tools.toml"]\n'
        )
        (self.proj / "p94-sync.toml").write_text(config)
        git(self.proj, "add", "-A")
        git(self.proj, "commit", "-q", "-m", "lists")
        git(self.tap, "pull", "-q", "--ff-only")
        self.system = self.make_system()

    def make_system(self, glibc_local="2.43-1"):
        sync_dbs = {
            "core-3.9": [
                desc_text("glibc", "2.43-1", sha="a" * 64, depends=["linux-api-headers"]),
                desc_text("linux-api-headers", "7.1-1", sha="b" * 64),
            ],
            "extra-3.9": [
                desc_text("ethtool", "1:7.1-1", sha="c" * 64, depends=["glibc", "libmnl"])
            ],
        }
        local = [
            desc_text("glibc", glibc_local),
            desc_text("linux-api-headers", "7.1-1"),
            desc_text("libmnl", "1.0.5-2"),
        ]
        return make_system(self.root / "sys", sync_dbs, local)

    def test_steamos_only_creates_both_formulae(self):
        code, out, err, runner = self.run_sync("--steamos-only", system=self.system)
        self.assertEqual(code, 0, err)
        subjects = self.project_log()
        self.assertIn("steamos-sysroot 20261023.100", subjects)
        self.assertIn("steamos-tools 20261023.100", subjects)
        text = (self.tap / "Formula/steamos-sysroot.rb").read_text()
        self.assertIn("class SteamosSysroot < Formula", text)
        self.assertEqual(text.count("using: :nounzip"), 2)
        self.assertFalse(any(c[:2] == ["git", "ls-remote"] for c in runner.calls))
        self.assertIn("steamos/steamos-sysroot.toml", out)
        self.assertIn("new", out)
        self.assertIn(["brew", "style", "--formula", "weegee/p94/steamos-tools"], runner.calls)

    def test_check_skip_is_reported_once_for_two_formulae(self):
        runner = self.runner()
        runner.add(("brew", "style"), Result([], 1, "", NO_COMPILER_OUTPUT))
        code, _, err, _ = self.run_sync("--steamos-only", system=self.system, runner=runner)
        self.assertEqual(code, 0, err)
        subjects = self.project_log()
        self.assertIn("steamos-sysroot 20261023.100", subjects)
        self.assertIn("steamos-tools 20261023.100", subjects)
        self.assertEqual(err.count("formula check skipped"), 1)
        self.assertEqual(err.count("CI checks the mirror formulae"), 1)
        self.assertEqual(len([c for c in runner.calls if c[:2] == ["brew", "style"]]), 1)

    def test_ci_is_named_when_a_source_formula_was_skipped_first(self):
        runner = self.runner()
        runner.add(("brew", "style"), Result([], 1, "", NO_COMPILER_OUTPUT))
        code, _, err, _ = self.run_sync(system=self.system, runner=runner)
        self.assertEqual(code, 0, err)
        self.assertEqual(err.count("formula check skipped"), 1)
        self.assertEqual(err.count("CI checks the mirror formulae"), 1)

    def test_second_run_is_current(self):
        self.run_sync("--steamos-only", system=self.system)
        git(self.tap, "pull", "-q", "--ff-only")
        code, out, _, _ = self.run_sync("--steamos-only", system=self.system)
        self.assertEqual(code, 0)
        self.assertEqual(out.count("current"), 2)

    def test_dry_run(self):
        code, out, _, _ = self.run_sync(
            "--steamos-only", "--dry-run", system=self.system, dry_run=True
        )
        self.assertEqual(code, 0)
        self.assertEqual(out.count("would add"), 2)
        self.assertEqual(git(self.proj, "log", "--format=%s").splitlines()[0], "lists")

    def test_no_steamos_skips_the_lists(self):
        _, out, _, _ = self.run_sync("--no-steamos")
        self.assertNotIn("steamos-", out)

    def test_default_run_does_both(self):
        code, out, _, _ = self.run_sync(system=self.system)
        self.assertEqual(code, 0)
        self.assertIn("p94-demo", out)
        self.assertIn("steamos-tools", out)

    def test_flags_exclude_each_other(self):
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
            self.run_sync("--steamos-only", "--no-steamos", system=self.system)
        self.assertEqual(ctx.exception.code, 2)

    def test_version_conflict_is_an_error_row(self):
        system = self.make_system(glibc_local="2.42-1")
        code, out, _, _ = self.run_sync("--steamos-only", system=system)
        self.assertEqual(code, 1)
        self.assertIn("error: glibc: the package database has 2.43-1, the system has 2.42-1", out)
        self.assertFalse((self.tap / "Formula/steamos-sysroot.rb").exists())


class ProjectDirTest(SyncFixture):
    """The tap's origin is a URL, so the project dir comes from elsewhere."""

    def setUp(self):
        super().setUp()
        git(self.tap, "remote", "set-url", "origin", "https://github.com/weegee/homebrew-p94")
        os.environ.pop(sync.PROJECT_ENV, None)

    def test_env_names_the_project(self):
        with mock.patch.dict(os.environ, {sync.PROJECT_ENV: str(self.proj)}):
            info = sync.tap_info("weegee/p94", self.runner())
        self.assertEqual(info.source_repo, self.proj)
        self.assertEqual(info.path, self.tap)

    def test_default_dir_is_used_when_it_is_a_repo(self):
        default = self.root / sync.PROJECT_DEFAULT
        default.parent.mkdir(parents=True)
        git(self.root, "clone", "-q", str(self.proj), str(default))
        info = sync.tap_info("weegee/p94", self.runner())
        self.assertEqual(info.source_repo, default)

    def test_url_origin_without_project_is_an_error(self):
        with self.assertRaises(CliError) as ctx:
            sync.tap_info("weegee/p94", self.runner())
        text = str(ctx.exception)
        self.assertIn("origin is https://github.com/weegee/homebrew-p94", text)
        self.assertIn(f"export {sync.PROJECT_ENV}=PATH", text)

    def test_env_without_repo_is_an_error(self):
        with mock.patch.dict(os.environ, {sync.PROJECT_ENV: str(self.root / "nowhere")}):
            with self.assertRaises(CliError) as ctx:
                sync.tap_info("weegee/p94", self.runner())
        self.assertIn("is not a Git repository", str(ctx.exception))

    def test_steamos_only_config_runs_without_sources(self):
        (self.tap / "p94-sync.toml").write_text("[steamos]\nlists = []\n")
        with mock.patch.dict(os.environ, {sync.PROJECT_ENV: str(self.proj)}):
            code, _, err, _ = self.run_sync()
        self.assertEqual(code, 0, err)


class ConfigTest(unittest.TestCase):
    def load(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p94-sync.toml"
            path.write_text(text)
            return sync.load_config(path)

    def test_source_and_lists(self):
        sources, lists = self.load(
            '[[source]]\nname = "a"\nurl = "https://example.org/a.git"\n'
            '[steamos]\nlists = ["x.toml"]\n'
        )
        self.assertEqual(sources[0].url, "https://example.org/a.git")
        self.assertEqual(lists, ["x.toml"])

    def test_no_sources_is_fine(self):
        sources, lists = self.load('[steamos]\nlists = ["x.toml"]\n')
        self.assertEqual(sources, [])
        self.assertEqual(lists, ["x.toml"])

    def test_source_without_url(self):
        with self.assertRaises(CliError) as ctx:
            self.load('[[source]]\nname = "a"\n')
        self.assertIn("[[source]] a without url", str(ctx.exception))

    def test_unknown_key(self):
        with self.assertRaises(CliError) as ctx:
            self.load('[[source]]\nname = "a"\nbogus = 1\n')
        self.assertIn("unknown key 'bogus' in [[source]] a", str(ctx.exception))

    def test_repo_file_parses(self):
        root = Path(__file__).resolve().parents[2]
        sources, lists = sync.load_config(root / "p94-sync.toml")
        self.assertEqual(sources, [])
        self.assertEqual(len(lists), 3)


if __name__ == "__main__":
    unittest.main()
