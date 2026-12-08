#!/usr/bin/env python3
"""Staged plot changes and the world fade, on the shared host fixture.

Compiles the real PlotTempChangeMap and the real CvPlot/CvMap function bodies
(see tests/support/fixture.py for what is real and what is a stand-in) and
walks them through the cases the world fade depends on.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
import fixture

CHECKS = r'''
static void resetWorld()
{
    GC.game = CvGame();
    GC.bGraphics = false;
    GC.iAxisCount = NUM_AXES;
    g_agents = Agents();
    for (int i = 0; i < NUM_FEATURES; i++) GC.aFeature[i] = CvFeatureInfo();
    // Winter: every land terrain one step colder; jungle thins out, flood plains freeze over
    CvPlotChangeAxisInfo w;
    w.aeTerrain[T_DESERT] = T_TUNDRA; w.aeTerrain[T_PLAINS] = T_TUNDRA;
    w.aeTerrain[T_GRASS] = T_TUNDRA; w.aeTerrain[T_TUNDRA] = T_SNOW;
    w.aeFeature[F_JUNGLE] = F_FOREST; w.abRemoved[F_FLOOD] = true;
    w.iWorldDepth = 2; w.iHearthDepth = 1; w.iHearthRadius = 1;
    w.iTurnsBase = 2; w.iTurnsPerDist = 100; w.iTurnsMax = 5;
    GC.aAxis[AXIS_WINTER] = w;
    // Noon: one step hotter; forests burn
    CvPlotChangeAxisInfo n;
    n.aeTerrain[T_SNOW] = T_TUNDRA; n.aeTerrain[T_TUNDRA] = T_PLAINS;
    n.aeTerrain[T_GRASS] = T_PLAINS; n.aeTerrain[T_PLAINS] = T_DESERT;
    n.aeFeature[F_JUNGLE] = F_FOREST; n.abRemoved[F_FOREST] = true;
    n.iWorldDepth = 2; n.iTurnsMax = 5;
    GC.aAxis[AXIS_NOON] = n;
    // Everfree: nothing happens to the ground; woods grow, then thicken
    CvPlotChangeAxisInfo e;
    e.aeGrowth[T_GRASS] = F_FOREST; e.aeGrowth[T_PLAINS] = F_FOREST;
    e.aeFeature[F_FOREST] = F_JUNGLE;
    e.iWorldDepth = 2; e.iTurnsMax = 4;
    GC.aAxis[AXIS_EVERFREE] = e;
    // Jungle only stands on grass
    for (int i = 0; i < NUM_TERRAINS; i++) GC.aFeature[F_JUNGLE].abTerrain[i] = (i == T_GRASS);
}
static void land(CvMap& m, int i, TerrainTypes t, FeatureTypes f = NO_FEATURE)
{
    m.plots[i].terrain = t; m.plots[i].feature = f; m.plots[i].variety = (f == NO_FEATURE ? 0 : 2);
}
static void allLand(CvMap& m, TerrainTypes t)
{
    for (int i = 0; i < NUM_PLOTS; i++) land(m, i, t);
}
static void turns(CvMap& m, int n) { for (int i = 0; i < n; i++) m.doTurn(); }
#define CHECK(c) do { if (!(c)) { std::cerr << "FAILED line " << __LINE__ << ": " #c "\n"; return 1; } ++g_iChecks; } while (0)
static int g_iChecks = 0;

int main()
{
    // Axis ordinals can remain in local state from a larger XML table.
    {
        resetWorld(); CvMap m; CvPlot& p = m.plots[0];
        land(m, 0, T_GRASS, F_JUNGLE);
        m.getPlotTempChangeMap().setWorldAxis(AXIS_NOON);
        FDataStreamBase stream;
        m.getPlotTempChangeMap().write(&stream);
        GC.iAxisCount = 1;
        CHECK(!p.applyPlotChangeAxis(AXIS_NOON, 2, 3));
        CHECK(m.applyWorldPlotChangeAxis(AXIS_NOON) == 0);
        CHECK(p.getAxisTerrain(AXIS_NOON, 2, T_GRASS) == T_GRASS);
        CHECK(p.getAxisFeature(AXIS_NOON, 2, F_JUNGLE, T_GRASS) == F_JUNGLE);
        CHECK(p.terrain == T_GRASS && p.feature == F_JUNGLE);
        CHECK(GC.game.iSyncRolls == 0 && GC.game.iMapRolls == 0);
        PlotTempChangeMap loaded;
        loaded.read(&stream, true);
        CHECK(loaded.getWorldAxis() == NO_PLOT_CHANGE_AXIS);
        CHECK(loaded.getWorldFadeRate() == 100 && loaded.doWorldFadeTurn() == 1);
        m.getPlotTempChangeMap().setWorldAxis(AXIS_NOON);
        CHECK(m.getWorldPlotChangeAxis() == NO_PLOT_CHANGE_AXIS);
        CHECK(p.applyPlotChangeAxis(AXIS_WINTER, 2, 3));
    }
    // --- A. Walking the axis from the real terrain; the walk saturates.
    {
        resetWorld(); CvMap m; CvPlot& p = m.plots[0];
        CHECK(p.getAxisTerrain(AXIS_WINTER, 1, T_GRASS) == T_TUNDRA);
        CHECK(p.getAxisTerrain(AXIS_WINTER, 2, T_GRASS) == T_SNOW);
        CHECK(p.getAxisTerrain(AXIS_WINTER, 9, T_GRASS) == T_SNOW);
        CHECK(p.getAxisTerrain(AXIS_WINTER, 2, T_TUNDRA) == T_SNOW);
        CHECK(p.getAxisTerrain(AXIS_WINTER, 2, T_SNOW) == T_SNOW);
        CHECK(p.getAxisTerrain(AXIS_NOON, 2, T_GRASS) == T_DESERT);
        CHECK(p.getAxisTerrain(NO_PLOT_CHANGE_AXIS, 2, T_GRASS) == T_GRASS);
        // A table entry that would turn land into water is never followed
        GC.aAxis[AXIS_WINTER].aeTerrain[T_SNOW] = TERRAIN_WATER;
        CHECK(p.getAxisTerrain(AXIS_WINTER, 3, T_GRASS) == T_SNOW);
    }
    // --- B. Two stages on one plot: Snow, then Tundra, then the real Grass.
    {
        resetWorld(); CvMap m; CvPlot& p = m.plots[0]; land(m, 0, T_GRASS, F_JUNGLE);
        PlotTempChangeMap& c = m.getPlotTempChangeMap();
        CHECK(p.applyPlotChangeAxis(AXIS_WINTER, 2, 3));
        CHECK(p.terrain == T_SNOW && p.feature == F_FOREST);
        CHECK(p.getRealTerrainType() == T_GRASS && p.getRealFeatureType() == F_JUNGLE);
        CHECK(p.getRealFeatureVariety() == 2);
        CHECK(p.getTempTerrainTimer() == 3 && p.getTempFeatureTimer() == 3);
        CHECK(c.getTerrainAxis(p) == AXIS_WINTER && c.getTerrainDepth(p) == 2);
        turns(m, 2);
        CHECK(p.terrain == T_SNOW && p.getTempTerrainTimer() == 1);
        turns(m, 1); // stage one runs out
        CHECK(p.terrain == T_TUNDRA && p.feature == F_FOREST);
        CHECK(p.getTempTerrainTimer() == 3 && c.getTerrainDepth(p) == 1);
        CHECK(p.getRealTerrainType() == T_GRASS && p.getRealFeatureType() == F_JUNGLE);
        turns(m, 3); // stage two runs out
        CHECK(p.terrain == T_GRASS && p.feature == F_JUNGLE && p.variety == 2);
        CHECK(!p.isTempTerrain() && !p.isTempFeature());
        CHECK(c.getTerrainAxis(p) == NO_PLOT_CHANGE_AXIS && c.getTerrainDepth(p) == 0);
        CHECK(p.getRealTerrainType() == T_GRASS);
        int const iChanges = p.changes[0];
        turns(m, 5);
        CHECK(p.terrain == T_GRASS && p.changes[0] == iChanges);
        // Water is never touched
        land(m, 1, TERRAIN_WATER);
        CHECK(!m.plots[1].applyPlotChangeAxis(AXIS_WINTER, 2, 3));
        CHECK(m.plots[1].terrain == TERRAIN_WATER && !m.plots[1].isTempTerrain());
        // Flood plains freeze over and come back
        land(m, 2, T_DESERT, F_FLOOD);
        CHECK(m.plots[2].applyPlotChangeAxis(AXIS_WINTER, 2, 1));
        CHECK(m.plots[2].feature == NO_FEATURE && m.plots[2].terrain == T_SNOW);
        turns(m, 1);
        // The terrain steps back; the feature has no further step, so it stays hidden
        CHECK(m.plots[2].feature == NO_FEATURE && m.plots[2].terrain == T_TUNDRA);
        turns(m, 1);
        CHECK(m.plots[2].feature == F_FLOOD && m.plots[2].terrain == T_DESERT);
        CHECK(fixtureErrors() == 0);
    }
    // --- C. The world pass: hearth depth, distance-based stage lengths, water.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS); land(m, 5, TERRAIN_WATER);
        Player pl; pl.eID = PLAYER_0; pl.pStart = &m.plots[0]; g_agents.players.push_back(pl);
        CHECK(m.applyWorldPlotChangeAxis(AXIS_WINTER) == 5);
        CHECK(m.getWorldPlotChangeAxis() == AXIS_WINTER);
        // Hearth (distance 0 and 1): one step only, shortest stages
        CHECK(m.plots[0].terrain == T_TUNDRA && m.plots[0].getTempTerrainTimer() == 2);
        CHECK(m.plots[1].terrain == T_TUNDRA && m.plots[1].getTempTerrainTimer() == 3);
        // Beyond: two steps, base 2 + 1 per plot of distance, at most 5
        CHECK(m.plots[2].terrain == T_SNOW && m.plots[2].getTempTerrainTimer() == 4);
        CHECK(m.plots[3].terrain == T_SNOW && m.plots[3].getTempTerrainTimer() == 5);
        CHECK(m.plots[4].terrain == T_SNOW && m.plots[4].getTempTerrainTimer() == 5);
        CHECK(m.plots[5].terrain == TERRAIN_WATER && !m.plots[5].isTempTerrain());
        CHECK(GC.game.iMapRolls == 0 && GC.game.iSyncRolls == 0); // no jitter, no growth
        CHECK(gDLL->getEngineIFace()->iRebuilds == 0); // no graphics during setup
        turns(m, 2);
        CHECK(m.plots[0].terrain == T_GRASS && m.plots[1].terrain == T_TUNDRA);
        turns(m, 2); // turn 4: plot 2 moves from Snow to Tundra
        CHECK(m.plots[1].terrain == T_GRASS && m.plots[2].terrain == T_TUNDRA);
        CHECK(m.plots[2].getTempTerrainTimer() == 4);
        CHECK(m.getWorldPlotChangeAxis() == AXIS_WINTER);
        turns(m, 6); // turn 10: the farthest plots finish their second stage
        CHECK(m.plots[2].terrain == T_GRASS && m.plots[4].terrain == T_GRASS);
        // The last plot is back: the world's change is over
        CHECK(m.getWorldPlotChangeAxis() == NO_PLOT_CHANGE_AXIS);
        CHECK(!m.getPlotTempChangeMap().isAnyTerrainOrFeatureChange());
    }
    // --- C2. Game speed and the script's percentage scale the stages; jitter comes from the map RNG.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        Player pl; pl.eID = PLAYER_0; pl.pStart = &m.plots[0]; g_agents.players.push_back(pl);
        GC.game.iSpeedPercent = 150;
        m.applyWorldPlotChangeAxis(AXIS_WINTER, 200);
        CHECK(m.plots[0].getTempTerrainTimer() == 6);  // 2 * 1.5 * 2
        CHECK(m.plots[5].getTempTerrainTimer() == 15); // 5 * 1.5 * 2
        resetWorld(); CvMap m2; allLand(m2, T_GRASS);
        g_agents.players.push_back(pl); g_agents.players[0].pStart = &m2.plots[0];
        GC.aAxis[AXIS_WINTER].iTurnsJitter = 2;
        GC.game.rolls.push_back(2); GC.game.rolls.push_back(1); GC.game.rolls.push_back(0);
        m2.applyWorldPlotChangeAxis(AXIS_WINTER);
        CHECK(m2.plots[0].getTempTerrainTimer() == 4 && m2.plots[1].getTempTerrainTimer() == 4);
        CHECK(m2.plots[2].getTempTerrainTimer() == 4);
        CHECK(GC.game.iMapRolls == NUM_PLOTS && GC.game.iSyncRolls == 0);
    }
    // --- D. War and peace set the pace of the world's change, and only of that.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        GC.aAxis[AXIS_WINTER].iRateWar = -100; GC.aAxis[AXIS_WINTER].iRatePeace = 50;
        g_agents.teams.resize(4);
        m.applyWorldPlotChangeAxis(AXIS_WINTER); // no starting plots: all Snow, 5-turn stages
        CHECK(m.plots[0].terrain == T_SNOW && m.plots[0].getTempTerrainTimer() == 5);
        // A spell-style plain timer on plot 5 is not part of the world's change
        m.plots[5].setTempTerrainType(T_DESERT, 6);
        CHECK(m.getPlotTempChangeMap().getTerrainAxis(m.plots[5]) == NO_PLOT_CHANGE_AXIS);
        for (int i = 0; i < 4; i++) g_agents.teams[i].iWars = 1; // everyone at war: pace 0
        turns(m, 3);
        CHECK(m.getWorldFadeRate() == 0);
        CHECK(m.plots[0].getTempTerrainTimer() == 5);
        CHECK(m.plots[5].getTempTerrainTimer() == 3); // the plain timer kept its own pace
        g_agents.teams[2].iWars = g_agents.teams[3].iWars = 0; // half at war: pace 50
        turns(m, 2);
        CHECK(m.getWorldFadeRate() == 50 && m.plots[0].getTempTerrainTimer() == 4);
        for (int i = 0; i < 4; i++) g_agents.teams[i].iWars = 0; // peace: pace 150
        turns(m, 2);
        CHECK(m.getWorldFadeRate() == 150 && m.plots[0].getTempTerrainTimer() == 1);
        // The plain timer ran out on its own turn and brought back the real terrain
        turns(m, 1);
        CHECK(m.plots[5].terrain == T_GRASS && !m.plots[5].isTempTerrain());
    }
    // --- E. Dominance: the leader's score lead slows Daybreaker's noon.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        GC.aAxis[AXIS_NOON].iRateLead = -50; GC.aAxis[AXIS_NOON].iRateWar = 0;
        g_agents.players.resize(3);
        for (int i = 0; i < 3; i++) g_agents.players[i].eID = static_cast<PlayerTypes>(i);
        g_agents.teams.resize(3); g_agents.teams[0].iWars = 2; // wars don't matter to this axis
        m.applyWorldPlotChangeAxis(AXIS_NOON);
        CHECK(m.plots[3].terrain == T_DESERT);
        turns(m, 1); // nobody has scored
        CHECK(m.getWorldFadeRate() == 100);
        GC.game.aiScore[0] = 200; GC.game.aiScore[1] = 100; GC.game.aiScore[2] = 100;
        turns(m, 1); // lead of 100%: half a tick less
        CHECK(m.getWorldFadeRate() == 50);
        GC.game.aiScore[0] = 900; // runaway: the lead is capped at 200%
        turns(m, 1);
        CHECK(m.getWorldFadeRate() == 0);
        GC.game.aiScore[0] = 100;
        turns(m, 1);
        CHECK(m.getWorldFadeRate() == 100);
    }
    // --- F. Whim: the Everfree's pace is rolled every turn with the synchronized RNG.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        GC.aAxis[AXIS_EVERFREE].iRateRandom = 100;
        m.applyWorldPlotChangeAxis(AXIS_EVERFREE); // growth rolls come from the map RNG
        CHECK(GC.game.iMapRolls == NUM_PLOTS && GC.game.iSyncRolls == 0);
        CHECK(m.plots[0].feature == F_JUNGLE && m.plots[0].terrain == T_GRASS);
        CHECK(m.plots[0].getRealFeatureType() == NO_FEATURE && !m.plots[0].isTempTerrain());
        GC.game.rolls.clear(); GC.game.roll = 0;
        GC.game.rolls.push_back(0); GC.game.rolls.push_back(200); GC.game.rolls.push_back(100);
        turns(m, 1); CHECK(m.getWorldFadeRate() == 0 && m.plots[0].getTempFeatureTimer() == 4);
        turns(m, 1); CHECK(m.getWorldFadeRate() == 200 && m.plots[0].getTempFeatureTimer() == 2);
        turns(m, 1); CHECK(m.getWorldFadeRate() == 100 && m.plots[0].getTempFeatureTimer() == 1);
        CHECK(GC.game.iSyncRolls == 3);
        GC.game.rolls.clear(); GC.game.roll = 0; // further rolls are 0: pace 0
        GC.aAxis[AXIS_EVERFREE].iRateRandom = 0;
        turns(m, 1); // jungle thins to forest
        CHECK(m.plots[0].feature == F_FOREST && m.plots[0].getTempFeatureTimer() == 4);
        turns(m, 4);
        CHECK(m.plots[0].feature == NO_FEATURE && !m.plots[0].isTempFeature());
    }
    // --- G. Everfree growth rules.
    {
        resetWorld(); CvMap m;
        land(m, 0, T_GRASS); land(m, 1, T_PLAINS); land(m, 2, T_DESERT);
        land(m, 3, T_GRASS, F_FOREST); land(m, 4, T_GRASS); land(m, 5, T_GRASS);
        m.plots[4].bCity = true;
        for (int i = 0; i < NUM_PLOTS; i++) m.plots[i].applyPlotChangeAxis(AXIS_EVERFREE, 2, 4);
        CHECK(m.plots[0].feature == F_JUNGLE);                  // grows, then thickens
        CHECK(m.plots[1].feature == F_FOREST);                  // jungle can't stand on plains
        CHECK(m.plots[2].feature == NO_FEATURE);                // nothing grows on desert
        CHECK(m.plots[3].feature == F_JUNGLE && m.plots[3].getRealFeatureType() == F_FOREST);
        CHECK(m.plots[4].feature == NO_FEATURE);                // not on a city
        turns(m, 4);
        CHECK(m.plots[0].feature == F_FOREST && m.plots[1].feature == F_FOREST);
        CHECK(m.plots[3].feature == F_JUNGLE && m.plots[3].isTempFeature()); // saturated walk
        turns(m, 4);
        CHECK(m.plots[0].feature == NO_FEATURE && m.plots[1].feature == NO_FEATURE);
        CHECK(m.plots[3].feature == F_FOREST && m.plots[3].variety == 2);
        // Density: a roll at or above the percentage keeps the plot clear
        resetWorld(); CvMap m2; allLand(m2, T_GRASS);
        GC.aAxis[AXIS_EVERFREE].iGrowthPercent = 40;
        GC.game.rolls.push_back(39); GC.game.rolls.push_back(40);
        m2.plots[0].applyPlotChangeAxis(AXIS_EVERFREE, 1, 4);
        m2.plots[1].applyPlotChangeAxis(AXIS_EVERFREE, 1, 4);
        CHECK(m2.plots[0].feature == F_FOREST && m2.plots[1].feature == NO_FEATURE);
        CHECK(GC.game.iMapRolls == 2);
        GC.game.bFinalInitialized = true; // in a running game, the synchronized RNG
        m2.plots[2].applyPlotChangeAxis(AXIS_EVERFREE, 1, 4);
        CHECK(GC.game.iSyncRolls == 1 && GC.game.iMapRolls == 2);
    }
    // --- H. A plain timed change takes a plot out of the world's change for good.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        m.applyWorldPlotChangeAxis(AXIS_WINTER);
        CvPlot& p = m.plots[0];
        CHECK(p.terrain == T_SNOW);
        p.setTempTerrainType(T_DESERT, 2);
        CHECK(p.terrain == T_DESERT && p.getRealTerrainType() == T_GRASS);
        CHECK(m.getPlotTempChangeMap().getTerrainAxis(p) == NO_PLOT_CHANGE_AXIS);
        turns(m, 2);
        CHECK(p.terrain == T_GRASS && !p.isTempTerrain()); // not Tundra: the winter is over here
        CHECK(m.plots[1].terrain == T_SNOW);
        // Asking for the real terrain ends the change at once
        m.plots[1].setTempTerrainType(T_GRASS, 9);
        CHECK(m.plots[1].terrain == T_GRASS && !m.plots[1].isTempTerrain());
        // So does clearing, and a timer that is shortened to nothing by a spell
        m.plots[2].clearTempTerrain();
        CHECK(m.plots[2].terrain == T_GRASS && !m.plots[2].isTempTerrain());
        // Invalid requests are refused and change nothing
        int const iErrors = fixtureErrors();
        m.plots[3].setTempTerrainType(TERRAIN_WATER, 5);
        m.plots[3].setTempTerrainType(T_DESERT, 0);
        m.plots[3].setTempTerrainType(NO_TERRAIN, 5);
        CHECK(fixtureErrors() == iErrors + 3);
        CHECK(m.plots[3].terrain == T_SNOW && m.plots[3].getRealTerrainType() == T_GRASS);
    }
    // --- I. A lasting change made during the world's change survives it.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        m.applyWorldPlotChangeAxis(AXIS_WINTER);
        CvPlot& p = m.plots[0];
        p.setPermanentTerrainType(T_PLAINS);
        CHECK(p.terrain == T_SNOW && p.getRealTerrainType() == T_PLAINS);
        turns(m, 5);
        CHECK(p.terrain == T_TUNDRA);
        turns(m, 5);
        CHECK(p.terrain == T_PLAINS && !p.isTempTerrain());
        p.setPermanentTerrainType(T_DESERT); // no change active: written directly
        CHECK(p.terrain == T_DESERT);
        land(m, 1, T_GRASS, F_JUNGLE); m.plots[1].applyPlotChangeAxis(AXIS_WINTER, 1, 2);
        m.plots[1].setPermanentFeatureType(NO_FEATURE);
        CHECK(m.plots[1].feature == F_FOREST && m.plots[1].getRealFeatureType() == NO_FEATURE);
        turns(m, 2);
        CHECK(m.plots[1].feature == NO_FEATURE);
    }
    // --- J. The real view: shows what lies underneath and leaves no trace.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS); land(m, 2, T_GRASS, F_JUNGLE);
        m.applyWorldPlotChangeAxis(AXIS_WINTER);
        int aiChanges[NUM_PLOTS];
        for (int i = 0; i < NUM_PLOTS; i++) aiChanges[i] = m.plots[i].changes[0] + m.plots[i].changes[1];
        {
            RealPlotView view;
            CHECK(m.plots[0].terrain == T_GRASS && m.plots[2].feature == F_JUNGLE);
            CHECK(m.plots[2].variety == 2);
            { RealPlotView inner(m.plots[1], 1); CHECK(m.plots[1].terrain == T_GRASS); }
            CHECK(m.plots[1].terrain == T_GRASS); // the inner one did nothing, incl. on exit
        }
        for (int i = 0; i < NUM_PLOTS; i++)
        {
            CHECK(m.plots[i].terrain == T_SNOW);
            CHECK(m.plots[i].changes[0] + m.plots[i].changes[1] == aiChanges[i]);
        }
        CHECK(m.plots[2].feature == F_FOREST);
        {
            RealPlotView local(m.plots[0], 1);
            CHECK(m.plots[0].terrain == T_GRASS && m.plots[1].terrain == T_GRASS);
            CHECK(m.plots[2].terrain == T_SNOW); // out of range
        }
        { RealPlotView single(m.plots[4], 0); CHECK(m.plots[4].terrain == T_GRASS && m.plots[3].terrain == T_SNOW); }
        CHECK(m.plots[0].terrain == T_SNOW && m.plots[4].terrain == T_SNOW);
        CHECK(m.plots[0].getTempTerrainTimer() == 5);
    }
    // --- K. Save and load: a reloaded map carries on exactly as the original does.
    {
        resetWorld(); CvMap* pA = new CvMap; allLand(*pA, T_GRASS); land(*pA, 1, T_GRASS, F_JUNGLE);
        GC.aAxis[AXIS_WINTER].iRatePeace = 50;
        pA->applyWorldPlotChangeAxis(AXIS_WINTER);
        turns(*pA, 3);
        FDataStreamBase stream;
        pA->getPlotTempChangeMap().write(&stream);
        CvMap b; GC.pMap = pA;
        for (int i = 0; i < NUM_PLOTS; i++)
        {
            b.plots[i].terrain = pA->plots[i].terrain; b.plots[i].feature = pA->plots[i].feature;
            b.plots[i].variety = pA->plots[i].variety;
        }
        b.getPlotTempChangeMap().read(&stream, true);
        CHECK(stream.pos == stream.ints.size());
        CHECK(b.getPlotTempChangeMap().getWorldAxis() == AXIS_WINTER);
        CHECK(b.getPlotTempChangeMap().isAnyTerrainOrFeatureChange());
        for (int t = 0; t < 12; t++)
        {
            GC.pMap = pA; pA->doTurn();
            GC.pMap = &b; b.doTurn();
            for (int i = 0; i < NUM_PLOTS; i++)
            {
                CHECK(b.plots[i].terrain == pA->plots[i].terrain);
                CHECK(b.plots[i].feature == pA->plots[i].feature);
                GC.pMap = pA; int const iTimerA = pA->plots[i].getTempTerrainTimer();
                GC.pMap = &b; CHECK(b.plots[i].getTempTerrainTimer() == iTimerA);
            }
        }
        CHECK(b.plots[1].terrain == T_GRASS && b.plots[1].feature == F_JUNGLE && b.plots[1].variety == 2);
        // reset() forgets everything, as map regeneration needs
        GC.pMap = pA; pA->applyWorldPlotChangeAxis(AXIS_WINTER);
        pA->getPlotTempChangeMap().reset();
        CHECK(pA->getWorldPlotChangeAxis() == NO_PLOT_CHANGE_AXIS);
        CHECK(!pA->plots[0].isTempTerrain() && pA->plots[0].getRealTerrainType() == pA->plots[0].terrain);
        delete pA; GC.pMap = &b;
    }
    // --- L. What the game itself removes or replaces stays that way.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS); land(m, 0, T_GRASS, F_JUNGLE);
        m.applyWorldPlotChangeAxis(AXIS_WINTER);
        CvPlot& p = m.plots[0];
        CHECK(p.feature == F_FOREST && p.getRealFeatureType() == F_JUNGLE);
        p.setFeatureType(NO_FEATURE); // a worker chops the wood, or a city is founded
        CHECK(!p.isTempFeature() && p.getRealFeatureType() == NO_FEATURE);
        CHECK(p.isTempTerrain() && p.terrain == T_SNOW); // the terrain layer is unaffected
        turns(m, 10);
        CHECK(p.terrain == T_GRASS && p.feature == NO_FEATURE); // the jungle doesn't come back
        // The same for terrain written from outside, e.g. in the WorldBuilder
        m.applyWorldPlotChangeAxis(AXIS_WINTER);
        m.plots[1].setTerrainType(T_PLAINS);
        CHECK(!m.plots[1].isTempTerrain() && m.plots[1].getRealTerrainType() == T_PLAINS);
        turns(m, 10);
        CHECK(m.plots[1].terrain == T_PLAINS && m.plots[2].terrain == T_GRASS);
    }
    // --- M. A city founded over a hidden feature keeps its plot clear.
    {
        resetWorld(); CvMap m; allLand(m, T_GRASS);
        land(m, 0, T_DESERT, F_FLOOD); land(m, 1, T_GRASS, F_JUNGLE);
        m.plots[0].applyPlotChangeAxis(AXIS_WINTER, 2, 2); // flood plains frozen over
        m.plots[1].applyPlotChangeAxis(AXIS_NOON, 2, 2);   // jungle -> forest -> burnt
        CHECK(m.plots[0].feature == NO_FEATURE && m.plots[1].feature == NO_FEATURE);
        m.plots[0].bCity = true; m.plots[1].bCity = true;  // nothing visible to clear
        turns(m, 2);
        CHECK(m.plots[1].feature == NO_FEATURE && !m.plots[1].isTempFeature()); // no forest stage
        turns(m, 2);
        CHECK(m.plots[0].feature == NO_FEATURE && m.plots[0].terrain == T_DESERT);
        CHECK(m.plots[1].feature == NO_FEATURE && m.plots[1].terrain == T_GRASS);
    }
    // XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
    {
        resetWorld(); CvMap m; CvPlot& p = m.plots[0];
        land(m, 0, T_GRASS, F_JUNGLE);
        p.setTempTerrainType(T_SNOW, 3);
        p.setTempFeatureType(F_FOREST, 1, 2);
        p.changeTempTerrainTimer(-1);
        CHECK(p.terrain == T_SNOW && p.getTempTerrainTimer() == 2);
        p.changeTempTerrainTimer(-2);
        CHECK(p.terrain == T_GRASS && !p.isTempTerrain());
        CHECK(p.feature == F_FOREST && p.getTempFeatureTimer() == 2);
        p.changeTempFeatureTimer(INT_MIN);
        CHECK(p.feature == F_JUNGLE && p.variety == 2 && !p.isTempFeature());
        p.changeTempFeatureTimer(3);
        CHECK(!p.isTempFeature());
    }
    {
        resetWorld(); CvMap m; CvPlot& p = m.plots[0];
        land(m, 0, T_GRASS, F_JUNGLE);
        CHECK(p.applyPlotChangeAxis(AXIS_NOON, 2, 3));
        CHECK(p.terrain == T_DESERT && p.feature == NO_FEATURE);
        p.changeTempFeatureTimer(-3);
        CHECK(p.feature == F_FOREST && p.getTempFeatureTimer() == 3);
        CHECK(p.terrain == T_DESERT && p.getTempTerrainTimer() == 3);
        p.changeTempTerrainTimer(-100);
        CHECK(p.terrain == T_PLAINS && p.getTempTerrainTimer() == 3);
        CHECK(p.feature == F_FOREST && p.getTempFeatureTimer() == 3);
        p.changeTempFeatureTimer(-3);
        p.changeTempTerrainTimer(-3);
        CHECK(p.terrain == T_GRASS && !p.isTempTerrain());
        CHECK(p.feature == F_JUNGLE && p.variety == 2 && !p.isTempFeature());
        CHECK(m.getPlotTempChangeMap().getTerrainAxis(p) == NO_PLOT_CHANGE_AXIS);
        CHECK(m.getPlotTempChangeMap().getFeatureAxis(p) == NO_PLOT_CHANGE_AXIS);
    }
    {
        resetWorld(); CvMap m; CvPlot& p = m.plots[0];
        land(m, 0, T_GRASS, F_JUNGLE);
        CHECK(p.applyPlotChangeAxis(AXIS_NOON, 2, 3));
        p.bCity = true;
        p.changeTempFeatureTimer(-3);
        CHECK(p.feature == NO_FEATURE && !p.isTempFeature());
        CHECK(p.terrain == T_DESERT && p.getTempTerrainTimer() == 3);
    }
    // XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
    CHECK(fixtureErrors() == 3); // only the three refused requests in H
    std::cout << g_iChecks << " world-fade checks passed\n";
    return 0;
}
'''

if __name__ == "__main__":
    fixture.run(CHECKS, "PASS: staged changes, world pass, pace rules, real view, "
                "stream round trip; C++03 + ASan/UBSan on engine stand-ins.")
