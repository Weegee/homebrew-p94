# Set up the compiler: `brew p94-toolchain`

Deutsch: [de/p94-toolchain.md](de/p94-toolchain.md)

SteamOS ships neither a compiler nor C headers. The toolchain consists of Homebrew's `gcc`, the formula
`steamos-sysroot` (headers from the SteamOS packages) and this command, which writes the specs file, the crt links and the
clang configuration. `p94-brew-bootstrap` does all of this in step 6; to do it by hand:

1. Install gcc and pin it, so that `brew upgrade` does not replace it without this setup:

   ```bash
   brew install --skip-post-install gcc
   brew pin gcc
   ```

2. Install the sysroot. Homebrew refuses source installs while `bin/clang` is missing; create a link for the duration and
   remove it afterwards (replace `16` with the major version of gcc). `brew upgrade steamos-sysroot` needs the same link:

   ```bash
   ln -s ../opt/gcc/bin/gcc-16 /home/linuxbrew/.linuxbrew/bin/clang
   brew install weegee/p94/steamos-sysroot
   rm /home/linuxbrew/.linuxbrew/bin/clang
   ```

3. Install clang and set everything up:

   ```bash
   brew install llvm
   brew p94-toolchain setup
   ```

`setup` ends with a check; below each `✗` the command that fixes it is listed.
Expected: only `✓` lines and, last, `✓ Toolchain ready`.

## After a SteamOS update

Check the headers with `brew p94-toolchain check`. If they no longer match, run
`bin/p94-brew-bootstrap --tap-from-project` in the project folder: it renews the formulas from this system, even if the
formulas on GitHub are older, and upgrades `steamos-sysroot`. Update gcc with `brew p94-toolchain gcc-upgrade` instead of `brew upgrade gcc`; `--dry-run` shows the
steps first. `gcc-upgrade` is tested only as a dry run and with stand-ins, not on a real gcc major version change.

clang builds C programs; C++ with `clang++` is not tested (the libstdc++ headers are missing, as of 2026-11-04).
