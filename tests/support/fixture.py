#!/usr/bin/env python3
"""Shared host fixture for the temporary plot-change tests.

The game DLL only builds with MSVC 7.1 against the full AdvCiv tree. To check
logic on a Linux host, these tests compile the REAL PlotTempChangeMap.h/.cpp
and the REAL bodies of the CvPlot and CvMap functions involved, lifted out of
the source files by signature, against the small engine stand-ins below.

The stand-ins only model what the lifted code touches. They make no claim
about the rest of the engine: yields, sight, plot groups, graphics, the save
stream format and Python are all outside these tests.
"""
from pathlib import Path
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
DLL = ROOT / "CvGameCoreDLL"


def function(source, signature):
    """The full definition that starts at 'signature', braces balanced."""
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


PLOT_FUNCTIONS = (
    ["void CvPlot::setTemp%sType(" % k for k in
     ("Terrain", "Feature", "Bonus", "Improvement", "Route")] +
    ["void CvPlot::changeTemp%sTimer(" % k for k in
     ("Terrain", "Feature", "Bonus", "Improvement", "Route")] +
    ["TerrainTypes CvPlot::getRealTerrainType(",
     "FeatureTypes CvPlot::getRealFeatureType(",
     "int CvPlot::getRealFeatureVariety(",
     "int CvPlot::getTempTerrainTimer(",
     "int CvPlot::getTempFeatureTimer(",
     "void CvPlot::clearTempTerrain(",
     "void CvPlot::clearTempFeature(",
     "void CvPlot::setPermanentTerrainType(",
     "void CvPlot::setPermanentFeatureType(",
     "TerrainTypes CvPlot::getAxisTerrain(",
     "FeatureTypes CvPlot::getAxisFeature(",
     "bool CvPlot::applyPlotChangeAxis(",
     "void CvPlot::noteTerrainSet(",
     "void CvPlot::noteFeatureSet("])

MAP_FUNCTIONS = [
    "void CvMap::doTurn(",
    "int CvMap::applyWorldPlotChangeAxis(",
    "PlotChangeAxisTypes CvMap::getWorldPlotChangeAxis(",
    "int CvMap::getWorldFadeRate(",
]

