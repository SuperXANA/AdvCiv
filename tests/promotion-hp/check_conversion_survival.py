#!/usr/bin/env python3
"""Compile the conversion and promotion HP-loss source paths in a C++03 fixture."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile


def section(text, start, end):
    offset = text.index(start)
    return text[offset:text.index(end, offset) + len(end)]


def function(text, signature):
    start = text.index(signature)
    left = text.index("{", start)
    depth = 0
    for right in range(left, len(text)):
        if text[right] == "{":
            depth += 1
        elif text[right] == "}":
            depth -= 1
            if depth == 0:
                return text[start:right + 1]
    raise ValueError("Unclosed function: " + signature)


def fixture(root, expect_original):
    cpp = (root / "CvGameCoreDLL/CvUnit.cpp").read_text(encoding="latin-1")
    header = (root / "CvGameCoreDLL/CvUnit.h").read_text(encoding="latin-1")
    info = (root / "CvGameCoreDLL/CvInfo_Unit.h").read_text(encoding="latin-1")
    promotion = function(cpp, "void CvUnit::setHasPromotion(")
    damage = function(cpp, "void CvUnit::setDamage(")
    helpers = ("hasPromotionMaxHPLossSurvival", "resolveLethalMaxHPLoss")
    helper_defs = []
    if not expect_original:
        for name in helpers:
            assert re.search(r"bool " + name + r"\([^\n]*;", header), name
            helper_defs.append(function(cpp, "bool CvUnit::" + name + "("))
    elif any("bool CvUnit::" + name in cpp for name in helpers):
        raise ValueError("Original control requires the unpatched user source")

    graphics_end = promotion.index("updatePromotionLayers(getEntity());")
    graphics_end = promotion.index("\n", graphics_end)
    fragments = {
        "MAX_HP": function(header, "DllExport int maxHitPoints").removeprefix("DllExport "),
        "DEAD": function(header, "DllExport bool isDead").removeprefix("DllExport "),
        "SURVIVAL_FLAG": function(info, "bool isSurviveMaxHPLoss() const"),
        "CONVERSION": section(cpp, "void CvUnit::convert(", "setMoves(pUnit->getMoves());") + "\n}",
        "MUTATION": section(promotion, "void CvUnit::setHasPromotion(",
                            "int iChange = (isHasPromotion(ePromotion) ? 1 : -1);")
                    + "\n\t" + section(promotion, "changeMaxHPValueModifier(", ";")
                    + promotion[graphics_end:],
        "MODIFIER": function(cpp, "void CvUnit::changeMaxHPValueModifier("),
        "GET_MODIFIER": function(cpp, "int CvUnit::getMaxHPValueModifier("),
        "DAMAGE": section(damage, "m_iDamage = range(", ";") + "\n\t"
                  + section(damage, "if (isDead())", "kill(true, ePlayer);"),
        "HELPERS": "\n".join(helper_defs),
        "ORIGINAL": "true" if expect_original else "false",
    }
    return re.sub(r"@([A-Z_]+)@", lambda match: fragments[match.group(1)], SOURCE)


SOURCE = r"""
#include <algorithm>
#include <cassert>
#include <cstdio>

enum { NUM_PROMOTIONS = 4, PROTECTION = (1 << 1) | (1 << 2) };
#define FOR_EACH_ENUM(Name) for (int eLoop##Name = 0; eLoop##Name < NUM_PROMOTIONS; ++eLoop##Name)
typedef int PromotionTypes;
struct PromotionInfo
{
    int iHP;
    bool m_bSurviveMaxHPLoss;
    int getMaxHPValueChange() const { return iHP; }
    @SURVIVAL_FLAG@
};
struct Globals
{
    int getMAX_HIT_POINTS() const { return 100; }
    PromotionInfo const& getInfo(int i) const
    {
        static PromotionInfo const aInfo[] = {
            { -25, false }, { 0, true }, { 25, true }, { -105, false }
        };
        return aInfo[i];
    }
} GC;
struct PromotionSet
{
    int n;
    PromotionSet() : n(0) {}
    void set(int i, bool b)
    {
        n = (n & ~(1 << i)) | (b ? (1 << i) : 0);
    }
    bool get(int i) const { return (n & (1 << i)) != 0; }
};
struct UnitInfo
{
    int n;
    bool getFreePromotions(int i) const { return (n & (1 << i)) != 0; }
};
int range(int n, int lo, int hi) { return std::max(lo, std::min(n, hi)); }
struct CvUnit
{
    explicit CvUnit(int iFree = 0) : m_pUnitInfo(&info), m_iDamage(0),
            m_iMaxHPValueModifier(0), delayed(false), turn(0), moves(0)
    {
        info.n = iFree;
        FOR_EACH_ENUM(Promotion)
        {
            if (info.getFreePromotions(eLoopPromotion))
                setHasPromotion(eLoopPromotion, true);
        }
    }
    void setHasPromotion(PromotionTypes, bool);
    void convert(CvUnit*);
    void changeMaxHPValueModifier(int);
    bool hasPromotionMaxHPLossSurvival() const;
    bool resolveLethalMaxHPLoss(int, int);
    @MAX_HP@
    @DEAD@
    int getMaxHPValueModifier() const;
    int getDamage() const { return m_iDamage; }
    bool isHasPromotion(int i) const { return m_abHasPromotion.get(i); }
    bool isDelayedDeath() const { return delayed; }
    int getGameTurnCreated() const { return turn; }
    int getMoves() const { return moves; }
    void setGameTurnCreated(int n) { turn = n; }
    void setMoves(int n) { moves = n; }
    void kill(bool bDelay, int) { assert(bDelay); delayed = true; }
    void setDamage(int iNewValue, int ePlayer = -1)
    {
        @DAMAGE@
    }
    UnitInfo info;
    UnitInfo const* m_pUnitInfo;
    PromotionSet m_abHasPromotion;
    int m_iDamage, m_iMaxHPValueModifier;
    bool delayed;
    int turn, moves;
};
@MUTATION@
@MODIFIER@
@GET_MODIFIER@
@HELPERS@
@CONVERSION@

