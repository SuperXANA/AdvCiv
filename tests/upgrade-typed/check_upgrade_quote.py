#!/usr/bin/env python3
"""Exercise the actual DLL upgrade quote and combat modifier getter with stubs."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


PREVIOUS = "280c2136c8f8ac737275c6290facab7297bb1b13"
ROOT = Path(__file__).resolve().parents[2]


def function(src, signature):
    start = src.index(signature)
    body = src.index("{", start)
    depth = 0
    for end in range(body, len(src)):
        depth += (src[end] == "{") - (src[end] == "}")
        if depth == 0:
            return src[start:end + 1]
    raise AssertionError("Unclosed function: " + signature)


def read(path, previous):
    if previous:
        return subprocess.check_output(["git", "-C", str(ROOT), "show",
                                        PREVIOUS + ":" + path]).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--expect-original", action="store_true")
args = parser.parse_args()

price = function(read("CvGameCoreDLL/CvUnit.cpp", args.expect_original),
                 "int CvUnit::upgradePrice(UnitTypes eUnit) const")
modifier = function(read("CvGameCoreDLL/CvPlayer.h", args.expect_original),
                    "int getUpgradeCostUnitCombatModifier(UnitCombatTypes eUnitCombat) const")
modifier_type = "__int64" if "long long" in modifier else "int"
modifier = modifier.replace("long long", "__int64")

cpp = r"""
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstring>

// Model the production MSVC type without using a newer host language mode.
typedef long __int64;
typedef char fixture_requires_64_bit_long[(sizeof(__int64) == 8) ? 1 : -1];
#define MAX_INT INT_MAX

enum PlayerTypes { PLAYER_0 };
enum UnitTypes { UNIT_FROM, UNIT_TO };
enum UnitCombatTypes { NO_UNITCOMBAT = -1, UNITCOMBAT_GUN, UNITCOMBAT_MELEE };
class CvUnit;

struct CvGlobals {
    enum Define { BASE_UNIT_UPGRADE_COST, UNIT_UPGRADE_COST_PER_PRODUCTION };
};
struct Info {
    int handicap;
    UnitCombatTypes combat;
    int getAIUnitUpgradePercent() const { return handicap; }
    UnitCombatTypes getUnitCombatType() const { return combat; }
};
struct Game {
    int getHandicapType() const { return 0; }
};
struct Python {
    int quote;
    int upgradePrice(CvUnit const&, UnitTypes) const { return quote; }
};
static struct Globals {
    int base, perProduction;
    Python python;
    Game game;
    Info target;
    Info handicap;
    int getDefineINT(CvGlobals::Define e) const {
        return e == CvGlobals::BASE_UNIT_UPGRADE_COST ? base : perProduction;
    }
    Info const& getInfo(UnitTypes e) const {
        assert(e == UNIT_TO);
        return target;
    }
    Info const& getInfo(int) const { return handicap; }
    Python const* getPythonCaller() const { return &python; }
    Game const& getGame() const { return game; }
} GC;

struct ModifierMap {
    @MODIFIER_TYPE@ raw[2];
    mutable int lookupCount;
    @MODIFIER_TYPE@ get(UnitCombatTypes e) const {
        assert(e == UNITCOMBAT_GUN || e == UNITCOMBAT_MELEE);
        ++lookupCount;
        return raw[e];
    }
};
static struct CvPlayer {
    int production[2];
    ModifierMap m_aiUpgradeCostModifers;
    int getProductionNeeded(UnitTypes e) const { return production[e]; }
    @MODIFIER@
} owner;
static CvPlayer const& GET_PLAYER(PlayerTypes) { return owner; }

class CvUnit {
public:
    bool human, barbarian;
    int discount;
    CvUnit(): human(true), barbarian(false), discount(0) {}
    bool isBarbarian() const { return barbarian; }
    bool isHuman() const { return human; }
    PlayerTypes getOwner() const { return PLAYER_0; }
    UnitTypes getUnitType() const { return UNIT_FROM; }
    int getUpgradeDiscount() const { return discount; }
    int upgradePrice(UnitTypes eUnit) const;
};

@PRICE@

