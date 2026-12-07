#!/usr/bin/env python3
"""Measure the actual promotion-expiry loop's probes against the baseline map."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--negative-control", type=Path,
                    help="run against the previous CvUnit.cpp")
args = parser.parse_args()
source = (args.negative_control or ROOT / "CvGameCoreDLL/CvUnit.cpp").read_text(encoding="latin-1")
enum_map = (ROOT / "CvGameCoreDLL/EnumMap.h").read_text(encoding="latin-1")
enum_map = enum_map.split("#define ArrayEnumMapBase", 1)[1]
unit_header = (ROOT / "CvGameCoreDLL/CvUnit.h").read_text(encoding="latin-1")
enum_traits = (ROOT / "CvGameCoreDLL/EnumTraits.h").read_text(encoding="latin-1")
assert "ArrayEnumMap<PromotionTypes,int,int> m_aiPromotionExpireTurns;" in unit_header
assert "bool bEAGER_ALLOC = false" in enum_map
assert "static T const none = 0;" in enum_traits


def actual_block(text, signature):
    match = re.search(signature + r"\s*\{", text)
    assert match, signature
    start, end, depth = match.start(), match.end(), 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


expiry = actual_block(source, r"void CvUnit::doExpireTempPromotions\(\)")
guard = "m_aiPromotionExpireTurns.isAnyNonDefault()"
assert (guard not in expiry) if args.negative_control else (guard in expiry)
# XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
info = (ROOT / "CvGameCoreDLL/CvInfo_Unit.cpp").read_text(encoding="latin-1")
read_duration = re.search(
    r'pXML->GetChildXmlValByName\(&m_iExpireTurns, "iExpireTurns", [^;]+;', info
).group()
grant = actual_block(source, r"void CvUnit::setHasPromotion\(PromotionTypes ePromotion, bool bNewValue\)")
grant_duration = grant.split("// XANA: 05-17-2025 Timed Promotion Expiry Turns")[1]
schedule = actual_block(source, r"static int promotionExpireTurn\(int iTurns\)")
# XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
records = ET.parse(ROOT / "Assets/XML/Units/CIV4PromotionInfos.xml").findall(".//{*}PromotionInfo")
timed = [(i, row.findtext("{*}Type"), row.findtext("{*}iExpireTurns"))
         for i, row in enumerate(records) if row.findtext("{*}iExpireTurns")]
assert timed == [(0, "PROMOTION_COMBAT1", "3"), (1, "PROMOTION_COMBAT2", "7"),
                 (2, "PROMOTION_COMBAT3", "16")], timed
assert len(records) > 5

fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstddef>
#include <iostream>

enum { promotionCount = @PROMOTIONS@, lastPromotion = promotionCount - 1 };
bool const oldSource = @OLD_SOURCE@;

// Integer ArrayEnumMap's selection and reads are real code. The storage and
// setter are stand-ins and do not attempt to emulate serialization.
struct DeadlineMap {
    typedef int CompactE;
    typedef int CompactV;
    typedef unsigned BitBlock;
    enum { bLAZY_ALLOC = true, bSTATIC_MEMORY = false, bBIT_BLOCKS = false,
           iSTATIC_ARRAY_SIZE = 0, vDEFAULT = 0, cvDEFAULT = 0 };
    #define BITSIZE(T) (sizeof(T) * CHAR_BIT)
    #define FOR_EACH_KEY(Key) for (int Key=0; Key<getLength(); ++Key)
    bool allocated;
    int turns[promotionCount];
    mutable int prefixProbes;
    DeadlineMap() : allocated(false), prefixProbes(0) {
        for (int i=0; i<promotionCount; ++i) turns[i]=0;
    }
    static int getLength() { return promotionCount; }
    int const* values() const { return allocated ? turns : NULL; }
    int getUnsafe(int key) const { ++prefixProbes; return getCompact(key); }
    void set(int key, int turn) {
        if (turn != 0) allocated = true;
        if (allocated) turns[key]=turn;
    }
    @MAP@
    #undef FOR_EACH_KEY
    #undef BITSIZE
};

// XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
typedef int PromotionTypes;
typedef long __int64;
typedef char Require64BitLong[sizeof(__int64) == 8 ? 1 : -1];
int const MAX_INT = INT_MAX;
#define FAssertMsg(condition, message) assert(condition)
struct Xml {
    int const* duration;
    void GetChildXmlValByName(int* out, const char*, int defaultValue) const {
        *out = (duration == NULL ? defaultValue : *duration);
    }
};
struct PromotionInfo {
    int m_iExpireTurns;
    void read(Xml const* pXML) { @READ_DURATION@ }
    int getExpireTurns() const { return m_iExpireTurns; }
};
struct CvGame {
    int getGameTurn() const { return 12; }
    char getGameSpeedType() const { return 0; }
};
struct SpeedInfo { int getTrainPercent() const { return 100; } };
struct Globals {
    PromotionInfo promos[promotionCount];
    CvGame game;
    CvGame const& getGame() const { return game; }
    PromotionInfo const& getInfo(PromotionTypes promotion) const { return promos[promotion]; }
    SpeedInfo getInfo(char) const { return SpeedInfo(); }
} GC;
@SCHEDULE@
// XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
#define FOR_EACH_ENUM(Promotion) for (int eLoopPromotion=0; eLoopPromotion<promotionCount; ++eLoopPromotion)
struct CvUnit {
    bool held[promotionCount];
    DeadlineMap m_aiPromotionExpireTurns;
    mutable int flagProbes, deadlineProbes;
    CvUnit() : flagProbes(0), deadlineProbes(0) {
        for (int i=0; i<promotionCount; ++i) held[i]=false;
    }
    bool isHasPromotion(int p) const { ++flagProbes; return held[p]; }
    int getPromotionExpireTurn(int p) const {
        ++deadlineProbes;
        return m_aiPromotionExpireTurns.getCompact(p);
    }
    void setHasPromotion(int p, bool value) {
        held[p]=value;
        if (!value) m_aiPromotionExpireTurns.set(p,0);
    }
    void grant(int p, int duration) {
        held[p]=true;
        m_aiPromotionExpireTurns.set(p,duration);
    }
    // XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
    void setPromotionExpireTurn(int p, int turn) { m_aiPromotionExpireTurns.set(p, turn); }
    void grantFromXml(int ePromotion, int const* duration) {
        Xml xml = {duration};
        GC.promos[ePromotion].read(&xml);
        held[ePromotion] = true;
        int const iChange = 1;
        @GRANT_DURATION@
    }
    // XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
    void doExpireTempPromotions();
};
@METHOD@

void verifyUnallocated(bool hasUntimed) {
    CvUnit unit;
    // XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
    if (hasUntimed) unit.grantFromXml(3, NULL);
    // XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
    assert(!unit.m_aiPromotionExpireTurns.isAllocated());
    unit.doExpireTempPromotions();
    assert(unit.held[3] == hasUntimed);
    assert(!unit.m_aiPromotionExpireTurns.isAllocated());
    assert(unit.m_aiPromotionExpireTurns.prefixProbes == 0);
    assert(unit.flagProbes == (oldSource ? promotionCount : 0));
    assert(unit.deadlineProbes == ((oldSource && hasUntimed) ? 1 : 0));
}

void verifyCleared() {
    CvUnit unit;
    unit.grant(1, 13);
    unit.setHasPromotion(1, false);
    unit.grant(3, 0);
    assert(unit.m_aiPromotionExpireTurns.isAllocated());
    unit.doExpireTempPromotions();
    assert(unit.held[3] && !unit.held[1]);
    assert(unit.m_aiPromotionExpireTurns.prefixProbes == (oldSource ? 0 : promotionCount));
    assert(unit.flagProbes == (oldSource ? promotionCount : 0));
    assert(unit.deadlineProbes == (oldSource ? 1 : 0));
}

void verifyPositive(int promotion, int deadline) {
    CvUnit unit;
    unit.grant(promotion, deadline);
    unit.doExpireTempPromotions();
    assert(unit.held[promotion] == (deadline > 12));
    assert(unit.m_aiPromotionExpireTurns.getCompact(promotion) ==
           (deadline > 12 ? deadline : 0));
    assert(unit.flagProbes == promotionCount);
    assert(unit.deadlineProbes == 1);
    assert(unit.m_aiPromotionExpireTurns.prefixProbes == (oldSource ? 0 : promotion + 1));
}

int main() {
    verifyUnallocated(false);
    verifyUnallocated(true);
    verifyCleared();
    verifyPositive(0, 11);
    verifyPositive(1, 12);
    verifyPositive(2, 13);
    verifyPositive(lastPromotion, 12);

    // XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path
    CvUnit declared;
    int const permanent = 0, infinite = -5, finite = 3;
    declared.grantFromXml(3, &permanent);
    assert(!declared.m_aiPromotionExpireTurns.isAllocated());
    declared.grantFromXml(4, &infinite);
    assert(declared.getPromotionExpireTurn(4) == -1);
    declared.grantFromXml(5, &finite);
    assert(declared.getPromotionExpireTurn(5) == 15);
    // XANA: 12-07-2026 ChatGPT exercise omitted promotion duration through the grant path

    CvUnit mixed;
    mixed.grant(0, -1); // Infinite remains retained.
    mixed.grant(1, 12);
    mixed.grant(3, 0);
    mixed.m_aiPromotionExpireTurns.set(4, 12); // A stale deadline on an absent promotion.
    mixed.doExpireTempPromotions();
    assert(mixed.held[0] && !mixed.held[1] && mixed.held[3] && !mixed.held[4]);
    assert(mixed.m_aiPromotionExpireTurns.getCompact(0) == -1);
    assert(mixed.m_aiPromotionExpireTurns.getCompact(1) == 0);
    assert(mixed.m_aiPromotionExpireTurns.getCompact(3) == 0);
    assert(mixed.m_aiPromotionExpireTurns.getCompact(4) == 12);

    std::cout << (oldSource ? "Old" : "New") << " expiry outcomes match, "
              << (oldSource ? promotionCount : 0) << " flag probes on an unallocated map.\n";
    if (!oldSource) {
        std::cout << "Additional allocated-map prefix: 1-3 integer probes for stock timers, "
                  << promotionCount << " worst case. A cleared map performs "
                  << promotionCount << " integer probes but no promotion flag probes.\n";
    }
}
'''.replace("@PROMOTIONS@", str(len(records))).replace(
    "@OLD_SOURCE@", "true" if args.negative_control else "false").replace(
    "@METHOD@", expiry).replace("@READ_DURATION@", read_duration).replace(
    "@SCHEDULE@", schedule).replace("@GRANT_DURATION@", grant_duration).replace(
    "@MAP@", "\n\n".join(actual_block(enum_map, signature) for signature in (
        r"static int arraySize\(\)", r"bool isAnyNonDefault\(\) const",
        r"int keyToIndex\(CompactE ceKey\) const", r"CompactV getCompact\(CompactE ceKey\) const",
        r"bool isAllocated\(\) const",
    )))

with tempfile.TemporaryDirectory(prefix="promotion-expiry-empty-") as out:
    src, target = Path(out) / "check.cpp", Path(out) / "check"
    src.write_text(fixture)
    subprocess.run([
        os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic", "-Wall", "-Wextra",
        "-Werror", "-fno-exceptions", "-no-pie", "-fsanitize=address,undefined",
        "-fno-sanitize-recover=undefined", str(src), "-o", str(target)
    ], check=True)
    env = os.environ.copy()
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    subprocess.run([str(target)], check=True, env=env)
