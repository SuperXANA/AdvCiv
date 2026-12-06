#!/usr/bin/env python3
"""Check the actual XP modifier methods in a focused C++03 fixture."""
import argparse
import os
import pathlib
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

root = pathlib.Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--negative-control", type=pathlib.Path,
                    help="run the same fixture using the prior CvUnit.cpp")
parser.add_argument("--sanitize", action="store_true")
args = parser.parse_args()
source = (args.negative_control or root / "CvGameCoreDLL/CvUnit.cpp").read_text()
header = (root / "CvGameCoreDLL/CvUnit.h").read_text()
enum_map = (root / "CvGameCoreDLL/EnumMap.h").read_text().split("#define ArrayEnumMapBase", 1)[1]


def extract(text, signature):
    match = re.search(signature + r"\s*\{", text)
    assert match, signature
    start, pos, depth = match.start(), match.end(), 1
    while depth:
        depth += (text[pos] == "{") - (text[pos] == "}")
        pos += 1
    return text[start:pos]


def method(name):
    return extract(source, r"(?:int|void) CvUnit::" + name + r"\([^)]*\)(?: const)?")


promotions = ET.parse(root / "Assets/XML/Units/CIV4PromotionInfos.xml").getroot()
ns = {"c": "x-schema:CIV4UnitSchema.xml"}
records = promotions.findall("c:PromotionInfos/c:PromotionInfo", ns)
assert len(records) > 32

names = ["getXPValueAttackModifier", "changeXPValueAttackModifier",
         "getXPValueDefenseModifier", "changeXPValueDefenseModifier",
         "updateXPValueModifiers", "attackXPValue", "defenseXPValue"]
declarations = []
for name in names:
    declarations.append(next(line.split("//")[0].strip() for line in header.splitlines()
                             if re.search(r"\b" + name + r"\(", line)
                             and line.split("//")[0].strip().endswith(";")))
read = source[source.index("void CvUnit::read("):source.index("void CvUnit::write(")]
assert read.index("m_abHasPromotion.read") < read.index("updateXPValueModifiers();")
assert read.count("updateXPValueModifiers();") == 1
assert "ArrayEnumMap<PromotionTypes,bool> m_abHasPromotion;" in header
assert ("m_abHasPromotion.isAnyNonDefault()" not in method("updateXPValueModifiers")
        if args.negative_control else
        "m_abHasPromotion.isAnyNonDefault()" in method("updateXPValueModifiers"))
