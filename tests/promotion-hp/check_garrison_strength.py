#!/usr/bin/env python3
# XANA: 12-08-2026 Test culture garrison strength with variable maximum HP (ChatGPT)
"""Exercise the real CvUnit::garrisonStrength calculation with C++03 stubs."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
CPP = r"""
#include <cassert>
#include <climits>
#include <iostream>
#include <stdint.h>

typedef int64_t __int64; // Host equivalent of the MSVC 7.1 type.
enum Domain { DOMAIN_LAND, DOMAIN_SEA };

struct UnitInfo {
    int cultureGarrisonValue;
    int getCultureGarrisonValue() const { return cultureGarrisonValue; }
};

struct CvUnit {
    const UnitInfo* m_pUnitInfo;
    Domain domain;
    bool fights;
    int hp, maxHP, strength, limit, defense, extraCombat;
    Domain getDomainType() const { return domain; }
    bool canFight() const { return fights; }
    int currHitPoints() const { return hp; }
    int maxHitPoints() const { return maxHP; }
    int baseCombatStr() const { return strength; }
    int combatLimit() const { return limit; }
    int cityDefenseModifier() const { return defense; }
    int getExtraCombatPercent() const { return extraCombat; }
    int garrisonStrength() const;
};

@GARRISON@

static void expect(const CvUnit& unit, int expected) {
    const int actual = unit.garrisonStrength();
    if (actual != expected)
        std::cerr << "Expected " << expected << ", got " << actual
                  << " at " << unit.hp << "/" << unit.maxHP << " HP\n";
    assert(actual == expected);
}

int main() {
    const UnitInfo garrison = {1};
    const UnitInfo noGarrison = {0};
    CvUnit unit = {&garrison, DOMAIN_LAND, true, 100, 100, 6, 100, 30, 10};
    for (unit.limit = 90; unit.limit <= 100; unit.limit += 10) {
        const int originalModifier = (unit.limit == 100 ? 100 : 50) + 40;
        for (unit.hp = 0; unit.hp <= 100; ++unit.hp)
            expect(unit, 6 * (originalModifier * unit.hp / 100));
        for (unit.maxHP = 50; unit.maxHP <= 150; unit.maxHP += 50) {
            unit.hp = unit.maxHP;
            expect(unit, 6 * originalModifier);
            unit.hp /= 2;
            expect(unit, 6 * (originalModifier / 2));
        }
        unit.maxHP = 100;
    }
    unit.limit = 100;
    unit.hp = unit.maxHP = INT_MAX;
    expect(unit, 840);
    unit.hp /= 2;
    expect(unit, 414); // Just under half. Truncate before multiplying by base strength.
    unit.domain = DOMAIN_SEA;
    expect(unit, 0);
    unit.domain = DOMAIN_LAND;
    unit.fights = false;
    expect(unit, 0);
    unit.fights = true;
    unit.m_pUnitInfo = &noGarrison;
    expect(unit, 0);
    std::cout << "219 culture garrison cases passed\n";
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    source = parser.parse_args().source_root / "CvGameCoreDLL" / "CvUnit.cpp"
    unit_source = source.read_text(encoding="latin-1")
    function = re.search(r"^int CvUnit::garrisonStrength\(\) const\n\{.*?^\}",
                         unit_source, re.M | re.S)
    if function is None:
        raise ValueError("Cannot find CvUnit::garrisonStrength in " + str(source))
    with tempfile.TemporaryDirectory(prefix="advciv-garrison-") as directory:
        cpp = Path(directory, "check.cpp")
        binary = cpp.with_suffix("")
        cpp.write_text(CPP.replace("@GARRISON@", function.group()), encoding="latin-1")
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++03", "-pedantic-errors",
                        "-Wall", "-Wextra", "-Werror", "-fno-exceptions",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all",
                        str(cpp), "-o", str(binary)], check=True)
        try:
            subprocess.run([str(binary)], check=True, stderr=subprocess.PIPE, text=True)
        except subprocess.CalledProcessError as failure:
            print(failure.stderr, end="", file=sys.stderr)
            raise


if __name__ == "__main__":
    main()
# XANA: 12-08-2026 Test culture garrison strength with variable maximum HP (ChatGPT)
