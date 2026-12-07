#!/usr/bin/env python3
"""Exercise the actual AdvCiv leader loaders and pair iterator in C++03."""

import argparse
from pathlib import Path
import subprocess
import tempfile


STUBS = r'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

typedef char TCHAR;
// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
#define FAssert(condition) assert(condition)
#define FAssertMsg(condition, message) assert(condition)
#define FErrorMsg(message) assert(false)
#define SAFE_DELETE_ARRAY(array) do { delete[] (array); (array) = NULL; } while (false)
enum { CONTACT_PEACE_TREATY, NUM_CONTACT_TYPES, MEMORY_TRADED_TECH_TO_US = 0 };
// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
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
struct Dll
{
	XmlInterface iface;
	XmlInterface* getXMLIFace() { return &iface; }
} dll;
Dll* gDLL = &dll;

template<typename T> struct enum_traits { static const bool is_enum = false; };
enum LeaderPersonalityTypes { BARBARIAN_PERSONALITY, ALEXANDER_PERSONALITY, STATESMAN, PERSONALITY_COUNT = 54 };
enum LeaderHeadTypes { BARBARIAN, ALEXANDER, PERICLES = 35, LEADER_COUNT = 53 };
struct TypeName
{
	TypeName() : type(NULL) {}
	char const* type;
	char const* getType() const { return type; }
};
struct Globals
{
	TypeName personalities[PERSONALITY_COUNT], leaders[LEADER_COUNT];
	Globals()
	{
		personalities[BARBARIAN_PERSONALITY].type = "LEADERPERSONALITY_BARBARIAN";
		personalities[ALEXANDER_PERSONALITY].type = "LEADERPERSONALITY_ALEXANDER";
		personalities[STATESMAN].type = "LEADERPERSONALITY_ALEXANDER_STATESMAN";
		leaders[BARBARIAN].type = "LEADER_BARBARIAN";
		leaders[ALEXANDER].type = "LEADER_ALEXANDER";
		leaders[PERICLES].type = "LEADER_PERICLES";
	}
	int getNumLeaderHeadInfos() const { return LEADER_COUNT; }
	int getNumLeaderPersonalityInfos() const { return PERSONALITY_COUNT; }
	int getNumEraInfos() const { return 0; }
	int getNumTraitInfos() const { return 0; }
	TypeName const& getInfo(LeaderHeadTypes i) const { return leaders[i]; }
	TypeName const& getInfo(LeaderPersonalityTypes i) const { return personalities[i]; }
	int getTypesEnum(char const* type, bool) const { return std::strcmp(type, "YIELD_FOOD") == 0 ? 0 : -1; }
	int getInfoTypeForString(char const* type, bool) const
	{
		// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
		if (std::strcmp(type, "CONTACT_PEACE_TREATY") == 0) return CONTACT_PEACE_TREATY;
		// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
		if (std::strcmp(type, "TRAIT_AGGRESSIVE") == 0) return 1;
		for (int i = 0; i < PERSONALITY_COUNT; i++)
			if (personalities[i].type && std::strcmp(type, personalities[i].type) == 0) return i;
		for (int i = 0; i < LEADER_COUNT; i++)
			if (leaders[i].type && std::strcmp(type, leaders[i].type) == 0) return i;
		return -1;
	}
	CvString getCurrentXMLFile() const { return CvString("CIV4LeaderHeadInfos.xml"); }
} GC;

struct CvXMLLoadUtility
{
	explicit CvXMLLoadUtility(FXml* p) : m_pFXml(p) {}
	FXml* m_pFXml;
	FXml* GetXML() { return m_pFXml; }
	bool SkipToNextVal();
	static int getGlobalEnumFromString(TCHAR const* szType);
	static int errors;
	static void handleUnknownTypeString(TCHAR const*) { ++errors; }
	static void reportError(char const*) { ++errors; }
	bool GetChildXmlVal(char* value)
	{
		if (!dll.iface.SetToChild(m_pFXml)) return false;
		std::strcpy(value, m_pFXml->current->value.c_str());
		return true;
	}
	bool GetNextXmlVal(int& value)
	{
		value = 0;
		if (!dll.iface.NextSibling(m_pFXml) || !SkipToNextVal()) return false;
		value = std::atoi(m_pFXml->current->value.c_str());
		return true;
	}
	bool GetNextXmlVal(char*) { return false; }
	void GetChildXmlValByName(CvString&, char const*, char const*) { assert(m_pFXml->parents.empty()); }
	void SetInfoIDFromChildXmlVal(int&, char const*) { assert(m_pFXml->parents.empty()); }
	void SetVariableListTagPair(bool**, char const*, int) { assert(m_pFXml->parents.empty()); }
	void SetVariableListTagPairForAudioScripts(int**, char const*, int = 0) { assert(m_pFXml->parents.empty()); }
#include "iterator-declaration.inc"
// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
	template<class T> void InitList(T** pptList, int iLength, T tDefault);
	void errorMessage(char const*) { assert(false); }
#include "list-loader.inc"
// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
};
int CvXMLLoadUtility::errors = 0;
// The Win32 build does not need separate storage for this constant, but GCC's pair does.
int const CvXMLLoadUtility::XMLTagPairIteratorBase::iNO_KEY;

