#!/usr/bin/env python3
"""Offline XML, decision-boundary and arithmetic checks. Run with Python 3."""
import ast
import os
import hashlib
import operator
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
DLL = ROOT / "CvGameCoreDLL"
XML = ROOT / "Assets" / "XML" / "Civilizations"
MAX_INT = 2**31 - 1
MIN_INT = -2**31
DRAFT = (("iNonEmergencyDraftBaseProb", "iDraftUnitProb"), 100)
TECH = (("iTechGroundbreakerCheckOneIn", "iTechTradingPartnerSearchWeight", "iTechGroundbreakerCheckModulus",
         "iTechTradePossibilityMod"), 1000)


def source(filename):
    return (DLL / filename).read_text(encoding="latin1")


def function(text, name, first_parameter=""):
    # Civ4 member-function closing braces start a line at column zero.
    start = re.search(r"^(?:unsigned )?\w+ " + re.escape(name + "(" + first_parameter), text, re.M).start()
    end = re.search(r"^}", text[start:], re.M)
    return text[start:start + end.end()]


def tokens(text):
    # Ignore comments and formatting, retaining operators and string literals.
    pattern = r"""//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\w+|[^\s]"""
    return " ".join(token for token in re.findall(pattern, text)
                    if not token.startswith(("//", "/*")))


def digest(text):
    return hashlib.sha256(tokens(text).encode("utf-8")).hexdigest()


# Source fingerprints from SuperXANA/AdvCiv 1852eea5, taken before patching.
# They cover both emergency drafting and real diplomacy (proposal, acceptance,
# price and denial). No Git checkout, compiler, Civ4 installation or network needed.
UNCHANGED = {
    "CvCityAI.cpp": {
        "CvCityAI::AI_doDraft": "3e6be79c712b59037f6f2417e88cf23a7b9b3166b81e53079115127ee392447a",
    },
    "CvCity.cpp": {
        "CvCity::canConscript": "6d8efcdf2db631520f103cee0d019ed9a202d9dda9f013b0a9ee126afe677ba5",
        "CvCity::conscript": "8ffda912424d4cd1a7d1a57176bc1986d35be8a716eece8f514295695d5c9450",
    },
    "CvPlayerAI.cpp": {
        "CvPlayerAI::AI_getStrategyRand": "ab2f6ac4faeea76863f3bb3fcb305255808da7dc97a5ee3f72f94f63322f3932",
        "CvPlayerAI::AI_doDiplo": "434878a2e80e218b93a3506c80c6773e57b04c723c42c4440fc611c8106addd8",
        "CvPlayerAI::AI_contactRoll": "6a384f79f0403a1e4704bd005dac760ba0aedc90420acfb0d7f791f533280770",
        "CvPlayerAI::AI_tradeAcceptabilityThreshold": "05676f10ef92401fe874f04e4c478409444fa33e4fc8e672cdeb5b0dd9a22c49",
        "CvPlayerAI::AI_considerOffer": "f3864828443ff8d0fb2907e388561feebc48f8c0378c575c74ac2ab9043936b9",
    },
    "CvPlayer.cpp": {
        "CvPlayer::canTradeItem": "5a4f99283a7a77fda67cc9d41cda543ce65bbb3aff1e48dd216dbe2cf46d00f8",
        "CvPlayer::canPossiblyTradeItem": "51e39efdc4b1eb9f270bad5acbe0dc8099e82879e04577c498261b5f5d124722",
        "CvPlayer::getTradeDenial": "30d32832c0badbb5f42bf562ccf15a794823bb79934713de165d62b231ebc0f8",
    },
    "CvTeamAI.cpp": {
        "CvTeamAI::AI_techTrade": "fb5ca77b27e16ac3d69c872915da123ff1807362787ae62df99220d4b7019018",
        "CvTeamAI::AI_techTradeVal": "da58616931e45204695a7320cece663e0965719dd31eedfa9e603deee3158e2c",
    },
}