fixture = r'''
#include <cassert>
#include <climits>
#include <cstddef>

enum { promotionCount = @PROMOTION_COUNT@, lastPromotion = promotionCount - 1 };

// Use the baseline's dynamic bit-block settings for PromotionTypes,bool.
// Backend storage and counters are stand-ins. Its read-only detection methods
// below are extracted verbatim from the ArrayEnumMap implementation.
struct PromotionMap {
    typedef unsigned BitBlock;
    #define BITSIZE(T) (sizeof(T) * CHAR_BIT)
    enum { bSTATIC_MEMORY = false, bBIT_BLOCKS = true, bLAZY_ALLOC = true,
           iSTATIC_ARRAY_SIZE = 0, cvDEFAULT = 0, vDEFAULT = 0,
           numBlocks = (promotionCount + BITSIZE(BitBlock) - 1) / BITSIZE(BitBlock) };
    BitBlock bits[numBlocks];
    bool allocated;

    PromotionMap() : allocated(false) {
        for (int i=0; i<numBlocks; ++i) bits[i]=0;
    }
    unsigned const* values() const { return allocated ? bits : NULL; }
    static int getLength() { return promotionCount; }
    bool getUnsafe(int i) const {
        return allocated && (bits[i / BITSIZE(BitBlock)] &
                (1u << (i % BITSIZE(BitBlock))));
    }
    void set(int i, bool value) {
        unsigned mask = 1u << (i % BITSIZE(BitBlock));
        if (value) {
            allocated = true;
            bits[i / BITSIZE(BitBlock)] |= mask;
        }
        else if (allocated)
            bits[i / BITSIZE(BitBlock)] &= ~mask;
    }
    #define FOR_EACH_KEY(Key) for (int Key=0; Key<getLength(); ++Key)
    @ENUM_MAP@
    #undef FOR_EACH_KEY
    #undef BITSIZE
};

struct PromotionInfo {
    int attack, defense;
    int getXPValueAttackChange() const { return attack; }
    int getXPValueDefenseChange() const { return defense; }
};
struct Globals {
    PromotionInfo entries[promotionCount];
    PromotionInfo const& getInfo(int index) const { return entries[index]; }
} GC = {{{3,2},{-1,4}}};
#define FOR_EACH_ENUM(Dummy) for (int eLoopPromotion=0; eLoopPromotion<promotionCount; ++eLoopPromotion)
struct UnitInfo {
    int getXPValueAttack() const { return 4; }
    int getXPValueDefense() const { return 2; }
};
struct CvUnit {
    int m_iXPValueAttackModifier, m_iXPValueDefenseModifier;
    mutable int promotionProbes;
    PromotionMap m_abHasPromotion;
    bool barbarian, animal;
    UnitInfo info;
    UnitInfo* m_pUnitInfo;
    CvUnit() : m_iXPValueAttackModifier(0), m_iXPValueDefenseModifier(0),
        promotionProbes(0), barbarian(false), animal(false), m_pUnitInfo(&info) {}
    bool isHasPromotion(int promotion) const {
        ++promotionProbes;
        return m_abHasPromotion.getUnsafe(promotion);
    }
    bool isBarbarian() const { return barbarian; }
    bool isAnimal() const { return animal; }
    @DECLARATIONS@
};
@METHODS@

void checkEmpty(CvUnit& unit, bool allocated) {
    assert(unit.m_abHasPromotion.isAllocated()==allocated);
    assert(!unit.m_abHasPromotion.isAnyNonDefault());
    unit.m_iXPValueAttackModifier=29;
    unit.m_iXPValueDefenseModifier=-17;
    unit.promotionProbes=0;
    unit.updateXPValueModifiers();
    assert(unit.getXPValueAttackModifier()==0 && unit.getXPValueDefenseModifier()==0);
    assert(unit.m_abHasPromotion.isAllocated()==allocated);
    assert(unit.promotionProbes==(@OLD@ ? promotionCount : 0));
}

int main() {
    CvUnit unit;
    checkEmpty(unit, false);
    assert(unit.attackXPValue()==4 && unit.defenseXPValue()==2);
    unit.m_abHasPromotion.set(0,true);
    assert(unit.m_abHasPromotion.isAnyNonDefault());
    unit.promotionProbes=0;
    unit.updateXPValueModifiers();
    assert(unit.promotionProbes==promotionCount);
    assert(unit.attackXPValue()==7 && unit.defenseXPValue()==4);
    unit.updateXPValueModifiers();
    assert(unit.getXPValueAttackModifier()==3 && unit.getXPValueDefenseModifier()==2);
    unit.barbarian=true;
    assert(unit.attackXPValue()==6);
    unit.animal=true;
    assert(unit.attackXPValue()==7);
    unit.barbarian=unit.animal=false;
    unit.m_abHasPromotion.set(1,true);
    unit.updateXPValueModifiers();
    assert(unit.attackXPValue()==6 && unit.defenseXPValue()==8);
    unit.m_abHasPromotion.set(0,false);
    unit.updateXPValueModifiers();
    assert(unit.attackXPValue()==3 && unit.defenseXPValue()==6);
    unit.m_abHasPromotion.set(1,false);
    checkEmpty(unit, true);
    assert(unit.attackXPValue()==4 && unit.defenseXPValue()==2);
    GC.entries[lastPromotion].attack=5;
    GC.entries[lastPromotion].defense=-1;
    unit.m_abHasPromotion.set(lastPromotion,true);
    assert(unit.m_abHasPromotion.isAnyNonDefault());
    unit.updateXPValueModifiers();
    assert(unit.getXPValueAttackModifier()==5 && unit.getXPValueDefenseModifier()==-1);
    unit.m_abHasPromotion.set(lastPromotion,false);
    checkEmpty(unit, true);
    unit.changeXPValueAttackModifier(3);
    unit.changeXPValueDefenseModifier(2);
    assert(unit.attackXPValue()==7 && unit.defenseXPValue()==4);
    unit.changeXPValueAttackModifier(-3);
    unit.changeXPValueDefenseModifier(-2);
    assert(unit.attackXPValue()==4 && unit.defenseXPValue()==2);
}
'''.replace("@DECLARATIONS@", "\n".join(declarations)).replace(
    "@METHODS@", "\n\n".join(method(name) for name in names)).replace(
    "@ENUM_MAP@", "\n\n".join(extract(enum_map, signature) for signature in
                             (r"static int arraySize\(\)", r"bool isAnyNonDefault\(\) const",
                              r"bool isAllocated\(\) const"))).replace(
    "@PROMOTION_COUNT@", str(len(records))).replace(
    "@OLD@", "true" if args.negative_control else "false")
with tempfile.TemporaryDirectory() as temp:
    cpp = pathlib.Path(temp) / "xp.cpp"
    binary = pathlib.Path(temp) / "xp"
    cpp.write_text(fixture)
    flags = ["-std=c++03", "-pedantic-errors", "-Wall", "-Wextra", "-fno-exceptions"]
    if args.sanitize:
        flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
    subprocess.run(["g++"] + flags + [str(cpp), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], check=True, env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0"))

combat = next(p for p in records if p.findtext("c:Type", namespaces=ns) == "PROMOTION_COMBAT1")
assert combat.findtext("c:iXPValueAttackChange", namespaces=ns) == "3"
assert combat.findtext("c:iXPValueDefenseChange", namespaces=ns) == "2"
info_source = (root / "CvGameCoreDLL/CvInfo_Unit.cpp").read_text()
for tag in ("iXPValueAttackChange", "iXPValueDefenseChange"):
    assert re.search(r'GetChildXmlValByName\([^\n]*"' + tag + r'", 0\);', info_source)
schema = (root / "Assets/XML/Units/CIV4UnitSchema.xml").read_text()
for tag in ("iXPValueAttackChange", "iXPValueDefenseChange"):
    assert '<element type="' + tag + '" minOccurs="0"/>' in schema
text = (root / "Assets/XML/Text/CIV4GameText_gamemods_mlp.xml").read_text()
ET.fromstring(text)
assert "%d1_XPChange" in text and "%s2_TextInfo" in text and "%%" not in text
print("XP reconstruction, stacking/removal, declarations, XML defaults and text checks passed.")
print("Promotion flag lookups per empty unit: " +
      (str(len(records)) + " (prior source)" if args.negative_control else "0 (optimized source)"))
