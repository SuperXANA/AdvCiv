#!/usr/bin/env python3
"""Check the production wonder XML reader/getters under C++03 and the installed XDR."""

import itertools
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
DLL = ROOT / "CvGameCoreDLL"
XML = ROOT / "Assets" / "XML" / "Civilizations"
LEGACY = "iWonderConstructRand"
SMALL = "iWonderSmallEmpireBuildTurnLimitRand"
PEACE = "iWonderPeacefulBuildTurnLimitRand"
PRODUCTIVE = "iWonderHighProductiveCityAttemptRand"
UNLOCK = "iWonderUnlockTechBonusWeight"
OPPORTUNITY = "iUWAIWonderOpportunityCostWeight"
CANONICAL = (SMALL, PEACE, PRODUCTIVE, UNLOCK, OPPORTUNITY)
SPELLINGS = (
    (SMALL, "iWonderConstructNewbornEmpireRand"),
    (PEACE, "iWonderConstructAncientEmpireRand", "iWonderConstructAnicentEmpireRand"),
    (PRODUCTIVE, "iWonderConstructAreaCompetitivenessRand"),
    (UNLOCK, "iWonderResearchRand"),
    (OPPORTUNITY, "iWonderProductionCovetValue"),
)
TAGS = tuple(tag for group in SPELLINGS for tag in group)
FIELDS = tuple("m_" + tag for tag in (LEGACY,) + CANONICAL)


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def read_stock_and_schema():
    roster = ET.parse(XML / "CIV4LeaderHeadInfos.xml").getroot()
    xdr = ET.parse(XML / "CIV4CivilizationsSchema.xml").getroot()
    assert roster.tag == "{x-schema:CIV4CivilizationsSchema.xml}Civ4LeaderHeadInfos"
    defs = {
        node.attrib["name"]: node
        for node in xdr
        if local_name(node.tag) == "ElementType"
    }
    children = [node for node in defs["LeaderHeadInfo"] if local_name(node.tag) == "element"]
    order = {node.attrib["type"]: i for i, node in enumerate(children)}
    for tag in TAGS:
        assert defs[tag].attrib["content"] == "textOnly", tag
        assert defs[tag].attrib["{urn:schemas-microsoft-com:datatypes}type"] == "int", tag
        assert children[order[tag]].attrib.get("minOccurs") == "0", tag
        assert order[LEGACY] < order[tag] < order["iBaseAttitude"], tag

    records = []
    for node in roster.iter():
        if local_name(node.tag) != "LeaderHeadInfo":
            continue
        values = {local_name(child.tag): child.text for child in node}
        assert not any(tag in values for tag in TAGS), values["Type"]
        records.append((values["Type"], int(values[LEGACY])))
    assert len(records) == 54
    assert min(value for _, value in records) == 0
    assert max(value for _, value in records) == 50

    # Check every opt-in combination, including both spellings in the same entry,
    # against the order and optionality of the installed XDR insertion.
    # This is deliberately structural, not a claim to run the Firaxis loader.
    region = children[order[LEGACY]:order["iBaseAttitude"] + 1]
    assert [node.attrib["type"] for node in region] == [LEGACY] + list(TAGS) + ["iBaseAttitude"]

    def accepts_region(elements):
        i = 0
        for rule in region:
            tag = rule.attrib["type"]
            start = i
            while i < len(elements) and elements[i] == tag:
                i += 1
            if not int(rule.attrib.get("minOccurs", "1")) <= i - start <= int(rule.attrib.get("maxOccurs", "1")):
                return False
        return i == len(elements)

    for present in itertools.product((False, True), repeat=len(TAGS)):
        enabled_tags = [tag for tag, enabled in zip(TAGS, present) if enabled]
        assert accepts_region([LEGACY] + enabled_tags + ["iBaseAttitude"])
    assert not accepts_region([LEGACY, PEACE, PEACE, "iBaseAttitude"])
    assert not accepts_region([LEGACY, PRODUCTIVE, PEACE, "iBaseAttitude"])
    assert not accepts_region([SMALL, "iBaseAttitude"])
    print("PASS: installed XML/XDR structure, 54 stock leaders and all %d optional tag combinations" % (2 ** len(TAGS)))
    return records