# ---------------------------------------------------------------- stand-ins
CORE_H = r'''
#pragma once
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstddef>
#include <map>
#include <utility>
#include <vector>

#define MAX_CHAR 0x7f
#define MAX_SHORT 0x7fff
#define MAX_INT 0x7fffffff
#define FOR_EACH_ENUM(Name) \
    for (Name##Types eLoop##Name = static_cast<Name##Types>(0); \
        eLoop##Name < getEnumLength(static_cast<Name##Types>(0)); \
        eLoop##Name = static_cast<Name##Types>(eLoop##Name + 1))

// Six plots in a row; tests place hearths and water as they need.
enum PlotNumTypes { PLOT_0, PLOT_1, PLOT_2, PLOT_3, PLOT_4, PLOT_5, NUM_PLOTS };
inline PlotNumTypes getEnumLength(PlotNumTypes) { return NUM_PLOTS; }
/*  Terrains on a line from hot to cold, plus one water terrain. The old
    tests only use the first three as anonymous values. */
enum TerrainTypes { NO_TERRAIN = -1, TERRAIN_0, TERRAIN_1, TERRAIN_2,
    TERRAIN_3, TERRAIN_4, TERRAIN_WATER, NUM_TERRAINS,
    T_DESERT = TERRAIN_0, T_PLAINS = TERRAIN_1, T_GRASS = TERRAIN_2,
    T_TUNDRA = TERRAIN_3, T_SNOW = TERRAIN_4 };
enum FeatureTypes { NO_FEATURE = -1, FEATURE_0, FEATURE_1, FEATURE_2,
    FEATURE_3, NUM_FEATURES,
    F_FOREST = FEATURE_0, F_JUNGLE = FEATURE_1, F_FLOOD = FEATURE_2,
    F_OASIS = FEATURE_3 };
enum BonusTypes { NO_BONUS = -1, BONUS_0, BONUS_1, BONUS_2 };
enum ImprovementTypes { NO_IMPROVEMENT = -1, IMPROVEMENT_0, IMPROVEMENT_1, IMPROVEMENT_2 };
enum RouteTypes { NO_ROUTE = -1, ROUTE_0, ROUTE_1, ROUTE_2 };
enum PlotChangeAxisTypes { NO_PLOT_CHANGE_AXIS = -1, AXIS_WINTER, AXIS_NOON,
    AXIS_EVERFREE, NUM_AXES };
enum PlayerTypes { NO_PLAYER = -1, PLAYER_0, PLAYER_1, PLAYER_2, NUM_PLAYERS };
enum AgentStatusPredicate { CIV_ALIVE, MAJOR_CIV };
enum DirtyBits { MinimapTexture_DIRTY_BIT, GlobeTexture_DIRTY_BIT };

inline int range(int iNum, int iLow, int iHigh)
{
    assert(iHigh >= iLow);
    return iNum < iLow ? iLow : (iNum > iHigh ? iHigh : iNum);
}

int fixtureErrors();
void fixtureError(char const* szMsg);
#define FErrorMsg(msg) fixtureError(msg)
// XANA: 12-07-2026 Exercise World Fade timing and RNG limits
#include <stdint.h>
#define FAssert(expr) assert(expr)
#define FAssertMsg(expr, msg) do { if (!(expr)) fixtureError(msg); } while (0)
#define __int64 int64_t
#define CALL_LOC_STR "World Fade fixture"
// XANA: 12-07-2026 Exercise World Fade timing and RNG limits

struct FDataStreamBase
{
    std::vector<int> ints; size_t pos;
    FDataStreamBase() : pos(0) {}
    void Write(int i) { ints.push_back(i); }
    void Read(int* pi) { assert(pos < ints.size()); *pi = ints[pos++]; }
};

template<class V> struct DefaultValue { static V get() { return static_cast<V>(-1); } };
template<> struct DefaultValue<int> { static int get() { return 0; } };
/*  Same interface as the game's ArrayEnumMap as far as the code under test
    goes. Checks that values fit the compact type and streams as ints. */
template<class E, class V, class CV = V> class ArrayEnumMap
{
    std::map<E, CV> values;
public:
    V get(E key) const
    {
        typename std::map<E, CV>::const_iterator i = values.find(key);
        return i == values.end() ? DefaultValue<V>::get() : static_cast<V>(i->second);
    }
    void set(E key, V value)
    {
        if (sizeof(CV) == sizeof(short))
            assert(static_cast<int>(value) >= SHRT_MIN && static_cast<int>(value) <= SHRT_MAX);
        if (sizeof(CV) == sizeof(char))
            assert(static_cast<int>(value) >= SCHAR_MIN && static_cast<int>(value) <= SCHAR_MAX);
        // Default values aren't stored, so an untouched map streams as empty
        if (value == DefaultValue<V>::get()) values.erase(key);
        else values[key] = static_cast<CV>(value);
    }
    void reset() { values.clear(); }
    void write(FDataStreamBase* pStream) const
    {
        pStream->Write(static_cast<int>(values.size()));
        for (typename std::map<E, CV>::const_iterator i = values.begin(); i != values.end(); ++i)
        {
            pStream->Write(static_cast<int>(i->first));
            pStream->Write(static_cast<int>(i->second));
        }
    }
    void read(FDataStreamBase* pStream)
    {
        values.clear();
        int n = 0; pStream->Read(&n);
        for (int i = 0; i < n; i++)
        {
            int k = 0, v = 0; pStream->Read(&k); pStream->Read(&v);
            values[static_cast<E>(k)] = static_cast<CV>(v);
        }
    }
};

// ---- XML info stand-ins, filled in by each test
struct TerrainInfo { bool bWater; TerrainInfo() : bWater(false) {} bool isWater() const { return bWater; } };
struct FeatureArt { int getNumVarieties() const { return 64; } };
struct CvFeatureInfo
{
    bool abTerrain[NUM_TERRAINS]; bool bFlat, bNoRiver, bNeedsRiver; FeatureArt art;
    CvFeatureInfo() : bFlat(false), bNoRiver(false), bNeedsRiver(false)
    { for (int i = 0; i < NUM_TERRAINS; i++) abTerrain[i] = true; }
    bool isTerrain(int i) const { return abTerrain[i]; }
    bool isRequiresFlatlands() const { return bFlat; }
    bool isNoRiver() const { return bNoRiver; }
    bool isRequiresRiver() const { return bNeedsRiver; }
    FeatureArt const* getArtInfo() const { return &art; }
};
struct CvPlotChangeAxisInfo
{
    TerrainTypes aeTerrain[NUM_TERRAINS]; FeatureTypes aeFeature[NUM_FEATURES];
    bool abRemoved[NUM_FEATURES]; FeatureTypes aeGrowth[NUM_TERRAINS];
    int iGrowthPercent, iWorldDepth, iHearthDepth, iHearthRadius;
    int iTurnsBase, iTurnsPerDist, iTurnsJitter, iTurnsMax;
    int iRateBase, iRateWar, iRatePeace, iRateLead, iRateRandom, iRateMin, iRateMax;
    CvPlotChangeAxisInfo() : iGrowthPercent(100), iWorldDepth(1), iHearthDepth(1),
        iHearthRadius(0), iTurnsBase(10), iTurnsPerDist(0), iTurnsJitter(0), iTurnsMax(50),
        iRateBase(100), iRateWar(0), iRatePeace(0), iRateLead(0), iRateRandom(0),
        iRateMin(0), iRateMax(200)
    {
        for (int i = 0; i < NUM_TERRAINS; i++) { aeTerrain[i] = NO_TERRAIN; aeGrowth[i] = NO_FEATURE; }
        for (int i = 0; i < NUM_FEATURES; i++) { aeFeature[i] = NO_FEATURE; abRemoved[i] = false; }
    }
    TerrainTypes getReplacementTerrain(int i) const { return aeTerrain[i]; }
    FeatureTypes getReplacementFeature(int i) const { return aeFeature[i]; }
    bool isFeatureRemoved(int i) const { return abRemoved[i]; }
    FeatureTypes getTerrainFeatureGrowth(int i) const { return aeGrowth[i]; }
    int getFeatureGrowthPercent() const { return iGrowthPercent; }
    int getWorldDepth() const { return iWorldDepth; }
    int getHearthDepth() const { return iHearthDepth; }
    int getHearthRadius() const { return iHearthRadius; }
    int getStageTurnsBase() const { return iTurnsBase; }
    int getStageTurnsPerDistancePercent() const { return iTurnsPerDist; }
    int getStageTurnsJitter() const { return iTurnsJitter; }
    int getStageTurnsMax() const { return iTurnsMax; }
    int getFadeRateBase() const { return iRateBase; }
    int getFadeRateWarModifier() const { return iRateWar; }
    int getFadeRatePeaceBonus() const { return iRatePeace; }
    int getFadeRateScoreLeadModifier() const { return iRateLead; }
    int getFadeRateRandom() const { return iRateRandom; }
    int getFadeRateMin() const { return iRateMin; }
    int getFadeRateMax() const { return iRateMax; }
};

class CvPlot;
class CvMap;
// XANA: 12-07-2026 Exercise World Fade timing and RNG limits
class CvRandom
{
public:
    bool synchronized;
    explicit CvRandom(bool sync) : synchronized(sync) {}
    static int getRange() { return 65535; }
    unsigned short get(int iNum, char const*);
};
// XANA: 12-07-2026 Exercise World Fade timing and RNG limits
struct CvGame
{
    bool bFinalInitialized; int iSpeedPercent; int aiScore[NUM_PLAYERS];
    std::vector<int> rolls; size_t roll; int iSyncRolls, iMapRolls;
    // XANA: 12-07-2026 Exercise World Fade timing and RNG limits
    CvRandom synchronizedRng, setupRng;
    std::vector<int> widths;
    CvGame() : bFinalInitialized(false), iSpeedPercent(100), roll(0), iSyncRolls(0), iMapRolls(0),
        synchronizedRng(true), setupRng(false)
    { for (int i = 0; i < NUM_PLAYERS; i++) aiScore[i] = 0; }
    bool isFinalInitialized() const { return bFinalInitialized; }
    int getSpeedPercent() const { return iSpeedPercent; }
    int getPlayerScore(PlayerTypes e) const { return aiScore[e]; }
    // Scripted numbers, so a test knows exactly what was rolled
    int next(int iNum)
    {
        assert(iNum > 0 && iNum <= CvRandom::getRange());
        widths.push_back(iNum);
        int r = (roll < rolls.size() ? rolls[roll++] : 0);
        return r % iNum;
    }
    // XANA: 12-07-2026 Exercise World Fade timing and RNG limits
    int syncRand(int iNum) { ++iSyncRolls; return next(iNum); }
    int mapRand(int iNum) { ++iMapRolls; return next(iNum); }
};
struct Engine { int iRebuilds; Engine() : iRebuilds(0) {} void RebuildAllPlots() { ++iRebuilds; } void SetDirty(DirtyBits, bool) {} };
struct DLLUtility { Engine engine; Engine* getEngineIFace() { return &engine; } };
extern DLLUtility* gDLL;

struct Globals
{
    CvMap* pMap; CvGame game; bool bGraphics;
    TerrainInfo aTerrain[NUM_TERRAINS]; CvFeatureInfo aFeature[NUM_FEATURES];
    CvPlotChangeAxisInfo aAxis[NUM_AXES];
    int iAxisCount;
    Globals() : pMap(NULL), bGraphics(false), iAxisCount(NUM_AXES) { aTerrain[TERRAIN_WATER].bWater = true; }
    CvMap& getMap() { assert(pMap != NULL); return *pMap; }
    CvGame& getGame() { return game; }
    bool IsGraphicsInitialized() const { return bGraphics; }
    TerrainInfo const& getInfo(TerrainTypes e) const { assert(e >= 0 && e < NUM_TERRAINS); return aTerrain[e]; }
    CvFeatureInfo const& getInfo(FeatureTypes e) const { assert(e >= 0 && e < NUM_FEATURES); return aFeature[e]; }
    int getNumPlotChangeAxisInfos() const { return iAxisCount; }
    CvPlotChangeAxisInfo const& getInfo(PlotChangeAxisTypes e) const { assert(e >= 0 && e < iAxisCount); return aAxis[e]; }
};
extern Globals GC;
// XANA: 12-07-2026 Exercise World Fade timing and RNG limits
inline unsigned short CvRandom::get(int iNum, char const*)
{
    return static_cast<unsigned short>(synchronized ? GC.game.syncRand(iNum) : GC.game.mapRand(iNum));
}
inline CvRandom& syncRand() { return GC.game.synchronizedRng; }
inline CvRandom& mapRand() { return GC.game.setupRng; }
// XANA: 12-07-2026 Exercise World Fade timing and RNG limits
#define SyncRandNum(iNum) GC.getGame().syncRand(iNum)
#define MapRandNum(iNum) GC.getGame().mapRand(iNum)
'''

