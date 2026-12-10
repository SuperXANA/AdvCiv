#!/usr/bin/env python3
"""Audit 1.14 resources and run the production trade-attitude block with C++03."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from check_aid import body, source


ROOT = Path(__file__).resolve().parents[2]
XML = ROOT / "Assets/XML"


def records(path, name):
    return ET.parse(XML / path).findall(".//{*}" + name)


def prerequisite_sets(rows, and_field):
    required, alternatives = set(), set()
    for row in rows:
        required.add(row.findtext("{*}" + and_field))
        alternatives.update(item.text for item in row.findall("{*}PrereqBonuses/*"))
    return required, alternatives


def baseline_cases():
    units = records("Units/CIV4UnitInfos.xml", "UnitInfo")
    buildings = records("Buildings/CIV4BuildingInfos.xml", "BuildingInfo")
    bonuses = records("Terrain/CIV4BonusInfos.xml", "BonusInfo")
    unit_and, unit_or = prerequisite_sets(units, "BonusType")
    building_and, building_or = prerequisite_sets(buildings, "Bonus")
    ordinary = set()
    rows = []
    for row in bonuses:
        name = row.findtext("{*}Type")
        health = int(row.findtext("{*}iHealth"))
        happiness = int(row.findtext("{*}iHappiness"))
        prereqs = [int(name in group) for group in (unit_and, unit_or, building_and, building_or)]
        if not any(prereqs) and health <= 0 and happiness <= 0:
            ordinary.add(name)
        rows.append((name, health, happiness, *prereqs))
    assert len(bonuses) == 35 and ordinary == {"BONUS_MARBLE", "BONUS_STONE"}, ordinary
    assert building_and.union(building_or) <= {None, "NONE"}
    by_name = {row.findtext("{*}Type"): row for row in buildings}

    def effect(building, tag, resource, value_tag):
        rows = by_name[building].findall("{*}" + tag + "/*")
        return next(int(item.findtext("{*}" + value_tag)) for item in rows
                    if item.findtext("{*}BonusType") == resource)

    assert effect("BUILDING_WALLS", "BonusProductionModifiers", "BONUS_STONE", "iProductonModifier") == 100
    assert effect("BUILDING_GREAT_LIBRARY", "BonusProductionModifiers", "BONUS_MARBLE", "iProductonModifier") == 100
    assert effect("BUILDING_BYZANTINE_HIPPODROME", "BonusHappinessChanges", "BONUS_HORSE", "iHappinessChange") == 1
    assert effect("BUILDING_GROCER", "BonusHealthChanges", "BONUS_SPICES", "iHealthChange") == 1
    return rows


def resource_field():
    tag = "NonStrategicBonusRefuseAttitudeThreshold"
    field = "m_i" + tag
    schema = ET.parse(XML / "Civilizations/CIV4CivilizationsSchema.xml")
    definition, = schema.findall("{*}ElementType[@name='%s']" % tag)
    assert definition.get("content") == "textOnly"
    assert definition.get("{urn:schemas-microsoft-com:datatypes}type") in (None, "string")
    leader = schema.find("{*}ElementType[@name='LeaderHeadInfo']")
    rule, = leader.findall("{*}element[@type='%s']" % tag)
    assert (rule.get("minOccurs"), rule.get("maxOccurs", "1")) == ("0", "1")
    order = [element.get("type") for element in leader.findall("{*}element")]
    pos = order.index(tag)
    assert order[pos-1:pos+2] == ["HealthBonusRefuseAttitudeThreshold", tag, "MapRefuseAttitudeThreshold"]

    header = source("CvInfo_Civilization.h")
    info = source("CvInfo_Civilization.cpp")
    loader = source("CvXMLLoadUtilitySet.cpp")
    assert loader.index("new T(*pDefaultClassInfo)") < loader.index("pClassInfo->read(this)")
    assert header.index("int m_iWonderConstructRand;") < header.index("int " + field + ";")
    copy = body(info, "CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther)")
    assert "memcpy(&m_iWonderConstructRand, &kOther.m_iWonderConstructRand, sizeof(CvLeaderHeadInfo) - sizeof(CvInfoBase));" in " ".join(copy.split())

    reader = body(info, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility")
    constructor = info.split("CvLeaderHeadInfo::CvLeaderHeadInfo()", 1)[1].split("{", 1)[0]
    enums = source("CvEnums.h").split("ENUM_START(Attitude, ATTITUDE)")[1].split("ENUM_END")[0]
    return {
        "INITIALIZER": re.search(r"\b" + field + r"\([^()]*\)", constructor).group(),
        "GETTER": body(header, "int get" + tag + "("),
        "READ": re.search(r'readPersonalityAttitude\(\*pXML,\s*' + field + r',\s*"' + tag + r'"\);', reader).group(),
        "HELPER": body(info, "bool CvLeaderHeadInfo::readPersonalityAttitude("),
        "ATTITUDES": ", ".join('{"%s"}' % t for t in re.findall(r"ATTITUDE_\w+", enums)),
    }


def production_decision():
    code = source("CvPlayerAI.cpp")
    function = code.index("DenialTypes CvPlayerAI::AI_bonusTrade(")
    # Start after baseline re-export/duplicate-copy rules. Stop before pricing.
    start = code.index("bool bVassal =", function)
    end = code.index("if (kBonus.getPlacementOrder()", start)
    return code[start:end]


FIXTURE = r"""
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <string>

