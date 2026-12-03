#!/usr/bin/env python3
"""Ownership, regeneration reset and save-stream layout of the temporary map.

Part one reads CvMap.cpp as text and checks the order of the lifecycle
statements: the engine around them (CvMap's constructor, reset, init, the
real FDataStreamBase) is not something a host test can run.
Part two runs the real PlotTempChangeMap read/write on the shared fixture's
word stream (tests/support/fixture.py) for both stream layouts.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
import fixture

s = (fixture.DLL / "CvMap.cpp").read_text(encoding="latin-1")
constructor = fixture.function(s, 'CvMap::CvMap()')
reset = fixture.function(s, 'void CvMap::reset(')
init = fixture.function(s, 'void CvMap::init(')
uninit = fixture.function(s, 'void CvMap::uninit()')
erase = fixture.function(s, 'void CvMap::erasePlots()')
read = fixture.function(s, 'void CvMap::read(')
write = fixture.function(s, 'void CvMap::write(')
do_turn = fixture.function(s, 'void CvMap::doTurn()')

# The map object exists from reset() on, exactly once, and dies in uninit().
assert constructor.index('m_pTempChangesMap = NULL') < constructor.index('reset(&defaultMapData)')
assert reset.index('uninit();') < reset.index('m_pTempChangesMap = new PlotTempChangeMap;')
assert s.count('new PlotTempChangeMap') == 1
assert init.index('reset(pInitInfo);') < init.index('reset() has already created')
assert 'SAFE_DELETE(m_pTempChangesMap);' in uninit
# Map regeneration reuses the plots, so the old map's changes must be forgotten.
assert erase.index('->erase();') < erase.index('m_pTempChangesMap->reset();')
# Every turn, graphics or not: pace first, then every plot.
assert 'IsGraphicsInitialized' not in do_turn
assert do_turn.index('doWorldFadeTurn()') < do_turn.index('kPlot.doTurn();') < do_turn.index('kTempChangesMap.update(kPlot, iWorldTicks)')
# Stream: flag 9 written; the temporary map is the tail of the map stream;
# flag 8 streams are read without the staged-change data.
assert '\tuiFlag = 9;' in write and '\tuiFlag = 8;' not in write
assert write.rstrip().endswith('// </advc.106n>\n}')
assert write.index('m_replayTexture.size(), &m_replayTexture[0]') < write.index('m_pTempChangesMap->write(pStream);')
tail = read[read.index('if (uiFlag >= 8)'):]
assert 'm_pTempChangesMap->read(pStream,' in tail and 'uiFlag >= 9);' in tail

checks = r'''
int main()
{
    // A map with one plain timed change on every layer and no staged data
    CvMap a; CvPlot& p = a.plots[2];
    p.setTempTerrainType(TERRAIN_0, 4);
    p.setTempFeatureType(FEATURE_2, 3, 5);
    p.setTempBonusType(BONUS_2, 6);
    p.setTempImprovementType(NO_IMPROVEMENT, 7);
    p.setTempRouteType(ROUTE_0, 8);
    FDataStreamBase full;
    a.getPlotTempChangeMap().write(&full);
    /*  With no staged data, the part that save flag 9 added is six empty maps
        (one word each on this stream) and three words of world state. */
    size_t const uiStageWords = 6 + 3;
    assert(full.ints.size() > uiStageWords);
    for (int iLayout = 8; iLayout <= 9; iLayout++)
    {
        FDataStreamBase in;
        in.ints.assign(full.ints.begin(), full.ints.end() - (iLayout == 8 ? uiStageWords : 0));
        CvMap b; // (takes over as the current map)
        b.plots[2].terrain = TERRAIN_0; b.plots[2].feature = FEATURE_2; b.plots[2].variety = 3;
        b.plots[2].bonus = BONUS_2; b.plots[2].improvement = NO_IMPROVEMENT; b.plots[2].route = ROUTE_0;
        PlotTempChangeMap& m = b.getPlotTempChangeMap();
        m.read(&in, iLayout >= 9);
        assert(in.pos == in.ints.size()); // consumed exactly, nothing left over
        CvPlot& q = b.plots[2];
        assert(m.getTempTerrainTimer(q) == 4 && m.getRealTerrainType(q) == TERRAIN_1);
        assert(m.getTempFeatureTimer(q) == 5 && m.getRealFeatureType(q).first == FEATURE_1);
        assert(m.getRealFeatureType(q).second == 2);
        assert(m.getTempBonusTimer(q) == 6 && m.getRealBonusType(q) == BONUS_1);
        assert(m.getTempImprovementTimer(q) == 7 && m.getRealImprovementType(q) == IMPROVEMENT_1);
        assert(m.getTempRouteTimer(q) == 8 && m.getRealRouteType(q) == ROUTE_1);
        // A flag 8 save has plain timers only, and no world change
        assert(m.getTerrainAxis(q) == NO_PLOT_CHANGE_AXIS && m.getTerrainDepth(q) == 0);
        assert(m.getWorldAxis() == NO_PLOT_CHANGE_AXIS && m.getWorldFadeRate() == 100);
        for (int t = 0; t < 8; t++) b.doTurn();
        assert(q.terrain == TERRAIN_1 && q.feature == FEATURE_1 && q.variety == 2);
        assert(q.bonus == BONUS_1 && q.improvement == IMPROVEMENT_1 && q.route == ROUTE_1);
        for (int i = 0; i < NUM_PLOTS; i++) assert(b.plots[i].turns == 8);
        GC.pMap = &a;
    }
    assert(fixtureErrors() == 0);
    return 0;
}
'''
if __name__ == "__main__":
    fixture.run(checks, 'PASS: lifecycle statement order in CvMap.cpp; real read/write for the '
                'flag 8 and flag 9 layouts on a word-stream stand-in. Engine lifecycle and the '
                'real stream excluded.')