struct Base
{
	bool read(CvXMLLoadUtility*) { return true; }
};
struct CvLeaderHeadInfo : Base
{
	typedef Base base_t;
	CvLeaderHeadInfo(char const* type = "LEADER_ALEXANDER") : m_szType(type) {}
	CvString m_szType, m_szArtDefineTag;
	int m_eFavoriteCivic, m_eFavoriteReligion;
	bool* m_pbTraits;
	int *m_piDiploPeaceIntroMusicScriptIds, *m_piDiploPeaceMusicScriptIds;
	int *m_piDiploWarIntroMusicScriptIds, *m_piDiploWarMusicScriptIds;
	std::vector<std::pair<LeaderPersonalityTypes,int> > m_aeiPersonalities;
	std::vector<std::pair<LeaderHeadTypes,int> > m_aeiRandomPersonalityLeaders;
	bool isDefaultsType() const { return m_szType == "LEADER_DEFAULTS"; }
	bool read(CvXMLLoadUtility* pXML);
	bool readPass2(CvXMLLoadUtility* pXML);
};
'''


CASES = r'''
void add(Node& list, char const* tag, char const* key, char const* weight)
{
	Node entry(tag);
	entry.children.push_back(Node("key", key));
	entry.children.push_back(Node("iWeight", weight));
	list.children.push_back(entry);
}

// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
bool isDefaultsType() { return false; }

int checkContactArrays(std::string const& scenario)
{
	bool const bHasRand = (scenario == "contact-both");
	bool const bHasDelay = (scenario != "contact-empty");
	Node root("LeaderPersonalityInfo"), rands("ContactRands"), delays("ContactDelays");
	if (bHasRand)
		add(rands, "ContactRand", "CONTACT_PEACE_TREATY", "6");
	if (bHasDelay)
		add(delays, "ContactDelay", "CONTACT_PEACE_TREATY", "9");
	root.children.push_back(rands);
	if (bHasDelay)
		root.children.push_back(delays);
	FXml xml(root);
	CvXMLLoadUtility reader(&xml);
	CvXMLLoadUtility* pXML = &reader;
	int* m_piContactRand = NULL;
	int* m_piContactDelay = NULL;
	int* m_piMemoryAttitudePercent = NULL;
#define FASSERT_ENABLE
#define FOR_EACH_ENUM(Contact) for (int eLoopContact = 0; eLoopContact < NUM_CONTACT_TYPES; eLoopContact++)
#include "personality-contact-read.inc"
#undef FOR_EACH_ENUM
#undef FASSERT_ENABLE
	assert(xml.current == &root && xml.parents.empty());
	assert(bHasRand ? m_piContactRand[CONTACT_PEACE_TREATY] == 6 : m_piContactRand == NULL);
	assert(bHasDelay ? m_piContactDelay[CONTACT_PEACE_TREATY] == 9 : m_piContactDelay == NULL);
	delete[] m_piContactRand;
	delete[] m_piContactDelay;
	std::cout << "Personality XML contact case passed: " << scenario << std::endl;
	return 0;
}
// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)

