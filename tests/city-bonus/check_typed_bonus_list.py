#!/usr/bin/env python3
"""Exercise the actual CityBonus list reader against a small XML cursor stand-in."""
import argparse
from pathlib import Path
import subprocess
import tempfile


STUBS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

typedef char TCHAR;
typedef std::string CvString;
enum BonusTypes { BONUS_HORSE, BONUS_IVORY };
struct Info {
    TCHAR const* name;
    TCHAR const* getType() const { return name; }
};
static int assertions, initCalls;
static std::vector<int> lookups;
static void require(bool condition, char const* message) {
    if (!condition) {
        std::fprintf(stderr, "%s\n", message);
        std::exit(1);
    }
}
#define FAssertMsg(condition, message) do { if (!(condition)) { require(*(message) != 0, "empty assertion"); ++assertions; } } while (0)

struct Globals {
    int count;
    Info bonus[2];
    Globals() : count(2) {
        bonus[0].name = "BONUS_HORSE";
        bonus[1].name = "BONUS_IVORY";
    }
    int getNumBonusInfos() const { return count; }
    int getInfoTypeForString(char const* key, bool) const {
        if (std::strcmp(key, "BONUS_HORSE") == 0 ||
            std::strcmp(key, "TRAIT_AGGRESSIVE") == 0) return 0;
        if (std::strcmp(key, "BONUS_IVORY") == 0) return 1;
        if (std::strcmp(key, "UNITCLASS_WARRIOR") == 0) return 2;
        return -1;
    }
    Info const& getInfo(BonusTypes eBonus) const {
        int const i = static_cast<int>(eBonus);
        require(i >= 0 && i < count, "invalid typed info access");
        lookups.push_back(i);
        return bonus[i];
    }
} GC;