PLOT_H = r'''
#pragma once
/*  Stand-in for CvPlot. The functions marked REAL are declared here and
    defined by the bodies lifted from CvPlot.cpp. */
class CvPlot
{
    PlotNumTypes id;
public:
    TerrainTypes terrain; FeatureTypes feature; BonusTypes bonus;
    ImprovementTypes improvement; RouteTypes route;
    int variety, changes[5], turns;
    // XANA: 12-07-2026 Exercise World Fade timing and RNG limits
    std::vector<char> sceneryWrites;
    // XANA: 12-07-2026 Exercise World Fade timing and RNG limits
    bool bHills, bPeak, bRiver, bCity;
    explicit CvPlot(PlotNumTypes p = PLOT_0) : id(p), terrain(TERRAIN_1), feature(FEATURE_1),
        bonus(BONUS_1), improvement(IMPROVEMENT_1), route(ROUTE_1), variety(2), turns(0),
        bHills(false), bPeak(false), bRiver(false), bCity(false)
    { for (int i = 0; i < 5; ++i) changes[i] = 0; }
    void setID(PlotNumTypes p) { id = p; }
    PlotNumTypes plotNum() const { return id; }
    void doTurn() { ++turns; }
    bool isWater() const { return terrain == TERRAIN_WATER; }
    bool isHills() const { return bHills; }
    bool isPeak() const { return bPeak; }
    bool isRiver() const { return bRiver; }
    bool isCity() const { return bCity; }
    bool isFeature() const { return feature != NO_FEATURE; }
    // As in the game: an occupied plot can't take a feature, nor wrong terrain
    bool canHaveFeature(FeatureTypes e) const
    {
        if (e == NO_FEATURE) return true;
        if (isFeature() || bPeak || bCity) return false;
        return GC.getInfo(e).isTerrain(terrain);
    }
    // Like the real setters, these report each write through note...Set first
    // XANA: 12-07-2026 Exercise World Fade timing and RNG limits
    void setTerrainType(TerrainTypes t, bool = true, bool = true)
    {
        if (t != terrain)
        {
            noteTerrainSet(t); terrain = t; ++changes[0];
            sceneryWrites.push_back('T');
        }
    }
    void setFeatureType(FeatureTypes t, int v = -1)
    {   // The game resolves -1 to a variety by latitude; any fixed one will do
        if (t == NO_FEATURE) v = 0; else if (v == -1) v = 7;
        if (t == feature && v == variety) return;
        noteFeatureSet(t);
        feature = t; variety = v; ++changes[1];
        sceneryWrites.push_back('F');
    }
    // XANA: 12-07-2026 Exercise World Fade timing and RNG limits
    void setBonusType(BonusTypes t) { bonus = t; ++changes[2]; }
    void setImprovementType(ImprovementTypes t) { improvement = t; ++changes[3]; }
    void setRouteType(RouteTypes t, bool = true) { route = t; ++changes[4]; }
    TerrainTypes getTerrainType() const { return terrain; }
    FeatureTypes getFeatureType() const { return feature; }
    int getFeatureVariety() const { return variety; }
    BonusTypes getBonusType() const { return bonus; }
    ImprovementTypes getImprovementType() const { return improvement; }
    RouteTypes getRouteType() const { return route; }
    void setTempChangeView(TerrainTypes t, FeatureTypes f, int v) { terrain = t; feature = f; variety = v; }
    // REAL
    void setTempTerrainType(TerrainTypes, int);
    void setTempFeatureType(FeatureTypes, int, int);
    void setTempBonusType(BonusTypes, int);
    void setTempImprovementType(ImprovementTypes, int);
    void setTempRouteType(RouteTypes, int);
    // XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
    void changeTempTerrainTimer(int, bool = true);
    void changeTempFeatureTimer(int, bool = true);
    // XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
    void changeTempBonusTimer(int, bool = true) const;
    void changeTempImprovementTimer(int, bool = true) const;
    void changeTempRouteTimer(int, bool = true) const;
    TerrainTypes getRealTerrainType() const;
    FeatureTypes getRealFeatureType() const;
    int getRealFeatureVariety() const;
    bool isTempTerrain() const { return (getTempTerrainTimer() > 0); }
    bool isTempFeature() const { return (getTempFeatureTimer() > 0); }
    int getTempTerrainTimer() const;
    int getTempFeatureTimer() const;
    void clearTempTerrain();
    void clearTempFeature();
    void setPermanentTerrainType(TerrainTypes, bool = true, bool = true);
    void setPermanentFeatureType(FeatureTypes, int = -1);
    bool applyPlotChangeAxis(PlotChangeAxisTypes, int, int);
    TerrainTypes getAxisTerrain(PlotChangeAxisTypes, int, TerrainTypes) const;
    FeatureTypes getAxisFeature(PlotChangeAxisTypes, int, FeatureTypes, TerrainTypes) const;
    void noteTerrainSet(TerrainTypes);
    void noteFeatureSet(FeatureTypes);
};
'''

