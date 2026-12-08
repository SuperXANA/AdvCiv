#!/usr/bin/env python3
# XANA: 12-08-2026 Check upgrade estimates, AI reserves and save migration (ChatGPT)
"""Run the DLL's upgrade estimate, AI reserve and save code against large quotes."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PREVIOUS = "0d2536cc4707dd1a514dadffe5c6cec382aded22"


def read(name, original):
    path = "CvGameCoreDLL/" + name
    if original:
        return subprocess.check_output(["git", "-C", str(ROOT), "show",
                                        PREVIOUS + ":" + path]).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


def function(source, qualified_name):
    start = source.rindex("\n", 0, source.index(qualified_name + "(")) + 1
    return source[start:source.index("\n}", start) + 2]


def section(source, start, end):
    start_index = source.index(start)
    return source[start_index:source.index(end, start_index + len(start))]


FIXTURE = r"""
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstring>
#include <limits>
#include <vector>

typedef long __int64;
typedef int __int32;
typedef unsigned int uint;
typedef char require_msvc_widths[(sizeof(__int64) == 8 && sizeof(__int32) == 4) ? 1 : -1];
#define MAX_INT INT_MAX
#define MIN_INT INT_MIN
#define FAssert(condition) assert(condition)
#define FAssertMsg(condition, message) assert(condition)
#define PROFILE_FUNC()

