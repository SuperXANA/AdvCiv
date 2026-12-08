#!/usr/bin/env python3
# <XANA 12-06-2026: ChatGPT regression for Portal Mist event locations>
"""Exercise the actual Portal event location and link checks with engine stand-ins."""
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]


def body(path, signature):
    source = (ROOT / "CvGameCoreDLL" / path).read_text()
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2]


def dispatch():
    # Test the actual entry condition. Replace only the implicit player and
    # stub what happens when the production code falls back to the stock path.
    source = (ROOT / "CvGameCoreDLL" / "CvPlayer.cpp").read_text()
    start = source.index("if (kTrigger.isPickCity() && bPickPlot && isPortalOnlyEvent")
    end = source.index("// </XANA", start)
    return (
        """
CvCity* route(CvPlayer const& player, EventTriggerTypes eEventTrigger,
    CvEventTriggerInfo const& kTrigger, bool bPickPlot, CvCity*& pCity,
    CvPlot const* pPlot, std::vector<CvPlot*>& apPlots, bool& stockPath) {
""" + source[start:end].replace("*this", "player") + """
    {
        stockPath = true;
    }
    return pCity;
}
"""
    )


PRELUDE = r'''
#include <cassert>
#include <climits>
#include <cstddef>
#include <map>
#include <vector>
using std::size_t;

enum PlayerTypes { NO_PLAYER = -1, FIRST, SECOND };
enum EventTriggerTypes { LETTER };
enum EventTypes { DUMMY_EVENT };
enum FeatureTypes { NO_FEATURE = -1, MIST, ANOTHER_MIST, FOREST };
enum Status { PORTAL_ACTIVE, PORTAL_BLOCKED };
// <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
enum PortalWorldTypes { NO_PORTALWORLD = -1, WORLD };
// </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
enum { MIN_INT = INT_MIN, NO_PLOT = -1, NO_TEAM = -1 };

struct CvEventTriggerInfo {
    std::vector<int> features;
    bool isPlotEventTrigger() const { return true; }
    bool pickCity;
    bool isPickCity() const { return pickCity; }
    bool isOwnPlot() const { return true; }
    int getPlotType() const { return NO_PLOT; }
    int getNumFeaturesRequired() const { return static_cast<int>(features.size()); }
    int getFeatureRequired(int i) const { return features.at(i); }
    int getNumTerrainsRequired() const { return 0; }
    int getTerrainRequired(int) const { return 0; }
    int getNumImprovementsRequired() const { return 0; }
    int getImprovementRequired(int) const { return 0; }
    int getNumBonusesRequired() const { return 0; }
    int getBonusRequired(int) const { return 0; }
    int getNumRoutesRequired() const { return 0; }
    int getRouteRequired(int) const { return 0; }
    bool isUnitsOnPlot() const { return false; }
    bool isPrereqEventCity() const { return false; }
    int getNumPrereqEvents() const { return 0; }
    int getPrereqEvent(int) const { return 0; }
};

struct CvCity;
struct CvPlot {
    PlayerTypes owner;
    FeatureTypes feature;
    int x, group;
    bool enemy;
    PlayerTypes getOwner() const { return owner; }
    FeatureTypes getFeatureType() const { return feature; }
    bool isPortal() const { return feature == MIST || feature == ANOTHER_MIST; }
    bool isVisibleEnemyUnit(PlayerTypes) const { return enemy; }
    CvPlot const* getPlotGroup(PlayerTypes) const { return group < 0 ? NULL : this; }
    bool isSamePlotGroup(CvPlot const& p, PlayerTypes) const { return group == p.group; }
    bool canTrigger(EventTriggerTypes, PlayerTypes) const;
    int getX() const { return x; }
    int getY() const { return 0; }
    int getPlotType() const { return 0; }
    int getTerrainType() const { return 0; }
    int getImprovementType() const { return 0; }
    int getBonusType(int) const { return 0; }
    int getRouteType() const { return 0; }
    CvCity* getPlotCity() const { return NULL; }
};

struct CvCity {
    CvPlot plot;
    PlayerTypes owner;
    int id, value;
    bool disorder;
    bool isDisorder() const { return disorder; }
    int getID() const { return id; }
    PlayerTypes getOwner() const { return owner; }
    CvPlot const& getPlot() const { return plot; }
    int getTriggerValue(EventTriggerTypes) const { return value; }
};

struct EventTriggeredData { int m_iPlotX, m_iPlotY; };
struct CvUnit {
    PlayerTypes getOwner() const { return NO_PLAYER; }
    int getTriggerValue(EventTriggerTypes, CvPlot const*, bool) const { return -1; }
};

struct CvPlayer {
    PlayerTypes id;
    std::vector<CvCity*> cities;
    PlayerTypes getID() const { return id; }
    int getTeam() const { return id; }
    CvCity* getCity(int cityID) const {
        for (size_t i = 0; i < cities.size(); ++i)
            if (cities[i]->getID() == cityID)
                return cities[i];
        return NULL;
    }
    EventTriggeredData const* getEventOccured(EventTypes) const { return NULL; }
};
CvPlayer players[2];
#define GET_PLAYER(e) (players[e])
#define FOR_EACH_UNIT_IN(name, plot) for (CvUnit* name = NULL; name != NULL;)
#define FOR_EACH_CITY_VAR(name, owner) \
    for (size_t name##Index = 0; name##Index < (owner).cities.size(); ++name##Index) \
        for (CvCity* name = (owner).cities[name##Index]; name != NULL; name = NULL)
#define FAssert(condition) assert(condition)

struct PortalNetwork {
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    struct Portal { int iX, iY, iCity; Status eStatus; PlayerTypes eUser; PortalWorldTypes eWorld; };
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    std::vector<Portal> m_portals;
    // <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    bool sourceAvailable;
    bool isSourcePresent() const { return sourceAvailable; }
    // </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    int getNumPortals() const { return static_cast<int>(m_portals.size()); }
    Portal const& getPortalAt(int i) const { return m_portals.at(i); }
    Portal const* getPortal(CvPlot const&) const;
    int findPortal(int, int) const;
    CvCity* getManagingCity(Portal const&) const;
    CvCity const* getActiveManagingCity(Portal const&, CvPlot const&, PlayerTypes) const;
    bool isLinked(CvPlot const&, PlayerTypes) const;
};

struct CvMap {
    mutable CvPlot tiles[7];
    CvPlot& getPlot(int x, int y) const {
        assert(x >= 0 && x < 7 && y == 0);
        return tiles[x];
    }
};
struct CvGame {
    PortalNetwork network;
    PortalNetwork const& getPortals() const { return network; }
};
struct FeatureInfo {
    bool portal;
    bool isPortal() const { return portal; }
};
struct Globals {
    CvMap map;
    CvGame game;
    CvEventTriggerInfo trigger;
    FeatureInfo featureInfos[3];
    CvMap const& getMap() const { return map; }
    CvGame const& getGame() const { return game; }
    CvEventTriggerInfo& getInfo(EventTriggerTypes) { return trigger; }
    int getNumFeatureInfos() const { return 3; }
    FeatureInfo const& getInfo(FeatureTypes e) const {
        assert(e >= MIST && e <= FOREST);
        return featureInfos[e];
    }
} GC;

int rngCalls, rngBound, rngRoll;
int SyncRandNum(int n) {
    ++rngCalls;
    rngBound = n;
    assert(n > 0 && rngRoll >= 0 && rngRoll < n);
    return rngRoll;
}
'''

