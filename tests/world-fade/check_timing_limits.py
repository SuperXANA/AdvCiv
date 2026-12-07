#!/usr/bin/env python3
"""Exercise the actual World Fade timing code with a bounded, scripted RNG."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
import fixture

# XANA: 12-07-2026 Exercise World Fade timing and RNG limits
CHECKS = r'''
#include <string>

static int checks = 0;
#define CHECK(condition) do { if (!(condition)) { \
    std::cerr << __LINE__ << ": " #condition "\n"; return 1; } ++checks; } while (0)

static void setup(CvMap& map)
{
    GC.game = CvGame();
    g_agents = Agents();
    GC.aAxis[AXIS_WINTER] = CvPlotChangeAxisInfo();
    CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
    axis.aeTerrain[T_GRASS] = T_TUNDRA;
    axis.aeTerrain[T_TUNDRA] = T_SNOW;
    axis.aeTerrain[T_SNOW] = T_PLAINS;
    for (int i = 0; i < NUM_PLOTS; ++i)
    {
        map.plots[i].terrain = TERRAIN_WATER;
        map.plots[i].feature = NO_FEATURE;
    }
    map.plots[0].terrain = T_GRASS;
    Player hearth;
    hearth.eID = PLAYER_0;
    hearth.pStart = &map.plots[0];
    g_agents.players.push_back(hearth);
}

int main()
{
    for (int final = 0; final <= 1; ++final)
    {
        CvMap map;
        setup(map);
        GC.game.bFinalInitialized = final != 0;
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        axis.iTurnsBase = 5;
        axis.iTurnsJitter = 5;
        axis.iTurnsPerDist = 180;
        map.plots[2].terrain = T_GRASS;
        GC.game.rolls.push_back(5);
        GC.game.rolls.push_back(2);
        CHECK(map.applyWorldPlotChangeAxis(AXIS_WINTER) == 2);
        CHECK(map.plots[0].getTempTerrainTimer() == 10);
        CHECK(map.plots[2].getTempTerrainTimer() == 10);
        CHECK(GC.game.widths == std::vector<int>(2, 6));
        CHECK(GC.game.iSyncRolls == 2 * final && GC.game.iMapRolls == 2 * (1 - final));
    }
    {
        CvMap map;
        setup(map);
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        axis.iTurnsJitter = 65535;
        axis.iTurnsBase = -65528;
        const int rolls[] = {32767, 1};
        GC.game.rolls.assign(rolls, rolls + 2);
        CHECK(map.applyWorldPlotChangeAxis(AXIS_WINTER) == 1);
        CHECK(map.plots[0].getTempTerrainTimer() == 7);
        CHECK(GC.game.iMapRolls == 2 && GC.game.iSyncRolls == 0);
    }
    {
        CvMap map;
        setup(map);
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        axis.iTurnsJitter = INT_MAX;
        axis.iTurnsBase = INT_MIN + 8;
        GC.game.bFinalInitialized = true;
        const int rolls[] = {32767, 32767, 1};
        GC.game.rolls.assign(rolls, rolls + 3);
        CHECK(map.applyWorldPlotChangeAxis(AXIS_WINTER) == 1);
        CHECK(map.plots[0].getTempTerrainTimer() == 7);
        CHECK(GC.game.iMapRolls == 0 && GC.game.iSyncRolls == 3);
    }
    {
        CvMap map;
        setup(map);
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        axis.iTurnsPerDist = INT_MAX;
        axis.iTurnsBase = INT_MAX;
        axis.iTurnsMax = INT_MAX;
        map.plots[5].terrain = T_GRASS;
        GC.game.iSpeedPercent = 1000;
        CHECK(map.applyWorldPlotChangeAxis(AXIS_WINTER, 1000) == 2);
        CHECK(map.plots[0].getTempTerrainTimer() == MAX_SHORT);
        CHECK(map.plots[5].getTempTerrainTimer() == MAX_SHORT);
    }
    {
        CvMap map;
        setup(map);
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        PlotTempChangeMap& changes = map.getPlotTempChangeMap();
        changes.setWorldAxis(AXIS_WINTER);
        axis.iRateRandom = 100;
        GC.game.rolls.push_back(123);
        CHECK(changes.doWorldFadeTurn() == 1 && changes.getWorldFadeRate() == 123);
        CHECK(GC.game.widths == std::vector<int>(1, 201));
        axis.iRateMax = INT_MAX;
        axis.iRateRandom = 32767;
        GC.game.rolls.push_back(65534);
        CHECK(changes.doWorldFadeTurn() == 328 && changes.getWorldFadeRate() == 32867);
        CHECK(GC.game.widths.back() == 65535);
        axis.iRateRandom = 32768;
        const int rejectedThenAccepted[] = {32767, 3, 16384, 0};
        GC.game.rolls.insert(GC.game.rolls.end(), rejectedThenAccepted, rejectedThenAccepted + 4);
        CHECK(changes.doWorldFadeTurn() == 329 && changes.getWorldFadeRate() == 32868);
        CHECK(GC.game.iSyncRolls == 6 && GC.game.iMapRolls == 0);
        axis.iRateRandom = INT_MAX;
        axis.iRateBase = INT_MAX;
        const int largestRolls[] = {32767, 32767, 3, 32767, 32767, 2, 0, 0, 0};
        GC.game.rolls.insert(GC.game.rolls.end(), largestRolls, largestRolls + 9);
        CHECK(changes.doWorldFadeTurn() == 21474837 && changes.getWorldFadeRate() == INT_MAX);
        CHECK(changes.doWorldFadeTurn() == 0 && changes.getWorldFadeRate() == 0);
        CHECK(GC.game.iSyncRolls == 15);
    }
    {
        CvMap map;
        setup(map);
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        PlotTempChangeMap& changes = map.getPlotTempChangeMap();
        changes.setWorldAxis(AXIS_WINTER);
        axis.iRateBase = 99;
        axis.iRateMax = INT_MAX;
        CHECK(changes.doWorldFadeTurn() == 0);
        axis.iRateBase = INT_MAX;
        CHECK(changes.doWorldFadeTurn() == 21474837);
        CHECK(changes.doWorldFadeTurn() == 21474836);
        g_agents.teams.resize(3);
        g_agents.teams[0].iWars = g_agents.teams[1].iWars = 1;
        axis.iRateWar = -INT_MAX;
        changes.doWorldFadeTurn();
        CHECK(changes.getWorldFadeRate() == 715827883);
        g_agents.teams[0].iWars = g_agents.teams[1].iWars = 0;
        axis.iRatePeace = INT_MAX;
        changes.doWorldFadeTurn();
        CHECK(changes.getWorldFadeRate() == INT_MAX);
        axis.iRateBase = 100;
        axis.iRateWar = axis.iRatePeace = 0;
        axis.iRateLead = INT_MIN;
        g_agents.players.resize(3);
        for (int i = 0; i < 3; ++i)
        {
            g_agents.players[i].eID = static_cast<PlayerTypes>(i);
            GC.game.aiScore[i] = INT_MAX;
        }
        changes.doWorldFadeTurn();
        CHECK(changes.getWorldFadeRate() == 100);
        GC.game.aiScore[1] = GC.game.aiScore[2] = 1;
        changes.doWorldFadeTurn();
        CHECK(changes.getWorldFadeRate() == 0);
        axis.iRateLead = INT_MAX;
        changes.doWorldFadeTurn();
        CHECK(changes.getWorldFadeRate() == INT_MAX);
        int const errorsBefore = fixtureErrors();
        axis.iRateMin = 50;
        axis.iRateMax = -1;
        changes.doWorldFadeTurn();
        CHECK(changes.getWorldFadeRate() == 50 && fixtureErrors() == errorsBefore + 1);
    }
    {
        CvMap map;
        setup(map);
        CvPlotChangeAxisInfo& axis = GC.aAxis[AXIS_WINTER];
        axis.iHearthDepth = 3;
        axis.iTurnsBase = 3;
        axis.iRateBase = 700;
        axis.iRateMax = INT_MAX;
        axis.aeFeature[F_JUNGLE] = F_FOREST;
        axis.aeFeature[F_FOREST] = F_FLOOD;
        axis.aeFeature[F_FLOOD] = F_OASIS;
        CvPlot& plot = map.plots[0];
        plot.feature = F_JUNGLE;
        CHECK(map.applyWorldPlotChangeAxis(AXIS_WINTER) == 1);
        CHECK(plot.terrain == T_PLAINS && plot.feature == F_OASIS);
        plot.sceneryWrites.clear();
        map.doTurn();
        CHECK(plot.terrain == T_TUNDRA && plot.feature == F_FOREST);
        CHECK(plot.getTempTerrainTimer() == 2 && plot.getTempFeatureTimer() == 2);
        CHECK(std::string(plot.sceneryWrites.begin(), plot.sceneryWrites.end()) == "FFTT");
        axis.iRateBase = INT_MAX;
        map.doTurn();
        CHECK(plot.terrain == T_GRASS && plot.feature == F_JUNGLE);
        CHECK(!plot.isTempTerrain() && !plot.isTempFeature());
        CHECK(map.getWorldPlotChangeAxis() == NO_PLOT_CHANGE_AXIS);
        CHECK(std::string(plot.sceneryWrites.begin(), plot.sceneryWrites.end()) == "FFTTFT");
    }
    std::cout << checks << " timing checks passed\n";
}
'''
# XANA: 12-07-2026 Exercise World Fade timing and RNG limits

if __name__ == "__main__":
    fixture.run(CHECKS)
