"""Check the actual dynamic-rank scalar XML read path in C++03.

The fixture supplies an XML cursor and can run against an old source file to
reproduce the omission assertion. It does not execute Civ IV or validate XDR.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--source",
    type=Path,
    default=ROOT / "CvGameCoreDLL/CvInfo_Civilization.cpp",
)
args = parser.parse_args()
source = args.source.read_text(encoding="utf-8")
header = (ROOT / "CvGameCoreDLL/CvInfo_Civilization.h").read_text(encoding="utf-8")
loader = (ROOT / "CvGameCoreDLL/CvXMLLoadUtilityGet.cpp").read_text(encoding="utf-8")


def extract_function(contents, name, signature_prefix):
    start = contents.index(signature_prefix + name + "(")
    first_brace = contents.index("{", start)
    end = contents.index("\n}", first_brace) + 2
    return contents[start:end]


def local(tag):
    return tag.rsplit("}", 1)[-1]


fields = ["ShareRelativeProgressAttitude" + suffix
          for suffix in ("Change", "ChangeDivisor", "ChangeLimit")]
members = ["m_i" + field for field in fields]
tags = ["i" + field.replace("AttitudeChangeDivisor", "AttitudeDivisor")
        for field in fields]
calls = []
for member, tag in zip(members, tags):
    matches = re.findall(
        r'^\s*(GetChildXmlValByName\(' + re.escape(member) +
        r', "' + re.escape(tag) + r'"(?:, [^)]*)?\);)$',
        source, re.M,
    )
    assert len(matches) == 1
    calls.extend(matches)
constructor = source.split("CvLeaderHeadInfo::CvLeaderHeadInfo()", 1)[1].split("{", 1)[0]
init = re.findall(r"(m_iShareRelativeProgressAttitudeChange\w*\([^)]*\))", constructor)
assert len(calls) == len(init) == len(fields)
assert all(any(m + "(" in entry for entry in init) for m in members)
# The fixture only carries these fields, ordered by the extracted initializer
# list so the host's warning for the original layout ordering is out of scope.
field_decls = [re.search(r"\bint " + entry.split("(", 1)[0] + r";", header).group(0)
               for entry in init]
wrapper_decl = next(
    line.strip() for line in header.splitlines()
    if "static void GetChildXmlValByName(int& r," in line
)
wrapper = extract_function(source, "GetChildXmlValByName", "void CvLeaderHeadInfo::")
read_integer = extract_function(
    loader[loader.index("bool CvXMLLoadUtility::GetChildXmlValByName(int*"):],
    "GetChildXmlValByName", "bool CvXMLLoadUtility::"
)
assign_start = loader.index("template<class T>\nvoid assignDefault(")
assign_end = loader.index("\n}", assign_start) + 2
assign = loader[assign_start:assign_end]
value_start = loader.index("template<class T> // advc: template\nbool SafeGetLastNodeValue(")
value_end = loader.index("\n}", value_start) + 2
read_value = loader[value_start:value_end]

asset_root = ROOT / "Assets/XML/Civilizations"
leaders = [x for x in ET.parse(asset_root / "CIV4LeaderHeadInfos.xml").iter()
           if local(x.tag) == "LeaderHeadInfo"]
schema = ET.parse(asset_root / "CIV4CivilizationsSchema.xml")
assert leaders
assert all(local(x.tag) not in tags for leader in leaders for x in leader)
assert not set(tags).intersection(
    x.get(key) for x in schema.iter() for key in ("name", "type")
)

STUB = r"""
#include <cassert>
#include <climits>
#include <cstdio>
#include <string>