struct Entry {
    char const* key;
    int value;
    bool hasValue;
    bool comment;
    Entry(char const* k, int v, bool ok = true, bool c = false)
        : key(k), value(v), hasValue(ok), comment(c) {}
};
struct FXml {
    int depth;
    std::size_t index;
    bool hasWrapper;
    std::vector<Entry> entries;
    explicit FXml(bool wrapper) : depth(0), index(0), hasWrapper(wrapper) {}
};
struct CvDLLXmlIFaceBase {
    bool SetToChildByTagName(FXml* p, char const* tag) {
        require(p->depth == 0 && std::strcmp(tag, "BonusAttitudeChanges") == 0,
                "unexpected wrapper lookup");
        if (!p->hasWrapper) return false;
        ++p->depth;
        return true;
    }
    bool SetToChild(FXml* p) {
        require(p->depth == 1, "nested traversal at the wrong depth");
        if (p->entries.empty()) return false;
        ++p->depth;
        return true;
    }
    bool NextSibling(FXml* p) {
        require(p->depth == 2, "sibling traversal at the wrong depth");
        if (p->index + 1 >= p->entries.size()) return false;
        ++p->index;
        return true;
    }
    bool SetToParent(FXml* p) {
        require(p->depth > 0, "walked above leader");
        --p->depth;
        return true;
    }
};
struct Dll {
    CvDLLXmlIFaceBase xml;
    CvDLLXmlIFaceBase* getXMLIFace() { return &xml; }
} dll;
static Dll* gDLL = &dll;
struct CvXMLLoadUtility {
    FXml parser;
    explicit CvXMLLoadUtility(bool wrapper = true) : parser(wrapper) {}
    FXml* GetXML() { return &parser; }
    bool SkipToNextVal() {
        while (parser.entries[parser.index].comment) {
            if (!gDLL->getXMLIFace()->NextSibling(&parser)) return false;
        }
        return true;
    }
    Entry const& current(char const* tag, char const* expected) const {
        require(parser.depth == 2 && !parser.entries[parser.index].comment &&
                std::strcmp(tag, expected) == 0, "incorrect named child read");
        return parser.entries[parser.index];
    }
    bool GetChildXmlValByName(std::string& s, char const* tag, char const* def) {
        Entry const& e = current(tag, "BonusType");
        s = e.key != NULL ? e.key : def;
        return e.key != NULL;
    }
    bool GetChildXmlValByName(int* value, char const* tag, int def) {
        Entry const& e = current(tag, "iAttitudeChange");
        *value = e.hasValue ? e.value : def;
        return e.hasValue;
    }
    template<typename T>
    void InitList(T** list, int count, T def = 0) {
        require(*list == NULL && count == GC.count && count > 0, "invalid allocation");
        ++initCalls;
        *list = new T[count];
        for (int i = 0; i < count; ++i) (*list)[i] = def;
    }
};
"""

TESTS = r"""
static void runCase(CvXMLLoadUtility& xml, int* inherited, int expectedAssert,
                    int expectedAlloc, bool expectedList, int horse = 0, int ivory = 0) {
    int* list = inherited;
    assertions = initCalls = 0;
    lookups.clear();
    readCityBonusDiplomacyModifiers(xml, list);
    require(xml.parser.depth == 0, "leader cursor not restored");
    require(assertions == expectedAssert, "unexpected assertion count");
    require(initCalls == expectedAlloc, "unexpected allocation count");
    require((list != NULL) == expectedList, "unexpected modifier storage");
    if (inherited != NULL) require(list == inherited, "inherited storage replaced");
    if (list != NULL)
        require(list[0] == horse && list[1] == ivory, "wrong modifiers");
    delete[] list;
}
static int* defaults() {
    int* values = new int[2];
    values[0] = 2;
    values[1] = -1;
    return values;
}
int main() {
    CvXMLLoadUtility absent(false), empty, onlyComment, zero, none, known, duplicate,
            positiveThenZero, inheritedExplicitZero, malformedNew, malformedInherited,
            validAfterBad, noBonuses, nameless;
    runCase(absent, NULL, 0, 0, false);
    runCase(absent, defaults(), 0, 0, true, 2, -1);
    runCase(empty, NULL, 0, 0, false);
    runCase(empty, defaults(), 0, 0, true, 2, -1);
    onlyComment.parser.entries.push_back(Entry(NULL, 0, false, true));
    runCase(onlyComment, NULL, 0, 0, false);
    zero.parser.entries.push_back(Entry("BONUS_HORSE", 0));
    runCase(zero, NULL, 0, 0, false);
    none.parser.entries.push_back(Entry("NONE", 17));
    none.parser.entries.push_back(Entry("", 4));
    runCase(none, NULL, 0, 0, false);
    known.parser.entries.push_back(Entry(NULL, 0, false, true));
    known.parser.entries.push_back(Entry("BONUS_HORSE", 3));
    known.parser.entries.push_back(Entry(NULL, 0, false, true));
    known.parser.entries.push_back(Entry("BONUS_IVORY", -2));
    known.parser.entries.push_back(Entry(NULL, 0, false, true));
    runCase(known, NULL, 0, 1, true, 3, -2);
    duplicate.parser.entries.push_back(Entry("BONUS_HORSE", 3));
    duplicate.parser.entries.push_back(Entry("BONUS_HORSE", 5));
    runCase(duplicate, NULL, 0, 1, true, 5, 0);
    positiveThenZero.parser.entries.push_back(Entry("BONUS_HORSE", 5));
    positiveThenZero.parser.entries.push_back(Entry("BONUS_HORSE", 0));
    runCase(positiveThenZero, NULL, 0, 1, true);
    inheritedExplicitZero.parser.entries.push_back(Entry("BONUS_HORSE", 0));
    runCase(inheritedExplicitZero, defaults(), 0, 0, true, 0, -1);
    malformedNew.parser.entries.push_back(Entry("TRAIT_AGGRESSIVE", 4));
    malformedNew.parser.entries.push_back(Entry("UNITCLASS_WARRIOR", 4));
    malformedNew.parser.entries.push_back(Entry("BONUS_UNKNOWN", 4));
    malformedNew.parser.entries.push_back(Entry("BONUS_IVORY", 0, false));
    malformedNew.parser.entries.push_back(Entry(NULL, 0, false));
    malformedInherited.parser.entries = malformedNew.parser.entries;
    runCase(malformedNew, NULL, 5, 0, false);
    require(lookups.size() == 2 && lookups[0] == 0 && lookups[1] == 1,
            "tried an out of range type before rejecting it");
    runCase(malformedInherited, defaults(), 5, 0, true, 2, -1);
    validAfterBad.parser.entries.push_back(Entry("TRAIT_AGGRESSIVE", 4));
    validAfterBad.parser.entries.push_back(Entry("BONUS_IVORY", -3));
    runCase(validAfterBad, defaults(), 1, 0, true, 2, -3);
    noBonuses.parser.entries.push_back(Entry("BONUS_HORSE", 4));
    GC.count = 0;
    runCase(noBonuses, NULL, 0, 0, false);
    GC.count = 2;
    GC.bonus[0].name = NULL;
    nameless.parser.entries.push_back(Entry("BONUS_HORSE", 4));
    runCase(nameless, NULL, 1, 0, false);
    std::puts("16 CityBonus typed-list cases passed");
}
"""


def extract_reader(source):
    start = source.index("void readCityBonusDiplomacyModifiers(")
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        char = source[end]
        depth += (char == "{") - (char == "}")
        end += 1
    return source[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path,
                        default=Path(__file__).resolve().parents[2]
                        / "CvGameCoreDLL/CvInfo_Civilization.cpp")
    parser.add_argument("--cxx", default="g++")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "typed-bonus-list.cpp"
        binary = source.with_suffix("")
        source.write_text(STUBS + extract_reader(args.source.read_text()) + TESTS)
        subprocess.run([args.cxx, "-std=c++03", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fno-exceptions", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(source), "-o", str(binary)],
                       check=True)
        subprocess.run([str(binary)], check=True)


if __name__ == "__main__":
    main()
