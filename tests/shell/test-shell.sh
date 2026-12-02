#!/usr/bin/env bash
# Tests the shell integration against the real Homebrew: interactive bash and fish, environment.d.
# One line per check: "✓ ..." passed, "✗ ..." failed, "– ..." not checked. Exit 1 on any failure.
set -euo pipefail

PROG=${0##*/}
PREFIX=/home/linuxbrew/.linuxbrew
FAILED=0
# Sha256 of ~/.bash_profile before the integration (index.md AK-5); override for other machines.
BASH_PROFILE_SHA256=${BASH_PROFILE_SHA256:-f4502974771f5c026412c0bb598ae438b2f9f3586f4c72527dd426a648052c74}

pass() { printf '✓ %s\n' "$*"; }
fail() {
    printf '✗ %s\n' "$*"
    FAILED=1
}
skip() { printf '– %s\n' "$*"; }

[[ -x $PREFIX/bin/brew ]] || {
    printf '%s: error: Homebrew is missing at %s; run bin/p94-brew-bootstrap first.\n' "$PROG" "$PREFIX" >&2
    exit 1
}

# run_pty CMD...: run in a pseudo terminal like an ssh login, without carriage returns.
run_pty() {
    script -qec "$*" /dev/null 2>&1 | tr -d '\r'
}

# --- bash ---------------------------------------------------------------------------------------
# shellcheck disable=SC2016 # the inner shell expands the variables
out=$(run_pty 'bash -lic "command -v brew; printf \"PATH=%s\\n\" \"\$PATH\"; complete -p brew >/dev/null && echo brew-completion"') || true
brew_path=$(printf '%s\n' "$out" | grep -m1 '/brew$' || true)
path_line=$(printf '%s\n' "$out" | grep -m1 '^PATH=' || true)
path_value=${path_line#PATH=}

if [[ $brew_path == "$PREFIX/bin/brew" ]]; then
    pass "B1 bash: brew comes from $PREFIX/bin"
else
    fail "B1 bash: brew not found in the prefix (found: ${brew_path:-nothing})"
fi
if [[ $path_value == "$HOME/.local/bin:$PREFIX/bin:$PREFIX/sbin"* ]]; then
    pass "B1 bash: PATH starts with ~/.local/bin, Homebrew bin, sbin"
else
    fail "B1 bash: PATH starts differently: ${path_value:0:120}"
fi
if grep -q '^brew-completion$' <<<"$out"; then
    pass "B1 bash: completion for brew loaded"
else
    fail "B1 bash: no completion for brew (complete -p brew)"
fi

if [[ -d $PREFIX/opt/node@24/bin ]]; then
    IFS=: read -r -a parts <<<"$path_value"
    if [[ ${parts[3]:-} == "$PREFIX/opt/node@24/bin" ]]; then
        pass "B2 bash: node@24 is the fourth PATH entry"
    else
        fail "B2 bash: fourth PATH entry is ${parts[3]:-empty}, expected $PREFIX/opt/node@24/bin"
    fi
else
    skip "B2 node@24 not installed yet (plan 007)"
fi

count=$(printf '%s' "$path_value" | tr ':' '\n' | grep -cx "$PREFIX/bin" || true)
if [[ $count == 1 ]]; then
    pass "B3 bash: $PREFIX/bin appears exactly once in PATH"
else
    fail "B3 bash: $PREFIX/bin appears ${count} times in PATH"
fi

# --- fish ---------------------------------------------------------------------------------------
# shellcheck disable=SC2016 # the inner shell expands the variables
out=$(run_pty 'fish -lic "command -v brew; echo PATH=(string join : \$PATH); printf \"COMP=%s\\n\" \$fish_complete_path"') || true
brew_path=$(printf '%s\n' "$out" | grep -m1 '/brew$' || true)
path_line=$(printf '%s\n' "$out" | grep -m1 '^PATH=' || true)
path_value=${path_line#PATH=}
if [[ $brew_path == "$PREFIX/bin/brew" ]]; then
    pass "F1 fish: brew comes from $PREFIX/bin"
else
    fail "F1 fish: brew not found in the prefix (found: ${brew_path:-nothing})"
fi
if [[ $path_value == "$HOME/.local/bin:$PREFIX/bin"* ]]; then
    pass "F1 fish: PATH starts with ~/.local/bin and Homebrew bin"
else
    fail "F1 fish: PATH starts differently: ${path_value:0:120}"
fi
if [[ -d $PREFIX/share/fish/vendor_completions.d ]]; then
    comp_list=$(printf '%s\n' "$out" | sed -n 's/^COMP=//p')
    first_after=$(printf '%s\n' "$comp_list" | grep -A1 -Fx "$HOME/.config/fish/completions" | sed -n 2p || true)
    if [[ $first_after == "$PREFIX/share/fish/vendor_completions.d" ]]; then
        pass "F1 fish: vendor_completions.d directly follows ~/.config/fish/completions"
    else
        fail "F1 fish: ~/.config/fish/completions is followed by ${first_after:-nothing}"
    fi
else
    skip "F1 fish: $PREFIX/share/fish/vendor_completions.d is missing (no formula with fish completions yet)"
fi

# --- environment.d and login files ---------------------------------------------------------------
gen=/usr/lib/systemd/user-environment-generators/30-systemd-environment-d-generator
want="PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:$PREFIX/bin:$PREFIX/sbin:$PREFIX/opt/node@24/bin"
got=$(env -i HOME="$HOME" PATH=/usr/local/bin:/usr/bin "$gen" | grep '^PATH=' || true)
if [[ $got == "$want" ]]; then
    pass "E1 environment.d: Homebrew comes last in the session PATH"
else
    fail "E1 environment.d: PATH is $got, expected $want"
fi

if [[ $(sha256sum "$HOME/.bash_profile" | cut -d' ' -f1) == "$BASH_PROFILE_SHA256" ]] &&
    [[ -z $(chezmoi diff "$HOME/.bash_profile" 2>/dev/null) ]]; then
    pass "E2 ~/.bash_profile is unchanged and matches chezmoi"
else
    fail "E2 ~/.bash_profile differs from the state before the integration"
fi

skip "S1 not checked: real Plasma and Game Mode session; after the next reboot: systemctl --user show-environment | grep ^PATH="

exit "$FAILED"
