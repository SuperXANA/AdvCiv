#!/usr/bin/env python3
"""Check the trait override of personality variants.

Compiles the actual CvPlayer and CvLeaderPersonalityInfo code in stand-alone
C++03 fixtures and checks the call sites, the shipped XML and the tools.
"""
# XANA: 12-24-2026 Let personality variants override leader traits (Claude)

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "Tools"))

CXXFLAGS = ["-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic-errors", "-fno-exceptions",
            "-no-pie", "-D_GLIBCXX_ASSERTIONS"]


# ---------------------------------------------------------------------------
# Fixture 1: CvPlayer - which traits apply, swapping them, saving them
# ---------------------------------------------------------------------------

PLAYER_STUBS = r'''
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <iostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

typedef char TCHAR;
typedef unsigned int uint;
typedef std::wstring CvWString;

enum TraitTypes { NO_TRAIT = -1, AGGRESSIVE, PHILOSOPHICAL, INDUSTRIOUS, CREATIVE };
enum LeaderHeadTypes { NO_LEADER = -1, ALEXANDER, PERICLES, TRAITLESS, NUM_LEADERS };
// CONQUEROR, STATESMAN and EVENT_ONLY are Alexander's; the last two set traits.
enum LeaderPersonalityTypes { NO_LEADERPERSONALITY = -1, CONQUEROR, STATESMAN, EVENT_ONLY,
	PERICLES_OWN, PERICLES_BUILDER, NUM_PERSONALITIES };
enum { HighlightPlot_DIRTY_BIT, CityInfo_DIRTY_BIT, UnitInfo_DIRTY_BIT, InfoPane_DIRTY_BIT,
	Flag_DIRTY_BIT, MinimapSection_DIRTY_BIT, Score_DIRTY_BIT, Foreign_Screen_DIRTY_BIT,
	GameData_DIRTY_BIT };
enum { MAX_TRAITS = 16, MAX_SLOTS = 4 };

int errors;
#define FAssertMsg(condition, message) do { if (!(condition)) ++errors; } while (false)
#define FErrorMsg(message) (++errors)
std::string reproBytes;
#define REPRO_TEST_REPORT(iBytes, aBytes) reproBytes.append((aBytes), (iBytes))

struct TypeName
{
	std::string type;
	char const* getType() const { return type.c_str(); }
};
struct TraitSet
{
	bool traits[MAX_TRAITS];
	TraitSet() { clear(); }
	void clear() { for (int i = 0; i < MAX_TRAITS; i++) traits[i] = false; }
	bool hasTrait(int i) const { assert(i >= 0 && i < MAX_TRAITS); return traits[i]; }
	bool isAnyTrait() const
	{
		for (int i = 0; i < MAX_TRAITS; i++)
			if (traits[i]) return true;
		return false;
	}
};
struct CvLeaderHeadInfo : TraitSet
{
	std::vector<LeaderPersonalityTypes> variants;
	std::wstring description;
	bool isPersonality(LeaderPersonalityTypes e) const
	{
		for (size_t i = 0; i < variants.size(); i++)
			if (variants[i] == e) return true;
		return false;
	}
	wchar_t const* getDescription() const { return description.c_str(); }
};
typedef TraitSet CvLeaderPersonalityInfo;
struct InitCore
{
	LeaderHeadTypes leaders[MAX_SLOTS];
	LeaderHeadTypes getLeader(int id) const { assert(id >= 0 && id < MAX_SLOTS); return leaders[id]; }
	void setLeader(int id, LeaderHeadTypes e) { assert(id >= 0 && id < MAX_SLOTS); leaders[id] = e; }
	void setLeaderName(int, CvWString const&) {}
};
struct Globals
{
	std::vector<TypeName> traits;
	std::vector<std::pair<std::string,int> > otherTypes; // keys of other info classes
	CvLeaderHeadInfo heads[NUM_LEADERS];
	CvLeaderPersonalityInfo personalities[NUM_PERSONALITIES];
	InitCore initCore;
	int getNumTraitInfos() const { return static_cast<int>(traits.size()); }
	int getNumLeaderHeadInfos() const { return NUM_LEADERS; }
	int getNumLeaderPersonalityInfos() const { return NUM_PERSONALITIES; }
	// The assertions catch any lookup with an invalid type.
	TypeName const& getInfo(TraitTypes e) const { assert(e >= 0 && e < getNumTraitInfos()); return traits[e]; }
	CvLeaderHeadInfo const& getInfo(LeaderHeadTypes e) const { assert(e >= 0 && e < NUM_LEADERS); return heads[e]; }
	CvLeaderPersonalityInfo const& getInfo(LeaderPersonalityTypes e) const
	{
		assert(e >= 0 && e < NUM_PERSONALITIES);
		return personalities[e];
	}
	InitCore& getInitCore() { return initCore; }
	int getInfoTypeForString(char const* szType, bool) const
	{
		for (size_t i = 0; i < traits.size(); i++)
			if (traits[i].type == szType) return static_cast<int>(i);
		for (size_t i = 0; i < otherTypes.size(); i++)
			if (otherTypes[i].first == szType) return otherTypes[i].second;
		return -1;
	}
} GC;

#define FOR_EACH_ENUM(Name) for (Name##Types eLoop##Name = static_cast<Name##Types>(0); \
	eLoop##Name < GC.getNum##Name##Infos(); eLoop##Name = static_cast<Name##Types>(eLoop##Name + 1))

template<class E, class V>
struct ArrayEnumMap
{
	V values[MAX_TRAITS];
	ArrayEnumMap() { reset(); }
	void reset() { for (int i = 0; i < MAX_TRAITS; i++) values[i] = V(); }
	// (The real map can't handle invalid keys either.)
	V get(E e) const { assert(e >= 0 && e < GC.getNumTraitInfos()); return values[e]; }
	void set(E e, V v) { assert(e >= 0 && e < GC.getNumTraitInfos()); values[e] = v; }
};

struct Interface
{
	int dirty;
	void setDirty(int, bool) { ++dirty; }
};
struct Dll
{
	Interface iface;
	Interface& UI() { return iface; }
} dll;
Dll* gDLL = &dll;

struct FDataStreamBase
{
	std::vector<std::string> data;
	size_t cursor;
	std::string operations;
	FDataStreamBase() : cursor(0) {}
	void Write(int i)
	{
		std::ostringstream text;
		text << i;
		data.push_back(text.str());
		operations += 'i';
	}
	void WriteString(std::string const& s) { data.push_back(s); operations += 's'; }
	void Read(int* p)
	{
		assert(cursor < data.size());
		*p = std::atoi(data[cursor++].c_str());
		operations += 'i';
	}
	void ReadString(std::string& s)
	{
		assert(cursor < data.size());
		s = data[cursor++];
		operations += 's';
	}
};

struct AIStub
{
	int updates;
	void AI_updatePersonality() { ++updates; }
};

struct CvPlayer
{
	explicit CvPlayer(int id) : id(id), human(false), humanDisabled(false), barbarian(false),
		alive(false), everAlive(false), nextRoll(NO_LEADERPERSONALITY), name(L"Custom")
	{
		ai.updates = 0;
		reset();
	}
	int id;
	bool human, humanDisabled, barbarian, alive, everAlive;
	LeaderPersonalityTypes nextRoll;
	std::wstring name;
	AIStub ai;
	int applied[MAX_TRAITS]; // net effect of the processTraits calls, per trait
	std::string processLog; // one '+' or '-' per processTraits call

	LeaderPersonalityTypes m_ePersonalityType;
	ArrayEnumMap<TraitTypes,bool> m_abTraits;
	bool m_bTraitsInit;

	/*	What CvPlayer::reset does to the data under test - except that the real
		reset assigns the leader's default personality. (The cases assign theirs
		explicitly or leave it unset.) */
	void reset()
	{
		m_ePersonalityType = NO_LEADERPERSONALITY;
		m_abTraits.reset();
		m_bTraitsInit = false;
		for (int i = 0; i < MAX_TRAITS; i++)
			applied[i] = 0;
		processLog.clear();
	}
	int getID() const { return id; }
	bool isHuman() const { return human; }
	bool isHumanDisabled() const { return humanDisabled; }
	bool isBarbarian() const { return barbarian; }
	bool isAlive() const { return alive; }
	bool isEverAlive() const { return everAlive; }
	LeaderHeadTypes getLeaderType() const { return GC.getInitCore().getLeader(id); }
	LeaderPersonalityTypes getPersonalityType() const { return m_ePersonalityType; }
	wchar_t const* getName() const { return name.c_str(); }
	AIStub& AI() { return ai; }
	bool hasTrait(TraitTypes e) const { return m_abTraits.get(e); }
	void processTraits(int iChange)
	{
		assert(iChange == 1 || iChange == -1);
		processLog += (iChange > 0 ? '+' : '-');
		FOR_EACH_ENUM(Trait)
		{
			if (hasTrait(eLoopTrait))
				applied[eLoopTrait] += iChange;
		}
	}
	// Same exits as the real chooser, with a scripted roll.
	void changePersonalityType()
	{
		if (isBarbarian() || getLeaderType() == NO_LEADER)
			return;
		if (nextRoll != NO_LEADERPERSONALITY)
			setPersonalityType(nextRoll);
	}
	// Under test:
	void getBaseTraits(ArrayEnumMap<TraitTypes,bool>& kTraits) const;
	bool isPersonalityTraits(LeaderPersonalityTypes ePersonality) const;
	void updateTraits(bool bInit = false);
	void setPersonalityType(LeaderPersonalityTypes eNewValue);
	void changeLeader(LeaderHeadTypes eNewLeader, bool bChangeName = true);
	void writeAppliedTraits(FDataStreamBase* pStream) const;
	void readAppliedTraits(FDataStreamBase* pStream, uint uiFlag);
};

#include "player-under-test.inc"
'''

