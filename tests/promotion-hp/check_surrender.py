#!/usr/bin/env python3
"""Host C++03 checks for surrender damage and visible-combat damage replay."""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path


def body(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for end in range(opening, len(source)):
        depth += (source[end] == "{") - (source[end] == "}")
        if depth == 0:
            return source[opening:end + 1]
    raise ValueError("Unclosed function " + signature)


def fixture(root):
    cpp = (root / "CvUnit.cpp").read_text(encoding="utf-8-sig")
    header = (root / "CvUnit.h").read_text(encoding="utf-8-sig")
    arithmetic = (root / "ArithmeticUtils.h").read_text(encoding="utf-8-sig")
    update = body(cpp, "void CvUnit::updateCombat(")
    surrender = body(update, "if (!pDefender->canDefend())")
    call, = re.findall(r"pDefender->setDamage\([^;]+;", surrender)
    replay = body(cpp, "int CvUnit::planBattle(")
    defender_cap, = re.findall(r"iDefenderDamage = std::min\([^;]+;", replay)
    attacker_cap, = re.findall(r"iAttackerDamage = std::min\([^;]+;", replay)
    return r'''
#include <cassert>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#define FAssert(condition) assert(condition)
#define FAssertMsg(condition, message) assert(condition)
typedef int PlayerTypes;
struct Globals {
    int getMAX_HIT_POINTS() const { return 100; }
    Globals const& getGame() const { return *this; }
    Globals const& UI() const { return *this; }
    bool isFinalInitialized() const { return true; }
    int getSelectionPlot() const { return 0; }
    void setDirty(int, bool) const {}
} GC;
Globals* gDLL = &GC;
enum { MISSION_DAMAGE, InfoPane_DIRTY_BIT, PlotListButtons_DIRTY_BIT };
inline int range(int iNum, int iLow, int iHigh)
''' + body(arithmetic, "inline int range(int iNum, int iLow, int iHigh)") + r'''
struct CvUnit {
    int modifier, m_iDamage, killCount, killer;
    bool delayed;
    CvUnit(int hpModifier, int damage) : modifier(hpModifier),
        m_iDamage(damage), killCount(0), killer(-1), delayed(false) {}
    int getMaxHPValueModifier() const { return modifier; }
    int getDamage() const { return m_iDamage; }
    int getTeam() const { return 7; }
    PlayerTypes getVisualOwner(int team) const { return team + 11; }
    int plot() const { return 1; }
    bool IsSelected() const { return false; }
    void NotifyEntity(int) {}
    void setInfoBarDirty(bool) {}
    void kill(bool delay, PlayerTypes player) {
        ++killCount; killer = player; delayed = delay;
    }
    int maxHitPoints() const
''' + body(header, "int maxHitPoints() const") + r'''
    int currHitPoints() const
''' + body(header, "int currHitPoints() const") + r'''
    bool isDead() const
''' + body(header, "bool isDead() const") + r'''
    void setDamage(int iNewValue, PlayerTypes ePlayer, bool bNotifyEntity = true);
    void surrender(CvUnit* pDefender) {
''' + call + r'''
    }
};
void CvUnit::setDamage(int iNewValue, PlayerTypes ePlayer, bool bNotifyEntity)
''' + body(cpp, "void CvUnit::setDamage(") + r'''
int checkReplay(int modifier, int entry, bool hitDefender) {
    CvUnit attacker(modifier, 75 + modifier), defender(modifier, 75 + modifier);
    CvUnit* pAttackUnit = &attacker;
    CvUnit* pDefenceUnit = &defender;
    int const combat_log[] = { entry };
    int const i = 0;
    int iAttackerDamage = pAttackUnit->getDamage();
    int iDefenderDamage = pDefenceUnit->getDamage();
    if (hitDefender) {
''' + defender_cap + r'''
        defender.setDamage(defender.getDamage() + entry, 18);
    } else {
''' + attacker_cap + r'''
        attacker.setDamage(attacker.getDamage() - entry, 18);
    }
    if (iAttackerDamage != attacker.getDamage() || iDefenderDamage != defender.getDamage()) {
        std::fprintf(stderr, "Replay mismatch: attacker=%d/%d defender=%d/%d\n",
            iAttackerDamage, attacker.getDamage(), iDefenderDamage, defender.getDamage());
        return 1;
    }
    return 0;
}
int main(int argc, char** argv) {
    if (argc == 4)
        return checkReplay(std::atoi(argv[1]), std::atoi(argv[2]), std::atoi(argv[3]) != 0);
    if (argc != 3) return 2;
    int const modifier = std::atoi(argv[1]);
    CvUnit attacker(70, 0), defender(modifier, std::atoi(argv[2]));
    attacker.surrender(&defender);
    bool const pass = (defender.getDamage() == 100 + modifier &&
        defender.currHitPoints() == 0 && defender.isDead() &&
        defender.killCount == 1 && defender.delayed && defender.killer == 18);
    if (!pass)
        std::fprintf(stderr, "Surrender outcome: damage=%d HP=%d kills=%d killer=%d\n",
            defender.getDamage(), defender.currHitPoints(), defender.killCount,
            defender.killer);
    return pass ? 0 : 1;
}
'''


def compile_case(root, work, name, cxx):
    cpp = work / (name + ".cpp")
    executable = work / name
    cpp.write_text(fixture(root), encoding="utf-8")
    subprocess.run([cxx, "-std=c++03", "-pedantic-errors", "-Wall", "-Wextra",
                    "-Werror", "-fno-exceptions", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", str(cpp), "-o", str(executable)],
                   check=True)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL")
    parser.add_argument("--negative-control", type=Path,
                        help="CvGameCoreDLL directory for the original code")
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        revised = compile_case(args.source, work, "revised", args.cxx)
        for modifier in (-60, 0, 20, 67):
            for damage in (0, 100 + modifier - 1):
                subprocess.run([str(revised), str(modifier), str(damage)], check=True)
        print("PASS: 8 actual surrender/setDamage C++03/UBSan cases")
        for modifier in (-30, 0, 20):
            for damage in (10, 31):
                for hit_defender in (False, True):
                    entry = damage if hit_defender else -damage
                    subprocess.run([str(revised), str(modifier), str(entry),
                                    str(int(hit_defender))], check=True)
        print("PASS: 12 animation replay cap cases match actual setDamage")
        if args.negative_control:
            original = compile_case(args.negative_control, work, "original", args.cxx)
            subprocess.run([str(original), "0", "0"], check=True)
            failed = subprocess.run([str(original), "20", "0"], capture_output=True,
                                    text=True)
            if failed.returncode != 1 or failed.stderr.strip() != (
                    "Surrender outcome: damage=100 HP=20 kills=0 killer=-1"):
                raise AssertionError("Unexpected original result: " + failed.stderr)
            print("PASS: original baseline control passed; boosted defender survived original call")
            for entry, side, mismatch in (
                    ("31", "1", "Replay mismatch: attacker=95/95 defender=100/120"),
                    ("-31", "0", "Replay mismatch: attacker=100/120 defender=95/95")):
                subprocess.run([str(original), "0", entry, side], check=True)
                failed = subprocess.run([str(original), "20", entry, side],
                                        capture_output=True, text=True)
                if failed.returncode != 1 or failed.stderr.strip() != mismatch:
                    raise AssertionError("Unexpected original result: " + failed.stderr)
            print("PASS: both original replay caps fail separately above baseline HP")


if __name__ == "__main__":
    main()
