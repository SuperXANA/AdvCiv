#include <cassert>
#include <cstddef>
#include <cstdio>
#include <vector>

typedef unsigned int uint;
enum ReligionTypes { RELIGION_A, RELIGION_B, ReligionCount };
enum CorporationTypes { CORP_A, CORP_B, CorporationCount };
enum { ALIVE, ENTRY_COUNT = 2, SENTINEL = 91, NEXT_SENTINEL = 67 };

#define FOR_EACH_ENUM(T) for (T##Types eLoop##T = static_cast<T##Types>(0); \
        eLoop##T < T##Count; eLoop##T = static_cast<T##Types>(eLoop##T + 1))

struct FDataStreamBase
{
    std::vector<unsigned char> bytes;
    std::size_t pos;
    FDataStreamBase() : pos(0) {}
    template<class T> void Write(T val)
    {
        uint n = static_cast<uint>(val);
        for (std::size_t k = 0; k < sizeof(T); ++k)
        {
            bytes.push_back(static_cast<unsigned char>(n & 255));
            n >>= 8;
        }
    }
    template<class T> void Read(T* out)
    {
        assert(pos + sizeof(T) <= bytes.size());
        uint n = 0;
        for (std::size_t k = 0; k < sizeof(T); ++k)
            n |= static_cast<uint>(bytes[pos++]) << (8 * k);
        *out = static_cast<T>(n);
    }
};

template<class Key, class Value, class Compact> struct ArrayEnumMap
{
    Compact values[ENTRY_COUNT];
    ArrayEnumMap()
    {
        for (int i = 0; i < ENTRY_COUNT; ++i)
            values[i] = 0;
    }
    void read(FDataStreamBase* pStream)
    {
        for (int i = 0; i < ENTRY_COUNT; ++i)
            pStream->Read(&values[i]);
    }
    void write(FDataStreamBase* pStream)
    {
        for (int i = 0; i < ENTRY_COUNT; ++i)
            pStream->Write(values[i]);
    }
    void set(Key key, Value value) { values[key] = static_cast<Compact>(value); }
    Value get(Key key) const { return values[key]; }
};

struct Marker
{
    int value;
    explicit Marker(int i = 0) : value(i) {}
    void read(FDataStreamBase* pStream) { pStream->Read(&value); }
    void write(FDataStreamBase* pStream) { pStream->Write(value); }
};

struct City
{
    bool religion[ReligionCount];
    bool corporation[CorporationCount];
    bool isHasReligion(ReligionTypes i) const { return religion[i]; }
    bool isHasCorporation(CorporationTypes i) const { return corporation[i]; }
};

struct CvPlayer
{
    @PLAYER_MEMBERS@
    Marker m_aiUpkeepCount;
    Marker m_aiSpecialistValidCount;
    bool alive;
    int adjustments;
    std::vector<City> cities;

    CvPlayer() : m_aiUpkeepCount(SENTINEL), m_aiSpecialistValidCount(NEXT_SENTINEL),
            alive(false), adjustments(0) {}
    void fixtureRead(FDataStreamBase* pStream, uint uiFlag)
    {
        (void)uiFlag;
        @PLAYER_READER@
    }
    void fixtureWrite(FDataStreamBase* pStream)
    {
        @PLAYER_WRITER@
    }
    int getHasReligionCount(ReligionTypes i) const { return m_aiHasReligionCount.get(i); }
    int getHasCorporationCount(CorporationTypes i) const { return m_aiHasCorporationCount.get(i); }
    void changeHasReligionCount(ReligionTypes i, int by)
    {
        m_aiHasReligionCount.set(i, getHasReligionCount(i) + by);
        ++adjustments;
    }
    void changeHasCorporationCount(CorporationTypes i, int by)
    {
        m_aiHasCorporationCount.set(i, getHasCorporationCount(i) + by);
        ++adjustments;
    }
};

std::vector<CvPlayer> players;
template <int Filter> class PlayerIter
{
public:
    PlayerIter() : i(0) { skip(); }
    bool hasNext() const { return i < players.size(); }
    void operator++() { ++i; skip(); }
    CvPlayer* operator->() const { return &players[i]; }
    CvPlayer& operator*() const { return players[i]; }
private:
    std::size_t i;
    void skip() { while (hasNext() && !players[i].alive) ++i; }
};

#define FOR_EACH_CITY(name, player) for (std::size_t j = 0; j < (player).cities.size(); ++j) \
        if (City const* name = &(player).cities[j])

struct CvGame
{
    uint m_uiSaveFlag;
    explicit CvGame(uint flag) : m_uiSaveFlag(flag) {}
    void fixtureWrite(FDataStreamBase* pStream)
    {
        @GAME_WRITER@
    }
    void fixturePostLoad()
    {
        @GAME_MIGRATION@
    }
};