MAP_H = r'''
#pragma once
#include "CvPlot.h"
class PlotTempChangeMap;
/*  Stand-in for CvMap: six plots in a row. The functions marked REAL are
    defined by the bodies lifted from CvMap.cpp. */
class CvMap
{
public:
    CvPlot plots[NUM_PLOTS];
    PlotTempChangeMap* m_pTempChangesMap;
    CvMap();
    ~CvMap();
    int numPlots() const { return NUM_PLOTS; }
    CvPlot& getPlotByIndex(int i) { return plots[i]; }
    PlotTempChangeMap& getPlotTempChangeMap() { return *m_pTempChangesMap; }
    bool hasPlotTempChangeMap() const { return m_pTempChangesMap != NULL; }
    PlotTempChangeMap const& getPlotTempChangeMap() const { return *m_pTempChangesMap; }
    int stepDistance(CvPlot const* p1, CvPlot const* p2) const
    {
        int d = static_cast<int>(p1->plotNum()) - static_cast<int>(p2->plotNum());
        return d < 0 ? -d : d;
    }
    // REAL
    void doTurn();
    int applyWorldPlotChangeAxis(PlotChangeAxisTypes eAxis, int iTurnsPercent = 100);
    PlotChangeAxisTypes getWorldPlotChangeAxis() const;
    int getWorldFadeRate() const;
};
'''

