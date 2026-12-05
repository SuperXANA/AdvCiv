"""Exercise the actual upgrade trait XML reader with Civ4 cursor stand-ins."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path,
                    default=ROOT / "CvGameCoreDLL/CvInfo_Civilization.cpp")
parser.add_argument("--expect-original-alias", action="store_true")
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
struct Combat { char const* type; char const* getType() const { return type; } };
struct Globals
{
    Combat combats[3];
    int count, typeReads;
    Globals() : count(3), typeReads(0)
    {
        combats[0].type = "UNITCOMBAT_ZERO";
        combats[1].type = "UNITCOMBAT_ONE";
        combats[2].type = "UNITCOMBAT_TWO";
    }
    int getNumUnitCombatInfos() const { return count; }
    int getInfoTypeForString(char const* type, bool) const
    {
        if (std::strcmp(type, "TECH_MEDITATION") == 0)
            return 1;
        for (int i = 0; i < count; ++i)
            if (combats[i].type && std::strcmp(type, combats[i].type) == 0)
                return i;
        return -1;
    }
    Combat const& getInfo(UnitCombatTypes eCombat)
    {
        assert(eCombat >= 0 && eCombat < count);
        ++typeReads;
        return combats[eCombat];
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
        assert(xml->level == 0 && std::strcmp(tag, "UpgradeCostModifierUnitCombats") == 0);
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
        assert(xml.level == 2 && std::strcmp(tag, "iUpgradeCostUnitCombat") == 0);
        Row const& row = xml.rows[xml.index];
        *value = row.goodDelta ? row.delta : fallback;
        return row.goodDelta;
    }
    template<class T> void InitList(T **ppList, int iListLen, T val = 0);
    void SetVariableListTagPair(int** out, char const* root, int count)
    {
        // Old call's in-range behavior only. The control does not model or
        // execute unchecked access, and never runs malformed-range input.
        assert(count == 3 && std::strcmp(root, "UpgradeCostModifierUnitCombats") == 0);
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
struct CvTraitInfo
{
    int* m_paiUpgradeCostUnitCombatModifier;
    CvTraitInfo() : m_paiUpgradeCostUnitCombatModifier(NULL) {}
    ~CvTraitInfo() { delete[] m_paiUpgradeCostUnitCombatModifier; }
    bool readUpgradeList(CvXMLLoadUtility*);
    int get(int i) const { return m_paiUpgradeCostUnitCombatModifier ? m_paiUpgradeCostUnitCombatModifier[i] : 0; }
    void read(FXml& x)
    {
        CvXMLLoadUtility reader(x);
        assert(readUpgradeList(&reader));
        assert(x.level == 0);
    }
};
"""

DRIVER = r"""
int main()
{
    {
        CvTraitInfo entry;
        FXml x;
        x.rows.push_back(Row("TECH_MEDITATION", -7));
        entry.read(x);
        if (EXPECT_ALIAS)
        {
            assert(entry.get(1) == -7);
            std::puts("Original generic lookup aliases an in-range tech key to a unit combat");
            return 0;
        }
        assert(entry.m_paiUpgradeCostUnitCombatModifier == NULL && entry.get(1) == 0);
        assert(diagnostics == 1);
    }
    {
        CvTraitInfo entry;
        FXml missing(false), empty;
        entry.read(missing);
        entry.read(empty);
        assert(entry.m_paiUpgradeCostUnitCombatModifier == NULL);
        FXml zero;
        zero.rows.push_back(Row("UNITCOMBAT_ZERO", 0));
        zero.rows.push_back(Row("NONE", -7));
        zero.rows.push_back(Row("", 8));
        entry.read(zero);
        assert(entry.m_paiUpgradeCostUnitCombatModifier == NULL);
        assert(diagnostics == 1);
    }
    {
        CvTraitInfo entry;
        FXml original;
        original.rows.push_back(Row("UNITCOMBAT_ZERO", 4));
        original.rows.push_back(Row("UNITCOMBAT_ONE", -8));
        original.rows.push_back(Row("UNITCOMBAT_TWO", 2));
        original.rows.push_back(Row("UNITCOMBAT_TWO", -3));
        entry.read(original);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == -3);
        int* const owned = entry.m_paiUpgradeCostUnitCombatModifier;
        FXml next;
        next.rows.push_back(Row("TECH_MEDITATION", 23));
        next.rows.push_back(Row(NULL, 6));
        next.rows.push_back(Row("DOES_NOT_EXIST", 11));
        next.rows.push_back(Row("UNITCOMBAT_ONE", 0, false));
        next.rows.push_back(Row(NULL, 0, false, true));
        next.rows.push_back(Row("UNITCOMBAT_TWO", 0));
        next.rows.push_back(Row(NULL, 0, false, true));
        entry.read(next);
        assert(entry.m_paiUpgradeCostUnitCombatModifier == owned);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == 0);
        assert(diagnostics == 5);
        FXml missing(false);
        entry.read(missing);
        assert(entry.m_paiUpgradeCostUnitCombatModifier == owned);
        assert(entry.get(0) == 4 && entry.get(1) == -8 && entry.get(2) == 0);
    }
    {
        CvTraitInfo entry;
        FXml inactive;
        inactive.rows.push_back(Row("UNITCOMBAT_ONE", 1));
        GC.count = 0;
        int const reads = GC.typeReads;
        entry.read(inactive);
        assert(entry.m_paiUpgradeCostUnitCombatModifier == NULL && GC.typeReads == reads);
        GC.count = 3;
    }
    std::puts("Upgrade trait typed reads, default/override behavior and cursor checks passed");
}
"""

source = args.source.read_text()
header_path = ROOT / "CvGameCoreDLL/CvXMLLoadUtility.h"
if not header_path.is_file():
    header_path = ROOT / "original/CvXMLLoadUtility.h"
header = header_path.read_text()
initlist = function(header, "template <class T>\nvoid CvXMLLoadUtility::InitList")
block_begin = "// XANA: 03-22-2025 FfH Per-UnitCombat Upgrade Cost Modifier for AdvancedCiv"
trait_read = function(source, "bool CvTraitInfo::read(CvXMLLoadUtility* pXML)")
marked = trait_read.split(block_begin)
assert len(marked) == 3
reader = "bool CvTraitInfo::readUpgradeList(CvXMLLoadUtility* pXML) {\n" + marked[1] + "\nreturn true;\n}"
with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "check.cpp"
    binary = Path(tmp) / "check"
    cpp.write_text(STUB + "\n" + initlist + "\n" + reader + "\n" +
                   DRIVER.replace("EXPECT_ALIAS", "true" if args.expect_original_alias else "false"))
    opts = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic-errors"]
    if os.environ.get("UPGRADE_TYPED_SANITIZE", "1") == "1":
        opts += ["-fsanitize=undefined", "-fno-sanitize-recover=all"]
    subprocess.run([os.environ.get("CXX", "g++"), *opts, str(cpp), "-o", str(binary)],
                   check=True)
    subprocess.run([str(binary)], check=True)
