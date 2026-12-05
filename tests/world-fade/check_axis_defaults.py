#!/usr/bin/env python3
"""Check XML-default axis ownership with the actual C++03 info class."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <map>
#include <string>
#include <utility>
#include <vector>

#define SAFE_DELETE_ARRAY(p) do { delete[] (p); (p) = NULL; } while (false)
#define FAssertMsg(expr, msg) assert(expr)
#define FAssertBounds(lo, hi, i) assert((i) >= (lo) && (i) < (hi))
#define FOR_EACH_ENUM(Kind) \
    for (int eLoop##Kind = 0; eLoop##Kind < GC.getNum##Kind##Infos(); ++eLoop##Kind)

typedef std::string CvString;
enum TerrainTypes { NO_TERRAIN = -1, TERRAIN_GRASS, TERRAIN_TUNDRA, TERRAIN_SNOW };
enum FeatureTypes { NO_FEATURE = -1, FEATURE_FOREST, FEATURE_JUNGLE, FEATURE_OASIS };
enum BonusTypes { NO_BONUS = -1, BONUS_FOOD, BONUS_STONE, BONUS_IRON };
enum ImprovementTypes { NO_IMPROVEMENT = -1, IMPROVEMENT_FARM,
    IMPROVEMENT_COTTAGE, IMPROVEMENT_MINE };
enum RouteTypes { NO_ROUTE = -1, ROUTE_ROAD, ROUTE_RAILROAD, ROUTE_PATH };
struct Globals {
    int getNumTerrainInfos() const { return 3; }
    int getNumFeatureInfos() const { return 3; }
    int getNumBonusInfos() const { return 3; }
    int getNumImprovementInfos() const { return 3; }
    int getNumRouteInfos() const { return 3; }
} GC;

struct CvXMLLoadUtility {
    typedef std::vector<std::pair<int, CvString> > List;
    std::map<CvString, List> lists;
    std::map<int, bool> removals;
    std::map<CvString, int> ints;
    std::map<CvString, int> infoNames;
    CvString type;
    void SetVariableListTagPair(CvString** out, char const* tag, int count) {
        assert(*out == NULL);
        List const& entries = lists[tag];
        if (entries.empty())
            return;
        *out = new CvString[count];
        for (size_t i = 0; i < entries.size(); ++i) {
            assert(entries[i].first >= 0 && entries[i].first < count);
            (*out)[entries[i].first] = entries[i].second;
        }
    }
    void SetVariableListTagPair(bool** out, char const* tag, int count) {
        assert(CvString(tag) == "FeatureRemovals");
        bool hasTrue = false;
        for (std::map<int, bool>::const_iterator it = removals.begin();
             it != removals.end(); ++it)
            hasTrue = hasTrue || it->second;
        if (*out == NULL && hasTrue)
            *out = new bool[count]();
        if (*out != NULL) {
            for (std::map<int, bool>::const_iterator it = removals.begin();
                 it != removals.end(); ++it)
                (*out)[it->first] = it->second;
        }
    }
    int FindInInfoClass(CvString const& key) {
        assert(infoNames.find(key) != infoNames.end());
        return infoNames[key];
    }
    void GetChildXmlValByName(int* out, char const* tag, int fallback) {
        std::map<CvString, int>::const_iterator it = ints.find(tag);
        *out = it == ints.end() ? fallback : it->second;
    }
};
class CvInfoBase {
    CvString type;
protected:
    CvInfoBase() {}
    // The real base copy constructor reports an error. It should never run.
    CvInfoBase(CvInfoBase const&) { assert(!"CvInfoBase copy constructor called"); }
    bool read(CvXMLLoadUtility* xml) {
        type = xml->type;
        return true;
    }
public:
    CvString const& getType() const { return type; }
};
'''


DRIVER = r'''
void add(CvXMLLoadUtility& xml, char const* tag, int key,
         char const* value, int index) {
    xml.lists[tag].push_back(std::make_pair(key, CvString(value)));
    xml.infoNames[value] = index;
}

int main() {
    CvPlotChangeAxisInfo empty;
    CvPlotChangeAxisInfo emptyCopy(empty);
    assert(emptyCopy.getReplacementTerrain(TERRAIN_GRASS) == NO_TERRAIN);
    assert(emptyCopy.getReplacementFeature(FEATURE_FOREST) == NO_FEATURE);
    assert(emptyCopy.getReplacementBonus(BONUS_FOOD) == NO_BONUS);
    assert(emptyCopy.getReplacementImprovement(IMPROVEMENT_FARM) == NO_IMPROVEMENT);
    assert(emptyCopy.getReplacementRoute(ROUTE_ROAD) == NO_ROUTE);
    assert(emptyCopy.getTerrainFeatureGrowth(TERRAIN_GRASS) == NO_FEATURE);
    assert(!emptyCopy.isFeatureRemoved(FEATURE_FOREST));
    assert(emptyCopy.getWorldDepth() == 1 && emptyCopy.getFadeRateMax() == 200);

    CvPlotChangeAxisInfo* inherited;
    {
        CvXMLLoadUtility defaults;
        defaults.type = "PLOT_CHANGE_AXIS_DEFAULTS";
        add(defaults, "TerrainReplacements", TERRAIN_GRASS, "TERRAIN_TUNDRA", TERRAIN_TUNDRA);
        add(defaults, "TerrainReplacements", TERRAIN_TUNDRA, "TERRAIN_SNOW", TERRAIN_SNOW);
        add(defaults, "FeatureReplacements", FEATURE_JUNGLE, "FEATURE_FOREST", FEATURE_FOREST);
        add(defaults, "BonusReplacements", BONUS_FOOD, "BONUS_STONE", BONUS_STONE);
        add(defaults, "ImprovementReplacements", IMPROVEMENT_FARM, "IMPROVEMENT_COTTAGE", IMPROVEMENT_COTTAGE);
        add(defaults, "RouteReplacements", ROUTE_ROAD, "ROUTE_RAILROAD", ROUTE_RAILROAD);
        add(defaults, "TerrainFeatureGrowths", TERRAIN_GRASS, "FEATURE_FOREST", FEATURE_FOREST);
        defaults.removals[FEATURE_FOREST] = true;
        defaults.removals[FEATURE_OASIS] = true;
        defaults.ints["iFeatureGrowthPercent"] = 73;
        defaults.ints["iWorldDepth"] = 2;
        defaults.ints["iHearthDepth"] = 3;
        defaults.ints["iHearthRadius"] = 4;
        defaults.ints["iStageTurnsBase"] = 11;
        defaults.ints["iStageTurnsPerDistancePercent"] = 101;
        defaults.ints["iStageTurnsJitter"] = 5;
        defaults.ints["iStageTurnsMax"] = 45;
        defaults.ints["iFadeRateBase"] = 97;
        defaults.ints["iFadeRateWarModifier"] = -18;
        defaults.ints["iFadeRatePeaceBonus"] = 16;
        defaults.ints["iFadeRateScoreLeadModifier"] = -8;
        defaults.ints["iFadeRateRandom"] = 13;
        defaults.ints["iFadeRateMin"] = 30;
        defaults.ints["iFadeRateMax"] = 150;

        CvPlotChangeAxisInfo shared;
        assert(shared.read(&defaults));
        inherited = new CvPlotChangeAxisInfo(shared);
        assert(inherited->getType().empty());
        CvXMLLoadUtility child;
        child.type = "PLOT_CHANGE_AXIS_CHILD";
        child.ints["iWorldDepth"] = 4;
        child.removals[FEATURE_FOREST] = false;
        child.removals[FEATURE_JUNGLE] = true;
        add(child, "TerrainReplacements", TERRAIN_GRASS, "TERRAIN_SNOW", TERRAIN_SNOW);
        assert(inherited->read(&child));
        assert(inherited->getType() == "PLOT_CHANGE_AXIS_CHILD");
        assert(shared.getType() == "PLOT_CHANGE_AXIS_DEFAULTS");
        assert(shared.getWorldDepth() == 2);
        assert(shared.getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_TUNDRA);
        assert(shared.getReplacementTerrain(TERRAIN_TUNDRA) == TERRAIN_SNOW);
        assert(shared.isFeatureRemoved(FEATURE_FOREST));
        assert(!shared.isFeatureRemoved(FEATURE_JUNGLE));
    }

    assert(inherited->getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_SNOW);
    assert(inherited->getReplacementTerrain(TERRAIN_TUNDRA) == NO_TERRAIN);
    assert(inherited->getReplacementFeature(FEATURE_JUNGLE) == FEATURE_FOREST);
    assert(inherited->getReplacementBonus(BONUS_FOOD) == BONUS_STONE);
    assert(inherited->getReplacementImprovement(IMPROVEMENT_FARM) == IMPROVEMENT_COTTAGE);
    assert(inherited->getReplacementRoute(ROUTE_ROAD) == ROUTE_RAILROAD);
    assert(inherited->getTerrainFeatureGrowth(TERRAIN_GRASS) == FEATURE_FOREST);
    assert(!inherited->isFeatureRemoved(FEATURE_FOREST));
    assert(inherited->isFeatureRemoved(FEATURE_JUNGLE));
    assert(inherited->isFeatureRemoved(FEATURE_OASIS));
    assert(inherited->getFeatureGrowthPercent() == 73);
    assert(inherited->getWorldDepth() == 4);
    assert(inherited->getHearthDepth() == 3);
    assert(inherited->getHearthRadius() == 4);
    assert(inherited->getStageTurnsBase() == 11);
    assert(inherited->getStageTurnsPerDistancePercent() == 101);
    assert(inherited->getStageTurnsJitter() == 5);
    assert(inherited->getStageTurnsMax() == 45);
    assert(inherited->getFadeRateBase() == 97);
    assert(inherited->getFadeRateWarModifier() == -18);
    assert(inherited->getFadeRatePeaceBonus() == 16);
    assert(inherited->getFadeRateScoreLeadModifier() == -8);
    assert(inherited->getFadeRateRandom() == 13);
    assert(inherited->getFadeRateMin() == 30);
    assert(inherited->getFadeRateMax() == 150);

    CvXMLLoadUtility replacement;
    replacement.type = "PLOT_CHANGE_AXIS_REPLACEMENT";
    add(replacement, "FeatureReplacements", FEATURE_FOREST, "FEATURE_JUNGLE", FEATURE_JUNGLE);
    add(replacement, "BonusReplacements", BONUS_STONE, "BONUS_IRON", BONUS_IRON);
    add(replacement, "ImprovementReplacements", IMPROVEMENT_COTTAGE, "IMPROVEMENT_MINE", IMPROVEMENT_MINE);
    add(replacement, "RouteReplacements", ROUTE_RAILROAD, "ROUTE_PATH", ROUTE_PATH);
    add(replacement, "TerrainFeatureGrowths", TERRAIN_TUNDRA, "FEATURE_OASIS", FEATURE_OASIS);
    for (int i = 0; i < 10; ++i) {
        assert(inherited->read(&replacement));
        assert(inherited->getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_SNOW);
        assert(inherited->getReplacementFeature(FEATURE_JUNGLE) == NO_FEATURE);
        assert(inherited->getReplacementFeature(FEATURE_FOREST) == FEATURE_JUNGLE);
        assert(inherited->getReplacementBonus(BONUS_FOOD) == NO_BONUS);
        assert(inherited->getReplacementBonus(BONUS_STONE) == BONUS_IRON);
        assert(inherited->getReplacementImprovement(IMPROVEMENT_FARM) == NO_IMPROVEMENT);
        assert(inherited->getReplacementImprovement(IMPROVEMENT_COTTAGE) == IMPROVEMENT_MINE);
        assert(inherited->getReplacementRoute(ROUTE_ROAD) == NO_ROUTE);
        assert(inherited->getReplacementRoute(ROUTE_RAILROAD) == ROUTE_PATH);
        assert(inherited->getTerrainFeatureGrowth(TERRAIN_GRASS) == NO_FEATURE);
        assert(inherited->getTerrainFeatureGrowth(TERRAIN_TUNDRA) == FEATURE_OASIS);
        assert(inherited->isFeatureRemoved(FEATURE_JUNGLE));
    }
    delete inherited;
    return 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL")
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--sanitize", default="address,undefined")
    args = parser.parse_args()
    env = os.environ.copy()
    # The current host runs under ptrace, where LeakSanitizer cannot run.
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    header = (args.source / "CvInfo_Terrain.h").read_text()
    start = header.index("class CvPlotChangeAxisInfo :")
    end = header.index("\n};", start) + len("\n};")
    impl = (args.source / "CvInfo_Terrain.cpp").read_text()
    impl = impl[impl.index("CvPlotChangeAxisInfo::CvPlotChangeAxisInfo()"):
                impl.index("const TCHAR* CvTerrainInfo::getButton() const")]
    with tempfile.TemporaryDirectory() as directory:
        src = Path(directory) / "axis-defaults.cpp"
        exe = Path(directory) / "axis-defaults"
        src.write_text(PRELUDE + header[start:end] + "\n" + impl + DRIVER)
        subprocess.run([args.cxx, "-std=c++03", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fno-exceptions",
                        "-fsanitize=" + args.sanitize, "-fno-sanitize-recover=all",
                        str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, env=env)
    print("PASS: all axis defaults, independent ownership, child overrides and 10 rereads")


if __name__ == "__main__":
    main()
