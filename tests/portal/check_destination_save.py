#!/usr/bin/env python3
"""Exercise the production Portal Mist destination codec with a memory stream."""

# <XANA 12-07-2026: ChatGPT verify stable Portal save destinations>
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
DLL = 'CvGameCoreDLL/'

PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using std::size_t;
typedef unsigned int uint;
typedef std::string CvString;
typedef std::wstring CvWString;
enum PortalWorldTypes { NO_PORTALWORLD = -1, WORLD0, WORLD1, WORLD2, WORLD_MAX = 100 };
enum PortalLeaderTypes { NO_PORTALLEADER = -1 };
enum LeaderHeadTypes { NO_LEADER = -1 };
enum PlayerTypes { NO_PLAYER = -1, PLAYER0, PLAYER1 };
enum FeatureTypes { NO_FEATURE = -1 };
enum UnitTypes { NO_UNIT = -1 };
class CvPortalLeaderInfo;

#define FAssertMsg(value, message) assert((value) && (message))
#define FAssert(value) assert(value)
#define FAssertBounds(low, high, value) \
    assert(static_cast<int>(value) >= (low) && static_cast<int>(value) < static_cast<int>(high))
#define FEnumBounds(low, high, value) FAssertBounds(low, high, value)

class FDataStreamBase {
public:
    FDataStreamBase() : position(0) {}

    template<typename T> void Write(T value) {
        char const* bytes = reinterpret_cast<char const*>(&value);
        data.insert(data.end(), bytes, bytes + sizeof(T));
    }
    template<typename T> void Read(T* value) {
        assert(position + sizeof(T) <= data.size());
        std::memcpy(value, &data[position], sizeof(T));
        position += sizeof(T);
    }
    void WriteString(char const* text) {
        uint const count = static_cast<uint>(std::strlen(text));
        Write(count);
        data.insert(data.end(), text, text + count);
    }
    void WriteString(std::string const& text) { WriteString(text.c_str()); }
    void ReadString(std::string& text) {
        uint count;
        Read(&count);
        assert(position + count <= data.size());
        text.assign(data.begin() + position, data.begin() + position + count);
        position += count;
    }

    std::vector<char> data;
    size_t position;
};

struct CvPortalWorldInfo {
    std::string type;
    std::vector<CvString> m_aszRemoteCities;
    char const* getType() const { return type.c_str(); }
    int getNumRemoteCities() const { return static_cast<int>(m_aszRemoteCities.size()); }
    char const* getRemoteCityKey(int index) const;
    int findRemoteCity(std::string const& key) const;
};

struct Globals {
    std::vector<CvPortalWorldInfo> worlds;
    bool finalInitialized;
    Globals const& getGame() const { return *this; }
    bool isFinalInitialized() const { return finalInitialized; }
    int getNumPortalWorldInfos() const { return static_cast<int>(worlds.size()); }
    CvPortalWorldInfo const& getInfo(PortalWorldTypes world) const {
        assert(world >= 0 && world < getNumPortalWorldInfos());
        return worlds[world];
    }
    int getInfoTypeForString(char const* type, bool) const {
        if (std::strcmp(type, "TECH_WRONG_TABLE") == 0)
            return 0;
        for (int i = 0; i < getNumPortalWorldInfos(); ++i) {
            if (worlds[i].type == type)
                return i;
        }
        return -1;
    }
} GC;