class DecisionBoundaries(unittest.TestCase):
    def test_preserved_decisions(self):
        for filename, entries in UNCHANGED.items():
            cpp = source(filename)
            for name, expected in entries.items():
                with self.subTest(function=name):
                    self.assertEqual(digest(function(cpp, name)), expected)

    def test_emergency_drafting(self):
        draft = function(source("CvCityAI.cpp"), "CvCityAI::AI_doDraft")
        # Each clear of bWait bypasses the routine probability. The pinned
        # complete body above also guards earlier population/happiness checks.
        order = [
            "if (isBarbarian() || !canConscript()) return;",
            "if (bForce) { conscript(); return; }",
            "if (kOwner.AI_isDoStrategy(AI_STRATEGY_TURTLE))",
            "if (getConscriptAngerTimer() == 0 || AI_countWorkedPoorPlots() > 0) bWait = false;",
            "if (bWait && bDanger)",
            "if (iOurDefense < iEnemyOffense) bWait = false;",
            "if (bWait) { if (SyncRandSuccess100(AI_buildUnitProb(true))",
            "(getConscriptAngerTimer() == 0 || isNoUnhappiness()) && (bGoodValue || bTooMuchPop)",
            "if (!bWait) conscript();",
        ]
        cpp = tokens(draft)
        indices = [cpp.index(tokens(fragment)) for fragment in order]
        self.assertEqual(indices, sorted(indices))

    def test_draft_scenarios(self):
        # Bounded fixture for the pinned control flow: two cities, zero XP,
        # neutral speed/power, good conversion, no anger and an illustrative
        # roll of 20. The ordinary low-end floor for this city is 25 - 2*2.
        def drafts(raw=0, legacy=0, legal=True, barb=False, force=False,
                   city_gates=True, turtle=False, outmatched=False):
            if barb or not legal:
                return False
            if force:
                return True
            if not city_gates:
                return False
            if turtle or outmatched:
                return True
            base = legacy if raw < 0 else raw
            chance = 0 if raw == 0 else max(21, min(60, base))
            return 20 < chance

        for changes, expected in (
            ({"force": True, "legal": False}, False), ({"force": True, "barb": True}, False),
            ({"force": True, "city_gates": False}, True), ({"turtle": True}, True),
            ({"outmatched": True}, True), ({"outmatched": True, "city_gates": False}, False),
            ({"raw": -1, "legacy": 0}, True), ({"raw": 0, "legacy": 0}, False),
            ({"raw": 0, "legacy": 80}, False),
        ):
            with self.subTest(changes=changes):
                self.assertEqual(drafts(**changes), expected)

    def test_draft_zero_and_training_routing(self):
        cpp = function(source("CvCityAI.cpp"), "CvCityAI::AI_buildUnitProb")
        adjustment = cpp[cpp.index("int iXPWeight"):]
        self.assertEqual(digest(adjustment), "0f01a6688dc05fa9a2bdbbef939623f91713155dedaf2e497a72e081f677d987")
        before = tokens(cpp[:cpp.index("int iXPWeight")])
        self.assertRegex(before, r"if \( bDraft & & \w+ \. isNonEmergencyDraftDisabled \( \) \) return 0 ;")
        self.assertRegex(before, r"bDraft \? \w+ \. getDraftUnitProb \( \) : \w+ \. getBuildUnitProb \( \)")
        header = tokens(source("CvInfo_Civilization.h"))
        self.assertIn(tokens("isNonEmergencyDraftDisabled() const { return m_iDraftUnitProb == 0; }"), header)

    def test_groundbreaker_scope(self):
        cpp = source("CvPlayerAI.cpp")
        begin = cpp.index("//Tech Groundbreaker")
        end = cpp.index("if (AI_atVictoryStage(AI_VICTORY_CULTURE3))", begin)
        block = tokens(cpp[begin:end])
        for fragment in (
            "!GC.getGame().isOption(GAMEOPTION_NO_TECH_TRADING) && !isBarbarian() && iPathLength <= 1 && eFromPlayer == NO_PLAYER",
            "if (kTech.isTechTrading() || kTeam.isTechTrading())",
            "if (AI_checkTechGroundbreaker())",
        ):
            self.assertIn(tokens(fragment), block)
        self.assertEqual(cpp.count("AI_checkTechGroundbreaker()"), 2)  # definition and single caller
        # Once admitted, the entire partner/competitor/bonus calculation is
        # unchanged; only the turn-based gate above it is independently tunable.
        bonus = cpp[cpp.index("int iAlreadyKnown", begin):cpp.index("iValue /= 100;", begin) + len("iValue /= 100;")]
        self.assertEqual(digest(bonus), "9e502c84ab5a8325850cc2f89bdf30756ea779eaba2222565e93d9171837c270")


