// check.py inserts the production method declarations and definitions.
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdlib>
#include <cwchar>
#include <iostream>
#include <sstream>
#include <stdint.h>
#include <string>

#define __int64 int64_t
#define MAX_INT INT_MAX
#define MIN_INT INT_MIN
#define MAX_CIV_PLAYERS 2
#define PROFILE_FUNC()
#define FAssert(condition) assert(condition)
#define FAssertBounds(low, high, value) assert((low) <= (value) && (value) < (high))
#define FAssertMsg(condition, message) assert((condition) && (message))

typedef wchar_t wchar;
typedef int PlayerTypes;

enum AttitudeTypes {
    ATTITUDE_FURIOUS, ATTITUDE_ANNOYED, ATTITUDE_CAUTIOUS, ATTITUDE_PLEASED, ATTITUDE_FRIENDLY
};

enum MemoryTypes {
    MEMORY_DENIED_STOP_TRADING, MEMORY_DENIED_JOIN_WAR, MEMORY_ACCEPTED_CIVIC,
    MEMORY_DENIED_CIVIC, MEMORY_ACCEPTED_RELIGION, MEMORY_DENIED_RELIGION,
    MEMORY_REJECTED_DEMAND, MEMORY_ACCEPT_DEMAND, MEMORY_REFUSED_HELP, MEMORY_GIVE_HELP,
    MEMORY_SPY_CAUGHT, MEMORY_ACCEPTED_STOP_TRADING, MEMORY_NUKED_FRIEND,
    MEMORY_DECLARED_WAR_ON_FRIEND
};

// A fixed list is present for compilation. The fixture supplies no memory penalties.
#define FOR_EACH_ENUM(name) \
    for (MemoryTypes eLoopMemory = MEMORY_DENIED_STOP_TRADING; \
        eLoopMemory == MEMORY_DENIED_STOP_TRADING; eLoopMemory = MEMORY_DENIED_JOIN_WAR)
#define ARRAYSIZE(a) (sizeof(a) / sizeof(*a))

int range(int value, int low, int high) { return std::min(high, std::max(low, value)); }

std::wstring decimal(__int64 value, bool plus = false)
{
    std::wostringstream stream;
    if (plus)
        stream << std::showpos;
    stream << value;
    return stream.str();
}

#define SETCOLR L"<%s>"
#define ENDCOLR L"</>"

class CvWString : public std::wstring
{
public:
    CvWString() {}
    CvWString(const std::wstring& value) : std::wstring(value) {}
    const wchar_t* GetCString() const { return c_str(); }

    static CvWString format(const wchar_t* format, __int64 value)
    {
        const bool plus = std::wcscmp(format, L"%+I64d") == 0;
        assert(plus || std::wcscmp(format, L"%I64d") == 0);
        return decimal(value, plus);
    }

    void Format(const wchar_t*, const wchar_t* color, const wchar_t* text)
    {
        assign(std::wstring(L"<") + color + L">" + text + L"</" + color + L">");
    }

    void Format(const wchar_t* pattern, const wchar_t* color, __int64 value)
    {
        assert(std::wcscmp(pattern, SETCOLR L"%+I64d" ENDCOLR) == 0);
        Format(pattern, color, decimal(value, true).c_str());
    }
};

typedef CvWString CvWStringBuffer;
#define TEXT_COLOR(label) (std::string(label) == "COLOR_POSITIVE_TEXT" ? L"positive" : L"negative")
#define NEWLINE L"\n"

const char* const LARGE_TEAM_KEY = "TXT_KEY_MISC_ATTITUDE_TEAM_SIZE";
const char* const NEUTRAL_TEAM_KEY = "TXT_KEY_MISC_ATTITUDE_TEAM_SIZE_PERSONALITY";
const char* const WAR_KEY = "TXT_KEY_MISC_ATTITUDE_WAR";
const char* const WIDE_HEADER = "TXT_KEY_WIDE_ATTITUDE_TOWARDS";

