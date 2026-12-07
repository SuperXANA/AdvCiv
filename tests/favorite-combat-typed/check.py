"""Exercise the actual favorite unit-combat parser block with Civ4 XML stand-ins."""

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

    def read_pair(leader, field):
        keys = children(field, "UnitCombatType")
        values = children(field, "iFavoriteUnitCombatWeight")
        assert len(keys) == len(values) == 1, leader
        assert keys[0].text.startswith("UNITCOMBAT_"), (leader, keys[0].text)
        return (keys[0].text, int(values[0].text))

    def records(path):
        return [x for x in ET.parse(path / "CIV4LeaderHeadInfos.xml").iter()
                if local(x.tag) == "LeaderHeadInfo"]

    supplied = records(raw)
    pairs = [read_pair(children(x, "Type")[0].text, pair)
             for x in supplied for group in children(x, "FavoriteUnitCombats")
             for pair in children(group, "FavoriteUnitCombat")]
    assert len(pairs) == 28 and {v for k, v in pairs} == {200, 500, 1000}
    main = records(installed)
    assert not any(children(x, "FavoriteUnitCombats") for x in main)

    # XANA: 12-07-2026 Enable Favorite Unit Combat in the installed schema (ChatGPT)
    def favorite_declarations(path):
        schema = ET.parse(path / "CIV4CivilizationsSchema.xml").getroot()
        definitions = {node.get("name"): node for node in children(schema, "ElementType")}
        leader_elements = children(definitions["LeaderHeadInfo"], "element")
        assert leader_elements[-2].get("type") == "DiplomacyMusicWar"
        assert leader_elements[-1].attrib == {"type": "FavoriteUnitCombats", "minOccurs": "0"}
        return [(definitions[name].attrib, [child.attrib for child in definitions[name]])
                for name in ("UnitCombatType", "iFavoriteUnitCombatWeight",
                             "FavoriteUnitCombat", "FavoriteUnitCombats")]

    assert favorite_declarations(installed) == favorite_declarations(raw)
    print("%d retained source records, %d authored pairs in %d unit-combat categories, "
          "%d baseline-derived Assets records without these lists, matching schema declarations"
          % (len(supplied), len(pairs), len({k for k, v in pairs}), len(main)))
    # XANA: 12-07-2026 Enable Favorite Unit Combat in the installed schema (ChatGPT)


STUB = r"""
#include <cassert>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
typedef char TCHAR;
typedef std::string CvString;
static int diagnostics = 0;
#define FAssertMsg(expr, msg) do { if (!(expr)) ++diagnostics; } while (false)

enum UnitCombatTypes { UNITCOMBAT_ZERO, UNITCOMBAT_ONE, UNITCOMBAT_TWO };
struct Leader { char const* type; char const* getType() const { return type; } };
struct Globals
{
    Leader leaders[3];
    int count, typeReads;
    Globals() : count(3), typeReads(0)
    {
        leaders[0].type = "UNITCOMBAT_ZERO";
        leaders[1].type = "UNITCOMBAT_ONE";
        leaders[2].type = "UNITCOMBAT_TWO";
    }
    int getNumUnitCombatInfos() const { return count; }
    int getInfoTypeForString(char const* type, bool) const
    {
        if (std::strcmp(type, "TECH_MEDITATION") == 0)
            return 1;
        if (std::strcmp(type, "OUTSIDE_COMBAT_RANGE") == 0)
            return 999;
        for (int i = 0; i < count; ++i)
            if (leaders[i].type && std::strcmp(type, leaders[i].type) == 0)
                return i;
        return -1;
    }
    Leader const& getInfo(UnitCombatTypes eLeader)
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
        assert(xml->level == 0 && std::strcmp(tag, "FavoriteUnitCombats") == 0);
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
        assert(xml.level == 2 && std::strcmp(tag, "UnitCombatType") == 0);
        Row const& row = xml.rows[xml.index];
        if (!row.type)
            return false;
        key = row.type;
        return true;
    }
    bool GetChildXmlValByName(int* value, char const* tag, int fallback)
    {
        assert(xml.level == 2 && std::strcmp(tag, "iFavoriteUnitCombatWeight") == 0);
        Row const& row = xml.rows[xml.index];
        *value = row.goodDelta ? row.delta : fallback;
        return row.goodDelta;
    }
    template<class T> void InitList(T **ppList, int iListLen, T val = 0);
    void SetVariableListTagPair(int** out, char const* root, int count)
    {
        // Old call's in-range behavior only. The control does not model or
        // execute unchecked access, and never runs malformed-range input.
        assert(count == 3 && std::strcmp(root, "FavoriteUnitCombats") == 0);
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
    int* m_piUnitCombatWeights;
    CvLeaderHeadInfo() : m_piUnitCombatWeights(NULL) {}
    ~CvLeaderHeadInfo() { delete[] m_piUnitCombatWeights; }
    bool readFavoriteCombatList(CvXMLLoadUtility*);
    int get(int i) const { return m_piUnitCombatWeights ? m_piUnitCombatWeights[i] : 0; }
    void read(FXml& x)
    {
        CvXMLLoadUtility reader(x);
        assert(readFavoriteCombatList(&reader));
        assert(x.level == 0);
    }
};
"""