#define FOR_EACH_ENUM(Kind) \
    for (Kind##Types eLoop##Kind = static_cast<Kind##Types>(0); \
         eLoop##Kind < GC.getNum##Kind##Infos(); \
         eLoop##Kind = static_cast<Kind##Types>(eLoop##Kind + 1))
'''

DRIVER = r'''
uint const REPLAY_SENTINEL = 0x1234ABCD;

CvPortalWorldInfo world(char const* type, char const* first = NULL, char const* second = NULL) {
    CvPortalWorldInfo result;
    result.type = type;
    if (first != NULL)
        result.m_aszRemoteCities.push_back(first);
    if (second != NULL)
        result.m_aszRemoteCities.push_back(second);
    return result;
}

void installWorlds() {
    GC.worlds.clear();
    GC.worlds.push_back(world("PORTALWORLD_AURORAS_EQUESTRIA", "TXT_KEY_PONYVILLE", "TXT_KEY_CANTERLOT"));
    GC.worlds.push_back(world("PORTALWORLD_WARLORD_NORTH", "TXT_KEY_FROSTHOLD", "TXT_KEY_CINDERMARCH"));
    GC.worlds.push_back(world("PORTALWORLD_EMPTY"));
}

PortalNetwork::Portal makePortal(PortalWorldTypes worldType, int remoteCity, int index) {
    PortalNetwork::Portal portal;
    portal.iX = index + 1;
    portal.iY = index + 2;
    portal.eWorld = worldType;
    portal.iRemoteCity = remoteCity;
    portal.iFluctuation = 13 - index;
    portal.iFindCooldown = index + 4;
    portal.iTurnCreated = 72 - index;
    portal.eStatus = (index == 0 ? PORTAL_ACTIVE : PORTAL_BLOCKED);
    portal.eUser = (index == 0 ? PLAYER0 : PLAYER1);
    portal.iCity = 109 + index;
    return portal;
}

void checkScalars(PortalNetwork const& network, int index) {
    PortalNetwork::Portal const& portal = network.getPortalAt(index);
    PortalNetwork::Portal const expected = makePortal(NO_PORTALWORLD, -1, index);
    assert(portal.iX == expected.iX && portal.iY == expected.iY);
    assert(portal.iFluctuation == expected.iFluctuation && portal.iFindCooldown == expected.iFindCooldown);
    assert(portal.iTurnCreated == expected.iTurnCreated && portal.eStatus == expected.eStatus);
    assert(portal.eUser == expected.eUser && portal.iCity == expected.iCity);
}

void loadAndCheckTail(FDataStreamBase& stream, PortalNetwork& network, int expectedCount) {
    stream.Write(REPLAY_SENTINEL);
    network.read(&stream);
    uint sentinel;
    stream.Read(&sentinel);
    assert(sentinel == REPLAY_SENTINEL && stream.position == stream.data.size());
    assert(network.m_bInitialized && network.m_bSourcePresent && network.isSourcePresent());
    assert(network.m_iSourceCities == 3 && network.getNumPortals() == expectedCount);
    for (int i = 0; i < expectedCount; ++i)
        checkScalars(network, i);
}

PortalNetwork exampleNetwork() {
    PortalNetwork network;
    network.m_bInitialized = network.m_bSourcePresent = true;
    network.m_iSourceCities = 3;
    network.m_portals.push_back(makePortal(WORLD0, 1, 0));
    network.m_portals.push_back(makePortal(WORLD1, 0, 1));
    network.m_portals.push_back(makePortal(WORLD2, -1, 2));
    network.m_portals.push_back(makePortal(NO_PORTALWORLD, -1, 3));
    return network;
}

bool checkRoundTrip(bool reorder) {
    FDataStreamBase stream;
    exampleNetwork().write(&stream);
    if (reorder) {
        std::swap(GC.worlds[0], GC.worlds[1]);
        std::reverse(GC.worlds[0].m_aszRemoteCities.begin(), GC.worlds[0].m_aszRemoteCities.end());
        std::reverse(GC.worlds[1].m_aszRemoteCities.begin(), GC.worlds[1].m_aszRemoteCities.end());
    }
    PortalNetwork loaded;
    loadAndCheckTail(stream, loaded, 4);
    PortalNetwork::Portal const& first = loaded.getPortalAt(0);
    PortalNetwork::Portal const& second = loaded.getPortalAt(1);
    if (first.eWorld != (reorder ? WORLD1 : WORLD0) || first.iRemoteCity != (reorder ? 0 : 1) ||
            second.eWorld != (reorder ? WORLD0 : WORLD1) || second.iRemoteCity != (reorder ? 1 : 0)) {
        std::fprintf(stderr, "Portal destinations changed after XML reorder\n");
        return false;
    }
    assert(loaded.getPortalAt(2).eWorld == WORLD2 && loaded.getPortalAt(2).iRemoteCity == -1);
    assert(loaded.getPortalAt(3).eWorld == NO_PORTALWORLD && loaded.getPortalAt(3).iRemoteCity == -1);
    return true;
}

void writeFixtureHeader(FDataStreamBase& stream, uint version, int count) {
    stream.Write(version);
    stream.Write(true);
    stream.Write(true);
    stream.Write(3);
    stream.Write(count);
}

void writeRecordTail(FDataStreamBase& stream, PortalNetwork::Portal const& portal) {
    stream.Write(portal.iFluctuation);
    stream.Write(portal.iFindCooldown);
    stream.Write(portal.iTurnCreated);
    stream.Write(static_cast<int>(portal.eStatus));
    stream.Write(static_cast<int>(portal.eUser));
    stream.Write(portal.iCity);
}

void checkLegacy() {
    PortalNetwork const original = exampleNetwork();
    FDataStreamBase stream;
    writeFixtureHeader(stream, 0, original.getNumPortals());
    for (int i = 0; i < original.getNumPortals(); ++i) {
        PortalNetwork::Portal const& portal = original.getPortalAt(i);
        stream.Write(portal.iX);
        stream.Write(portal.iY);
        stream.Write(static_cast<int>(portal.eWorld));
        stream.Write(portal.iRemoteCity);
        writeRecordTail(stream, portal);
    }
    PortalNetwork loaded;
    loadAndCheckTail(stream, loaded, original.getNumPortals());
    for (int i = 0; i < original.getNumPortals(); ++i) {
        assert(loaded.getPortalAt(i).eWorld == original.getPortalAt(i).eWorld);
        assert(loaded.getPortalAt(i).iRemoteCity == original.getPortalAt(i).iRemoteCity);
    }
}

#ifdef PORTAL_KEYED_CODEC
bool sourceAvailable = true;
int tradeRefreshes = 0;
int attitudeRefreshes = 0;

bool PortalNetwork::refreshSourceAvailability() {
    bool const changed = m_bSourceAvailable != sourceAvailable;
    m_bSourceAvailable = sourceAvailable;
    return changed;
}

void PortalNetwork::updateLinks(bool recompute) {
    assert(!recompute);
    ++tradeRefreshes;
}

void PortalNetwork::refreshAttitudes(bool const* changed) const {
    assert(changed == NULL);
    ++attitudeRefreshes;
}

void checkMissingKeys() {
    FDataStreamBase stream;
    exampleNetwork().write(&stream);
    GC.worlds[1].m_aszRemoteCities.erase(GC.worlds[1].m_aszRemoteCities.begin());
    GC.worlds.erase(GC.worlds.begin());
    PortalNetwork loaded;
    loadAndCheckTail(stream, loaded, 4);
    assert(loaded.getPortalAt(0).eWorld == NO_PORTALWORLD && loaded.getPortalAt(0).iRemoteCity == -1);
    assert(loaded.getPortalAt(1).eWorld == WORLD0 && loaded.getPortalAt(1).iRemoteCity == -1);
    assert(loaded.getPortalAt(2).eWorld == WORLD1 && loaded.getPortalAt(2).iRemoteCity == -1);
    assert(loaded.getPortalAt(3).eWorld == NO_PORTALWORLD && loaded.getPortalAt(3).iRemoteCity == -1);
    assert(loaded.m_bLostDestinationOnLoad);
    GC.finalInitialized = true;
    loaded.onAllGameDataRead();
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    assert(!loaded.m_bLostDestinationOnLoad && tradeRefreshes == 1 && attitudeRefreshes == 1);
    loaded.onAllGameDataRead();
    assert(tradeRefreshes == 1 && attitudeRefreshes == 1);
    sourceAvailable = false;
    loaded.onAllGameDataRead();
    assert(!loaded.isSourcePresent() && tradeRefreshes == 2 && attitudeRefreshes == 2);
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
}

// <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
void checkSavedBlankWorld() {
    GC.finalInitialized = true;
    sourceAvailable = true;
    PortalNetwork::Portal const portal = makePortal(NO_PORTALWORLD, -1, 0);
    for (uint version = 0; version <= 1; ++version) {
        FDataStreamBase stream;
        writeFixtureHeader(stream, version, 1);
        stream.Write(portal.iX);
        stream.Write(portal.iY);
        if (version == 0) {
            stream.Write(static_cast<int>(portal.eWorld));
            stream.Write(portal.iRemoteCity);
        } else {
            stream.WriteString("");
            stream.WriteString("");
        }
        writeRecordTail(stream, portal);
        PortalNetwork loaded;
        loadAndCheckTail(stream, loaded, 1);
        assert(loaded.getPortalAt(0).eWorld == NO_PORTALWORLD);
        assert(loaded.m_bLostDestinationOnLoad);
        int const priorRefreshes = attitudeRefreshes;
        loaded.onAllGameDataRead();
        assert(!loaded.m_bLostDestinationOnLoad && attitudeRefreshes == priorRefreshes + 1);
        loaded.onAllGameDataRead();
        assert(attitudeRefreshes == priorRefreshes + 1);
    }
}
// </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>

void checkForeignWorldKey() {
    PortalNetwork::Portal const portal = makePortal(NO_PORTALWORLD, -1, 0);
    FDataStreamBase stream;
    writeFixtureHeader(stream, 1, 1);
    stream.Write(portal.iX);
    stream.Write(portal.iY);
    stream.WriteString("TECH_WRONG_TABLE");
    stream.WriteString("TXT_KEY_PONYVILLE");
    writeRecordTail(stream, portal);
    PortalNetwork loaded;
    loadAndCheckTail(stream, loaded, 1);
    assert(loaded.getPortalAt(0).eWorld == NO_PORTALWORLD && loaded.getPortalAt(0).iRemoteCity == -1);
}

void checkCityKey() {
    CvPortalWorldInfo const duplicate = world("DUPLICATE", "TXT_KEY_CITY", "TXT_KEY_CITY");
    assert(duplicate.findRemoteCity("TXT_KEY_CITY") == 0);
    assert(duplicate.findRemoteCity("txt_key_city") == -1);
    assert(duplicate.findRemoteCity("") == -1);
    assert(std::strcmp(duplicate.getRemoteCityKey(1), "TXT_KEY_CITY") == 0);
    assert(std::strcmp(duplicate.getRemoteCityKey(-1), "") == 0);
    assert(std::strcmp(duplicate.getRemoteCityKey(2), "") == 0);
}
#endif

int main(int argc, char** argv) {
    assert(argc == 2);
    installWorlds();
    std::string const mode(argv[1]);
    if (mode == "reorder")
        return checkRoundTrip(true) ? 0 : 1;
    assert(mode == "ordinary");
    assert(checkRoundTrip(false));
    checkLegacy();
#ifdef PORTAL_KEYED_CODEC
    checkCityKey();
    checkForeignWorldKey();
    checkMissingKeys();
    // <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
    checkSavedBlankWorld();
    // </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
#endif
    return 0;
}
'''


def method(source, signature):
    start = source.index(signature)
    body = source[start:]
    end = re.search(r'^\}$|^\{\}$', body, re.MULTILINE)
    return body[:end.end()]


def read_source(name, ref):
    path = DLL + name
    if ref is None:
        return (ROOT / path).read_text(encoding='latin-1')
    return subprocess.check_output(['git', 'show', f'{ref}:{path}'], cwd=ROOT).decode('latin-1')


def build_fixture(directory, compiler, ref=None):
    candidate = ref is None
    network = read_source('PortalNetwork.cpp', ref)
    header = read_source('PortalNetwork.h', ref)
    types = read_source('CvInfo_Portal.cpp', ref)
    procedures = [method(network, signature) for signature in (
        'PortalNetwork::Portal::Portal()', 'PortalNetwork::PortalNetwork()',
        'void PortalNetwork::reset()', 'void PortalNetwork::write(', 'void PortalNetwork::read(',
    )]
    if candidate:
        procedures.append(method(network, 'void PortalNetwork::onAllGameDataRead()'))
        procedures += [method(types, signature) for signature in (
            'char const* CvPortalWorldInfo::getRemoteCityKey(',
            'int CvPortalWorldInfo::findRemoteCity(',
        )]
        on_load = method(read_source('CvGame.cpp', None), 'void CvGame::onAllGameDataRead()')
        assert on_load.index('m_bAllGameDataRead = true;') < on_load.index('m_pPortals->onAllGameDataRead();')
    assert not any('SyncRand' in procedure for procedure in procedures)
    mode = '#define PORTAL_KEYED_CODEC\n' if candidate else ''
    cpp = directory / ('candidate.cpp' if candidate else 'original.cpp')
    executable = cpp.with_suffix('')
    header_path = cpp.with_suffix('.h')
    header_path.write_text(header)
    cpp.write_text(PRELUDE + mode + f'\n#define private public\n#include "{header_path.name}"\n'
                   '#undef private\n' + '\n\n'.join(procedures) + DRIVER)
    subprocess.run([compiler, '-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic-errors',
                    '-fno-exceptions', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                    str(cpp), '-o', str(executable)], check=True)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', default=os.environ.get('CXX', 'g++'))
    parser.add_argument('--negative-control', metavar='GIT_REF')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='portal-destination-save-') as temp:
        directory = Path(temp)
        candidate = build_fixture(directory, args.compiler)
        for mode in ('ordinary', 'reorder'):
            subprocess.run([str(candidate), mode], check=True)
        print('PASS: legacy, keyed, reordered, foreign and missing destinations with the following stream data intact')
        # <XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
        print('PASS: removed and previously blank destinations refresh cached trade and attitudes on load')
        # </XANA 12-08-2026: ChatGPT exercise missing Portal Mist destinations>
        if args.negative_control:
            original = build_fixture(directory, args.compiler, args.negative_control)
            subprocess.run([str(original), 'ordinary'], check=True)
            result = subprocess.run([str(original), 'reorder'], capture_output=True, text=True)
            if result.returncode != 1 or 'Portal destinations changed after XML reorder' not in result.stderr:
                raise AssertionError('The original source did not reproduce the reordered destination')
            print('PASS: the previous codec silently changed destinations after XML reorder')


if __name__ == '__main__':
    main()
# </XANA 12-07-2026: ChatGPT verify stable Portal save destinations>