class DLL
{
    static CvWString line(const char* key, const wchar_t* value)
    {
        const std::string id(key);
        return std::wstring(value) + L": \"" + std::wstring(id.begin(), id.end()) + L"\"";
    }

public:
    CvWString getText(const char* key, int value)
    {
        assert(std::string(key).find("_WIDE") == std::string::npos);
        return line(key, decimal(value, true).c_str());
    }

    CvWString getText(const char* key, const wchar_t* value)
    {
        assert(std::string(key).find("_WIDE") != std::string::npos);
        return line(key, value);
    }

    CvWString getText(const char* key, const wchar_t*, int value, const wchar_t*)
    {
        assert(std::string(key) != WIDE_HEADER);
        return L"total " + decimal(value);
    }

    CvWString getText(const char* key, const wchar_t*, const wchar_t* value, const wchar_t*)
    {
        assert(std::string(key) == WIDE_HEADER);
        return std::wstring(L"total ") + value;
    }

    CvWString getText(const char*, int value, const wchar_t*) { return decimal(value, true); }
    CvWString getText(const char*, const wchar_t*, const wchar_t*) { return std::wstring(L"total 0"); }
    bool isDiplomacy() const { return false; }
    PlayerTypes getDiplomacyPlayer() const { return 0; }
    void updateDiplomacyAttitude(bool) {}

private:
    // Catch accidental passing of a wide number to the EXE's variadic numeric slots.
    CvWString getText(const char*, __int64);
    CvWString getText(const char*, const wchar_t*, __int64, const wchar_t*);
};

DLL dll;
DLL* const gDLL = &dll;

struct Team
{
    int members;
    bool war;
    int getNumMembers() const { return members; }
    bool isAtWar(int) const { return war; }
    bool isMajorCiv() const { return true; }
    bool isHasMet(int) const { return true; }
    bool AI_shareWar(int) const { return false; }
    int AI_getAtWarCounter(int) const { return 0; }
    void AI_updateWorstEnemy() { assert(false); }
    struct WarSuccess {
        WarSuccess operator/(int) const { return WarSuccess(); }
        WarSuccess operator+(int) const { return WarSuccess(); }
        int round() const { return 0; }
    };
    WarSuccess AI_getWarSuccess(int) const { return WarSuccess(); }
};

Team teams[2];
Team::WarSuccess operator+(int, Team::WarSuccess) { return Team::WarSuccess(); }
#define GET_TEAM(id) teams[id]
#define TEAMID(id) (id)

const int GAMEOPTION_RANDOM_PERSONALITIES = 0;

struct CvGame
{
    bool random;
    bool debug;
    bool isFinalInitialized() const { return true; }
    bool isOption(int) const { return random; }
    bool isDebugMode() const { return debug; }
    bool isNetworkMultiPlayer() const { return false; }
    int getPlayerRank(PlayerTypes) const { return 0; }
};

struct CvGlobals
{
    enum Define { RELATIONS_THRESH_FRIENDLY, RELATIONS_THRESH_PLEASED,
        RELATIONS_THRESH_FURIOUS, RELATIONS_THRESH_ANNOYED, AT_WAR_ATTITUDE_CHANGE };
    CvGame game;
    bool show;
    int modifier;
    int warPenalty;
    mutable int lookups;

    const CvGame& getGame() const { return game; }
    bool getDefineBOOL(const char*) const { return show; }
    int getDefineINT(Define id) const
    {
        const int thresholds[] = {10, 3, -10, -3};
        return id == AT_WAR_ATTITUDE_CHANGE ? warPenalty : thresholds[id];
    }
    const CvGlobals& getInfo(PlayerTypes) { return *this; }
    const CvGlobals& getInfo(AttitudeTypes) { return *this; }
    const CvGlobals& getInfo(MemoryTypes) { return *this; }
    int getTeamSizeAttitudeChange() const { ++lookups; return modifier; }
    int getAtWarAttitudeDivisor() const { return 0; }
    int getAtWarAttitudeChangeLimit() const { return 0; }
    const wchar_t* getTextKeyWide() const { return L"attitude"; }
    const wchar_t* getDescription() const { return L"memory"; }
} GC;