static void checkPlayerWrite()
{
    CvPlayer player;
    player.m_aiHasReligionCount.set(RELIGION_A, 130);
    player.m_aiHasReligionCount.set(RELIGION_B, 11);
    player.m_aiHasCorporationCount.set(CORP_A, 144);
    player.m_aiHasCorporationCount.set(CORP_B, 3);
    FDataStreamBase stream;
    player.fixtureWrite(&stream);
    uint flag = 0;
    stream.Read(&flag);
    if (@TEST_ORIGINAL@)
    {
        assert(flag == 22 && stream.bytes.size() == 16);
        assert(player.getHasReligionCount(RELIGION_A) == -126);
        assert(player.getHasCorporationCount(CORP_A) == -112);
        return;
    }
    assert(flag == 23 && stream.bytes.size() == 20);
    short values[4];
    for (int i = 0; i < 4; ++i)
        stream.Read(&values[i]);
    assert(values[0] == 130 && values[1] == 11 && values[2] == 144 && values[3] == 3);
    int sentinel, next;
    stream.Read(&sentinel);
    stream.Read(&next);
    assert(sentinel == SENTINEL && next == NEXT_SENTINEL);
}

template<class Codec> static void checkPlayerRead(uint flag, int n, bool expectAlignment)
{
    FDataStreamBase stream;
    stream.Write(static_cast<Codec>(n));
    stream.Write(static_cast<Codec>(n + 2));
    stream.Write(static_cast<Codec>(n + 4));
    stream.Write(static_cast<Codec>(n + 6));
    stream.Write(static_cast<int>(SENTINEL));
    stream.Write(static_cast<int>(NEXT_SENTINEL));
    CvPlayer player;
    player.fixtureRead(&stream, flag);
    assert((stream.pos == stream.bytes.size()) == expectAlignment);
    if (expectAlignment)
    {
        assert(player.getHasReligionCount(RELIGION_A) == n);
        assert(player.getHasReligionCount(RELIGION_B) == n + 2);
        assert(player.getHasCorporationCount(CORP_A) == n + 4);
        assert(player.getHasCorporationCount(CORP_B) == n + 6);
        assert(player.m_aiUpkeepCount.value == SENTINEL);
        assert(player.m_aiSpecialistValidCount.value == NEXT_SENTINEL);
    }
    else
        assert(player.m_aiUpkeepCount.value != SENTINEL || player.m_aiSpecialistValidCount.value != NEXT_SENTINEL);
}

static void checkGame(uint flag)
{
    players.assign(3, CvPlayer());
    players[0].alive = true;
    players[0].m_aiHasReligionCount.set(RELIGION_A, -126);
    players[0].m_aiHasReligionCount.set(RELIGION_B, 2);
    players[0].m_aiHasCorporationCount.set(CORP_A, 0);
    players[0].m_aiHasCorporationCount.set(CORP_B, -125);
    for (int i = 0; i < 132; ++i)
    {
        City city = {{i < 130, i >= 130}, {false, i < 131}};
        players[0].cities.push_back(city);
    }
    players[1].alive = true;
    players[1].m_aiHasReligionCount.set(RELIGION_A, -1);
    players[1].m_aiHasCorporationCount.set(CORP_B, 1);
    City city = {{false, false}, {false, true}};
    players[1].cities.push_back(city);
    players[2].m_aiHasReligionCount.set(RELIGION_A, -9);
    players[2].m_aiHasCorporationCount.set(CORP_B, -7);
    CvGame game(flag);
    FDataStreamBase stream;
    game.fixtureWrite(&stream);
    uint version = 0;
    stream.Read(&version);
    assert(version == 28u);
    game.fixturePostLoad();
    if (flag < 28)
    {
        assert(players[0].getHasReligionCount(RELIGION_A) == (@TEST_ORIGINAL@ ? -126 : 130));
        assert(players[0].getHasCorporationCount(CORP_B) == (@TEST_ORIGINAL@ ? -125 : 131));
        assert(players[1].getHasReligionCount(RELIGION_A) == 0);
        game.fixturePostLoad();
        assert(players[0].adjustments == (@TEST_ORIGINAL@ ? 4 : 2) && players[1].adjustments == 1);
    }
    else
    {
        assert(players[0].getHasReligionCount(RELIGION_A) == -126);
        assert(players[0].getHasCorporationCount(CORP_B) == -125);
        assert(players[1].getHasReligionCount(RELIGION_A) == -1);
        assert(players[0].adjustments == 0 && players[1].adjustments == 0);
    }
    assert(players[0].getHasReligionCount(RELIGION_B) == 2);
    assert(players[0].getHasCorporationCount(CORP_A) == 0);
    assert(players[1].getHasCorporationCount(CORP_B) == 1);
    assert(players[2].getHasReligionCount(RELIGION_A) == -9);
    assert(players[2].getHasCorporationCount(CORP_B) == -7);
    assert(players[2].adjustments == 0);
}

int main()
{
    assert(sizeof(uint) == 4 && sizeof(short) == 2);
    checkPlayerWrite();
    for (int num = -128; num <= 121; ++num)
    {
        checkPlayerRead<char>(22, num, true);
        checkPlayerRead<short>(23, num + 256, !@TEST_ORIGINAL@);
    }
    for (uint flag = 26; flag <= 29; ++flag)
        checkGame(flag);
    std::puts(@TEST_ORIGINAL@ ?
        "Original control: v23 byte misalignment and char wrap, including failed pre-v28 repair into narrow storage, reproduced." :
        "500 v22/v23 aligned reads, 1 v23 writer, and 4 game count repair cases passed.");
}