typedef char TCHAR;
const int MIN_INT = INT_MIN;
std::string const szAssertMsg("Missing XML child ");
int diagnostics = 0;
int missing = 0;
void recordError(const char* message)
{
    ++diagnostics;
    if (std::string(message).find(szAssertMsg) == 0)
        ++missing;
}
#define FErrorMsg(message) recordError(message)
#define FAssertMsg(condition, message) do { if (!(condition)) recordError(message); } while (false)
struct FXml
{
    enum Form { OMITTED, VALUE, EMPTY, WRONG_TYPE };
    FXml() : form(OMITTED), value(0), depth(0) {}
    Form form;
    int value;
    int depth;
    std::string tag;
};
struct XmlInterface
{
    bool SetToChildByTagName(FXml* xml, const char* tag)
    {
        assert(xml->depth == 0);
        if (xml->form == FXml::OMITTED || xml->tag != tag) return false;
        ++xml->depth;
        return true;
    }
    void SetToParent(FXml* xml)
    {
        assert(xml->depth == 1);
        --xml->depth;
    }
    int GetLastNodeTextSize(FXml* xml)
    {
        assert(xml->depth == 1);
        return xml->form == FXml::EMPTY ? 0 : 1;
    }
    bool GetLastNodeValue(FXml* xml, int* result)
    {
        assert(xml->depth == 1);
        if (xml->form != FXml::VALUE) return false;
        *result = xml->value;
        return true;
    }
};
struct DLL
{
    XmlInterface instance;
    XmlInterface* getXMLIFace() { return &instance; }
} dll;
DLL* const gDLL = &dll;
class CvXMLLoadUtility
{
    struct Data { bool bAssertMandatory; } state;
    Data* m;
    FXml* m_pFXml;
public:
    CvXMLLoadUtility(FXml& xml, bool mandatory) : m(&state), m_pFXml(&xml)
    {
        m->bAssertMandatory = mandatory;
    }
    bool GetChildXmlValByName(int* r, TCHAR const* szName, int iDefault);
    bool SkipToNextVal() { return true; }
};
"""
LEADER = r"""
class CvLeaderHeadInfo
{
    static CvXMLLoadUtility* m_pXML;
    WRAPPER_DECL
public:
    FIELD_DECLS
    CvLeaderHeadInfo() : INITIALIZERS {}
    void readSelected(CvXMLLoadUtility& xml)
    {
        m_pXML = &xml;
        CALLS
        m_pXML = NULL;
    }
};
CvXMLLoadUtility* CvLeaderHeadInfo::m_pXML = NULL;
"""
CHECKS = r"""
int main()
{
    int CvLeaderHeadInfo::* const members[] = { MEMBER_REFS };
    char const* const tags[] = { TAG_STRINGS };
    int const values[] = {0, -9, 7, INT_MAX, INT_MIN + 1};
    struct Case { FXml::Form form; int value; };
    Case const cases[] = {
        {FXml::OMITTED, 0},
        {FXml::VALUE, 0}, {FXml::VALUE, -12}, {FXml::VALUE, 26},
        {FXml::EMPTY, 0}, {FXml::WRONG_TYPE, 0}
    };
    int count = 0;
    for (int i = 0; i < LEADER_COUNT; ++i)
    {
        CvLeaderHeadInfo entry;
        FXml xml;
        CvXMLLoadUtility reader(xml, true);
        int const prior = diagnostics;
        entry.readSelected(reader);
        if (diagnostics != prior)
        {
            std::fprintf(stderr, "Omitted fields emitted %d diagnostics (%d mandatory)\n",
                    diagnostics - prior, missing);
            return 1;
        }
        for (unsigned int f = 0; f < sizeof(members) / sizeof(*members); ++f)
            assert(entry.*members[f] == 0);
        assert(xml.depth == 0);
        ++count;
    }
    for (int strict = 0; strict < 2; ++strict)
    for (unsigned int f = 0; f < sizeof(members) / sizeof(*members); ++f)
    for (unsigned int v = 0; v < sizeof(values) / sizeof(*values); ++v)
    for (unsigned int c = 0; c < sizeof(cases) / sizeof(*cases); ++c)
    {
        CvLeaderHeadInfo defaults;
        defaults.*members[f] = values[v];
        CvLeaderHeadInfo entry(defaults);
        FXml xml;
        xml.form = cases[c].form;
        xml.value = cases[c].value;
        xml.tag = tags[f];
        CvXMLLoadUtility reader(xml, strict != 0);
        int const prior = diagnostics;
        entry.readSelected(reader);
        assert(entry.*members[f] == (xml.form == FXml::VALUE ? xml.value : values[v]));
        assert(diagnostics - prior ==
                (xml.form == FXml::EMPTY || xml.form == FXml::WRONG_TYPE ? 1 : 0));
        assert(!missing && xml.depth == 0);
        for (unsigned int other = 0; other < sizeof(members) / sizeof(*members); ++other)
            if (other != f) assert(entry.*members[other] == 0);
        ++count;
    }
    std::printf("%d cases passed\n", count);
}
"""
generated = STUB + "\n".join([assign, read_value, read_integer])
generated += (
    LEADER.replace("WRAPPER_DECL", wrapper_decl)
    .replace("FIELD_DECLS", "\n".join(field_decls))
    .replace("INITIALIZERS", ", ".join(init))
    .replace("CALLS", "\n".join(calls))
)
generated += wrapper
generated += (
    CHECKS.replace("MEMBER_REFS", ", ".join("&CvLeaderHeadInfo::" + m for m in members))
    .replace("TAG_STRINGS", ", ".join('"' + t + '"' for t in tags))
    .replace("LEADER_COUNT", str(len(leaders)))
)

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "check.cpp"
    binary = Path(tmp) / "check"
    cpp.write_text(generated, encoding="utf-8")
    opts = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic"]
    if os.environ.get("DYNAMIC_RANK_DEFAULTS_SANITIZE") == "1":
        opts.extend(("-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-no-pie"))
    subprocess.run([os.environ.get("CXX", "g++"), *opts, str(cpp), "-o", str(binary)],
                   check=True)
    subprocess.run([str(binary)], check=True)
