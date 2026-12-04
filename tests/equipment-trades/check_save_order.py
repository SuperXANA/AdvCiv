#!/usr/bin/env python3
"""Exercise the real CvPlayer read/write fragments with a tagged stand-in stream."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def between(text, start, end):
    index = text.index(start)
    return text[index:text.index(end, index + len(start))]


root = Path(__file__).resolve().parents[2]
source = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "CvGameCoreDLL/CvPlayer.cpp"
player = source.read_text(encoding="latin-1")
reader = between(player.split("void CvPlayer::read(FDataStreamBase* pStream)", 1)[1],
                 "\t// <advc.091>\n\tif (uiFlag >= 12)", "\t// <advc> Future-proofing")
writer = between(player.split("void CvPlayer::write(FDataStreamBase* pStream)", 1)[1],
                 "\tm_abEverSeenDemographics.write(pStream)", "\tm_groupCycle.Write(pStream)")
fixture = r'''
#include <cstdlib>
#include <iostream>
#include <vector>

enum Tag { DEMOGRAPHICS, ARMORY, EQUIPPED, LOYAL_MEMBER, CIVICS, SPECIALIST, IMPROVEMENT, NEXT_FIELD };
enum ReadMode { UNREAD, COMPACT, LEGACY, CONVERTED };
enum PlayerFilter { CIV_ALIVE };
enum VoteSourceTypes { VOTE_SOURCE };

void require(bool condition, unsigned int flag, bool barbarian, const char* why)
{
    if (!condition)
    {
        std::cerr << "save flag " << flag << ", barbarian " << barbarian << ": " << why << '\n';
        std::exit(1);
    }
}

struct Entry
{
    Tag tag;
    int value;
    Entry(Tag t, int v) : tag(t), value(v) {}
};

struct Stream
{
    std::vector<Entry> values;
    unsigned int position;
    Stream() : position(0) {}
    void put(Tag tag, int value) { values.push_back(Entry(tag, value)); }
    int get(Tag tag)
    {
        if (position >= values.size() || values[position].tag != tag)
        {
            std::cerr << "unexpected stream field when reading tag " << tag << '\n';
            std::exit(1);
        }
        return values[position++].value;
    }
};

struct Map
{
    Tag tag;
    int value;
    unsigned int recomputations;
    ReadMode mode;
    explicit Map(Tag t) : tag(t), value(0), recomputations(0), mode(UNREAD) {}
    void read(Stream* stream) { value = stream->get(tag); mode = COMPACT; }
    template<typename T> void readArray(Stream* stream) { value = stream->get(tag); mode = LEGACY; }
    void write(Stream* stream) const { stream->put(tag, value); }
    void set(int, bool visible) { value = visible; ++recomputations; }
};

template<typename Domain, typename T, typename Storage, bool Sparse> struct LegacyArrayEnumMap
{
    static void convert(Map& map, Stream* stream) { map.read(stream); map.mode = CONVERTED; }
};

struct Player;
extern Player* alive;
template<PlayerFilter Filter> struct PlayerIter
{
    int index;
    PlayerIter() : index(0) {}
    bool hasNext() const { return index < 2; }
    void operator++() { ++index; }
    Player* operator->() const;
};

struct Player
{
    int id;
    bool barbarian;
    Map m_abEverSeenDemographics, m_aiEquipmentCount, m_aiEquipmentInUseCount;
    Map m_abLoyalMember, m_aeCivics, m_aeeiSpecialistExtraYield, m_aeeiImprovementYieldChange;
    Player() : id(0), barbarian(false),
        m_abEverSeenDemographics(DEMOGRAPHICS), m_aiEquipmentCount(ARMORY),
        m_aiEquipmentInUseCount(EQUIPPED), m_abLoyalMember(LOYAL_MEMBER),
        m_aeCivics(CIVICS), m_aeeiSpecialistExtraYield(SPECIALIST),
        m_aeeiImprovementYieldChange(IMPROVEMENT) {}
    int getID() const { return id; }
    bool isBarbarian() const { return barbarian; }
    bool canSeeDemographics(int) const { return false; }
    void read(unsigned int uiFlag, Stream* pStream)
    {
@READER@
    }
    void write(Stream* pStream) const
    {
@WRITER@
    }
};

Player* alive = NULL;
template<PlayerFilter Filter> Player* PlayerIter<Filter>::operator->() const { return alive + index; }

void check(unsigned int flag, bool barbarian)
{
    Player players[2];
    alive = players;
    players[1].id = 1;
    players[0].m_abEverSeenDemographics.value = 1;
    players[1].m_abEverSeenDemographics.value = 1;
    Player reader;
    reader.barbarian = barbarian;
    Stream stream;
    if (flag == 24)
    {
        Player writer;
        writer.m_abEverSeenDemographics.value = 1;
        writer.m_aiEquipmentCount.value = 17;
        writer.m_aiEquipmentInUseCount.value = 9;
        writer.m_abLoyalMember.value = 4;
        writer.m_aeCivics.value = 5;
        writer.m_aeeiSpecialistExtraYield.value = 6;
        writer.m_aeeiImprovementYieldChange.value = 7;
        writer.write(&stream);
    }
    else
    {
        if (flag >= 12)
            stream.put(DEMOGRAPHICS, 1);
        stream.put(LOYAL_MEMBER, 4);
        stream.put(CIVICS, 5);
        stream.put(SPECIALIST, 6);
        stream.put(IMPROVEMENT, 7);
    }
    stream.put(NEXT_FIELD, 23);
    reader.read(flag, &stream);
    const unsigned int expectedRecomputations = flag < 12 && barbarian ? 2 : 0;
    for (int i = 0; i < 2; ++i)
    {
        require(players[i].m_abEverSeenDemographics.recomputations == expectedRecomputations,
                flag, barbarian, "saved visibility was overwritten by legacy reconstruction");
        require(players[i].m_abEverSeenDemographics.value == (expectedRecomputations == 0 ? 1 : 0),
                flag, barbarian, "wrong historical visibility value");
    }
    require(reader.m_abEverSeenDemographics.value == (flag >= 12 ? 1 : 0),
            flag, barbarian, "wrong restored demographics field");
    require(reader.m_abEverSeenDemographics.mode == (flag >= 16 ? COMPACT : flag >= 12 ? LEGACY : UNREAD),
            flag, barbarian, "wrong demographics reader or version gate");
    require(reader.m_aiEquipmentCount.value == (flag == 24 ? 17 : 0) &&
            reader.m_aiEquipmentInUseCount.value == (flag == 24 ? 9 : 0),
            flag, barbarian, "wrong armory reader or version gate");
    require(reader.m_abLoyalMember.value == 4 &&
            reader.m_aeCivics.value == 5 && reader.m_aeeiSpecialistExtraYield.value == 6 &&
            reader.m_aeeiImprovementYieldChange.value == 7,
            flag, barbarian, "neighboring fields were disturbed");
    require(reader.m_abLoyalMember.mode == (flag >= 21 ? COMPACT : flag >= 16 ? CONVERTED : LEGACY),
            flag, barbarian, "wrong loyal member reader");
    require(stream.get(NEXT_FIELD) == 23 && stream.position == stream.values.size(),
            flag, barbarian, "stream cursor did not reach the next field");
}

int main()
{
    for (unsigned int flag = 11; flag <= 24; ++flag)
    {
        check(flag, false);
        check(flag, true);
    }
    std::cout << "PASS: 28 cases for save flags 11 through 24 (barbarian and ordinary player)\n";
}
'''

with tempfile.TemporaryDirectory(prefix="equipment-save-check-") as temp:
    src = Path(temp) / "equipment_save.cpp"
    exe = Path(temp) / "equipment_save"
    src.write_text(fixture.replace("@READER@", reader).replace("@WRITER@", writer), encoding="utf-8")
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++03", "-fno-exceptions", "-Wall", "-Wextra",
                    "-Werror", "-pedantic", "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    str(src), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