COREAI_H = r'''
#pragma once
#include "CvMap.h"
/*  Stand-ins for the player and team iterators. Tests fill in who is alive,
    who is at war and where each player starts. */
struct Team { int iWars; Team() : iWars(0) {} int getNumWars() const { return iWars; } };
struct Player
{
    PlayerTypes eID; CvPlot* pStart;
    Player() : eID(NO_PLAYER), pStart(NULL) {}
    PlayerTypes getID() const { return eID; }
    CvPlot* getStartingPlot() const { return pStart; }
};
struct Agents { std::vector<Team> teams; std::vector<Player> players; };
extern Agents g_agents;
template<AgentStatusPredicate eSTATUS> class TeamIter
{
    size_t i;
public:
    TeamIter() : i(0) {}
    bool hasNext() const { return i < g_agents.teams.size(); }
    TeamIter& operator++() { ++i; return *this; }
    Team* operator->() const { return &g_agents.teams[i]; }
};
template<AgentStatusPredicate eSTATUS> class PlayerIter
{
    size_t i;
public:
    PlayerIter() : i(0) {}
    bool hasNext() const { return i < g_agents.players.size(); }
    PlayerIter& operator++() { ++i; return *this; }
    Player* operator->() const { return &g_agents.players[i]; }
};
'''