PLAYER_TESTS = r'''
void fail(char const* name, char const* what)
{
	std::cerr << name << ": " << what << std::endl;
	std::exit(1);
}

void setTraits(TraitSet& info, int first = -1, int second = -1)
{
	info.clear();
	if (first >= 0) info.traits[first] = true;
	if (second >= 0) info.traits[second] = true;
}

void setup()
{
	char const* const names[] = { "TRAIT_AGGRESSIVE", "TRAIT_PHILOSOPHICAL", "TRAIT_INDUSTRIOUS", "TRAIT_CREATIVE" };
	GC.traits.clear();
	for (int i = 0; i < 4; i++)
	{
		TypeName trait;
		trait.type = names[i];
		GC.traits.push_back(trait);
	}
	GC.otherTypes.clear();
	for (int i = 0; i < NUM_LEADERS; i++)
		GC.heads[i].variants.clear();
	setTraits(GC.heads[ALEXANDER], AGGRESSIVE, PHILOSOPHICAL);
	GC.heads[ALEXANDER].variants.push_back(CONQUEROR);
	GC.heads[ALEXANDER].variants.push_back(STATESMAN);
	GC.heads[ALEXANDER].variants.push_back(EVENT_ONLY); // (would have weight 0 in XML)
	setTraits(GC.heads[PERICLES], PHILOSOPHICAL, CREATIVE);
	GC.heads[PERICLES].variants.push_back(PERICLES_OWN);
	GC.heads[PERICLES].variants.push_back(PERICLES_BUILDER);
	// A leader without traits whose only variant sets some (as the Barbarians' could).
	setTraits(GC.heads[TRAITLESS]);
	GC.heads[TRAITLESS].variants.push_back(PERICLES_BUILDER);
	setTraits(GC.personalities[CONQUEROR]);
	setTraits(GC.personalities[STATESMAN], PHILOSOPHICAL, INDUSTRIOUS);
	setTraits(GC.personalities[EVENT_ONLY], CREATIVE);
	setTraits(GC.personalities[PERICLES_OWN]);
	setTraits(GC.personalities[PERICLES_BUILDER], INDUSTRIOUS, CREATIVE);
	GC.initCore.leaders[0] = ALEXANDER;
	GC.initCore.leaders[1] = PERICLES;
	GC.initCore.leaders[2] = TRAITLESS;
	GC.initCore.leaders[3] = NO_LEADER;
	errors = 0;
	dll.iface.dirty = 0;
	reproBytes.clear();
}

// The traits in effect and the applied effects have to be exactly the expected set.
void expect(char const* name, CvPlayer const& p, int first = -1, int second = -1)
{
	for (int i = 0; i < GC.getNumTraitInfos(); i++)
	{
		bool const expected = (i == first || i == second);
		if (p.hasTrait(static_cast<TraitTypes>(i)) != expected)
			fail(name, "wrong traits in effect");
		if (p.applied[i] != (expected ? 1 : 0))
			fail(name, "applied effects do not match the traits in effect");
	}
	if (!p.m_bTraitsInit)
		fail(name, "traits not marked as applied");
	if (errors != 0)
		fail(name, "unexpected assertion");
}

// As CvPlayer::init: reset, mark as alive, roll the personality, then apply the traits.
void init(char const* name, CvPlayer& p, LeaderPersonalityTypes rolled)
{
	p.reset();
	p.alive = p.everAlive = true;
	p.setPersonalityType(rolled);
	if (!p.processLog.empty() || p.m_bTraitsInit)
		fail(name, "traits processed before the initial application");
	p.updateTraits();
	if (!p.processLog.empty() || p.m_bTraitsInit)
		fail(name, "sync before the initial application has to be a no-op");
	p.updateTraits(true);
	if (p.processLog != "+")
		fail(name, "the initial application has to process the traits exactly once");
}

void checkInit()
{
	setup();
	CvPlayer alex(0);
	init("leader traits", alex, CONQUEROR);
	expect("leader traits", alex, AGGRESSIVE, PHILOSOPHICAL);
	init("variant traits replace", alex, STATESMAN);
	expect("variant traits replace", alex, PHILOSOPHICAL, INDUSTRIOUS);
	CvPlayer other(1);
	other.reset();
	other.alive = other.everAlive = true;
	GC.initCore.leaders[1] = TRAITLESS;
	other.setPersonalityType(CONQUEROR);
	other.updateTraits(true);
	// (processTraits also has to run when there are no traits.)
	if (other.processLog != "+")
		fail("no traits", "processTraits has to run once regardless");
	expect("no traits", other);
	other.updateTraits(true);
	if (errors != 1 || other.processLog != "+")
		fail("repeated init", "must assert and not apply the traits twice");
	errors = 0;
	expect("repeated init", other);
}

void checkSwap()
{
	setup();
	CvPlayer alex(0);
	init("swap", alex, CONQUEROR);
	int const iUpdates = alex.ai.updates;
	alex.setPersonalityType(STATESMAN);
	if (alex.processLog != "+-+" || dll.iface.dirty <= 0 || alex.ai.updates != iUpdates + 1)
		fail("to override", "expected one removal and one application");
	expect("to override", alex, PHILOSOPHICAL, INDUSTRIOUS);
	alex.setPersonalityType(CONQUEROR);
	if (alex.processLog != "+-+-+")
		fail("back to leader traits", "expected one removal and one application");
	expect("back to leader traits", alex, AGGRESSIVE, PHILOSOPHICAL);
	dll.iface.dirty = 0;
	alex.setPersonalityType(CONQUEROR);
	// Variant without traits that Alexander doesn't list: same set.
	alex.setPersonalityType(PERICLES_OWN);
	if (alex.processLog != "+-+-+" || dll.iface.dirty != 0 || alex.ai.updates != iUpdates + 4)
		fail("equal sets", "must not process traits");
	expect("equal sets", alex, AGGRESSIVE, PHILOSOPHICAL);
	// Random Personalities or Python: a variant of another leader changes behavior only.
	alex.setPersonalityType(PERICLES_BUILDER);
	expect("borrowed variant", alex, AGGRESSIVE, PHILOSOPHICAL);
	alex.setPersonalityType(STATESMAN);
	alex.setPersonalityType(PERICLES_BUILDER);
	expect("own override to borrowed variant", alex, AGGRESSIVE, PHILOSOPHICAL);
	// Listed with weight 0: never rolled, but its traits apply when assigned.
	alex.setPersonalityType(EVENT_ONLY);
	expect("event-only variant", alex, CREATIVE);
	std::string const log(alex.processLog);
	alex.setPersonalityType(static_cast<LeaderPersonalityTypes>(NUM_PERSONALITIES));
	alex.setPersonalityType(NO_LEADERPERSONALITY);
	if (errors != 2 || alex.processLog != log || alex.m_ePersonalityType != EVENT_ONLY)
		fail("invalid personality", "must be rejected without side effects");
	errors = 0;
	expect("invalid personality", alex, CREATIVE);
	// A never-initialized slot (e.g. Python call on an unused player)
	CvPlayer unused(1);
	unused.setPersonalityType(PERICLES_BUILDER);
	if (!unused.processLog.empty() || unused.m_bTraitsInit || unused.hasTrait(CREATIVE))
		fail("unused slot", "must not process traits");
}

void checkGate()
{
	setup();
	CvPlayer human(0);
	human.human = true;
	init("human", human, STATESMAN);
	expect("human", human, AGGRESSIVE, PHILOSOPHICAL);
	CvPlayer autoPlay(0);
	autoPlay.humanDisabled = true; // (isHuman is false during AI Auto Play)
	init("human slot during Auto Play", autoPlay, STATESMAN);
	expect("human slot during Auto Play", autoPlay, AGGRESSIVE, PHILOSOPHICAL);
	CvPlayer barbarian(2);
	barbarian.barbarian = true;
	init("Barbarians", barbarian, PERICLES_BUILDER);
	expect("Barbarians", barbarian);
	CvPlayer civ(2);
	init("AI with a traitless leader", civ, PERICLES_BUILDER);
	expect("AI with a traitless leader", civ, INDUSTRIOUS, CREATIVE);
	CvPlayer leaderless(3);
	init("no leader", leaderless, STATESMAN);
	expect("no leader", leaderless);
	// The chooser assigns nothing when it finds no leader or no personality.
	CvPlayer none(0);
	none.reset();
	none.alive = none.everAlive = true;
	none.updateTraits(true);
	expect("no personality", none, AGGRESSIVE, PHILOSOPHICAL);
	none.id = 3;
	none.reset();
	none.updateTraits(true);
	expect("no leader, no personality", none);
	// Decided upon assignment: a change of control alone changes nothing ...
	CvPlayer alex(0);
	init("control", alex, STATESMAN);
	alex.human = true;
	expect("human takes over", alex, PHILOSOPHICAL, INDUSTRIOUS);
	// ... but the next assignment applies the AI-only rule again.
	alex.setPersonalityType(STATESMAN);
	if (alex.processLog != "+-+")
		fail("human reassigned", "expected a swap to the leader's traits");
	expect("human reassigned", alex, AGGRESSIVE, PHILOSOPHICAL);
	alex.human = false;
	expect("AI takes over", alex, AGGRESSIVE, PHILOSOPHICAL);
	alex.setPersonalityType(STATESMAN);
	expect("AI reassigned", alex, PHILOSOPHICAL, INDUSTRIOUS);
}

void checkLeader()
{
	setup();
	CvPlayer p(0);
	init("leader", p, STATESMAN);
	p.changeLeader(ALEXANDER);
	if (p.processLog != "+")
		fail("same leader", "nothing to do");
	p.nextRoll = PERICLES_OWN;
	p.changeLeader(PERICLES);
	if (p.processLog != "+-+" || p.getLeaderType() != PERICLES)
		fail("new leader", "expected exactly one swap");
	expect("new leader", p, PHILOSOPHICAL, CREATIVE);
	p.nextRoll = STATESMAN;
	p.changeLeader(ALEXANDER);
	expect("new leader with override", p, PHILOSOPHICAL, INDUSTRIOUS);
	// No personality found: the old one isn't the new leader's, so its traits don't apply.
	p.nextRoll = NO_LEADERPERSONALITY;
	p.changeLeader(PERICLES);
	if (p.m_ePersonalityType != STATESMAN)
		fail("no roll", "fixture error");
	expect("leader change without a new personality", p, PHILOSOPHICAL, CREATIVE);
	p.nextRoll = PERICLES_BUILDER;
	p.changeLeader(TRAITLESS);
	expect("traitless leader, own override", p, INDUSTRIOUS, CREATIVE);
	p.changeLeader(NO_LEADER);
	expect("leader removed", p);

	CvPlayer barbarian(2);
	barbarian.barbarian = true;
	init("Barbarian leader", barbarian, PERICLES_BUILDER);
	barbarian.nextRoll = STATESMAN;
	barbarian.changeLeader(ALEXANDER);
	if (barbarian.m_ePersonalityType != PERICLES_BUILDER)
		fail("Barbarian leader", "fixture error");
	expect("Barbarian leader change", barbarian, AGGRESSIVE, PHILOSOPHICAL);

	/*	A dead player's slot gets reused (CvGame::addPlayer): leader replaced,
		personality rolled, and only then reset and initialized. */
	GC.initCore.setLeader(0, ALEXANDER);
	CvPlayer slot(0);
	init("recycled slot", slot, STATESMAN);
	expect("recycled slot, first life", slot, PHILOSOPHICAL, INDUSTRIOUS);
	slot.alive = false;
	GC.initCore.setLeader(0, PERICLES);
	slot.setPersonalityType(PERICLES_BUILDER);
	expect("recycled slot before reset", slot, INDUSTRIOUS, CREATIVE);
	init("recycled slot", slot, PERICLES_OWN);
	expect("recycled slot", slot, PHILOSOPHICAL, CREATIVE);
}

void put(CvPlayer& p, int first = -1, int second = -1)
{
	p.m_abTraits.reset();
	if (first >= 0) p.m_abTraits.set(static_cast<TraitTypes>(first), true);
	if (second >= 0) p.m_abTraits.set(static_cast<TraitTypes>(second), true);
}

bool hasNamed(CvPlayer const& p, char const* szType)
{
	int const i = GC.getInfoTypeForString(szType, true);
	assert(i >= 0);
	return p.hasTrait(static_cast<TraitTypes>(i));
}

int count(CvPlayer const& p)
{
	int r = 0;
	FOR_EACH_ENUM(Trait)
	{
		if (p.hasTrait(eLoopTrait))
			r++;
	}
	return r;
}

void checkSave()
{
	setup();
	assert(PLAYER_TRAITS_SAVE_VERSION == 26u);
	CvPlayer saved(0);
	saved.everAlive = true;
	saved.m_ePersonalityType = STATESMAN;
	put(saved, PHILOSOPHICAL, INDUSTRIOUS);
	FDataStreamBase stream;
	saved.writeAppliedTraits(&stream);
	if (stream.operations != "iss" || stream.data[0] != "2" ||
		stream.data[1] != "TRAIT_PHILOSOPHICAL" || stream.data[2] != "TRAIT_INDUSTRIOUS" ||
		reproBytes != std::string("TRAIT_PHILOSOPHICAL\0TRAIT_INDUSTRIOUS\0", 38))
	{
		fail("write", "expected the count and the type keys");
	}
	{
		CvPlayer p(0);
		p.everAlive = true;
		put(p, AGGRESSIVE, CREATIVE); // stale content has to go
		stream.operations.clear();
		p.readAppliedTraits(&stream, PLAYER_TRAITS_SAVE_VERSION);
		if (stream.operations != "iss" || stream.cursor != stream.data.size() || !p.m_bTraitsInit ||
			count(p) != 2 || !p.hasTrait(PHILOSOPHICAL) || !p.hasTrait(INDUSTRIOUS) || errors != 0)
		{
			fail("round trip", "traits not restored");
		}
	}
	{	// A trait gets inserted into the XML ahead of the saved ones.
		TypeName added;
		added.type = "TRAIT_ADDED";
		GC.traits.insert(GC.traits.begin(), added);
		CvPlayer p(0);
		p.everAlive = true;
		stream.cursor = 0;
		p.readAppliedTraits(&stream, PLAYER_TRAITS_SAVE_VERSION);
		if (count(p) != 2 || !hasNamed(p, "TRAIT_PHILOSOPHICAL") || !hasNamed(p, "TRAIT_INDUSTRIOUS") ||
			hasNamed(p, "TRAIT_ADDED") || errors != 0)
		{
			fail("trait inserted", "saved traits have to follow their type keys");
		}
		// One of the saved traits no longer exists.
		GC.traits.pop_back(); // TRAIT_CREATIVE
		GC.traits.pop_back(); // TRAIT_INDUSTRIOUS
		stream.cursor = 0;
		p.readAppliedTraits(&stream, PLAYER_TRAITS_SAVE_VERSION);
		if (count(p) != 1 || !hasNamed(p, "TRAIT_PHILOSOPHICAL") || errors != 1 ||
			stream.cursor != stream.data.size())
		{
			fail("trait removed", "expected the remaining trait and one diagnostic");
		}
		errors = 0;
	}
	setup();
	{	// The type map is shared; a key of another info class mustn't pass as a trait.
		GC.otherTypes.push_back(std::make_pair(std::string("LEADER_ALEXANDER"), 1));
		FDataStreamBase other;
		other.Write(2);
		other.WriteString("LEADER_ALEXANDER");
		other.WriteString("TRAIT_CREATIVE");
		CvPlayer p(0);
		p.everAlive = true;
		p.readAppliedTraits(&other, PLAYER_TRAITS_SAVE_VERSION);
		if (count(p) != 1 || !p.hasTrait(CREATIVE) || errors != 1)
			fail("foreign key", "expected only the trait key to be accepted");
		errors = 0;
	}
	{	// Without traits
		CvPlayer none(0);
		none.everAlive = true;
		FDataStreamBase empty;
		none.writeAppliedTraits(&empty);
		if (empty.operations != "i" || empty.data[0] != "0")
			fail("write no traits", "expected just the count");
		put(none, AGGRESSIVE);
		none.readAppliedTraits(&empty, PLAYER_TRAITS_SAVE_VERSION);
		if (count(none) != 0 || !none.m_bTraitsInit)
			fail("read no traits", "expected an empty set");
		CvPlayer neverAlive(0);
		empty.cursor = 0;
		neverAlive.readAppliedTraits(&empty, PLAYER_TRAITS_SAVE_VERSION);
		if (count(neverAlive) != 0 || neverAlive.m_bTraitsInit)
			fail("never alive", "no traits have been applied");
	}
	{	// Older saves have no such data; those versions had applied the leader's traits.
		FDataStreamBase old;
		CvPlayer p(0);
		p.everAlive = true;
		p.m_ePersonalityType = STATESMAN;
		put(p, CREATIVE);
		p.readAppliedTraits(&old, PLAYER_TRAITS_SAVE_VERSION - 1);
		if (!old.operations.empty() || count(p) != 2 || !p.hasTrait(AGGRESSIVE) ||
			!p.hasTrait(PHILOSOPHICAL) || !p.m_bTraitsInit)
		{
			fail("older save", "expected the leader's traits");
		}
		CvPlayer leaderless(3);
		leaderless.everAlive = true;
		leaderless.readAppliedTraits(&old, 25);
		if (count(leaderless) != 0 || !leaderless.m_bTraitsInit)
			fail("older save, no leader", "expected no traits");
		GC.initCore.leaders[3] = static_cast<LeaderHeadTypes>(NUM_LEADERS);
		leaderless.readAppliedTraits(&old, 25);
		if (count(leaderless) != 0)
			fail("older save, invalid leader", "expected no traits");
		CvPlayer neverAlive(0);
		neverAlive.readAppliedTraits(&old, 24);
		if (!old.operations.empty() || count(neverAlive) != 0 || neverAlive.m_bTraitsInit)
			fail("older save, never alive", "no traits have been applied");
	}
	if (errors != 0)
		fail("save", "unexpected assertion");
}

int main(int argc, char** argv)
{
	std::string const which(argc > 1 ? argv[1] : "");
	if (which == "init") checkInit();
	else if (which == "swap") checkSwap();
	else if (which == "gate") checkGate();
	else if (which == "leader") checkLeader();
	else if (which == "save") checkSave();
	else assert(false);
	std::cout << "Trait override player case passed: " << which << std::endl;
}
'''

