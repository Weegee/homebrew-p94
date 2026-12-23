"""Gems of ``brew style`` and ``brew audit``: spot a missing compiler and set the gems up anyway.

Homebrew resets ``PATH`` to ``/usr/bin:/bin:/usr/sbin:/sbin`` (``bin/brew``) before it runs
``bundle install``. SteamOS has no ``/usr/bin/gcc``, so ``mkmf`` cannot build native gems such as
json, although the compiler of the tap sits in ``$HOMEBREW_PREFIX/bin``. Neither ``CC`` nor
``HOMEBREW_CC`` reaches that build; only ``PATH`` does. ``brew ruby`` runs inside brew, so it can
extend ``PATH`` before it calls the same function as ``brew style``.
"""

from __future__ import annotations

from .runner import Runner

# Output of Homebrew when it cannot set up the gems of ``brew style`` and ``brew audit``
# (``utils/gem_setup.rb``: "failed to run `.../bundle install`"; older releases added "!").
GEM_SETUP_FAILED = "bundle install`"
BUILD_FAILED = "Failed to build gem native extension"
NO_COMPILER = (
    "The compiler failed to generate an executable file",
    "You have to install development tools first",
)

# Gem groups that each command installs (Homebrew ``dev-cmd/style.rb`` and ``dev-cmd/audit.rb``).
GEM_GROUPS = {"style": ["style"], "audit": ["audit", "ast", "style"]}

# Ruby run by ``brew ruby -e``: the same call as ``brew style``, with the prefix on PATH.
_SETUP_RUBY = (
    'ENV["PATH"] = [ENV.fetch("PATH"), File.join(HOMEBREW_PREFIX, "bin")].join(":"); '
    "Utils::GemSetup.install_bundler_gems!(groups: %s)"
)


def lacks_compiler(text: str) -> bool:
    """True if the command never ran because its gems need a compiler, so there are no findings."""
    flat = " ".join(text.split())
    return GEM_SETUP_FAILED in flat and any(marker in flat for marker in NO_COMPILER)


def cannot_build(text: str) -> bool:
    """True if building the gems failed, for lack of a compiler or with a compile error."""
    flat = " ".join(text.split())
    return lacks_compiler(text) or (GEM_SETUP_FAILED in flat and BUILD_FAILED in flat)


def setup_with_prefix_path(brew: str, command: str, runner: Runner) -> tuple[bool, str]:
    """Build the gems of ``brew COMMAND`` with the compiler from the Homebrew prefix on PATH.

    Returns whether it worked and the last lines of the output for a message.
    """
    groups = "[" + ", ".join(f'"{name}"' for name in GEM_GROUPS[command]) + "]"
    result = runner.run([brew, "ruby", "-e", _SETUP_RUBY % groups])
    text = (result.stdout + "\n" + result.stderr).strip()
    return result.returncode == 0, "\n".join(text.splitlines()[-4:])