int main(int argc, char** argv)
{
	std::string scenario = argc > 1 ? argv[1] : "valid";
	// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
	if (scenario.compare(0, 8, "contact-") == 0)
		return checkContactArrays(scenario);
	// XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
	bool const bWrongOnly = scenario == "fallback" || scenario == "recovery";
	Node root("LeaderHeadInfo"), p("Personalities"), l("RandomPersonalityLeaders");
	if (scenario != "valid" && scenario != "empty")
	{
		char const* wrong = scenario == "global" ? "YIELD_FOOD" : "TRAIT_AGGRESSIVE";
		add(p, "Personality", wrong, "10");
		add(l, "RandomPersonalityLeader", wrong, "10");
	}
	if (!bWrongOnly && scenario != "empty")
	{
		p.children.push_back(Node("#comment"));
		add(p, "Personality", "LEADERPERSONALITY_ALEXANDER_STATESMAN", "2");
		add(l, "RandomPersonalityLeader", "LEADER_ALEXANDER", "0");
		add(l, "RandomPersonalityLeader", "LEADER_PERICLES", "3");
	}
	if (scenario != "empty")
	{
		root.children.push_back(p);
		root.children.push_back(l);
	}
	FXml xml(root);
	CvXMLLoadUtility reader(&xml);
	// Verify the original zero-arg contract remains available to unrelated callers.
	{
		CvXMLLoadUtility::XMLTagPairIterator<int> i(reader, "RandomPersonalityLeaders");
		assert((i.next().first >= 0) == (scenario != "empty"));
	}
	assert(xml.current == &root && xml.parents.empty());
	CvLeaderHeadInfo leader(scenario == "empty" ? "LEADER_DEFAULTS" : "LEADER_ALEXANDER");
	if (scenario == "fallback")
		leader.m_aeiPersonalities.push_back(std::make_pair(STATESMAN, 7));
	assert(leader.read(&reader));
	assert(leader.readPass2(&reader));
	assert(xml.current == &root && xml.parents.empty());
	int const iErrors = scenario == "recovery" ? 3 : (scenario == "valid" || scenario == "empty" ? 0 : 2);
	assert(CvXMLLoadUtility::errors == iErrors);
	if (scenario == "empty") assert(leader.m_aeiPersonalities.empty());
	else
	{
		assert(leader.m_aeiPersonalities.size() == 1);
		assert(leader.m_aeiPersonalities[0] == (scenario == "recovery" ?
				std::make_pair(BARBARIAN_PERSONALITY, 1) : std::make_pair(STATESMAN, scenario == "fallback" ? 7 : 2)));
	}
	if (bWrongOnly || scenario == "empty") assert(leader.m_aeiRandomPersonalityLeaders.empty());
	else
	{
		assert(leader.m_aeiRandomPersonalityLeaders.size() == 1);
		assert(leader.m_aeiRandomPersonalityLeaders[0] == std::make_pair(PERICLES, 3));
	}
	std::cout << "Personality XML key case passed: " << scenario << std::endl;
}
'''


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def main():
    # XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
    cases = ("valid", "trait", "global", "fallback", "recovery", "empty",
             "contact-empty", "contact-delay", "contact-both")
    # XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL")
    parser.add_argument("--case", choices=("all",) + cases, default="all")
    args = parser.parse_args()
    dll = args.source_dir
    header = (dll / "CvXMLLoadUtility.h").read_text(encoding="latin-1")
    setup = (dll / "CvXMLLoadUtilitySet.cpp").read_text(encoding="latin-1")
    util = (dll / "CvXMLLoadUtility.cpp").read_text(encoding="latin-1")
    leader = (dll / "CvInfo_Civilization.cpp").read_text(encoding="latin-1")
    declarations = section(header, "\tclass XMLTagPairIteratorBase", "\t/*\tadvc.enum: Load mapping")
    functions = (
        section(util, "bool CvXMLLoadUtility::SkipToNextVal()", "/*\tadvc: Looks up")
        + section(util, "int CvXMLLoadUtility::getGlobalEnumFromString(", "// advc: Cut from FindInInfoClass")
        + section(setup, "void CvXMLLoadUtility::XMLTagPairIteratorBase::setToParent()", "// Explicit instantiations")
        + section(leader, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)", "CvTraitInfo::CvTraitInfo()")
    )
    with tempfile.TemporaryDirectory(prefix="advciv-personality-xml-") as directory:
        path = Path(directory)
        (path / "iterator-declaration.inc").write_text(declarations, encoding="latin-1")
        # XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
        list_loader = section(header, "\ttemplate<typename T>\n\tvoid SetVariableListTagPair(", "\n\t// <advc.003t>\n")
        (path / "list-loader.inc").write_text(list_loader, encoding="latin-1")
        init_list = section(header, "template <class T>\nvoid CvXMLLoadUtility::InitList(", "/*\tadvc: All call locations")
        personality_read = section(leader, "bool CvLeaderPersonalityInfo::read(CvXMLLoadUtility* pXML)",
                                   "void CvLeaderPersonalityInfo::readInt")
        contact_arrays = section(personality_read, "\tpXML->SetVariableListTagPair(&m_piContactRand,", "\tpXML->SetVariableListTagPair(&m_piMemoryDecayRand,")
        contact_asserts = section(personality_read, "\t#ifdef FASSERT_ENABLE", "\treturn true;")
        (path / "personality-contact-read.inc").write_text(contact_arrays + contact_asserts, encoding="latin-1")
        functions += init_list
        # XANA: 12-07-2026 Exercise optional personality contact arrays (ChatGPT)
        (path / "fixture.cpp").write_text(STUBS + functions + CASES, encoding="latin-1")
        exe = path / "fixture"
        subprocess.run([
            "g++", "-std=c++03", "-pedantic-errors", "-fno-exceptions", "-Wall", "-Wextra",
            "-fsanitize=undefined", "-fno-sanitize-recover=undefined", str(path / "fixture.cpp"), "-o", str(exe),
        ], check=True)
        scenarios = cases if args.case == "all" else (args.case,)
        for scenario in scenarios:
            result = subprocess.run([str(exe), scenario], cwd=path, check=False)
            if result.returncode:
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
