#!/usr/bin/env python3
"""Check the live Portal Mist source gate and existing scheduled transitions."""

# <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
import argparse
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <vector>

enum PlayerTypes { NO_PLAYER = -1, FIRST, SECOND, THIRD, MAX_PLAYERS };
enum CivPlayerTypes { FIRST_CIV, SECOND_CIV, THIRD_CIV };
enum LeaderHeadTypes { NO_LEADER = -1, ORDINARY, SOURCE_ONE, SOURCE_TWO };
enum PortalStatus { PORTAL_DORMANT, PORTAL_ACTIVE };
// <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
enum PortalWorldTypes { NO_PORTALWORLD = -1, WORLD };
int rngCalls;
int SyncRandNum(int) { ++rngCalls; return 0; }
// <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
bool SyncRandSuccess1000(int n) {
    if (n > 0)
        ++rngCalls;
    return n == 1000;
}
// </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
int range(int n, int low, int high) { return std::max(low, std::min(n, high)); }
// </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
enum { MAJOR_CIV };
struct CvUnit {};
// <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
enum FeatureTypes { NO_FEATURE = -1, MIST };
struct CvPlot {
    FeatureTypes feature;
    int x;
    PlayerTypes owner;
    bool blocked;
    int getX() const { return x; }
    int getY() const { return 0; }
};
struct CvFeatureInfo {
    bool isPortal() const { return true; }
};
struct Engine {
    char const* getText(char const* key) const { return key; }
} engine;
Engine* const gDLL = &engine;
#define FErrorMsg(message) assert(false)
// </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
// <XANA 12-07-2026: ChatGPT refresh Portal trade without reselecting partners>
struct CvCity {
    int yieldRefreshes;
    void updateTradeYields() { ++yieldRefreshes; }
};
// </XANA 12-07-2026: ChatGPT refresh Portal trade without reselecting partners>
struct CvPlayer {
    PlayerTypes id;
    LeaderHeadTypes leader;
    bool alive;
    int cities;
    int tradeRefreshes;
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    std::vector<CvCity*> tradeCities;
    int attitudeRefreshes, worstEnemyRefreshes;
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    int targetRefreshes[MAX_PLAYERS];
    void AI_updateAttitude(PlayerTypes target, bool updateWorstEnemy) {
        ++targetRefreshes[target];
        // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
        ++attitudeRefreshes;
        if (updateWorstEnemy)
            ++worstEnemyRefreshes;
    }
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    bool isAlive() const { return alive; }
    PlayerTypes getID() const { return id; }
    LeaderHeadTypes getLeaderType() const { return leader; }
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    LeaderHeadTypes getPersonalityType() const { return leader; }
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    int getNumCities() const { return cities; }
    void updateTradeRoutes() { ++tradeRefreshes; }
} players[MAX_PLAYERS];
CvPlayer& getPlayer(PlayerTypes player) { return players[player]; }
#define GET_PLAYER(player) getPlayer(player)
CivPlayerTypes& operator++(CivPlayerTypes& value) {
    value = static_cast<CivPlayerTypes>(value + 1);
    return value;
}
#define FOR_EACH_ENUM(type) for (CivPlayerTypes eLoopCivPlayer = FIRST_CIV; eLoopCivPlayer <= THIRD_CIV; ++eLoopCivPlayer)
#define PROFILE_FUNC()

