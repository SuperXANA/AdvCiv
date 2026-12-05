"""Exercise the feature threshold reader and actual XML helper in C++03.

The parser cursor and info tables are stand-ins, using the pinned enum order
and trait IDs. This does not run the Civ IV executable or its XML validator.
"""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
DLL = ROOT / "CvGameCoreDLL"
MARKER = "// XANA: 11-29-2025 Leader Specific Dynamic Rank Diplomacy"
TAG = "ShareRelativeProgressCooperationAttitudeThreshold"
MEMBER = "m_i" + TAG


def section(contents, first, last):
    start = contents.index(first)
    return contents[start:contents.index(last, start)]


def function(contents, signature):
    start = contents.index(signature)
    return contents[start:contents.index("\n}", start) + 2]


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path, default=DLL / "CvInfo_Civilization.cpp")
parser.add_argument("--case", default="all")
args = parser.parse_args()
leader = args.source.read_text(encoding="utf-8")
get = (DLL / "CvXMLLoadUtilityGet.cpp").read_text(encoding="utf-8")
util = (DLL / "CvXMLLoadUtility.cpp").read_text(encoding="utf-8")
header = (DLL / "CvXMLLoadUtility.h").read_text(encoding="utf-8")
globals_cpp = (DLL / "CvGlobals.cpp").read_text(encoding="utf-8")
enums = (DLL / "CvEnums.h").read_text(encoding="utf-8")
reader = function(leader, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)")
block = next(b for b in reader.split(MARKER) if ('"' + TAG + '"') in b)
constructor = section(leader, "CvLeaderHeadInfo::CvLeaderHeadInfo()", "\n{}")
init = re.search(r"\b" + MEMBER + r"\([^)]*\)", constructor).group()
attitudes = re.findall(r"\bATTITUDE_[A-Z]+", section(enums, "ENUM_START(Attitude, ATTITUDE)",
                                                    "ENUM_END(Attitude, ATTITUDE)"))
assert attitudes[:3] == ["ATTITUDE_FURIOUS", "ATTITUDE_ANNOYED", "ATTITUDE_CAUTIOUS"]
root = ET.parse(ROOT / "Assets/XML/Civilizations/CIV4TraitInfos.xml").getroot()
traits = [n.text for c in root.iter() if c.tag.rsplit("}", 1)[-1] == "TraitInfo"
          for n in c if n.tag.rsplit("}", 1)[-1] == "Type"]
assert traits.index("TRAIT_AGGRESSIVE") == 1 and len(traits) > len(attitudes)
outside = len(attitudes)