def load_override(spec, xml, inherited=-1):
    # Model the validated optional-reader contract pinned in test_xml_contract.
    record = ET.fromstring(xml) if isinstance(xml, str) else xml
    namespace = record.tag[:-len("LeaderHeadInfo")]
    names, maximum = spec
    for name in names:
        child = record.find(namespace + name)
        if child is not None and 0 <= int(child.text) <= maximum:
            return int(child.text)
    return inherited


def leader(*fields):
    return "<LeaderHeadInfo>" + "".join("<{0}>{1}</{0}>".format(k, v) for k, v in fields) + "</LeaderHeadInfo>"


class OptionalXml(unittest.TestCase):
    def test_xml_contract(self):
        cpp = source("CvInfo_Civilization.cpp")
        reader = tokens(function(cpp, "CvLeaderHeadInfo::read", "CvXMLLoadUtility"))
        helper = tokens(function(cpp, "CvLeaderHeadInfo::readPersonalityValue"))
        for fragment in (
            "if (!kXML.GetChildXmlValByName(&iValue, szTag, -1)) return false;",
            "if (iValue < iMin || iValue > iMax) return false;",
            "iOverride = iValue; return true;",
        ):
            self.assertIn(tokens(fragment), helper)
        for names, maximum in (DRAFT, TECH):
            field = "m_" + names[-1]
            self.assertIn(tokens(field + "(-1)"), tokens(cpp))
            limit = "100" if maximum == 100 else "iMaxGroundbreakerOneIn"
            calls = ['readPersonalityValue(*pXML, %s, "%s", %s)' % (field, name, limit)
                     for name in names]
            if maximum == 100:
                fragment = "if (!%s) %s;" % tuple(calls)
            else:
                self.assertIn(tokens("int const iMaxGroundbreakerOneIn = 1000;"), reader)
                fragment = "if (%s) { %s; }" % (" && ".join("!" + call for call in calls[:-1]), calls[-1])
            self.assertIn(tokens(fragment), reader)

    def test_optional_schema_and_stock_fallback(self):
        xdr = ET.parse(XML / "CIV4CivilizationsSchema.xml")
        ns = {"x": "urn:schemas-microsoft-com:xml-data"}
        elements = xdr.findall("x:ElementType", ns)
        rules = {node.attrib["name"]: node for node in elements}
        slots = rules["LeaderHeadInfo"].findall("x:element", ns)
        names = [slot.attrib["type"] for slot in slots]
        for tags, _ in (DRAFT, TECH):
            positions = [names.index(tag) for tag in tags]
            self.assertEqual(positions, sorted(positions))
            for tag in tags:
                self.assertEqual(sum(n.attrib["name"] == tag for n in elements), 1)
                self.assertEqual(rules[tag].get("{urn:schemas-microsoft-com:datatypes}type"), "int")
                self.assertEqual(names.count(tag), 1)
                slot = slots[names.index(tag)]
                self.assertEqual(slot.get("minOccurs"), "0")
                self.assertEqual(slot.get("maxOccurs", "1"), "1")

        roster = ET.parse(XML / "CIV4LeaderHeadInfos.xml")
        stock = {"l": "x-schema:CIV4CivilizationsSchema.xml"}
        records = roster.findall(".//l:LeaderHeadInfo", stock)
        self.assertTrue(records)
        for record in records:
            for tag in DRAFT[0] + TECH[0]:
                self.assertIsNone(record.find("l:" + tag, stock))
        # Actual roster samples include the barbarian's empty ContactRands.
        samples = {"LEADER_BARBARIAN": (50, 0), "LEADER_ALEXANDER": (35, 5),
                   "LEADER_ASOKA": (20, 2)}
        for record in records:
            key = record.findtext("l:Type", namespaces=stock)
            if key not in samples:
                continue
            training = int(record.findtext("l:iBuildUnitProb", namespaces=stock))
            contact = record.findtext("l:ContactRands/l:ContactRand[l:ContactType='CONTACT_TRADE_TECH']/l:iContactRand",
                                      default="0", namespaces=stock)
            resolved = tuple(legacy if raw < 0 else raw for raw, legacy in
                             ((load_override(DRAFT, record), training), (load_override(TECH, record), int(contact))))
            self.assertEqual(resolved, samples.pop(key))
        self.assertFalse(samples, "Missing stock fixture")
        self.assertIn(tokens("return m_piContactRand ? m_piContactRand[i] : 0;"),
                      tokens(function(source("CvInfo_Civilization.cpp"), "CvLeaderHeadInfo::getContactRand")))
        header = tokens(source("CvInfo_Civilization.h"))
        for field, fallback in (("m_iDraftUnitProb", "getBuildUnitProb()"),
                                ("m_iTechTradePossibilityMod", "getContactRand(CONTACT_TRADE_TECH)")):
            raw = tokens(field + " < 0 ? " + fallback + " : " + field)
            explicit = tokens(field + " >= 0 ? " + field + " : " + fallback)
            self.assertTrue(raw in header or explicit in header, "live fallback for " + field)

    def test_presence_precedence_inheritance_and_range(self):
        for spec in (DRAFT, TECH):
            names, maximum = spec
            with self.subTest(names=names):
                self.assertEqual(load_override(spec, leader()), -1)
                for i, name in enumerate(names):
                    for value in (0, 1, maximum):
                        # Earliest valid spelling wins, even if its value is zero.
                        later = [(alias, 7) for alias in names[i+1:]]
                        self.assertEqual(load_override(spec, leader((name, value), *later)), value)
                    for invalid in (-1, MIN_INT, maximum + 1, 2000000, MAX_INT):
                        self.assertEqual(load_override(spec, leader((name, invalid))), -1)
                        self.assertEqual(load_override(spec, leader((name, invalid)), 14), 14)
                    earlier = [(alias, -1) for alias in names[:i]]
                    self.assertEqual(load_override(spec, leader(*earlier, (name, 9))), 9)
                for default in (0, 12, maximum):
                    inherited = load_override(spec, leader((names[0], default)))
                    self.assertEqual(load_override(spec, leader(), inherited), default)
                    self.assertEqual(load_override(spec, leader((names[0], -1)), inherited), default)
                    self.assertEqual(load_override(spec, leader((names[-1], 4)), inherited), 4)
        # Crossing the legacy settings in both directions catches max/min coupling.
        for spec, legacy, explicit in ((DRAFT, 65, 5), (DRAFT, 5, 65),
                                       (TECH, 2, 10), (TECH, 10, 2), (TECH, 0, 2)):
            raw = load_override(spec, leader((spec[0][0], explicit)))
            self.assertEqual(raw if raw >= 0 else legacy, explicit)