struct CvPlayerAI
{
    PlayerTypes id;
    int first;
    int extra;
    int borders;
    int m_aiAttitude[2];
    bool isAlive() const { return true; }
    bool isHuman() const { return false; }
    int getID() const { return id; }
    int getTeam() const { return id; }
    PlayerTypes getPersonalityType() const { return id; }
    const wchar_t* getNameKey() const { return L"other"; }
    int AI_getAttitudeVal(PlayerTypes other, bool) const { return m_aiAttitude[other]; }
    AttitudeTypes AI_getAttitude(PlayerTypes other) const
    {
        return AI_getAttitudeFromValue(m_aiAttitude[other]);
    }
    int AI_getFirstImpressionAttitude(PlayerTypes) const { return first; }
    int AI_getAttitudeExtra(PlayerTypes) const { return extra; }
    int AI_getCloseBordersAttitude(PlayerTypes) const { return borders; }
    int AI_getRankDifferenceAttitude(PlayerTypes) const { return 0; }
    int AI_getPeaceAttitude(PlayerTypes) const { return 0; }
    int AI_getSameReligionAttitude(PlayerTypes) const { return 0; }
    int AI_getDifferentReligionAttitude(PlayerTypes) const { return 0; }
    int AI_getBonusTradeAttitude(PlayerTypes) const { return 0; }
    int AI_getOpenBordersAttitude(PlayerTypes) const { return 0; }
    int AI_getDefensivePactAttitude(PlayerTypes) const { return 0; }
    int AI_getRivalDefensivePactAttitude(PlayerTypes) const { return 0; }
    int AI_getRivalVassalAttitude(PlayerTypes) const { return 0; }
    int AI_getExpansionistAttitude(PlayerTypes) const { return 0; }
    int AI_getShareWarAttitude(PlayerTypes) const { return 0; }
    int AI_getFavoriteCivicAttitude(PlayerTypes) const { return 0; }
    int AI_getTradeAttitude(PlayerTypes) const { return 0; }
    int AI_getRivalTradeAttitude(PlayerTypes) const { return 0; }
    int AI_getMemoryAttitude(PlayerTypes, MemoryTypes) const { return 0; }
    int AI_getMemoryCount(PlayerTypes, MemoryTypes) const { return 0; }
    int warSuccessAttitudeDivisor() const { return 1; }

    PLAYER_DECLARATIONS
};

CvPlayerAI players[2];
#define GET_PLAYER(id) players[id]
PLAYER_DEFINITIONS

struct CvGameTextMgr
{
    TEXT_DECLARATIONS
};

TEXT_DEFINITIONS

std::wstring widen(const std::string& text) { return std::wstring(text.begin(), text.end()); }