CASES = r'''
CvCity cityA, cityB;
CvPlayer& player = players[FIRST];
std::vector<PortalNetwork::Portal>& portals = GC.game.network.m_portals;
CvPlot* targetPlot(int x) { return &GC.getMap().getPlot(x, 0); }

void addPortal(int x, CvCity const& city) {
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    PortalNetwork::Portal p = { x, 0, city.getID(), PORTAL_ACTIVE, city.getOwner(), WORLD };
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    portals.push_back(p);
}

void setup() {
    portals.clear();
    // <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    GC.game.network.sourceAvailable = true;
    // </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    player.id = FIRST;
    player.cities.clear();
    GC.trigger.features.clear();
    GC.trigger.features.push_back(MIST);
    GC.trigger.pickCity = true;
    GC.featureInfos[MIST].portal = true;
    GC.featureInfos[ANOTHER_MIST].portal = true;
    GC.featureInfos[FOREST].portal = false;
    for (int i = 0; i < 7; ++i) {
        CvPlot p = { FIRST, MIST, i, 1, false };
        *targetPlot(i) = p;
    }
    // Both cities have the same plot group. The cached manager still
    // matters where the two city radii overlap or a plot lies outside both radii.
    CvCity a = { *targetPlot(0), FIRST, 5, 10, false };
    CvCity b = { *targetPlot(2), FIRST, 2, 10, false };
    cityA = a;
    cityB = b;
    player.cities.push_back(&cityA);
    player.cities.push_back(&cityB);
}

bool choose(CvCity*& city, CvPlot const* plot, std::vector<CvPlot*>& plots, int roll = 0) {
    plots.clear();
    rngCalls = rngBound = 0;
    rngRoll = roll;
    return pickPortalEventLocation(player, LETTER, city, plot, plots);
}

int main() {
    setup();
    assert(isPortalOnlyEvent(GC.trigger));
    GC.trigger.features.push_back(ANOTHER_MIST);
    assert(isPortalOnlyEvent(GC.trigger));
    GC.trigger.features.push_back(FOREST);
    assert(!isPortalOnlyEvent(GC.trigger));
    GC.trigger.features.clear();
    assert(!isPortalOnlyEvent(GC.trigger));
    GC.trigger.features.push_back(NO_FEATURE);
    assert(!isPortalOnlyEvent(GC.trigger));

    // Portal at x=5 is outside both city radii. A same-score city with no
    // eligible mist cannot enter the city draw.
    setup();
    assert(cityB.getPlot().getX() == 2 && targetPlot(5)->getX() == 5);
    addPortal(5, cityB);
    CvCity* city = NULL;
    std::vector<CvPlot*> plots;
    assert(choose(city, NULL, plots));
    assert(city == &cityB && plots.size() == 1 && plots[0] == targetPlot(5));
    assert(rngCalls == 0 || (rngCalls == 1 && rngBound == 1));

    // Run the actual dispatch predicate as well as the location helper.
    for (int scenario = 0; scenario < 6; ++scenario) {
        setup();
        addPortal(5, cityB);
        if (scenario == 1)
            GC.trigger.features.push_back(FOREST);
        if (scenario == 2)
            GC.trigger.pickCity = false;
        if (scenario == 4)
            GC.trigger.features.push_back(NO_FEATURE);
        if (scenario == 5)
            GC.trigger.features.push_back(GC.getNumFeatureInfos());
        city = NULL;
        plots.clear();
        bool tookStockPath = false;
        CvCity* chosen = route(player, LETTER, GC.trigger, scenario != 3,
                               city, NULL, plots, tookStockPath);
        assert(tookStockPath == (scenario != 0));
        assert(chosen == (scenario == 0 ? &cityB : NULL));
    }

    // In both city radii, but the recorded link points only to B.
    setup();
    addPortal(1, cityB);
    city = NULL;
    assert(choose(city, NULL, plots));
    assert(city == &cityB && plots.size() == 1 && plots[0] == targetPlot(1));

    // A higher score wins regardless of registry order or pool size. Equal
    // scores draw between cities, then leave that city's plot pool for the
    // existing plot RNG draw. Those pools differ in size.
    addPortal(0, cityA);
    addPortal(3, cityA);
    cityA.value = 20;
    city = NULL;
    assert(choose(city, NULL, plots));
    assert(city == &cityA && plots.size() == 2);
    assert(plots[0] == targetPlot(0) && plots[1] == targetPlot(3));
    cityA.value = cityB.value;
    for (int roll = 0; roll < 2; ++roll) {
        city = NULL;
        assert(choose(city, NULL, plots, roll));
        assert(rngCalls == 1 && rngBound == 2);
        assert(city == (roll == 0 ? &cityA : &cityB));
        assert(plots.size() == static_cast<size_t>(roll == 0 ? 2 : 1));
    }

    // Ineligible cities cannot be picked through their plots.
    cityA.value = MIN_INT;
    city = NULL;
    assert(choose(city, NULL, plots));
    assert(city == &cityB && plots.size() == 1);

    // Supplied city keeps the baseline explicit-city bypass of city scoring.
    // Supplied plot keeps that exact tile and cannot be paired with a different
    // city's mist. Nonportal and unregistered sites are rejected.
    city = &cityA;
    assert(choose(city, NULL, plots));
    assert(city == &cityA && plots.size() == 2 && rngCalls == 0);
    city = &cityB;
    assert(choose(city, targetPlot(1), plots));
    assert(city == &cityB && rngCalls == 0);
    city = &cityA;
    assert(!choose(city, targetPlot(1), plots) && rngCalls == 0);
    city = NULL;
    assert(choose(city, targetPlot(1), plots));
    assert(city == &cityB && rngCalls <= 1);
    city = NULL;
    assert(!choose(city, targetPlot(3), plots) && rngCalls == 0);
    city = NULL;
    assert(!choose(city, targetPlot(6), plots) && rngCalls == 0);

    // Keep the stored link marked active except where explicitly testing the
    // cached status. Every live disruption must rule it out at selection time.
    // <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
    for (int scenario = 0; scenario < 10; ++scenario) {
    // </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
        setup();
        addPortal(5, cityB);
        CvPlot& plot = *targetPlot(5);
        switch (scenario) {
        case 0: plot.owner = SECOND; break;
        case 1: plot.feature = FOREST; break;
        case 2: plot.enemy = true; break;
        case 3: plot.group = -1; break;
        case 4: plot.group = 2; break;
        case 5: cityB.disorder = true; break;
        case 6: player.cities.pop_back(); break;
        case 7: portals[0].eStatus = PORTAL_BLOCKED; break;
        case 8: plot.feature = ANOTHER_MIST; break;
        // <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
        case 9: GC.game.network.sourceAvailable = false; break;
        // </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
        }
        city = NULL;
        assert(!choose(city, NULL, plots) && rngCalls == 0);
        city = &cityB;
        assert(!choose(city, &plot, plots) && rngCalls == 0);
    }
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    setup();
    addPortal(5, cityB);
    portals[0].eWorld = NO_PORTALWORLD;
    city = NULL;
    assert(!choose(city, NULL, plots) && rngCalls == 0);
    city = &cityB;
    assert(!choose(city, targetPlot(5), plots) && rngCalls == 0);
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    return 0;
}
'''