PLAYER_CASES = ("init", "swap", "gate", "leader", "save")


# ---------------------------------------------------------------------------
# Fixture 2: CvLeaderPersonalityInfo - reading and inheriting the Traits list
# ---------------------------------------------------------------------------

XML_STUBS = r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

typedef char TCHAR;
#define FAssertBounds(lower, upper, index) assert((index) >= (lower) && (index) < (upper))
#define SAFE_DELETE_ARRAY(array) do { delete[] (array); (array) = NULL; } while (false)
struct CvString : std::string
{
	CvString(char const* text = "") : std::string(text) {}
	CvString& operator=(char const* text) { assign(text); return *this; }
	char const* GetCString() const { return c_str(); }
};

struct Node
{
	explicit Node(char const* n, char const* v = "") : name(n), value(v) {}
	std::string name, value;
	std::vector<Node> children;
};
struct FXml
{
	explicit FXml(Node& root) : current(&root) {}
	Node* current;
	std::vector<Node*> parents;
};
struct XmlInterface
{
	void child(FXml* xml, size_t i)
	{
		xml->parents.push_back(xml->current);
		xml->current = &xml->current->children[i];
	}
	bool SetToChildByTagName(FXml* xml, char const* name)
	{
		for (size_t i = 0; i < xml->current->children.size(); i++)
			if (xml->current->children[i].name == name) { child(xml, i); return true; }
		return false;
	}
	bool SetToChild(FXml* xml)
	{
		if (xml->current->children.empty()) return false;
		child(xml, 0);
		return true;
	}
	void SetToParent(FXml* xml)
	{
		assert(!xml->parents.empty());
		xml->current = xml->parents.back();
		xml->parents.pop_back();
	}
	bool NextSibling(FXml* xml)
	{
		assert(!xml->parents.empty());
		std::vector<Node>& siblings = xml->parents.back()->children;
		size_t i = xml->current - &siblings[0] + 1;
		if (i >= siblings.size()) return false;
		xml->current = &siblings[i];
		return true;
	}
	int GetNumChildren(FXml* xml) { return static_cast<int>(xml->current->children.size()); }
	bool IsLastLocatedNodeCommentNode(FXml* xml) { return xml->current->name == "#comment"; }
};
typedef XmlInterface CvDLLXmlIFaceBase;
struct Dll
{
	XmlInterface iface;
	XmlInterface* getXMLIFace() { return &iface; }
} dll;
Dll* gDLL = &dll;

