#!/usr/bin/env python3
"""Exercise the exact AI promotion selector and the actual promotion heal formula."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[2])
parser.add_argument("--expect-original", action="store_true")
args = parser.parse_args()


def extract(file, signature):
    source = (args.source_root / "CvGameCoreDLL" / file).read_text(encoding="latin-1")
    match = re.search(r"^" + re.escape(signature) + r"\n\{.*?^\}", source, re.M | re.S)
    assert match, signature
    return match.group(0)


fixture = r"""
#include <algorithm>
#include <cassert>
#include <iostream>
#define __int64 __INT64_TYPE__
#define PROFILE_FUNC() ((void)0)
enum PromotionTypes { NO_PROMOTION = -1, FIRST, SECOND, PROMOTION_COUNT };
#define FOR_EACH_ENUM(Promotion) for (PromotionTypes eLoopPromotion = FIRST; \
    eLoopPromotion < PROMOTION_COUNT; eLoopPromotion = PromotionTypes(eLoopPromotion + 1))

struct CvPromotionInfo {
    int change;
    bool survives;
    bool leader;
    int score;
    int getMaxHPValueChange() const { return change; }
    bool isSurviveMaxHPLoss() const { return survives; }
    bool isLeader() const { return leader; }
};

struct Rules {
    int base;
    CvPromotionInfo info[PROMOTION_COUNT];
    CvPromotionInfo const& getInfo(PromotionTypes p) const { return info[p]; }
    int getMAX_HIT_POINTS() const { return base; }
} GC;

struct CvUnit {
    int damage, modifier;
    bool protectedNow, dead;
    int getDamage() const { return damage; }
    int getMaxHPValueModifier() const { return modifier; }
    int maxHitPoints() const { return std::max(1, GC.base + modifier); }
    bool isDelayedDeath() const { return dead; }
    bool hasPromotionMaxHPLossSurvival() const { return protectedNow; }
    int promotionHeal(PromotionTypes) const;
};

struct CvUnitAI : CvUnit {
    int slots, applied, scores;
    bool taken[PROMOTION_COUNT];
    PromotionTypes firstApplied;

    CvUnitAI(int hp, int dmg, int mod, bool protectedNow_, bool dead_, int slots_) :
        slots(slots_), applied(0), scores(0), firstApplied(NO_PROMOTION)
    {
        GC.base = hp;
        damage = dmg;
        modifier = mod;
        protectedNow = protectedNow_;
        dead = dead_;
        taken[FIRST] = taken[SECOND] = false;
    }
    bool isPromotionReady() const { return slots > 0; }
    bool canPromote(PromotionTypes p) const { return slots > 0 && !taken[p]; }
    int AI_promotionValue(PromotionTypes p) { scores++; return GC.getInfo(p).score; }
    void promote(PromotionTypes p) {
        if (applied == 0) firstApplied = p;
        applied++;
        slots--;
        taken[p] = true;
        int const oldHP = maxHitPoints();
        damage -= promotionHeal(p);
        modifier += GC.getInfo(p).change;
        protectedNow = protectedNow || GC.getInfo(p).survives;
        if (maxHitPoints() < oldHP && damage >= maxHitPoints() && !dead) {
            if (protectedNow)
                damage = maxHitPoints() - 1;
            else
                dead = true;
        }
    }
    void AI_promote();
};

@HEAL@
@SELECT@

static void configure(int hpChange, bool rescue, int otherScore)
{
    CvPromotionInfo const first = {hpChange, rescue, false, 40};
    CvPromotionInfo const second = {0, false, false, otherScore};
    GC.info[FIRST] = first;
    GC.info[SECOND] = second;
}

int main()
{
    bool const original = @ORIGINAL@;
    configure(-55, false, 20);
    CvUnitAI lethal(100, 95, 0, false, false, 1);
    lethal.AI_promote();
    assert(lethal.firstApplied == (original ? FIRST : SECOND) && lethal.dead == original);
    assert(lethal.scores == (original ? 2 : 1));

    configure(-52, false, 0);
    CvUnitAI equality(100, 95, 0, false, false, 1);
    equality.AI_promote();
    assert(equality.applied == (original ? 1 : 0) && equality.dead == original);

    configure(-51, false, 20);
    CvUnitAI oneHPByHealing(100, 95, 0, false, false, 1);
    oneHPByHealing.AI_promote();
    assert(oneHPByHealing.firstApplied == FIRST && !oneHPByHealing.dead);
    assert(oneHPByHealing.maxHitPoints() - oneHPByHealing.damage == 1);

    configure(-55, true, 20);
    CvUnitAI selfProtection(100, 95, 0, false, false, 1);
    selfProtection.AI_promote();
    assert(selfProtection.firstApplied == FIRST && !selfProtection.dead);
    assert(selfProtection.maxHitPoints() - selfProtection.damage == 1);

    configure(-55, false, 20);
    CvUnitAI otherProtection(100, 95, 0, true, false, 1);
    otherProtection.AI_promote();
    assert(otherProtection.firstApplied == FIRST && !otherProtection.dead);
    assert(otherProtection.maxHitPoints() - otherProtection.damage == 1);

    configure(-100, false, 20);
    CvUnitAI flooredAndHealthy(100, 0, 0, false, false, 1);
    flooredAndHealthy.AI_promote();
    assert(flooredAndHealthy.firstApplied == FIRST && !flooredAndHealthy.dead);
    assert(flooredAndHealthy.maxHitPoints() - flooredAndHealthy.damage == 1);

    configure(-100, false, 0);
    CvUnitAI flooredAndWounded(100, 1, 0, false, false, 1);
    flooredAndWounded.AI_promote();
    assert(flooredAndWounded.applied == (original ? 1 : 0) && flooredAndWounded.dead == original);

    configure(-75, false, 20);
    CvUnitAI existingHP(100, 95, 30, false, false, 1);
    existingHP.AI_promote();
    assert(existingHP.firstApplied == FIRST && !existingHP.dead);
    assert(existingHP.maxHitPoints() == 55 && existingHP.damage == 48);

    configure(12, false, 20);
    CvUnitAI delayed(100, 100, 0, false, true, 2);
    delayed.AI_promote();
    assert(delayed.applied == (original ? 2 : 0));

    CvUnitAI stacking(100, 80, 0, false, false, 2);
    stacking.AI_promote();
    assert(stacking.applied == 2 && !stacking.dead && stacking.damage == 20);
    std::cout << (original ? "Original control" : "Fixed selector")
              << ": ten exact-source scenarios passed\n";
}
"""

fixture = fixture.replace("@HEAL@", extract("CvUnit.cpp", "int CvUnit::promotionHeal(PromotionTypes ePromotion) const"))
fixture = fixture.replace("@SELECT@", extract("CvUnitAI.cpp", "void CvUnitAI::AI_promote()"))
fixture = fixture.replace("@ORIGINAL@", "true" if args.expect_original else "false")
with tempfile.TemporaryDirectory() as tmp:
    cpp, output = Path(tmp) / "selector.cpp", Path(tmp) / "selector"
    cpp.write_text(fixture, encoding="utf-8")
    subprocess.run(["c++", "-std=c++03", "-pedantic-errors", "-Werror", "-Wall", "-Wextra",
                    "-O1", "-fsanitize=address,undefined", "-no-pie", "-fno-exceptions",
                    "-fno-sanitize-recover=all", str(cpp), "-o", str(output)], check=True)
    # This allocation-free harness also runs in containers where LeakSanitizer
    # cannot inspect the process. Keep address and UB checking enabled.
    subprocess.run([str(output)], check=True, env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0"))
