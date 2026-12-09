# Write a formula template

A source project ships its Homebrew formula so that it reaches the tap `weegee/p94`. The example is the test formula
`p94-hello` (`tests/fixtures/p94-hello`).

## Choose location, name and source

The template lives in the source project at `packaging/homebrew/FORMULA.rb`; FORMULA is the name in lowercase with
hyphens. A project may hold several templates. `brew p94-sync` generates `Formula/steamos-*.rb`, and the CI of Weegee/p94
writes the tool formulae: never edit either by hand.

The template holds `tag: "v00000000.00"` and `revision:` with 40 zeros as placeholders. After each release the CI builds
a sanitized source tarball, uploads it to the release `src` of Weegee/p94 and writes `url`, `sha256` and `homepage` into
the tap. Never put `using: :git` on `https` URLs (`brew audit` rejects it).

## Template

```ruby
class P94Hello < Formula
  desc "Test formula of homebrew-p94: Python script with unit and completions"
  homepage "https://github.com/example/p94-hello"
  url "https://github.com/example/p94-hello.git",
      tag:      "v00000000.00",
      revision: "0000000000000000000000000000000000000000"
  license "GPL-3.0-or-later"

  depends_on "make" => :build
  depends_on "python@3.14"

  def install
    python = formula_opt_bin("python@3.14")/"python3.14"
    system "make", "install", "PREFIX=#{prefix}", "PYTHON=#{python}", "RUNTIME_BINDIR=#{opt_bin}"
    (share/"p94-links").install "packaging/homebrew/p94-hello.links"
  end

  def caveats
    <<~EOS
      Link the unit and configuration into your home directory:
        brew p94-link p94-hello
    EOS
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/p94-hello --version")
  end
end
```

`desc` is one sentence with no leading article and no trailing period; `make` is missing from the SteamOS image. `test do`
checks `--version` and one functional probe that needs no network, no files in the home directory and no services.

## Rules

- **Build:** Use `make install PREFIX=#{prefix}` with `DESTDIR` support, so that `makepkg` stays unchanged. Runtime
  paths in installed files point to `opt_bin`, `opt_prefix` or `HOMEBREW_PREFIX`, never to the Cellar (that path holds
  the version). In the Makefile, something like `RUNTIME_BINDIR ?= $(BINDIR)` does this.
- **Python:** Scripts run with the Python of Homebrew. The Makefile has `PYTHON ?= /usr/bin/python3` and uses it to
  replace the shebang line; the formula passes `PYTHON=#{formula_opt_bin("python@3.14")}/python3.14` (`brew style`
  rejects `Formula[...].opt_bin`).
- **Completions:** Install bash completions to `share/bash-completion/completions/COMMAND` and fish completions to
  `share/fish/vendor_completions.d/COMMAND.fish`.
- **Snippets** for interactive shells: `share/p94/bash.d/FORMULA.bash` and `share/fish/vendor_conf.d/FORMULA.fish`; they
  print nothing.
- **Home directory:** `brew p94-link` creates files in the home directory, never the formula. The project ships
  `packaging/homebrew/FORMULA.links` (format: [docs/p94-link.md](../p94-link.md)), and the formula installs it to
  `share/p94-links/`. The setup command of the tool creates configuration in the home directory; the formula ships at
  most a template under `share/FORMULA/`; nothing under `etc` (Homebrew creates `.default` copies there).
- **Units** live under `lib/systemd/user`; `ExecStart` points to the program through the opt path. Enable a unit with
  `enable` in the link list. Do not use `service do`: it would add a second way next to `brew p94-link`.
- **Runtime from the SteamOS mirror:** Packages that exist only there go into a list under `steamos/`
  ([docs/p94-sync.md](../p94-sync.md)); the formula gets `depends_on "weegee/p94/steamos-tools"`. Packages without a
  program (`root = true`) live under `libexec/root`; the example is `steamos-pyside`.

## Check a template

`bin/p94-formula-try` checks the templates of a project, also without a tag. It creates the throwaway tap `p94try/try`,
points the source at the local commit, runs `brew style`, `brew audit`, `brew install --build-from-source`, `brew test`
and `brew p94-link --dry-run`, and cleans up. Commit the template first (the commit is what gets checked).

```bash
bin/p94-formula-try ~/Projects/Linux/PROJECT
```

On SteamOS, `brew style` and `brew audit` cannot build native gems such as json: `brew` resets `PATH` to `/usr/bin:/bin:/usr/sbin:/sbin`, where there is no `gcc`, and `CC` or `HOMEBREW_CC` do not reach that build. When a step stops for that reason, `p94-formula-try` sets the gems up once with `$HOMEBREW_PREFIX/bin` on `PATH` and repeats the step.

Pass `--rev REV` to check another commit and `--keep` to keep the tap (`brew untap p94try/try` removes it).