template<typename T> struct enum_traits { static const bool is_enum = false; };
enum TraitTypes { AGGRESSIVE, PHILOSOPHICAL, INDUSTRIOUS, CREATIVE, NUM_TRAITS };
struct TypeName
{
	char const* type;
	char const* getType() const { return type; }
};
struct Globals
{
	TypeName traits[NUM_TRAITS];
	Globals()
	{
		traits[AGGRESSIVE].type = "TRAIT_AGGRESSIVE";
		traits[PHILOSOPHICAL].type = "TRAIT_PHILOSOPHICAL";
		traits[INDUSTRIOUS].type = "TRAIT_INDUSTRIOUS";
		traits[CREATIVE].type = "TRAIT_CREATIVE";
	}
	int getNumTraitInfos() const { return NUM_TRAITS; }
	TypeName const& getInfo(TraitTypes e) const { assert(e >= 0 && e < NUM_TRAITS); return traits[e]; }
	// Global (non-info) types, checked first by the real key lookup
	int getTypesEnum(char const* szType, bool) const { return std::strcmp(szType, "YIELD_FOOD") == 0 ? 0 : -1; }
	// The type map is shared by all info classes.
	int getInfoTypeForString(char const* szType, bool) const
	{
		for (int i = 0; i < NUM_TRAITS; i++)
			if (std::strcmp(szType, traits[i].type) == 0) return i;
		if (std::strcmp(szType, "LEADER_ALEXANDER") == 0) return PHILOSOPHICAL;
		if (std::strcmp(szType, "BUILDING_PALACE") == 0) return NUM_TRAITS;
		if (std::strcmp(szType, "UNIT_WARRIOR") == 0) return 40;
		return -1;
	}
	CvString getCurrentXMLFile() const { return "CIV4LeaderPersonalityInfos.xml"; }
} GC;

