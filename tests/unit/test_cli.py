import contextlib
import io
import unittest
from unittest import mock

from p94brew import cli


class Tty(io.StringIO):
    def __init__(self, tty: bool) -> None:
        super().__init__()
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


UTF8 = {"LANG": "de_DE.UTF-8"}


class UseColorTest(unittest.TestCase):
    def test_choice_always_beats_no_color(self):
        self.assertTrue(cli.use_color(Tty(False), "always", {"NO_COLOR": "1"}))

    def test_choice_never_beats_force_color(self):
        self.assertFalse(cli.use_color(Tty(True), "never", {"FORCE_COLOR": "1"}))

    def test_no_color_beats_force_color(self):
        self.assertFalse(cli.use_color(Tty(True), "auto", {"NO_COLOR": "1", "FORCE_COLOR": "1"}))

    def test_homebrew_no_color(self):
        self.assertFalse(cli.use_color(Tty(True), "auto", {"HOMEBREW_NO_COLOR": "1", "TERM": "x"}))

    def test_force_color_without_tty(self):
        self.assertTrue(cli.use_color(Tty(False), "auto", {"FORCE_COLOR": "1", "TERM": "dumb"}))

    def test_force_color_zero_is_ignored(self):
        self.assertFalse(cli.use_color(Tty(False), "auto", {"FORCE_COLOR": "0", "TERM": "xterm"}))

    def test_dumb_terminal(self):
        self.assertFalse(cli.use_color(Tty(True), "auto", {"TERM": "dumb"}))

    def test_missing_term(self):
        self.assertFalse(cli.use_color(Tty(True), "auto", {}))

    def test_terminal(self):
        self.assertTrue(cli.use_color(Tty(True), "auto", {"TERM": "xterm-256color"}))

    def test_pipe(self):
        self.assertFalse(cli.use_color(Tty(False), "auto", {"TERM": "xterm-256color"}))


class Utf8Test(unittest.TestCase):
    def test_utf8(self):
        self.assertTrue(cli.utf8_ok({"LANG": "de_DE.UTF-8"}))

    def test_c_locale(self):
        self.assertFalse(cli.utf8_ok({"LANG": "C"}))

    def test_homebrew_copy(self):
        self.assertTrue(cli.utf8_ok({"HOMEBREW_LC_ALL": "C.UTF-8"}))

    def test_first_set_wins(self):
        self.assertFalse(cli.utf8_ok({"LC_ALL": "C", "LANG": "de_DE.UTF-8"}))

    def test_nothing_set(self):
        self.assertFalse(cli.utf8_ok({}))


class OutputTest(unittest.TestCase):
    def make(self, env=None, **kw):
        out, err = Tty(False), Tty(False)
        return cli.Output("p94-test", env=env or UTF8, out=out, err=err, **kw), out, err

    def test_error_plain(self):
        o, out, err = self.make()
        o.error("broken")
        self.assertEqual(err.getvalue(), "p94-test: error: broken\n")
        self.assertEqual(out.getvalue(), "")

    def test_error_colored(self):
        o, _, err = self.make(color="always")
        o.error("broken")
        self.assertIn("\033[31merror:\033[0m", err.getvalue())

    def test_warn(self):
        o, _, err = self.make()
        o.warn("careful")
        self.assertEqual(err.getvalue(), "p94-test: warning: careful\n")

    def test_check_utf8(self):
        o, out, _ = self.make()
        o.check(True, "a")
        self.assertTrue(out.getvalue().startswith("✓ a"))

    def test_check_ascii(self):
        o, out, _ = self.make(env={"LANG": "C"})
        o.check(True, "a")
        o.check(False, "b", "Remedy")
        o.check(None, "c")
        self.assertEqual(out.getvalue(), "OK a\nERROR b\n  Remedy\nWARNING c\n")

    def test_quiet_hides_notes(self):
        o, _, err = self.make(quiet=True)
        o.note("x")
        o.info("y")
        o.error("z")
        self.assertEqual(err.getvalue(), "p94-test: error: z\n")

    def test_detail_needs_verbose(self):
        o, _, err = self.make()
        o.detail("a")
        self.assertEqual(err.getvalue(), "")
        o2, _, err2 = self.make(verbose=1)
        o2.detail("a")
        self.assertEqual(err2.getvalue(), "a\n")

    def test_table(self):
        o, out, _ = self.make()
        o.table(["A", "BB"], [["xxx", "1"], ["y", "22"]])
        self.assertEqual(out.getvalue(), "A    BB\nxxx  1\ny    22\n")


class HelpWidthTest(unittest.TestCase):
    def render(self, columns):
        parser = cli.make_parser(
            "prog",
            "A long description that goes far beyond the width and gets wrapped.",
            epilog="Examples:\n  prog --a-very-long-option VALUE --another-option VALUE2 END",
        )
        with mock.patch.dict("os.environ", {"COLUMNS": str(columns)}):
            return parser.format_help()

    def test_wraps_description_and_epilog_at_columns(self):
        text = self.render(40)
        self.assertLessEqual(max(len(line) for line in text.splitlines()), 40)
        self.assertIn("Examples:\n  prog --a-very-long-option", text)

    def test_keeps_short_lines(self):
        text = self.render(200)
        self.assertIn(
            "Examples:\n  prog --a-very-long-option VALUE --another-option VALUE2 END", text
        )


class MiscTest(unittest.TestCase):
    def test_parser_unknown_option(self):
        parser = cli.make_parser("p94-test", "Test")
        cli.add_common_options(parser, "1")
        err = io.StringIO()
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stderr(err):
                parser.parse_args(["--nope"])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("p94-test: error: unknown option: --nope", err.getvalue())
        self.assertIn("Help: p94-test --help", err.getvalue())

    def _help(self, *argv):
        parser = cli.make_parser("p94-test", "Test", details="More details here.")
        cli.add_common_options(parser, "1")
        out = io.StringIO()
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stdout(out):
                parser.parse_args(list(argv))
        self.assertEqual(ctx.exception.code, 0)
        return out.getvalue()

    def test_help_short_and_all(self):
        short = self._help("--help")
        self.assertEqual(short, self._help("-h"))
        self.assertNotIn("More details here.", short)
        self.assertIn("p94-test --help all", short)
        full = self._help("--help", "all")
        self.assertTrue(full.startswith(short))
        self.assertIn("Details:\nMore details here.", full)

    def test_parser_invalid_choice(self):
        parser = cli.make_parser("p94-test", "Test")
        parser.add_argument("command", choices=("check", "setup"), metavar="check|setup")
        err = io.StringIO()
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(err):
                parser.parse_args(["bogus"])
        self.assertIn(
            "p94-test: error: invalid value 'bogus' for check|setup; allowed: check, setup",
            err.getvalue(),
        )

    def test_parser_usage_prefix(self):
        parser = cli.make_parser("p94-test", "Test")
        self.assertTrue(parser.format_usage().startswith("Usage: "))

    def test_parser_accepts_common_options(self):
        parser = cli.make_parser("p94-test", "Test")
        cli.add_common_options(parser, "1")
        args = parser.parse_args(["-q", "-vv", "--color", "never"])
        self.assertTrue(args.quiet)
        self.assertEqual(args.verbose, 2)
        self.assertEqual(args.color, "never")


if __name__ == "__main__":
    unittest.main()