namespace loader {
typedef char TCHAR;
typedef std::string CvString;
enum { NO_ATTITUDE = -1 };
struct CvXMLLoadUtility {
    const char* value;
    bool GetChildXmlValByName(CvString& out, const char* tag, const char* fallback) const {
        assert(CvString(tag) == "NonStrategicBonusRefuseAttitudeThreshold");
        out = value ? value : fallback;
        return value != NULL;
    }
};
struct CvLeaderHeadInfo {
    int m_iNonStrategicBonusRefuseAttitudeThreshold;
    CvLeaderHeadInfo() : @INITIALIZER@ {}
    @GETTER@
    static bool readPersonalityAttitude(CvXMLLoadUtility&, int&, TCHAR const*);
    void read(CvXMLLoadUtility* pXML) { @READ@ }
};
struct Attitude { const char* type; const char* getType() const { return type; } };
Attitude const table[] = { @ATTITUDES@ };
struct Registry { Attitude const& getInfo(int i) const { return table[i]; } } GC;
#define FOR_EACH_ENUM(Type) for (int eLoopAttitude = 0; eLoopAttitude <= 4; ++eLoopAttitude)
#define FErrorMsg(message) ((void)0)
@HELPER@
#undef FOR_EACH_ENUM

void testDefaults() {
    CvXMLLoadUtility empty = { NULL }, cautious = { "ATTITUDE_CAUTIOUS" }, clear = { "NONE" };
    CvLeaderHeadInfo defaults;
    defaults.read(&empty);
    assert(defaults.getNonStrategicBonusRefuseAttitudeThreshold() == NO_ATTITUDE);
    defaults.read(&cautious);
    CvLeaderHeadInfo child(defaults);
    child.read(&empty);
    assert(child.getNonStrategicBonusRefuseAttitudeThreshold() == 2);
    child.read(&clear);
    assert(child.getNonStrategicBonusRefuseAttitudeThreshold() == NO_ATTITUDE);
    assert(defaults.getNonStrategicBonusRefuseAttitudeThreshold() == 2);
}
}

enum { NO_DENIAL, DENIAL_ATTITUDE, DENIAL_WORST_ENEMY };
enum { bonus, unit, building, leader };
enum { NO_UNIT = -1 };
typedef int AttitudeTypes;
struct Info : loader::CvLeaderHeadInfo {
    int health, happiness, required, alternative;
    int strategicThreshold, healthThreshold, happinessThreshold;
    int getHealth() const { return health; }
    int getHappiness() const { return happiness; }
    int getPrereqAndBonus() const { return required ? bonus : -1; }
    int getNumPrereqOrBonuses() const { return alternative ? 1 : 0; }
    int getPrereqOrBonuses(int i) const { assert(i == 0); return bonus; }
    int getStrategicBonusRefuseAttitudeThreshold() const { return strategicThreshold; }
    int getHealthBonusRefuseAttitudeThreshold() const { return healthThreshold; }
    int getHappinessBonusRefuseAttitudeThreshold() const { return happinessThreshold; }
};
typedef Info CvBonusInfo;
struct Globals { Info info[4]; Info const& getInfo(int i) const { return info[i]; } } GC;
#define FOR_EACH_ENUM2(Type, name) for (int name = unit; name <= unit; name++)
#define FOR_EACH_ENUM(Type) for (int eLoopBuilding = building; eLoopBuilding <= building; eLoopBuilding++)
struct CvCity { int allUpgradesAvailable(int) const { return unit; } } capital;
CvCity const* getCapital() { return &capital; }
int getPersonalityType() { return leader; }
int attitude, imports;
bool human, vassal, capitulated, worstEnemy;
struct Team {
    bool isVassal(int) const { return vassal; }
    bool isCapitulated() const { return capitulated; }
    bool isAtWar(int) const { return false; }
    int AI_getWorstEnemy() const { return worstEnemy ? 1 : -1; }
} team;
#define GET_TEAM(id) team
#define TEAMID(player) (player)
bool isHuman() { return human; }
int AI_getAttitude(int) { return attitude; }
struct Recipient {
    int AI_bonusVal(int, int, bool, bool) const { return 1; }
    int getBonusImport(int) const { return imports; }
} kPlayer;