struct CvXMLLoadUtility
{
	explicit CvXMLLoadUtility(FXml* p) : m_pFXml(p) {}
	FXml* m_pFXml;
	FXml* GetXML() { return m_pFXml; }
	bool SkipToNextVal();
	static int getGlobalEnumFromString(TCHAR const* szType);
	static int errors;
	static std::string lastError;
	static void handleUnknownTypeString(TCHAR const* szType)
	{
		if (*szType != '\0' && std::strcmp(szType, "NONE") != 0)
		{
			++errors;
			lastError = "unknown type";
		}
	}
	static void reportError(char const* szMessage) { ++errors; lastError = szMessage; }
	bool GetChildXmlVal(char* szValue)
	{
		if (!dll.iface.SetToChild(m_pFXml)) return false;
		std::strcpy(szValue, m_pFXml->current->value.c_str());
		return true;
	}
	bool GetNextXmlVal(bool& bValue)
	{
		bValue = false;
		if (!dll.iface.NextSibling(m_pFXml) || !SkipToNextVal()) return false;
		bValue = (std::atoi(m_pFXml->current->value.c_str()) != 0);
		return true;
	}
	bool GetNextXmlVal(char*) { return false; }
#include "iterator-declaration.inc"
};
int CvXMLLoadUtility::errors = 0;
std::string CvXMLLoadUtility::lastError;
// The Win32 build does not need separate storage for this constant, but GCC's pair does.
int const CvXMLLoadUtility::XMLTagPairIteratorBase::iNO_KEY;

struct CvLeaderPersonalityInfo
{
	explicit CvLeaderPersonalityInfo(char const* szType = "LEADERPERSONALITY_VARIANT")
	:	m_szType(szType), m_pbTraits(NULL) {}
	~CvLeaderPersonalityInfo() { delete[] m_pbTraits; }
	CvString m_szType;
	bool* m_pbTraits;
	bool isDefaultsType() const
	{
		return m_szType.size() >= 9 && m_szType.compare(m_szType.size() - 9, 9, "_DEFAULTS") == 0;
	}
	bool isAnyTrait() const { return (m_pbTraits != NULL); }
	// Under test:
	bool hasTrait(int i) const;
	void readTraits(CvXMLLoadUtility& kXML);
private:
	CvLeaderPersonalityInfo(CvLeaderPersonalityInfo const&);
	CvLeaderPersonalityInfo& operator=(CvLeaderPersonalityInfo const&);
};

#include "xml-under-test.inc"
'''

XML_TESTS = r'''
void fail(std::string const& name, char const* what)
{
	std::cerr << name << ": " << what << std::endl;
	std::exit(1);
}

void add(Node& list, char const* key, char const* value)
{
	Node entry("Trait");
	entry.children.push_back(Node("TraitType", key));
	entry.children.push_back(Node("bTrait", value));
	list.children.push_back(entry);
}

// What the copy-ctor does about the traits (the Python part checks its text).
void inherit(CvLeaderPersonalityInfo& child, CvLeaderPersonalityInfo const& parent)
{
	assert(child.m_pbTraits == NULL);
	allocCopy(child.m_pbTraits, parent.m_pbTraits, GC.getNumTraitInfos());
}

void set(CvLeaderPersonalityInfo& info, int first, int second = -1)
{
	Node root("LeaderPersonalityInfo"), traits("Traits");
	add(traits, GC.traits[first].type, "1");
	if (second >= 0)
		add(traits, GC.traits[second].type, "1");
	root.children.push_back(traits);
	FXml xml(root);
	CvXMLLoadUtility reader(&xml);
	info.readTraits(reader);
}

void read(std::string const& name, CvLeaderPersonalityInfo& info, Node const* pTraits, int iExpectedErrors = 0)
{
	Node root("LeaderPersonalityInfo");
	root.children.push_back(Node("ParentPersonality", "LEADERPERSONALITY_PARENT"));
	if (pTraits != NULL)
		root.children.push_back(*pTraits);
	root.children.push_back(Node("iWonderConstructRand", "5"));
	FXml xml(root);
	CvXMLLoadUtility reader(&xml);
	CvXMLLoadUtility::errors = 0;
	info.readTraits(reader);
	if (xml.current != &root || !xml.parents.empty())
		fail(name, "parser position not restored");
	if (CvXMLLoadUtility::errors != iExpectedErrors)
		fail(name, "unexpected number of XML errors");
}

void expect(std::string const& name, CvLeaderPersonalityInfo const& info, int first = -1, int second = -1)
{
	// Non-NULL exactly when at least one trait is set
	if (info.isAnyTrait() != (first >= 0))
		fail(name, "wrong any-trait state");
	for (int i = 0; i < NUM_TRAITS; i++)
	{
		if (info.hasTrait(i) != (i == first || i == second))
			fail(name, "wrong traits");
	}
}

