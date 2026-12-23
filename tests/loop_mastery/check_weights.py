#!/usr/bin/env python3
"""Explore AdvCiv's five personality-weighted strategies. No database access.

    python3 check_weights.py
    python3 check_weights.py --source /path/to/CvGameCoreDLL/CvPlayerAI.cpp

The second form compiles the supplied AI_updateVictoryWeights body in a
temporary directory using a C++03 host compiler with stand-in Civ objects.
Only use trusted sources. This tests redistribution, not AI_isVictoryValid,
the stage calculators, the Windows DLL, or actual gameplay.
"""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import tempfile

STRATEGIES = ("Culture", "Space", "Conquest", "Domination", "Diplomacy")
HERE = Path(__file__).resolve().parent


def redistribute(raw, mask):
    base = tuple(max(0, w) for w in raw)
    valid = sum(w for i, w in enumerate(base) if mask & (1 << i))
    dead = sum(base) - valid
    return tuple(-1 if not mask & (1 << i) else
                 w + (dead * w // valid if valid and dead else 0)
                 for i, w in enumerate(base))


def mastery_bonus(cached, n, d, eligible, earned, active=True, awarded=False):
    """Illustrative opt-in policy. n,d are frozen totals, not enabled counts.

    The masks identify eligible and earned strategies in the five test slots.
    The series may also require victories without an AI strategy. The caller
    supplies n,d from the complete, validated, canonicalized series set.
    """
    if not active or awarded or n <= 1 or n > 46341 or d <= 0 or d >= n:
        return cached
    bonus = (24 * d) // ((n - 1) * (n - d))
    missing = eligible & ~earned
    return tuple(w + min(bonus, 32767 - w)
                 if w >= 0 and missing & (1 << i) else w
                 for i, w in enumerate(cached))


STUBS = r'''
#include <algorithm>
#include <iostream>
#include <limits>
#include <stdexcept>
typedef int VictoryTypes;
const int NO_LEADER = -1;
#define FOR_EACH_ENUM(Kind) for (int eLoopVictory=0; eLoopVictory<5; ++eLoopVictory)
template<class T> T safeIntCast(int x) {
    if (x < std::numeric_limits<T>::min() || x > std::numeric_limits<T>::max())
        throw std::out_of_range("cast");
    return static_cast<T>(x);
}
template<class Key, class T> struct EagerEnumMap {
    T values[5];
    T get(Key k) const { return values[k]; }
    void set(Key k, T v) { values[k] = v; }
};
struct CvPlayerAI {
    int mask, raw[5];
    EagerEnumMap<VictoryTypes,short> m_aiVictoryWeights;
    int getPersonalityType() const { return 1; }
    bool AI_isVictoryValid(VictoryTypes v, int& weight) const {
        weight = raw[v];
        return (mask & (1 << v)) != 0;
    }
    void AI_updateVictoryWeights();
};
int main() {
    CvPlayerAI p;
    while (std::cin >> p.mask) {
        for (int i=0; i<5; ++i) if (!(std::cin >> p.raw[i])) return 2;
        p.AI_updateVictoryWeights();
        for (int i=0; i<5; ++i) std::cout << p.m_aiVictoryWeights.get(i) << ' ';
        std::cout << '\n';
    }
    return 0;
}
'''


def compare_cpp(source, compiler, cases):
    code = source.read_bytes().decode("latin1").replace("\r\n", "\n")
    start = code.index("void CvPlayerAI::AI_updateVictoryWeights()")
    end = code.index("\n}", start) + 2
    with tempfile.TemporaryDirectory() as tmp:
        cpp = Path(tmp) / "test.cpp"
        exe = Path(tmp) / "test"
        cpp.write_text(STUBS + code[start:end] + "\n", encoding="latin1")
        subprocess.run([compiler, "-std=c++03", "-pedantic-errors", "-Wall", "-Wextra",
                        str(cpp), "-o", str(exe)], check=True)
        data = "".join(" ".join(map(str, (mask,) + w)) + "\n"
                       for _, w, mask in cases)
        run = subprocess.run([str(exe)], input=data, stdout=subprocess.PIPE,
                             universal_newlines=True, check=True)
    rows = run.stdout.splitlines()
    if len(rows) != len(cases):
        raise ValueError("Unexpected number of C++ results")
    for (key, w, mask), row in zip(cases, rows):
        if tuple(map(int, row.split())) != redistribute(w, mask):
            raise ValueError("C++ mismatch for %s, mask %d" % (key, mask))
    print("C++03 production function matches the model in %d cases." % len(cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = HERE.parent.parent / "CvGameCoreDLL" / "CvPlayerAI.cpp"
    parser.add_argument("--source", type=Path, nargs="?", const=default,
                        help="compile the supplied source, or infer repo path")
    parser.add_argument("--compiler", default=os.environ.get("CXX", "c++"))
    args = parser.parse_args()
    with (HERE / "mlpciv_weights.csv").open(encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    by_leader = {r["Leader"]: tuple(int(r[s]) for s in STRATEGIES) for r in rows}
    if len(rows) != 144 or len(by_leader) != len(rows):
        raise ValueError("Expected the supplied 144 unique leader rows")
    cases = [(key, w, mask) for key, w in by_leader.items() for mask in range(32)]
    zeros = [sum(w[i] == 0 for w in by_leader.values()) for i in range(5)]
    print("Leaders with a zero by strategy:", dict(zip(STRATEGIES, zeros)))
    print("Leaders with any zero:", sum(0 in w for w in by_leader.values()))
    stranded = 0
    for key, w, mask in cases:
        result = redistribute(w, mask)
        if any((r < 0) == bool(mask & (1 << i)) or (w[i] == 0 and r > 0)
               for i, r in enumerate(result)):
            raise ValueError("Validity or zero invariant failed for " + key)
        if mask and max(result) == 0:
            stranded += 1
    print("%d masks tested. %d nonempty masks with no positive strategy." %
          (len(cases), stranded))
    aq = by_leader["LEADER_AQASHA"]
    space, conquest, all_five = 2, 4, 31
    both = redistribute(aq, space | conquest)
    alone = redistribute(aq, space)
    off = redistribute(aq, conquest)
    checks = [
        (aq, (65, 0, 15, 50, 10)),
        (both, (-1, 0, 140, -1, -1)),
        (alone, (-1, 0, -1, -1, -1)),
        (off, (-1, -1, 140, -1, -1)),
        (redistribute(aq, 31), aq),
        (redistribute(aq, 0), (-1,) * 5),
        # Only Space missing. No amplification by redistributed dead weight.
        (mastery_bonus(alone, 5, 4, all_five, 29), (-1, 24, -1, -1, -1)),
        (mastery_bonus(both, 5, 4, all_five, 29), (-1, 24, 140, -1, -1)),
        (mastery_bonus(off, 5, 4, all_five, 29), off),  # disabled Space
        (mastery_bonus(both, 2, 1, space | conquest, conquest),
         (-1, 24, 140, -1, -1)),
        (mastery_bonus(both, 2, 1, space | conquest, space),
         (-1, 0, 164, -1, -1)),  # earned Space, unearned Conquest
        (mastery_bonus(both, 4, 1, all_five ^ space, conquest), both),
        (mastery_bonus(both, 5, 4, all_five, 29, awarded=True), both),
        (mastery_bonus(both, 5, 4, all_five, 29, active=False), both),
        (mastery_bonus((32766, 0), 4, 2, 3, 0), (32767, 8)),
        (mastery_bonus(alone, 46341, 46340, all_five, 29), (-1, 24, -1, -1, -1)),
        (mastery_bonus(alone, 46342, 46341, all_five, 29), alone),
        (mastery_bonus(aq, 5, 2, all_five, 5), (65, 4, 15, 54, 14)),
    ]
    for n, d in [(0, 0), (1, 0), (1, 1), (5, -1), (5, 0), (5, 5), (5, 6)]:
        checks.append((mastery_bonus(both, n, d, all_five, 0), both))
    for d, bonus in enumerate((0, 1, 4, 9, 24)):
        earned = (0, 1, 5, 13, 29)[d]
        checks.append((mastery_bonus(alone, 5, d, all_five, earned)[1], bonus))
    for actual, expected in checks:
        if actual != expected:
            raise ValueError((actual, expected))
    print("Aqasha, only Conquest and Space:", both)
    print("Aqasha, only Space:", alone)
    print("%d examples passed, including opt-in bonus safeguards." % len(checks))
    if args.source:
        compare_cpp(args.source, args.compiler, cases)


if __name__ == "__main__":
    main()
