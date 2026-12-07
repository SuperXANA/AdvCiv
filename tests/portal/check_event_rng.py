#!/usr/bin/env python3
# <XANA 12-07-2026: ChatGPT keep Portal event weights within RNG bounds>
"""Exercise production Portal weights and cumulative event selection."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from check_event_feature_types import ROOT, between, body, source


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdlib>
#include <cstring>
#include <stdint.h>
#include <vector>

typedef int64_t __int64;
enum { MAX_INT = INT_MAX, MIN_INT = INT_MIN, NO_BUILDINGCLASS = -1 };
enum PlayerTypes { PLAYER };
enum EventTriggerTypes { FIRST, LAST, FORCED, IGNORED, END };
enum FeatureTypes { NO_FEATURE = -1, MIST };
typedef int BuildingClassTypes;
#define FAssert(value) assert(value)
#define FOR_EACH_ENUM(type) for (int i = FIRST; i < END; ++i) \
    for (EventTriggerTypes eLoopEventTrigger = static_cast<EventTriggerTypes>(i); \
         eLoopEventTrigger != END; eLoopEventTrigger = END)

struct CvRandom {
    static int getRange() { return 65535; }
};
std::vector<int> draws, requested;
int SyncRandNum(int outcomes) {
    assert(outcomes > 0 && outcomes <= CvRandom::getRange());
    assert(requested.size() < draws.size());
    int const result = draws[requested.size()];
    requested.push_back(outcomes);
    assert(result >= 0 && result < outcomes);
    return result;
}

struct PortalNetwork {
    int links;
    int countActiveLinks(PlayerTypes) const { return links; }
    int getEventWeightPercent(PlayerTypes) const;
};
struct CvEventTriggerInfo {
    int probability, mistCount, unitMultiplier, buildingMultiplier;
    int getProbability() const { return probability; }
    int getNumFeaturesRequired() const { return mistCount; }
    int getFeatureRequired(int) const { return MIST; }
    bool isProbabilityUnitMultiply() const { return unitMultiplier > 0; }
    int getNumUnits() const { return unitMultiplier; }
    bool isProbabilityBuildingMultiply() const { return buildingMultiplier > 0; }
    int getNumBuildings() const { return buildingMultiplier; }
    int getNumBuildingsRequired() const { return buildingMultiplier; }
    int getBuildingRequired(int i) const { return i; }
};
struct PlotFeature {
    bool isPortal() const { return true; }
};
struct Globals {
    int perLink, maxBonus;
    PortalNetwork portals;
    CvEventTriggerInfo triggers[END];
    int getDefineINT(const char* key, int) const {
        return std::strcmp(key, "PORTAL_EVENT_WEIGHT_PER_LINK") == 0 ? perLink : maxBonus;
    }
    Globals const& getGame() const { return *this; }
    PortalNetwork const& getPortals() const { return portals; }
    CvEventTriggerInfo const& getInfo(EventTriggerTypes event) const { return triggers[event]; }
    PlotFeature getInfo(FeatureTypes) const { return PlotFeature(); }
} GC;

struct EventTriggeredData {
    int id;
    int getID() const { return id; }
};
struct Unit {
    int getTriggerValue(EventTriggerTypes, void*, bool) const { return 1; }
};
#define FOR_EACH_UNIT(name, player) for (int i = 0; i < unitCount; ++i) \
    for (Unit* name = &unit; name != NULL; name = NULL)

struct CvPlayer {
    EventTriggeredData data[END];
    int buildingCount, unitCount;
    mutable Unit unit;
    std::vector<int> fired, deleted;
    PlayerTypes getID() const { return PLAYER; }
    int getBuildingClassCount(BuildingClassTypes) const { return buildingCount; }
    void trigger(EventTriggerTypes event) { fired.push_back(event); }
    void trigger(EventTriggeredData const& data) { fired.push_back(data.id); }
    EventTriggeredData* initTriggeredData(EventTriggerTypes event) {
        data[event].id = event;
        return &data[event];
    }
    void deleteEventTriggered(int event) { deleted.push_back(event); }
    int getEventTriggerWeight(EventTriggerTypes) const;
    void chooseTrigger(bool bNewEventEligible);
};
'''

CASES = r'''
int main(int argc, char** argv)
{
    assert(argc == 2);
    int const mode = std::atoi(argv[1]);
    GC.perLink = (mode == 1 ? INT_MIN : (mode == 2 ? INT_MAX : 50));
    GC.maxBonus = (mode == 2 ? INT_MAX : (mode == 3 ? INT_MIN : 300));
    GC.portals.links = 1;
    CvPlayer player = CvPlayer();
    GC.triggers[FIRST].mistCount = 1;
    GC.triggers[FIRST].probability = INT_MAX;
    assert(player.getEventTriggerWeight(FIRST) == INT_MAX);
    GC.portals.links = INT_MAX;
    int const expectedPercent[] = {300, 100, INT_MAX, 100};
    assert(GC.portals.getEventWeightPercent(PLAYER) == expectedPercent[mode]);
    assert(player.getEventTriggerWeight(FIRST) == INT_MAX);
    player.unitCount = 2;
    player.buildingCount = INT_MAX;
    GC.triggers[FIRST].unitMultiplier = 2;
    GC.triggers[FIRST].buildingMultiplier = 2;
    assert(player.getEventTriggerWeight(FIRST) == INT_MAX);
    player.buildingCount = 0;
    assert(player.getEventTriggerWeight(FIRST) == 0);
    GC.triggers[FIRST].unitMultiplier = GC.triggers[FIRST].buildingMultiplier = 0;
    GC.triggers[FORCED].probability = -1;
    GC.triggers[FORCED].mistCount = 1;
    GC.triggers[IGNORED].probability = -2;
    GC.portals.links = 0;
    assert(player.getEventTriggerWeight(FORCED) == -1);
    assert(player.getEventTriggerWeight(IGNORED) == -2);
    assert(player.getEventTriggerWeight(FIRST) == 0);
    player.chooseTrigger(false);
    assert(requested.empty() && player.fired.size() == 1 && player.fired[0] == FORCED);
    if (mode != 0)
        return 0;

    // At the native maximum the old single call and outcome are exact.
    GC.portals.links = 2;
    GC.triggers[FIRST].probability = 43690; // 65,535 after the 150% boost.
    player.fired.clear();
    draws.push_back(65534);
    player.chooseTrigger(true);
    assert(requested.size() == 1 && requested[0] == 65535);
    assert(player.fired.size() == 2 && player.fired[0] == FORCED && player.fired[1] == FIRST);

    // One Portal and a later tiny event push the pool over that limit.
    requested.clear(); draws.clear(); player.fired.clear();
    GC.triggers[LAST].probability = 1;
    draws.push_back(32767); draws.push_back(1); // 65,535 in two chunks.
    player.chooseTrigger(true);
    assert(requested.size() == 2 && requested[0] == 32768 && requested[1] == 2);
    assert(player.fired.size() == 2 && player.fired[1] == LAST);
    assert(player.deleted.size() == 1 && player.deleted[0] == FIRST);

    // Reject an out-of-range roll, then draw the final slot.
    requested.clear(); draws.clear(); player.fired.clear(); player.deleted.clear();
    GC.triggers[LAST].probability = 2;
    draws.push_back(32767); draws.push_back(3); // 131,071, outside a 65,537-slot pool.
    draws.push_back(16384); draws.push_back(0); // 65,536, inside LAST.
    player.chooseTrigger(true);
    assert(requested.size() == 4 && requested[1] == 4 && requested[3] == 4);
    assert(player.fired.size() == 2 && player.fired[1] == LAST);

    // A sum above INT_MAX also keeps the last weight-one slot reachable.
    requested.clear(); draws.clear(); player.fired.clear(); player.deleted.clear();
    GC.triggers[FIRST].probability = INT_MAX;
    GC.triggers[LAST].probability = 1;
    draws.push_back(32767); draws.push_back(32767); draws.push_back(1);
    player.chooseTrigger(true);
    assert(requested.size() == 3 && requested[2] == 2);
    assert(player.fired.size() == 2 && player.fired[1] == LAST);
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    player = source(args.root, "CvPlayer.cpp")
    portal = source(args.root, "PortalNetwork.cpp")
    weight = body(player, "int CvPlayer::getEventTriggerWeight(")
    selection = player[player.index("void CvPlayer::doEvents()"):]
    picker_start = ("\t// Both the number of triggers" if "typedef std::vector" in selection
                    else "\tstd::vector<std::pair<EventTriggeredData*,int> >")
    wide_roll = (body(player, "static __int64 drawWideEventRoll(")
                 if "static __int64 drawWideEventRoll(" in player else "")
    snippets = [
        body(portal, "int PortalNetwork::getEventWeightPercent("),
        "int CvPlayer::getEventTriggerWeight(EventTriggerTypes eTrigger) const {",
        "    CvEventTriggerInfo const& kTrigger = GC.getInfo(eTrigger);",
        weight[weight.index("if (kTrigger.getProbability() < 0)"):],
        wide_roll,
        "void CvPlayer::chooseTrigger(bool bNewEventEligible) {",
        between(selection, picker_start, "\tstd::vector<int> aCleanup;"),
        "}",
    ]
    with tempfile.TemporaryDirectory(prefix="portal-event-rng-") as temp:
        cpp, exe = Path(temp) / "fixture.cpp", Path(temp) / "fixture"
        cpp.write_text(PRELUDE + "\n".join(snippets) + CASES)
        subprocess.run(["c++", "-std=c++03", "-pedantic-errors", "-Wall", "-Wextra",
                        "-Werror", "-fno-exceptions", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", str(cpp), "-o", str(exe)], check=True)
        for mode in range(4):
            subprocess.run([str(exe), str(mode)], check=True)
    print("PASS: Portal event weight limits, forced triggers, native RNG parity and wide weighted selection")


if __name__ == "__main__":
    main()
# </XANA 12-07-2026: ChatGPT keep Portal event weights within RNG bounds>