template<int status>
struct PlayerIter {
    unsigned index;
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    PlayerIter() : index(0) { skipDeadPlayers(); }
    bool hasNext() const { return index < MAX_PLAYERS; }
    CvPlayer* operator->() const { return &players[index]; }
    CvPlayer& operator*() const { return players[index]; }
    void operator++() { ++index; skipDeadPlayers(); }
    void skipDeadPlayers() {
        while (hasNext() && !players[index].alive)
            ++index;
    }
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    static int count() {
        int n = 0;
        for (PlayerIter it; it.hasNext(); ++it)
            ++n;
        return n;
    }
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
};
// <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
template<int status>
struct PlayerAIIter : PlayerIter<status> {};
#define FOR_EACH_CITY_VAR(name, player) for (size_t i = 0; i < (player).tradeCities.size(); ++i) for (CvCity* name = (player).tradeCities[i]; name != NULL; name = NULL)
// </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
// <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
struct CvPortalWorldInfo {
    enum Field { FluctuationStep, FluctuationMin, FluctuationMax, ArrivalProb };
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    int arrivalProbability;
    int get(Field field) const { return field == ArrivalProb ? arrivalProbability : 0; }
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
};
struct CvPortalLeaderInfo {
    enum Field { Source, UserAttitude };
    bool source;
    int attitude;
    int get(Field field) const { return field == Source ? source : attitude; }
};
struct Game {
    bool finalized;
    bool isFinalInitialized() const { return finalized; }
};
struct Map {
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    CvPlot plots[3];
    CvPlot const& getPlot(int x, int) const { return plots[x]; }
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
};
struct Globals {
    bool requireSource;
    Game game;
    Map map;
    CvPortalWorldInfo world;
    bool getDefineBOOL(const char*, bool) const { return requireSource; }
    int getDefineINT(const char*, int value) const { return value; }
    Game const& getGame() const { return game; }
    Map const& getMap() const { return map; }
    CvPortalWorldInfo const& getInfo(PortalWorldTypes) const { return world; }
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    CvFeatureInfo getInfo(FeatureTypes) const { return CvFeatureInfo(); }
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
} GC;
struct PortalNetwork {
    struct Portal {
        PortalStatus eStatus;
        PlayerTypes eUser;
        bool connected;
        int iX, iY;
        PortalWorldTypes eWorld;
        int iFluctuation, iFindCooldown;
    };
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    std::vector<Portal> m_portals;
    bool m_bInitialized, m_bSourcePresent, m_bSourceAvailable;
    // <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
    bool m_bLostDestinationOnLoad;
    // </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
    int m_iSourceCities;
    PlayerTypes m_eCalibrateNext;
    int startSpawns, arrivals, banishments, spawns, fades, entries, relinks;
    void reset();
    void init();
    void doTurn();
    void unitEntered(CvUnit&, CvPlot const&);
    bool checkSourcePresent(int* = NULL) const;
    bool sourceLeaderChanged(LeaderHeadTypes, LeaderHeadTypes);
    bool refreshSourceAvailability();
    void updateLinks(bool = true);
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    void refreshAttitudes(bool const* = NULL) const;
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    bool m_bUpdatingScheduledLinks;
    bool simulateFeatureCallbacks;
    int arrivalFeatureRemovals;
    void refreshFeatureAttitude(PlayerTypes, CvPlot const*) const;
    void featureChanged(CvPlot&, FeatureTypes, FeatureTypes);
    int findPortal(int, int) const;
    Portal const* getPortal(CvPlot const&) const;
    bool isLinked(CvPlot const&, PlayerTypes) const;
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    bool recalibrate(CvPlot const&, PlayerTypes);
    PortalWorldTypes nextDestination;
    void calibrate(Portal& portal, PlayerTypes) { portal.eWorld = nextDestination; }
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    void addPortal(CvPlot const& plot) {
        Portal portal = { PORTAL_DORMANT, plot.owner, true, plot.x, 0, WORLD, 0, 0 };
        updateLink(portal);
        m_portals.push_back(portal);
    }
    void changePlotFeature(CvPlot& plot, FeatureTypes feature) {
        FeatureTypes const old = plot.feature;
        plot.feature = feature;
        featureChanged(plot, old, feature);
    }
    void announce(char const*, CvPlot const*, PlayerTypes, bool = true) const {}
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    bool isSourcePresent() const { return m_bSourceAvailable; }
    CvPortalLeaderInfo const* getLeaderInfo(LeaderHeadTypes leader) const {
        // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
        static CvPortalLeaderInfo const sourceOne = { true, -3 };
        static CvPortalLeaderInfo const sourceTwo = { true, 0 };
        return leader == SOURCE_ONE ? &sourceOne : (leader == SOURCE_TWO ? &sourceTwo : NULL);
        // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    }
    void syncWithMap() {}
    void ensureStartPortals() { ++startSpawns; }
    void sourceArrived() { ++arrivals; }
    void sourceBanished() { ++banishments; }
    void spawnRandomPortal() { ++spawns; }
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    void fadeRandomPortal() {
        ++fades;
        // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        if (simulateFeatureCallbacks) {
            changePlotFeature(GC.map.plots[m_portals.front().iX], NO_FEATURE);
            return;
        }
        // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        if (!m_portals.empty())
            m_portals.erase(m_portals.begin());
    }
    int getNumPortals() const { return static_cast<int>(m_portals.size()); }
    int countActiveLinks(PlayerTypes) const;
    void removePortal(CvPlot const&) { ++fades; }
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    void doArrival(Portal const& portal) {
        // <XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
        if (!simulateFeatureCallbacks) {
            arrivalPlots |= 1 << portal.iX;
            if (portal.iX == 0)
                GC.map.plots[1].blocked = true; // A raider lands on the next mist.
            return;
        }
        // </XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
        ++arrivalFeatureRemovals;
        changePlotFeature(GC.map.plots[portal.iX], NO_FEATURE);
    }
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    // <XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
    int arrivalPlots;
    // </XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
    static int scaleProb(int n) { return n; }
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    CvCity const* getActiveManagingCity(Portal const& portal, CvPlot const& plot,
            PlayerTypes owner) const {
        static CvCity city = {};
        // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
        return isSourcePresent() && portal.eWorld != NO_PORTALWORLD &&
                portal.connected && plot.feature == MIST && !plot.blocked &&
        // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
                portal.eStatus == PORTAL_ACTIVE && portal.eUser == owner && plot.owner == owner ?
                &city : NULL;
    }
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    void updateLink(Portal& portal) const {
        portal.eStatus = isSourcePresent() && portal.connected ? PORTAL_ACTIVE : PORTAL_DORMANT;
    }
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
};
'''

DRIVER = r'''
// <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
void checkFeatureChanges() {
    PortalNetwork network = PortalNetwork();
    network.reset();
    network.init();
    network.simulateFeatureCallbacks = true;
    CvPlot& first = GC.map.plots[0];
    CvPlot& second = GC.map.plots[1];
    first.feature = second.feature = NO_FEATURE;
    second.owner = THIRD;
    CvPlayer& observer = players[FIRST];

    network.changePlotFeature(first, MIST);
    network.changePlotFeature(first, NO_FEATURE);
    assert(observer.targetRefreshes[THIRD] == 0); // Game initialization.

    GC.game.finalized = true;
    network.m_eCalibrateNext = SECOND; // Calibration and the link owner differ.
    network.changePlotFeature(first, MIST);
    assert(network.countActiveLinks(THIRD) == 1 && observer.targetRefreshes[THIRD] == 1);
    assert(players[THIRD].tradeRefreshes == 3 && players[SECOND].tradeRefreshes == 0);
    network.changePlotFeature(second, MIST);
    assert(network.countActiveLinks(THIRD) == 2 && observer.targetRefreshes[THIRD] == 1);
    network.changePlotFeature(first, NO_FEATURE);
    assert(network.countActiveLinks(THIRD) == 1 && observer.targetRefreshes[THIRD] == 1);
    network.changePlotFeature(second, NO_FEATURE);
    assert(network.countActiveLinks(THIRD) == 0 && observer.targetRefreshes[THIRD] == 2);
    assert(players[THIRD].tradeRefreshes == 6 && players[SECOND].tradeRefreshes == 0);

    network.changePlotFeature(first, MIST);
    first.blocked = true;
    network.changePlotFeature(first, NO_FEATURE);
    assert(observer.targetRefreshes[THIRD] == 4);
    first.blocked = false;
    network.changePlotFeature(first, MIST);
    first.owner = SECOND;
    network.changePlotFeature(first, NO_FEATURE);
    assert(observer.targetRefreshes[THIRD] == 6 && observer.targetRefreshes[SECOND] == 0);
    first.owner = THIRD;

    network.m_bSourceAvailable = false;
    network.changePlotFeature(first, MIST);
    network.changePlotFeature(first, NO_FEATURE);
    assert(observer.targetRefreshes[THIRD] == 6);
    network.m_bSourceAvailable = true;
    network.changePlotFeature(first, MIST);
    network.changePlotFeature(second, MIST);
    network.m_portals[1].eStatus = PORTAL_DORMANT;
    players[FIRST].cities -= 1; // A scheduled fade replaces a live link.
    network.doTurn();
    assert(first.feature == NO_FEATURE && second.feature == MIST);
    assert(network.countActiveLinks(THIRD) == 1 && observer.targetRefreshes[THIRD] == 7);

    network.m_bSourcePresent = network.m_bSourceAvailable = false;
    GC.world.arrivalProbability = 1000;
    network.doTurn(); // Arrivals can mutate features after the source refresh.
    assert(network.arrivalFeatureRemovals == 1 && network.countActiveLinks(THIRD) == 0);
    assert(observer.targetRefreshes[THIRD] == 9 && observer.targetRefreshes[SECOND] == 1);
    assert(observer.worstEnemyRefreshes == 0 && rngCalls == 1);
}
// </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>