DRIVER = r"""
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
            std::puts("Original generic lookup aliases an in-range tech key to a unit combat");
            return 0;
        }
        assert(entry.m_piUnitCombatWeights == NULL && entry.get(1) == 0);
        assert(diagnostics == 1);
    }
    {
        CvLeaderHeadInfo entry;
        FXml missing(false), empty;
        entry.read(missing);
        entry.read(empty);
        assert(entry.m_piUnitCombatWeights == NULL);
        FXml zero;
        zero.rows.push_back(Row("UNITCOMBAT_ZERO", 0));
        zero.rows.push_back(Row("NONE", -7));
        zero.rows.push_back(Row("", 8));
        entry.read(zero);
        assert(entry.m_piUnitCombatWeights == NULL);
        assert(diagnostics == 1);
    }
    {
        CvLeaderHeadInfo entry;
        FXml original;
        original.rows.push_back(Row("UNITCOMBAT_ZERO", 4));
        original.rows.push_back(Row("UNITCOMBAT_ONE", -8));
        original.rows.push_back(Row("UNITCOMBAT_TWO", 2));
        original.rows.push_back(Row("UNITCOMBAT_TWO", -3));
        entry.read(original);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == -3);
        int* const owned = entry.m_piUnitCombatWeights;
        FXml next;
        next.rows.push_back(Row("TECH_MEDITATION", 23));
        next.rows.push_back(Row(NULL, 6));
        next.rows.push_back(Row("DOES_NOT_EXIST", 11));
        next.rows.push_back(Row("OUTSIDE_COMBAT_RANGE", 5));
        next.rows.push_back(Row("UNITCOMBAT_ONE", 0, false));
        next.rows.push_back(Row(NULL, 0, false, true));
        next.rows.push_back(Row("UNITCOMBAT_TWO", 0));
        next.rows.push_back(Row(NULL, 0, false, true));
        entry.read(next);
        assert(entry.m_piUnitCombatWeights == owned);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == 0);
        assert(diagnostics == 6);
        FXml missing(false);
        entry.read(missing);
        assert(entry.m_piUnitCombatWeights == owned);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == 0);
    }
    {
        CvLeaderHeadInfo entry;
        FXml inactive;
        inactive.rows.push_back(Row("UNITCOMBAT_ONE", 1));
        GC.count = 0;
        int const reads = GC.typeReads;
        entry.read(inactive);
        assert(entry.m_piUnitCombatWeights == NULL && GC.typeReads == reads);
        GC.count = 3;
    }
    std::puts("Favorite unit-combat typed reads, default/override behavior and cursor checks passed");
}
"""

source = args.source.read_text()
header_path = ROOT / "CvGameCoreDLL/CvXMLLoadUtility.h"
if not header_path.is_file():
    header_path = ROOT / "original/CvXMLLoadUtility.h"
header = header_path.read_text()
initlist = function(header, "template <class T>\nvoid CvXMLLoadUtility::InitList")
marker = "// XANA: 06-07-2025 Leader-Specific Favorite Unit Combat Type"
read = function(source, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)")
parts = read.split(marker)
assert len(parts) == 3
reader = ("bool CvLeaderHeadInfo::readFavoriteCombatList(CvXMLLoadUtility* pXML)\n{"
          + parts[1] + "\nreturn true;\n}")
with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "check.cpp"
    binary = Path(tmp) / "check"
    cpp.write_text(STUB + "\n" + initlist + "\n" + reader + "\n" +
                   DRIVER.replace("EXPECT_ALIAS", "true" if args.expect_original_alias else "false"))
    opts = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic-errors"]
    if os.environ.get("FAVORITE_COMBAT_SANITIZE", "1") == "1":
        opts += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    subprocess.run([os.environ.get("CXX", "g++"), *opts, str(cpp), "-o", str(binary)],
                   check=True)
    subprocess.run([str(binary)], check=True)