def body_at(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for i in range(opening, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[start:i + 1]
    raise AssertionError("Missing function end for " + signature)


def production_fixture(records):
    implementation = (DLL / "CvInfo_Civilization.cpp").read_text(encoding="latin1")
    header = (DLL / "CvInfo_Civilization.h").read_text(encoding="latin1")
    start = implementation.index("CvLeaderHeadInfo::CvLeaderHeadInfo()")
    end = implementation.index("m_eFavoriteCivic(", start)
    initializers = implementation[start:end]
    initializers = [
        re.search(re.escape(field) + r"\([^\n]+?\)", initializers).group()
        for field in FIELDS
    ]
    # The authored constructor and read order place newer controls near the end.
    legacy_line = 'GetChildXmlValByName(m_iWonderConstructRand, "iWonderConstructRand");'
    assert legacy_line in implementation
    start = implementation.index("if (!readPersonalityValue(*pXML, m_" + SMALL + ",")
    last = 'readPersonalityValue(*pXML, m_' + OPPORTUNITY + ', "iWonderProductionCovetValue");'
    end = implementation.index(last, start) + len(last)
    read_xml = legacy_line + "\n" + implementation[start:end]
    helper = body_at(implementation, "bool CvLeaderHeadInfo::readPersonalityValue(")
    for spellings in SPELLINGS:
        field = "m_" + spellings[0]
        assert field + "(-1)" in initializers
        assert ("getWonderPersonalityValue(" + field + ")") in body_at(header, "int get" + spellings[0][1:] + "(")
        calls = ['readPersonalityValue(*pXML, ' + field + ', "' + tag + '")' for tag in spellings]
        chain = " ".join(["if (!" + call + ")" for call in calls[:-1]] + [calls[-1] + ";"])
        assert chain in " ".join(read_xml.split()), spellings
    assert "if (!kXML.GetChildXmlValByName(&iValue, szTag, -1))" in helper
    assert "if (iValue < iMin || iValue > iMax)" in helper
    normal_reader = body_at(implementation, "void CvLeaderHeadInfo::GetChildXmlValByName(")
    methods = [
        body_at(header, "int get" + tag[1:] + "(")
        for tag in (LEGACY,) + CANONICAL
    ] + [body_at(header, "int getWonderPersonalityValue(")]
    stock_values = ",\n".join('    { "%s", %d }' % (key, value) for key, value in records)
    return r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <iostream>
#include <map>
#include <string>
typedef char TCHAR;
#define MAX_UNSIGNED_SHORT USHRT_MAX
#define MIN_INT INT_MIN
#define FAssert(condition) ((void)(condition))
#define FAssertMsg(condition, message) ((void)(condition))
#define FAssertBounds(lower, upper, value) ((void)(value))

// Production lookup assigns the caller's default before inspecting a child.
class CvXMLLoadUtility
{
public:
    bool GetChildXmlValByName(int* out, TCHAR const* tag, int fallback = 0)
    {
        const Values::const_iterator found = m_values.find(tag);
        *out = (found == m_values.end() ? fallback : found->second);
        return found != m_values.end();
    }
    void put(TCHAR const* tag, int value) { m_values[tag] = value; }
private:
    typedef std::map<std::string, int> Values;
    Values m_values;
};
class CvLeaderHeadInfo
{
public:
    CvLeaderHeadInfo() : ''' + ", ".join(initializers) + r''' {}
    bool read(CvXMLLoadUtility* pXML)
    {
        m_pXML = pXML;
''' + read_xml + r'''
        m_pXML = 0;
        return true;
    }
''' + "\n".join(methods) + r'''
    static bool readPersonalityValue(CvXMLLoadUtility&, int&, TCHAR const*, int iMax = MAX_UNSIGNED_SHORT, int iMin = 0);
    static void GetChildXmlValByName(int&, TCHAR const*, int iDefault = MIN_INT);
    static CvXMLLoadUtility* m_pXML;
''' + "\n".join("    int " + field + ";" for field in FIELDS) + r'''
};
CvXMLLoadUtility* CvLeaderHeadInfo::m_pXML = 0;
''' + helper + "\n" + normal_reader + r'''

const struct StockLeader { const char* name; int legacy; } stock[] = {
''' + stock_values + r'''
};

void check(CvLeaderHeadInfo const& leader, int newborn, int ancient, int area,
        int research, int covet)
{
    assert(leader.getWonderSmallEmpireBuildTurnLimitRand() == newborn);
    assert(leader.getWonderPeacefulBuildTurnLimitRand() == ancient);
    assert(leader.getWonderHighProductiveCityAttemptRand() == area);
    assert(leader.getWonderUnlockTechBonusWeight() == research);
    assert(leader.getUWAIWonderOpportunityCostWeight() == covet);
}

int main()
{
    for (unsigned i = 0; i < sizeof(stock) / sizeof(stock[0]); ++i)
    {
        CvXMLLoadUtility xml;
        xml.put("iWonderConstructRand", stock[i].legacy);
        CvLeaderHeadInfo leader;
        assert(leader.read(&xml));
        assert(leader.getWonderConstructRand() == stock[i].legacy);
        check(leader, stock[i].legacy, stock[i].legacy, stock[i].legacy, stock[i].legacy, stock[i].legacy);
    }

    CvXMLLoadUtility oldOnly;
    oldOnly.put("iWonderConstructRand", 34);
    CvLeaderHeadInfo modded;
    assert(modded.read(&oldOnly));
    check(modded, 34, 34, 34, 34, 34);

    // A zero authored in LEADER_DEFAULTS must survive copying and omission.
    CvXMLLoadUtility defaultsXml;
    defaultsXml.put("iWonderConstructRand", 24);
    defaultsXml.put("iWonderConstructNewbornEmpireRand", 0);
    defaultsXml.put("iWonderConstructAnicentEmpireRand", 33);
    defaultsXml.put("iWonderResearchRand", 13);
    CvLeaderHeadInfo defaults;
    assert(defaults.read(&defaultsXml));
    check(defaults, 0, 33, 24, 13, 24);
    CvLeaderHeadInfo inherited(defaults);
    assert(inherited.read(&oldOnly));
    check(inherited, 0, 33, 34, 13, 34);

    // Explicit new fields each affect only their intended value; canonical wins.
    CvXMLLoadUtility explicitXml;
    explicitXml.put("iWonderConstructRand", 50);
    explicitXml.put("iWonderConstructNewbornEmpireRand", 11);
    explicitXml.put("iWonderConstructAncientEmpireRand", 0);
    explicitXml.put("iWonderConstructAnicentEmpireRand", 99);
    explicitXml.put("iWonderConstructAreaCompetitivenessRand", 44);
    explicitXml.put("iWonderResearchRand", 23);
    explicitXml.put("iWonderProductionCovetValue", 56);
    CvLeaderHeadInfo explicitLeader;
    assert(explicitLeader.read(&explicitXml));
    check(explicitLeader, 11, 0, 44, 23, 56);

    // New authored spellings win over every older spelling in the same entry.
    explicitXml.put("iWonderSmallEmpireBuildTurnLimitRand", 42);
    explicitXml.put("iWonderPeacefulBuildTurnLimitRand", 51);
    explicitXml.put("iWonderHighProductiveCityAttemptRand", 0);
    explicitXml.put("iWonderUnlockTechBonusWeight", 32);
    explicitXml.put("iUWAIWonderOpportunityCostWeight", 34);
    CvLeaderHeadInfo renamed;
    assert(renamed.read(&explicitXml));
    check(renamed, 42, 51, 0, 32, 34);

    // Invalid authored values must not wrap the 16-bit RNG range or erase defaults.
    CvXMLLoadUtility invalidXml;
    invalidXml.put("iWonderConstructRand", 35);
    invalidXml.put("iWonderConstructNewbornEmpireRand", -2);
    invalidXml.put("iWonderConstructAncientEmpireRand", 65536);
    invalidXml.put("iWonderConstructAreaCompetitivenessRand", INT_MAX);
    invalidXml.put("iWonderResearchRand", INT_MIN);
    invalidXml.put("iWonderProductionCovetValue", -1);
    CvLeaderHeadInfo invalidLeader;
    assert(invalidLeader.read(&invalidXml));
    check(invalidLeader, 35, 35, 35, 35, 35);
    CvLeaderHeadInfo invalidInherited(defaults);
    assert(invalidInherited.read(&invalidXml));
    check(invalidInherited, 0, 33, 35, 13, 35);

    CvXMLLoadUtility maximum;
    maximum.put("iWonderConstructRand", 0);
    maximum.put("iWonderConstructNewbornEmpireRand", 65535);
    maximum.put("iWonderConstructAncientEmpireRand", 65535);
    maximum.put("iWonderConstructAreaCompetitivenessRand", 65535);
    CvLeaderHeadInfo maximumLeader;
    assert(maximumLeader.read(&maximum));
    check(maximumLeader, 65535, 65535, 65535, 0, 0);
    std::cout << "PASS: production wonder loader and getters preserve stock and inherited values, "
              << "distinguish explicit zero, support current and historical spellings, and reject invalid ranges\n";
}
'''


def main():
    fixture = production_fixture(read_stock_and_schema())
    if sys.argv[1:] in ([], ["--source-only"]):
        print("PASS: extracted current C++ reader, initializers and five getters")
        return
    if sys.argv[1:] != ["--compile-fixture"]:
        raise SystemExit("Use --source-only or --compile-fixture")
    with tempfile.TemporaryDirectory(prefix="adv-civ-wonder-") as temp:
        source = Path(temp) / "wonder-check.cpp"
        executable = Path(temp) / "wonder-check"
        source.write_text(fixture)
        subprocess.run([
            os.environ.get("CXX", "g++"), "-std=c++03", "-pedantic-errors",
            "-fno-exceptions", "-Wall", "-Wextra", "-Werror",
            str(source), "-o", str(executable),
        ], check=True)
        subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    main()
