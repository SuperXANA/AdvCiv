#!/usr/bin/env python3
"""Compile the actual personality chooser in a stand-alone C++03 fixture."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile


STUBS = r'''
#include <algorithm>
#include <climits>
#include <cstdlib>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

enum LeaderHeadTypes { NO_LEADER = -1, OWN, OTHER, BARBARIAN, LEADER_COUNT };
enum LeaderPersonalityTypes { NO_LEADERPERSONALITY = -1, FIRST, SECOND, DEFAULT, PERSONALITY_COUNT };
enum { GAMEOPTION_RANDOM_PERSONALITIES };
// XANA: 12-24-2026 Find taken variants without the agent cache (Claude)
typedef int PlayerTypes;
const int MAX_CIV_PLAYERS = 18;
// XANA: 12-24-2026 Find taken variants without the agent cache (Claude)
const int MAX_UNSIGNED_SHORT = USHRT_MAX;
class CvRandom
{
public:
#include "range-under-test.inc"
};

struct CvLeaderHeadInfo
{
	std::vector<std::pair<LeaderHeadTypes, int> > leaders;
	std::vector<std::pair<LeaderPersonalityTypes, int> > variants;
	int getNumRandomPersonalityLeaders() const { return static_cast<int>(leaders.size()); }
	LeaderHeadTypes getRandomPersonalityLeader(int i) const { return leaders[i].first; }
	int getRandomPersonalityLeaderWeight(int i) const { return leaders[i].second; }
	int getNumPersonalities() const { return static_cast<int>(variants.size()); }
	LeaderPersonalityTypes getPersonality(int i) const { return variants[i].first; }
	int getPersonalityWeight(int i) const { return variants[i].second; }
	LeaderPersonalityTypes getDefaultPersonality() const { return DEFAULT; }
};

struct Game
{
	bool randomOption;
	bool isOption(int) const { return randomOption; }
};

struct Globals
{
	Game game;
	CvLeaderHeadInfo heads[LEADER_COUNT];
	CvLeaderHeadInfo const& getInfo(LeaderHeadTypes e) const { return heads[e]; }
	Game const& getGame() const { return game; }
	int getDefineINT(char const*) const { return BARBARIAN; }
	int getNumLeaderPersonalityInfos() const { return PERSONALITY_COUNT; }
} GC;

struct CvPlayer
{
	CvPlayer(int id, LeaderPersonalityTypes personality = NO_LEADERPERSONALITY,
			bool alive = true)
	: id(id), personality(personality), alive(alive) {}
	int id;
	LeaderPersonalityTypes personality;
	bool alive;
	bool isAlive() const { return alive; }
	bool isBarbarian() const { return false; }
	LeaderHeadTypes getLeaderType() const { return OWN; }
	int getID() const { return id; }
	LeaderPersonalityTypes getPersonalityType() const { return personality; }
	void setPersonalityType(LeaderPersonalityTypes e) { personality = e; }
	void changePersonalityType();
};

std::vector<CvPlayer> players;
// XANA: 12-24-2026 Find taken variants without the agent cache (Claude)
// The chooser looks at player slots by ID; slots that the case leaves out are not alive.
CvPlayer const& GET_PLAYER(PlayerTypes e)
{
	static CvPlayer const unused(-1, NO_LEADERPERSONALITY, false);
	for (size_t i = 0; i < players.size(); i++)
	{
		if (players[i].id == e)
			return players[i];
	}
	return unused;
}
// XANA: 12-24-2026 Find taken variants without the agent cache (Claude)

int assertions, errors, draws, lastBound, nextRoll;
int SyncRandNum(int bound)
{
	++draws;
	lastBound = bound;
	if (bound <= 0 || bound > CvRandom::getRange())
	{
		std::cerr << "Unsupported RNG bound " << bound << std::endl;
		std::exit(2);
	}
	return nextRoll;
}

#define FErrorMsg(message) (++errors)
#define FAssertMsg(predicate, message) do { if (!(predicate)) ++assertions; } while (false)
#define FOR_EACH_ENUM(name) for (LeaderHeadTypes eLoop##name = OWN; eLoop##name < LEADER_COUNT; \
	eLoop##name = static_cast<LeaderHeadTypes>(eLoop##name + 1))

#include "choice-under-test.inc"
'''


TESTS = r'''
void setup(bool randomOption = false)
{
	GC.game.randomOption = randomOption;
	for (int i = 0; i < LEADER_COUNT; i++)
	{
		GC.heads[i].leaders.clear();
		GC.heads[i].variants.clear();
	}
	players.clear();
}

void weight(LeaderPersonalityTypes e, int i, LeaderHeadTypes leader = OWN)
{
	GC.heads[leader].variants.push_back(std::make_pair(e, i));
}

void expect(char const* name, LeaderPersonalityTypes result, int expectedDraws,
		int expectedBound, int roll, int expectedAssertions = 0)
{
	assertions = errors = draws = lastBound = 0;
	nextRoll = roll;
	CvPlayer self(0);
	self.changePersonalityType();
	if (self.personality != result || draws != expectedDraws ||
			lastBound != expectedBound || assertions != expectedAssertions || errors != 0)
	{
		std::cerr << name << ": personality=" << self.personality << " draws=" << draws
				<< " bound=" << lastBound << " asserts=" << assertions << " errors=" << errors
				<< std::endl;
		std::exit(1);
	}
}

int main(int argc, char** argv)
{
	const std::string which = (argc > 1 ? argv[1] : "all");
	const int maxBound = CvRandom::getRange();
	if (which == "all" || which == "valid")
	{
		setup();
		expect("no variants", DEFAULT, 0, 0, 0);
		weight(FIRST, 5);
		expect("singleton", FIRST, 0, 0, 0);
		weight(SECOND, 7);
		for (int i = 0; i < 12; i++)
			expect("valid weighted roll", i < 5 ? FIRST : SECOND, 1, 12, i);
		players.push_back(CvPlayer(0, SECOND)); // Do not exclude self's prior personality.
		players.push_back(CvPlayer(1, FIRST));
		expect("prefer unused", SECOND, 0, 0, 0);
		players.push_back(CvPlayer(2, SECOND));
		expect("all used, restore pool", FIRST, 1, 12, 4);

		// XANA: 12-24-2026 Find taken variants without the agent cache (Claude)
		setup();
		weight(FIRST, 5);
		weight(SECOND, 7);
		players.push_back(CvPlayer(1, FIRST, false));
		for (int i = 0; i < 12; i++)
			expect("dead player's variant stays eligible", i < 5 ? FIRST : SECOND, 1, 12, i);
		players.push_back(CvPlayer(2, FIRST));
		expect("alive player's variant is taken", SECOND, 0, 0, 0);
		players.push_back(CvPlayer(MAX_CIV_PLAYERS, SECOND));
		expect("slots beyond the civ players are not consulted", SECOND, 0, 0, 0);
		// XANA: 12-24-2026 Find taken variants without the agent cache (Claude)

		// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
		setup();
		weight(FIRST, 0);
		weight(SECOND, 7);
		for (int i = 0; i < 7; i++)
			expect("zero-weight variant is never rolled", SECOND, 0, 0, i);
		players.push_back(CvPlayer(1, SECOND));
		expect("zero-weight variant stays out when the others are taken", SECOND, 0, 0, 0);
		setup(true);
		weight(FIRST, 5);
		weight(SECOND, 0, OTHER);
		expect("zero-weight variant is not borrowed either", FIRST, 0, 0, 0);
		// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)

		setup(true);
		GC.heads[OWN].leaders.push_back(std::make_pair(OWN, 2));
		GC.heads[OWN].leaders.push_back(std::make_pair(OTHER, 3));
		weight(FIRST, 5);
		weight(SECOND, 7);
		weight(FIRST, 3, OTHER);
		for (int i = 0; i < 33; i++)
			expect("shared variant and own multiplier", i < 19 ? FIRST : SECOND, 1, 33, i);

		setup(true);
		weight(FIRST, 5);
		weight(SECOND, 7, OTHER);
		weight(DEFAULT, 1000, BARBARIAN);
		expect("implicit eligible leader pool", SECOND, 1, 12, 11);

		setup();
		weight(FIRST, 1);
		weight(SECOND, maxBound - 1);
		expect("largest accepted bound", SECOND, 1, maxBound, maxBound - 1);
	}
	if (which == "all" || which == "limit")
	{
		setup();
		weight(FIRST, maxBound);
		weight(SECOND, 1);
		expect("first unsupported bound", DEFAULT, 0, 0, 0, 1);
		players.push_back(CvPlayer(1, FIRST));
		expect("exclude taken before range check", SECOND, 0, 0, 0);
		players.push_back(CvPlayer(2, SECOND));
		expect("all used and restored pool too large", DEFAULT, 0, 0, 0, 1);
	}
	if (which == "all" || which == "product")
	{
		setup(true);
		GC.heads[OWN].leaders.push_back(std::make_pair(OTHER, INT_MAX));
		weight(FIRST, INT_MAX, OTHER);
		expect("extreme singleton product selects without draw", FIRST, 0, 0, 0);
		weight(SECOND, 1);
		expect("extreme product in multiple candidates", DEFAULT, 0, 0, 0, 1);
		players.push_back(CvPlayer(1, FIRST));
		weight(DEFAULT, 2);
		expect("exclude saturated weight, preserve smaller RNG bound", DEFAULT, 1, 3, 2);
	}
	if (which == "all" || which == "addition")
	{
		setup(true);
		weight(FIRST, INT_MAX);
		weight(FIRST, 1, OTHER);
		weight(SECOND, 1);
		expect("extreme aggregate weight", DEFAULT, 0, 0, 0, 1);
	}
	if (which == "all" || which == "total")
	{
		setup();
		weight(FIRST, INT_MAX);
		weight(SECOND, 1);
		expect("extreme eligible total", DEFAULT, 0, 0, 0, 1);
	}
	std::cout << "Personality chooser cases passed: " << which << std::endl;
}
'''


def main():
    repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=repo / "CvGameCoreDLL/CvPlayer.cpp")
    parser.add_argument("--case", choices=("all", "valid", "limit", "product", "addition", "total"), default="all")
    args = parser.parse_args()
    source = args.source.read_text(encoding="latin-1")
    chooser = re.search(r"^void CvPlayer::changePersonalityType\(\)\n\{.*?^\}", source, re.M | re.S)
    rng_header = (repo / "CvGameCoreDLL/CvRandom.h").read_text(encoding="latin-1")
    limit = re.search(r"^[ \t]*static int getRange\(\)[^\n]*", rng_header, re.M)
    if not chooser or not limit:
        parser.error("could not extract the chooser or synchronized RNG limit")
    with tempfile.TemporaryDirectory(prefix="advciv-personality-") as directory:
        path = Path(directory)
        (path / "choice-under-test.inc").write_text(chooser.group() + "\n", encoding="latin-1")
        (path / "range-under-test.inc").write_text(limit.group() + "\n", encoding="latin-1")
        (path / "fixture.cpp").write_text(STUBS + TESTS, encoding="ascii")
        exe = path / "fixture"
        subprocess.run([
            "g++", "-std=c++03", "-pedantic-errors", "-fno-exceptions", "-Wall", "-Wextra",
            "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
            str(path / "fixture.cpp"), "-o", str(exe),
        ], check=True)
        return subprocess.run([str(exe), args.case], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