int main(int argc, char** argv)
{
	std::string const which(argc > 1 ? argv[1] : "");
	Node empty("Traits");
	if (which == "absent")
	{
		CvLeaderPersonalityInfo fresh, child, parent;
		read(which, fresh, NULL);
		expect(which, fresh);
		read(which, fresh, &empty);
		expect(which, fresh);
		set(parent, AGGRESSIVE, PHILOSOPHICAL);
		inherit(child, parent);
		read(which, child, NULL);
		expect(which, child, AGGRESSIVE, PHILOSOPHICAL);
		// An empty list is a no-op, as for the other lists in the personality XML.
		read(which, child, &empty);
		expect(which, child, AGGRESSIVE, PHILOSOPHICAL);
		Node commentOnly("Traits");
		commentOnly.children.push_back(Node("#comment"));
		read(which, child, &commentOnly);
		expect(which, child, AGGRESSIVE, PHILOSOPHICAL);
	}
	else if (which == "replace")
	{
		CvLeaderPersonalityInfo fresh, child, parent;
		Node pair("Traits"), single("Traits"), mixed("Traits");
		pair.children.push_back(Node("#comment"));
		add(pair, "TRAIT_PHILOSOPHICAL", "1");
		pair.children.push_back(Node("#comment"));
		add(pair, "TRAIT_INDUSTRIOUS", "1");
		read(which, fresh, &pair);
		expect(which, fresh, PHILOSOPHICAL, INDUSTRIOUS);
		set(parent, AGGRESSIVE, PHILOSOPHICAL);
		inherit(child, parent);
		// Not merged: The parent's traits are gone, also the one that isn't mentioned.
		add(single, "TRAIT_CREATIVE", "1");
		read(which, child, &single);
		expect(which, child, CREATIVE);
		add(mixed, "TRAIT_AGGRESSIVE", "0");
		add(mixed, "TRAIT_INDUSTRIOUS", "1");
		read(which, child, &mixed);
		expect(which, child, INDUSTRIOUS);
		// Reading a list again starts over as well.
		read(which, child, &pair);
		expect(which, child, PHILOSOPHICAL, INDUSTRIOUS);
	}
	else if (which == "clear")
	{
		CvLeaderPersonalityInfo fresh, child, parent;
		Node zero("Traits"), zeros("Traits");
		add(zero, "TRAIT_CREATIVE", "0");
		read(which, fresh, &zero);
		expect(which, fresh);
		set(parent, AGGRESSIVE, PHILOSOPHICAL);
		inherit(child, parent);
		// Any listed trait that is 0 - not necessarily one of the parent's.
		read(which, child, &zero);
		expect(which, child);
		CvLeaderPersonalityInfo other;
		inherit(other, parent);
		add(zeros, "TRAIT_AGGRESSIVE", "0");
		add(zeros, "TRAIT_PHILOSOPHICAL", "0");
		read(which, other, &zeros);
		expect(which, other);
	}
	else if (which == "keys")
	{
		CvLeaderPersonalityInfo parent;
		set(parent, AGGRESSIVE, PHILOSOPHICAL);
		char const* const invalid[] = {
			"LEADER_ALEXANDER", // another info class, index within the traits
			"YIELD_FOOD", // global type
			"BUILDING_PALACE", // first index past the traits
			"UNIT_WARRIOR", // far out of bounds
			"TRAIT_MISSING", // unknown; dropped by the iterator
		};
		for (size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); i++)
		{
			CvLeaderPersonalityInfo child, fresh;
			inherit(child, parent);
			Node wrong("Traits");
			add(wrong, invalid[i], "1");
			// Reported and ignored - also as far as discarding the parent's list goes.
			read(which + " " + invalid[i], child, &wrong, 1);
			expect(which + " " + invalid[i], child, AGGRESSIVE, PHILOSOPHICAL);
			read(which + " " + invalid[i], fresh, &wrong, 1);
			expect(which + " " + invalid[i], fresh);
			add(wrong, "TRAIT_CREATIVE", "1");
			read(which + " " + invalid[i], child, &wrong, 1);
			expect(which + " " + invalid[i], child, CREATIVE);
		}
		// NONE is skipped silently by the iterator; can't be used for clearing.
		CvLeaderPersonalityInfo child;
		inherit(child, parent);
		Node none("Traits");
		add(none, "NONE", "0");
		read(which, child, &none);
		expect(which, child, AGGRESSIVE, PHILOSOPHICAL);
	}
	else if (which == "defaults")
	{
		Node traits("Traits");
		add(traits, "TRAIT_AGGRESSIVE", "1");
		CvLeaderPersonalityInfo defaults("LEADERPERSONALITY_DEFAULTS");
		read(which, defaults, &traits, 1);
		if (CvXMLLoadUtility::lastError.find("defaults type") == std::string::npos)
			fail(which, "expected the defaults diagnostic");
		expect(which, defaults);
		read(which, defaults, NULL);
		expect(which, defaults);
		// A defaults type copied from a named parent mustn't pass its traits on either.
		CvLeaderPersonalityInfo parent, copied("LEADERPERSONALITY_DEFAULTS");
		set(parent, AGGRESSIVE, PHILOSOPHICAL);
		inherit(copied, parent);
		read(which, copied, NULL);
		expect(which, copied);
		expect(which, parent, AGGRESSIVE, PHILOSOPHICAL);
	}
	else if (which == "copy")
	{
		CvLeaderPersonalityInfo parent, child, plain, plainChild;
		set(parent, PHILOSOPHICAL, INDUSTRIOUS);
		inherit(child, parent);
		expect(which, child, PHILOSOPHICAL, INDUSTRIOUS);
		if (child.m_pbTraits == parent.m_pbTraits)
			fail(which, "parent and child share one array");
		Node single("Traits"), zero("Traits");
		add(single, "TRAIT_CREATIVE", "1");
		read(which, child, &single);
		expect(which, child, CREATIVE);
		expect(which, parent, PHILOSOPHICAL, INDUSTRIOUS);
		add(zero, "TRAIT_PHILOSOPHICAL", "0");
		read(which, child, &zero);
		expect(which, child);
		expect(which, parent, PHILOSOPHICAL, INDUSTRIOUS);
		inherit(plainChild, plain);
		expect(which, plainChild);
	}
	else assert(false);
	std::cout << "Trait override XML case passed: " << which << std::endl;
}
'''

XML_CASES = ("absent", "replace", "clear", "keys", "defaults", "copy")


# ---------------------------------------------------------------------------
# Source extraction
# ---------------------------------------------------------------------------

def read_source(path):
    return path.read_text(encoding="latin-1")


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def function(source, signature):
    """The definition that starts with the given text at the start of a line."""
    match = re.search(r"^" + re.escape(signature) + r".*?^\}\n", source, re.M | re.S)
    assert match is not None, "no definition of " + signature
    return match.group(0)


def strip_comments(source):
    """Blank out comments, keep string literals and line structure."""
    out = []
    i, n = 0, len(source)
    while i < n:
        two = source[i:i + 2]
        if two == "//":
            end = source.find("\n", i)
            i = n if end < 0 else end
        elif two == "/*":
            end = source.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("\n" * source.count("\n", i, end))
            i = end
        elif source[i] in "\"'":
            quote = source[i]
            j = i + 1
            while j < n and source[j] != quote and source[j] != "\n":
                j += 2 if source[j] == "\\" else 1
            out.append(source[i:j + 1])
            i = j + 1
        else:
            out.append(source[i])
            i += 1
    return "".join(out)


def calls(source, name, owner):
    """(enclosing member function, call text) of each call of name, definitions excluded."""
    result = []
    headers = [(m.start(), m.group(1)) for m in
               re.finditer(r"^[^\s#/}{][^\n;]*\b" + owner + r"::(~?\w+)\(", source, re.M)]
    for match in re.finditer(r"(?<![\w:])" + name + r"\(([^()]*)\)", source):
        enclosing = None
        for start, function_name in headers:
            if start < match.start():
                enclosing = (start, function_name)
        assert enclosing is not None, "call of %s outside of any function" % name
        # (No closing brace of the function between its header and the call)
        assert re.search(r"^\}", source[enclosing[0]:match.start()], re.M) is None, \
            "call of %s outside of a %s function" % (name, owner)
        result.append((enclosing[1], "%s(%s)" % (name, match.group(1))))
    # (Would miss calls with nested parentheses otherwise)
    assert len(result) == len(re.findall(r"(?<![\w:])" + name + r"\(", source)), name
    return result


def in_order(text, *needles):
    position = -1
    for needle in needles:
        position = text.find(needle, position + 1)
        assert position >= 0, "missing or misplaced: " + needle


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def build_and_run(directory, name, code, cases, sanitize, cxx):
    path = Path(directory)
    source = path / (name + ".cpp")
    binary = path / name
    source.write_text(code, encoding="latin-1")
    flags = (["-fsanitize=" + sanitize, "-fno-sanitize-recover=all"] if sanitize else [])
    subprocess.run([cxx] + CXXFLAGS + flags + [str(source), "-o", str(binary)], check=True, cwd=directory)
    environment = os.environ.copy()
    environment.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    for case in cases:
        subprocess.run([str(binary), case], check=True, cwd=directory, env=environment)


def check_player(dll, directory, sanitize, cxx):
    player = read_source(dll / "CvPlayer.cpp")
    version = re.search(r"^\tuint const PLAYER_TRAITS_SAVE_VERSION = (\d+);", player, re.M)
    assert version is not None
    under_test = "uint const PLAYER_TRAITS_SAVE_VERSION = %s;\n" % version.group(1)
    for signature in ("void CvPlayer::getBaseTraits(", "bool CvPlayer::isPersonalityTraits(",
                      "void CvPlayer::updateTraits(", "void CvPlayer::setPersonalityType(",
                      "void CvPlayer::changeLeader(", "void CvPlayer::writeAppliedTraits(",
                      "void CvPlayer::readAppliedTraits("):
        under_test += function(player, signature)
    (Path(directory) / "player-under-test.inc").write_text(under_test, encoding="latin-1")
    build_and_run(directory, "player-fixture", PLAYER_STUBS + PLAYER_TESTS, PLAYER_CASES, sanitize, cxx)


def check_xml(dll, directory, sanitize, cxx):
    header = read_source(dll / "CvXMLLoadUtility.h")
    setup = read_source(dll / "CvXMLLoadUtilitySet.cpp")
    util = read_source(dll / "CvXMLLoadUtility.cpp")
    info = read_source(dll / "CvInfo_Civilization.cpp")
    declarations = section(header, "\tclass XMLTagPairIteratorBase", "\t/*\tadvc.enum: Load mapping")
    copy = re.search(r"^\ttemplate<typename T>\n\tvoid allocCopy\(.*?^\t\}\n", info, re.M | re.S)
    assert copy is not None
    under_test = (
        section(util, "bool CvXMLLoadUtility::SkipToNextVal()", "/*\tadvc: Looks up")
        + section(util, "int CvXMLLoadUtility::getGlobalEnumFromString(", "// advc: Cut from FindInInfoClass")
        + section(setup, "void CvXMLLoadUtility::XMLTagPairIteratorBase::setToParent()", "// Explicit instantiations")
        + copy.group(0)
        + function(info, "bool CvLeaderPersonalityInfo::hasTrait(")
        + function(info, "void CvLeaderPersonalityInfo::readTraits(")
    )
    path = Path(directory)
    (path / "iterator-declaration.inc").write_text(declarations, encoding="latin-1")
    (path / "xml-under-test.inc").write_text(under_test, encoding="latin-1")
    build_and_run(directory, "xml-fixture", XML_STUBS + XML_TESTS, XML_CASES, sanitize, cxx)


# ---------------------------------------------------------------------------
# Call sites and other properties of the source text
# ---------------------------------------------------------------------------

def check_text(dll):
    raw_player = read_source(dll / "CvPlayer.cpp")
    player = strip_comments(raw_player)

    # Traits get synced where a personality or leader is assigned - nowhere else.
    assert sorted(calls(player, "updateTraits", "CvPlayer")) == [
        ("changeLeader", "updateTraits()"),
        ("initOtherData", "updateTraits(true)"),
        ("setPersonalityType", "updateTraits()"),
    ], calls(player, "updateTraits", "CvPlayer")
    assert sorted(calls(player, "processTraits", "CvPlayer")) == [
        ("updateTraits", "processTraits(-1)"),
        ("updateTraits", "processTraits(1)"),
        ("updateTraits", "processTraits(1)"),
    ], calls(player, "processTraits", "CvPlayer")
    in_order(function(player, "bool CvPlayer::initOtherData("),
             "setAlive(true);", "changePersonalityType();", "updateTraits(true);", "return true;")
    in_order(function(player, "void CvPlayer::setPersonalityType("),
             "m_ePersonalityType = eNewValue;", "updateTraits();", "AI().AI_updatePersonality();")
    in_order(function(player, "void CvPlayer::changeLeader("),
             "GC.getInitCore().setLeader(getID(), eNewLeader);", "changePersonalityType();", "updateTraits();")
    # A change of control mustn't touch the traits.
    for signature in ("void CvPlayer::setIsHuman(", "void CvPlayer::setHumanDisabled(",
                      "void CvPlayer::updateHuman("):
        body = function(player, signature)
        assert "Traits(" not in body, signature
    in_order(function(player, "void CvPlayer::reset("), "m_bTraitsInit = false;", "m_abTraits.reset();")
    for path in sorted(dll.glob("*.cpp")) + sorted(dll.glob("*.h")):
        text = strip_comments(read_source(path))
        assert re.search(r"(\.|->)\s*(updateTraits|processTraits|isPersonalityTraits)\(", text) is None, path.name
        # Nor unqualified calls from derived classes. (UWAICache has an updateTraits of its own.)
        if path.name not in ("CvPlayer.cpp", "CvPlayer.h"):
            names = ("processTraits|isPersonalityTraits" if path.name.startswith("UWAICache.") else
                     "updateTraits|processTraits|isPersonalityTraits")
            assert re.search(r"(?<![\w:])(" + names + r")\(", text) is None, path.name
    header = strip_comments(read_source(dll / "CvPlayer.h"))
    assert "bool hasTrait(TraitTypes eTrait) const { return m_abTraits.get(eTrait); }" in header
    assert "ArrayEnumMap<TraitTypes,bool> m_abTraits;" in header and "bool m_bTraitsInit;" in header

    # The saved traits sit at the same place of the stream in read and write.
    assert re.search(r"^\tuint const LEADER_PERSONALITY_KEY_SAVE_VERSION = 25;$", raw_player, re.M)
    read = function(player, "void CvPlayer::read(")
    write = function(player, "void CvPlayer::write(")
    live = re.findall(r"^\tuiFlag\s*=\s*([^;]+);", write, re.M)
    assert len(live) == 1, live
    version = live[0].strip()
    if not version.isdigit():
        version = re.search(r"^\tuint const %s = (\d+);" % re.escape(version), raw_player, re.M).group(1)
    assert int(version) >= 26, version
    assert re.search(r"^\tuint const PLAYER_TRAITS_SAVE_VERSION = 26;", raw_player, re.M)
    assert re.search(r"pStream->Read\(\(int\*\)&m_eParent\);\s+updateTeamType\(\);\s+updateHuman\(\);\s+"
                     r"readAppliedTraits\(pStream, uiFlag\);\s+if \(uiFlag >= 16\)\s+\{\s+"
                     r"m_aiSeaPlotYield\.read\(pStream\);", read)
    assert re.search(r"pStream->Write\(m_eParent\);\s+writeAppliedTraits\(pStream\);\s+"
                     r"m_aiSeaPlotYield\.write\(pStream\);", write)
    assert read.count("readAppliedTraits(") == 1 and write.count("writeAppliedTraits(") == 1
    in_order(read, "pStream->Read(&m_bEverAlive);", "readAppliedTraits(pStream, uiFlag);",
             "if(!isAlive())", "hasTrait(eLoopTrait)")

    # The personality info owns its trait array.
    info = strip_comments(read_source(dll / "CvInfo_Civilization.cpp"))
    default_ctor = section(info, "CvLeaderPersonalityInfo::CvLeaderPersonalityInfo() :", "\n{}")
    in_order(default_ctor, "m_pbTraits(NULL),", "m_bInherited(false),")
    copy_ctor = function(info, "CvLeaderPersonalityInfo::CvLeaderPersonalityInfo(CvLeaderPersonalityInfo const& kOther)")
    in_order(copy_ctor, "m_pbTraits(NULL),", "m_bInherited(true)", "memcpy(&m_iWonderConstructRand,",
             "allocCopy(m_pbTraits, kOther.m_pbTraits, GC.getNumTraitInfos());")
    assert "SAFE_DELETE_ARRAY(m_pbTraits);" in function(info, "CvLeaderPersonalityInfo::~CvLeaderPersonalityInfo()")
    reader = function(info, "bool CvLeaderPersonalityInfo::read(CvXMLLoadUtility* pXML)")
    in_order(reader, '"ImprovementWeightModifiers"', "readTraits(kXML);", "#ifdef FASSERT_ENABLE", "return true;")
    assert reader.count("readTraits(") == 1
    # (Outside of the memcpy that the copy-ctor does from m_iWonderConstructRand on)
    info_header = strip_comments(read_source(dll / "CvInfo_Civilization.h"))
    personality = section(info_header, "class CvLeaderPersonalityInfo", "class CvLeaderHeadInfo")
    in_order(personality, "bool hasTrait(int i) const;", "protected:", "bool* m_pbTraits;",
             "bool m_bInherited;", "int m_iWonderConstructRand;")
    assert "m_pbTraits" not in read_source(dll / "UWAI.cpp")
    # The leader's own traits are read as before.
    assert 'pXML->SetVariableListTagPair(&m_pbTraits, "Traits", GC.getNumTraitInfos());' in \
        function(info, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)")

    # The AI's cached trait flags follow.
    in_order(function(strip_comments(read_source(dll / "UWAICache.cpp")), "void UWAICache::update("),
             "clear(true);", "updateTraits();", "updateWarUtility();")

    # Text about players goes by the traits in effect, text about leaders by the leader XML.
    text = strip_comments(read_source(dll / "CvGameTextMgr.cpp"))
    assert "getLeaderType()).hasTrait(" not in text
    assert "kPlayer.hasTrait(eLoopTrait)" in function(text, "void CvGameTextMgr::parsePlayerLeaderTraits(")
    assert "GC.getInfo(eLeader).hasTrait(eLoopTrait)" in function(text, "void CvGameTextMgr::parseLeaderTraits(")
    assert "GC.getInfo(eLeader).hasTrait(eLoopTrait)" in function(text, "void CvGameTextMgr::parseLeaderShortTraits(")
    assert "GET_PLAYER(ePlayer).hasTrait((TraitTypes)iTrait)" in function(text, "void CvGameTextMgr::parsePlayerTraits(")
    text_header = read_source(dll / "CvGameTextMgr.h")
    assert re.search(r"^\tDllExport void parseLeaderTraits\(", text_header, re.M)
    assert re.search(r"^\tvoid parsePlayerLeaderTraits\(", text_header, re.M)
    assert "GAMETEXT.parsePlayerLeaderTraits(szBuffer, kActivePlayer.getID());" in \
        function(strip_comments(read_source(dll / "CvDLLWidgetData.cpp")), "void CvDLLWidgetData::parseFlagHelp(")

    # Python
    assert '.def("parsePlayerLeaderTraits", &CyGameTextMgr::parsePlayerLeaderTraits,' in \
        read_source(dll / "CyGameTextMgrInterface.cpp")
    bindings = section(read_source(dll / "CyInfoInterface3.cpp"), '("CvLeaderPersonalityInfo")', '("CvProcessInfo")')
    assert '.def("hasTrait", &CvLeaderPersonalityInfo::hasTrait, "bool (int i)")' in bindings
    assert '.def("isAnyTrait", &CvLeaderPersonalityInfo::isAnyTrait, "bool ()")' in bindings
    in_order(function(read_source(dll / "CyPlayer.cpp"), "bool CyPlayer::hasTrait("),
             "if (iIndex < 0 || iIndex >= GC.getNumTraitInfos())", "return false;", "m_pPlayer->hasTrait(")
    in_order(function(read_source(dll / "CyCity.cpp"), "bool CyCity::hasTrait("),
             "if (iTrait < 0 || iTrait >= GC.getNumTraitInfos())", "return false;", "m_pCity->hasTrait(")
    screen = read_source(REPO / "Assets/Python/Screens/CvVictoryScreen.py")
    settings = section(screen, "\tdef showGameSettingsScreen(self):", "\n\tdef ")
    in_order(settings, "activePlayer = gc.getPlayer(self.iActivePlayer)",
             "CyGameTextMgr().parsePlayerLeaderTraits(activePlayer.getID(), True, False)",
             "for p in rivalsMet:",
             "CyGameTextMgr().parsePlayerLeaderTraits(p.getID(), True, False)",
             "for p in knownRivalsNotMet:",
             # Rivals not met: what the game setup has shown, i.e. the leader's traits.
             "CyGameTextMgr().parseLeaderTraits(p.getLeaderType(), eCiv, True, False)")
    assert screen.count("parsePlayerLeaderTraits(") == 2
    print("Trait override source text checks passed")


# ---------------------------------------------------------------------------
# Shipped XML and tools
# ---------------------------------------------------------------------------

def texts(node, path):
    return [child.text for child in node.findall(path)]


def set_traits(node):
    """Trait types that the element sets to 1; None if it has no Traits element."""
    traits = node.find("{*}Traits")
    if traits is None:
        return None
    return set(trait.findtext("{*}TraitType") for trait in traits.findall("{*}Trait")
               if trait.findtext("{*}bTrait") == "1")


def check_data():
    civilizations = REPO / "Assets/XML/Civilizations"
    trait_types = texts(ET.parse(civilizations / "CIV4TraitInfos.xml").getroot(), ".//{*}TraitInfo/{*}Type")
    assert "TRAIT_PHILOSOPHICAL" in trait_types and "TRAIT_INDUSTRIOUS" in trait_types
    leaders = {}
    for leader in ET.parse(civilizations / "CIV4LeaderHeadInfos.xml").getroot().iter():
        if leader.tag.endswith("}LeaderHeadInfo"):
            leaders[leader.findtext("{*}Type")] = leader
    listed = {}
    for key, leader in leaders.items():
        for entry in leader.findall("{*}Personalities/{*}Personality"):
            listed.setdefault(entry.findtext("{*}PersonalityType"), []).append(
                (key, int(entry.findtext("{*}iWeight"))))

    overrides = {}
    effective = {} # with inheritance from the parent
    header_tags = ("Type", "Description", "ParentPersonality")
    for personality in ET.parse(civilizations / "CIV4LeaderPersonalityInfos.xml").getroot().iter():
        if not personality.tag.endswith("}LeaderPersonalityInfo"):
            continue
        key = personality.findtext("{*}Type")
        children = [child.tag.split("}")[1] for child in personality]
        if personality.find("{*}Traits/{*}Trait") is not None:
            effective[key] = set_traits(personality)
        else:
            effective[key] = effective.get(personality.findtext("{*}ParentPersonality"), set())
        if effective[key]:
            # So that players can tell why a leader has different traits. (Not inherited.)
            assert personality.findtext("{*}Description"), key + " has Traits but no Description"
        if "Traits" not in children:
            continue
        # The schema only allows this position (sequence order).
        position = children.index("Traits")
        assert all(tag in header_tags for tag in children[:position]), key
        assert not any(tag in header_tags for tag in children[position + 1:]), key
        entries = personality.findall("{*}Traits/{*}Trait")
        assert all(entry.findtext("{*}TraitType") in trait_types for entry in entries), key
        assert all(entry.findtext("{*}bTrait") in ("0", "1") for entry in entries), key
        assert not key.endswith("_DEFAULTS") and key != "LEADERPERSONALITY_BARBARIAN", key
        if set_traits(personality):
            overrides[key] = set_traits(personality)
            # Traits only take effect for leaders that list the variant.
            assert key in listed, key + " sets Traits but no leader lists it"

    # The demo variant
    assert overrides.get("LEADERPERSONALITY_ALEXANDER_STATESMAN") == \
        set(("TRAIT_PHILOSOPHICAL", "TRAIT_INDUSTRIOUS")), overrides
    assert set_traits(leaders["LEADER_ALEXANDER"]) == set(("TRAIT_PHILOSOPHICAL", "TRAIT_AGGRESSIVE"))
    assert ("LEADER_ALEXANDER", 1) in listed["LEADERPERSONALITY_ALEXANDER_STATESMAN"]
    assert "LEADERPERSONALITY_ALEXANDER" not in overrides
    # Pericles can receive it through Random Personalities, but it isn't his own.
    assert [leader for leader, _ in listed["LEADERPERSONALITY_ALEXANDER_STATESMAN"]] == ["LEADER_ALEXANDER"]
    assert "LEADER_ALEXANDER" in texts(leaders["LEADER_PERICLES"],
                                       "{*}RandomPersonalityLeaders/{*}RandomPersonalityLeader/{*}LeaderType")
    # No leader starts out with this pair; makes the demo easy to spot.
    assert all(set_traits(leader) != overrides["LEADERPERSONALITY_ALEXANDER_STATESMAN"]
               for leader in leaders.values())

    # The authoring comment of the XML and of the migration tool are the same text.
    import SplitLeaderPersonalities
    shipped = (civilizations / "CIV4LeaderPersonalityInfos.xml").read_bytes().decode("latin-1")
    comment = section(shipped, "<!--", "<Civ4LeaderPersonalityInfos")
    assert comment == SplitLeaderPersonalities.PERSONALITY_FILE_COMMENT
    assert comment.count("--") == 2 and all(ord(c) < 128 for c in comment)
    assert "INSTEAD OF" in comment and "right after ParentPersonality" in comment

    # The authoring tool and the schema agree on where Traits goes.
    from uwai_compat.order import ORDER
    from uwai_compat.roster import FIELDS
    schema = (civilizations / "CIV4CivilizationsSchema.xml").read_bytes().decode("latin-1")
    record = section(schema, '<ElementType name="LeaderPersonalityInfo"', "</ElementType>")
    record = re.sub(r"<!--.*?-->", "", record, flags=re.S)
    elements = re.findall(r'<element type="(\w+)"', record)
    assert elements == [name for name in ORDER if name not in FIELDS]
    assert elements.index("Traits") == elements.index("ParentPersonality") + 1
    assert '<element type="Traits" minOccurs="0"/>' in record
    assert schema.index('<ElementType name="Traits"') < schema.index('<ElementType name="LeaderPersonalityInfo"')
    print("Trait override shipped data checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=REPO / "CvGameCoreDLL")
    parser.add_argument("--case", choices=("all", "player", "xml", "text", "data"), default="all")
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--sanitize", default="address,undefined")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="advciv-trait-override-") as directory:
        if args.case in ("all", "player"):
            check_player(args.source_dir, directory, args.sanitize, args.cxx)
        if args.case in ("all", "xml"):
            check_xml(args.source_dir, directory, args.sanitize, args.cxx)
    if args.case in ("all", "text"):
        check_text(args.source_dir)
    if args.case in ("all", "data"):
        check_data()


if __name__ == "__main__":
    main()
# XANA: 12-24-2026 Let personality variants override leader traits (Claude)
