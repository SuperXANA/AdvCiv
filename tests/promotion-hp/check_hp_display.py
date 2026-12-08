#!/usr/bin/env python3
"""Compile the production strength and group damage display arithmetic with C++03 stubs."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


# XANA: 12-08-2026 Verify unit and group displays with variable maximum HP (ChatGPT)
def extract(source, pattern):
    match = re.search(pattern, source, re.M | re.S)
    if not match:
        raise ValueError("Missing production code for " + pattern)
    return match.group(0)


CPP = r"""
#include <cassert>
#include <cwchar>
#include <iostream>
#include <stdint.h>
#include <string>
#include <vector>

typedef int64_t __int64; // Host equivalent of the MSVC 7.1 type.

enum Domain { DOMAIN_LAND, DOMAIN_AIR };
enum Symbol { STRENGTH_CHAR };

struct CvUnit {
    int landStrength, airStrength, maxHP, damage;
    Domain domain;
    int currHitPoints() const { return maxHP - damage; }
    int maxHitPoints() const { return maxHP; }
    int getDamage() const { return damage; }
    int baseCombatStr() const { return landStrength; }
    int airBaseCombatStr() const { return airStrength; }
    Domain getDomainType() const { return domain; }
};

class CvWString : public std::wstring {
public:
    void Format(const wchar_t* pattern, float strength, int fullStrength, wchar_t symbol) {
        assert(std::wstring(pattern) == L"%.1f/%d%c");
        wchar_t text[80];
        std::swprintf(text, 80, L"%.1f/%d%lc", strength, fullStrength, symbol);
        assign(text);
    }

    static std::wstring format(const wchar_t* pattern, int first, int second = 0, int third = 0) {
        wchar_t text[80];
        std::swprintf(text, 80, pattern, first, second, third);
        return text;
    }

    static std::wstring format(const wchar_t* pattern, wchar_t symbol) {
        assert(std::wstring(pattern) == L"%c");
        wchar_t text[2];
        std::swprintf(text, 2, L"%lc", symbol);
        return text;
    }
};

struct CvDLL {
    wchar_t getSymbolID(Symbol) const { return L'*'; }
} dll;
CvDLL* gDLL = &dll;

typedef std::wstring CvWStringBuffer;
class CvGameTextMgr {
public:
    static void setHurtUnitStrength(CvWString& buffer, const CvUnit& unit, int hitPoints = -1);
    static @AVERAGEDECL@;
};

@HELPER@
@STRENGTH@
@AVERAGE@

class Group : public std::vector<CvUnit> {
public:
    int getNumUnits() const { return static_cast<int>(size()); }
};
#define FOR_EACH_UNIT_IN(unit, group) \
    for (const CvUnit* unit = &(group).front(); unit != &(group).front() + (group).size(); ++unit)

static std::wstring groupHelp(const Group* pHeadGroup) {
    std::wstring szString;
    @GROUP@
    return szString;
}

static std::wstring ownerStackHelp(const Group& units) {
    @OWNERDECL@
    FOR_EACH_UNIT_IN(pUnit, units) {
        @OWNERUPDATE@
    }
    CvWStringBuffer buffer;
    CvGameTextMgr::appendAverageStrength(buffer, iSumMaxStrengthTimes100, iSumStrengthTimes100,
            units.getNumUnits());
    return buffer;
}

static std::wstring plotStackHelp(const Group& units) {
    @PLOTDECL@
    aiUnitStrength.assign(1, 0);
    aiUnitMaxStrength.assign(1, 0);
    int const iIndex = 0;
    FOR_EACH_UNIT_IN(pLoopUnit, units) {
        @PLOTUPDATE@
    }
    CvWStringBuffer buffer;
    CvGameTextMgr::appendAverageStrength(buffer, aiUnitMaxStrength[iIndex], aiUnitStrength[iIndex],
            units.getNumUnits());
    return buffer;
}

static void expect(const std::wstring& actual, const wchar_t* expected) {
    if (actual != expected)
        std::wcerr << L"Expected [" << expected << L"], got [" << actual << L"]\n";
    assert(actual == expected);
}

static void checkStrength(const CvUnit& unit, const wchar_t* expected, int hitPoints = -1) {
    CvWString actual;
    CvGameTextMgr::setHurtUnitStrength(actual, unit, hitPoints);
    expect(actual, expected);
}

static void checkStacks(const Group& units, const wchar_t* expected) {
    expect(ownerStackHelp(units), expected);
    expect(plotStackHelp(units), expected);
}

