#!/usr/bin/env python3
"""Timer arithmetic of the five layers and the plain expiry pass.

Runs on the shared host fixture (tests/support/fixture.py): the real
PlotTempChangeMap and the real CvPlot timer wrappers, on engine stand-ins.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
import fixture

kinds = ['Terrain', 'Feature', 'Bonus', 'Improvement', 'Route']
checks = r'''
typedef void (PlotTempChangeMap::*Setter)(CvPlot const&, int);
typedef int (PlotTempChangeMap::*Getter)(CvPlot const&) const;
typedef void (CvPlot::*Wrapper)(int, bool) const;
'''
checks += 'Setter setters[] = {' + ','.join('&PlotTempChangeMap::setTemp' + k + 'Timer' for k in kinds) + '};\n'
checks += 'Setter changers[] = {' + ','.join('&PlotTempChangeMap::changeTemp' + k + 'Timer' for k in kinds) + '};\n'
checks += 'Getter getters[] = {' + ','.join('&PlotTempChangeMap::getTemp' + k + 'Timer' for k in kinds) + '};\n'
checks += 'Wrapper wrappers[] = {' + ','.join('&CvPlot::changeTemp' + k + 'Timer' for k in kinds) + '};\n'
checks += r'''
int main() {
    CvMap map;
    PlotTempChangeMap& changes = map.getPlotTempChangeMap();
    CvPlot& p = map.plots[0];
    CvPlot& q = map.plots[1];
    for (int k = 0; k < 5; ++k) {
        changes.reset();
        for (int j = 0; j < 5; ++j) (changes.*setters[j])(p, 10 + j);
        (changes.*changers[k])(p, 3);
        for (int j = 0; j < 5; ++j) {
            assert((changes.*getters[j])(p) == 10 + j + (j == k ? 3 : 0));
            assert((changes.*getters[j])(q) == 0);
        }
        (p.*wrappers[k])(-2, true);
        assert((changes.*getters[k])(p) == 11 + k);
        for (int j = 0; j < 5; ++j)
            if (j != k) assert((changes.*getters[j])(p) == 10 + j);
        // Repeated -1 must decrease, not nearly double, the timer.
        (changes.*changers[k])(p, -1);
        assert((changes.*getters[k])(p) == 10 + k);
        (changes.*setters[k])(p, -1);
        assert((changes.*getters[k])(p) == 0);
        (p.*wrappers[k])(9, true); // Ignore inactive countdowns by default.
        assert((changes.*getters[k])(p) == 0);
        (p.*wrappers[k])(9, false); // Explicitly allow forwarding from zero.
        assert((changes.*getters[k])(p) == 9);
        (changes.*setters[k])(p, INT_MAX);
        assert((changes.*getters[k])(p) == SHRT_MAX);
        (changes.*changers[k])(p, INT_MAX);
        assert((changes.*getters[k])(p) == SHRT_MAX);
        (changes.*changers[k])(p, INT_MIN);
        assert((changes.*getters[k])(p) == 0);
        (changes.*setters[k])(p, SHRT_MAX - 1);
        (changes.*changers[k])(p, 1);
        assert((changes.*getters[k])(p) == SHRT_MAX);
        (changes.*changers[k])(p, -SHRT_MAX);
        assert((changes.*getters[k])(p) == 0);
        (changes.*setters[k])(p, INT_MIN);
        assert((changes.*getters[k])(p) == 0);
    }
    // The plain expiry pass: each layer returns to its original on its own turn.
    changes.reset();
    changes.setRealTerrainType(p, TERRAIN_0);
    changes.setRealFeatureType(p, FEATURE_0, 7);
    changes.setRealBonusType(p, BONUS_0);
    changes.setRealImprovementType(p, IMPROVEMENT_0);
    changes.setRealRouteType(p, ROUTE_0);
    changes.setTempTerrainType(p, TERRAIN_1);
    changes.setTempFeatureType(p, FEATURE_1, 2);
    changes.setTempBonusType(p, BONUS_1);
    changes.setTempImprovementType(p, IMPROVEMENT_1);
    changes.setTempRouteType(p, ROUTE_1);
    for (int k = 0; k < 5; ++k) (changes.*setters[k])(p, k + 1);
    assert(changes.getTempTerrainTimer(p) == 1 && changes.getTempFeatureTimer(p) == 2);
    for (int tick = 1; tick <= 6; ++tick) {
        // The return value says whether a terrain or feature change is left
        bool const bLeft = changes.update(p);
        assert(bLeft == (tick < 2));
        for (int k = 0; k < 5; ++k) {
            assert((changes.*getters[k])(p) == std::max(0, k + 1 - tick));
            assert(p.changes[k] == (tick >= k + 1 ? 1 : 0));
        }
    }
    assert(p.terrain == TERRAIN_0 && p.feature == FEATURE_0 && p.variety == 7);
    assert(p.bonus == BONUS_0 && p.improvement == IMPROVEMENT_0 && p.route == ROUTE_0);
    changes.reset();
    for (int k = 0; k < 5; ++k) assert((changes.*getters[k])(p) == 0);
    assert(fixtureErrors() == 0);
    return 0;
}
'''
if __name__ == "__main__":
    fixture.run(checks, 'PASS: real map/header and five timer wrappers; C++03 + ASan/UBSan on engine stand-ins.')
