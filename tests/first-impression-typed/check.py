"""Exercise the actual First Impression XML passes with Civ4 XML stand-ins."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path,
                    default=ROOT / "CvGameCoreDLL/CvInfo_Civilization.cpp")
parser.add_argument("--expect-original-alias", action="store_true")
parser.add_argument("--verify-assets", action="store_true")
args = parser.parse_args()


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for end in range(opening, len(source)):
        depth += (source[end] == "{") - (source[end] == "}")
        if depth == 0:
            return source[start:end + 1]
    raise ValueError("unclosed body for " + signature)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def children(node, tag):
    return [x for x in node if local(x.tag) == tag]


if args.verify_assets:
    raw = ROOT / "XML/Civilizations"
    installed = ROOT / "Assets/XML/Civilizations"

    def read_pair(root, leader, field):
        keys = children(field, "Type")
        values = children(field, "iFirstImpressionAttitudeChange")
        assert len(keys) == len(values) == 1, leader
        assert keys[0].text in root, (leader, keys[0].text)
        return int(values[0].text)

    def records(path):
        return [x for x in ET.parse(path / "CIV4LeaderHeadInfos.xml").iter()
                if local(x.tag) == "LeaderHeadInfo"]

    supplied = records(raw)
    party = {children(x, "Type")[0].text for x in supplied}
    assert len(party) == len(supplied)
    pairs = [read_pair(party, children(x, "Type")[0].text, pair)
             for x in supplied for group in children(x, "FirstImpressionChanges")
             for pair in children(group, "FirstImpressionChange")]
    assert set(pairs) == {-2, -1, 1, 2}
    main = records(installed)
    assert not any(children(x, "FirstImpressionChanges") for x in main)
    # XANA: 12-07-2026 Check optional First Impression XDR child (ChatGPT)
    # XANA: 12-08-2026 Check the installed First Impression XDR declarations (ChatGPT)
    for directory in (raw, installed):
        leader_xml = ET.parse(directory / "CIV4LeaderHeadInfos.xml").getroot()
        assert leader_xml.tag == "{x-schema:CIV4CivilizationsSchema.xml}Civ4LeaderHeadInfos", directory
        schema = ET.parse(directory / "CIV4CivilizationsSchema.xml").getroot()
        types = {item.attrib["name"]: item for item in children(schema, "ElementType")}
        assert "FirstImpressionChanges" in types, directory
        group_type = types["FirstImpressionChanges"]
        assert "minOccurs" not in group_type.attrib, directory
        row, = children(group_type, "element")
        assert row.attrib == {"type": "FirstImpressionChange", "minOccurs": "0",
                              "maxOccurs": "*"}, directory
        pair = children(types["FirstImpressionChange"], "element")
        assert [item.attrib["type"] for item in pair] == [
            "Type", "iFirstImpressionAttitudeChange"], directory
        value_type = types["iFirstImpressionAttitudeChange"]
        assert value_type.attrib["{urn:schemas-microsoft-com:datatypes}type"] == "int", directory
        leader_fields = children(types["LeaderHeadInfo"], "element")
        group, = [item for item in leader_fields if item.attrib["type"] == "FirstImpressionChanges"]
        assert group.attrib.get("minOccurs") == "0", directory
        assert [item.attrib["type"] for item in leader_fields[-2:]] == [
            "DiplomacyMusicWar", "FirstImpressionChanges"], directory
    # XANA: 12-08-2026 Check the installed First Impression XDR declarations (ChatGPT)
    group_counts = [len(children(x, "FirstImpressionChanges")) for x in supplied]
    assert max(group_counts) == 1 and 0 in group_counts
    print("%d authored leaders omit the optional FirstImpressionChanges list" % group_counts.count(0))
    # XANA: 12-07-2026 Check optional First Impression XDR child (ChatGPT)
    print("%d retained source leaders, %d canonical pairs, %d installed leaders without these lists"
          % (len(supplied), len(pairs), len(main)))


STUB = r"""
#include <cassert>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <string>
#include <utility>
#include <vector>
typedef char TCHAR;
typedef std::string CvString;
// XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
static int diagnostics = 0;
#ifdef FASSERT_ENABLE
#define FAssertMsg(expr, msg) do { if (!(expr)) ++diagnostics; } while (false)
#define EXPECT_DIAGNOSTICS(n) assert(diagnostics == (n))
#else
#define FAssertMsg(expr, msg) ((void)0)
#define EXPECT_DIAGNOSTICS(n) assert(diagnostics == 0)
#endif
// XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
#define SAFE_DELETE(p) do { delete (p); (p) = NULL; } while (false)

// XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
enum { LEADER_TEST_SLOTS = 149 };
enum LeaderHeadTypes { LEADER_ZERO, LEADER_ONE, LEADER_TWO, LEADER_FIXTURE_LAST = LEADER_TEST_SLOTS - 1 };
struct Leader { std::string type; char const* getType() const { return type.c_str(); } };
// XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
struct Globals
{
    // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    Leader leaders[LEADER_TEST_SLOTS];
    // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    int count, typeReads;
    Globals() : count(3), typeReads(0)
    {
        leaders[0].type = "LEADER_ZERO";
        leaders[1].type = "LEADER_ONE";
        leaders[2].type = "LEADER_TWO";
    }
    int getNumLeaderHeadInfos() const { return count; }
    int getInfoTypeForString(char const* type, bool) const
    {
        if (std::strcmp(type, "TECH_MEDITATION") == 0)
            return 1;
        for (int i = 0; i < count; ++i)
            // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
            if (leaders[i].type == type)
            // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
                return i;
        return -1;
    }
    Leader const& getInfo(LeaderHeadTypes eLeader)
    {
        assert(eLeader >= 0 && eLeader < count);
        ++typeReads;
        return leaders[eLeader];
    }
} GC;

struct Row
{
    char const* type;
    int delta;
    bool goodDelta, comment;
    Row(char const* key, int value, bool good = true, bool c = false)
        : type(key), delta(value), goodDelta(good), comment(c) {}
};

struct FXml
{
    bool present;
    int level;
    std::size_t index;
    std::vector<Row> rows;
    FXml(bool b = true) : present(b), level(0), index(0) {}
};

struct CvDLLXmlIFaceBase
{
    bool SetToChildByTagName(FXml* xml, char const* tag)
    {
        assert(xml->level == 0 && std::strcmp(tag, "FirstImpressionChanges") == 0);
        if (!xml->present)
            return false;
        xml->level = 1;
        return true;
    }
    bool SetToChild(FXml* xml)
    {
        assert(xml->level == 1);
        if (xml->rows.empty())
            return false;
        xml->index = 0;
        xml->level = 2;
        return true;
    }
    bool NextSibling(FXml* xml)
    {
        assert(xml->level == 2 && xml->index < xml->rows.size());
        if (xml->index + 1 == xml->rows.size())
            return false;
        ++xml->index;
        return true;
    }
    void SetToParent(FXml* xml)
    {
        assert(xml->level > 0);
        --xml->level;
    }
};

struct DLL
{
    CvDLLXmlIFaceBase iface;
    CvDLLXmlIFaceBase* getXMLIFace() { return &iface; }
} dll, *gDLL = &dll;