// <XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
void checkArrivals() {
    PortalNetwork network = PortalNetwork();
    network.reset();
    network.init();
    for (int i = 0; i < 3; ++i)
        network.addPortal(GC.map.plots[i]);
    assert(network.countActiveLinks(THIRD) == 1);
    assert(network.countActiveLinks(SECOND) == 2);
    GC.world.arrivalProbability = 1000;
    network.doTurn();
    assert(GC.map.plots[1].blocked && !GC.map.plots[2].blocked);
    assert(network.m_portals[1].eStatus == PORTAL_ACTIVE);
    assert(network.arrivalPlots == ((1 << 0) | (1 << 2)));
    assert(rngCalls == 3);
}
// </XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>

// <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
void checkRecalibration() {
    PortalNetwork network = PortalNetwork();
    network.reset();
    network.init();
    GC.game.finalized = true;
    CvPlot const& first = GC.map.plots[1];
    CvPlot const& second = GC.map.plots[2];
    network.addPortal(first);
    network.addPortal(second);
    CvPlayer const& observer = players[FIRST];
    assert(network.countActiveLinks(SECOND) == 2);

    network.nextDestination = NO_PORTALWORLD;
    assert(network.recalibrate(first, THIRD));
    assert(network.countActiveLinks(SECOND) == 1 && observer.targetRefreshes[SECOND] == 0);
    assert(network.recalibrate(second, THIRD));
    assert(network.countActiveLinks(SECOND) == 0 && observer.targetRefreshes[SECOND] == 1);
    assert(network.m_portals[0].eStatus == PORTAL_ACTIVE && network.m_portals[1].eStatus == PORTAL_ACTIVE);

    network.nextDestination = WORLD;
    assert(network.recalibrate(second, THIRD));
    assert(network.countActiveLinks(SECOND) == 1 && observer.targetRefreshes[SECOND] == 2);
    assert(network.recalibrate(first, THIRD));
    assert(network.countActiveLinks(SECOND) == 2 && observer.targetRefreshes[SECOND] == 2);
    assert(observer.targetRefreshes[THIRD] == 0 && observer.worstEnemyRefreshes == 0);
    assert(players[SECOND].tradeRefreshes == 4 && players[THIRD].tradeRefreshes == 0);
}
// </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>