int refusal(int iAvailThem = 0) {
    const int eBonus = bonus, eToPlayer = 1, iChange = 0;
    @DECISION@
    (void)bCrucialStrategic;
    return NO_DENIAL; // Passed the extracted gates.
}

struct Case {
    const char* name;
    int health, happiness, unitAnd, unitOr, buildingAnd, buildingOr;
};

void check(Case const& item) {
    GC.info[bonus].health = item.health;
    GC.info[bonus].happiness = item.happiness;
    GC.info[unit].required = item.unitAnd;
    GC.info[unit].alternative = item.unitOr;
    GC.info[building].required = item.buildingAnd;
    GC.info[building].alternative = item.buildingOr;
    bool strategic = item.unitAnd || item.unitOr || item.buildingAnd || item.buildingOr;
    bool gates[] = { strategic, item.health > 0, item.happiness > 0,
                     !strategic && item.health <= 0 && item.happiness <= 0 };
    Info& p = GC.info[leader];
    int* thresholds[] = { &p.strategicThreshold, &p.healthThreshold,
                          &p.happinessThreshold, &p.m_iNonStrategicBonusRefuseAttitudeThreshold };
    for (int which = 0; which < 4; which++) {
        for (int i = 0; i < 4; i++) *thresholds[i] = -1; // NONE
        for (int threshold = -1; threshold <= 4; threshold++) {
            *thresholds[which] = threshold;
            for (attitude = 0; attitude <= 4; attitude++) {
                int expected = gates[which] && attitude <= threshold ? DENIAL_ATTITUDE : NO_DENIAL;
                if (refusal() != expected) {
                    std::cerr << item.name << " gate " << which << " threshold " << threshold
                              << " attitude " << attitude << std::endl;
                    std::exit(1);
                }
            }
        }
    }
}

int main() {
    loader::testDefaults();
    Case rows[] = {
        @CASES@
        {"MANA_BUILDING_EFFECT_ONLY", 0, 0, 0, 0, 0, 0},
        {"MANA_NEGATIVE_INTRINSICS", -1, -1, 0, 0, 0, 0},
        {"MANA_REQUIRED_FOR_TOWER", 0, 0, 0, 0, 1, 0},
        {"MANA_ALTERNATIVE_FOR_TOWER", 0, 0, 0, 0, 0, 1},
        {"MANA_ALL_THREE", 1, 1, 1, 0, 0, 0}
    };
    for (unsigned i = 0; i < sizeof(rows) / sizeof(rows[0]); i++) check(rows[i]);

    // If several legacy checks apply, either threshold can still veto the trade.
    Info& p = GC.info[leader];
    p.m_iNonStrategicBonusRefuseAttitudeThreshold = 4;
    p.strategicThreshold = p.healthThreshold = 2;
    p.happinessThreshold = -1;
    attitude = 2;
    assert(refusal(1) == DENIAL_ATTITUDE); // Domestic copy relaxes strategic ONLY.
    p.healthThreshold = -1;
    assert(refusal(1) == NO_DENIAL);
    imports = 1;
    assert(refusal(1) == DENIAL_ATTITUDE); // Imported copy grants no adjustment.
    imports = 0;

    GC.info[unit].required = GC.info[bonus].health = GC.info[bonus].happiness = 0;
    assert(refusal() == DENIAL_ATTITUDE);
    worstEnemy = true;
    assert(refusal() == DENIAL_WORST_ENEMY);
    vassal = true;
    assert(refusal() == DENIAL_WORST_ENEMY); // Voluntary vassal still hits this earlier check.
    capitulated = true;
    assert(refusal() == NO_DENIAL);
    capitulated = worstEnemy = false;
    assert(refusal() == NO_DENIAL); // Vassal skips attitude check against master.
    vassal = false;
    human = true;
    assert(refusal() == NO_DENIAL);
}
"""


def main():
    cases = baseline_cases()
    rows = "\n".join('{"%s", %s},' % (row[0], ", ".join(map(str, row[1:]))) for row in cases)
    inputs = dict(resource_field(), CASES=rows, DECISION=production_decision())
    code = re.sub(r"@([A-Z]+)@", lambda match: inputs[match[1]], FIXTURE)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "resource.cpp"
        exe = Path(tmp) / "resource"
        path.write_text(code)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic-errors",
                        "-Wall", "-Wextra", "-Werror", "-fno-exceptions", str(path), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print("PASS: optional resource XML, inherited defaults and NONE, 35 XML resources, 5 magical fixtures, inclusive attitudes, overlapping gates and exemptions")


if __name__ == "__main__":
    main()