class CvXMLLoadUtility
{
    FXml& xml;
public:
    CvXMLLoadUtility(FXml& x) : xml(x) {}
    FXml* GetXML() { return &xml; }
    bool SkipToNextVal()
    {
        assert(xml.level == 2);
        while (xml.rows[xml.index].comment)
        {
            if (!dll.iface.NextSibling(&xml))
                return false;
        }
        return true;
    }
    bool GetChildXmlValByName(CvString& key, char const* tag, char const*)
    {
        assert(xml.level == 2 && std::strcmp(tag, "Type") == 0);
        Row const& row = xml.rows[xml.index];
        if (!row.type)
            return false;
        key = row.type;
        return true;
    }
    bool GetChildXmlValByName(int* value, char const* tag, int fallback)
    {
        assert(xml.level == 2 && std::strcmp(tag, "iFirstImpressionAttitudeChange") == 0);
        Row const& row = xml.rows[xml.index];
        *value = row.goodDelta ? row.delta : fallback;
        return row.goodDelta;
    }
    template<class T> void InitList(T **ppList, int iListLen, T val = 0);
    void SetVariableListTagPair(int** out, char const* root, int count)
    {
        // Old call's in-range behavior only. The control does not model or
        // execute unchecked access, and never runs malformed-range input.
        assert(count == 3 && std::strcmp(root, "FirstImpressionChanges") == 0);
        for (std::size_t i = 0; i < xml.rows.size(); ++i)
        {
            Row const& row = xml.rows[i];
            assert(row.type && row.goodDelta && !row.comment);
            int const idx = GC.getInfoTypeForString(row.type, true);
            assert(idx >= 0 && idx < count);
            InitList(out, count);
            (*out)[idx] = row.delta;
        }
    }
};
struct CvLeaderHeadInfo
{
    int* m_piFirstImpressionModifier;
    // XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)
    @PENDING_MEMBERS@
    CvLeaderHeadInfo() : m_piFirstImpressionModifier(NULL) @PENDING_NULL@ {}
    CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther)
        : m_piFirstImpressionModifier(NULL) @PENDING_COPY@
    {
        (void)kOther;
        @COPY_BODY@
    }
    ~CvLeaderHeadInfo()
    {
        delete[] m_piFirstImpressionModifier;
        @DELETE_BODY@
    }
    void readPassOne(FXml& x)
    {
        CvXMLLoadUtility reader(x);
        @READ_ROWS@
        assert(x.level == 0);
    }
    void resolve(FXml& x)
    {
        CvXMLLoadUtility reader(x);
        assert(readPass2(&reader));
        assert(x.level == 0);
    }
    // XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)
    bool readPass2(CvXMLLoadUtility*);
    int get(int i) const { return m_piFirstImpressionModifier ? m_piFirstImpressionModifier[i] : 0; }
    void read(FXml& x)
    {
        // XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)
        readPassOne(x);
        resolve(x);
        // XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)
    }
};
"""

# XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)
DEFERRED_DRIVER = r"""
void checkDeferredLoading()
{
    FXml original, module;
    original.rows.push_back(Row("LEADER_ZERO", -7));
    module.rows.push_back(Row("LEADER_ONE", 5));
    CvLeaderHeadInfo* leader = new CvLeaderHeadInfo;
    leader->readPassOne(original);
    delete leader; // Current generic loader replaces the complete record.
    leader = new CvLeaderHeadInfo;
    leader->readPassOne(module);
    leader->resolve(original); // Earlier XML nodes dispatch to the final object.
    leader->resolve(module);
    assert(leader->get(0) == 0 && leader->get(1) == 5);
    delete leader;

    FXml defaults, omitted(false), cleared;
    defaults.rows.push_back(Row("LEADER_TWO", -6));
    cleared.rows.push_back(Row("LEADER_TWO", 0));
    int const reads = GC.typeReads;
    GC.count = 0; // No target is registered yet, including the forward reference.
    CvLeaderHeadInfo* plain;
    CvLeaderHeadInfo* overridden;
    {
        CvLeaderHeadInfo defaultsRecord;
        defaultsRecord.readPassOne(defaults);
        plain = new CvLeaderHeadInfo(defaultsRecord);
        overridden = new CvLeaderHeadInfo(defaultsRecord);
        plain->readPassOne(omitted);
        overridden->readPassOne(cleared);
    } // The loader discards the defaults record after its final pass-one call.
    assert(GC.typeReads == reads);
    GC.count = 3;
    plain->resolve(omitted);
    overridden->resolve(cleared);
    assert(plain->get(2) == -6 && overridden->get(2) == 0);
    delete plain;
    delete overridden;
}
"""
# XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)

DRIVER = r"""
// XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
void checkLargeLeaderRegistry()
{
    FXml x;
    GC.count = LEADER_TEST_SLOTS;
    for (int i = 0; i < GC.count; ++i)
    {
        char type[32];
        std::sprintf(type, "LEADER_FIXTURE_%d", i);
        GC.leaders[i].type = type;
        x.rows.push_back(Row(GC.leaders[i].getType(), i - 74));
    }
    CvLeaderHeadInfo entry;
    entry.read(x);
    for (int i = 0; i < GC.count; ++i)
        assert(entry.get(i) == i - 74);
    std::puts("All 149 First Impression slots preserve their signed values");
}
// XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)

