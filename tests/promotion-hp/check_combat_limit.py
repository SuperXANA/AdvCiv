#!/usr/bin/env python3
"""Compile actual ordinary-combat admission, resolution and forecast expressions against stubs."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source-root', type=Path, default=ROOT)
p.add_argument('--expect-original', action='store_true')
args = p.parse_args()
source = args.source_root / 'CvGameCoreDLL'


def read(name):
    # Omit commented-out historical implementations when finding expressions.
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', (source / name).read_text(encoding='latin-1'), flags=re.S)


def find(pattern, text):
    match = re.search(pattern, text, flags=re.S)
    if not match:
        raise ValueError('Cannot extract source pattern: ' + pattern)
    return match.group(0)


unit = read('CvUnit.cpp')
odds = read('CombatOdds.cpp')
helper = ('' if args.expect_original else
          find(r'int CvUnit::combatLimitAgainst\(CvUnit const& kDefender\) const\s*\{[^{}]*\}', unit))
admission = find(r'if \(kDefender\.getDamage\(\) >= [^;]+?return false;', unit)
for name in ('iLimit', 'iDamageLimit', 'iCombatLimit', 'iNormalLimit'):
    if re.search(r'\b' + name + r'\b', admission):
        eligibility_function = unit[unit.index('bool CvUnit::canAttack(const CvUnit& kDefender) const'):]
        admission = find(r'int (?:const )?' + name + r' = [^;]+;', eligibility_function) + '\n' + admission
        break
resolve_limit = '' if args.expect_original else find(r'int const iDamageLimit = combatLimitAgainst\(\*pDefender\);', unit)
resolve = find(r'int iDamage = iDefenderDamage;.*?if \(bLimitReached\)\s*\{\s*iDamage = [^;]+;', unit) + '\n}'
predict_line = find(r'att\.setHitsToWin\(intdiv::uceil\([^;]+;', odds)
# The old and new forecast may either name the remaining HP adjustment or compute it inline.
predict_prefix = ''
if 'iDefHitLimit' in predict_line:
    predict_prefix = find(r'int (?:const )?iDefHitLimit = [^;]+;', odds)
if 'iDamageLimit' in predict_prefix + predict_line:
    predict_prefix = find(r'int (?:const )?iDamageLimit = [^;]+;', odds) + '\n' + predict_prefix
sim = odds[odds.index('bool simulateCombat('):]
sim_prefix = '' if args.expect_original else find(r'int const iDamageLimit = [^;]+;', sim)
sim_hit = find(r'if \((?:std::min\(GC.getMAX_HIT_POINTS\(\) - 1,|iDamageLimit < kDefender.maxHitPoints\(\)).*?iDefenderTotalDamage \+= iDefenderDamage;', sim)

stub = r'''
#include <algorithm>
#include <cassert>
#include <iostream>

static struct Globals { int hp; int getMAX_HIT_POINTS() const { return hp; } } GC;
enum Domain { DOMAIN_LAND, DOMAIN_AIR };

class CvUnit {
    int cap, hp, damage, airCap;
    Domain domain;
public:
    CvUnit(int cap_, int hp_, int damage_, int airCap_ = 0, Domain domain_ = DOMAIN_LAND)
        : cap(cap_), hp(hp_), damage(damage_), airCap(airCap_), domain(domain_) {}
    int combatLimit() const { return cap; }
    int maxHitPoints() const { return hp; }
    int getDamage() const { return damage; }
    int currHitPoints() const { return hp - damage; }
    int airCombatLimit() const { return airCap; }
    Domain getDomainType() const { return domain; }
    int combatLimitAgainst(CvUnit const& kDefender) const;
    bool admission(CvUnit const& kDefender) const;
    bool resolve(CvUnit const* pDefender, int iDefenderDamage, int& dealt) const;
};
@HELPER@

bool CvUnit::admission(CvUnit const& kDefender) const {
    @ADMISSION@
    return true;
}

bool CvUnit::resolve(CvUnit const* pDefender, int iDefenderDamage, int& dealt) const {
    @RESOLVE_LIMIT@
    @RESOLVE@
    dealt = iDamage;
    return bLimitReached;
}

namespace intdiv {
    int uceil(int n, int d) { assert(n >= 0 && d > 0); return n / d + (n % d != 0); }
}
struct Combatant {
    int hits, damage;
    int damagePerRound() const { return damage; }
    void setHitsToWin(int n) { hits = n; }
};

int predict(CvUnit const& kAttacker, CvUnit const& kDefender, int damage) {
    Combatant att = {-1, damage};
    @PREDICT_PREFIX@
    @PREDICT_LINE@
    return att.hits;
}

bool simulateHit(CvUnit const& kAttacker, CvUnit const& kDefender, int iDefenderDamage,
        int& iDefenderTotalDamage) {
    (void)kDefender;
    @SIM_PREFIX@
    // A one-round loop preserves the production statement's break path.
    do {
        @SIM_HIT@
        return false;
    } while (false);
    return true;
}

int main() {
    GC.hp = 100;
    CvUnit normal(100, 100, 0);
    CvUnit boostAlreadyHit(100, 120, 105);
    CvUnit boostAt90(100, 120, 90);
    CvUnit limited(90, 100, 0);
    CvUnit reduced(100, 80, 75);
    int damage;
    if (@ORIGINAL@) {
        // Original source isolates the three real symptoms with ordinary data.
        assert(!normal.admission(boostAlreadyHit));
        assert(predict(normal, boostAt90, 10) == 1);
        assert(limited.resolve(&reduced, 25, damage) && damage == 15);
        damage = reduced.getDamage();
        assert(simulateHit(limited, reduced, 25, damage) && damage == 90);
        std::cout << "Original reproduces stuck defender, undercounted hits and lethal withdrawal.\n";
        return 0;
    }
    assert(normal.admission(boostAlreadyHit));
    assert(predict(normal, boostAt90, 10) == 3);
    assert(!limited.resolve(&reduced, 25, damage) && damage == 25);
    // Preserve air checks and forecasts; these model the existing raw cap.
    CvUnit air(100, 100, 0, 50, DOMAIN_AIR);
    assert(!air.admission(boostAlreadyHit));
    assert(predict(air, boostAt90, 10) == 1);
    // If a nonlethal action somehow starts beyond its cap, never add negative damage.
    CvUnit alreadyBeyond(100, 120, 95);
    assert(limited.resolve(&alreadyBeyond, 10, damage) && damage == 0);
    damage = alreadyBeyond.getDamage();
    assert(simulateHit(limited, alreadyBeyond, 10, damage) && damage == 95);

    int const nominal[] = {80, 100};
    int const maxDelta[] = {-30, -15, 0, 20, 40};
    int const capDelta[] = {-50, -15, 0, 20};
    int const perRound[] = {1, 3, 15, 50, 180};
    int cases = 0;
    for (unsigned n = 0; n < sizeof(nominal)/sizeof(nominal[0]); ++n)
    for (unsigned h = 0; h < sizeof(maxDelta)/sizeof(maxDelta[0]); ++h)
    for (unsigned c = 0; c < sizeof(capDelta)/sizeof(capDelta[0]); ++c) {
        GC.hp = nominal[n];
        int const maximum = GC.hp + maxDelta[h];
        int const raw = GC.hp + capDelta[c];
        int const cap = raw >= GC.hp ? maximum : std::min(raw, maximum);
        CvUnit attacker(raw, GC.hp, 0);
        for (int initial = 0; initial < maximum; ++initial)
        for (unsigned r = 0; r < sizeof(perRound)/sizeof(perRound[0]); ++r) {
            CvUnit defender(100, maximum, initial);
            int const hit = perRound[r];
            assert(attacker.combatLimitAgainst(defender) == cap);
            assert(attacker.admission(defender) == (initial < cap));
            int const remaining = std::max(0, cap - initial);
            assert(predict(attacker, defender, hit) == intdiv::uceil(remaining, hit));
            if (attacker.admission(defender)) {
                bool const withdraw = cap < maximum && hit >= remaining;
                assert(attacker.resolve(&defender, hit, damage) == withdraw);
                assert(damage == (withdraw ? remaining : hit));
                assert(damage > 0);
                assert(!withdraw || initial + damage == cap);
                int simulated = initial;
                assert(simulateHit(attacker, defender, hit, simulated) == withdraw);
                assert(simulated == initial + damage);
                // For baseline HP and an eligible attack, original behavior is exact.
                if (maximum == GC.hp) {
                    bool const oldWithdraw = std::min(GC.hp - 1, initial + hit) >= raw;
                    assert(withdraw == oldWithdraw);
                    assert(damage == (oldWithdraw ? raw - initial : hit));
                }
            }
            ++cases;
        }
    }
    std::cout << cases << " actual-source admission, hit-limit, forecast and simulation cases passed.\n";
}
'''
cpp = stub
for label, code in {
    'HELPER': helper, 'ADMISSION': admission, 'RESOLVE_LIMIT': resolve_limit,
    'RESOLVE': resolve, 'PREDICT_PREFIX': predict_prefix, 'PREDICT_LINE': predict_line,
    'SIM_PREFIX': sim_prefix, 'SIM_HIT': sim_hit,
    'ORIGINAL': 'true' if args.expect_original else 'false',
}.items():
    cpp = cpp.replace('@' + label + '@', code)
if args.expect_original:
    # Only resolve the tests that exist on the old source.
    cpp = cpp[:cpp.index('    assert(normal.admission(boostAlreadyHit));')] + '}\n'

with tempfile.TemporaryDirectory() as folder:
    source_path = Path(folder) / 'hp-combat-limit.cpp'
    target = Path(folder) / 'check'
    source_path.write_text(cpp)
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++03', '-Wall', '-Wextra', '-Werror',
                    '-pedantic-errors', '-fno-exceptions', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-no-pie', str(source_path), '-o', str(target)], check=True)
    subprocess.run([str(target)], env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'}, check=True)
