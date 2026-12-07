#!/usr/bin/env python3
"""Check the live Portal Mist source gate and existing scheduled transitions."""

# <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
import argparse
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <vector>

enum PlayerTypes { NO_PLAYER = -1, FIRST, SECOND, THIRD, MAX_PLAYERS };
enum CivPlayerTypes { FIRST_CIV, SECOND_CIV, THIRD_CIV };
enum LeaderHeadTypes { NO_LEADER = -1, ORDINARY, SOURCE_ONE, SOURCE_TWO };
enum PortalStatus { PORTAL_DORMANT, PORTAL_ACTIVE };
enum { MAJOR_CIV };
struct CvUnit {};
struct CvPlot {};
struct CvPlayer {
    PlayerTypes id;
    LeaderHeadTypes leader;
    bool alive;
    int cities;
    int tradeRefreshes;
    bool isAlive() const { return alive; }
    PlayerTypes getID() const { return id; }
    LeaderHeadTypes getLeaderType() const { return leader; }
    int getNumCities() const { return cities; }
    void updateTradeRoutes() { ++tradeRefreshes; }
} players[MAX_PLAYERS];
CvPlayer& getPlayer(PlayerTypes player) { return players[player]; }
#define GET_PLAYER(player) getPlayer(player)
CivPlayerTypes& operator++(CivPlayerTypes& value) {
    value = static_cast<CivPlayerTypes>(value + 1);
    return value;
}
#define FOR_EACH_ENUM(type) for (CivPlayerTypes eLoopCivPlayer = FIRST_CIV; eLoopCivPlayer <= THIRD_CIV; ++eLoopCivPlayer)
#define PROFILE_FUNC()