int main()
{
    {
        CvLeaderHeadInfo entry;
        FXml x;
        x.rows.push_back(Row("TECH_MEDITATION", -7));
        entry.read(x);
        if (EXPECT_ALIAS)
        {
            assert(entry.get(1) == -7);
            std::puts("Original generic lookup aliases an in-range tech key to a leader");
            return 0;
        }
        assert(entry.m_piFirstImpressionModifier == NULL && entry.get(1) == 0);
        // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
        EXPECT_DIAGNOSTICS(1);
        // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    }
    {
        CvLeaderHeadInfo entry;
        FXml missing(false), empty;
        entry.read(missing);
        entry.read(empty);
        assert(entry.m_piFirstImpressionModifier == NULL);
        FXml zero;
        zero.rows.push_back(Row("LEADER_ZERO", 0));
        zero.rows.push_back(Row("NONE", -7));
        zero.rows.push_back(Row("", 8));
        entry.read(zero);
        assert(entry.m_piFirstImpressionModifier == NULL);
        // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
        EXPECT_DIAGNOSTICS(1);
        // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    }
    {
        CvLeaderHeadInfo entry;
        FXml original;
        original.rows.push_back(Row("LEADER_ZERO", 4));
        original.rows.push_back(Row("LEADER_ONE", -8));
        original.rows.push_back(Row("LEADER_TWO", 2));
        original.rows.push_back(Row("LEADER_TWO", -3));
        entry.read(original);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == -3);
        int* const owned = entry.m_piFirstImpressionModifier;
        FXml next;
        next.rows.push_back(Row("TECH_MEDITATION", 23));
        next.rows.push_back(Row(NULL, 6));
        next.rows.push_back(Row("DOES_NOT_EXIST", 11));
        next.rows.push_back(Row("LEADER_ONE", 0, false));
        next.rows.push_back(Row(NULL, 0, false, true));
        next.rows.push_back(Row("LEADER_TWO", 0));
        next.rows.push_back(Row(NULL, 0, false, true));
        entry.read(next);
        assert(entry.m_piFirstImpressionModifier == owned);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == 0);
        // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
        EXPECT_DIAGNOSTICS(5);
        // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
        FXml missing(false);
        entry.read(missing);
        assert(entry.m_piFirstImpressionModifier == owned);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == 0);
    }
    {
        CvLeaderHeadInfo entry;
        FXml inactive;
        inactive.rows.push_back(Row("LEADER_ONE", 1));
        GC.count = 0;
        int const reads = GC.typeReads;
        entry.read(inactive);
        assert(entry.m_piFirstImpressionModifier == NULL && GC.typeReads == reads);
        GC.count = 3;
    }
    @CHECK_DEFERRED@
    // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    checkLargeLeaderRegistry();
    // XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    std::puts("First-impression typed reads, default/override behavior and cursor checks passed");
}
"""

source = args.source.read_text()
header_path = ROOT / "CvGameCoreDLL/CvXMLLoadUtility.h"
if not header_path.is_file():
    header_path = ROOT / "original/CvXMLLoadUtility.h"
header = header_path.read_text()
initlist = function(header, "template <class T>\nvoid CvXMLLoadUtility::InitList")
reader = function(source, "bool CvLeaderHeadInfo::readPass2(CvXMLLoadUtility* pXML)")
# XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)
pass_one_signature = "void CvLeaderHeadInfo::readFirstImpressionChanges(CvXMLLoadUtility* pXML)"
deferred = pass_one_signature in source
tokens = ("PENDING_MEMBERS", "PENDING_NULL", "PENDING_COPY", "COPY_BODY", "DELETE_BODY", "READ_ROWS")
stubs = [""] * len(tokens)
extra_driver = "" if args.expect_original_alias else DEFERRED_DRIVER
check_deferred = "" if args.expect_original_alias else "checkDeferredLoading();"
if deferred:
    marker = "// XANA: 12-07-2026 Preserve First Impression XML defaults and modular replacements (ChatGPT)"
    info_header = (ROOT / "CvGameCoreDLL/CvInfo_Civilization.h").read_text()
    member_start = info_header.index(marker)
    declarations = info_header[member_start:].split(marker, 2)[1]
    assert "readFirstImpressionChanges(pXML);" in function(source, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)")
    stubs = [
        declarations,
        ", m_pFirstImpressionChanges(NULL)",
        ", m_pFirstImpressionChanges(kOther.m_pFirstImpressionChanges)",
        function(source, "CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther)").split(marker, 2)[1],
        function(source, "CvLeaderHeadInfo::~CvLeaderHeadInfo()").split(marker, 2)[1],
        "readFirstImpressionChanges(&reader);",
    ]
    reader = function(source, pass_one_signature) + "\n" + reader
for token, stub in zip(tokens, stubs):
    STUB = STUB.replace(f"@{token}@", stub)
DRIVER = DRIVER.replace("@CHECK_DEFERRED@", check_deferred)
# XANA: 12-07-2026 Exercise First Impression default and module loading (ChatGPT)

with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "check.cpp"
    binary = Path(tmp) / "check"
    cpp.write_text(STUB + "\n" + initlist + "\n" + reader + "\n" + extra_driver +
                   DRIVER.replace("EXPECT_ALIAS", "true" if args.expect_original_alias else "false"))
    opts = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic-errors"]
    if os.environ.get("FIRST_IMPRESSION_SANITIZE", "1") == "1":
        opts += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    # XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
    for flags in ([], ["-DFASSERT_ENABLE"]):
        print("FASSERT_ENABLE " + ("on" if flags else "off"), flush=True)
        subprocess.run([os.environ.get("CXX", "g++"), *opts, *flags, str(cpp), "-o", str(binary)],
                       check=True)
        subprocess.run([str(binary)], check=True)
    # XANA: 12-07-2026 Check First Impression with assertions and 149 leader slots (ChatGPT)
