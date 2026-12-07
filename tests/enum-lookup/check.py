#!/usr/bin/env python3
"""Compile the actual XANA enum proxy against a small C++03 globals fixture."""
import os
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[2]
header = (root / "CvGameCoreDLL/CvGlobals.h").read_text()
# XANA: 12-07-2026 Cover enum lookup against registered info (ChatGPT)
implementation = (root / "CvGameCoreDLL/CvGlobals.cpp").read_text()
marker = "// XANA: 12-07-2026 Check enum lookup against registered info (ChatGPT)"
validator = implementation.split(marker)[1] if marker in implementation else ""
macros = root / "CvGameCoreDLL/CvEnumMacros.h"
start = header.index("class CvEnumType\n{")
end = header.index("// XANA: 03-21-2026 Easy Enum Lookup", start)
proxy = header[start:end]
declaration = next(line.strip() for line in header.splitlines()
                   if "CvEnumType getEnumForString(" in line)
fixture = r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include "CvEnumMacros.h"
typedef std::string CvString;
#define DECLARE_ENUM(Name, Prefix) enum Name##Types { Name##TestNone = -1, Name##TestValue = 0, Name##TestMax = 31 };
DO_FOR_EACH_DYN_INFO_TYPE(DECLARE_ENUM)
DO_FOR_EACH_STATIC_INFO_TYPE(DECLARE_ENUM)
#undef DECLARE_ENUM
int assertionCount = 0;
bool hideAssertSeen = false;
#define FAssertMsg(condition, message) do { if (!(condition)) ++assertionCount; } while (false)
class CvEnumType;
struct TestInfo {
    const char* name;
    const char* getType() const { return name; }
};
#define DECLARE_INFO(Name, Prefix) typedef TestInfo Cv##Name##Info;
DO_FOR_EACH_DYN_INFO_TYPE(DECLARE_INFO)
DO_FOR_EACH_STATIC_INFO_TYPE(DECLARE_INFO)
#undef DECLARE_INFO
class CvGlobals {
    friend class CvEnumType;
#define DECLARE_INFO(Name, Prefix) std::vector<TestInfo*> m_pa##Name##Info;
    DO_FOR_EACH_DYN_INFO_TYPE(DECLARE_INFO)
    DO_FOR_EACH_STATIC_INFO_TYPE(DECLARE_INFO)
#undef DECLARE_INFO
public:
    CvGlobals() {
        static TestInfo warrior = {"UNIT_WARRIOR"};
        static TestInfo civic = {"CIVIC_POLICE_STATE"};
        static TestInfo voteSource = {"DIPLOVOTE_UN"};
        static TestInfo newConcept = {"CONCEPT_ESPIONAGE"};
        static TestInfo truCiv = {"TRU_AMERICA"};
        static TestInfo truLeader = {"TRU_ALEXANDER"};
        static TestInfo truBonus = {"TRU_COAL"};
        static TestInfo unitArt = {"UNIT_ARTSTYLE_TEST"};
        m_paUnitInfo.resize(18, &warrior);
        m_paCivicInfo.resize(24, &civic);
        m_paVoteSourceInfo.push_back(&voteSource);
        m_paNewConceptInfo.push_back(&newConcept);
        m_paTruCivInfo.push_back(&truCiv);
        m_paTruLeaderInfo.push_back(&truLeader);
        m_paTruBonusInfo.push_back(&truBonus);
        m_paUnitArtStyleInfo.push_back(&unitArt);
    }
    static CvGlobals const& getConstInstance() { static CvGlobals globals; return globals; }
    int getInfoTypeForString(char const* name, bool hideAssert) const {
        hideAssertSeen = hideAssert;
        if (std::strcmp(name, "UNIT_WARRIOR") == 0) return 17;
        if (std::strcmp(name, "CIVIC_POLICE_STATE") == 0) return 23;
        if (std::strcmp(name, "DIPLOVOTE_UN") == 0 ||
            std::strcmp(name, "CONCEPT_ESPIONAGE") == 0 ||
            std::strcmp(name, "TRU_AMERICA") == 0 ||
            std::strcmp(name, "TRU_ALEXANDER") == 0 ||
            std::strcmp(name, "TRU_COAL") == 0 ||
            std::strcmp(name, "UNIT_ARTSTYLE_TEST") == 0) return 0;
        return -1;
    }
    @DECLARATION@
};
@PROXY@
@VALIDATOR@
#define GC CvGlobals::getConstInstance()
int main() {
    UnitTypes copy = GET_ENUM("UNIT_WARRIOR");
    CivicTypes direct(GET_ENUM("CIVIC_POLICE_STATE"));
    assert(static_cast<int>(copy) == 17 && static_cast<int>(direct) == 23);
    CvEnumType temporary = GET_ENUM(std::string("UNIT_WARRIOR").c_str());
    std::string churn(1000, 'x');
    UnitTypes delayed = temporary;
    assert(static_cast<int>(delayed) == 17);
    std::string name("UNIT_WARRIOR");
    CvEnumType saved = GET_ENUM(name.c_str());
    name.assign("CIVIC_POLICE_STATE");
    UnitTypes preserved = saved;
    assert(static_cast<int>(preserved) == 17);
    UnitTypes missing = GET_ENUM_HIDE_ASSERT("UNIT_MISSING");
    assert(static_cast<int>(missing) == -1 && hideAssertSeen);
    // The actual baseline accepts NONE and empty optional XML names silently.
    int sentinelCases = 0;
#define CHECK_SENTINELS(Name, Prefix) { \
    Name##Types none = GET_ENUM("NONE"); \
    Name##Types empty = GET_ENUM(""); \
    Name##Types hidden = GET_ENUM_HIDE_ASSERT("NONE"); \
    assert(static_cast<int>(none) == -1 && static_cast<int>(empty) == -1 && static_cast<int>(hidden) == -1); \
    sentinelCases += 3; \
}
    DO_FOR_EACH_DYN_INFO_TYPE(CHECK_SENTINELS)
    DO_FOR_EACH_STATIC_INFO_TYPE(CHECK_SENTINELS)