def main():
    methods = [
        body("PortalNetwork.cpp", "int PortalNetwork::findPortal("),
        body("PortalNetwork.cpp", "PortalNetwork::Portal const* PortalNetwork::getPortal("),
        body("PortalNetwork.cpp", "CvCity* PortalNetwork::getManagingCity("),
        body("PortalNetwork.cpp", "CvCity const* PortalNetwork::getActiveManagingCity("),
        body("PortalNetwork.cpp", "bool PortalNetwork::isLinked("),
        body("CvPlot.cpp", "bool CvPlot::canTrigger("),
        body("CvPlayer.cpp", "static bool isPortalOnlyEvent("),
        body("CvPlayer.cpp", "static bool pickPortalEventLocation("),
    ]
    with tempfile.TemporaryDirectory() as directory:
        code = Path(directory) / "portal_event_location.cpp"
        output = Path(directory) / "portal_event_location"
        code.write_text("\n".join([PRELUDE, *methods, dispatch(), CASES]))
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-Wall", "-Wextra",
                        "-pedantic-errors", "-fno-exceptions", "-fsanitize=undefined",
                        "-fno-sanitize-recover=undefined", "-o", str(output), str(code)],
                       check=True)
        subprocess.run([str(output)], check=True)


if __name__ == "__main__":
    main()
# </XANA 12-06-2026: ChatGPT regression for Portal Mist event locations>