STUB = r'''
#include <cassert>
#include <map>
#include <string>
#include <cstdio>

typedef char TCHAR;
struct CvString : std::string
{
	bool IsEmpty() const { return empty(); }
	operator char const*() const { return c_str(); }
};
enum AttitudeTypes { NO_ATTITUDE = -1, ATTITUDE_ENUMS, NUM_ATTITUDE_TYPES };
std::string const szAssertMsg("Missing XML child ");
int diagnostics, attitudeLookups;
#define FAssertMsg(condition, message) do { if (!(condition)) ++diagnostics; } while (false)
#define FErrorMsg(message) (++diagnostics)
#define FAssertInfoEnum(value) ((void)(value))

struct FXml
{
	char const* value;
	int depth;
	bool invalidType;
};
struct XmlInterface
{
	bool IsLastLocatedNodeCommentNode(FXml*) { return false; }
	bool NextSibling(FXml*) { return false; }
	bool SetToChildByTagName(FXml* xml, char const* key)
	{
		assert(xml->depth == 0 && std::string(key) == "THRESHOLD_TAG");
		if (xml->value == NULL) return false;
		++xml->depth;
		return true;
	}
	void SetToParent(FXml* xml) { assert(xml->depth == 1); --xml->depth; }
	bool GetLastNodeValue(FXml* xml, std::string& value)
	{
		assert(xml->depth == 1);
		if (xml->invalidType) return false;
		value = xml->value;
		return true;
	}
};
struct DLLInterface
{
	XmlInterface parser;
	XmlInterface* getXMLIFace() { return &parser; }
} dll;
DLLInterface* const gDLL = &dll;

struct CvAttitudeInfo
{
	char const* name;
	char const* getType() const { return name; }
};
char const* const attitudeNames[] = { ATTITUDE_NAMES };
struct CvGlobals
{
	typedef std::map<std::string, int> InfosMap;
	InfosMap m_infosMap;
	CvAttitudeInfo attitudes[NUM_ATTITUDE_TYPES];
	CvGlobals()
	{
		for (int i = 0; i < NUM_ATTITUDE_TYPES; ++i)
		{
			attitudes[i].name = attitudeNames[i];
			m_infosMap[attitudeNames[i]] = i;
		}
		TRAIT_IDS
	}
	int getInfoTypeForString(char const* type, bool hide = false, bool python = false) const;
	void handleUnknownTypeString(char const* type, bool hideAssert, bool) const
	{
		if (!hideAssert && std::string(type) != "NONE") ++diagnostics;
	}
	CvAttitudeInfo const& getInfo(AttitudeTypes type) const
	{
		assert(type >= 0 && type < NUM_ATTITUDE_TYPES);
		++attitudeLookups;
		return attitudes[type];
	}
} GC;

template<typename T> struct enum_traits { enum { is_enum = false }; };
class CvXMLLoadUtility
{
	struct State { bool bAssertMandatory; } state;
	State* m;
	FXml* m_pFXml;
	INFO_ID_HELPERS
public:
	CvXMLLoadUtility(FXml& xml, bool mandatory) : m(&state), m_pFXml(&xml)
	{
		m->bAssertMandatory = mandatory;
	}
	bool GetChildXmlValByName(std::string& r, TCHAR const* name, char const* dflt = NULL);
	bool SkipToNextVal();
	int FindInInfoClass(TCHAR const* szType, bool hideAssert = false);
	static int getGlobalEnumFromString(TCHAR const* type)
	{
		return GC.getInfoTypeForString(type);
	}
	void handleUnknownTypeString(TCHAR const* type)
	{
		if (std::string(type) != "NONE" && std::string(type) != "") ++diagnostics;
	}
	void SetGlobalTypeFromChildXmlVal(int& r, TCHAR const* name, bool infoType);
	SET_INFO_ID
};

class CvLeaderHeadInfo
{
public:
	int THRESHOLD_MEMBER;
	CvLeaderHeadInfo() : THRESHOLD_INIT {}
	void readSelected(CvXMLLoadUtility* pXML)
	{
		THRESHOLD_READ
	}
};
'''

