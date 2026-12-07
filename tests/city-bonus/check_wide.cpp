// XANA: 12-07-2026 Verify signed City Bonus attitude totals (ChatGPT)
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

enum BonusTypes { BONUS_HORSE, BONUS_IRON, BONUS_GOLD, END_BONUS };

enum MemoryTypes {
    MEMORY_DENIED_STOP_TRADING, MEMORY_DENIED_JOIN_WAR, MEMORY_ACCEPTED_CIVIC,
    MEMORY_DENIED_CIVIC, MEMORY_ACCEPTED_RELIGION, MEMORY_DENIED_RELIGION,
    MEMORY_REJECTED_DEMAND, MEMORY_ACCEPT_DEMAND, MEMORY_REFUSED_HELP, MEMORY_GIVE_HELP,
    MEMORY_SPY_CAUGHT, MEMORY_ACCEPTED_STOP_TRADING, MEMORY_NUKED_FRIEND,
    MEMORY_DECLARED_WAR_ON_FRIEND
};

#define FOR_EACH_ENUM(name) FOR_EACH_ ## name
#define FOR_EACH_Memory \
    for (MemoryTypes eLoopMemory = MEMORY_DENIED_STOP_TRADING; \
        eLoopMemory == MEMORY_DENIED_STOP_TRADING; eLoopMemory = MEMORY_DENIED_JOIN_WAR)
#define FOR_EACH_Bonus \
    for (BonusTypes eLoopBonus = BONUS_HORSE; eLoopBonus < END_BONUS; \
        eLoopBonus = static_cast<BonusTypes>(eLoopBonus + 1))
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

const char* const WAR_KEY = "TXT_KEY_MISC_ATTITUDE_WAR";
const char* const WIDE_HEADER = "TXT_KEY_XANA_CITY_BONUS_WIDE_ATTITUDE_TOWARDS";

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
        return CvWString(std::wstring(L"total ") + decimal(value) + L" " + CvWString(line(key, L"")));
    }

    CvWString getText(const char* key, const wchar_t*, const wchar_t* value, const wchar_t*)
    {
        assert(std::string(key) == WIDE_HEADER);
        return std::wstring(L"total ") + value;
    }

    CvWString getText(const char* key, int value, const wchar_t* resource)
    {
        return CvWString(line(key, decimal(value, true).c_str()) + L" " + resource);
    }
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

int warCalls = 0;

struct Team
{
    bool war;
    bool isAtWar(int) const { ++warCalls; return war; }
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
    int friendlyThreshold;
    int pleasedThreshold;
    int warPenalty;

