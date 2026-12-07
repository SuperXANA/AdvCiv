#!/usr/bin/env python3
# <XANA 12-06-2026: ChatGPT regression for Portal event feature types>
"""Compile the exact event feature load, weight and direct-trigger guards."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]


def body(text, signature):
    start = text.index(signature)
    return text[start:text.index("\n}", start) + 2]


def between(text, begin, end):
    a = text.index(begin)
    return text[a:text.index(end, a)]


def source(root, name):
    return (root / "CvGameCoreDLL" / name).read_text()


def info_types(path, entry_type):
    return [e.findtext("{*}Type") for e in ET.parse(path).findall(".//{*}" + entry_type)]


def fixture_data(root):
    xml = root / "Assets" / "XML"
    features = info_types(xml / "Terrain" / "CIV4FeatureInfos.xml", "FeatureInfo")
    techs = info_types(xml / "Technologies" / "CIV4TechInfos.xml", "TechInfo")
    triggers = ET.parse(xml / "Events" / "CIV4EventTriggerInfos.xml")
    authored = Counter(node.text.strip() for node in
                       triggers.findall(".//{*}FeaturesRequired/{*}FeatureType"))
    assert authored["NONE"] == 7
    assert sum(authored.values()) - authored["NONE"] == 13
    assert set(authored) <= (set(features) | {"NONE"})
    assert features.index("FEATURE_PORTAL_MIST") == techs.index("TECH_LITERATURE")
    assert techs.index("TECH_FUTURE_TECH") >= len(features)
    tech_names = ", ".join(json.dumps(v) for v in techs)
    feature_names = ", ".join(json.dumps(v) for v in features)
    return ("char const* const techNames[] = {" + tech_names + "};\n"
            "char const* const featureNames[] = {" + feature_names + "};\n"), authored


PRELUDE = r'''
#include <cassert>
#include <climits>
#include <cstring>
#include <string>
#include <vector>

// <XANA 12-07-2026: ChatGPT keep Portal event weights within RNG bounds>
#include <algorithm>
#include <stdint.h>
typedef int64_t __int64;
// </XANA 12-07-2026: ChatGPT keep Portal event weights within RNG bounds>
typedef std::string CvString;
typedef char TCHAR;
enum { MAX_INT = INT_MAX };
enum FeatureTypes { NO_FEATURE = -1, FIRST_FEATURE = 0, LAST_FEATURE = 6 };
enum EventTriggerTypes { LETTER };

int failedAssertions, lookedUpFeatures, constructedLocations;
#define FAssertMsg(expr, msg) ((expr) ? (void)0 : (void)++failedAssertions)

struct CvEventTriggerInfo {
    std::vector<int> features;
    int probability;
    int getFeatureRequired(int i) const { return features.at(i); }
    int getNumFeaturesRequired() const { return static_cast<int>(features.size()); }
    int getProbability() const { return probability; }
};

struct FeatureInfo {
    char const* type;
    char const* getType() const { return type; }
    bool isPortal() const { return strcmp(type, "FEATURE_PORTAL_MIST") == 0; }
};

struct PortalNetwork {
    int countActiveLinks(int) const { return 1; }
    int getEventWeightPercent(int) const { return 150; }
};

struct Game {
    bool isEventActive(EventTriggerTypes) const { return true; }
    PortalNetwork const& getPortals() const {
        static PortalNetwork const portals;
        return portals;
    }
};

struct Globals {
    CvEventTriggerInfo trigger;
    std::vector<FeatureInfo> featureTable;
    int getNumFeatureInfos() const { return static_cast<int>(featureTable.size()); }
    int getInfoTypeForString(char const* type, bool) const;
    CvEventTriggerInfo& getInfo(EventTriggerTypes) { return trigger; }
    FeatureInfo const& getInfo(FeatureTypes e) const {
        ++lookedUpFeatures;
        assert(e >= 0 && e < getNumFeatureInfos());
        return featureTable.at(e);
    }
    Game const& getGame() const {
        static Game const game;
        return game;
    }
} GC;

struct CvPlayer {
    int getID() const { return 0; }
    int getEventTriggerWeight(EventTriggerTypes) const;
};

struct EventTriggeredData {};

int Globals::getInfoTypeForString(char const* type, bool) const {
    for (unsigned int i = 0; i < sizeof(techNames)/sizeof(*techNames); ++i) {
        if (strcmp(techNames[i], type) == 0)
            return i;
    }
    for (unsigned int i = 0; i < sizeof(featureNames)/sizeof(*featureNames); ++i) {
        if (strcmp(featureNames[i], type) == 0)
            return i;
    }
    return -1;
}
'''


CASES = r'''
int main() {
    bool const original = @ORIGINAL@;
    for (unsigned int i = 0; i < sizeof(featureNames)/sizeof(*featureNames); ++i) {
        FeatureInfo const f = {featureNames[i]};
        GC.featureTable.push_back(f);
    }
    std::vector<int>& features = GC.trigger.features;
    CvPlayer const player;
    GC.trigger.probability = 200;
    assert(player.getEventTriggerWeight(LETTER) == 200);
    assert(checkDirect(LETTER) != NULL);

    appendRequirement(features, "NONE");
    assert(features.size() == 1 && features[0] == NO_FEATURE);
    assert(failedAssertions == 0);
    assert(!isPortalOnlyEvent(GC.trigger));
    assert(player.getEventTriggerWeight(LETTER) == 200);
    assert(checkDirect(LETTER) != NULL);

    // Valid mixed lists preserve the existing generic dispatch and weight.
    appendRequirement(features, "FEATURE_PORTAL_MIST");
    assert(features[1] == 6 && !isPortalOnlyEvent(GC.trigger));
    assert(player.getEventTriggerWeight(LETTER) == 300);
    assert(checkDirect(LETTER) != NULL);
    features[0] = 4; // FOREST instead of bare ground.
    assert(!isPortalOnlyEvent(GC.trigger));
    assert(player.getEventTriggerWeight(LETTER) == 300);
    features.erase(features.begin());
    assert(isPortalOnlyEvent(GC.trigger));
    assert(player.getEventTriggerWeight(LETTER) == 300);

    char const* invalid[] = {"TECH_LITERATURE", "TECH_FUTURE_TECH", "NO_SUCH_FEATURE"};
    for (unsigned int i = 0; i < sizeof(invalid)/sizeof(*invalid); ++i) {
        features.clear();
        int const beforeLookup = lookedUpFeatures;
        appendRequirement(features, invalid[i]);
        assert(features.size() == 1);
        int const previous[] = {6, 91, NO_FEATURE};
        assert(features[0] == (original ? previous[i] : MAX_INT));
        if (!original) {
            // Only the in-range foreign ID justifies a canonical type lookup.
            assert(lookedUpFeatures - beforeLookup == (i == 0 ? 1 : 0));
            assert(failedAssertions == static_cast<int>(i + 1));
        }
        int const beforeDirect = constructedLocations;
        int const beforeWeight = lookedUpFeatures;
        GC.trigger.probability = -1; // mandatory event
        assert(player.getEventTriggerWeight(LETTER) == (original ? -1 : 0));
        assert((checkDirect(LETTER) != NULL) == original);
        assert(constructedLocations == beforeDirect + (original ? 1 : 0));
        assert(lookedUpFeatures == beforeWeight);
        if (!original) {
            appendRequirement(features, "FEATURE_PORTAL_MIST");
            int const beforeMixed = lookedUpFeatures;
            GC.trigger.probability = 200;
            assert(player.getEventTriggerWeight(LETTER) == 0);
            assert(checkDirect(LETTER) == NULL);
            assert(lookedUpFeatures == beforeMixed);
        }
    }
    if (!original) {
        // Raw invalid ordinals are rejected even outside the XML reader.
        features.assign(1, -2);
        assert(player.getEventTriggerWeight(LETTER) == 0);
        assert(checkDirect(LETTER) == NULL);
        features[0] = GC.getNumFeatureInfos();
        assert(player.getEventTriggerWeight(LETTER) == 0);
        assert(checkDirect(LETTER) == NULL);
    }
}
'''


def production(root, original):
    reader = source(root, "CvInfo_RandomEvent.cpp")
    player = source(root, "CvPlayer.cpp")
    feat = between(reader, 'if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),"FeaturesRequired"))',
                   'if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),"TerrainsRequired"))')
    load = between(feat, "m_aiFeaturesRequired.push_back(", ";") + ";"
    load = load.replace("m_aiFeaturesRequired", "features")
    if original:
        load = load.replace("pXML->FindInInfoClass(szTextVal)", "GC.getInfoTypeForString(szTextVal.c_str(), true)")
    else:
        assert "resolveEventTriggerFeatureType" in load

    signatures = []
    if not original:
        signatures = [
            body(reader, "static int resolveEventTriggerFeatureType("),
            body(player, "static bool hasValidEventFeatureRequirements("),
        ]
    signatures += [
        body(player, "static bool isPortalOnlyEvent("),
        "static void appendRequirement(std::vector<int>& features, CvString const& szTextVal) {\n" + load + "\n}",
    ]

    w = body(player, "int CvPlayer::getEventTriggerWeight(")
    active = between(w, "if (!GC.getGame().isEventActive", "if (kTrigger.getNumObsoleteTechs")
    mandatory = between(w, "if (kTrigger.getProbability() < 0)", "if (kTrigger.isProbabilityUnitMultiply()")
    portal = between(w, "/*\t<mlp.portal> Triggers", "\n}")
    signatures.append("int CvPlayer::getEventTriggerWeight(EventTriggerTypes eTrigger) const {\n"
                      "    CvEventTriggerInfo const& kTrigger = GC.getInfo(eTrigger);\n" +
                      active + mandatory + portal + "\n}")

    direct = body(player, "EventTriggeredData* CvPlayer::initTriggeredData(")
    setup = between(direct, "CvEventTriggerInfo& kTrigger", "CvCity* pCity")
    signatures.append("static EventTriggeredData* checkDirect(EventTriggerTypes eEventTrigger) {\n" +
                      setup + "    (void)kTrigger;\n    static EventTriggeredData data;\n"
                      "    ++constructedLocations;\n    return &data;\n}")
    return "\n".join(signatures)


def run(root, data, original):
    with tempfile.TemporaryDirectory(prefix="portal-event-feature-") as tmp:
        cpp, exe = Path(tmp) / "fixture.cpp", Path(tmp) / "fixture"
        cpp.write_text(data + PRELUDE + production(root, original) +
                       CASES.replace("@ORIGINAL@", "true" if original else "false"))
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic-errors", "-Wall",
                        "-Wextra", "-Werror", "-fno-exceptions", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--negative-control", type=Path, help="Original Portal worktree")
    args = parser.parse_args()
    data, authored = fixture_data(ROOT)
    run(ROOT, data, False)
    print("PASS: typed event features, mandatory and direct dispatch, 7 NONE and 13 typed stock entries")
    if args.negative_control is not None:
        run(args.negative_control, data, True)
        print("PASS: original control retained foreign ordinals and accepted malformed direct/mandatory triggers")
# </XANA 12-06-2026: ChatGPT regression for Portal event feature types>
