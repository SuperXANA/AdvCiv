#!/usr/bin/env python3
"""Check exact overlay scope and exercise the actual unit-scrapping branch."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
BASELINE = '5970334b64a875b5cdb370c94fc9a98db4eacda6'
PREVIOUS = '3e2f80ea18e65e5a334f2add86f614dd635424e3'
SOURCE = 'CvGameCoreDLL/CvPlayerAI.cpp'

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--expect-original', action='store_true')
args = parser.parse_args()


def at(commit):
    return subprocess.check_output(['git', '-C', str(ROOT), 'show', commit + ':' + SOURCE])


old = at(PREVIOUS)
marker = b'// XANA: 05-31-2025 First Impression Modified By Other Leader\n'
first = old.index(marker)
last = old.index(marker, first + len(marker)) + len(marker)
feature = old[first:last]
assert old.count(marker) == 2
if args.expect_original:
    source = old
else:
    source = (ROOT / SOURCE).read_bytes()
    assert source.count(feature) == 1
    assert source.replace(feature, b'', 1) == at(BASELINE)

function = source.index(b'void CvPlayerAI::AI_doTurnUnitsPost()')
first = source.index(b'bool bKilled = false;', function)
end_token = b'pLoopUnit->AI_upgrade();'
last = source.index(end_token, first) + len(end_token)
scrap = source[first:last]
assert scrap.count(b'pLoopUnit->scrap();') == 1
assert scrap.count(b'pLoopUnit->doDelayedDeath();') == 1

CPP = r'''
#include <algorithm>
#include <cassert>
#include <cstdio>

enum { NO_UNITCOMBAT = -1, NO_TEAM = -1, OWN_PLAYER = 1 };
enum { PUF_canDefendGroupHead, PUF_isCityAIType };
int const gUnitLogLevel = 0;
void logBBAI(char const*, ...) {}

struct Game { int getGameTurn() const { return 20; } };
struct Globals { Game const& getGame() const { static Game kGame; return kGame; } } GC;
struct Name { char const* GetCString() const { return "unit"; } };

struct CvCityAI {
 int owner, cityExp;
 int getOwner() const { return owner; }
 int getFreeExperience() const { return cityExp; }
 int getDomainFreeExperience(int) const { return 0; }
 int getUnitCombatFreeExperience(int) const { return 0; }
 int AI_minDefenders() const { return 2; }
 int AI_neededDefenders() const { return 2; }
};

struct CvPlot {
 CvCityAI const* city;
 int defenders;
 bool danger;
 CvCityAI const* AI_getPlotCity() const { return city; }
 int plotCount(int, int, int, int, int, int) const { return defenders; }
};

struct Unit {
 CvPlot const* p;
 int combatType, exp, creation;
 bool founder, cargo;
 int scraps, deaths, upgrades;
 int getUnitCombatType() const { return combatType; }
 bool isFound() const { return founder; }
 bool hasCargo() const { return cargo; }
 int getExperience() const { return exp; }
 CvPlot const& getPlot() const { return *p; }
 CvPlot const* plot() const { return p; }
 int getGameTurnCreated() const { return creation; }
 int getDomainType() const { return 0; }
 int area() const { return 0; }
 Name getName(int) const { return Name(); }
 void scrap() { ++scraps; }
 void doDelayedDeath() { ++deaths; }
 void AI_upgrade() { ++upgrades; }
};

struct AI {
 int getID() const { return OWN_PLAYER; }
 bool AI_isAnyPlotDanger(CvPlot const& kPlot, int, bool) const { return kPlot.danger; }
 int AI_maxUnitCostPerMil(int, int) const { return 100; }
 int AI_unitCostPerMil() const { return 50; }
 char const* getCivilizationDescription(int) const { return "civilization"; }
 bool evaluate(Unit* pLoopUnit, bool bNoDisband, int iCostPerMil) const {
  CvPlot const* pLastUpgradePlot = pLoopUnit->plot();
  @SCRAP@
  assert((pLastUpgradePlot == NULL) == bKilled);
  if (bKilled) assert(iCostPerMil == AI_unitCostPerMil());
  return bKilled;
 }
};

int main() {
 unsigned incorrect = 0, normalScraps = 0, attempts = 0;
 AI ai;
 for (unsigned bits = 0; bits < 4096; ++bits) {
  bool const founder = (bits & 1) != 0;
  bool const cargo = (bits & 2) != 0;
  bool const disbandAllowed = (bits & 4) != 0;
  bool const combatType = (bits & 8) != 0;
  bool const hasCity = (bits & 16) != 0;
  bool const ownCity = (bits & 32) != 0;
  bool const cityExp = (bits & 64) != 0;
  bool const lowUnitExp = (bits & 128) != 0;
  bool const oldEnough = (bits & 256) != 0;
  bool const extraDefenders = (bits & 512) != 0;
  bool const safe = (bits & 1024) != 0;
  bool const overspending = (bits & 2048) != 0;
  CvCityAI city = {ownCity ? OWN_PLAYER : 2, cityExp ? 4 : 0};
  CvPlot p = {hasCity ? &city : NULL, extraDefenders ? 3 : 2, !safe};
  Unit u = {&p, combatType ? 0 : NO_UNITCOMBAT, lowUnitExp ? 1 : 4,
            oldEnough ? 11 : 12, founder, cargo, 0, 0, 0};
  bool const ordinaryCandidate = disbandAllowed && combatType && hasCity && ownCity &&
    cityExp && lowUnitExp && oldEnough && extraDefenders && safe && overspending;
  bool const expected = ordinaryCandidate && !founder && !cargo;
  bool const result = ai.evaluate(&u, !disbandAllowed, overspending ? 103 : 102);
  assert(u.scraps == int(result) && u.deaths == int(result) && u.upgrades == int(!result));
  if (result != expected) {
   assert(@ORIGINAL@ && ordinaryCandidate && (founder || cargo) && result);
   ++incorrect;
  }
  normalScraps += expected && result;
  attempts += u.upgrades;
 }
 assert(normalScraps == 1);
 assert(incorrect == (@ORIGINAL@ ? 3u : 0u));
 assert(attempts == 4095u - incorrect);
 std::printf("4096 exact-source scrap cases, %u wrongful scraps, %u normal scraps.\n",
             incorrect, normalScraps);
}
'''

result = CPP.encode().replace(b'@SCRAP@', scrap).replace(
    b'@ORIGINAL@', b'true' if args.expect_original else b'false')
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'check.cpp'
    exe = Path(tmp) / 'check'
    src.write_bytes(result)
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++03', '-fno-exceptions',
                    '-Wall', '-Wextra', '-Werror', '-pedantic', '-fno-pie', '-no-pie',
                    '-fsanitize=address,undefined', str(src), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True, env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
