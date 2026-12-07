"""Exercise wide trait totals and v23/v24/v25 migration with extracted DLL code."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PREVIOUS = "42484d726674d5333ebc9eff6e2a9e54fb93cb92"
FEATURE = "// XANA: 03-22-2025 FfH Per-UnitCombat Upgrade Cost Modifier for AdvancedCiv"


def read(name, revision=None):
    path = "CvGameCoreDLL/" + name
    if revision is not None:
        return subprocess.check_output(["git", "show", f"{revision}:{path}"],
                                       cwd=ROOT).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


def section(source, start, end):
    offset = source.index(start)
    return source[offset:source.index(end, offset + len(start))]


def function(source, signature, end="\n}"):
    offset = source.index(signature)
    return source[offset:source.index(end, offset) + len(end)]


FIXTURE = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <utility>
#include <vector>
#include <stdint.h>

typedef int64_t WideInt;
typedef unsigned int uint;
enum UnitCombatTypes { NO_UNITCOMBAT = -1, MELEE, MOUNTED, GUN, ARCHER, SIEGE, COMBATS };
enum TraitTypes { TRAIT_FIRST, TRAIT_SECOND, TRAIT_THIRD, TRAITS };
const int NO_PLAYER = -1;
const int NO_LEADER = -1;

#define FAssertMsg(condition, message) assert(condition)
#define FAssert(condition) assert(condition)
#define FAssertInfoEnum(value) assert((value) >= 0 && (value) < COMBATS)
#define FErrorMsg(message) assert(false)
#define FOR_EACH_ENUM(Unit) \
    for (Unit##Types eLoop##Unit = static_cast<Unit##Types>(0); \
         eLoop##Unit < enumCount(static_cast<Unit##Types>(0)); \
         eLoop##Unit = static_cast<Unit##Types>(eLoop##Unit + 1))
#define CONCAT_IMPL(first, second) first##second
#define CONCATVARNAME(first, second) CONCAT_IMPL(first, second)

int enumCount(UnitCombatTypes) { return COMBATS; }
int enumCount(TraitTypes) { return TRAITS; }

// The EXE's stream interface supplies these fixed-width, little-endian values.
class FDataStreamBase {
public:
    std::vector<unsigned char> bytes;
    size_t cursor;
    FDataStreamBase() : cursor(0) {}
    template<class T> void Write(T value) {
        unsigned char data[sizeof(T)];
        std::memcpy(data, &value, sizeof(T));
        bytes.insert(bytes.end(), data, data + sizeof(T));
    }
    template<class T> void Read(T* result) {
        assert(cursor + sizeof(T) <= bytes.size());
        std::memcpy(result, &bytes[cursor], sizeof(T));
        cursor += sizeof(T);
    }
};

template<class E, class V> class ListEnumMap {
    typedef signed char CompactE;
    typedef V CompactV;
    static V const cvDEFAULT = 0;
    static bool const bMONOTONE = false;
    static bool const bEND_MARKER = false;
    CompactE m_aKeys[COMBATS];
    CompactV m_aValues[COMBATS];
    short m_iSize;
    short m_iNonDefault;

    void uninit() { m_iSize = m_iNonDefault = 0; }
    void allocate() { assert(m_iSize >= 0 && m_iSize <= COMBATS); }
    static E uncompactKey(CompactE key) { return static_cast<E>(key); }
    static E endKey() { return static_cast<E>(COMBATS); }
    static int getLength() { return COMBATS; }
    static void writeVal(FDataStreamBase* stream, V value) { stream->Write(value); }
public:
    ListEnumMap() { reset(); }
    void reset() { uninit(); }
    V get(E key) const {
        for (short i = 0; i < m_iSize; ++i)
            if (m_aKeys[i] == key) return m_aValues[i];
        return 0;
    }
    void set(E key, V value) {
        short pos = 0;
        while (pos < m_iSize && m_aKeys[pos] < key) ++pos;
        if (pos < m_iSize && m_aKeys[pos] == key) {
            if (m_aValues[pos] != 0) --m_iNonDefault;
        } else {
            assert(m_iSize < COMBATS);
            for (short i = m_iSize; i > pos; --i) {
                m_aValues[i] = m_aValues[i - 1];
                m_aKeys[i] = m_aKeys[i - 1];
            }
            m_aKeys[pos] = static_cast<CompactE>(key);
            ++m_iSize;
        }
        m_aValues[pos] = value;
        if (value != 0) ++m_iNonDefault;
    }
    void add(E key, V amount) { set(key, get(key) + amount); }

    @MAP_CODEC@
    @MAP_ITERATOR@
    template<class U> bool nextNonDefaultPair(int& iter, std::pair<E, U>& pair) const {
        return _nextNonDefaultPair(iter, pair);
    }
};

struct CvTraitInfo {
    int modifiers[COMBATS];
    int getUpgradeCostUnitCombatModifier(UnitCombatTypes combat) const {
        return modifiers[combat];
    }
};
struct Globals {
    CvTraitInfo traits[TRAITS];
    CvTraitInfo const& getInfo(TraitTypes trait) const { return traits[trait]; }
    int getNumLeaderHeadInfos() const { return 3; }
} GC;

@ITERATION_MACRO@

class CvPlayer {
public:
    @MAP_MEMBER@
    int id, leader;
    bool traits[TRAITS];
    int getID() const { return id; }
    int getLeaderType() const { assert(id != NO_PLAYER); return leader; }
    bool hasTrait(TraitTypes trait) const {
        assert(leader >= 0 && leader < GC.getNumLeaderHeadInfos());
        return traits[trait];
    }

    @GETTER@
    @UPDATER_DECL@

    void changeOneTrait(TraitTypes trait, int iChange) {
        CvTraitInfo const& kTrait = GC.getInfo(trait);
        @PROCESS_TRAIT@
    }
    void readUpgradeTotals(unsigned uiFlag, FDataStreamBase* pStream) {
        @READ@
    }
    void writeUpgradeTotals(FDataStreamBase* pStream) const {
        @WRITE@
    }
    void writeVersion(FDataStreamBase* pStream) const {
        uint uiFlag = 0;
        @VERSION@
    }
};

@UPDATER@
'''

CHECKS = r'''
void checkRoundTrip(CvPlayer const& player) {
    FDataStreamBase stream;
    player.writeVersion(&stream);
    player.writeUpgradeTotals(&stream);
    // Two nonzero entries, byte-sized keys and eight-byte signed values.
    assert(stream.bytes.size() == 4 + 2 + 2 * (1 + 8));
    stream.Write(static_cast<int>(0x34455667));
    CvPlayer readPlayer;
    readPlayer.id = NO_PLAYER;
    readPlayer.leader = NO_LEADER;
    uint version = 0;
    stream.Read(&version);
    assert(version == 25);
    readPlayer.readUpgradeTotals(version, &stream);
    FOR_EACH_ENUM(UnitCombat)
        assert(readPlayer.m_aiUpgradeCostModifers.get(eLoopUnitCombat) ==
               player.m_aiUpgradeCostModifers.get(eLoopUnitCombat));
    int sentinel = 0;
    stream.Read(&sentinel);
    assert(sentinel == 0x34455667 && stream.cursor == stream.bytes.size());
}

void checkLegacy(CvPlayer& player, bool nonempty) {
    FDataStreamBase stream;
    ListEnumMap<UnitCombatTypes,int> old;
    if (nonempty) {
        old.set(MELEE, INT_MIN);
        old.set(GUN, INT_MAX);
    }
    old.write(&stream);
    assert(stream.bytes.size() == (nonempty ? 2 + 2 * (1 + 4) : 2));
    stream.Write(static_cast<int>(0x34455667));
    player.readUpgradeTotals(24, &stream);
    assert(player.m_aiUpgradeCostModifers.get(MELEE) == (nonempty ? INT_MIN : 0));
    assert(player.m_aiUpgradeCostModifers.get(GUN) == (nonempty ? INT_MAX : 0));
    assert(player.m_aiUpgradeCostModifers.get(MOUNTED) == 0);
    int sentinel = 0;
    stream.Read(&sentinel);
    assert(sentinel == 0x34455667 && stream.cursor == stream.bytes.size());
}

void checkBaseline(CvPlayer& player, int id, int leader, bool traitsActive) {
    player.id = id;
    player.leader = leader;
    FDataStreamBase stream;
    stream.Write(static_cast<int>(0x34455667));
    player.readUpgradeTotals(23, &stream);
    assert(stream.cursor == 0);
    assert(player.m_aiUpgradeCostModifers.get(MELEE) ==
           (traitsActive ? static_cast<WideInt>(INT_MIN) * 2 + 1 : 0));
    assert(player.m_aiUpgradeCostModifers.get(GUN) ==
           (traitsActive ? static_cast<WideInt>(INT_MAX) * 2 - 1 : 0));
    int sentinel = 0;
    stream.Read(&sentinel);
    assert(sentinel == 0x34455667 && stream.cursor == stream.bytes.size());
}

int main(int argc, char** argv) {
    CvPlayer player;
    player.id = 0;
    player.leader = 0;
    player.traits[TRAIT_FIRST] = true;
    player.traits[TRAIT_SECOND] = true;
    player.traits[TRAIT_THIRD] = false;
    GC.traits[TRAIT_FIRST].modifiers[MELEE] = INT_MIN;
    GC.traits[TRAIT_FIRST].modifiers[GUN] = INT_MAX;
    GC.traits[TRAIT_SECOND].modifiers[MELEE] = INT_MIN + 1;
    GC.traits[TRAIT_SECOND].modifiers[GUN] = INT_MAX - 1;

    if (argc == 2) {
        player.changeOneTrait(TRAIT_FIRST, 1);
        if (std::strcmp(argv[1], "remove") == 0)
            player.changeOneTrait(TRAIT_FIRST, -1);
        else
            player.changeOneTrait(TRAIT_SECOND, 1);
        return 0;
    }

    // Test both trait orders, and remove INT_MIN/INT_MAX after two contributions.
    for (int order = 0; order < 2; ++order) {
        TraitTypes first = order == 0 ? TRAIT_FIRST : TRAIT_SECOND;
        TraitTypes second = order == 0 ? TRAIT_SECOND : TRAIT_FIRST;
        player.changeOneTrait(first, 1);
        player.changeOneTrait(second, 1);
        assert(player.m_aiUpgradeCostModifers.get(MELEE) == static_cast<WideInt>(INT_MIN) * 2 + 1);
        assert(player.m_aiUpgradeCostModifers.get(GUN) == static_cast<WideInt>(INT_MAX) * 2 - 1);
        assert(player.getUpgradeCostUnitCombatModifier(MELEE) == -100);
        assert(player.getUpgradeCostUnitCombatModifier(GUN) == 100);
        assert(player.getUpgradeCostUnitCombatModifier(MOUNTED) == 0);
        checkRoundTrip(player);
        player.changeOneTrait(first, -1);
        assert(player.m_aiUpgradeCostModifers.get(MELEE) == GC.getInfo(second).modifiers[MELEE]);
        assert(player.m_aiUpgradeCostModifers.get(GUN) == GC.getInfo(second).modifiers[GUN]);
        player.changeOneTrait(second, -1);
        assert(player.m_aiUpgradeCostModifers.get(MELEE) == 0);
        assert(player.m_aiUpgradeCostModifers.get(GUN) == 0);
    }

    checkBaseline(player, 0, 0, true);
    checkBaseline(player, 0, NO_LEADER, false);
    checkBaseline(player, 0, GC.getNumLeaderHeadInfos(), false);
    checkBaseline(player, NO_PLAYER, NO_LEADER, false);

    // v24 used the persisted totals, even if the XML at load time had changed.
    GC.traits[TRAIT_FIRST].modifiers[MELEE] = 13;
    GC.traits[TRAIT_FIRST].modifiers[GUN] = -17;
    player.id = 0;
    player.leader = 0;
    checkLegacy(player, true);
    checkRoundTrip(player);
    player.changeOneTrait(TRAIT_FIRST, -1);
    assert(player.m_aiUpgradeCostModifers.get(MELEE) == static_cast<WideInt>(INT_MIN) - 13);
    assert(player.m_aiUpgradeCostModifers.get(GUN) == static_cast<WideInt>(INT_MAX) + 17);
    checkLegacy(player, false);

    std::cout << "Wide stacking, exact removal, and v23/v24/v25 stream checks passed\n";
}
'''


def extract(revision=None):
    player = read("CvPlayer.cpp", revision)
    header = read("CvPlayer.h", revision)
    enum_map = read("EnumMap.h", revision)
    list_map = section(enum_map, "class ListEnumMap : public", "#undef ListEnumMapBase")
    version = section(player, "void CvPlayer::write(", "pStream->Write(uiFlag);")
    version_assignment = re.search(r"^\s*uiFlag = \d+;", version, re.M)[0]
    parts = {
        "MAP_CODEC": section(list_map, "template<class DataStream>",
                             "/*\tFor compatibility with an earlier implementation"),
        "MAP_ITERATOR": function(list_map, "template<typename ValueType>\n\tbool _nextNonDefaultPair", "\n\t}"),
        "MAP_MEMBER": next(line.strip() for line in header.splitlines()
                           if "ListEnumMap<UnitCombatTypes," in line),
        "ITERATION_MACRO": section(enum_map, "#define iANON_NON_DEFAULT_ITER", "/*\tExample:"),
        "GETTER": function(header, "int getUpgradeCostUnitCombatModifier(", "\n\t}"),
        "UPDATER_DECL": next(line.strip() for line in header.splitlines()
                             if "void changeUpgradeCostUnitCombatModifier(" in line),
        "PROCESS_TRAIT": player[player.index("void CvPlayer::processTraits("):].split(FEATURE)[1],
        "READ": player[player.index("void CvPlayer::read("):].split(FEATURE)[1],
        "WRITE": "m_aiUpgradeCostModifers.write(pStream);",
        "VERSION": version_assignment + "\npStream->Write(uiFlag);",
        "UPDATER": function(player, "void CvPlayer::changeUpgradeCostUnitCombatModifier("),
    }
    assert parts["WRITE"] in player[player.index("void CvPlayer::write("):].split(FEATURE)[1]
    cpp = FIXTURE
    for name, code in parts.items():
        cpp = cpp.replace(f"@{name}@", code)
    # The native build exercises MSVC's long long/stream overload directly.
    return (cpp + CHECKS).replace("long long", "WideInt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-original", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        cpp = Path(temp) / "upgrade_totals.cpp"
        exe = Path(temp) / "upgrade_totals"
        cpp.write_text(extract(PREVIOUS if args.expect_original else None))
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-fno-exceptions",
                        "-Wall", "-Wextra", "-Werror", "-pedantic", "-fno-pie", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined",
                        str(cpp), "-o", str(exe)], check=True)
        env = {**os.environ, "ASAN_OPTIONS": "detect_leaks=0"}
        if args.expect_original:
            for mode in ("remove", "stack"):
                outcome = subprocess.run([str(exe), mode], env=env, text=True, capture_output=True)
                assert outcome.returncode != 0 and "cannot be represented" in outcome.stderr, outcome.stderr
            print("Prior source reproduced signed overflow in trait removal and stacking.")
        else:
            subprocess.run([str(exe)], env=env, check=True)


if __name__ == "__main__":
    main()