CHECKS = r'''
int main(int argc, char** argv)
{
	std::string const chosen = (argc > 1 ? argv[1] : "all");
	struct Case
	{
		char const* name;
		int inherited;
		char const* token;
		bool badType;
		int expected;
		int expectedDiagnostics;
	};
	Case const cases[] = {
		{"default", NO_ATTITUDE, NULL, false, NO_ATTITUDE, 0},
		{"omitted", ATTITUDE_CAUTIOUS, NULL, false, ATTITUDE_CAUTIOUS, 0},
		{"omitted-zero", ATTITUDE_FURIOUS, NULL, false, ATTITUDE_FURIOUS, 0},
		{"empty", ATTITUDE_CAUTIOUS, "", false, ATTITUDE_CAUTIOUS, 0},
		{"explicit-none", ATTITUDE_CAUTIOUS, "NONE", false, NO_ATTITUDE, 0},
		{"wrong-type", ATTITUDE_CAUTIOUS, "X", true, ATTITUDE_CAUTIOUS, 1},
		{"wrong-category", ATTITUDE_CAUTIOUS, "TRAIT_AGGRESSIVE", false, NO_ATTITUDE, 1},
		{"out-of-range", ATTITUDE_CAUTIOUS, "OUTSIDE_TRAIT", false, NO_ATTITUDE, 1},
		{"unknown", ATTITUDE_CAUTIOUS, "ATTITUDE_NOT_FOUND", false, NO_ATTITUDE, 1},
		{"typed-zero", ATTITUDE_CAUTIOUS, "ATTITUDE_FURIOUS", false, ATTITUDE_FURIOUS, 0},
		{"typed-nonzero", ATTITUDE_FURIOUS, "ATTITUDE_FRIENDLY", false, ATTITUDE_FRIENDLY, 0},
	};
	int checked = 0;
	for (int strict = 0; strict <= 1; ++strict)
	for (unsigned int i = 0; i < sizeof(cases) / sizeof(*cases); ++i)
	{
		Case const& c = cases[i];
		if (chosen != "all" && chosen != c.name) continue;
		FXml xml = { c.token, 0, c.badType };
		CvXMLLoadUtility loader(xml, strict != 0);
		CvLeaderHeadInfo defaultInfo;
		assert(defaultInfo.THRESHOLD_MEMBER == NO_ATTITUDE);
		defaultInfo.THRESHOLD_MEMBER = c.inherited;
		CvLeaderHeadInfo leader(defaultInfo);
		diagnostics = 0;
		attitudeLookups = 0;
		leader.readSelected(&loader);
		if (leader.THRESHOLD_MEMBER != c.expected || diagnostics != c.expectedDiagnostics)
		{
			std::fprintf(stderr, "%s strict=%d: threshold=%d expected=%d diagnostics=%d expected=%d\n",
					c.name, strict, leader.THRESHOLD_MEMBER, c.expected, diagnostics, c.expectedDiagnostics);
			return 1;
		}
		assert(xml.depth == 0);
		if (std::string(c.name) == "out-of-range") assert(attitudeLookups == 0);
		++checked;
	}
	assert(checked > 0);
	std::printf("Threshold cases passed: %d\n", checked);
}
'''

generated = (
    STUB.replace("ATTITUDE_ENUMS", ", ".join(attitudes))
    .replace("ATTITUDE_NAMES", ", ".join('"' + x + '"' for x in attitudes))
    .replace("TRAIT_IDS", "\n\t\t".join(
        'm_infosMap["%s"] = %d;' % (name, i) for i, name in enumerate(traits)))
    .replace("INFO_ID_HELPERS", section(header, "template<typename T, bool bENUM = enum_traits<T>::is_enum>",
                                       " // </advc.006j>"))
    .replace("SET_INFO_ID", section(header, "template<typename T>\n\tvoid SetInfoIDFromChildXmlVal(",
                                    "\n\t// <advc.xmldefault>"))
    .replace("THRESHOLD_TAG", TAG).replace("THRESHOLD_MEMBER", MEMBER)
    .replace("THRESHOLD_INIT", init).replace("THRESHOLD_READ", block)
)
generated += "\n".join((
    function(globals_cpp, "int CvGlobals::getInfoTypeForString("),
    function(util, "int CvXMLLoadUtility::FindInInfoClass("),
    function(util, "bool CvXMLLoadUtility::SkipToNextVal("),
    function(get, "void assignDefault(std::string&"),
    function(get, "bool SafeGetLastNodeValue(FXml* pXml, std::string&"),
    function(get, "bool CvXMLLoadUtility::GetChildXmlValByName(std::string&"),
    function(get, "void CvXMLLoadUtility::SetGlobalTypeFromChildXmlVal("),
))
generated += CHECKS.replace("THRESHOLD_MEMBER", MEMBER).replace("OUTSIDE_TRAIT", traits[outside])

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory)
    cpp = path / "check.cpp"
    binary = path / "check"
    cpp.write_text(generated, encoding="utf-8")
    options = ["-std=c++03", "-fno-exceptions", "-pedantic-errors", "-Wall", "-Wextra", "-Werror"]
    if os.environ.get("DYNAMIC_RANK_DEFAULTS_SANITIZE") == "1":
        options.extend(["-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", "-no-pie"])
    subprocess.run([os.environ.get("CXX", "g++"), *options, str(cpp), "-o", str(binary)], check=True)
    raise SystemExit(subprocess.run([str(binary), args.case], check=False).returncode)