int main()
{
    bool const bOriginal = @ORIGINAL@;
    CvUnit guarded(1 << 1), unguarded, lostLastGuard(1 << 2), alreadyDead(1 << 1);
    guarded.setDamage(82);
    guarded.setHasPromotion(0, true);
    assert(guarded.maxHitPoints() == 75 && guarded.getDamage() == 74 && !guarded.delayed);
    unguarded.setDamage(82);
    unguarded.setHasPromotion(0, true);
    assert(unguarded.maxHitPoints() == 75 && unguarded.getDamage() == 75 && unguarded.delayed);
    lostLastGuard.setDamage(105);
    lostLastGuard.setHasPromotion(2, false);
    assert(lostLastGuard.maxHitPoints() == 100 && lostLastGuard.delayed);
    alreadyDead.setDamage(100);
    alreadyDead.setHasPromotion(0, true);
    assert(alreadyDead.delayed && alreadyDead.getDamage() == 100);
    CvUnit source(1 << 1);
    source.setDamage(82);
    CvUnit target(1 << 0);
    target.convert(&source);
    assert(target.maxHitPoints() == 75);
    assert(target.getDamage() == (bOriginal ? 75 : 74) && target.delayed == bOriginal);
    CvUnit sameMax(1 << 1);
    sameMax.convert(&alreadyDead);
    assert(sameMax.maxHitPoints() == 75 && sameMax.getDamage() == 75 && sameMax.delayed);

    int cases = 0, rescues = 0;
    for (int own = 0; own < (1 << NUM_PROMOTIONS); ++own)
    {
        for (int free = 0; free < (1 << NUM_PROMOTIONS); ++free)
        {
            CvUnit from(own);
            from.setGameTurnCreated(37);
            from.setMoves(14);
            int const oldHP = from.maxHitPoints();
            for (int damage = 0; damage < oldHP; ++damage)
            {
                ++cases;
                from.setDamage(damage);
                CvUnit to(free);
                to.convert(&from);
                int const newHP = to.maxHitPoints();
                bool const wouldRescue = newHP < oldHP && damage >= newHP &&
                        ((own | free) & PROTECTION) != 0;
                rescues += wouldRescue ? 1 : 0;
                int const expected = (!bOriginal && wouldRescue ? newHP - 1 : std::min(damage, newHP));
                assert(to.getDamage() == expected && to.delayed == (expected == newHP));
                assert(to.getGameTurnCreated() == 37 && to.getMoves() == 14);
            }
        }
    }
    assert(rescues > 0);
    std::printf("%s: %d conversions, %d qualifying lethal HP losses, direct controls passed\n",
            bOriginal ? "Original control reproduced missed rescues" : "Fixed checkout preserved rescues",
            cases, rescues);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--expect-original", action="store_true")
    parser.add_argument("--cxx", default="c++")
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "test.cpp"
        binary = Path(folder) / "test"
        source.write_text(fixture(args.source_root, args.expect_original), encoding="utf-8")
        flags = ["-std=c++03", "-pedantic-errors", "-Werror", "-Wall", "-Wextra",
                 "-fno-exceptions", "-fno-rtti"]
        if args.sanitize:
            flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
        subprocess.run([args.cxx, *flags, str(source), "-o", str(binary)], check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    main()