#undef CHECK_SENTINELS
    assert(sentinelCases > 0 && assertionCount == 0);
    std::printf("%d typed sentinel conversions passed\n", sentinelCases);
    VoteSourceTypes voteSource = GET_ENUM("DIPLOVOTE_UN");
    NewConceptTypes newConcept = GET_ENUM("CONCEPT_ESPIONAGE");
    TruCivTypes truCiv = GET_ENUM("TRU_AMERICA");
    TruLeaderTypes truLeader = GET_ENUM("TRU_ALEXANDER");
    TruBonusTypes truBonus = GET_ENUM("TRU_COAL");
    assert(voteSource == 0 && newConcept == 0 && truCiv == 0 && truLeader == 0 && truBonus == 0);
    assert(assertionCount == 0);

    UnitTypes wrongIndex = GET_ENUM("CIVIC_POLICE_STATE");
    UnitTypes overlappingPrefix = GET_ENUM("UNIT_ARTSTYLE_TEST");
    TruCivTypes sharedPrefix = GET_ENUM("TRU_ALEXANDER");
    assert(static_cast<int>(wrongIndex) == 23 && overlappingPrefix == 0 && sharedPrefix == 0);
#ifdef FASSERT_ENABLE
    assert(assertionCount == 3);
#else
    assert(assertionCount == 0);
#endif
    return 0;
}
'''.replace("@DECLARATION@", declaration).replace("@PROXY@", proxy).replace("@VALIDATOR@", validator)
# XANA: 12-07-2026 Cover enum lookup against registered info (ChatGPT)
with tempfile.TemporaryDirectory() as temp:
    source = pathlib.Path(temp) / "enum_lookup.cpp"
    source.write_text(fixture)
    for assertions in (False, True):
        binary = pathlib.Path(temp) / ("assertions" if assertions else "release")
        command = ["g++", "-std=c++03", "-fno-exceptions", "-pedantic-errors", "-Wall", "-Wextra", "-Werror",
                   "-I", str(macros.parent), str(source), "-o", str(binary)]
        if os.environ.get("ENUM_LOOKUP_SANITIZE"):
            command[1:1] = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"]
        if assertions:
            command.insert(1, "-DFASSERT_ENABLE")
        subprocess.run(command, check=True)
        subprocess.run([str(binary)], check=True)
print("C++03 enum proxy checks passed with assertions disabled and enabled.")
