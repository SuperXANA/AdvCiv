"""Exercise the actual CvGame starting-terrain candidate blocks with engine stand-ins."""

from pathlib import Path
import argparse
import subprocess
import tempfile


def terrain_loop(source, start):
    start = source.index("FOR_EACH_ENUM(Terrain)", start)
    brace = source.index("{", start)
    level = 1
    for end in range(brace + 1, len(source)):
        level += (source[end] == "{") - (source[end] == "}")
        if level == 0:
            return start, end + 1
    raise ValueError("unclosed terrain loop")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", nargs="?", type=Path, default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL/CvGame.cpp")
parser.add_argument("--expect-original", action="store_true", help="check that the unpatched candidate blocks fail")
args = parser.parse_args()
source = args.source.read_text(encoding="utf-8")
remove = source.index("\n", source.index("else iTargetFood = (p.isCoastalLand() ? 2 : 1);", source.index("void CvGame::normalizeRemoveBadTerrain()")))
_, remove_end = terrain_loop(source, remove)
add, add_end = terrain_loop(source, source.index("void CvGame::normalizeAddGoodTerrain()"))
test = r"""
#include <cstdio>

enum TerrainTypes { OLD, FIRST, SECOND, WATER, NUM_TERRAIN_TYPES };
enum YieldTypes { YIELD_FOOD, YIELD_PRODUCTION, NUM_YIELD_TYPES };
enum YieldChangeLocationTypes { NO_YIELD_CHANGE_LOCATION = -1, INLAND_ONLY, RIVERSIDE_ONLY };
enum BonusTypes { NO_BONUS = -1, RESOURCE };
enum FeatureTypes { NO_FEATURE = -1, FOREST };

#define FOR_EACH_ENUM(Terrain) \
    for (TerrainTypes eLoopTerrain = FIRST; eLoopTerrain < NUM_TERRAIN_TYPES; \
         eLoopTerrain = TerrainTypes(eLoopTerrain + 1))

struct CvTerrainInfo
{
    int yields[NUM_YIELD_TYPES];
    bool water;
    int getYield(YieldTypes yield) const { return yields[yield]; }
    bool isWater() const { return water; }
};

struct FeatureInfo
{
    TerrainTypes forbidden;
    bool isTerrain(TerrainTypes terrain) const { return terrain != forbidden; }
};

struct Globals
{
    CvTerrainInfo terrain[NUM_TERRAIN_TYPES];
    FeatureInfo feature;
    CvTerrainInfo const& getInfo(TerrainTypes e) const { return terrain[e]; }
    FeatureInfo const& getInfo(FeatureTypes) const { return feature; }
    int getFOOD_CONSUMPTION_PER_POPULATION() const { return 2; }
} GC;

struct Plot
{
    TerrainTypes terrain;
    bool river, feature, bonus;
    TerrainTypes getTerrainType() const { return terrain; }
    void setTerrainType(TerrainTypes value) { terrain = value; }
    bool isRiver() const { return river; }
    bool isFeature() const { return feature; }
    BonusTypes getBonusType(int) const { return bonus ? RESOURCE : NO_BONUS; }
    FeatureTypes getFeatureType() const { return feature ? FOREST : NO_FEATURE; }
};

struct Player
{
    int terrain[2][NUM_TERRAIN_TYPES][NUM_YIELD_TYPES];
    int getTeam() const { return 0; }
    int getTerrainYieldChanges(TerrainTypes t, YieldTypes y, YieldChangeLocationTypes l) const
    { return terrain[l][t][y]; }
    int getBonusYieldChanges(BonusTypes b, YieldTypes y) const
    { return b == RESOURCE && y == YIELD_FOOD ? 1 : 0; }
    int getFeatureYieldChanges(FeatureTypes f, YieldTypes y) const
    { return f == FOREST && y == YIELD_PRODUCTION ? 1 : 0; }
};

static TerrainTypes removeCandidate(Plot p, Player const& kPlayer, int iTargetFood)
{
    (void)kPlayer;  // Also run the baseline or original block.
    int const iTargetTotal = 2;
    @REMOVE@
    return p.terrain;
}

static TerrainTypes addCandidate(Plot kPlot, Player const& kPlayer)
{
    (void)kPlayer;
    bool bChanged = false;
    @ADD@
    return bChanged ? kPlot.terrain : OLD;
}

int main()
{
    GC.terrain[WATER].water = true;
    GC.terrain[WATER].yields[YIELD_FOOD] = 2;
    GC.feature.forbidden = WATER;
    int cases = 0, removeFailures = 0, addFailures = 0, controls = 0;
    for (int l = INLAND_ONLY; l <= RIVERSIDE_ONLY; ++l)
    {
        // Sweep modifiers on both candidates. The old terrain has a different
        // modifier, and the opposing location has contradictory modifiers.
        for (int first = -1; first <= 1; ++first)
        for (int second = -1; second <= 1; ++second)
        for (int which = YIELD_FOOD; which <= YIELD_PRODUCTION; ++which)
        for (int old = -1; old <= 1; ++old)
        {
            Player player = {};
            player.terrain[l][FIRST][which] = first;
            player.terrain[l][SECOND][which] = second;
            player.terrain[l][OLD][which] = old;
            player.terrain[1 - l][FIRST][which] = -first;
            player.terrain[1 - l][SECOND][which] = -second;
            Plot const plot = {OLD, l == RIVERSIDE_ONLY, false, false};
            GC.terrain[FIRST].yields[YIELD_FOOD] = GC.terrain[SECOND].yields[YIELD_FOOD] = 1;
            GC.terrain[FIRST].yields[YIELD_PRODUCTION] = GC.terrain[SECOND].yields[YIELD_PRODUCTION] = 1;
            TerrainTypes const remove = first == 0 ? FIRST : second == 0 ? SECOND : OLD;
            if (removeCandidate(plot, player, 1) != remove)
                ++removeFailures;
            TerrainTypes const add = which != YIELD_FOOD ? OLD : first > 0 ? FIRST : second > 0 ? SECOND : OLD;
            if (addCandidate(plot, player) != add)
                ++addFailures;
            cases += 2;
        }
        Player const zero = {};
        Plot const original = {OLD, l == RIVERSIDE_ONLY, false, false};
        Plot const resource = {OLD, l == RIVERSIDE_ONLY, false, true};
        Plot const forest = {OLD, l == RIVERSIDE_ONLY, true, false};
        GC.feature.forbidden = FIRST;
        GC.terrain[FIRST].yields[YIELD_PRODUCTION] = GC.terrain[SECOND].yields[YIELD_PRODUCTION] = 0;
        controls += (removeCandidate(original, zero, 1) != OLD);
        controls += (removeCandidate(resource, zero, 2) != FIRST);
        controls += (removeCandidate(forest, zero, 1) != SECOND);
        controls += (addCandidate(original, zero) != OLD);
        controls += (addCandidate(original, zero) == WATER);
        GC.feature.forbidden = WATER;
        cases += 5;
    }
    std::printf("%d cases: remove mismatches %d, add mismatches %d, control mismatches %d\n",
                cases, removeFailures, addFailures, controls);
    if (controls != 0)
        return 3;
    return removeFailures != 0 && addFailures != 0 ? 2 :
           removeFailures != 0 || addFailures != 0 ? 1 : 0;
}
"""
test = test.replace("@REMOVE@", source[remove:remove_end]).replace("@ADD@", source[add:add_end])
with tempfile.TemporaryDirectory(prefix="world-fade-normalization-") as tmp:
    cpp = Path(tmp) / "test.cpp"
    binary = Path(tmp) / "test"
    cpp.write_text(test, encoding="utf-8")
    subprocess.run(
        ["g++", "-std=c++03", "-fno-exceptions", "-pedantic-errors", "-Wall", "-Wextra",
         "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", str(cpp), "-o", str(binary)],
        check=True,
    )
    actual = subprocess.run([str(binary)]).returncode
    if actual != (2 if args.expect_original else 0):
        raise SystemExit("unexpected candidate-test exit status: " + str(actual))
