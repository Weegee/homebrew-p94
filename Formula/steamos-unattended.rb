class SteamosUnattended < Formula
  desc "Keeps Flatpak and Homebrew current in the background without disturbing a game"
  homepage "https://github.com/Weegee/p94"
  url "https://github.com/Weegee/p94/releases/download/src/steamos-unattended-upgrades-20261223.01.tar.gz"
  sha256 "74a0ba986145fd04dff21863f339cc96c3e7ddb7a63b533882f8b87e30daa4d1"
  license "GPL-3.0-or-later"

  depends_on "gettext" => :build
  depends_on "make" => :build
  depends_on :linux

  def install
    system "make", "install", "PREFIX=#{prefix}", "RUNTIME_BINDIR=#{opt_bin}"
    (share/"p94-links").install "packaging/homebrew/steamos-unattended.links"
  end

  def caveats
    <<~EOS
      Link the units into your home and start the timer:
        brew p94-link steamos-unattended
        systemctl --user enable --now supd.timer
      Then see what needs you:
        supd status
    EOS
  end

  test do
    assert_match "supd #{version}", shell_output("#{bin}/supd --version")
    assert_match "Commands", shell_output("#{bin}/supd --help")
  end
end