// XANA: 12-07-2026 Cover a positive war modifier after the team-size penalty (ChatGPT)
void check(int own, int other, int modifier, int options, int first, int extra, int borders,
    int warModifier = -3)
{
    teams[0].members = own;
    teams[1].members = other;
    teams[0].war = (options & 8) != 0;
    GC.show = (options & 1) != 0;
    GC.game.random = (options & 2) != 0;
    GC.game.debug = (options & 4) != 0;
    GC.modifier = modifier;
    GC.warPenalty = warModifier;
    CvPlayerAI& player = players[0];
    player.first = first;
    player.extra = extra;
    player.borders = borders;
    const PlayerTypes target = 1;
    const int sizeDifference = other - own;
    const __int64 term = std::min<__int64>(0, static_cast<__int64>(modifier) - sizeDifference);
    assert(player.AI_getTeamSizeAttitude(target) == term);
    const __int64 subtotal = term + first + extra + borders;
    const __int64 war = teams[0].war ? std::min<__int64>(warModifier, -subtotal) : 0;
    assert(player.AI_getWarAttitude(target) == (teams[0].war ? warModifier : 0));
    assert(player.AI_getWarAttitude(target, subtotal) == war);
    player.AI_updateAttitude(target, false);
    assert(player.AI_getAttitudeVal(target, false) == std::max<__int64>(-100, std::min<__int64>(100, subtotal + war)));

    GC.lookups = 0;
    CvWStringBuffer text;
    CvGameTextMgr().getAttitudeString(text, 0, target);
    const bool shown = GC.show || GC.game.debug;
    const bool fullyShown = shown && (!GC.game.random || GC.game.debug);
    const __int64 displayedTerm = shown ? std::min<__int64>(0,
        static_cast<__int64>(fullyShown ? modifier : 0) - sizeDifference) : 0;
    const __int64 displayedSubtotal = displayedTerm + (fullyShown ? first : 0) + static_cast<__int64>(extra) + borders;
    const __int64 displayedWar = teams[0].war ? std::min<__int64>(warModifier, -displayedSubtotal) : 0;

    assert(GC.lookups == (fullyShown ? 2 : 0));
    const __int64 displayedTotal = displayedSubtotal + displayedWar;
    std::wstring expectedHeader = L"\ntotal " + decimal(displayedTotal);
    if (displayedTotal < INT_MIN)
        expectedHeader = L"\ntotal <negative>" + decimal(displayedTotal) + L"</negative>";
    else if (displayedTotal > INT_MAX)
        expectedHeader = L"\ntotal <positive>" + decimal(displayedTotal, true) + L"</positive>";
    assert(text.find(expectedHeader + L"\n") == 0 || text == expectedHeader);
    const char* const teamKeys[] = {LARGE_TEAM_KEY, NEUTRAL_TEAM_KEY};
    for (size_t index = 0; index < ARRAYSIZE(teamKeys); ++index) {
        const char* key = teamKeys[index];
        const bool selected = displayedTerm != 0 && key == (sizeDifference > 0 ? LARGE_TEAM_KEY : NEUTRAL_TEAM_KEY);
        std::string expected = key;
        if (displayedTerm < INT_MIN)
            expected += "_WIDE";
        if (selected)
            assert(text.find(decimal(displayedTerm, true) + L": \"" + widen(expected) + L"\"") != std::wstring::npos);
        else
            assert(text.find(L"\"" + widen(expected) + L"\"") == std::wstring::npos);
    }
    if (displayedWar != 0) {
        std::string expected = WAR_KEY;
        if (displayedWar < INT_MIN)
            expected += "_WIDE";
        const std::wstring row = decimal(displayedWar, true) + L": \"" + widen(expected) + L"\"";
        const size_t position = text.find(row);
        assert(position != std::wstring::npos);
        assert(text.find(row, position + row.size()) == std::wstring::npos);
        if (displayedWar > 0 && displayedTerm < 0) {
            const char* key = sizeDifference > 0 ? LARGE_TEAM_KEY : NEUTRAL_TEAM_KEY;
            assert(position < text.find(widen(key)));
        }
    }
}
// XANA: 12-07-2026 Cover a positive war modifier after the team-size penalty (ChatGPT)

int main()
{
    players[0].id = 0;
    players[1].id = 1;
    int cases = 0;
    for (int own = 1; own <= 18; ++own)
        for (int other = 1; other <= 18; ++other)
            for (int modifier = -3; modifier <= 3; ++modifier)
                for (int options = 0; options < 8; ++options) {
                    check(own, other, modifier, options, -4, 0, 0);
                    ++cases;
                }

    for (int options = 0; options < 16; ++options) {
        check(1, 18, INT_MIN, options, -2, 0, 0);
        check(18, 1, INT_MIN, options, -2, 0, 0);
        check(1, 1, INT_MIN, options, 0, 0, 0);
        check(1, 18, INT_MAX, options, -2, 0, 0);
        check(18, 1, INT_MAX, options, -2, 0, 0);
        check(1, 2, INT_MIN, options, -2, INT_MAX, 0);
        check(1, 1, 0, options, INT_MAX, 0, INT_MAX);
        cases += 7;
    }
    // XANA: 12-07-2026 Cover a positive war modifier after the team-size penalty (ChatGPT)
    check(1, 3, -4, 9, 0, 0, 3, 2);
    check(1, 3, -4, 9, 0, 0, 3, 5);
    check(1, 3, -4, 11, 0, 0, 3, 2);
    check(1, 1, -2, 9, 0, 0, 0, 1);
    cases += 4;
    // XANA: 12-07-2026 Cover a positive war modifier after the team-size penalty (ChatGPT)
    std::cout << cases << " team-size, aggregate, war, cache and tooltip cases passed\n";
}
