#!/usr/bin/env python3
"""Compile the actual portal chooser against small engine stand-ins.

This host regression is not MSVC or full DLL validation.  An optional original
source proves that each missing-secondary control detects the old behavior.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <climits>
#include <vector>
enum UnitTypes { NO_UNIT = -1, UNIT_0, UNIT_1, UNIT_2, UNIT_3,
    BARB_0, BARB_1, BARB_2, BARB_3 };
enum PortalWorldTypes { NO_PORTALWORLD = -1, WORLD_0 };
enum PlayerTypes { PLAYER_0, PLAYER_1, BARBARIAN_PLAYER };
enum TechTypes { NO_TECH = -1, TECH_0, TECH_1, TECH_2, TECH_3 };
enum DomainTypes { DOMAIN_LAND, DOMAIN_SEA };
struct CvUnitInfo {
    TechTypes primary;
    std::vector<TechTypes> extra;
    DomainTypes domain;
    CvUnitInfo() : primary(NO_TECH), domain(DOMAIN_LAND) {}
    TechTypes getPrereqAndTech() const { return primary; }
    int getNumPrereqAndTechs() const { return (int)extra.size(); }
    TechTypes getPrereqAndTechs(int i) const { return extra.at(i); }
    DomainTypes getDomainType() const { return domain; }
};
struct CvPortalWorldInfo {
    int recruit[4], raider[4];
    CvPortalWorldInfo() { std::memset(recruit, 0, sizeof(recruit));
        std::memset(raider, 0, sizeof(raider)); }
    bool isAnyRecruit() const { return true; }
    bool isAnyRaider() const { return true; }
    int getRecruitWeight(int i) const { return recruit[i]; }
    int getRaiderWeight(int i) const { return raider[i]; }
};
struct CvCivilization {
    int offset;
    CvCivilization() : offset(0) {}
    UnitTypes getUnit(int i) const { return (UnitTypes)(offset + i); }
};
struct CvPlayer {
    CvCivilization civ;
    CvCivilization const& getCivilization() const { return civ; }
};
struct CvTeam {
    bool known[4];
    CvTeam() { std::memset(known, 0, sizeof(known)); }
    bool isHasTech(TechTypes e) const { return e == NO_TECH || known[e]; }
};
struct Globals {
    CvPortalWorldInfo world;
    CvUnitInfo units[8];
    CvPortalWorldInfo const& getInfo(PortalWorldTypes) const { return world; }
    CvUnitInfo const& getInfo(UnitTypes e) const { return units[e]; }
} GC;
CvPlayer players[3];
CvTeam teams[3];
struct CvRandom { static int getRange() { return USHRT_MAX; } };
int rngCalls, rngBound, wantedRoll;
int draw(int n) { ++rngCalls; rngBound = n;
    if (n <= 0 || wantedRoll < 0 || wantedRoll >= n) std::abort();
    return wantedRoll; }
#define GET_PLAYER(e) players[e]
#define GET_TEAM(e) teams[e]
#define SyncRandNum(n) draw(n)
#define FOR_EACH_ENUM(kind) for (int eLoopUnitClass = 0; eLoopUnitClass < 4; ++eLoopUnitClass)
#define FAssertMsg(condition, message) do { if (!(condition)) std::abort(); } while (false)
struct PortalNetwork {
    struct Portal { PortalWorldTypes eWorld; Portal() : eWorld(WORLD_0) {} };
    UnitTypes chooseUnit(Portal const&, PlayerTypes, bool) const;
};
'''

DRIVER = r'''
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    bool const raid = std::strncmp(argv[1], "raider_", 7) == 0;
    char const* name = argv[1] + (raid ? 7 : 8);
    players[BARBARIAN_PLAYER].civ.offset = 4;
    int const base = raid ? 4 : 0;
    UnitTypes expected = (UnitTypes)base;
    int expectedCalls = 1, expectedBound = 2;
    int* weights = raid ? GC.world.raider : GC.world.recruit;
    weights[0] = 2;
    CvUnitInfo& unit = GC.units[base];
    PortalNetwork::Portal portal;
    if (std::strcmp(name, "no_prereqs") == 0) {}
    else if (std::strcmp(name, "primary_known") == 0) {
        unit.primary = TECH_0; teams[PLAYER_1].known[TECH_0] = true;
    } else if (std::strcmp(name, "primary_missing") == 0) {
        unit.primary = TECH_0; expected = NO_UNIT; expectedCalls = 0;
    } else if (std::strcmp(name, "secondary_only_known") == 0) {
        unit.extra.push_back(TECH_1); teams[PLAYER_1].known[TECH_1] = true;
    } else if (std::strcmp(name, "secondary_only_missing") == 0) {
        unit.extra.push_back(TECH_1); expected = NO_UNIT; expectedCalls = 0;
    } else if (std::strncmp(name, "all_techs", 9) == 0 ||
            std::strncmp(name, "missing_secondary_", 18) == 0) {
        unit.primary = TECH_0; unit.extra.push_back(TECH_1);
        unit.extra.push_back(TECH_2);
        teams[PLAYER_1].known[TECH_0] = true;
        teams[PLAYER_1].known[TECH_1] = true;
        teams[PLAYER_1].known[TECH_2] = true;
        if (std::strcmp(name, "missing_secondary_one") == 0) {
            teams[PLAYER_1].known[TECH_1] = false;
            expected = NO_UNIT; expectedCalls = 0;
        } else if (std::strcmp(name, "missing_secondary_two") == 0) {
            teams[PLAYER_1].known[TECH_2] = false;
            expected = NO_UNIT; expectedCalls = 0;
        } else if (std::strcmp(name, "all_techs_other_teams_missing") != 0) return 2;
    } else if (std::strcmp(name, "other_teams_know_only") == 0) {
        unit.extra.push_back(TECH_1);
        teams[PLAYER_0].known[TECH_1] = true;
        teams[BARBARIAN_PLAYER].known[TECH_1] = true;
        expected = NO_UNIT; expectedCalls = 0;
    } else if (std::strncmp(name, "weighted_", 9) == 0) {
        wantedRoll = std::atoi(name + 9); weights[1] = 3;
        unit.extra.push_back(TECH_1);
        teams[PLAYER_1].known[TECH_1] = true;
        expectedBound = 5;
        if (wantedRoll >= 2) expected = (UnitTypes)(base + 1);
    } else if (std::strcmp(name, "filtered_pool") == 0) {
        unit.extra.push_back(TECH_1); weights[1] = 3;
        expected = (UnitTypes)(base + 1); expectedBound = 3;
    } else if (std::strcmp(name, "sea_excluded") == 0) {
        unit.domain = DOMAIN_SEA; expected = NO_UNIT; expectedCalls = 0;
    } else if (std::strcmp(name, "empty_weights") == 0) {
        weights[0] = 0; expected = NO_UNIT; expectedCalls = 0;
    } else if (std::strcmp(name, "no_world") == 0) {
        portal.eWorld = NO_PORTALWORLD; expected = NO_UNIT; expectedCalls = 0;
    } else return 2;
    PortalNetwork network;
    UnitTypes actual = network.chooseUnit(portal, PLAYER_1, raid);
    if (actual != expected || rngCalls != expectedCalls ||
            (expectedCalls != 0 && rngBound != expectedBound)) {
        std::fprintf(stderr, "%s: unit %d expected %d; draws %d expected %d; bound %d expected %d\n",
            argv[1], (int)actual, (int)expected, rngCalls, expectedCalls,
            rngBound, expectedBound);
        return 1;
    }
    return 0;
}
'''


def extract(source):
    start = source.index("UnitTypes PortalNetwork::chooseUnit(")
    opening = source.index("{", start)
    depth = 0
    for end in range(opening, len(source)):
        if source[end] == "{":
            depth += 1
        elif source[end] == "}":
            depth -= 1
            if depth == 0:
                return source[start:end + 1]
    raise ValueError("Unclosed chooseUnit body")


CASES = ["no_prereqs", "primary_known", "primary_missing",
         "secondary_only_known", "secondary_only_missing",
         "all_techs_other_teams_missing", "missing_secondary_one",
         "missing_secondary_two", "other_teams_know_only",
         "filtered_pool", "sea_excluded", "empty_weights", "no_world"]
CASES += ["weighted_" + str(i) for i in range(5)]
NEGATIVE = ["missing_secondary_one", "missing_secondary_two"]


def compile_source(source_path, build_dir, compiler):
    build_dir.mkdir()
    cpp = build_dir / "chooser.cpp"
    exe = build_dir / "chooser"
    cpp.write_text(PRELUDE + extract(source_path.read_text()) + DRIVER)
    subprocess.run([compiler, "-std=c++03", "-pedantic-errors", "-Wall",
                    "-Wextra", "-Werror", "-fno-exceptions",
                    "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    str(cpp), "-o", str(exe)], check=True)
    return exe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[2]
                        / "CvGameCoreDLL/PortalNetwork.cpp")
    parser.add_argument("--negative-control", type=Path)
    parser.add_argument("--compiler", default="g++")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="portal-unit-techs-") as temp:
        root = Path(temp)
        exe = compile_source(args.source, root / "fixed", args.compiler)
        count = 0
        for mode in ("recruit", "raider"):
            for case in CASES:
                subprocess.run([str(exe), mode + "_" + case], check=True)
                count += 1
        print("PASS: %d actual-chooser C++03/UBSan cases" % count)
        if args.negative_control:
            original = compile_source(args.negative_control, root / "original", args.compiler)
            for mode in ("recruit", "raider"):
                subprocess.run([str(original), mode + "_all_techs_other_teams_missing"], check=True)
                for case in NEGATIVE:
                    result = subprocess.run([str(original), mode + "_" + case],
                                            capture_output=True, text=True)
                    if result.returncode != 1:
                        raise AssertionError("Original did not fail %s_%s: %s" %
                                             (mode, case, result.stderr))
            print("PASS: 2 original valid controls; 4 independent missing-secondary controls rejected")


if __name__ == "__main__":
    main()
