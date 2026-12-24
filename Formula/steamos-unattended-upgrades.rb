# The bridge: the last release of the old formula. It depends on supd, installs only the
# program and the two units the old updater runs, and removes itself after the handover.
class SteamosUnattendedUpgrades < Formula
  desc "Hands the device over to steamos-unattended (supd), then removes itself"
  homepage "https://github.com/Weegee/p94"
  url "https://github.com/Weegee/p94/releases/download/src/steamos-unattended-upgrades-20261224.02.tar.gz"
  sha256 "68c88f4e4a414486c58165e83792550dc2c1da1ae56b8a95ddd8c3cf6b652a76"
  license "GPL-3.0-or-later"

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
