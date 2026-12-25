# The bridge: the last release of the old formula. It depends on supd, installs only the
# program and the two units the old updater runs, and removes itself after the handover.
class SteamosUnattendedUpgrades < Formula
  desc "Hands the device over to steamos-unattended (supd), then removes itself"
  homepage "https://github.com/Weegee/p94"
  url "https://github.com/Weegee/p94/releases/download/src/steamos-unattended-upgrades-1.0.0.tar.gz"
  sha256 "904020141a81c8e92668695b75317cd77531293875d4da2d441e453579488d0b"
  license "GPL-3.0-or-later"
  version_scheme 1

  depends_on "make" => :build
  depends_on :linux
  depends_on "weegee/p94/steamos-unattended"

  def install
    system "make", "install-bridge", "PREFIX=#{prefix}", "RUNTIME_BINDIR=#{opt_bin}"
    (share/"p94-links").install "packaging/homebrew/steamos-unattended-upgrades.links"
  end

  test do
    assert_empty shell_output("#{bin}/suu run flatpak-user")
  end
end