int main(int argc, char** argv)
{
    GC.python.quote = -1;
    GC.base = 103;
    GC.perProduction = 3;
    GC.target.combat = UNITCOMBAT_GUN;
    GC.handicap.handicap = 75;
    owner.production[UNIT_FROM] = 50;
    owner.production[UNIT_TO] = 50;
    CvUnit unit;
    if (argc == 2 && std::strcmp(argv[1], "multiply") == 0) {
        GC.base = 30000000;
        owner.m_aiUpgradeCostModifers.raw[UNITCOMBAT_GUN] = -100;
        assert(unit.upgradePrice(UNIT_TO) == 0);
        return 0;
    }
    if (argc == 2 && std::strcmp(argv[1], "add") == 0) {
        GC.base = INT_MAX;
        owner.m_aiUpgradeCostModifers.raw[UNITCOMBAT_GUN] = 1;
        assert(unit.upgradePrice(UNIT_TO) == INT_MAX);
        return 0;
    }

    // Preserve Python and barbarian bypass, target combat selection, discount
    // order, no-modifier behavior, and signed percentage truncation.
    owner.m_aiUpgradeCostModifers.raw[UNITCOMBAT_GUN] = -50;
    owner.m_aiUpgradeCostModifers.raw[UNITCOMBAT_MELEE] = 25;
    assert(unit.upgradePrice(UNIT_TO) == 52);
    GC.target.combat = UNITCOMBAT_MELEE;
    assert(unit.upgradePrice(UNIT_TO) == 128);
    GC.target.combat = NO_UNITCOMBAT;
    int const before = owner.m_aiUpgradeCostModifers.lookupCount;
    assert(unit.upgradePrice(UNIT_TO) == 103);
    GC.target.combat = UNITCOMBAT_GUN;
    GC.python.quote = 0;
    assert(unit.upgradePrice(UNIT_TO) == 0);
    GC.python.quote = 117;
    assert(unit.upgradePrice(UNIT_TO) == 117);
    unit.barbarian = true;
    GC.python.quote = -1;
    assert(unit.upgradePrice(UNIT_TO) == 0);
    assert(owner.m_aiUpgradeCostModifers.lookupCount == before);
    unit.barbarian = false;
    unit.human = false;
    unit.discount = 25;
    GC.base = 100;
    owner.production[UNIT_TO] = 70;
    assert(unit.upgradePrice(UNIT_TO) == 45);
    owner.production[UNIT_TO] = 20;
    assert(unit.upgradePrice(UNIT_TO) == 29);

    if (@ORIGINAL@)
        return 0;
    unit.human = true;
    unit.discount = 0;
    owner.production[UNIT_TO] = 50;
    int const quotes[] = {INT_MIN, -1, 0, 1, 99, 100, 101, 103, 21474836,
                          21474837, 30000000, INT_MAX / 2, INT_MAX / 2 + 1, INT_MAX};
    __int64 const raw[] = {static_cast<__int64>(INT_MIN) * 2, INT_MIN, -101, -100,
                          -50, -1, 0, 1, 50, 100, 101, INT_MAX,
                          static_cast<__int64>(INT_MAX) * 2};
    for (unsigned i = 0; i < sizeof(quotes) / sizeof(*quotes); ++i) {
        for (unsigned j = 0; j < sizeof(raw) / sizeof(*raw); ++j) {
            GC.base = quotes[i];
            owner.m_aiUpgradeCostModifers.raw[UNITCOMBAT_GUN] = raw[j];
            long const clipped = raw[j] < -100 ? -100 : raw[j] > 100 ? 100 : raw[j];
            long const base = quotes[i];
            // As a cross-check, use an independent quotient/remainder split.
            long const exact = base + (base / 100) * clipped + (base % 100) * clipped / 100;
            long const expected = exact < 0 ? 0 : exact > INT_MAX ? INT_MAX : exact;
            assert(unit.upgradePrice(UNIT_TO) == expected);
        }
    }
}
"""

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "upgrade_quote.cpp"
    exe = Path(directory) / "upgrade_quote"
    path.write_text(cpp.replace("@PRICE@", price).replace("@MODIFIER@", modifier)
                   .replace("@MODIFIER_TYPE@", modifier_type)
                   .replace("@ORIGINAL@", "true" if args.expect_original else "false"))
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions",
                    "-Wall", "-Wextra", "-Werror", "-pedantic", "-fno-pie", "-no-pie",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined",
                    str(path), "-o", str(exe)], check=True)
    env = {**os.environ, "ASAN_OPTIONS": "detect_leaks=0"}
    subprocess.run([str(exe)], check=True, env=env)
    for mode in ("multiply", "add"):
        if args.expect_original:
            run = subprocess.run([str(exe), mode], capture_output=True, text=True, env=env)
            assert run.returncode != 0 and "signed integer overflow" in run.stderr, run.stderr
        else:
            subprocess.run([str(exe), mode], check=True, env=env)

if args.expect_original:
    print("Original source reproduced signed multiplication and addition overflow.")
else:
    print("182 exact-source quote cases, bypass/discount/order controls and both overflow edges passed.")
