#!/usr/bin/env python3
"""Compile the production UWAI XML, contact and personality decisions offline."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
XML = ROOT / "Assets/XML/Civilizations"
NUMBERS = ("iUWAINemesisVengefulness", "iUWAIAllyLossConcernPercent",
           "iUWAIAngeredPartnerCostPercent", "iUWAIWarPridePercent",
           "iUWAIBaseVengefulNemesisWeight", "iUWAIPeaceDefenderRespect",
           "iUWAIDiplomacyTradeValuedPartnerWeight", "iUWAIWarPrideWeight")
ATTITUDES = ("UWAIPreWarTributeMaxAttitude", "UWAIDemandWarReparationsAttitudeThreshold",
             "UWAIVengefulNemesisAttitudeThreshold", "UWAIProtectiveAllyAttitudeThreshold")


def source(name):
    code = (ROOT / "CvGameCoreDLL" / name).read_text(encoding="latin1")
    return re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", code)


def body(code, signature):
    start = code.index(signature)
    depth = 0
    for i in range(code.index("{", start), len(code)):
        depth += (code[i] == "{") - (code[i] == "}")
        if depth == 0:
            return code[start:i+1]
    raise ValueError("Unterminated " + signature)


def check_schema():
    xdr = ET.parse(XML / "CIV4CivilizationsSchema.xml")
    rules = xdr.find("{*}ElementType[@name='LeaderHeadInfo']").findall("{*}element")
    order = [r.get("type") for r in rules]
    for group in (NUMBERS, ATTITUDES):
        for tag in group:
            definition, = xdr.findall("{*}ElementType[@name='%s']" % tag)
            rule, = [r for r in rules if r.get("type") == tag]
            assert definition.get("content") == "textOnly", tag
            assert definition.get("{urn:schemas-microsoft-com:datatypes}type") in (
                ("int",) if group == NUMBERS else (None, "string")), tag
            assert (rule.get("minOccurs"), rule.get("maxOccurs", "1")) == ("0", "1"), tag
        assert [order.index(tag) for tag in group] == sorted(order.index(tag) for tag in group)
    records = ET.parse(XML / "CIV4LeaderHeadInfos.xml").findall(".//{*}LeaderHeadInfo")
    assert len(records) == 54
    for row in records:
        tags = [child.tag.split("}")[-1] for child in row]
        assert set(tags).isdisjoint(NUMBERS + ATTITUDES)
        assert [order.index(tag) for tag in tags] == sorted(order.index(tag) for tag in tags)


def fixture():
    info = source("CvInfo_Civilization.cpp")
    header = source("CvInfo_Civilization.h")
    agent = source("UWAIAgent.cpp")
    aspect = source("WarUtilityAspect.cpp")
    player = source("CvPlayerAI.cpp")
    reader = body(info, "void CvLeaderHeadInfo::readUWAIPersonality")
    assert "readUWAIPersonality(*pXML)" in body(info, "bool CvLeaderHeadInfo::read(CvXMLLoadUtility")
    assert set(re.findall(r'"(\w+)"', reader)) == set(NUMBERS + ATTITUDES)
    fields = re.findall(r"int (m_iUWAI\w+);", header)
    fields = [f for f in fields if f in reader]
    assert len(fields) == 11
    ctr = info.split("CvLeaderHeadInfo::CvLeaderHeadInfo()", 1)[1].split("{", 1)[0]
    blend = body(source("UWAI.cpp"), "void UWAI::applyPersonalityWeight()")
    assert all(f not in blend for f in fields)
    loader = source("CvXMLLoadUtilitySet.cpp")
    assert loader.index("new T(*pDefaultClassInfo)") < loader.index("pClassInfo->read(this)")
    copy_ctor = body(info, "CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther)")
    assert "memcpy(&m_iWonderConstructRand" in copy_ctor
    assert all(header.index("int " + f + ";") > header.index("int m_iWonderConstructRand;") for f in fields)
    methods = ("int UWAI::Player::vengefulness", "scaled UWAI::Player::protectiveInstinct",
               "scaled UWAI::Player::diploWeight", "scaled legacyPrideRating",
               "scaled UWAI::Player::prideRating", "scaled UWAI::Team::prideRating",
               "bool UWAI::Player::amendTensions")
    getters = ("int getUWAIPreWarTributeMaxAttitude", "int getUWAINemesisVengefulness",
               "int getUWAIAllyLossConcernPercent", "bool hasUWAIProtectiveDraft",
               "int getUWAIProtectiveAllyAttitudeThreshold", "int getUWAIPeaceDefenderRespect",
               "int getUWAIAngeredPartnerCostPercent", "int getUWAIDiplomacyTradeValuedPartnerWeight",
               "int getUWAIWarPridePercent", "int getUWAIWarPrideWeight")
    old_request = body(player, "bool CvPlayerAI::AI_demandTribute(PlayerTypes eHuman, AIDemandTypes eDemand)")
    prewar_request = body(player, "bool CvPlayerAI::AI_demandTribute(PlayerTypes eHuman, AIDemandTypes eDemand,")
    demand_gate = body(prewar_request, "if(AI_getContactTimer")
    assert "getDemandTributeAttitudeThreshold()" not in prewar_request
    assert re.search(r"AI_demandTribute\(\s*ePlayer,\s*eLoopAIDemand\)", body(player, "void CvPlayerAI::AI_doDiplo"))
    scheme = body(agent, "void UWAI::Team::scheme")
    gates = ["if (SyncRandSuccess(rDrive))", "break;", "GET_TEAM(eTarget).isHuman()",
             "aTargets[i].iU <= 23", "canContact(eTargetPlayer, true)",
             "if (!isInBackground())", ".amendTensions(eTargetPlayer)"]
    pos = 0
    for gate in gates:
        pos = scheme.index(gate, pos) + len(gate)
    assert "prideRating()" in body(agent, "int UWAI::Team::peaceThreshold")
    assert "AI_makePeaceRand()" not in body(agent, "int UWAI::Team::peaceThreshold")
    assert "45 * prideRating() - 5" in body(agent, "bool UWAI::Player::considerDemand")
    loathing = body(aspect, "void Loathing::evaluate")
    # Inject the count of eligible joint declarations and the computed divisor.
    # Keep the production early returns, signed score, bonus and rounded sum.
    loss = loathing[loathing.index("int const iVengefulness"):loathing.index("int iJointDoW")]
    joint = loathing[loathing.index("scaled rFromDiplo"):loathing.index("int iFreeCivPlayers")]
    total = loathing[loathing.index("m_iU +="):loathing.rindex("}")]
    assistance = body(aspect, "void Assistance::evaluate")
    deduction = assistance[assistance.index("scaled rPersonalityMult"):assistance.rindex("}")]
    assert "kWe.uwai().prideRating()" in aspect
    illwill = body(aspect, "void IllWill::evalAngeredPartners")
    start = illwill.index("scaled rDiploWeight =")
    end = illwill.index("rDiploWeight /= 2;", start) + len("rDiploWeight /= 2;")
    substitutions = {
        "SENTINELS": re.search(r"enum\s*\{\s*NO_UWAI_ATTITUDE_OVERRIDE[^}]*};", header).group(),
        "INITIALIZERS": ", ".join(re.search(r"\b" + f + r"\([^()]*\)", ctr).group() for f in fields),
        "FIELDS": "\n".join("int " + f + ";" for f in fields),
        "GETTERS": "\n".join(body(header, g + "(") for g in getters),
        "READ_DECL": "\n".join(re.search(r"static bool " + fn + r"\([^;]+;", header).group()
                               for fn in ("readPersonalityAttitude", "readPersonalityValue")),
        "READ": reader,
        "READ_ATTITUDE": body(info, "bool CvLeaderHeadInfo::readPersonalityAttitude"),
        "READ_VALUE": body(info, "bool CvLeaderHeadInfo::readPersonalityValue"),
        "DECISIONS": "\n".join(body(agent, sig + "(") for sig in methods) + "\n" + old_request,
        "DEMAND_GATE": demand_gate,
        "ILL_WILL": illwill[start:end],
        "LOATHING": re.sub(r'\blog\([^;]+;', '', loss + joint + total),
        "ASSISTANCE": re.sub(r'\blog\([^;]+;', '', deduction),
    }
    return re.sub(r"@([A-Z_]+)@", lambda m: substitutions[m[1]], (HERE / "decisions.cpp.in").read_text())


def main():
    check_schema()
    with tempfile.TemporaryDirectory() as temp:
        src = Path(temp) / "uwai.cpp"
        exe = Path(temp) / "uwai"
        src.write_text(fixture())
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic-errors",
                        "-Wall", "-Wextra", "-Werror", "-fno-exceptions", "-fsanitize=undefined",
                        "-fno-sanitize-recover=undefined", str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    main()
