#!/usr/bin/env python3
"""Exercise Portal Mist's actual two weighted choices with engine stand-ins."""

import argparse
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <algorithm>
#include <climits>
#include <cstdio>
#include <cstring>
#include <vector>

enum PlayerTypes { NO_PLAYER = -1, FIRST_PLAYER, SECOND_PLAYER, BARBARIAN_PLAYER };
enum PortalWorldTypes { NO_PORTALWORLD = -1, FIRST_WORLD, SECOND_WORLD, THIRD_WORLD,
    FIXTURE_WORLD_LIMIT = INT_MAX };
enum UnitTypes { NO_UNIT = -1, FIRST_UNIT, SECOND_UNIT, THIRD_UNIT,
    FIRST_RAIDER, SECOND_RAIDER, THIRD_RAIDER };
enum TechTypes { NO_TECH = -1, FIRST_TECH, SECOND_TECH };
enum DomainTypes { DOMAIN_LAND, DOMAIN_SEA };

struct CvRandom { static int getRange() { return USHRT_MAX; } };
struct CvPlot {
    PlayerTypes owner;
    CvPlot() : owner(FIRST_PLAYER) {}
    bool isOwned() const { return owner != NO_PLAYER; }
    PlayerTypes getOwner() const { return owner; }
};
struct CvMap {
    CvPlot plot;
    CvPlot const& getPlot(int, int) const { return plot; }
};
struct CvUnitInfo {
    int extra;
    DomainTypes domain;
    CvUnitInfo() : extra(0), domain(DOMAIN_LAND) {}
    TechTypes getPrereqAndTech() const { return NO_TECH; }
    int getNumPrereqAndTechs() const { return extra; }
    TechTypes getPrereqAndTechs(int) const { return FIRST_TECH; }
    DomainTypes getDomainType() const { return domain; }
};
struct CvPortalWorldInfo {
    enum IntElementTypes { FluctuationMin, FluctuationMax };
    int cityCount;
    int recruit[3], raider[3];
    CvPortalWorldInfo() : cityCount(0) {
        std::memset(recruit, 0, sizeof recruit);
        std::memset(raider, 0, sizeof raider);
    }
    int getNumRemoteCities() const { return cityCount; }
    int get(IntElementTypes e) const { return e == FluctuationMin ? 4 : 10; }
    bool isAnyRecruit() const { return true; }
    bool isAnyRaider() const { return true; }
    int getRecruitWeight(int i) const { return recruit[i]; }
    int getRaiderWeight(int i) const { return raider[i]; }
};
struct CvPortalLeaderInfo {
    std::vector<int> weights;
    int getWorldWeight(PortalWorldTypes e) const { return weights.at(e); }
};
struct CvCivilization {
    int offset;
    CvCivilization() : offset(0) {}
    UnitTypes getUnit(int i) const { return UnitTypes(offset + i); }
};
struct CvPlayer {
    CvCivilization civ;
    bool isMajorCiv() const { return true; }
    CvCivilization const& getCivilization() const { return civ; }
};
struct CvTeam { bool isHasTech(TechTypes e) const { return e == NO_TECH; } };
struct Globals {
    CvMap map;
    CvPortalWorldInfo worlds[3];
    CvUnitInfo units[6];
    int worldCount;
    Globals() : worldCount(3) {}
    CvMap const& getMap() const { return map; }
    int getNumPortalWorldInfos() const { return worldCount; }
    CvPortalWorldInfo const& getInfo(PortalWorldTypes e) const { return worlds[e]; }
    CvUnitInfo const& getInfo(UnitTypes e) const { return units[e]; }
} GC;

CvPlayer players[3];
CvTeam teams[3];
int rngBounds[3], rngRolls[3], rngCalls, assertions;
int draw(int n) {
    if (rngCalls >= 3 || n <= 0 || n > CvRandom::getRange() ||
            rngRolls[rngCalls] < 0 || rngRolls[rngCalls] >= n) {
        std::fprintf(stderr, "invalid RNG bound %d or unexpected draw %d\n", n, rngCalls);
        return 0;
    }
    rngBounds[rngCalls] = n;
    return rngRolls[rngCalls++];
}
int range(int i, int lo, int hi) { return std::max(lo, std::min(i, hi)); }
#define GET_PLAYER(e) players[e]
#define GET_TEAM(e) teams[e]
#define SyncRandNum(n) draw(n)
#define FAssertMsg(condition, message) do { if (!(condition)) ++assertions; } while (false)
#define FErrorMsg(message) (++assertions)
#define FIXTURE_ENUM_UnitClass int eLoopUnitClass = 0; eLoopUnitClass < 3; ++eLoopUnitClass
#define FIXTURE_ENUM_PortalWorld PortalWorldTypes eLoopPortalWorld = FIRST_WORLD; \
    eLoopPortalWorld < GC.getNumPortalWorldInfos(); \
    eLoopPortalWorld = PortalWorldTypes(eLoopPortalWorld + 1)
