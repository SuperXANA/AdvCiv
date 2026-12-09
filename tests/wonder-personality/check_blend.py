#!/usr/bin/env python3
"""Compile the production UWAI wonder blend with a minimal leader registry."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

from check import DLL, FIELDS, body_at


def fixture():
    source = (DLL / "UWAI.cpp").read_text(encoding="latin1")
    leader = (DLL / "CvInfo_Civilization.h").read_text(encoding="latin1")
    util = (DLL / "ArithmeticUtils.h").read_text(encoding="latin1")
    blend = body_at(source, "void UWAI::applyWonderPersonalityWeight(")
    for field in FIELDS[1:]:
        assert blend.count("&CvLeaderHeadInfo::" + field + ",") == 1
    main_blend = body_at(source, "void UWAI::applyPersonalityWeight()")
    assert main_blend.index("if (iWeight == 100)") < main_blend.index("applyWonderPersonalityWeight(iWeight);")
    median = body_at(util, "template<typename T>\n\tT median(")
    rng = body_at(util, "inline int range(")
    getter = body_at(leader, "int getWonderPersonalityValue(")
    legacy = body_at(leader, "int getWonderConstructRand(")
    return r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <stdint.h>
#include <cstring>
#include <iostream>
#include <vector>
typedef int64_t __int64;
#define MAX_UNSIGNED_SHORT USHRT_MAX
#define FAssert(condition) assert(condition)
#define ARRAYSIZE(array) static_cast<int>(sizeof(array) / sizeof((array)[0]))
#define FOR_EACH_ENUM(type) for (int eLoop##type = 0; eLoop##type < 5; ++eLoop##type)
#define FOR_EACH_ENUM2(type, index) for (int index = 0; index < 5; ++index)

// Exact half-integer representation is sufficient for arithmetic inside the
// extracted median and wonder blend. This does not exercise the Windows SDK.
class scaled
{
public:
    scaled(int value) : twice(value * 2) {}
    bool operator<(const scaled& other) const { return twice < other.twice; }
    scaled operator+(const scaled& other) const { return fromTwice(twice + other.twice); }
    scaled operator/(int value) const { return fromTwice(twice / value); }
    scaled operator*(int value) const { return fromTwice(twice * value); }
    int round() const { return (twice + 1) / 2; }
private:
    static scaled fromTwice(int value) { scaled result(0); result.twice = value; return result; }
    int twice;
};

namespace stats {
''' + median + r'''
}

''' + rng + r'''

struct CvLeaderHeadInfo
{
    const char* getType() const { return m_type; }
''' + "\n".join("    int " + field + ";" for field in FIELDS) + r'''
    const char* m_type;
''' + legacy + "\n" + getter + r'''
};
struct Globals
{
    CvLeaderHeadInfo& getInfo(int index) { return leaders[index]; }
    CvLeaderHeadInfo leaders[5];
};
Globals GC;
struct UWAI { void applyWonderPersonalityWeight(int); };

''' + blend + r'''

int CvLeaderHeadInfo::* const controls[] = {
''' + ",\n".join("    &CvLeaderHeadInfo::" + field for field in FIELDS[1:]) + r'''
};
void reset()
{
    const int original[] = {10, 20, 41, 60, 70};
    for (int i = 0; i < 5; ++i)
    {
        CvLeaderHeadInfo& leader = GC.leaders[i];
        leader.m_type = (i == 4 ? "LEADER_BARBARIAN" : "LEADER_TEST");
        leader.m_iWonderConstructRand = original[i];
        for (int field = 0; field < ARRAYSIZE(controls); ++field)
            leader.*controls[field] = (i == 4 ? 64 : -1);
    }
}

void check(int field, int a, int b, int c, int d)
{
    const int expected[] = {a, b, c, d, 64};
    for (int i = 0; i < 5; ++i)
        assert(GC.leaders[i].*controls[field] == expected[i]);
}

int main()
{
    UWAI rules;
    reset();
    rules.applyWonderPersonalityWeight(0);
    for (int field = 0; field < ARRAYSIZE(controls); ++field)
        check(field, -1, -1, -1, -1); // A barbarian override must not activate a field.

    reset();
    GC.leaders[0].*controls[0] = 0;
    rules.applyWonderPersonalityWeight(50);
    check(0, 15, 25, 36, 45); // Median of 0, 20, 41 and 60 is exactly 30.5.
    for (int field = 1; field < ARRAYSIZE(controls); ++field)
        check(field, -1, -1, -1, -1);

    reset();
    for (int field = 0; field < ARRAYSIZE(controls); ++field)
        GC.leaders[0].*controls[field] = 0;
    rules.applyWonderPersonalityWeight(0);
    for (int field = 0; field < ARRAYSIZE(controls); ++field)
        check(field, 31, 31, 31, 31); // 0 is a configured value, not absence.

    const int weights[] = {INT_MAX, INT_MIN};
    for (int w = 0; w < ARRAYSIZE(weights); ++w)
    {
        reset();
        for (int i = 0; i < 4; ++i)
            for (int field = 0; field < ARRAYSIZE(controls); ++field)
                GC.leaders[i].*controls[field] = (i < 2 ? 0 : MAX_UNSIGNED_SHORT);
        rules.applyWonderPersonalityWeight(weights[w]);
        for (int field = 0; field < ARRAYSIZE(controls); ++field)
        {
            const int low = (w == 0 ? 0 : MAX_UNSIGNED_SHORT);
            const int high = (w == 0 ? MAX_UNSIGNED_SHORT : 0);
            check(field, low, low, high, high);
        }
    }
    std::cout << "PASS: production UWAI wonder blend for all five controls, stock inheritance, "
              << "explicit zero, exact half medians, Barbarian exclusion, and bounded extrapolation\n";
}
'''


def main():
    code = fixture()
    if sys.argv[1:] in ([], ["--source-only"]):
        print("PASS: extracted UWAI blend for five current fields before the legacy blend")
        return
    if sys.argv[1:] != ["--compile-fixture"]:
        raise SystemExit("Use --source-only or --compile-fixture")
    with tempfile.TemporaryDirectory(prefix="adv-civ-wonder-blend-") as temp:
        source = Path(temp) / "wonder-blend.cpp"
        executable = Path(temp) / "wonder-blend"
        source.write_text(code)
        subprocess.run([
            os.environ.get("CXX", "g++"), "-std=c++03", "-pedantic-errors",
            "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
            "-fno-sanitize-recover=undefined", str(source), "-o", str(executable),
        ], check=True)
        subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    main()
