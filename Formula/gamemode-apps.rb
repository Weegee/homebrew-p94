class GamemodeApps < Formula
  desc "Steam shortcuts for apps in the SteamOS Game Mode, per Steam account"
  homepage "https://github.com/Weegee/p94"
  url "https://github.com/Weegee/p94/releases/download/src/gamemode-apps-1.0.0.tar.gz"
  sha256 "db45bf9809e5775cb17419b082bcde41d4fa4a47c789c4d1e27ba6709d0c51bf"
  license "GPL-3.0-or-later"
  version_scheme 1

  depends_on "gettext" => :build # msgfmt for the German catalog
  depends_on "make" => :build
  depends_on :linux

  # The scripts keep /usr/bin/python3 from the SteamOS image (project rule): the Game Mode hook must not
  # depend on Homebrew's Python. Deviation from the tap's python@3.14 pattern.
  # RUNTIME_APPSD: apps of other projects link their folder into the prefix (share/gamemode-apps/apps.d/ID),
  # not into this keg, so the sync reads the prefix path, which survives upgrades of either keg.
  def install
    system "make", "install", "PREFIX=#{prefix}", "RUNTIME_BINDIR=#{HOMEBREW_PREFIX}/bin",
           "RUNTIME_DATADIR=#{opt_share}/gamemode-apps",
           "RUNTIME_DOCDIR=#{opt_share}/doc/gamemode-apps",
           "RUNTIME_APPSD=#{HOMEBREW_PREFIX}/share/gamemode-apps/apps.d"
    (share/"p94-links").install "packaging/homebrew/gamemode-apps.links"
  end

  def caveats
    <<~EOS
      Link the hook that runs before Steam starts and the mute button into your home:
        brew p94-link gamemode-apps
        systemctl --user start discord-mute-button.service
      The next Steam start in Game Mode creates the shortcuts. YouTube and the web services need this,
      run in Desktop Mode:
        flatpak install --system flathub rocks.shy.VacuumTube com.google.Chrome
      Moving from ~/.local/share/discord-gamemode: #{opt_share}/doc/gamemode-apps/docs/entwicklung/migration.md
    EOS
  end

  test do
    assert_match "gamemode-apps-sync (gamemode-apps) #{version}",
                 shell_output("#{bin}/gamemode-apps-sync --version")
    assert_match "Usage:", shell_output("#{bin}/gamemode-apps-sync --help")
    assert_equal "13699167424669024256\n",
                 shell_output("#{bin}/gamemode-apps-sync --gameid discord")
    assert_path_exists share/"p94-links/gamemode-apps.links"
  end
end
