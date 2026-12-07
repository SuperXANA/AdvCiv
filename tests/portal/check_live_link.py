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
};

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
    struct Portal { int iX, iY; Status eStatus; PlayerTypes eUser; };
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
    bool isTradeUnlocked(Portal const&) const { return tech; }
    int getBaseTradeProfit(Portal const&) const { return 300; }
    int countActiveLinks(PlayerTypes) const;
    bool isLinked(CvPlot const&, PlayerTypes) const;
    int getTradeProfit(CvCity const&, Portal const** = NULL, int* = NULL) const;
};
'''

CASES = r'''
int main() {
    CvPlot valid = { FIRST, true, false, 1 };
    CvPlot& plot = GC.map.tiles[0];
    plot = valid;
    GC.map.tiles[1] = valid;
    CvCity city = { { FIRST, false, false, 1 }, FIRST, false, 2 };
    CvCity other = city;
    other.id = 3;
    PortalNetwork network;
    PortalNetwork::Portal portal = { 0, 0, PORTAL_ACTIVE, FIRST };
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
    return 0;
}
'''


def main():
    with tempfile.TemporaryDirectory() as directory:
        code = Path(directory) / "portal_live_link.cpp"
        output = Path(directory) / "portal_live_link"
        code.write_text("\n".join([
            PRELUDE, *(method(signature) for signature in (
                "CvCity const* PortalNetwork::getActiveManagingCity(",
                "int PortalNetwork::countActiveLinks(",
                "bool PortalNetwork::isLinked(",
                "int PortalNetwork::getTradeProfit(",
            ) if signature in SOURCE), CASES,
        ]))
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03",
                        "-Wall", "-Wextra", "-pedantic-errors", "-fno-exceptions",
                        "-fsanitize=undefined", "-o", str(output), str(code)], check=True)
        subprocess.run([str(output)], check=True)


if __name__ == "__main__":
    main()
