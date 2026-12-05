#!/usr/bin/env python3
"""Exercise the actual Civ4 axis loaders against a cursor-based XML stand-in."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <string>
#include <utility>
#include <vector>

typedef char TCHAR;
struct CvString : std::string {
    CvString() {}
    CvString(char const* value) : std::string(value) {}
    CvString(std::string const& value) : std::string(value) {}
    CvString& operator=(char const* value) {
        std::string::operator=(value); return *this;
    }
    CvString& operator=(std::string const& value) {
        std::string::operator=(value); return *this;
    }
    operator char const*() const { return c_str(); }
    char const* GetCString() const { return c_str(); }
};

unsigned uiDiagnostics = 0;
#define SAFE_DELETE_ARRAY(p) do { delete[] (p); (p) = NULL; } while (false)
#define FErrorMsg(msg) (++uiDiagnostics)
#define FAssert(expr) do { if (!(expr)) ++uiDiagnostics; } while (false)
#define FAssertMsg(expr, msg) FAssert(expr)
#define FAssertBounds(lo, hi, i) assert((i) >= (lo) && (i) < (hi))
#define FOR_EACH_ENUM(Kind) \
    for (int eLoop##Kind = 0; eLoop##Kind < GC.getNum##Kind##Infos(); ++eLoop##Kind)

enum TerrainTypes {
    NO_TERRAIN = -1, TERRAIN_GRASS, TERRAIN_TUNDRA, TERRAIN_SNOW,
    TERRAIN_PLAINS, TERRAIN_DESERT
};
enum FeatureTypes {
    NO_FEATURE = -1, FEATURE_FOREST, FEATURE_JUNGLE, FEATURE_OASIS, FEATURE_FLOOD_PLAINS
};
enum BonusTypes { NO_BONUS = -1, BONUS_FOOD, BONUS_STONE, BONUS_IRON };
enum ImprovementTypes { NO_IMPROVEMENT = -1, IMPROVEMENT_FARM, IMPROVEMENT_COTTAGE, IMPROVEMENT_MINE };
enum RouteTypes { NO_ROUTE = -1, ROUTE_ROAD, ROUTE_RAILROAD, ROUTE_PATH };

struct Info {
    char const* name;
    char const* getType() const { return name; }
};
Info const terrain[] = {{"TERRAIN_GRASS"}, {"TERRAIN_TUNDRA"}, {"TERRAIN_SNOW"},
    {"TERRAIN_PLAINS"}, {"TERRAIN_DESERT"}};
Info const feature[] = {{"FEATURE_FOREST"}, {"FEATURE_JUNGLE"}, {"FEATURE_OASIS"},
    {"FEATURE_FLOOD_PLAINS"}};
Info const bonus[] = {{"BONUS_FOOD"}, {"BONUS_STONE"}, {"BONUS_IRON"}};
Info const improvement[] = {{"IMPROVEMENT_FARM"}, {"IMPROVEMENT_COTTAGE"}, {"IMPROVEMENT_MINE"}};
Info const route[] = {{"ROUTE_ROAD"}, {"ROUTE_RAILROAD"}, {"ROUTE_PATH"}};

struct Globals {
    typedef std::map<std::string, int> Names;
    Names names;
    template<size_t N> void add(Info const (&table)[N]) {
        for (size_t i = 0; i < N; ++i) names[table[i].name] = static_cast<int>(i);
    }
    Globals() {
        add(terrain); add(feature); add(bonus); add(improvement); add(route);
        names["TRAIT_AGGRESSIVE"] = 1; // Overlaps valid indices in every table.
        names["TRAIT_DISTANT"] = 39;   // Outside all target tables.
    }
    int getInfoTypeForString(char const* key, bool = false) const {
        Names::const_iterator i = names.find(key);
        return i == names.end() ? -1 : i->second;
    }
    int getTypesEnum(char const* key, bool bHideAssert = false) const {
        return getInfoTypeForString(key, bHideAssert);
    }
    CvString getCurrentXMLFile() const { return "axis-test.xml"; }
#define TABLE(Kind, var) \
    int getNum##Kind##Infos() const { return sizeof(var) / sizeof(var[0]); } \
    Info const& getInfo(Kind##Types e) const { \
        assert(e >= 0 && e < getNum##Kind##Infos()); return var[e]; \
    }
    TABLE(Terrain, terrain)
    TABLE(Feature, feature)
    TABLE(Bonus, bonus)
    TABLE(Improvement, improvement)
    TABLE(Route, route)
#undef TABLE
} GC;

struct Node {
    typedef std::vector<Node> Children;
    std::string tag, value;
    Children children;
    Node(char const* name, char const* text = "") : tag(name), value(text) {}
};

struct FXml {
    typedef std::pair<Node const*, size_t> Parent;
    Node const* current;
    std::vector<Parent> parents;
    explicit FXml(Node const& root) : current(&root) {}
};

struct XMLInterface {
    bool setChild(FXml* x, size_t i) const {
        if (i >= x->current->children.size()) return false;
        x->parents.push_back(FXml::Parent(x->current, i));
        x->current = &x->current->children[i];
        return true;
    }
    bool SetToChildByTagName(FXml* x, TCHAR const* name) const {
        for (size_t i = 0; i < x->current->children.size(); ++i) {
            if (x->current->children[i].tag == name) return setChild(x, i);
        }
        return false;
    }
    bool SetToChild(FXml* x) const { return setChild(x, 0); }
    bool NextSibling(FXml* x) const {
        if (x->parents.empty()) return false;
        FXml::Parent& p = x->parents.back();
        if (p.second + 1 >= p.first->children.size()) return false;
        x->current = &p.first->children[++p.second];
        return true;
    }
    bool SetToParent(FXml* x) const {
        if (x->parents.empty()) return false;
        x->current = x->parents.back().first;
        x->parents.pop_back();
        return true;
    }
    int GetNumChildren(FXml* x) const { return static_cast<int>(x->current->children.size()); }
    bool IsLastLocatedNodeCommentNode(FXml* x) const { return x->current->tag == "#comment"; }
};
typedef XMLInterface CvDLLXmlIFaceBase;
struct FixtureDLL {
    XMLInterface iface;
    XMLInterface* getXMLIFace() { return &iface; }
} fixtureDLL;
FixtureDLL* gDLL = &fixtureDLL;

struct CvXMLLoadUtility {
    FXml cursor;
    explicit CvXMLLoadUtility(Node const& root) : cursor(root) {}
    FXml* GetXML() { return &cursor; }
    bool SkipToNextVal() {
        while (gDLL->getXMLIFace()->IsLastLocatedNodeCommentNode(&cursor)) {
            if (!gDLL->getXMLIFace()->NextSibling(&cursor))
                return false;
        }
        return true;
    }
    bool GetChildXmlValByName(std::string& out, TCHAR const* tag, char const* fallback = NULL) {
        out = fallback == NULL ? "" : fallback;
        if (!SkipToNextVal() || !gDLL->getXMLIFace()->SetToChildByTagName(&cursor, tag))
            return false;
        bool const valid = SkipToNextVal() && cursor.current->children.empty();
        if (valid) out = cursor.current->value;
        assert(gDLL->getXMLIFace()->SetToParent(&cursor));
        return valid;
    }
    bool GetChildXmlValByName(int* out, TCHAR const* tag, int fallback = INT_MIN) {
        std::string number;
        *out = fallback;
        if (!GetChildXmlValByName(number, tag, "") || number.empty()) return false;
        char* end = NULL;
        long const result = std::strtol(number.c_str(), &end, 10);
        if (end == number.c_str() || *end != '\0' || result < INT_MIN || result > INT_MAX)
            return false;
        *out = static_cast<int>(result);
        return true;
    }
    bool GetChildXmlValByName(bool* out, TCHAR const* tag, bool = true, bool fallback = false) {
        std::string value;
        *out = fallback;
        if (!GetChildXmlValByName(value, tag, "")) return false;
        if (value == "1" || value == "true") { *out = true; return true; }
        if (value == "0" || value == "false") { *out = false; return true; }
        return false;
    }
    int FindInInfoClass(TCHAR const* key, bool hideAssert = false) const {
        return GC.getInfoTypeForString(key, hideAssert);
    }
    int getGlobalEnumFromString(TCHAR const* key) const {
        return GC.getInfoTypeForString(key);
    }
    static void reportError(char const*) { ++uiDiagnostics; }
    void errorMessage(char const*) { ++uiDiagnostics; }

    // Allow the original axis read method to compile for regression controls.
    // Model the old positional, category-blind XML list loader. Bounds assertions
    // are made safe here so a legacy control never performs an out-of-bounds write.
    void SetVariableListTagPair(CvString** out, TCHAR const* tag, int count) {
        assert(*out == NULL);
        if (!gDLL->getXMLIFace()->SetToChildByTagName(&cursor, tag)) return;
        CvString* table = new CvString[count];
        bool modified = false;
        Node::Children const& entries = cursor.current->children;
        for (size_t e = 0; e < entries.size(); ++e) {
            Node::Children const& fields = entries[e].children;
            if (fields.size() < 2) continue;
            int const k = getGlobalEnumFromString(fields[0].value.c_str());
            if (k < 0 || k >= count) continue;
            table[k] = fields[1].value;
            modified = modified || !table[k].empty();
        }
        if (modified) *out = table;
        else delete[] table;
        assert(gDLL->getXMLIFace()->SetToParent(&cursor));
    }
    void SetVariableListTagPair(bool** out, TCHAR const* tag, int count) {
        if (!gDLL->getXMLIFace()->SetToChildByTagName(&cursor, tag)) return;
        Node::Children const& entries = cursor.current->children;
        for (size_t e = 0; e < entries.size(); ++e) {
            Node::Children const& fields = entries[e].children;
            if (fields.size() < 2) continue;
            int const k = getGlobalEnumFromString(fields[0].value.c_str());
            if (k < 0 || k >= count) continue;
            bool const value = (fields[1].value == "1" || fields[1].value == "true");
            if (*out == NULL && value) *out = new bool[count]();
            if (*out != NULL) (*out)[k] = value;
        }
        assert(gDLL->getXMLIFace()->SetToParent(&cursor));
    }
};
class CvInfoBase {
    CvString type;
protected:
    CvInfoBase() {}
    CvInfoBase(CvInfoBase const&) { assert(!"base copy invoked"); }
    bool read(CvXMLLoadUtility* xml) {
        return xml->GetChildXmlValByName(type, "Type", "");
    }
public:
    char const* getType() const { return type.c_str(); }
};
'''


DRIVER = r'''
Node axis(char const* type) {
    Node n("PlotChangeAxisInfo");
    n.children.push_back(Node("Type", type));
    return n;
}
Node pairRule(char const* item, char const* keyTag, char const* key,
        char const* valueTag, char const* value) {
    Node n(item);
    if (key != NULL) n.children.push_back(Node(keyTag, key));
    if (value != NULL) n.children.push_back(Node(valueTag, value));
    return n;
}
Node terrainRule(char const* key, char const* value) {
    return pairRule("TerrainReplacement", "TerrainType", key, "ReplacementType", value);
}
Node removal(char const* key, char const* value) {
    return pairRule("FeatureRemoval", "FeatureType", key, "bRemoved", value);
}
Node growth(char const* key, char const* value) {
    return pairRule("TerrainFeatureGrowth", "TerrainType", key, "FeatureType", value);
}
void read(CvPlotChangeAxisInfo& out, Node const& tree) {
    CvXMLLoadUtility xml(tree);
    assert(out.read(&xml));
    assert(xml.cursor.current == &tree);
    assert(xml.cursor.parents.empty());
}
void defaults(CvPlotChangeAxisInfo& out) {
    Node root = axis("AXIS_DEFAULTS");
    Node terrain("TerrainReplacements");
    terrain.children.push_back(terrainRule("TERRAIN_GRASS", "TERRAIN_TUNDRA"));
    terrain.children.push_back(terrainRule("TERRAIN_TUNDRA", "TERRAIN_SNOW"));
    root.children.push_back(terrain);
    Node features("FeatureReplacements");
    features.children.push_back(pairRule("FeatureReplacement", "FeatureType", "FEATURE_JUNGLE",
        "ReplacementType", "FEATURE_FOREST"));
    root.children.push_back(features);
    Node bonuses("BonusReplacements");
    bonuses.children.push_back(pairRule("BonusReplacement", "BonusType", "BONUS_FOOD",
        "ReplacementType", "BONUS_STONE"));
    root.children.push_back(bonuses);
    Node improvements("ImprovementReplacements");
    improvements.children.push_back(pairRule("ImprovementReplacement", "ImprovementType",
        "IMPROVEMENT_FARM", "ReplacementType", "IMPROVEMENT_COTTAGE"));
    root.children.push_back(improvements);
    Node routes("RouteReplacements");
    routes.children.push_back(pairRule("RouteReplacement", "RouteType", "ROUTE_ROAD",
        "ReplacementType", "ROUTE_RAILROAD"));
    root.children.push_back(routes);
    Node removals("FeatureRemovals");
    removals.children.push_back(removal("FEATURE_FOREST", "1"));
    removals.children.push_back(removal("FEATURE_OASIS", "1"));
    root.children.push_back(removals);
    Node growths("TerrainFeatureGrowths");
    growths.children.push_back(growth("TERRAIN_GRASS", "FEATURE_FOREST"));
    root.children.push_back(growths);
    root.children.push_back(Node("iWorldDepth", "2"));
    root.children.push_back(Node("iFeatureGrowthPercent", "73"));
    root.children.push_back(Node("iHearthDepth", "3"));
    root.children.push_back(Node("iHearthRadius", "4"));
    root.children.push_back(Node("iStageTurnsBase", "11"));
    root.children.push_back(Node("iStageTurnsPerDistancePercent", "101"));
    root.children.push_back(Node("iStageTurnsJitter", "5"));
    root.children.push_back(Node("iStageTurnsMax", "45"));
    root.children.push_back(Node("iFadeRateBase", "97"));
    root.children.push_back(Node("iFadeRateWarModifier", "-18"));
    root.children.push_back(Node("iFadeRatePeaceBonus", "16"));
    root.children.push_back(Node("iFadeRateScoreLeadModifier", "-8"));
    root.children.push_back(Node("iFadeRateRandom", "13"));
    root.children.push_back(Node("iFadeRateMin", "30"));
    root.children.push_back(Node("iFadeRateMax", "150"));
    read(out, root);
}
void expectParent(CvPlotChangeAxisInfo const& out) {
    assert(std::string(out.getType()) == "AXIS_DEFAULTS");
    assert(out.getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_TUNDRA);
    assert(out.getReplacementTerrain(TERRAIN_TUNDRA) == TERRAIN_SNOW);
    assert(out.getReplacementFeature(FEATURE_JUNGLE) == FEATURE_FOREST);
    assert(out.getReplacementBonus(BONUS_FOOD) == BONUS_STONE);
    assert(out.getReplacementImprovement(IMPROVEMENT_FARM) == IMPROVEMENT_COTTAGE);
    assert(out.getReplacementRoute(ROUTE_ROAD) == ROUTE_RAILROAD);
    assert(out.getTerrainFeatureGrowth(TERRAIN_GRASS) == FEATURE_FOREST);
    assert(out.isFeatureRemoved(FEATURE_FOREST));
    assert(out.isFeatureRemoved(FEATURE_OASIS));
    assert(!out.isFeatureRemoved(FEATURE_JUNGLE));
    assert(out.getWorldDepth() == 2 && out.getFeatureGrowthPercent() == 73);
    assert(out.getHearthDepth() == 3 && out.getHearthRadius() == 4);
    assert(out.getStageTurnsBase() == 11 && out.getStageTurnsPerDistancePercent() == 101);
    assert(out.getStageTurnsJitter() == 5 && out.getStageTurnsMax() == 45);
    assert(out.getFadeRateBase() == 97 && out.getFadeRateWarModifier() == -18);
    assert(out.getFadeRatePeaceBonus() == 16 && out.getFadeRateScoreLeadModifier() == -8);
    assert(out.getFadeRateRandom() == 13 && out.getFadeRateMin() == 30 && out.getFadeRateMax() == 150);
}
void verifyStock(std::vector<Node> const& stock) {
    assert(stock.size() == 3);
    for (size_t i = 0; i < stock.size(); ++i) {
        CvPlotChangeAxisInfo info;
        read(info, stock[i]);
        std::string const name(info.getType());
        assert(info.getWorldDepth() == 2 && info.getStageTurnsBase() == 5);
        if (name == "PLOT_CHANGE_AXIS_WINDIGO_WINTER") {
            assert(info.getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_TUNDRA);
            assert(info.getReplacementTerrain(TERRAIN_PLAINS) == TERRAIN_TUNDRA);
            assert(info.getReplacementTerrain(TERRAIN_DESERT) == TERRAIN_TUNDRA);
            assert(info.getReplacementTerrain(TERRAIN_TUNDRA) == TERRAIN_SNOW);
            assert(info.getReplacementFeature(FEATURE_JUNGLE) == FEATURE_FOREST);
            assert(info.isFeatureRemoved(FEATURE_FLOOD_PLAINS));
            assert(info.isFeatureRemoved(FEATURE_OASIS));
        }
        else if (name == "PLOT_CHANGE_AXIS_DAYBREAKERS_NOON") {
            assert(info.getReplacementTerrain(TERRAIN_SNOW) == TERRAIN_TUNDRA);
            assert(info.getReplacementTerrain(TERRAIN_TUNDRA) == TERRAIN_PLAINS);
            assert(info.getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_PLAINS);
            assert(info.getReplacementTerrain(TERRAIN_PLAINS) == TERRAIN_DESERT);
            assert(info.getReplacementFeature(FEATURE_JUNGLE) == FEATURE_FOREST);
            assert(info.isFeatureRemoved(FEATURE_FOREST));
        }
        else {
            assert(name == "PLOT_CHANGE_AXIS_EVERFREE_OVERGROWTH");
            assert(info.getReplacementTerrain(TERRAIN_GRASS) == NO_TERRAIN);
            assert(info.getReplacementFeature(FEATURE_FOREST) == FEATURE_JUNGLE);
            assert(info.getTerrainFeatureGrowth(TERRAIN_GRASS) == FEATURE_FOREST);
            assert(info.getTerrainFeatureGrowth(TERRAIN_PLAINS) == FEATURE_FOREST);
            assert(info.getFeatureGrowthPercent() == 70);
        }
    }
}

#include "stock-fixture.inc"

int main(int argc, char** argv) {
    std::string const which = (argc > 1 ? argv[1] : "stock");
    if (which == "stock") {
        verifyStock(stockTrees());
    }
    else {
        CvPlotChangeAxisInfo prior;
        defaults(prior);
        expectParent(prior);
        if (which == "lifetime") {
            CvPlotChangeAxisInfo empty;
            CvPlotChangeAxisInfo emptyCopy(empty);
            assert(emptyCopy.getReplacementTerrain(TERRAIN_GRASS) == NO_TERRAIN);
            assert(emptyCopy.getReplacementFeature(FEATURE_FOREST) == NO_FEATURE);
            assert(emptyCopy.getReplacementBonus(BONUS_FOOD) == NO_BONUS);
            assert(emptyCopy.getReplacementImprovement(IMPROVEMENT_FARM) == NO_IMPROVEMENT);
            assert(emptyCopy.getReplacementRoute(ROUTE_ROAD) == NO_ROUTE);
            assert(emptyCopy.getTerrainFeatureGrowth(TERRAIN_GRASS) == NO_FEATURE);
            assert(!emptyCopy.isFeatureRemoved(FEATURE_FOREST));
            assert(emptyCopy.getWorldDepth() == 1 && emptyCopy.getFadeRateMax() == 200);
            CvPlotChangeAxisInfo* surviving;
            {
                CvPlotChangeAxisInfo ephemeral;
                defaults(ephemeral);
                surviving = new CvPlotChangeAxisInfo(ephemeral);
                assert(std::string(surviving->getType()).empty());
            }
            Node r = axis("CHILD_REPLACED");
            Node f("FeatureReplacements");
            f.children.push_back(pairRule("FeatureReplacement", "FeatureType", "FEATURE_FOREST",
                "ReplacementType", "FEATURE_JUNGLE"));
            r.children.push_back(f);
            Node b("BonusReplacements");
            b.children.push_back(pairRule("BonusReplacement", "BonusType", "BONUS_STONE",
                "ReplacementType", "BONUS_IRON"));
            r.children.push_back(b);
            Node m("ImprovementReplacements");
            m.children.push_back(pairRule("ImprovementReplacement", "ImprovementType",
                "IMPROVEMENT_COTTAGE", "ReplacementType", "IMPROVEMENT_MINE"));
            r.children.push_back(m);
            Node t("RouteReplacements");
            t.children.push_back(pairRule("RouteReplacement", "RouteType", "ROUTE_RAILROAD",
                "ReplacementType", "ROUTE_PATH"));
            r.children.push_back(t);
            Node g("TerrainFeatureGrowths");
            g.children.push_back(growth("TERRAIN_TUNDRA", "FEATURE_OASIS"));
            r.children.push_back(g);
            Node a("TerrainReplacements");
            a.children.push_back(terrainRule("TERRAIN_GRASS", "TERRAIN_SNOW"));
            r.children.push_back(a);
            Node flags("FeatureRemovals");
            flags.children.push_back(removal("FEATURE_FOREST", "0"));
            flags.children.push_back(removal("FEATURE_JUNGLE", "1"));
            r.children.push_back(flags);
            r.children.push_back(Node("iWorldDepth", "4"));
            for (int i = 0; i < 10; ++i) {
                read(*surviving, r);
                assert(std::string(surviving->getType()) == "CHILD_REPLACED");
                assert(surviving->getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_SNOW);
                assert(surviving->getReplacementTerrain(TERRAIN_TUNDRA) == NO_TERRAIN);
                assert(surviving->getReplacementFeature(FEATURE_JUNGLE) == NO_FEATURE);
                assert(surviving->getReplacementFeature(FEATURE_FOREST) == FEATURE_JUNGLE);
                assert(surviving->getReplacementBonus(BONUS_FOOD) == NO_BONUS);
                assert(surviving->getReplacementBonus(BONUS_STONE) == BONUS_IRON);
                assert(surviving->getReplacementImprovement(IMPROVEMENT_FARM) == NO_IMPROVEMENT);
                assert(surviving->getReplacementImprovement(IMPROVEMENT_COTTAGE) == IMPROVEMENT_MINE);
                assert(surviving->getReplacementRoute(ROUTE_ROAD) == NO_ROUTE);
                assert(surviving->getReplacementRoute(ROUTE_RAILROAD) == ROUTE_PATH);
                assert(surviving->getTerrainFeatureGrowth(TERRAIN_GRASS) == NO_FEATURE);
                assert(surviving->getTerrainFeatureGrowth(TERRAIN_TUNDRA) == FEATURE_OASIS);
                assert(!surviving->isFeatureRemoved(FEATURE_FOREST));
                assert(surviving->isFeatureRemoved(FEATURE_JUNGLE));
                assert(surviving->isFeatureRemoved(FEATURE_OASIS));
                assert(surviving->getWorldDepth() == 4 && surviving->getFeatureGrowthPercent() == 73);
                assert(surviving->getHearthDepth() == 3 && surviving->getHearthRadius() == 4);
                assert(surviving->getStageTurnsBase() == 11 && surviving->getStageTurnsPerDistancePercent() == 101);
                assert(surviving->getStageTurnsJitter() == 5 && surviving->getStageTurnsMax() == 45);
                assert(surviving->getFadeRateBase() == 97 && surviving->getFadeRateWarModifier() == -18);
                assert(surviving->getFadeRatePeaceBonus() == 16 && surviving->getFadeRateScoreLeadModifier() == -8);
                assert(surviving->getFadeRateRandom() == 13 && surviving->getFadeRateMin() == 30 && surviving->getFadeRateMax() == 150);
            }
            delete surviving;
        }
        else {
            CvPlotChangeAxisInfo child(prior);
            assert(std::string(child.getType()).empty());
            Node root = axis("AXIS_CHILD");
            Node rules("TerrainReplacements");
            Node rem("FeatureRemovals");
            Node grow("TerrainFeatureGrowths");
            if (which == "wrong-key")
                rules.children.push_back(terrainRule("TRAIT_AGGRESSIVE", "TERRAIN_GRASS"));
            else if (which == "wrong-value")
                rules.children.push_back(terrainRule("TERRAIN_TUNDRA", "TRAIT_AGGRESSIVE"));
            else if (which == "out-of-range") {
                rules.children.push_back(terrainRule("TRAIT_DISTANT", "TERRAIN_GRASS"));
                rules.children.push_back(terrainRule("TERRAIN_GRASS", "TRAIT_DISTANT"));
            }
            else if (which == "bad-boolean") {
                rem.children.push_back(removal("TRAIT_AGGRESSIVE", "1"));
                rem.children.push_back(removal("FEATURE_FOREST", "not-a-bool"));
            }
            else if (which == "cross-growth") {
                grow.children.push_back(growth("TERRAIN_TUNDRA", "TERRAIN_DESERT"));
                grow.children.push_back(growth("FEATURE_OASIS", "FEATURE_FOREST"));
            }
            else if (which == "mixed") {
                rules.children.push_back(Node("#comment", "before rules"));
                rules.children.push_back(terrainRule("TERRAIN_TUNDRA", "TRAIT_AGGRESSIVE"));
                rules.children.push_back(terrainRule(NULL, "TERRAIN_GRASS"));
                rules.children.push_back(terrainRule("TERRAIN_GRASS", "TERRAIN_SNOW"));
                rules.children.push_back(terrainRule("TERRAIN_PLAINS", NULL));
                rules.children.push_back(Node("#comment", "after rules"));
                grow.children.push_back(growth("TERRAIN_PLAINS", "FEATURE_FOREST"));
                root.children.push_back(Node("iWorldDepth", "9"));
            }
            else if (which == "empty") {
                rules.children.push_back(Node("#comment", "no rules"));
                grow.children.push_back(growth("TERRAIN_PLAINS", "FEATURE_FOREST"));
                root.children.push_back(Node("iWorldDepth", "9"));
            }
            else if (which == "none") {
                rules.children.push_back(terrainRule("TERRAIN_GRASS", "NONE"));
            }
            else if (which == "false-overlay") {
                rem.children.push_back(removal("FEATURE_FOREST", "0"));
                rem.children.push_back(removal("FEATURE_JUNGLE", "1"));
            }
            else assert(!"unknown fixture");
            root.children.push_back(rules);
            root.children.push_back(rem);
            root.children.push_back(grow);
            read(child, root);
            assert(std::string(child.getType()) == "AXIS_CHILD");
            if (which == "none") {
                assert(child.getReplacementTerrain(TERRAIN_GRASS) == NO_TERRAIN);
                assert(child.getReplacementTerrain(TERRAIN_TUNDRA) == NO_TERRAIN);
            }
            else if (which == "mixed") {
                assert(child.getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_SNOW);
                assert(child.getReplacementTerrain(TERRAIN_TUNDRA) == NO_TERRAIN);
                assert(child.getReplacementTerrain(TERRAIN_PLAINS) == NO_TERRAIN);
                assert(child.getTerrainFeatureGrowth(TERRAIN_GRASS) == NO_FEATURE);
                assert(child.getTerrainFeatureGrowth(TERRAIN_PLAINS) == FEATURE_FOREST);
                assert(child.getWorldDepth() == 9);
            }
            else {
                assert(child.getReplacementTerrain(TERRAIN_GRASS) == TERRAIN_TUNDRA);
                assert(child.getReplacementTerrain(TERRAIN_TUNDRA) == TERRAIN_SNOW);
                if (which == "empty") {
                    assert(child.getTerrainFeatureGrowth(TERRAIN_PLAINS) == FEATURE_FOREST);
                    assert(child.getWorldDepth() == 9);
                }
                else {
                    assert(child.getTerrainFeatureGrowth(TERRAIN_GRASS) == FEATURE_FOREST);
                    assert(child.getTerrainFeatureGrowth(TERRAIN_TUNDRA) == NO_FEATURE);
                }
            }
            assert(child.isFeatureRemoved(FEATURE_OASIS));
            assert(child.isFeatureRemoved(FEATURE_FOREST) == (which != "false-overlay"));
            assert(child.isFeatureRemoved(FEATURE_JUNGLE) == (which == "false-overlay"));
        }
        expectParent(prior);
    }
    std::cout << "Axis rules: " << which << " passed" << std::endl;
}
'''


def fallback_stock():
    """Compact checked-in witnesses for all three shipped age rules."""
    parts = (
        ("WINDIGO_WINTER", (("GRASS", "TUNDRA"), ("PLAINS", "TUNDRA"),
                           ("DESERT", "TUNDRA"), ("TUNDRA", "SNOW")),
         ("JUNGLE", "FOREST"), ("FLOOD_PLAINS", "OASIS"), ()),
        ("DAYBREAKERS_NOON", (("SNOW", "TUNDRA"), ("TUNDRA", "PLAINS"),
                            ("GRASS", "PLAINS"), ("PLAINS", "DESERT")),
         ("JUNGLE", "FOREST"), ("FOREST",), ()),
        ("EVERFREE_OVERGROWTH", (), ("FOREST", "JUNGLE"), (), ("GRASS", "PLAINS")),
    )
    root = ET.Element("PlotChangeAxisInfos")
    for name, terrain, feature, removed, growing in parts:
        axis = ET.SubElement(root, "PlotChangeAxisInfo")
        ET.SubElement(axis, "Type").text = "PLOT_CHANGE_AXIS_" + name
        for tag, entry, fields, values in (
                ("TerrainReplacements", "TerrainReplacement", ("TerrainType", "ReplacementType"),
                 [("TERRAIN_" + k, "TERRAIN_" + v) for k, v in terrain]),
                ("FeatureReplacements", "FeatureReplacement", ("FeatureType", "ReplacementType"),
                 [("FEATURE_" + feature[0], "FEATURE_" + feature[1])]),
                ("FeatureRemovals", "FeatureRemoval", ("FeatureType", "bRemoved"),
                 [("FEATURE_" + f, "1") for f in removed]),
                ("TerrainFeatureGrowths", "TerrainFeatureGrowth", ("TerrainType", "FeatureType"),
                 [("TERRAIN_" + t, "FEATURE_FOREST") for t in growing])):
            if not values:
                continue
            node = ET.SubElement(axis, tag)
            for pair in values:
                item = ET.SubElement(node, entry)
                for key, val in zip(fields, pair):
                    ET.SubElement(item, key).text = val
        ET.SubElement(axis, "iWorldDepth").text = "2"
        ET.SubElement(axis, "iStageTurnsBase").text = "5"
        if growing:
            ET.SubElement(axis, "iFeatureGrowthPercent").text = "70"
    return list(root)


def stock_fixture(stock_file):
    if stock_file is None:
        stock = fallback_stock()
    else:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        tree = ET.parse(stock_file, parser=parser)
        stock = [e for e in tree.iter() if isinstance(e.tag, str)
                 and e.tag.split("}")[-1] == "PlotChangeAxisInfo"]
        if len(stock) != 3:
            raise ValueError("stock axis XML must contain the three shipped age definitions")
    lines = ["std::vector<Node> stockTrees() {", "std::vector<Node> stock;"]
    names = iter(range(1000))

    def visit(element):
        tag = element.tag.split("}")[-1] if isinstance(element.tag, str) else "#comment"
        value = (element.text or "").strip() if tag != "#comment" else ""
        node = "n%d" % next(names)
        lines.append("Node %s(%s, %s);" % (node, json.dumps(tag), json.dumps(value)))
        for child in element:
            lines.append("%s.children.push_back(%s);" % (node, visit(child)))
        return node

    for item in stock:
        lines.append("stock.push_back(%s);" % visit(item))
    lines.extend(("return stock;", "}"))
    return "\n".join(lines) + "\n"


def main(default_case="all"):
    cases = ("stock", "lifetime", "wrong-key", "wrong-value", "out-of-range",
             "bad-boolean", "cross-growth", "mixed", "empty", "none", "false-overlay")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL")
    parser.add_argument("--stock-xml", type=Path)
    parser.add_argument("--case", choices=("all",) + cases, default=default_case)
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--sanitize", default="address,undefined")
    opts = parser.parse_args()
    header = (opts.source / "CvInfo_Terrain.h").read_text()
    start = header.index("class CvPlotChangeAxisInfo :")
    end = header.index("\n};", start) + len("\n};")
    impl = (opts.source / "CvInfo_Terrain.cpp").read_text()
    impl = impl[impl.index("CvPlotChangeAxisInfo::CvPlotChangeAxisInfo()"):
                impl.index("const TCHAR* CvTerrainInfo::getButton() const")]
    environment = os.environ.copy()
    # LeakSanitizer cannot run on ptrace-based hosts. ASan and UBSan still run.
    environment.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    with tempfile.TemporaryDirectory(prefix="advciv-axis-typed-") as directory:
        root = Path(directory)
        src = root / "axis-rule-types.cpp"
        exe = root / "axis-rule-types"
        (root / "stock-fixture.inc").write_text(stock_fixture(opts.stock_xml))
        src.write_text(PRELUDE + header[start:end] + "\n" + impl + DRIVER)
        flags = ["-fsanitize=" + opts.sanitize, "-fno-sanitize-recover=all"] if opts.sanitize else []
        subprocess.run([opts.cxx, "-std=c++03", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fno-exceptions", "-no-pie"] + flags +
                       [str(src), "-o", str(exe)], check=True)
        for case in (cases if opts.case == "all" else (opts.case,)):
            subprocess.run([str(exe), case], check=True, cwd=root, env=environment)


if __name__ == "__main__":
    main()
