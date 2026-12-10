#!/usr/bin/env python3
"""Check the installed XDR, real legacy records and the isolated AI decisions."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DLL = ROOT / "CvGameCoreDLL"
XML = ROOT / "Assets/XML/Civilizations"
LOSS = ("iUWAIMilitaryLossProductionPercent", "iUWAIMilitaryOpportunityCostWeight")
NUKES = ("iNuclearDeterrenceStrategyWeight", "iOurWordsAreBackedWithNuclearWeaponsStrategyProb")
RAID = ("PiracyRaidMaxTargetAttitude", "PiracyRaidThemAttitudeThreshold", "PiracyRaidTargetAttitudeThreshold")
CONFIDENCE = (
    ("iUWAITotalWarBaseConfidencePercent", "iUWAITotalWarClosebyPersonalConfidence"),
    ("iUWAINavalAttackConfidenceCapBasePercent", "iUWAITotalWarDistantPersonalConfidence"),
    ("iUWAILimitedWarBaseConfidencePercent", "iUWAILimitedWarPersonalConfidence"),
)
RELATED = ("iAtWarAttitudeChange", "iAtPeaceAttitudeChange",
           "iNuclearProductionTacticalWeight", "iAreaWanderingDefenderPowerRatio")
TAGS = LOSS + NUKES + RAID + RELATED + tuple(t for pair in CONFIDENCE for t in pair)
ATTITUDES = ("ATTITUDE_FURIOUS", "ATTITUDE_ANNOYED", "ATTITUDE_CAUTIOUS",
             "ATTITUDE_PLEASED", "ATTITUDE_FRIENDLY")


def source(name):
    return (DLL / name).read_text(encoding="latin1")


def uncomment(code):
    return re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", code)


def body(code, signature):
    start = code.index(signature)
    pos = code.index("{", start)
    depth = 1
    for i in range(pos + 1, len(code)):
        depth += (code[i] == "{") - (code[i] == "}")
        if not depth:
            return code[start:i + 1]
    raise ValueError("Unterminated block " + signature)


def check_schema(rosters):
    xdr = ET.parse(XML / "CIV4CivilizationsSchema.xml")
    types = xdr.findall("{*}ElementType")
    rules = xdr.find("{*}ElementType[@name='LeaderHeadInfo']").findall("{*}element")
    order = [rule.get("type") for rule in rules]
    for tag in TAGS:
        definitions = [d for d in types if d.get("name") == tag]
        assert len(definitions) == order.count(tag) == 1, tag
        assert definitions[0].get("content") == "textOnly", tag
        dtype = definitions[0].get("{urn:schemas-microsoft-com:datatypes}type")
        assert dtype in ((None, "string") if tag in RAID else ("int",)), tag
        rule = rules[order.index(tag)]
        assert (rule.get("minOccurs"), rule.get("maxOccurs", "1")) == ("0", "1"), tag
    for group in (("iTechTradePossibilityMod",) + LOSS + NUKES + ("iBaseAttackOddsChange",),
                  ("DeclareWarThemRefuseAttitudeThreshold",) + RAID + ("StopTradingRefuseAttitudeThreshold",)) + CONFIDENCE:
        indices = [order.index(tag) for tag in group]
        assert indices == sorted(indices), group

    legacy_rows = []
    for path in rosters:
        records = ET.parse(path).findall(".//{*}LeaderHeadInfo")
        assert records and (path != rosters[0] or len(records) == 54), path
        for row in records:
            key = row.findtext("{*}Type")
            children = [c.tag.split("}")[-1] for c in row]
            # Validate the actual sequence/cardinality of top-level leader tags
            # against the installed XDR. Nested data belong to their own types.
            indices = [order.index(t) for t in children]
            assert indices == sorted(indices), key
            for rule in rules:
                number = children.count(rule.get("type"))
                assert number >= int(rule.get("minOccurs", "1")), (key, rule.attrib)
                maximum = rule.get("maxOccurs", "1")
                assert maximum == "*" or number <= int(maximum), (key, rule.attrib)
            assert set(children).isdisjoint(TAGS), (key, "expected a legacy record")
            war = row.findtext("{*}DeclareWarThemRefuseAttitudeThreshold")
            bup = int(row.findtext("{*}iBuildUnitProb"))
            legacy_rows.append((bup, -1 if war == "NONE" else ATTITUDES.index(war)))
        print("PASS: %d existing records (%s), optional XDR slots and order" % (len(records), path.name))
    return legacy_rows


def fixture(rows):
    cpp = uncomment(source("CvInfo_Civilization.cpp"))
    header = uncomment(source("CvInfo_Civilization.h"))
    uwai = uncomment(source("UWAI.cpp"))
    player = uncomment(source("CvPlayerAI.cpp"))
    loader = uncomment(source("CvXMLLoadUtilitySet.cpp"))
    assert loader.index("new T(*pDefaultClassInfo)") < loader.index("pClassInfo->read(this)")
    fields = ["m_" + LOSS[0], "m_" + NUKES[0], "m_i" + RAID[0]]
    tested_fields = RELATED + tuple(pair[0] for pair in CONFIDENCE)
    fields.extend("m_" + tag for tag in tested_fields)
    record = body(header, "class CvLeaderHeadInfo : public CvInfoBase")
    first_field = record.index("int m_iWonderConstructRand;")
    assert all(record.index("int " + field + ";") > first_field for field in fields)
    copy = body(cpp, "CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther)")
    copy = copy[copy.index("memcpy("):copy.index(");") + 2]
    assert " ".join(copy.split()) == ("memcpy(&m_iWonderConstructRand, &kOther.m_iWonderConstructRand, "
                                      "sizeof(CvLeaderHeadInfo) - sizeof(CvInfoBase));")
    # The registry blends the original fallback columns. Independent overrides
    # keep their XML values even if neighboring leaders opt in to different values.
    blend = body(uwai, "void UWAI::applyPersonalityWeight()")
    matrix = blend.split("int* aiPrimitiveMembers[]", 1)[1].split("};", 1)[0]
    assert "&kLeader.m_iBuildUnitProb" in matrix and "&kLeader.m_iDeclareWarThemRefuseAttitudeThreshold" in matrix
    assert 'std::strcmp(kLeader.getType(), "LEADER_BARBARIAN") == 0' in blend
    assert all(not re.search(r"\b" + field + r"\b", uwai) for field in fields)
    enums = source("CvEnums.h").split("ENUM_START(Attitude, ATTITUDE)")[1].split("ENUM_END")[0]
    assert re.findall(r"ATTITUDE_\w+", enums) == list(ATTITUDES)

    reader = body(cpp, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility")
    blocks = []
    for group in (LOSS, NUKES, RAID) + CONFIDENCE:
        canonical, alias = group[0], group[-1]
        start = reader.rindex("if (", 0, reader.index('"' + canonical + '"'))
        tail = reader.index('"' + alias + '"', start)
        end = reader.index(";", tail) + 1
        if "{" in reader[start:end]:
            end = reader.index("}", end) + 1
        blocks.append(reader[start:end])
    for tag in RELATED:
        read = re.search(r'readPersonalityValue\(\*pXML, m_' + tag + r', "' + tag + r'", [^;]+;', reader)
        assert read, tag
        blocks.append(read.group())
    constructor = cpp.split("CvLeaderHeadInfo::CvLeaderHeadInfo()", 1)[1].split("{", 1)[0]
    init = [re.search(r"\b" + field + r"\([^()]*\)", constructor).group() for field in fields]
    getters = ["get" + LOSS[0][1:], "get" + NUKES[0][1:], "get" + RAID[0],
               "getBuildUnitProb", "getDeclareWarThemRefuseAttitudeThreshold"]

    getters.extend("get" + tag[1:] for tag in tested_fields[1:])
    strategy = body(player, "void CvPlayerAI::AI_updateStrategyHash()")
    eligibility = ["if (getCapital() == NULL)", "if (!getCapital()->canTrain(eLoopUnit))",
                   "if (kLoopUnit.isNuke())", "iNukeCount++;", "if (iNukeCount > 0)"]
    positions = [strategy.index(s) for s in eligibility]
    assert positions == sorted(positions)
    assert "m_eStrategyHash &= ~AI_STRATEGY_OWABWNW;" in body(strategy, "if (!GET_TEAM(getTeam()).AI_isWarPossible())")
    selection = body(strategy, "if (iNukeCount > 0)")
    # Stay attached to the actual predicate and the assignment in its true arm.
    assert selection.count("AI_STRATEGY_OWABWNW") == strategy.count("m_eStrategyHash |= AI_STRATEGY_OWABWNW") == 1

    substitutions = {
        "PIRACY_SENTINEL": re.search(r"enum\s*\{\s*NO_PIRACY_OVERRIDE[^}]*};", header).group(),
        "CONSTRUCTOR": ", ".join(init),
        "COPY_SCALARS": copy,
        "BLEND_LOOP": body(blend, "for (int j = 0; j < iMembers; j++)"),
        "MEDIAN": body(uncomment(source("ArithmeticUtils.h")), "template<typename T>\n\tT median("),
        "FIELDS": "\n".join("int " + field + ";" for field in fields),
        "READ": "\n".join(blocks),
        "GETTERS": "\n".join(body(header, "int " + name + "(") for name in getters),
        "WAR_BASE": body(cpp, "int CvLeaderHeadInfo::getAtWarAttitudeChange("),
        "RELATED_CASES": ",\n".join('{"%s", &CvLeaderHeadInfo::get%s}' % (tag, tag[1:]) for tag in tested_fields),
        "CONFIDENCE_CASES": ",\n".join('{"%s", "%s", &CvLeaderHeadInfo::get%s}' % (tag, alias, tag[1:])
                                      for tag, alias in CONFIDENCE),
        "INTEGER_READER": body(cpp, "bool CvLeaderHeadInfo::readPersonalityValue("),
        "ATTITUDE_READER": body(cpp, "bool CvLeaderHeadInfo::readPersonalityAttitude("),
        "PIRACY_DECISION": body(player, "bool CvPlayerAI::AI_isPiracyTarget("),
        "STRATEGY_DECISION": selection,
        "ROSTER": ",\n".join("{%d, %d}" % row for row in rows),
        "ATTITUDES": ", ".join('{"%s"}' % t for t in ATTITUDES),
    }
    confidence = body(uncomment(source("UWAIAgent.cpp")), "scaled UWAI::Player::warConfidencePersonal(")
    start = confidence.index("int const ", confidence.index("CvLeaderHeadInfo const& kPersonality"))
    substitutions["WAR_CONFIDENCE"] = confidence[start:confidence.rindex("}")]
    check_effort(substitutions)
    template = (HERE / "decisions.cpp.in").read_text()
    return re.sub(r"@([A-Z_]+)@", lambda m: substitutions[m[1]], template)


def check_effort(substitutions):
    cache = body(uncomment(source("UWAICache.cpp")), "scaled UWAICache::goldPerProdBuildings()")
    effort = body(uncomment(source("WarUtilityAspect.cpp")), "int Effort::preEvaluate()")
    assert "scaled(100 - kOwnerPersonality.getBuildUnitProb(), 75)" in " ".join(cache.split())
    assert "getUWAIMilitaryLossProductionPercent" not in cache
    assert "scaled(kOurPersonality.getBuildUnitProb(), 500)" in " ".join(effort.split())
    # The extraction below runs the loss term alongside the investment term.
    # Keep supply and the separate expenditure on fired nuclear units out of it.
    loss = effort.index("getUWAIMilitaryLossProductionPercent()")
    assert effort.count("getUWAIMilitaryLossProductionPercent()") == 1
    assert loss < effort.index("scaled rSupplyCost") < effort.index("scaled const rFired")
    start = effort.index("scaled const rInvested =")
    end = effort.index(";", effort.index("scaled const rOurLostProduction =", start)) + 1
    substitutions["EFFORT_DECISION"] = effort[start:end]
    start = effort.index("scaled const rUtilityPerTradeVal =")
    end = effort.index('log("Trade value of build-up', start)
    substitutions["EFFORT_TRADE"] = effort[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpp-fixture", action="store_true", help="execute extracted production decisions with a host C++03 compiler")
    parser.add_argument("--roster", action="append", type=Path, default=[], help="also verify a legacy CIV4LeaderHeadInfos.xml")
    args = parser.parse_args()
    rows = check_schema([XML / "CIV4LeaderHeadInfos.xml"] + args.roster)
    code = fixture(rows)
    print("PASS: production XML, decision sites and UWAI blend wiring")
    if args.cpp_fixture:
        with tempfile.TemporaryDirectory() as dirname:
            cpp = Path(dirname) / "fixture.cpp"
            exe = Path(dirname) / "fixture"
            cpp.write_text(code)
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic-errors",
                            "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=undefined", str(cpp), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