int main(int argc, char** argv) {
    assert(argc == 2);
    GC.requireSource = std::strcmp(argv[1], "optional") != 0;
    players[FIRST].id = FIRST;
    players[FIRST].leader = SOURCE_ONE;
    players[FIRST].alive = true;
    players[FIRST].cities = 2;
    players[SECOND].id = SECOND;
    players[SECOND].leader = SOURCE_TWO;
    players[SECOND].alive = true;
    players[SECOND].cities = 1;
    players[THIRD].id = THIRD;
    players[THIRD].leader = ORDINARY;
    players[THIRD].alive = true;
    // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    CvPlot const plots[] = { { MIST, 0, THIRD, false }, { MIST, 1, SECOND, false },
            { MIST, 2, SECOND, false } };
    std::copy(plots, plots + 3, GC.map.plots);
    if (std::strcmp(argv[1], "features") == 0) {
        checkFeatureChanges();
        return 0;
    }
    // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    // <XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
    if (std::strcmp(argv[1], "arrivals") == 0) {
        checkArrivals();
        return 0;
    }
    // </XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    if (std::strcmp(argv[1], "recalibration") == 0) {
        checkRecalibration();
        return 0;
    }
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    CvCity managingCity = { 0 };
    CvCity sharedCity = { 0 };
    CvCity unrelatedCity = { 0 };
    players[THIRD].tradeCities.push_back(&managingCity);
    players[THIRD].tradeCities.push_back(&sharedCity);
    players[SECOND].tradeCities.push_back(&unrelatedCity);
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>

    PortalNetwork network = PortalNetwork();
    network.reset();
    assert(!network.sourceLeaderChanged(NO_LEADER, SOURCE_ONE));
    network.init();
    assert(network.isSourcePresent() && network.startSpawns == 1);
    assert(network.m_iSourceCities == 3);
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    PortalNetwork::Portal const portal = { PORTAL_ACTIVE, THIRD, true, 0, 0, WORLD, 0, 0 };
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    network.m_portals.push_back(portal);
    CvUnit unit;
    CvPlot plot;
    network.unitEntered(unit, plot);
    assert(network.entries == 1);

    players[FIRST].alive = false;
    assert(!network.sourceLeaderChanged(SOURCE_ONE, NO_LEADER));
    assert(network.isSourcePresent());
    players[SECOND].leader = ORDINARY;
    bool const changed = network.sourceLeaderChanged(SOURCE_TWO, ORDINARY);
    assert(changed == GC.requireSource);
    if (changed)
        network.updateLinks(false);
    assert(network.m_portals[0].eStatus == PORTAL_ACTIVE);
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    assert(players[THIRD].tradeRefreshes == 0 && players[SECOND].tradeRefreshes == 0);
    assert(managingCity.yieldRefreshes == (GC.requireSource ? 1 : 0));
    assert(sharedCity.yieldRefreshes == managingCity.yieldRefreshes);
    assert(unrelatedCity.yieldRefreshes == 0);
    if (changed)
        network.refreshAttitudes();
    assert(players[FIRST].attitudeRefreshes == 0);
    assert(players[SECOND].attitudeRefreshes == (GC.requireSource ? 2 : 0));
    assert(players[THIRD].attitudeRefreshes == players[SECOND].attitudeRefreshes);
    assert(players[SECOND].worstEnemyRefreshes == 0 && players[THIRD].worstEnemyRefreshes == 0);
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    assert(network.m_bSourcePresent && network.banishments == 0 && network.fades == 0);
    network.unitEntered(unit, plot);
    if (!GC.requireSource) {
        assert(network.entries == 2);
        // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
        GC.game.finalized = true;
        players[FIRST].alive = true;
        players[SECOND].leader = SOURCE_TWO;
        // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        PortalNetwork::Portal newlyConnected = { PORTAL_DORMANT, SECOND, true, 1, 0, WORLD, 0, 0 };
        // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        network.m_portals.push_back(newlyConnected);
        network.doTurn();
        assert(players[FIRST].targetRefreshes[SECOND] == 1);
        assert(players[FIRST].targetRefreshes[THIRD] == 0);
        assert(players[SECOND].attitudeRefreshes == 0 && players[THIRD].attitudeRefreshes == 0);
        assert(players[FIRST].worstEnemyRefreshes == 0 && rngCalls == 0);
        network.doTurn();
        assert(players[FIRST].targetRefreshes[SECOND] == 1);
        // <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        newlyConnected.iX = 2;
        // </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        network.m_portals.push_back(newlyConnected);
        network.doTurn(); // An additional link makes no difference to attitude.
        assert(players[FIRST].targetRefreshes[SECOND] == 1);
        players[FIRST].cities = 1; // The scheduled fade removes THIRD's only link.
        network.doTurn();
        assert(network.fades == 1 && network.countActiveLinks(THIRD) == 0);
        assert(players[FIRST].targetRefreshes[THIRD] == 1);
        assert(players[FIRST].targetRefreshes[SECOND] == 1);
        // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
        return 0;
    }
    assert(network.entries == 1);
    assert(!network.isSourcePresent() && !network.refreshSourceAvailability());

    // Deserializing keeps the scheduled bit until all player data can be checked.
    network.m_bSourceAvailable = network.m_bSourcePresent;
    assert(network.refreshSourceAvailability() && !network.isSourcePresent());
    network.doTurn();
    assert(!network.m_bSourcePresent && network.banishments == 1);
    assert(network.fades == 0 && network.arrivals == 0);
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    assert(players[THIRD].tradeRefreshes == 1);
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    players[FIRST].alive = true;
    assert(!network.sourceLeaderChanged(NO_LEADER, SOURCE_ONE));
    network.unitEntered(unit, plot);
    assert(network.entries == 1);
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    GC.game.finalized = true;
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    network.doTurn();
    assert(network.isSourcePresent() && network.arrivals == 1 && network.spawns == 0);
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    // <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    // The complete scheduled turn now exercises the trade refresh directly.
    assert(players[THIRD].tradeRefreshes == 2 && players[SECOND].tradeRefreshes == 0);
    assert(players[FIRST].attitudeRefreshes == 3);
    assert(players[SECOND].attitudeRefreshes == 5 && players[THIRD].attitudeRefreshes == 5);
    assert(players[FIRST].worstEnemyRefreshes == 0 && players[SECOND].worstEnemyRefreshes == 0);
    // </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    assert(managingCity.yieldRefreshes == 1 && sharedCity.yieldRefreshes == 1);
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    network.unitEntered(unit, plot);
    assert(network.entries == 2);
    return 0;
}
'''


def section(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2]
                        / 'CvGameCoreDLL/PortalNetwork.cpp')
    parser.add_argument('--compiler', default='g++')
    args = parser.parse_args()
    code = args.source.read_text(encoding='latin-1')
    definitions = [section(code, signature) for signature in (
        'void PortalNetwork::reset()', 'void PortalNetwork::init()',
        'bool PortalNetwork::checkSourcePresent(',
        'bool PortalNetwork::sourceLeaderChanged(',
        'bool PortalNetwork::refreshSourceAvailability(',
        # <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
        'void PortalNetwork::updateLinks(', 'void PortalNetwork::refreshAttitudes(')]
        # </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    # <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    definitions.extend(section(code, signature) for signature in (
        'void PortalNetwork::doTurn()', 'int PortalNetwork::countActiveLinks('))
    # </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    # <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    definitions.extend(section(code, signature) for signature in (
        'void PortalNetwork::featureChanged(', 'int PortalNetwork::findPortal(',
        'PortalNetwork::Portal const* PortalNetwork::getPortal(', 'bool PortalNetwork::isLinked('))
    signature = 'void PortalNetwork::refreshFeatureAttitude('
    if signature in code:
        definitions.append(section(code, signature))
    # </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    # <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    definitions.append(section(code, 'bool PortalNetwork::recalibrate('))
    # </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    entry = section(code, 'void PortalNetwork::unitEntered(')
    definitions.append(entry[:entry.index('\n\tint const iPortal')] +
                       '\n\t(void)kUnit; (void)kPlot; ++entries;\n}')
    with tempfile.TemporaryDirectory(prefix='portal-source-lifecycle-') as temp:
        cpp = Path(temp) / 'source.cpp'
        executable = Path(temp) / 'source'
        cpp.write_text(PRELUDE + '\n'.join(definitions) + DRIVER)
        subprocess.run([args.compiler, '-std=c++03', '-pedantic-errors', '-Wall',
                        '-Wextra', '-Werror', '-fno-exceptions', '-fsanitize=undefined',
                        '-fno-sanitize-recover=all', str(cpp), '-o', str(executable)],
                       check=True)
        # <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
        # <XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
        # <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
        for mode in ('required', 'optional', 'features', 'arrivals', 'recalibration'):
        # </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
            subprocess.run([str(executable), mode], check=True)
        # </XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
        # </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    # <XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>
    # <XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    print('PASS: source loss, trade cache, load gate, reactivation and scheduled/direct link diplomacy')
    # </XANA 12-07-2026: ChatGPT exercise direct Portal feature attitude changes>
    # </XANA 12-07-2026: ChatGPT exercise scheduled Portal attitude refresh>


if __name__ == '__main__':
    main()
# </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