PLOTRANGE_H = r'''
#pragma once
#include "CvMap.h"
// The plots within iRadius of the center, on the fixture's row of plots
class SquareIter
{
    int i, last;
public:
    SquareIter(CvPlot const& kCenter, int iRadius)
    {
        i = std::max(0, static_cast<int>(kCenter.plotNum()) - iRadius);
        last = std::min(NUM_PLOTS - 1, static_cast<int>(kCenter.plotNum()) + iRadius);
    }
    bool hasNext() const { return i <= last; }
    SquareIter& operator++() { ++i; return *this; }
    CvPlot& operator*() const { return GC.getMap().getPlotByIndex(i); }
};
'''

GLOBALS_CPP = r'''
#include "CvGameCoreDLL.h"
#include "PlotTempChangeMap.h"
#include "CoreAI.h"
#include <iostream>
Globals GC;
Agents g_agents;
static DLLUtility g_dll;
DLLUtility* gDLL = &g_dll;
static int g_iErrors = 0;
int fixtureErrors() { return g_iErrors; }
void fixtureError(char const*) { ++g_iErrors; }
CvMap::CvMap() : m_pTempChangesMap(new PlotTempChangeMap)
{
    for (int i = 0; i < NUM_PLOTS; i++)
        plots[i].setID(static_cast<PlotNumTypes>(i));
    GC.pMap = this;
}
CvMap::~CvMap() { delete m_pTempChangesMap; if (GC.pMap == this) GC.pMap = NULL; }
'''


def run(checks_cpp, announce=None):
    """Build the fixture around checks_cpp (which defines main) and run it."""
    plot_src = (DLL / "CvPlot.cpp").read_text(encoding="latin-1")
    map_src = (DLL / "CvMap.cpp").read_text(encoding="latin-1")
    prelude = ('#include "CvGameCoreDLL.h"\n#include "PlotTempChangeMap.h"\n'
               '#include "CoreAI.h"\n')
    lifted_plot = prelude + "\n\n".join(function(plot_src, s) for s in PLOT_FUNCTIONS)
    lifted_map = prelude + "\n\n".join(function(map_src, s) for s in MAP_FUNCTIONS)
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        (tmp / "CvGameCoreDLL.h").write_text(CORE_H)
        (tmp / "CvPlot.h").write_text(PLOT_H)
        (tmp / "CvMap.h").write_text(MAP_H)
        (tmp / "CoreAI.h").write_text(COREAI_H)
        (tmp / "PlotRange.h").write_text(PLOTRANGE_H)
        (tmp / "CvInfo_Terrain.h").write_text("#pragma once\n")
        for name in ("PlotTempChangeMap.h", "PlotTempChangeMap.cpp"):
            (tmp / name).write_text((DLL / name).read_text(encoding="latin-1"))
        (tmp / "lifted_plot.cpp").write_text(lifted_plot)
        (tmp / "lifted_map.cpp").write_text(lifted_map)
        (tmp / "globals.cpp").write_text(GLOBALS_CPP)
        (tmp / "checks.cpp").write_text(
            prelude + "#include <iostream>\n" + checks_cpp)
        sources = ["PlotTempChangeMap.cpp", "lifted_plot.cpp", "lifted_map.cpp",
                   "globals.cpp", "checks.cpp"]
        subprocess.run(
            ["g++", "-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic",
             "-fno-exceptions", "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g",
             "-I" + str(tmp)] + [str(tmp / s) for s in sources] +
            ["-o", str(tmp / "checks")], check=True)
        env = dict(os.environ)
        env.setdefault("ASAN_OPTIONS", "detect_leaks=1")
        env.setdefault("UBSAN_OPTIONS", "halt_on_error=1")
        subprocess.run([str(tmp / "checks")], check=True, env=env)
    if announce:
        print(announce)