#define FOR_EACH_ENUM(kind) for (FIXTURE_ENUM_##kind)

struct PortalNetwork {
    struct Portal {
        PortalWorldTypes eWorld;
        int iRemoteCity, iFluctuation, iX, iY, iFindCooldown, iTurnCreated, eStatus;
        PlayerTypes eUser;
        int iCity;
        Portal() : eWorld(THIRD_WORLD), iRemoteCity(61), iFluctuation(99),
            iX(8), iY(12), iFindCooldown(27), iTurnCreated(45), eStatus(3),
            eUser(SECOND_PLAYER), iCity(21) {}
    };
    PortalNetwork() : useLeader(true) {}
    CvPortalLeaderInfo leader;
    bool useLeader;
    CvPortalLeaderInfo const* getLeaderInfo(PlayerTypes e) const {
        return useLeader && e == FIRST_PLAYER ? &leader : NULL;
    }
    PlayerTypes closestMajorCiv(CvPlot const&) const { return FIRST_PLAYER; }
    UnitTypes chooseUnit(Portal const&, PlayerTypes, bool) const;
    void calibrate(Portal&, PlayerTypes);
};
'''

DRIVER = r'''
bool same(char const* a, char const* b) { return std::strcmp(a, b) == 0; }

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    PortalNetwork network;
    PortalNetwork::Portal portal;
    int const maxRng = CvRandom::getRange();
    char const* const scenario = argv[2];
    int expectedAsserts = 0;
    int expectedCalls = 0, expectedBound = 0, expectedBound2 = 0;
    int actual, expected;
    if (same(argv[1], "world")) {
        PortalWorldTypes world = NO_PORTALWORLD;
        int city = -1, fluctuation = 0;
        network.leader.weights.assign(3, 0);
        if (same(scenario, "weighted")) {
            network.leader.weights[0] = maxRng / 2 + 1;
            network.leader.weights[1] = maxRng / 2;
            rngRolls[0] = maxRng - 1;
            GC.worlds[SECOND_WORLD].cityCount = 3;
            rngRolls[1] = 2;
            world = SECOND_WORLD; city = 2; fluctuation = 4;
            expectedCalls = 2; expectedBound = maxRng; expectedBound2 = 3;
        } else if (same(scenario, "uniform")) {
            network.leader.weights[0] = -18;
            rngRolls[0] = 2;
            world = THIRD_WORLD; fluctuation = 4;
            expectedCalls = 1; expectedBound = 3;
        } else if (same(scenario, "highsum")) {
            network.leader.weights[0] = maxRng / 2 + 1;
            network.leader.weights[1] = maxRng / 2 + 1;
            expectedAsserts = 1;
        } else if (same(scenario, "highone")) {
            network.leader.weights[0] = maxRng + 1;
            expectedAsserts = 1;
        } else if (same(scenario, "overflow")) {
            network.leader.weights[0] = INT_MAX;
            network.leader.weights[1] = 1;
            expectedAsserts = 1;
        } else if (same(scenario, "uniform_high")) {
            network.useLeader = false;
            GC.worldCount = maxRng + 1;
            expectedAsserts = 1;
        } else if (same(scenario, "no_worlds")) {
            GC.worldCount = 0;
        } else return 2;
        network.calibrate(portal, NO_PLAYER);
        if (portal.iRemoteCity != city || portal.iFluctuation != fluctuation ||
                portal.iX != 8 || portal.iY != 12 || portal.iFindCooldown != 27 ||
                portal.iTurnCreated != 45 || portal.eStatus != 3 ||
                portal.eUser != SECOND_PLAYER || portal.iCity != 21) {
            std::fprintf(stderr, "portal calibration state differed for %s\n", scenario);
            return 1;
        }
        actual = portal.eWorld;
        expected = world;
    } else if (same(argv[1], "recruit") || same(argv[1], "raider")) {
        bool const bRaider = same(argv[1], "raider");
        int const unit = bRaider ? FIRST_RAIDER : FIRST_UNIT;
        players[BARBARIAN_PLAYER].civ.offset = FIRST_RAIDER;
        CvPortalWorldInfo& info = GC.worlds[portal.eWorld];
        int* weights = bRaider ? info.raider : info.recruit;
        expected = NO_UNIT;
        if (same(scenario, "boundary_first") || same(scenario, "boundary_second")) {
            bool const last = same(scenario, "boundary_second");
            weights[0] = maxRng / 2 + 1;
            weights[1] = maxRng / 2;
            rngRolls[0] = maxRng / 2 + (last ? 1 : 0);
            expected = unit + (last ? 1 : 0);
            expectedCalls = 1; expectedBound = maxRng;
        } else if (same(scenario, "highsum")) {
            weights[0] = maxRng / 2 + 1;
            weights[1] = maxRng / 2 + 1;
            expectedAsserts = 1;
        } else if (same(scenario, "highone")) {
            weights[0] = maxRng + 1;
            expectedAsserts = 1;
        } else if (same(scenario, "overflow")) {
            weights[0] = INT_MAX;
            weights[1] = 1;
            expectedAsserts = 1;
        } else if (same(scenario, "ineligible_big")) {
            weights[0] = INT_MAX;
            weights[1] = 3;
            GC.units[unit].extra = 1;
            expected = unit + 1;
            expectedCalls = 1; expectedBound = 3;
        } else if (!same(scenario, "empty")) return 2;
        actual = network.chooseUnit(portal, FIRST_PLAYER, bRaider);
    } else return 2;
    if (actual != expected || assertions != expectedAsserts ||
            rngCalls != expectedCalls || rngBounds[0] != expectedBound ||
            rngBounds[1] != expectedBound2) {
        std::fprintf(stderr, "%s/%s result %d, asserts %d, RNG %d: %d %d\n",
            argv[1], scenario, actual, assertions, rngCalls, rngBounds[0], rngBounds[1]);
        return 1;
    }
    return 0;
}
'''


def extract(source, signature):
    start = source.index(signature)
    begin = source.index('{', start)
    depth = 0
    for end in range(begin, len(source)):
        if source[end] == '{':
            depth += 1
        elif source[end] == '}':
            depth -= 1
            if depth == 0:
                return source[start:end + 1]
    raise ValueError('Incomplete production function: ' + signature)


def compile_source(path, root, name, compiler):
    source = path.read_text(encoding='latin-1')
    cpp, exe = root / (name + '.cpp'), root / name
    functions = (extract(source, signature) for signature in (
        'void PortalNetwork::calibrate(', 'UnitTypes PortalNetwork::chooseUnit('))
    cpp.write_text(PRELUDE + '\n'.join(functions) + DRIVER)
    subprocess.run([compiler, '-std=c++03', '-pedantic-errors', '-Wall',
                    '-Wextra', '-Werror', '-fno-exceptions', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', str(cpp), '-o', str(exe)], check=True)
    return exe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2]
                        / 'CvGameCoreDLL/PortalNetwork.cpp')
    parser.add_argument('--negative-control', type=Path)
    parser.add_argument('--compiler', default='g++')
    args = parser.parse_args()
    invalid = ('highsum', 'highone', 'overflow')
    cases = {
        'world': ('weighted', 'uniform', 'no_worlds', 'uniform_high') + invalid,
        'recruit': ('boundary_first', 'boundary_second', 'ineligible_big', 'empty') + invalid,
        'raider': ('boundary_first', 'boundary_second', 'ineligible_big', 'empty') + invalid,
    }
    with tempfile.TemporaryDirectory(prefix='portal-weighted-rng-') as temp:
        root = Path(temp)
        fixed = compile_source(args.source, root, 'fixed', args.compiler)
        for kind, values in cases.items():
            for case in values:
                subprocess.run([str(fixed), kind, case], check=True)
        print('PASS: %d actual weighted choice C++03/UBSan cases' % sum(map(len, cases.values())))
        if args.negative_control:
            original = compile_source(args.negative_control, root, 'original', args.compiler)
            count = 0
            for kind, values in cases.items():
                for case in values:
                    result = subprocess.run([str(original), kind, case], capture_output=True, text=True)
                    expect_fail = case in invalid or case == 'uniform_high'
                    if (result.returncode != 0) != expect_fail:
                        raise AssertionError((kind, case, result.returncode, result.stderr))
                    if expect_fail:
                        count += 1
            print('PASS: %d independent original overflow/range controls rejected; valid controls unchanged' % count)


if __name__ == '__main__':
    main()