    const CvGame& getGame() const { return game; }
    bool getDefineBOOL(const char*) const { return show; }
    int getDefineINT(Define id) const
    {
        const int thresholds[] = {friendlyThreshold, pleasedThreshold, -10, -3};
        return id == AT_WAR_ATTITUDE_CHANGE ? warPenalty : thresholds[id];
    }
    const CvGlobals& getInfo(PlayerTypes) const { return *this; }
    const CvGlobals& getInfo(AttitudeTypes) const { return *this; }
    const CvGlobals& getInfo(MemoryTypes) const { return *this; }
    struct BonusInfo {
        BonusTypes bonus;
        const wchar_t* getDescription() const {
            const wchar_t* names[] = {L"horse", L"iron", L"gold"};
            return names[bonus];
        }
    };
    BonusInfo getInfo(BonusTypes bonus) const { BonusInfo info = {bonus}; return info; }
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
    int bonuses[END_BONUS];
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
    int AI_getCloseBordersAttitude(PlayerTypes) const { return 0; }
    int AI_getTeamSizeAttitude(PlayerTypes) const { return 0; }
    int AI_getBonusPreferenceAttitude(PlayerTypes, BonusTypes bonus) const { return bonuses[bonus]; }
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


const PlayerTypes OBSERVER = 0;
const PlayerTypes TARGET = 1;

void configure(int first, int horse, int iron, int gold, int war, int options)
{
    teams[OBSERVER].war = (options & 8) != 0;
    GC.show = (options & 1) != 0;
    GC.game.random = (options & 2) != 0;
    GC.game.debug = (options & 4) != 0;
    GC.friendlyThreshold = 10;
    GC.pleasedThreshold = 3;
    GC.warPenalty = war;

    CvPlayerAI& player = players[OBSERVER];
    player.id = OBSERVER;
    players[TARGET].id = TARGET;
    player.first = first;
    player.extra = 0;
    player.bonuses[BONUS_HORSE] = horse;
    player.bonuses[BONUS_IRON] = iron;
    player.bonuses[BONUS_GOLD] = gold;
}

void checkWarOrder()
{
    configure(1, 1, -5, 0, 2, 9);
    CvPlayerAI& player = players[OBSERVER];
    player.AI_updateAttitude(TARGET, false);
    assert(player.AI_getAttitudeVal(TARGET, false) == -1);
    warCalls = 0;
    CvWStringBuffer text;
    CvGameTextMgr().getAttitudeString(text, OBSERVER, TARGET, true);
    assert(warCalls == 1);
    const size_t horse = text.find(L"horse");
    const size_t war = text.find(L"TXT_KEY_MISC_ATTITUDE_WAR");
    const size_t iron = text.find(L"iron");
    assert(horse < war && war < iron);
    assert(text.find(L"+2: \"TXT_KEY_MISC_ATTITUDE_WAR\"") != std::wstring::npos);
    assert(text.find(L"total -1") != std::wstring::npos);
}

void checkThreshold()
{
    configure(0, 150, 0, 0, 0, 1);
    GC.friendlyThreshold = 120;
    GC.pleasedThreshold = 110;
    CvPlayerAI& player = players[OBSERVER];
    player.AI_updateAttitude(TARGET, false);
    assert(player.AI_getAttitudeVal(TARGET, false) == 100);
    assert(player.AI_getAttitude(TARGET) == ATTITUDE_CAUTIOUS);
    assert(player.AI_getAttitudeFromValue(150) == ATTITUDE_FRIENDLY);
    CvWStringBuffer text;
    CvGameTextMgr().getAttitudeString(text, OBSERVER, TARGET);
    assert(text.find(L"total 150 : \"TXT_KEY_GOOD_ATTITUDE_TOWARDS\"") != std::wstring::npos);
}

void check(int first, int horse, int iron, int gold, int rawWar, int options)
{
    configure(first, horse, iron, gold, rawWar, options);
    CvPlayerAI& player = players[OBSERVER];
    const bool atWar = (options & 8) != 0;
    const bool includeFirst = (GC.show || GC.game.debug) && (!GC.game.random || GC.game.debug);
    const bool includeBonuses = !GC.game.random || GC.game.debug;
    const __int64 bonuses = static_cast<__int64>(horse) + iron + gold;
    const __int64 subtotal = bonuses + first;
    const __int64 expected = subtotal + (atWar ? std::min<__int64>(rawWar, -subtotal) : 0);
    assert(player.AI_getWarAttitude(TARGET) == (atWar ? rawWar : 0));
    player.AI_updateAttitude(TARGET, false);
    assert(player.AI_getAttitudeVal(TARGET, false) == std::max<__int64>(-100,
            std::min<__int64>(100, expected)));

    warCalls = 0;
    CvWStringBuffer text;
    CvGameTextMgr().getAttitudeString(text, OBSERVER, TARGET);
    assert(warCalls == 1);
    const __int64 visibleSubtotal = (includeFirst ? first : 0) + (includeBonuses ? bonuses : 0);
    const __int64 visibleWar = (atWar ? std::min<__int64>(rawWar, -visibleSubtotal) : 0);
    const __int64 visibleTotal = visibleSubtotal + visibleWar;
    const bool wideTotal = visibleTotal < INT_MIN || visibleTotal > INT_MAX;
    const std::wstring prefix = std::wstring(L"\ntotal ") + (wideTotal ?
            (visibleTotal > 0 ? L"<positive>" : L"<negative>") : L"");
    assert(text.find(prefix + decimal(visibleTotal, wideTotal)) == 0);
    if (visibleWar != 0)
    {
        const std::wstring key = (visibleWar < INT_MIN || visibleWar > INT_MAX ?
                L"TXT_KEY_XANA_CITY_BONUS_WIDE_WAR_ATTITUDE" : L"TXT_KEY_MISC_ATTITUDE_WAR");
        assert(text.find(decimal(visibleWar, true) + L": \"" + key + L"\"") != std::wstring::npos);
    }
    assert((text.find(L"horse") != std::wstring::npos) == (includeBonuses && horse != 0));
    assert((text.find(L"iron") != std::wstring::npos) == (includeBonuses && iron != 0));
    assert((text.find(L"gold") != std::wstring::npos) == (includeBonuses && gold != 0));
}

int main(int argc, char* argv[])
{
    if (argc == 2)
    {
        const std::string which(argv[1]);
        if (which == "war-order")
            checkWarOrder();
        else
        {
            configure(1, INT_MAX, 1, 0, 0, 1);
            if (which == "ai-overflow")
                players[OBSERVER].AI_updateAttitude(TARGET, false);
            else
            {
                CvWStringBuffer text;
                CvGameTextMgr().getAttitudeString(text, OBSERVER, TARGET, true);
            }
        }
        return 0;
    }
    checkWarOrder();
    checkThreshold();
    const int values[] = {-INT_MAX - 1, -INT_MAX, -4, 0, 2, INT_MAX};
    const int bases[] = {-1, 0, 1};
    const int penalties[] = {-3, 0, 2};
    int count = 2;
    for (size_t first = 0; first < ARRAYSIZE(bases); ++first)
    for (size_t horse = 0; horse < ARRAYSIZE(values); ++horse)
    for (size_t iron = 0; iron < ARRAYSIZE(values); ++iron)
    for (size_t gold = 0; gold < ARRAYSIZE(values); ++gold)
    for (size_t war = 0; war < ARRAYSIZE(penalties); ++war)
    for (int options = 0; options < 16; ++options)
    {
        check(bases[first], values[horse], values[iron], values[gold], penalties[war], options);
        ++count;
    }
    std::cout << count << " production-source City Bonus AI and tooltip scenarios passed under C++03/UBSan.\n";
}
// XANA: 12-07-2026 Verify signed City Bonus attitude totals (ChatGPT)
