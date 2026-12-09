class SteamosUnattendedUpgrades < Formula
  desc "Automatic updates for SteamOS, Homebrew and Flatpak with a status display"
  homepage "https://github.com/Weegee/p94"
  url "https://github.com/Weegee/p94/releases/download/src/steamos-unattended-upgrades-20261209.01.tar.gz"
  sha256 "183f389980ff95c8d5a546b39222602f4aba713d0199273e8b90c019e0c9ad55"
  license "GPL-3.0-or-later"

  depends_on "gettext" => :build
  depends_on "make" => :build
  depends_on :linux
  depends_on "weegee/p94/steamos-pyside"

  def install
    system "make", "install", "PREFIX=#{prefix}", "RUNTIME_BINDIR=#{opt_bin}", "BREW_PREFIX=#{HOMEBREW_PREFIX}"
    (share/"p94-links").install "packaging/homebrew/steamos-unattended-upgrades.links"
  end

  def caveats
    <<~EOS
      Link units, autostart, menu entry and icons into your home:
        brew p94-link steamos-unattended-upgrades
      Set up the system part for SteamOS and system-wide Flatpaks once:
        sudo #{HOMEBREW_PREFIX}/bin/suu setup
      After an upgrade suu tells you when the system part is outdated; then run setup again.
      gamemode-apps (20261109.06 or later) creates the Steam shortcut for Game Mode. Install it first:
        brew install weegee/p94/gamemode-apps
      Update an older version with brew upgrade gamemode-apps. If Homebrew then reports
      a conflict on bin/suu-gamemode, link again:
        brew link steamos-unattended-upgrades
    EOS
  end

  test do
    assert_match "suu #{version}", shell_output("#{bin}/suu --version")
    assert_match "Commands:", shell_output("#{bin}/suu --help")
    assert_match "suu-gui (suu) #{version}", shell_output("#{bin}/suu-gui --version")
    assert_path_exists share/"suu/system"
  end
end