template<int status>
struct PlayerIter {
    unsigned index;
    PlayerIter() : index(0) {}
    bool hasNext() const { return index < MAX_PLAYERS; }
    CvPlayer* operator->() const { return &players[index]; }
    void operator++() { ++index; }
};
struct CvPortalLeaderInfo {
    enum Field { Source };
    bool get(Field) const { return true; }
};
struct Globals {
    bool requireSource;
    bool getDefineBOOL(const char*, bool) const { return requireSource; }
} GC;
struct PortalNetwork {
    struct Portal { PortalStatus eStatus; PlayerTypes eUser; };
    std::vector<Portal> m_portals;
    bool m_bInitialized, m_bSourcePresent, m_bSourceAvailable;
    int m_iSourceCities;
    PlayerTypes m_eCalibrateNext;
    int startSpawns, arrivals, banishments, spawns, fades, entries, relinks;
    void reset();
    void init();
    void doTurn();
    void unitEntered(CvUnit&, CvPlot const&);
    bool checkSourcePresent(int* = NULL) const;
    bool sourceLeaderChanged(LeaderHeadTypes, LeaderHeadTypes);
    bool refreshSourceAvailability();
    void updateLinks(bool = true);
    bool isSourcePresent() const { return m_bSourceAvailable; }
    CvPortalLeaderInfo const* getLeaderInfo(LeaderHeadTypes leader) const {
        static CvPortalLeaderInfo const source = CvPortalLeaderInfo();
        return leader == SOURCE_ONE || leader == SOURCE_TWO ? &source : NULL;
    }
    void syncWithMap() {}
    void ensureStartPortals() { ++startSpawns; }
    void sourceArrived() { ++arrivals; }
    void sourceBanished() { ++banishments; }
    void spawnRandomPortal() { ++spawns; }
    void fadeRandomPortal() { ++fades; }
    void updateLink(Portal& portal) const {
        portal.eStatus = isSourcePresent() ? PORTAL_ACTIVE : PORTAL_DORMANT;
    }
};
'''

DRIVER = r'''
int main(int argc, char** argv) {
    assert(argc == 2);
    GC.requireSource = std::strcmp(argv[1], "optional") != 0;
    players[FIRST].id = FIRST;
    players[FIRST].leader = SOURCE_ONE;
    players[FIRST].alive = true;
    players[FIRST].cities = 2;
    players[SECOND].id = SECOND;
    players[SECOND].leader = SOURCE_TWO;
    players[SECOND].alive = true;
    players[SECOND].cities = 1;
    players[THIRD].id = THIRD;
    players[THIRD].leader = ORDINARY;
    players[THIRD].alive = true;

    PortalNetwork network = PortalNetwork();
    network.reset();
    assert(!network.sourceLeaderChanged(NO_LEADER, SOURCE_ONE));
    network.init();
    assert(network.isSourcePresent() && network.startSpawns == 1);
    assert(network.m_iSourceCities == 3);
    PortalNetwork::Portal const portal = { PORTAL_ACTIVE, THIRD };
    network.m_portals.push_back(portal);
    CvUnit unit;
    CvPlot plot;
    network.unitEntered(unit, plot);
    assert(network.entries == 1);

    players[FIRST].alive = false;
    assert(!network.sourceLeaderChanged(SOURCE_ONE, NO_LEADER));
    assert(network.isSourcePresent());
    players[SECOND].leader = ORDINARY;
    bool const changed = network.sourceLeaderChanged(SOURCE_TWO, ORDINARY);
    assert(changed == GC.requireSource);
    if (changed)
        network.updateLinks(false);
    assert(network.m_portals[0].eStatus == PORTAL_ACTIVE);
    assert(players[THIRD].tradeRefreshes == (GC.requireSource ? 1 : 0));
    assert(network.m_bSourcePresent && network.banishments == 0 && network.fades == 0);
    network.unitEntered(unit, plot);
    if (!GC.requireSource) {
        assert(network.entries == 2);
        return 0;
    }
    assert(network.entries == 1);
    assert(!network.isSourcePresent() && !network.refreshSourceAvailability());

    // Deserializing keeps the scheduled bit until all player data can be checked.
    network.m_bSourceAvailable = network.m_bSourcePresent;
    assert(network.refreshSourceAvailability() && !network.isSourcePresent());
    network.doTurn();
    assert(!network.m_bSourcePresent && network.banishments == 1);
    assert(network.fades == 0 && network.arrivals == 0);
    players[FIRST].alive = true;
    assert(!network.sourceLeaderChanged(NO_LEADER, SOURCE_ONE));
    network.unitEntered(unit, plot);
    assert(network.entries == 1);
    network.doTurn();
    assert(network.isSourcePresent() && network.arrivals == 1 && network.spawns == 0);
    network.unitEntered(unit, plot);
    assert(network.entries == 2);
    return 0;
}
'''


def section(source, signature):
    start = source.index(signature)
    return source[start:source.index('\n}', start) + 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2]
                        / 'CvGameCoreDLL/PortalNetwork.cpp')
    parser.add_argument('--compiler', default='g++')
    args = parser.parse_args()
    code = args.source.read_text(encoding='latin-1')
    definitions = [section(code, signature) for signature in (
        'void PortalNetwork::reset()', 'void PortalNetwork::init()',
        'bool PortalNetwork::checkSourcePresent(',
        'bool PortalNetwork::sourceLeaderChanged(',
        'bool PortalNetwork::refreshSourceAvailability(',
        'void PortalNetwork::updateLinks(')]
    turn = section(code, 'void PortalNetwork::doTurn()')
    definitions.append(turn[:turn.index('\n\tif (m_bSourcePresent)')] +
                       '\n\t(void)bWasSourceAvailable;\n}')
    entry = section(code, 'void PortalNetwork::unitEntered(')
    definitions.append(entry[:entry.index('\n\tint const iPortal')] +
                       '\n\t(void)kUnit; (void)kPlot; ++entries;\n}')
    with tempfile.TemporaryDirectory(prefix='portal-source-lifecycle-') as temp:
        cpp = Path(temp) / 'source.cpp'
        executable = Path(temp) / 'source'
        cpp.write_text(PRELUDE + '\n'.join(definitions) + DRIVER)
        subprocess.run([args.compiler, '-std=c++03', '-pedantic-errors', '-Wall',
                        '-Wextra', '-Werror', '-fno-exceptions', '-fsanitize=undefined',
                        '-fno-sanitize-recover=all', str(cpp), '-o', str(executable)],
                       check=True)
        for mode in ('required', 'optional'):
            subprocess.run([str(executable), mode], check=True)
    print('PASS: immediate source loss, cached trade refresh, load gate and scheduled reactivation')


if __name__ == '__main__':
    main()
# </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
