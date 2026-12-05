#!/usr/bin/env python3
"""Run the Portal XML readers against an XML cursor stand-in in C++03.

Also feeds the two repository world records and the documented leader
examples to the same reader. This is not XDR, MSVC, or in-game validation.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


PRELUDE = r'''
#include <cassert>
#include <cstring>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>
typedef char TCHAR;
typedef std::string CvString;
typedef std::wstring CvWString;
#define FAssert(expr) (void)0
#define FAssertBounds(lo, hi, i) (void)0
#define FAssertMsg(expr, msg) (void)0
#define SAFE_DELETE_ARRAY(p) do { delete[] (p); (p) = 0; } while (false)

struct Node {
    const char* tag;
    const char* value;
    std::vector<int> children;
    int parent;
    Node(const char* t, const char* v, int p = -1) : tag(t), value(v), parent(p) {}
};
struct FXml {
    std::vector<Node> nodes;
    int index;
    FXml() : index(0) { nodes.push_back(Node("Record", "")); }
    int add(int parent, const char* tag, const char* value) {
        int const i = static_cast<int>(nodes.size());
        nodes.push_back(Node(tag, value, parent));
        nodes[parent].children.push_back(i);
        return i;
    }
};
struct CvDLLXmlIFaceBase {
    bool SetToChildByTagName(FXml* x, const char* tag) {
        const std::vector<int>& kids = x->nodes[x->index].children;
        for (size_t i = 0; i < kids.size(); i++) {
            if (std::strcmp(x->nodes[kids[i]].tag, tag) == 0) {
                x->index = kids[i];
                return true;
            }
        }
        return false;
    }
    bool SetToChild(FXml* x) {
        if (x->nodes[x->index].children.empty()) return false;
        x->index = x->nodes[x->index].children[0];
        return true;
    }
    bool SetToParent(FXml* x) {
        assert(x->nodes[x->index].parent >= 0);
        x->index = x->nodes[x->index].parent;
        return true;
    }
    bool NextSibling(FXml* x) {
        const std::vector<int>& kids = x->nodes[x->nodes[x->index].parent].children;
        for (size_t i = 1; i < kids.size(); i++) {
            if (kids[i - 1] == x->index) {
                x->index = kids[i];
                return true;
            }
        }
        return false;
    }
};
struct Dll {
    CvDLLXmlIFaceBase parser;
    CvDLLXmlIFaceBase* getXMLIFace() { return &parser; }
    CvWString getText(CvString const&) { return L"Remote city"; }
} dll, *gDLL = &dll;
class CvXMLLoadUtility {
    FXml& kXml;
public:
    explicit CvXMLLoadUtility(FXml& x) : kXml(x) {}
    FXml* GetXML() { return &kXml; }
    bool SkipToNextVal() {
        while (std::strcmp(kXml.nodes[kXml.index].tag, "#comment") == 0) {
            if (!dll.parser.NextSibling(&kXml)) return false;
        }
        return true;
    }
    bool GetXmlVal(CvString& result, const char* def = "") {
        const char* value = kXml.nodes[kXml.index].value;
        result = value == 0 ? def : value;
        return value != 0;
    }
    bool GetChildXmlValByName(CvString& result, const char* tag, const char* def = "") {
        result = def;
        if (!dll.parser.SetToChildByTagName(&kXml, tag)) return false;
        bool const ok = GetXmlVal(result, def);
        dll.parser.SetToParent(&kXml);
        return ok;
    }
    bool GetChildXmlValByName(int* result, const char* tag, int def) {
        CvString s;
        *result = def;
        if (!GetChildXmlValByName(s, tag) || s.empty()) return false;
        char* end;
        int const n = static_cast<int>(std::strtol(s.c_str(), &end, 10));
        if (*end != '\0') return false;
        *result = n;
        return true;
    }
    bool SetStringList(CvString** result, int* size) {
        const std::vector<int>& kids = kXml.nodes[kXml.index].children;
        *size = static_cast<int>(kids.size());
        *result = kids.empty() ? 0 : new CvString[*size];
        for (int i = 0; i < *size; i++) (*result)[i] = kXml.nodes[kids[i]].value;
        return true;
    }
};
class CvXMLInfo {
    std::vector<int> ints;
    std::vector<int> bools;
    CvString type;
protected:
    struct ElementList {
        struct Entry {
            const char* name;
            int def;
            Entry(const char* n, int d) : name(n), def(d) {}
        };
        std::vector<Entry> ints, bools;
        void addInt(int, const char* n, int d = 0) { ints.push_back(Entry(n, d)); }
        void addBool(int, const char* n, bool d) { bools.push_back(Entry(n, d)); }
    };
    virtual void addElements(ElementList&) const {}
public:
    virtual ~CvXMLInfo() {}
    enum IntElementTypes { NUM_INT_ELEMENT_TYPES = 0 };
    enum BoolElementTypes { NUM_BOOL_ELEMENT_TYPES = 0 };
    int get(IntElementTypes e) const { return ints[e]; }
    bool get(BoolElementTypes e) const { return bools[e] != 0; }
    const char* getType() const { return type.empty() ? 0 : type.c_str(); }
    const wchar_t* getDescription() const { return L"World"; }
    bool read(CvXMLLoadUtility* xml) {
        xml->GetChildXmlValByName(type, "Type", "");
        ElementList elements;
        addElements(elements);
        ints.resize(elements.ints.size());
        for (size_t i = 0; i < ints.size(); i++) {
            const ElementList::Entry& e = elements.ints[i];
            xml->GetChildXmlValByName(&ints[i], (CvString("i") + e.name).c_str(), e.def);
        }
        bools.resize(elements.bools.size());
        for (size_t i = 0; i < bools.size(); i++) {
            const ElementList::Entry& e = elements.bools[i];
            xml->GetChildXmlValByName(&bools[i], (CvString("b") + e.name).c_str(), e.def);
        }
        return true;
    }
};
enum UnitClassTypes { NO_UNITCLASS = -1, UNITCLASS_LIMIT = 1024 };
enum TechTypes { NO_TECH = -1, TECH_LIMIT = 1024 };
enum LeaderHeadTypes { NO_LEADER = -1, LEADER_LIMIT = 1024 };
enum PortalWorldTypes { NO_PORTALWORLD = -1, WORLD_LIMIT = 1024 };
enum PlayerTypes { NO_PLAYER = -1, PLAYER = 0 };
'''

GLOBS = r'''
struct Info {
    const char* key;
    explicit Info(const char* s) : key(s) {}
    const char* getType() const { return key; }
};
struct Globals {
    std::vector<CvPortalWorldInfo> worlds;
    std::vector<Info> leaders, techs, units;
    std::map<CvString, int> keys;
    int getInfoTypeForString(const char* s, bool) const {
        std::map<CvString, int>::const_iterator it = keys.find(s);
        return it == keys.end() ? -1 : it->second;
    }
    const Info& getInfo(UnitClassTypes e) const { return units.at(e); }
    const Info& getInfo(TechTypes e) const { return techs.at(e); }
    const Info& getInfo(LeaderHeadTypes e) const { return leaders.at(e); }
    const CvPortalWorldInfo& getInfo(PortalWorldTypes e) const { return worlds.at(e); }
    int getNumUnitClassInfos() const { return static_cast<int>(units.size()); }
    int getNumTechInfos() const { return static_cast<int>(techs.size()); }
    int getNumLeaderHeadInfos() const { return static_cast<int>(leaders.size()); }
    int getNumPortalWorldInfos() const { return static_cast<int>(worlds.size()); }
} GC;
struct Team {
    TechTypes owned;
    mutable int lookups;
    Team() : owned(NO_TECH), lookups(0) {}
    bool isHasTech(TechTypes e) const { ++lookups; return e == owned; }
} team;
#define GET_TEAM(player) team
class PortalNetwork {
public:
    struct Portal { PortalWorldTypes eWorld; PlayerTypes eUser; };
    bool isTradeUnlocked(Portal const&) const;
};

void readWorld(FXml& x, CvPortalWorldInfo& w) {
    CvXMLLoadUtility reader(x);
    assert(w.read(&reader));
    assert(x.index == 0);
}
void readLeader(FXml& x, CvPortalLeaderInfo& l) {
    CvXMLLoadUtility reader(x);
    assert(l.read(&reader));
    assert(x.index == 0);
}
void addPair(FXml& x, int group, const char* keyTag, const char* key, const char* weight) {
    int const pair = x.add(group, "Pair", "");
    x.add(pair, keyTag, key);
    x.add(pair, "iWeight", weight);
}

void checkInvalidInputs() {
    PortalNetwork net;
    PortalNetwork::Portal portal = { static_cast<PortalWorldTypes>(0), PLAYER };
    const char* badTech[] = { "UNITCLASS_WORKER", "NOT_A_TECH", 0 };
    for (size_t i = 0; i < sizeof(badTech)/sizeof(badTech[0]); ++i) {
        FXml x;
        x.add(0, "PrereqTradeTech", badTech[i]);
        int const list = x.add(0, "Recruits", "");
        addPair(x, list, "UnitClassType", "UNITCLASS_WORKER", "2");
        readWorld(x, GC.worlds[0]);
        assert(!net.isTradeUnlocked(portal));
        assert(GC.worlds[0].isAnyRecruit());
        assert(GC.worlds[0].getRecruitWeight(static_cast<UnitClassTypes>(
            GC.getInfoTypeForString("UNITCLASS_WORKER", true))) == 2);
    }
    const char* optionalTech[] = { "NONE", "" };
    for (size_t i = 0; i < sizeof(optionalTech)/sizeof(optionalTech[0]); ++i) {
        FXml x;
        x.add(0, "PrereqTradeTech", optionalTech[i]);
        readWorld(x, GC.worlds[0]);
        assert(net.isTradeUnlocked(portal));
    }
    FXml empty;
    readWorld(empty, GC.worlds[0]);
    assert(net.isTradeUnlocked(portal));
    assert(!GC.worlds[0].isAnyRecruit() && !GC.worlds[0].isAnyRaider());
    assert(GC.worlds[0].get(CvPortalWorldInfo::FluctuationMin) == -30);
    assert(GC.worlds[0].get(CvPortalWorldInfo::FluctuationMax) == 30);
    assert(GC.worlds[0].get(CvPortalWorldInfo::FluctuationStep) == 5);
    assert(team.lookups == 0);

    CvPortalLeaderInfo l;
    FXml lx;
    lx.add(0, "LeaderType", "TECH_MEDITATION");
    int const wg = lx.add(0, "PortalWorlds", "");
    addPair(lx, wg, "PortalWorldType", "UNITCLASS_WORKER", "3");
    lx.add(wg, "#comment", "comment between entries");
    addPair(lx, wg, "PortalWorldType", "PORTALWORLD_WARLORD_NORTH", "4");
    addPair(lx, wg, "PortalWorldType", "TECH_MYSTICISM", "5");
    readLeader(lx, l);
    assert(l.getLeader() == NO_LEADER);
    assert(l.getWorldWeight(static_cast<PortalWorldTypes>(0)) == 0);
    assert(l.getWorldWeight(static_cast<PortalWorldTypes>(1)) == 4);

    FXml lists;
    int const rg = lists.add(0, "Recruits", "");
    lists.add(rg, "#comment", "leading comment");
    addPair(lists, rg, "UnitClassType", "TECH_MYSTICISM", "4");
    addPair(lists, rg, "UnitClassType", "UNITCLASS_WORKER", "5");
    addPair(lists, rg, "UnitClassType", "UNITCLASS_WORKER", "invalid");
    addPair(lists, rg, "UnitClassType", "UNITCLASS_BEAR", "3");
    addPair(lists, rg, "UnitClassType", "UNITCLASS_BEAR", "0");
    lists.add(rg, "#comment", "trailing comment");
    int const ag = lists.add(0, "Raiders", "");
    addPair(lists, ag, "UnitClassType", "UNITCLASS_WORKER", "0");
    readWorld(lists, GC.worlds[0]);
    assert(GC.worlds[0].isAnyRecruit() && !GC.worlds[0].isAnyRaider());
    assert(GC.worlds[0].getRecruitWeight(static_cast<UnitClassTypes>(0)) == 0);
    assert(GC.worlds[0].getRecruitWeight(static_cast<UnitClassTypes>(1)) == 0);
    assert(GC.worlds[0].getRecruitWeight(static_cast<UnitClassTypes>(
        GC.getInfoTypeForString("UNITCLASS_WORKER", true))) == 5);
}
'''


def cpp_text(value):
    return json.dumps(value, ensure_ascii=True)


def parse_infos(path, record):
    root = ET.parse(path).getroot()
    return root.findall(f".//{{*}}{record}")


def info_type(item):
    return item.findtext("{*}Type")


def append_nodes(lines, node, parent=0, next_index=1):
    for child in node:
        tag = child.tag.split("}")[-1]
        lines.append(f"x.add({parent}, {cpp_text(tag)}, {cpp_text((child.text or '').strip())});")
        next_index = append_nodes(lines, child, next_index, next_index + 1)
    return next_index


def build_fixture(root):
    assets = root / "Assets/XML"
    worlds = parse_infos(assets / "Portals/CIV4PortalWorldInfos.xml", "PortalWorldInfo")
    assert len(worlds) == 2
    techs = parse_infos(assets / "Technologies/CIV4TechInfos.xml", "TechInfo")
    leaders = parse_infos(assets / "Civilizations/CIV4LeaderHeadInfos.xml", "LeaderHeadInfo")
    unitclasses = parse_infos(assets / "Units/CIV4UnitClassInfos.xml", "UnitClassInfo")
    leader_file = (assets / "Portals/CIV4PortalLeaderInfos.xml").read_text()
    assert not parse_infos(assets / "Portals/CIV4PortalLeaderInfos.xml", "PortalLeaderInfo")
    examples = ET.fromstring("<root>" + leader_file.split("\t\t<!--", 1)[1].split("-->", 1)[0] + "</root>")
    assert len(examples) == 5
    lines = ["int main() {"]
    for names, member in [(techs, "techs"), (leaders, "leaders"), (unitclasses, "units")]:
        keys = [info_type(item) for item in names if not info_type(item).endswith("_DEFAULTS")]
        if member == "leaders":
            keys.extend(item.findtext("LeaderType") for item in examples)
        for i, key in enumerate(keys):
            lines.append(f"GC.keys[{cpp_text(key)}] = {i}; GC.{member}.push_back(Info({cpp_text(key)}));")
    unit_ids = {info_type(item) for item in unitclasses}
    tech_ids = {info_type(item) for item in techs}
    for i, w in enumerate(worlds):
        assert w.findtext("{*}PrereqTradeTech") in tech_ids
        lines.extend(["{ FXml x; CvPortalWorldInfo world;", "PortalNetwork net;"])
        append_nodes(lines, w)
        lines.append("readWorld(x, world);")
        for group, accessor in [("Recruits", "Recruit"), ("Raiders", "Raider")]:
            pairs = w.findall(f"{{*}}{group}/*")
            for pair in pairs:
                key, weight = pair.findtext("{*}UnitClassType"), int(pair.findtext("{*}iWeight"))
                assert key in unit_ids
                lines.append(f"assert(world.get{accessor}Weight(static_cast<UnitClassTypes>(GC.keys[{cpp_text(key)}])) == {weight});")
            lines.append(f"assert(world.isAny{accessor}() == {'true' if pairs else 'false'});")
        lines.append(f"assert(world.getNumRemoteCities() == {len(w.findall('{*}RemoteCities/*'))});")
        lines.append(f"GC.keys[world.getType()] = {i}; GC.worlds.push_back(world);")
        lines.append(f"PortalNetwork::Portal portal = {{ static_cast<PortalWorldTypes>({i}), PLAYER }};")
        lines.append("assert(!net.isTradeUnlocked(portal));")
        lines.append("team.owned = static_cast<TechTypes>(GC.keys[\"TECH_ECONOMICS\"]);")
        lines.append("assert(net.isTradeUnlocked(portal)); team.owned = NO_TECH; team.lookups = 0;")
        lines.append("}")
    for item in examples:
        lines.append("{ FXml x; CvPortalLeaderInfo leader;")
        append_nodes(lines, item)
        lines.append("readLeader(x, leader);")
        lines.append(f"assert(leader.getLeader() == GC.keys[{cpp_text(item.findtext('LeaderType'))}]);")
        for pair in item.findall("PortalWorlds/*"):
            key = cpp_text(pair.findtext("PortalWorldType"))
            lines.append(f"assert(leader.getWorldWeight(static_cast<PortalWorldTypes>(GC.keys[{key}])) == {int(pair.findtext('iWeight'))});")
        lines.append("}")
    return "\n".join(lines + ["checkInvalidInputs(); return 0; }"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--compiler", default="g++")
    args = p.parse_args()
    core = args.root / "CvGameCoreDLL"
    header = (core / "CvInfo_Portal.h").read_text().replace("#pragma once\n", "", 1)
    loader = (core / "CvInfo_Portal.cpp").read_text()
    loader = loader[loader.index("namespace\n"):]
    portal = (core / "PortalNetwork.cpp").read_text()
    a = portal.index("bool PortalNetwork::isTradeUnlocked(")
    b = portal.index("\n}", a) + 2
    with tempfile.TemporaryDirectory(prefix="portal-typed-") as temp:
        cpp, exe = Path(temp) / "loader.cpp", Path(temp) / "loader"
        cpp.write_text("\n".join([PRELUDE, header, GLOBS, loader, portal[a:b], build_fixture(args.root)]))
        subprocess.run([args.compiler, "-std=c++03", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fno-exceptions", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
    print("PASS: authored worlds and leader examples, typed references, optional defaults, list cursor and trade gating (C++03/UBSan)")


if __name__ == "__main__":
    main()
