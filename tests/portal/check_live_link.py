#!/usr/bin/env python3
"""Exercise the actual Portal Mist link queries with map and city stand-ins."""
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCE = (ROOT / "CvGameCoreDLL" / "PortalNetwork.cpp").read_text()


def method(signature):
    start = SOURCE.index(signature)
    return SOURCE[start:SOURCE.index("\n}", start) + 2]


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <vector>
using std::size_t;

enum PlayerTypes { NO_PLAYER = -1, FIRST, SECOND };
enum Status { PORTAL_ACTIVE, PORTAL_BLOCKED };
// <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
enum PortalWorldTypes { NO_PORTALWORLD = -1, WORLD };
// </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
struct CvPlot {
    PlayerTypes owner;
    bool mist, enemy;
    int group;
    PlayerTypes getOwner() const { return owner; }
    bool isPortal() const { return mist; }
    bool isVisibleEnemyUnit(PlayerTypes) const { return enemy; }
    CvPlot const* getPlotGroup(PlayerTypes) const { return group < 0 ? NULL : this; }
    bool isSamePlotGroup(CvPlot const& p, PlayerTypes) const { return group == p.group; }
};

struct CvCity {
    CvPlot plot;
    PlayerTypes owner;
    bool disorder;
    int id;
    bool isDisorder() const { return disorder; }
    int getID() const { return id; }
    PlayerTypes getOwner() const { return owner; }
    CvPlot const& getPlot() const { return plot; }
    bool isConnectedTo(CvCity const& c) const { return plot.group == c.plot.group; }
    // <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    int ordinaryProfit, cachedProfit, refreshes, assignments;
    void updateTradeYields(bool assignRoutes = false);
};

// Only the existing-slot yield update may run before accounting.
struct CvPlayer {
    PlayerTypes id;
    std::vector<CvCity*> cities;
    PlayerTypes getID() const { return id; }
};
#define FOR_EACH_CITY_VAR(name, player) \
    for (std::vector<CvCity*>::iterator it = (player).cities.begin(); \
         it != (player).cities.end(); ++it) \
        for (CvCity* name = *it; name != NULL; name = NULL)
// </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>

struct Map {
    CvPlot tiles[2];
    CvPlot const& getPlot(int x, int) const { return tiles[x]; }
};

struct Global {
    Map map;
    Map const& getMap() const { return map; }
    int getDefineINT(char const*, int d) const { return d; }
} GC;
int range(int i, int lo, int hi) { return std::min(hi, std::max(lo, i)); }

struct PortalNetwork {
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    struct Portal { int iX, iY; Status eStatus; PlayerTypes eUser; PortalWorldTypes eWorld; };
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    std::vector<Portal> m_portals;
    CvCity const* manager;
    bool m_bSourcePresent, tech;
    // <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    bool isSourcePresent() const { return m_bSourcePresent; }
    // </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    CvCity const* getManagingCity(Portal const&) const { return manager; }
    CvCity const* getActiveManagingCity(Portal const&, CvPlot const&, PlayerTypes) const;
    Portal const* getPortal(CvPlot const& p) const {
        for (size_t i = 0; i < m_portals.size(); ++i)
            if (&p == &GC.map.tiles[m_portals[i].iX])
                return &m_portals[i];
        return NULL;
    }
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    bool isTradeUnlocked(Portal const& portal) const { return tech && portal.eWorld != NO_PORTALWORLD; }
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    int getBaseTradeProfit(Portal const&) const { return 300; }
    int countActiveLinks(PlayerTypes) const;
    bool isLinked(CvPlot const&, PlayerTypes) const;
    int getTradeProfit(CvCity const&, Portal const** = NULL, int* = NULL) const;
    // <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    void refreshTradeYields(CvPlayer&) const;
    // </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
};

