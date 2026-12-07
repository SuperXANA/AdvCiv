#!/usr/bin/env python3
"""Exercise the actual Portal Mist gold payout across the RNG boundary."""

# <XANA 12-07-2026: ChatGPT handle the full Portal Mist gold range>
import argparse
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstring>

struct CvRandom {
    static int getRange() { return USHRT_MAX; }
};
struct CvPortalWorldInfo {
    enum Field { FindGoldMin, FindGoldMax };
    short minGold, maxGold;
    int get(Field field) const { return field == FindGoldMin ? minGold : maxGold; }
};
struct Portal { int iFluctuation; };
struct Player {
    int gold;
    void changeGold(int amount) { gold += amount; }
};

int rolls[2], bounds[2], calls;
int draw(int count) {
    assert(calls < 2);
    int const roll = rolls[calls];
    bounds[calls++] = count;
    // Match the production narrowing that makes 65,536 become zero.
    unsigned short const actualBound = static_cast<unsigned short>(count);
    return actualBound == 0 ? 0 : roll;
}
#define SyncRandNum(count) draw(count)

void payGold(CvPortalWorldInfo const& kWorld, Portal const& kPortal, Player& kOwner) {
'''

DRIVER = r'''
}

bool check(short minGold, short maxGold, int fluctuation, int firstRoll,
        int secondRoll, int firstBound, int secondBound, int expectedGold) {
    CvPortalWorldInfo const world = { minGold, maxGold };
    Portal const portal = { fluctuation };
    Player owner = { 0 };
    rolls[0] = firstRoll;
    rolls[1] = secondRoll;
    bounds[0] = bounds[1] = calls = 0;
    payGold(world, portal, owner);
    if (owner.gold == expectedGold && bounds[0] == firstBound &&
            bounds[1] == secondBound && calls == (secondBound == 0 ? 1 : 2)) {
        return true;
    }
    std::fprintf(stderr, "Gold [%d, %d]: payout %d (expected %d), RNG %d then %d\n",
            minGold, maxGold, owner.gold, expectedGold, bounds[0], bounds[1]);
    return false;
}

int main(int argc, char** argv) {
    if (argc != 2)
        return 2;
    if (std::strcmp(argv[1], "ordinary") == 0) {
        return check(30, 90, 50, 60, 0, 61, 0, 135) &&
                check(10, 50, -50, 0, 0, 41, 0, 5) &&
                check(0, 0, 0, 0, 0, 1, 0, 0) &&
                check(5, 5, 0, 0, 0, 1, 0, 5) &&
                check(SHRT_MIN + 1, SHRT_MAX, 0, USHRT_MAX - 1, 0,
                        USHRT_MAX, 0, SHRT_MAX) &&
                check(SHRT_MIN, SHRT_MAX - 1, 0, USHRT_MAX - 1, 0,
                        USHRT_MAX, 0, SHRT_MAX - 1) ? 0 : 1;
    }
    if (std::strcmp(argv[1], "full") != 0)
        return 2;
    int const halfSize = SHRT_MAX + 1;
    for (int half = 0; half < 2; ++half) {
        for (int offset = 0; offset < halfSize; ++offset) {
            int const expected = half == 0 ? 0 : offset;
            if (!check(SHRT_MIN, SHRT_MAX, 0, half, offset, 2, halfSize, expected))
                return 1;
        }
    }
    return 0;
}
'''


def compile_payout(source, directory, name, compiler):
    code = source.read_text(encoding='latin-1')
    entry = code.index('void PortalNetwork::unitEntered(')
    begin = code.index('\tint const iGoldMin =', entry)
    end = code.index('\tannounce(', begin)
    cpp = directory / (name + '.cpp')
    executable = directory / name
    cpp.write_text(PRELUDE + code[begin:end] + DRIVER)
    subprocess.run([compiler, '-std=c++03', '-pedantic-errors', '-Wall', '-Wextra',
                    '-Werror', '-fno-exceptions', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', str(cpp), '-o', str(executable)],
                   check=True)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2]
                        / 'CvGameCoreDLL/PortalNetwork.cpp')
    parser.add_argument('--negative-control', type=Path)
    parser.add_argument('--compiler', default='g++')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='portal-gold-rng-') as temp:
        directory = Path(temp)
        fixed = compile_payout(args.source, directory, 'fixed', args.compiler)
        subprocess.run([str(fixed), 'ordinary'], check=True)
        subprocess.run([str(fixed), 'full'], check=True)
        print('PASS: six existing-width cases and all 65,536 full-range selections')
        if args.negative_control:
            original = compile_payout(args.negative_control, directory, 'original', args.compiler)
            subprocess.run([str(original), 'ordinary'], check=True)
            result = subprocess.run([str(original), 'full'], capture_output=True, text=True)
            if result.returncode != 1 or 'RNG 65536 then 0' not in result.stderr:
                raise AssertionError('Original source did not reproduce the oversized RNG bound')
            print('PASS: original source passed existing widths and passed 65,536 to the RNG')


if __name__ == '__main__':
    main()
# </XANA 12-07-2026: ChatGPT handle the full Portal Mist gold range>
