class SteamosUnattended < Formula
  desc "Keeps Flatpak and Homebrew current in the background without disturbing a game"
  homepage "https://github.com/Weegee/p94"
  url "https://github.com/Weegee/p94/releases/download/src/steamos-unattended-upgrades-1.0.0.tar.gz"
  sha256 "904020141a81c8e92668695b75317cd77531293875d4da2d441e453579488d0b"
  license "GPL-3.0-or-later"
  version_scheme 1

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
