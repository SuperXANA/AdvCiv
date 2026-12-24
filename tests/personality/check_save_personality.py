#!/usr/bin/env python3
"""Exercise the actual CvPlayer personality stream helpers with a mock EXE stream."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


PRELUDE = r'''
#include <cassert>
#include <climits>
#include <cstring>
#include <iostream>
#include <map>
#include <string>
#include <vector>

typedef unsigned int uint;
typedef char TCHAR;
typedef int PlayerTypes;
int const MAX_PLAYERS = 3;
enum LeaderHeadTypes { NO_LEADER = -1, LEADER_A, LEADER_B };
enum LeaderPersonalityTypes { NO_LEADERPERSONALITY = -1, PERSON_A, PERSON_B, PERSON_C };

struct PersonalityInfo {
    explicit PersonalityInfo(char const* key) : name(key) {}
    char const* getType() const { return name; }
    char const* name;
};
struct LeaderInfo {
    explicit LeaderInfo(LeaderPersonalityTypes value) : personality(value) {}
    LeaderPersonalityTypes getDefaultPersonality() const { return personality; }
    LeaderPersonalityTypes personality;
};
struct InitCore {
    LeaderHeadTypes getLeader(PlayerTypes slot) const {
        assert(slot >= 0 && slot < MAX_PLAYERS);
        return (slot == 0 ? LEADER_A : slot == 1 ? LEADER_B : NO_LEADER);
    }
};
struct Globals {
    int getNumLeaderPersonalityInfos() const { return static_cast<int>(personalities.size()); }
    int getNumLeaderHeadInfos() const { return static_cast<int>(leaders.size()); }
    PersonalityInfo const& getInfo(LeaderPersonalityTypes i) const {
        assert(i >= 0 && i < getNumLeaderPersonalityInfos());
        return personalities[i];
    }
    LeaderInfo const& getInfo(LeaderHeadTypes i) const {
        assert(i >= 0 && i < getNumLeaderHeadInfos());
        return leaders[i];
    }
    InitCore const& getInitCore() const { return init; }
    int getInfoTypeForString(char const* key, bool hideAssert) const {
        assert(hideAssert);
        std::map<std::string,int>::const_iterator p = types.find(key);
        return p == types.end() ? -1 : p->second;
    }
    void load(bool inserted) {
        personalities.clear();
        leaders.clear();
        types.clear();
        personalities.push_back(PersonalityInfo("PERSONALITY_A"));
        if (inserted)
            personalities.push_back(PersonalityInfo("PERSONALITY_TRIAL"));
        personalities.push_back(PersonalityInfo("PERSONALITY_B"));
        for (int i = 0; i < getNumLeaderPersonalityInfos(); ++i)
            types[personalities[i].name] = i;
        types["TRAIT_UNRELATED"] = 0; // Valid index in a different info registry.
        leaders.push_back(LeaderInfo(PERSON_A));
        leaders.push_back(LeaderInfo(static_cast<LeaderPersonalityTypes>(inserted ? 2 : 1)));
    }
    InitCore init;
    std::vector<PersonalityInfo> personalities;
    std::vector<LeaderInfo> leaders;
    std::map<std::string,int> types;
} GC;

int assertionCount = 0;
#define FAssertMsg(test, message) do { if (!(test)) ++assertionCount; } while (false)
std::string reproBytes;
#define REPRO_TEST_REPORT(count, data) reproBytes.assign((data), (count))

// Mock the two matched EXE virtuals, not the EXE's implementation of string framing.
// The trace makes it possible to detect reading the wrong type or a trailing offset.
struct FDataStreamBase {
    FDataStreamBase() : cursor(0) {}
    std::vector<unsigned char> data;
    std::string operations;
    std::size_t cursor;
    void write32(uint n) {
        for (int i = 0; i < 4; ++i)
            data.push_back(static_cast<unsigned char>((n >> (8 * i)) & 255));
    }
    uint read32() {
        assert(cursor + 4 <= data.size());
        uint n = 0;
        for (int i = 0; i < 4; ++i)
            n |= static_cast<uint>(data[cursor++]) << (8 * i);
        return n;
    }
    void Write(int n) { operations += 'i'; write32(static_cast<uint>(n)); }
    void Write(uint n) { operations += 'u'; write32(n); }
    void Read(int* p) {
        operations += 'i';
        uint n = read32();
        assert(sizeof(n) == sizeof(*p));
        std::memcpy(p, &n, sizeof(n));
    }
    void Read(uint* p) { operations += 'u'; *p = read32(); }
    uint WriteString(std::string const& value) {
        operations += 's';
        write32(static_cast<uint>(value.size()));
        data.insert(data.end(), value.begin(), value.end());
        return static_cast<uint>(value.size());
    }
    uint ReadString(std::string& value) {
        operations += 's';
        uint n = read32();
        assert(n <= data.size() - cursor);
        value.assign(data.begin() + cursor, data.begin() + cursor + n);
        cursor += n;
        return n;
    }
};

struct CvPlayer {
    CvPlayer() : m_eID(0), m_ePersonalityType(NO_LEADERPERSONALITY), m_eCurrentEra(81),
        m_eLastStateReligion(82), m_eParent(83), alive(true), everAlive(true), readVersion(0) {}
    bool isAlive() const { return alive; }
    bool isEverAlive() const { return everAlive; }
    void writeSlot(FDataStreamBase* pStream);
    void readSlot(FDataStreamBase* pStream);
    PlayerTypes m_eID;
    LeaderPersonalityTypes m_ePersonalityType;
    int m_eCurrentEra, m_eLastStateReligion, m_eParent;
    bool alive, everAlive;
    uint readVersion;
};
'''


CHECKS = r'''
void followingFields(FDataStreamBase& stream) {
    stream.Write(81);
    stream.Write(82);
    stream.Write(83);
}

void assertRead(CvPlayer& p, FDataStreamBase& stream, uint version, int slot,
        char const* operations, int expected) {
    stream.operations.clear();
    p.m_eCurrentEra = p.m_eLastStateReligion = p.m_eParent = -1;
    p.readSlot(&stream);
    assert(p.readVersion == version);
    assert(p.m_eID == slot);
    assert(p.m_ePersonalityType == expected);
    assert(p.m_eCurrentEra == 81 && p.m_eLastStateReligion == 82 && p.m_eParent == 83);
    assert(stream.operations == operations && stream.cursor == stream.data.size());
}

void oldStream(uint version, int slot, int field, bool needsPersonality,
        LeaderPersonalityTypes expected, int diagnostics) {
    FDataStreamBase stream;
    stream.Write(version);
    stream.Write(slot);
    stream.Write(field);
    followingFields(stream);
    CvPlayer p;
    p.alive = p.everAlive = needsPersonality;
    int const before = assertionCount;
    assertRead(p, stream, version, slot, "uiiiii", expected);
    assert(assertionCount - before == diagnostics);
}

void namedStream(int slot, std::string const& key, bool alive, bool everAlive,
        LeaderPersonalityTypes expected, int diagnostics) {
    FDataStreamBase stream;
    stream.Write(25u);
    stream.Write(slot);
    stream.WriteString(key);
    followingFields(stream);
    CvPlayer p;
    p.alive = alive;
    p.everAlive = everAlive;
    int const before = assertionCount;
    assertRead(p, stream, 25u, slot, "uisiii", expected);
    assert(assertionCount - before == diagnostics);
}

void testNewWrite() {
    GC.load(false);
    CvPlayer p;
    p.m_ePersonalityType = PERSON_B;
    FDataStreamBase stream;
    p.writeSlot(&stream);
    assert(stream.operations == "uisiii"); // Old writer emits the integer, not the key.
    assert(reproBytes == std::string("PERSONALITY_B\0", 14));
    GC.load(true); // B moves from 1 to 2, but the saved key remains unchanged.
    // XANA: 12-24-2026 Let personality variants override leader traits (Claude)
    // The writer is at version 26 now (applied traits); the personality key is unchanged.
    assertRead(p, stream, 26u, 0, "uisiii", PERSON_C);
    // XANA: 12-24-2026 Let personality variants override leader traits (Claude)
    assert(std::strcmp(GC.getInfo(p.m_ePersonalityType).getType(), "PERSONALITY_B") == 0);

    p.alive = p.everAlive = false;
    p.m_ePersonalityType = NO_LEADERPERSONALITY;
    FDataStreamBase emptyStream;
    p.writeSlot(&emptyStream);
    assert(reproBytes == std::string(1, '\0'));
    assertRead(p, emptyStream, 26u, 0, "uisiii", NO_LEADERPERSONALITY);
}

int main(int argc, char const* const* argv) {
    assert(argc == 2);
    std::string const which(argv[1]);
    GC.load(false);
    if (which == "write") {
        testNewWrite();
    }
    else if (which == "legacy") {
        oldStream(23, 0, LEADER_B, true, PERSON_B, 0); // Assigned leader differs from visible.
        oldStream(17, 0, LEADER_B, true, PERSON_B, 0); // Every earlier version uses same slot rule.
        oldStream(23, 2, NO_LEADER, false, NO_LEADERPERSONALITY, 0);
        oldStream(24, 0, PERSON_B, true, PERSON_B, 0);
        oldStream(24, 2, NO_LEADERPERSONALITY, false, NO_LEADERPERSONALITY, 0);
        GC.load(true);
        oldStream(24, 0, PERSON_B, true, PERSON_B, 0); // Never guess the old XML order.
        assert(std::strcmp(GC.getInfo(PERSON_B).getType(), "PERSONALITY_TRIAL") == 0);
    }
    else if (which == "bad-legacy") {
        oldStream(24, 1, INT_MAX, true, PERSON_B, 1);
        oldStream(24, 1, -2, true, PERSON_B, 1);
        oldStream(24, 1, NO_LEADERPERSONALITY, true, PERSON_B, 1);
    }
    else if (which == "keys") {
        namedStream(0, "PERSONALITY_B", true, true, PERSON_B, 0); // Not visible leader's default.
        namedStream(1, "TRAIT_UNRELATED", true, true, PERSON_B, 1);
        namedStream(1, "PERSONALITY_REMOVED", true, true, PERSON_B, 1);
        namedStream(1, "PERSONALITY_REMOVED", false, true, PERSON_B, 1); // Resurrectable player.
        namedStream(1, "", true, true, PERSON_B, 1);
        namedStream(1, "", false, false, NO_LEADERPERSONALITY, 0);
    }
    else if (which == "missing") {
        namedStream(2, "PERSONALITY_REMOVED", true, true, PERSON_A, 1);
        namedStream(2, "PERSONALITY_REMOVED", false, false, NO_LEADERPERSONALITY, 1);
        GC.personalities.clear(); // Invalid XML even at ordinary game initialization.
        namedStream(2, "PERSONALITY_REMOVED", true, true, NO_LEADERPERSONALITY, 2);
    }
    else assert(false);
    std::cout << "personality save " << which << ": passed\n";
}
'''


def extract(source):
    anchor = "\n// read object from a stream. used during load\nvoid CvPlayer::read("
    body = source.split(anchor, 1)[1]
    helpers = re.search(r"\nnamespace\n\{\n\t// This is a CvPlayer stream version.*?\n\}\n",
                        source[:source.index(anchor)], re.S)
    old_read = body.split("\n\tpStream->Read((int*)&m_eID);", 1)[1]
    read = "\tpStream->Read((int*)&m_eID);" + old_read.split("\n\tupdateTeamType();", 1)[0]
    write_body = body.split("\nvoid CvPlayer::write(FDataStreamBase* pStream)", 1)[1]
    version = re.search(r"^\tuiFlag\s*=\s*[^;]+;", write_body, re.M)
    assert version is not None
    old_write = write_body.split("\n\tpStream->Write(m_eID);", 1)[1]
    write = "\tpStream->Write(m_eID);" + old_write.split("\n\t//m_eTeamType not saved", 1)[0]
    return ((helpers.group(0) if helpers else "") +
            "\nvoid CvPlayer::readSlot(FDataStreamBase* pStream) {\n"
            "\tuint uiFlag = 0;\n\tpStream->Read(&uiFlag);\n\treadVersion = uiFlag;\n" + read + "\n}\n"
            "void CvPlayer::writeSlot(FDataStreamBase* pStream) {\n\tuint uiFlag;\n" +
            version.group(0) + "\n\tpStream->Write(uiFlag);\n" + write + "\n}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[2] / "CvGameCoreDLL/CvPlayer.cpp")
    cases = ("write", "legacy", "bad-legacy", "keys", "missing")
    parser.add_argument("--case", choices=("all",) + cases, default="all")
    parser.add_argument("--cxx", default="g++")
    parser.add_argument("--sanitize", default="address,undefined")
    args = parser.parse_args()
    flags = (["-fsanitize=" + args.sanitize, "-fno-sanitize-recover=all"]
             if args.sanitize else [])
    environment = os.environ.copy()
    environment.setdefault("ASAN_OPTIONS", "detect_leaks=0")
    with tempfile.TemporaryDirectory(prefix="advciv-personality-save-") as scratch:
        source = Path(scratch) / "personality-save.cpp"
        binary = Path(scratch) / "personality-save"
        source.write_text(PRELUDE + extract(args.source.read_text()) + CHECKS)
        subprocess.run([args.cxx, "-std=c++03", "-Wall", "-Wextra", "-Werror",
                        "-pedantic-errors", "-fno-exceptions", "-no-pie"] + flags +
                       [str(source), "-o", str(binary)], check=True)
        for case in cases if args.case == "all" else (args.case,):
            subprocess.run([str(binary), case], check=True, cwd=scratch, env=environment)


if __name__ == "__main__":
    main()
