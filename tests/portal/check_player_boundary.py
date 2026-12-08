#!/usr/bin/env python3
"""Exercise the portal wrappers and mutation entry points with engine stand-ins."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def extract(path, signature):
    text = path.read_text(encoding="latin-1")
    start = text.index(signature)
    return text[start:text.index("\n}", start) + 2]


def build_check(source):
    return "\n".join([
        "#include <cassert>\n#include <climits>",
        extract(source / "CvEnums.h", "enum PlayerTypes\n{") + ";",
        """
enum FeatureTypes { NO_FEATURE = -1, PORTAL_FEATURE };
enum { PORTAL_ACTIVE = 1 };
// <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
#include <cstddef>
struct CvCity;
// </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
struct CvPlot {
    bool portal;
    CvPlot() : portal(false) {}
    void setFeatureType(FeatureTypes feature) { portal = (feature == PORTAL_FEATURE); }
    bool isPortal() const { return portal; }
    int getX() const { return 1; }
    int getY() const { return 2; }
};
struct Portal {
    int eStatus;
    PlayerTypes eUser;
    Portal() : eStatus(PORTAL_ACTIVE), eUser(BARBARIAN_PLAYER) {}
};
struct Player {
    int routes;
    Player() : routes(0) {}
    void updateTradeRoutes() { ++routes; }
};
Player players[MAX_PLAYERS];
#define GET_PLAYER(x) (players[x])
struct PortalNetwork {
    PlayerTypes m_eCalibrateNext, lastCalibrated;
    Portal m_portals[1];
    int siteChecks, searches, calibrations;
    PortalNetwork() : m_eCalibrateNext(NO_PLAYER), lastCalibrated(NO_PLAYER),
        siteChecks(0), searches(0), calibrations(0) {}
    FeatureTypes getPortalFeature() const { return PORTAL_FEATURE; }
    bool isValidSite(CvPlot const&, bool force) { ++siteChecks; return force; }
    int findPortal(int, int) { ++searches; return 0; }
    void calibrate(Portal&, PlayerTypes player) { lastCalibrated = player; ++calibrations; }
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    CvCity const* getActiveManagingCity(Portal const&, CvPlot const&, PlayerTypes) const { return NULL; }
    void refreshFeatureAttitude(PlayerTypes, CvPlot const*) const { assert(false); }
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    bool spawnPortal(CvPlot&, PlayerTypes, bool);
    bool recalibrate(CvPlot const&, PlayerTypes);
};
struct CvMap {
    CvPlot plot;
    int lookups;
    CvMap() : lookups(0) {}
    bool isPlot(int x, int y) { ++lookups; return x == 1 && y == 2; }
    CvPlot& getPlot(int x, int y) { assert(isPlot(x, y)); return plot; }
};
struct Globals {
    CvMap map;
    CvMap& getMap() { return map; }
} GC;
struct Game {
    PortalNetwork portals;
    PortalNetwork& getPortals() { return portals; }
};
struct CyGame {
    Game m_kGame;
    bool spawnPortal(int, int, int, bool);
    bool recalibratePortal(int, int, int);
};
""",
        extract(source / "PortalNetwork.cpp", "bool PortalNetwork::spawnPortal("),
        extract(source / "PortalNetwork.cpp", "bool PortalNetwork::recalibrate("),
        extract(source / "CyGame.cpp", "bool CyGame::spawnPortal("),
        extract(source / "CyGame.cpp", "bool CyGame::recalibratePortal("),
        """
int main() {
    CyGame game;
    PortalNetwork& net = game.m_kGame.portals;
    CvPlot& plot = GC.map.plot;
    int const invalid[] = {INT_MIN, -2, MAX_PLAYERS, MAX_PLAYERS + 1, INT_MAX};
    for (unsigned i = 0; i < sizeof(invalid) / sizeof(invalid[0]); ++i) {
        assert(!game.spawnPortal(1, 2, invalid[i], true));
        assert(GC.map.lookups == 0);
        assert(!game.recalibratePortal(1, 2, invalid[i]));
        assert(GC.map.lookups == 0);
    }
    PlayerTypes const nativeInvalid[] = {
        static_cast<PlayerTypes>(-2), MAX_PLAYERS
    };
    for (unsigned i = 0; i < sizeof(nativeInvalid) / sizeof(nativeInvalid[0]); ++i) {
        assert(!net.spawnPortal(plot, nativeInvalid[i], true));
        assert(!net.recalibrate(plot, nativeInvalid[i]));
    }
    assert(!game.spawnPortal(1, 0, NO_PLAYER, true));
    assert(!game.recalibratePortal(1, 0, NO_PLAYER));
    assert(net.siteChecks == 0 && net.searches == 0 && net.calibrations == 0);
    assert(!plot.isPortal() && net.m_eCalibrateNext == NO_PLAYER);
    assert(!game.spawnPortal(1, 2, NO_PLAYER, false));
    assert(!plot.isPortal());
    for (int id = NO_PLAYER; id < MAX_PLAYERS; ++id) {
        assert(game.spawnPortal(1, 2, id, true));
        assert(plot.isPortal() && net.m_eCalibrateNext == NO_PLAYER);
        assert(game.recalibratePortal(1, 2, id));
        assert(net.lastCalibrated == id);
    }
    assert(net.calibrations == 1 + MAX_PLAYERS);
    assert(players[BARBARIAN_PLAYER].routes == 1 + MAX_PLAYERS);
}
"""
    ])


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        Path(__file__).resolve().parents[2] / "CvGameCoreDLL")
    with tempfile.TemporaryDirectory() as scratch:
        program = Path(scratch) / "portal_player_boundary.cpp"
        executable = program.with_suffix("")
        program.write_text(build_check(source))
        subprocess.run(
            [os.environ.get("CXX", "g++"), "-std=c++03", "-pedantic",
             "-Wall", "-Wextra", "-Werror", "-fno-exceptions",
             "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
             str(program), "-o", str(executable)],
            check=True,
        )
        subprocess.run([str(executable)], check=True)
    print("PASS: production portal entry points reject invalid IDs before engine work "
          "and preserve sentinel and valid player behavior.")