enum UnitTypes { UNIT_OLD, UNIT_NEW1, UNIT_NEW2, NUM_UNITS };
enum UnitClassTypes { UNITCLASS_NEW1, UNITCLASS_NEW2 };
enum UnitAITypes { UNITAI_ATTACK };
enum DomainTypes { DOMAIN_LAND, DOMAIN_SEA };
enum CorporationTypes { CORPORATION_FIRST };
enum FlavorTypes { FLAVOR_GOLD };
enum VictoryStage { AI_VICTORY_CULTURE4 };
enum WarPlanTypes { WARPLAN_ATTACKED_RECENT };
enum { NO_TEAM = -1 };
#define FOR_EACH_ENUM(T) \
    for (T##Types eLoop##T = T##Types(0); eLoop##T < T##Types(1); eLoop##T = T##Types(1))

struct CvArea {};
struct CvCity {
    bool canTrain(UnitTypes target) const { return target != UNIT_OLD; }
};
struct CvUnitAI {
    int first, second;
    mutable int quotes;
    UnitTypes getUnitType() const { return UNIT_OLD; }
    UnitAITypes AI_getUnitAIType() const { return UNITAI_ATTACK; }
    CvArea* area() const { return NULL; }
    bool upgradeAvailable(UnitTypes from, UnitClassTypes) const { return from == UNIT_OLD; }
    int getX() const { return 0; }
    int getY() const { return 0; }
    DomainTypes getDomainType() const { return DOMAIN_LAND; }
    int upgradePrice(UnitTypes target) const {
        assert(target != UNIT_OLD);
        ++quotes;
        return target == UNIT_NEW1 ? first : second;
    }
};
struct CvCivilization {
    int candidates;
    int getNumUnits() const { return candidates; }
    UnitTypes unitAt(int index) const { return static_cast<UnitTypes>(UNIT_NEW1 + index); }
    UnitClassTypes unitClassAt(int index) const { return static_cast<UnitClassTypes>(index); }
};
struct CvTeamAI {
    int success, recentlyAttacked;
    int AI_getWarSuccessRating() const { return success; }
    int AI_getNumWarPlans(WarPlanTypes) const { return recentlyAttacked; }
};
static CvTeamAI kTeam;
static const CvTeamAI& GET_TEAM(int) { return kTeam; }

struct CvGame {
    int elapsed;
    int getElapsedGameTurns() const { return elapsed; }
    int getGameSpeedType() const { return 0; }
};
struct CvMap {
    CvCity* findCity(int, int, int, int, bool, bool) const { return NULL; }
};
static struct Globals {
    CvGame game;
    CvMap map;
    int getNumUnitInfos() const { return NUM_UNITS; }
    const CvGame& getGame() const { return game; }
    const CvMap& getMap() const { return map; }
    const Globals& getInfo(int) const { return *this; }
    int getResearchPercent() const { return 100; }
    int getSpreadCost() const { return 0; }
} GC;

class FDataStreamBase {
public:
    std::vector<int> words;
    unsigned cursor;
    FDataStreamBase() : cursor(0) {}
    void Write(int value) { words.push_back(value); }
    void Write(uint value) { Write(static_cast<int>(value)); }
    void Read(int* value) { assert(cursor < words.size()); *value = words[cursor++]; }
    void Read(uint* value) { int raw; Read(&raw); *value = static_cast<uint>(raw); }
    @STREAM_WRITE@
    @STREAM_READ@
};

class CvPlayerAI {
    @CACHE@
    int m_iAvailableIncome;
    CvCity capital;
public:
    CvCivilization civ;
    std::vector<CvUnitAI> units;
    int gold, extra;
    bool focusWar, financialTrouble, cultureVictory, avoidScience;

    CvPlayerAI() : m_iUpgradeUnitsCachedGold(0), m_iAvailableIncome(47), gold(0), extra(0),
                    focusWar(false), financialTrouble(false), cultureVictory(false),
                    avoidScience(false) { civ.candidates = 2; }
    int getID() const { return 0; }
    int getTeam() const { return 0; }
    int getNumCities() const { return 1; }
    int getTotalPopulation() const { return 1; }
    int getGold() const { return gold; }
    int AI_getExtraGoldTarget() const { return extra; }
    int AI_getFlavorValue(FlavorTypes) const { return 0; }
    bool AI_isFocusWar() const { return focusWar; }
    bool AI_isFinancialTrouble() const { return financialTrouble; }
    bool AI_atVictoryStage(VictoryStage) const { return cultureVictory; }
    bool AI_avoidScience() const { return avoidScience; }
    bool isNoCorporations() const { return true; }
    int getHasCorporationCount(CorporationTypes) const { return 0; }
    int countCorporationSpreadUnits(const CvCity*, CorporationTypes, bool) const { return 0; }
    int calculateInflationRate() const { return 0; }
    bool hasCapital() const { return true; }
    const CvCity* getCapital() const { return &capital; }
    const CvCivilization& getCivilization() const { return civ; }
    int AI_unitValue(UnitTypes unit, UnitAITypes, CvArea*) const { return unit != UNIT_OLD; }

    @GETTER@
    @TARGET_DECL@
    void AI_updateGoldToUpgradeAllUnits();
    void seedUpgradeCache(__int64 estimate) { m_iUpgradeUnitsCachedGold = estimate; }
    __int64 turnUpgradeBudget();
    void writeUpgradeBudget(FDataStreamBase* pStream) const {
        uint uiFlag = 0;
        @SAVE_VERSION@
        @SAVE_WRITE@
    }
    void readUpgradeBudget(FDataStreamBase* pStream) {
        uint uiFlag = 0;
        pStream->Read(&uiFlag);
        @SAVE_READ@
    }
    int availableIncome() const { return m_iAvailableIncome; }
};

#define FOR_EACH_UNITAI(p, owner) \
    for (std::vector<CvUnitAI>::const_iterator p = units.begin(); p != units.end(); ++p)

@ESTIMATE@
@TARGET@

__int64 CvPlayerAI::turnUpgradeBudget() {
    @TURN@
    return iUpgradeBudget;
}

struct scaled {
    static const int MAX = INT_MAX / 2048;
    scaled(int whole) : raw(2048 * whole) {}
    int round() const { return raw / 2048; }
    int uround() const { return round(); }
    bool operator<(scaled other) const { return raw < other.raw; }
    bool operator>=(scaled other) const { return raw >= other.raw; }
    friend scaled operator*(int factor, scaled value) { value.raw *= factor; return value; }
    void decreaseTo(scaled other) { raw = std::min(raw, other.raw); }
private:
    int raw;
};
struct ForecastReport {
    template<typename T>
    void log(const char* format, T) {
        if (std::strncmp(format, "Total gold", 10) == 0) {
            assert(std::strcmp(format, sizeof(T) == 8 ? "Total gold needed for upgrades: %I64d" :
                                                       "Total gold needed for upgrades: %d") == 0);
        }
    }
};
static int forecastUpgradeGold(CvPlayerAI const& kPlayer, int affordability) {
    ForecastReport m_kReport;
    @FORECAST_ESTIMATE@
    scaled rIncome(15);
    scaled rIncomeBound(affordability);
    @FORECAST_BOUND@
    return r.round();
}

static void append(CvPlayerAI& player, int first, int second) {
    CvUnitAI unit = {first, second, 0};
    player.units.push_back(unit);
}

static void checkSave() {
    CvPlayerAI player;
    player.seedUpgradeCache(2800000000L);
    FDataStreamBase current;
    player.writeUpgradeBudget(&current);
    current.Write(0x12345678);
    assert(current.words.size() == 5 && current.words[0] == 23);
    CvPlayerAI loaded;
    loaded.readUpgradeBudget(&current);
    assert(loaded.AI_getGoldToUpgradeAllUnits() == 2800000000L);
    assert(loaded.availableIncome() == 47);
    assert(loaded.AI_goldTarget(true) == 700000000);
    int sentinel;
    current.Read(&sentinel);
    assert(sentinel == 0x12345678 && current.cursor == current.words.size());

    int const oldEstimates[] = {123456, -7};
    for (unsigned i = 0; i < sizeof(oldEstimates) / sizeof(*oldEstimates); ++i) {
        FDataStreamBase old;
        old.Write(22u);
        old.Write(oldEstimates[i]);
        old.Write(29);
        old.Write(0x58765432);
        loaded.readUpgradeBudget(&old);
        assert(loaded.AI_getGoldToUpgradeAllUnits() == std::max(0, oldEstimates[i]));
        assert(loaded.availableIncome() == 29);
        old.Read(&sentinel);
        assert(sentinel == 0x58765432 && old.cursor == old.words.size());
    }
}

int main(int argc, char** argv) {
    assert(argc == 2);
    const char* mode = argv[1];
    CvPlayerAI player;
    if (std::strcmp(mode, "ordinary") == 0) {
        append(player, 71, 80);
        append(player, 27, 28);
        player.AI_updateGoldToUpgradeAllUnits();
        assert(player.AI_getGoldToUpgradeAllUnits() == 150);
        assert(player.units[0].quotes == 2 && player.units[1].quotes == 0);
        assert(player.AI_goldTarget() == 37 && player.AI_goldTarget(true) == 37);
        player.financialTrouble = true;
        assert(player.AI_goldTarget(true) == 15);
        player.financialTrouble = false;
        player.gold = 100;
        player.extra = 63;
        assert(player.turnUpgradeBudget() == 37);
        assert(forecastUpgradeGold(player, 80) == 80);
        player.seedUpgradeCache(40);
        assert(forecastUpgradeGold(player, 80) == 40);
    } else if (std::strcmp(mode, "average") == 0) {
        append(player, 1400000000, 1400000000);
        player.AI_updateGoldToUpgradeAllUnits();
        assert(player.AI_getGoldToUpgradeAllUnits() == 1400000000);
    } else if (std::strcmp(mode, "army") == 0) {
        player.civ.candidates = 1;
        append(player, 1400000000, 0);
        append(player, 1400000000, 0);
        player.AI_updateGoldToUpgradeAllUnits();
        assert(player.AI_getGoldToUpgradeAllUnits() == 2800000000L);
        assert(player.units[0].quotes == 1 && player.units[1].quotes == 0);
        assert(player.AI_goldTarget(true) == 700000000);
        player.gold = 500000000;
        player.extra = 300000000;
        assert(player.turnUpgradeBudget() == 350000000);
        assert(forecastUpgradeGold(player, 80) == 80);
    } else if (std::strcmp(mode, "adverse") == 0) {
        player.seedUpgradeCache(1400000000);
        player.focusWar = true;
        kTeam.success = -11;
        assert(player.AI_goldTarget(true) == INT_MAX);
        assert(player.AI_goldTarget() == INT_MAX);
        player.gold = 1800000000;
        assert(player.turnUpgradeBudget() == 1800000000);
    } else if (std::strcmp(mode, "no_science") == 0) {
        player.seedUpgradeCache(800000000);
        player.focusWar = true;
        player.avoidScience = true;
        player.cultureVictory = true;
        GC.game.elapsed = 40;
        assert(player.AI_goldTarget() == INT_MAX);
        assert(player.AI_goldTarget(true) == 800000000);
    } else if (std::strcmp(mode, "treasury") == 0) {
        player.seedUpgradeCache(200000);
        player.gold = 50000;
        assert(player.turnUpgradeBudget() == 50000);
    } else if (std::strcmp(mode, "forecast") == 0) {
        player.seedUpgradeCache(1400000000);
        assert(forecastUpgradeGold(player, 80) == 80);
    } else {
        assert(std::strcmp(mode, "save") == 0);
        checkSave();
    }
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-original", action="store_true")
    args = parser.parse_args()
    source = read("CvPlayerAI.cpp", args.expect_original)
    header = read("CvPlayerAI.h", args.expect_original)
    stream = read("FDataStreamBase.h", args.expect_original)
    forecast = function(read("ArmamentForecast.cpp", args.expect_original),
                        "ArmamentForecast::productionFromUpgrades")
    read_player = function(source, "CvPlayerAI::read")
    write_player = function(source, "CvPlayerAI::write")
    save_start = "//pStream->Read(&m_iUpgradeUnitsCachedExpThreshold);"
    write_start = "//pStream->Write(m_iUpgradeUnitsCachedExpThreshold);"
    turn = function(source, "CvPlayerAI::AI_doTurnUnitsPost")
    estimate_start = "CvPlayerAI const& kPlayer = GET_PLAYER(m_ePlayer);\n"
    bound_start = "(2 * iGold + rIncomeBound) / 3);\n"
    values = {
        "CACHE": re.search(r"^[ \t]*(\w+ m_iUpgradeUnitsCachedGold;)$", header, re.M)[1],
        "GETTER": re.search(r"^[ \t]*(\w+ AI_getGoldToUpgradeAllUnits\(\).*?)$", header, re.M)[1],
        "TARGET_DECL": re.search(r"^[ \t]*(\w+ AI_goldTarget\(bool .*?;)", header, re.M)[1],
        "ESTIMATE": function(source, "CvPlayerAI::AI_updateGoldToUpgradeAllUnits"),
        "TARGET": function(source, "CvPlayerAI::AI_goldTarget"),
        "TURN": section(turn, "int iUpgradeBudget = 0;", "// BETTER_BTS_AI_MOD: END"),
        "FORECAST_ESTIMATE": section(forecast, estimate_start, "\n\t/*\tkPlayer may not")[len(estimate_start):],
        "FORECAST_BOUND": section(forecast, bound_start, "// An approximate inversion")[len(bound_start):],
        "SAVE_VERSION": section(write_player, "//uiFlag = 6;", "\n\tpStream->Write(m_iPeaceWeight);"),
        "SAVE_READ": section(read_player, save_start, "pStream->Read(NUM_UNITAI_TYPES,"),
        "SAVE_WRITE": section(write_player, write_start, "pStream->Write(NUM_UNITAI_TYPES,"),
        "STREAM_WRITE": section(stream, "void Write(__int64 lValue)", "void Write(unsigned __int64"),
        "STREAM_READ": section(stream, "void Read(__int64* lValue)", "void Read(unsigned __int64"),
    }
    cpp = FIXTURE
    for marker, code in values.items():
        cpp = cpp.replace(f"@{marker}@", code)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "upgrade_ai_budget.cpp"
        exe = Path(directory) / "upgrade_ai_budget"
        path.write_text(cpp)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions",
                        "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                        str(path), "-o", str(exe)], check=True)
        subprocess.run([str(exe), "ordinary"], check=True)
        for mode in ("average", "army", "adverse", "no_science", "treasury", "forecast"):
            result = subprocess.run([str(exe), mode], capture_output=True, text=True)
            if args.expect_original:
                assert result.returncode != 0 and "signed integer overflow" in result.stderr, result.stderr
            else:
                assert result.returncode == 0, result.stderr
        if not args.expect_original:
            subprocess.run([str(exe), "save"], check=True)
    if args.expect_original:
        print("The previous source overflowed in the candidate average, roster total, war reserve, "
              "no-research reserve, treasury calculation and forecast.")
    else:
        print("Upgrade estimate, AI reserve, treasury, forecast boundary and 32-/64-bit save cases passed.")


if __name__ == "__main__":
    main()
# XANA: 12-08-2026 Check upgrade estimates, AI reserves and save migration (ChatGPT)