// <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
PortalNetwork const* liveNetwork;
void CvCity::updateTradeYields(bool assignRoutes)
{
    ++refreshes;
    if (assignRoutes)
        ++assignments;
    cachedProfit = ordinaryProfit + liveNetwork->getTradeProfit(*this);
}
// </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
'''

CASES = r'''
int main() {
    CvPlot valid = { FIRST, true, false, 1 };
    CvPlot& plot = GC.map.tiles[0];
    plot = valid;
    GC.map.tiles[1] = valid;
    // <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    CvCity city = { { FIRST, false, false, 1 }, FIRST, false, 2, 400, 700, 0, 0 };
    // </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    CvCity other = city;
    other.id = 3;
    PortalNetwork network;
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    PortalNetwork::Portal portal = { 0, 0, PORTAL_ACTIVE, FIRST, WORLD };
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    network.m_portals.push_back(portal);
    network.manager = &city;
    network.m_bSourcePresent = true;
    network.tech = true;

    assert(network.isLinked(plot, FIRST));
    assert(!network.isLinked(plot, SECOND));
    assert(!network.isLinked(GC.map.tiles[1], FIRST));
    assert(network.countActiveLinks(FIRST) == 1);
    assert(network.getTradeProfit(city) == 300);
    assert(network.getTradeProfit(other) == 150);
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    network.m_portals[0].eWorld = NO_PORTALWORLD;
    assert(!network.isLinked(plot, FIRST));
    assert(network.countActiveLinks(FIRST) == 0);
    assert(network.getTradeProfit(city) == 0);
    assert(network.m_portals[0].eStatus == PORTAL_ACTIVE);
    network.m_portals[0].eWorld = WORLD;
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    // <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    network.m_bSourcePresent = false;
    assert(!network.isLinked(plot, FIRST));
    assert(network.countActiveLinks(FIRST) == 0);
    assert(network.getTradeProfit(city) == 0);
    network.m_bSourcePresent = true;
    // </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    for (int i = 0; i < 7; ++i) {
        plot = valid;
        city.disorder = false;
        network.manager = &city;
        network.m_portals[0].eStatus = PORTAL_ACTIVE;
        switch (i) {
        case 0: plot.owner = SECOND; break;
        case 1: plot.mist = false; break;
        case 2: plot.enemy = true; break;
        case 3: plot.group = -1; break;
        case 4: plot.group = 2; break;
        case 5: city.disorder = true; break;
        case 6: network.manager = NULL; break;
        }
        assert(!network.isLinked(plot, FIRST));
        assert(network.countActiveLinks(FIRST) == 0);
        assert(network.getTradeProfit(other) == 0);
        assert(network.m_portals[0].eStatus == PORTAL_ACTIVE);
    }
    plot = valid;
    city.disorder = false;
    network.manager = &city;
    network.tech = false;
    assert(network.isLinked(plot, FIRST));
    assert(network.countActiveLinks(FIRST) == 1);
    assert(network.getTradeProfit(other) == 0);
    network.m_portals[0].eStatus = PORTAL_BLOCKED;
    assert(!network.isLinked(plot, FIRST));
    assert(network.countActiveLinks(FIRST) == 0);

    // <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    CvPlayer owner = { FIRST, std::vector<CvCity*>() };
    owner.cities.push_back(&city);
    owner.cities.push_back(&other);
    CvPlayer unrelated = { SECOND, std::vector<CvCity*>() };
    CvCity unrelatedCity = city;
    unrelated.cities.push_back(&unrelatedCity);
    liveNetwork = &network;
    network.tech = true;
    network.refreshTradeYields(owner); // The scheduled link is already blocked.
    network.m_portals[0].eStatus = PORTAL_ACTIVE;
    network.m_bSourcePresent = false;
    network.refreshTradeYields(owner); // A source transition already updates yields.
    network.m_bSourcePresent = true;
    network.refreshTradeYields(unrelated);
    assert(city.refreshes == 0 && other.refreshes == 0 && unrelatedCity.refreshes == 0);

    portal.iX = 1;
    network.m_portals.push_back(portal);
    // Both mists are newly blocked. Cached yield still includes prior Portal trade.
    plot.enemy = true;
    GC.map.tiles[1].enemy = true;
    other.cachedProfit = 550;
    assert(network.getTradeProfit(city) == 0 && city.cachedProfit == 700);
    assert(network.getTradeProfit(other) == 0 && other.cachedProfit == 550);
    network.refreshTradeYields(owner);
    assert(city.cachedProfit == 400 && other.cachedProfit == 400);
    assert(city.refreshes == 1 && other.refreshes == 1);
    assert(city.assignments == 0 && other.assignments == 0);
    assert(network.m_portals[0].eStatus == PORTAL_ACTIVE);
    assert(network.m_portals[1].eStatus == PORTAL_ACTIVE);

    // The enemy leaves before the next player payment and the existing link resumes.
    plot.enemy = false;
    assert(network.getTradeProfit(city) == 300 && city.cachedProfit == 400);
    network.refreshTradeYields(owner);
    assert(city.cachedProfit == 700 && other.cachedProfit == 550);
    assert(city.refreshes == 2 && other.refreshes == 2);
    assert(city.assignments == 0 && other.assignments == 0);
    // </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    return 0;
}
'''


def main():
    # <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    player_source = (ROOT / "CvGameCoreDLL" / "CvPlayer.cpp").read_text(encoding="latin-1")
    start = player_source.index("void CvPlayer::doTurn()")
    turn = player_source[start:player_source.index("\n}", start)]
    refresh = turn.index("kGame.getPortals().refreshTradeYields(*this);")
    assert turn.index("kGame.verifyDeals();") < refresh < turn.index("AI().AI_doTurnPre();")
    assert (turn.index("AI().AI_assignWorkingPlots();") < turn.index("verifyGoldCommercePercent();")
            < turn.index("doGold();") < turn.index("doResearch();") < turn.index("doEspionagePoints();")
            < turn.index("pLoopCity->doTurn();") < turn.index("updateTradeRoutes();"))
    # </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
    with tempfile.TemporaryDirectory() as directory:
        code = Path(directory) / "portal_live_link.cpp"
        output = Path(directory) / "portal_live_link"
        code.write_text("\n".join([
            PRELUDE, *(method(signature) for signature in (
                "CvCity const* PortalNetwork::getActiveManagingCity(",
                "int PortalNetwork::countActiveLinks(",
                "bool PortalNetwork::isLinked(",
                "int PortalNetwork::getTradeProfit(",
            ) if signature in SOURCE),
            # <XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
            method("void PortalNetwork::refreshTradeYields("),
            # </XANA 12-07-2026: ChatGPT verify Portal trade before player turn accounting>
            CASES,
        ]))
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03",
                        "-Wall", "-Wextra", "-pedantic-errors", "-fno-exceptions",
                        "-fsanitize=undefined", "-o", str(output), str(code)], check=True)
        subprocess.run([str(output)], check=True)


if __name__ == "__main__":
    main()