def checked_int(node, value):
    """Evaluate the production RHS with positive C++ division and signed-int bounds."""
    if isinstance(node, ast.Name) and node.id == "iModulus":
        return value
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    operators = {ast.Add: operator.add, ast.FloorDiv: operator.floordiv,
                 ast.Mult: operator.mul, ast.Mod: operator.mod}
    if not isinstance(node, ast.BinOp) or type(node.op) not in operators:
        raise ValueError("Unexpected operation in modulus scaling")
    result = operators[type(node.op)](checked_int(node.left, value), checked_int(node.right, value))
    if not 0 <= result <= MAX_INT:
        raise OverflowError("Scaling does not fit a signed 32-bit int")
    return result


class IntegerScaling(unittest.TestCase):
    def test_production_scaling_and_illustrative_turns(self):
        cpp = source("CvPlayerAI.cpp")
        cpp = function(cpp, "CvPlayerAI::AI_checkTechGroundbreaker")
        start = cpp.index("if (GET_TEAM(getTeam()).isTechTrading() && iModulus > 1)")
        end = cpp.index("if (iModulus == 1)", start)
        block = re.sub(r"//[^\n]*", "", cpp[start:end])
        assignment = re.search(r"\)\s*\{?\s*iModulus\s*=\s*([^;]+);", block).group(1)
        expr = ast.parse(assignment.replace("/", "//").strip(), mode="eval").body

        def modulus(value, trading):
            return checked_int(expr, value) if trading and value > 1 else value

        for value in list(range(1001)) + [1001, 2000000, MAX_INT // 3, MAX_INT // 3 + 1, MAX_INT - 1, MAX_INT]:
            self.assertEqual(modulus(value, False), value)
            self.assertEqual(modulus(value, True), value * 3 // 5 if value > 1 else value)
        for value, counts in ((0, (0, 0)), (1, (60, 60)), (2, (30, 60)), (10, (6, 10))):
            for trading, expected in enumerate(counts):
                m = modulus(value, trading)
                hits = sum(1 for seed in range(60) if m > 0 and seed % m == 0)
                self.assertEqual(hits, expected, (value, trading))


class TurnGate(unittest.TestCase):
    def test_turn_gate_inputs_and_rng(self):
        cpp = source("CvPlayerAI.cpp")
        gate = tokens(function(cpp, "CvPlayerAI::AI_checkTechGroundbreaker"))
        for fragment in ("if (iModulus <= 0) return false;", "if (iModulus == 1) return true;",
                         "int const iTurn = GC.getGame().getGameTurn();",
                         "if (!kPersonality.hasTechGroundbreakerCheckOneIn()) return AI_getStrategyRand(iTurn) % iModulus == 0;",
                         "CvRandom kTurnRand;", "kTurnRand.init(uiTurn ^ uiPlayerKey);",
                         "return kTurnRand.get(iModulus) == 0;"):
            self.assertIn(tokens(fragment), gate)
        for rng in ("SyncRand", "getSorenRand", "getMapRand", "getASyncRand"):
            self.assertNotIn(rng, gate)
        self.assertIn("pStream->Read(&m_iStrategyRand);", cpp)
        self.assertIn("pStream->Write(m_iStrategyRand);", cpp)
        self.assertIn(tokens("hasTechGroundbreakerCheckOneIn() const { return m_iTechTradePossibilityMod >= 0; }"),
                      tokens(source("CvInfo_Civilization.h")))

    def test_engine_roll_domain(self):
        # CvRandom maps the high 16 bits to floor(word*N/65536). Count every
        # possible input word. These are finite-domain counts, not turn samples.
        for n, expected in ((1, 65536), (2, 32768), (6, 10923), (10, 6554),
                            (600, 110), (1000, 66)):
            self.assertEqual(sum(word*n // 65536 == 0 for word in range(65536)), expected)


def cpp_gate_fixture():
    """Run the original C++03 gate, legacy roll and CvRandom draw with isolated inputs."""
    cpp = source("CvPlayerAI.cpp")
    rng = source("CvRandom.cpp")
    defs = "\n".join(re.findall(r"^#define RANDOM_\w+[^\n]+", rng, re.M))
    # Only engine state access / XML storage are stubbed. No synchronized RNG
    # accessor is supplied, so adding such a call fails this fixture at compile time.
    harness = r'''
#include <cassert>
#include <climits>
#include <iostream>
typedef char TCHAR;
#define FAssert assert
#define MAX_UNSIGNED_INT UINT_MAX
#define MAX_UNSIGNED_SHORT USHRT_MAX
#define MAX_INT INT_MAX
enum { MAX_PLAYERS = 19 };
struct CvLeaderHeadInfo {
    int raw, legacy;
    int getTechTradePossibilityMod() const { return raw < 0 ? legacy : raw; }
    bool hasTechGroundbreakerCheckOneIn() const { return raw >= 0; }
};
struct Engine {
    CvLeaderHeadInfo info;
    bool trading;
    int turn;
    const CvLeaderHeadInfo& getInfo(int) const { return info; }
    const Engine& getGame() const { return *this; }
    const Engine& getLogger() const { return *this; }
    bool isEnabledRand() const { return false; }
    bool isTechTrading() const { return trading; }
    int getGameTurn() const { return turn; }
} GC;
#define GET_TEAM(id) GC
struct CvRandom {
    unsigned int m_uiRandomSeed;
    void init(unsigned long seed) { m_uiRandomSeed = static_cast<unsigned int>(seed); }
    void printToLog(const TCHAR*, unsigned short, int, int) { assert(false); }
    unsigned short getInt(unsigned short, const TCHAR*, int, int);
    unsigned short get(int n) { assert(n >= 0 && n <= USHRT_MAX); return getInt(n, 0, 0, 0); }
};
struct CvPlayerAI {
    unsigned int m_iStrategyRand;
    int slot, era;
    int getTeam() const { return 0; }
    int getID() const { return slot; }
    int getPersonalityType() const { return 0; }
    int getCurrentEra() const { return era; }
    int AI_getStrategyRand(int) const;
    bool AI_checkTechGroundbreaker() const;
};
'''
    harness += defs + "\n" + function(rng, "CvRandom::getInt", "unsigned short")
    harness += "\n" + function(cpp, "CvPlayerAI::AI_getStrategyRand")
    harness += "\n" + function(cpp, "CvPlayerAI::AI_checkTechGroundbreaker")
    harness += r'''
int main()
{
    assert(UINT_MAX == 4294967295u && USHRT_MAX == 65535);
    CvPlayerAI player;
    while (std::cin >> GC.info.raw >> GC.info.legacy >> GC.trading >> GC.turn
                    >> player.m_iStrategyRand >> player.slot >> player.era)
    {
        std::cout << player.AI_checkTechGroundbreaker() << '\n';
    }
}
'''
    # Compare to an independently computed unsigned-32-bit oracle. Vary the
    # ordering and reconstruct the input state in a fresh process as on reload.
    mask = 2**32 - 1
    def expected(row):
        raw, legacy, trading, turn, seed, slot, era = row
        n = raw if raw >= 0 else legacy
        if trading and n > 1:
            n = n*3 // 5
        if n <= 1:
            return int(n == 1)
        if raw < 0:
            shift = (turn + era) % 24
            rotated = (seed << shift) + (seed >> (24 - shift))
            return int(((2654435761 * rotated & mask) >> 1) % n == 0)
        mixed = (turn * 2654435761) & mask
        key = mixed ^ (mixed >> 16) ^ (seed * 19 + slot)
        word = ((1103515245 * key + 12345) & mask) >> 16
        return int(word * n // 65536 == 0)

    rows = []
    for seed, slot in ((0, 0), (37, 3), (37, 4), (38, 3), (8190, 17)):
        for n in (0, 1, 2, 7, 10, 1000):
            for trading in (0, 1):
                for turn in (*range(96), 65536, MAX_INT):
                    rows.append((n, 37, trading, turn, seed, slot, 0))
    for legacy in (-1, 0, 1, 2, 10, 1000, 1001, 2000000, MAX_INT):
        for trading in (0, 1):
            for turn in range(72):
                rows.append((-1, legacy, trading, turn, 37, 3, 2))
    # Explicit turn rolls can differ across two turns 24 apart and across
    # player slots/seeds. An omitted leader repeats at a fixed era.
    sample = lambda seed, slot: [expected((7, 0, 0, t, seed, slot, 0)) for t in range(96)]
    pattern = sample(37, 3)
    assert pattern[:24] != pattern[24:48] and pattern != sample(37, 4) and pattern != sample(38, 3)

    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "fixture.cpp"
        exe = Path(tmp) / "fixture"
        src.write_text(harness)
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic-errors",
                        "-Wall", "-Wextra", "-Werror", str(src), "-o", str(exe)], check=True)
        for sequence in (rows, list(reversed(rows))):
            data = "".join(" ".join(map(str, row)) + "\n" for row in sequence)
            run = subprocess.run([str(exe)], input=data, text=True, capture_output=True, check=True)
            if [int(v) for v in run.stdout.splitlines()] != [expected(row) for row in sequence]:
                raise AssertionError("C++ gate differed from the turn/legacy oracle")
    print("PASS: C++03 production gate on %d inputs, replayed in reverse in a fresh process" % len(rows))


if __name__ == "__main__":
    if "--cpp-fixture" in sys.argv:
        sys.argv.remove("--cpp-fixture")
        cpp_gate_fixture()
    unittest.main(verbosity=2)