int main(int argc, const char* const* argv) {
    const bool original = @ORIGINAL@;
    const CvUnit aggregateWideHP = {2, 0, 11000000, 110000, DOMAIN_LAND};
    Group group;
    if (argc > 1) {
        group.assign(2, aggregateWideHP);
        if (argv[1][0] == 'o')
            expect(ownerStackHelp(group), L" (2) 1.98/2*");
        else
            expect(plotStackHelp(group), L" (2) 1.98/2*");
        return 0;
    }

    const CvUnit lower = {10, 0, 50, 24, DOMAIN_LAND};
    const CvUnit raised = {2, 0, 250, 1, DOMAIN_LAND};
    const CvUnit air = {8, 6, 60, 30, DOMAIN_AIR};
    const CvUnit stock = {6, 0, 100, 30, DOMAIN_LAND};
    const CvUnit stockNearFull = {2, 0, 100, 1, DOMAIN_LAND};
    const CvUnit nearDeath = {2, 0, 250, 249, DOMAIN_LAND};
    checkStrength(lower, original ? L"9.9/10*" : L"5.2/10*");
    checkStrength(lower, original ? L"9.9/10*" : L"5.0/10*", 25);
    checkStrength(raised, original ? L"2.0/2*" : L"1.9/2*");
    checkStrength(air, L"3.0/6*");
    checkStrength(stock, L"4.2/6*");
    checkStrength(stockNearFull, L"1.9/2*");
    checkStrength(nearDeath, L"0.1/2*");

    const CvUnit highDamage = {2, 0, 150, 100, DOMAIN_LAND};
    const CvUnit halfDamage = {2, 0, 50, 25, DOMAIN_LAND};
    const CvUnit healthy = {6, 0, 200, 0, DOMAIN_LAND};
    group.assign(2, highDamage);
    expect(groupHelp(&group), original ? L" -50%" : L" 34%");
    group[1] = halfDamage;
    expect(groupHelp(&group), original ? L" 19%" : L" 42%");
    group.assign(2, stock);
    expect(groupHelp(&group), L" 70%");
    checkStacks(group, L" (2) 4.20/6*");
    const CvUnit halfHP = {6, 0, 50, 25, DOMAIN_LAND};
    group[1] = halfHP;
    checkStacks(group, L" (2) 3.60/6*");
    group.assign(2, healthy);
    expect(groupHelp(&group), L"");
    checkStacks(group, L" (2) 6*");

    if (!original) {
        // These inputs overflow the old 32-bit intermediate products.
        const CvUnit wide = {10, 0, 2000000000, 1000000000, DOMAIN_LAND};
        checkStrength(wide, L"5.0/10*");
        group.assign(2, wide);
        expect(groupHelp(&group), L" 50%");
        group.assign(2, aggregateWideHP);
        checkStacks(group, L" (2) 1.98/2*");
        const CvUnit aggregateWideStrength = {20000000, 0, 100, 25, DOMAIN_LAND};
        group.assign(2, aggregateWideStrength);
        checkStacks(group, L" (2) 15000000/20000000*");
    }

    std::cout << (original ? "Reproduced five old displays with variable HP and 12 controls"
                           : "Passed 23 single-unit, debug group and stack display checks") << '\n';
}
"""


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-ref", help="Read the production source from this Git commit.")
    parser.add_argument("--expect-original", action="store_true")
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    relative_path = "CvGameCoreDLL/CvGameTextMgr.cpp"
    source = (
        subprocess.check_output(["git", "show", f"{args.source_ref}:{relative_path}"], cwd=root)
        if args.source_ref else (root / relative_path).read_bytes()
    ).decode("latin-1")
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)
    average = extract(source, r"^void CvGameTextMgr::appendAverageStrength\(.*?^\}")
    substitutions = {
        "HELPER": "" if args.expect_original else extract(source, r"__int64 strengthInHundredths\(.*?\}"),
        "STRENGTH": extract(source, r"^void CvGameTextMgr::setHurtUnitStrength\(.*?^\}"),
        "GROUP": extract(source, r"int iAverageDamage = 0;.*?100 - iAverageDamage\)\);"),
        "AVERAGEDECL": average.split("{", 1)[0].replace("CvGameTextMgr::", "").strip(),
        "AVERAGE": average,
        "OWNERDECL": extract(source, r"(?:int|__int64) iSumStrengthTimes100 = 0;.*?"
                                    r"iSumMaxStrengthTimes100 = 0;"),
        "OWNERUPDATE": extract(source, r"if\(pUnit->maxHitPoints\(\) <= 0\).*?iSumMaxStrengthTimes100 \+=.*?\}"),
        "PLOTDECL": extract(source, r"static std::vector<[^>]+> aiUnitStrength;.*?aiUnitMaxStrength;"),
        "PLOTUPDATE": extract(source, r"int iBase = \(DOMAIN_AIR == pLoopUnit->getDomainType\(\).*?"
                                      r"aiUnitStrength\[iIndex\] \+=.*?\}"),
        "ORIGINAL": str(args.expect_original).lower(),
    }
    fixture = re.sub(r"@([A-Z]+)@", lambda match: substitutions[match[1]], CPP)
    with tempfile.TemporaryDirectory() as temp:
        cpp = Path(temp) / "check.cpp"
        binary = Path(temp) / "check"
        cpp.write_text(fixture)
        flags = ["-fsanitize=undefined", "-fno-sanitize-recover=undefined"] if args.sanitize else []
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++03", "-pedantic-errors", "-Wall",
                        "-Wextra", "-Werror", "-fno-exceptions", *flags, str(cpp), "-o", str(binary)],
                       check=True)
        subprocess.run([str(binary)], check=True)
        if args.expect_original and args.sanitize:
            for stack in ("owner", "plot"):
                result = subprocess.run([str(binary), stack], text=True, capture_output=True)
                if result.returncode == 0 or "signed integer overflow" not in result.stderr:
                    raise RuntimeError(f"Original {stack} stack did not overflow:\n{result.stderr}")
                print(f"Reproduced old {stack} stack overflow with UBSan.")
# XANA: 12-08-2026 Verify unit and group displays with variable maximum HP (ChatGPT)
