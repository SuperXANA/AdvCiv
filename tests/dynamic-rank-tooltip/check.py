#!/usr/bin/env python3
# XANA: 12-07-2026 Verify the Dynamic Rank attitude breakdown (ChatGPT)
"""Exercise the production Dynamic Rank tooltip with Civ IV engine stand-ins."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
RANK_KEY = "TXT_KEY_MISC_ATTITUDE_SHARE_RELATIVE_PROGRESS"
WAR_WIDE_KEY = "TXT_KEY_MISC_ATTITUDE_WAR_WIDE"
LANGUAGES = ("English", "French", "German", "Italian", "Spanish")


def read_source(path, revision):
    if revision:
        return subprocess.check_output(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT
        ).decode("latin-1")
    return (ROOT / path).read_text(encoding="latin-1")


def check_localization():
    text = ET.parse(ROOT / "Assets/XML/Text/DynamicRank_CIV4GameText.xml")
    rows = {
        row.findtext("{*}Tag"): [row.findtext("{*}" + lang) for lang in LANGUAGES]
        for row in text.findall("{*}TEXT")
    }
    bug = read_source("Assets/Python/BUG/AttitudeUtil.py", None)
    config = read_source("Assets/Config/init.xml", None)
    config = config.split('<init module="AttitudeUtil">', 1)[1].split("</init>", 1)[0]
    pattern = re.search(r'^\s+pMatch = re.match\("(.*)", sLine, re.UNICODE\)',
                        bug, re.MULTILINE).group(1)
    for source in (bug, config):
        assert f'"{RANK_KEY}"' in source
        assert f'"{RANK_KEY}_WIDE"' not in source
        assert f'"{WAR_WIDE_KEY}"' in source

    for narrow, wide, war in zip(rows[RANK_KEY], rows[RANK_KEY + "_WIDE"], rows[WAR_WIDE_KEY]):
        assert narrow.startswith("%D1: ")
        assert wide == narrow.replace("%D1", "%s1", 1)
        for entry, placeholder, value in (
            (narrow, "%D1", "+7"),
            (wide, "%s1", "+2831155199"),
            (wide, "%s1", "-2831155200"),
            (war, "%s1", "-2831155200"),
        ):
            line = entry.replace(placeholder, value, 1)
            match = re.match(pattern, f"<color>{line}</color>")
            assert match and int(match[1]) == int(value), line
    for category in ("GOOD", "BAD"):
        headings = rows[f"TXT_KEY_{category}_ATTITUDE_TOWARDS_WIDE"]
        for heading in headings:
            assert all(placeholder in heading for placeholder in ("%s1", "%s2", "%s3"))
    print("Five localized rank, war and heading cases passed", flush=True)


def declarations(header, names):
    pattern = r"^[\t ]*((?:static )?\w+ (?:%s)\([^;]*?;)" % "|".join(names)
    return "\n".join(re.findall(pattern, header, re.MULTILINE))


def definitions(source, class_name, names):
    pattern = r"^\w+ %s::(?:%s)\(" % (class_name, "|".join(names))
    return "\n\n".join(
        source[match.start():source.index("\n}", match.start()) + 2]
        for match in re.finditer(pattern, source, re.MULTILINE)
    )


FIXTURE = r'''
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
#define FAssert(condition) assert(condition)
#define FAssertMsg(condition, message) assert((condition) && (message))
#define ARRAYSIZE(values) (sizeof(values) / sizeof(*values))
#define SETCOLR L"<%s>"
#define ENDCOLR L"</>"
#define NEWLINE L"\n"
#define TEXT_COLOR(label) (std::string(label) == "COLOR_POSITIVE_TEXT" ? L"positive" : L"negative")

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
#define FOR_EACH_ENUM(name) \
    for (MemoryTypes eLoopMemory = MEMORY_DENIED_STOP_TRADING; \
        eLoopMemory == MEMORY_DENIED_STOP_TRADING; eLoopMemory = MEMORY_DENIED_JOIN_WAR)

int range(int value, int low, int high)
{
    return std::min(high, std::max(low, value));
}

std::wstring decimal(__int64 value, bool showPlus = false)
{
    std::wostringstream text;
    if (showPlus)
        text << std::showpos;
    text << value;
    return text.str();
}

std::wstring widen(const std::string& text)
{
    return std::wstring(text.begin(), text.end());
}

class CvWString : public std::wstring
{
public:
    CvWString() {}
    CvWString(const std::wstring& text) : std::wstring(text) {}
    const wchar_t* GetCString() const { return c_str(); }

    static CvWString format(const wchar_t* pattern, __int64 value)
    {
        bool plus = std::wcscmp(pattern, L"%+I64d") == 0;
        assert(plus || std::wcscmp(pattern, L"%I64d") == 0);
        return decimal(value, plus);
    }

    void Format(const wchar_t*, const wchar_t* color, const wchar_t* text)
    {
        assign(std::wstring(L"<") + color + L">" + text + L"</" + color + L">");
    }

};

typedef CvWString CvWStringBuffer;

const char* const RANK = "TXT_KEY_MISC_ATTITUDE_SHARE_RELATIVE_PROGRESS";
const char* const WAR = "TXT_KEY_MISC_ATTITUDE_WAR";

struct DLL
{
    CvWString getText(const char* key, int value)
    {
        assert(std::string(key).find("_WIDE") == std::string::npos);
        return decimal(value, true) + L": \"" + widen(key) + L"\"";
    }

    CvWString getText(const char* key, const wchar_t* value)
    {
        assert(std::string(key).find("_WIDE") != std::string::npos);
        return std::wstring(value) + L": \"" + widen(key) + L"\"";
    }

    CvWString getText(const char*, const wchar_t*, int value, const wchar_t*)
    {
        return L"total " + decimal(value);
    }

    CvWString getText(const char* key, const wchar_t*, const wchar_t* value, const wchar_t*)
    {
        const char* expected = value[0] == L'+' ?
                "TXT_KEY_GOOD_ATTITUDE_TOWARDS_WIDE" : "TXT_KEY_BAD_ATTITUDE_TOWARDS_WIDE";
        assert(std::string(key) == expected);
        return std::wstring(L"total ") + value;
    }

    CvWString getText(const char*, int value, const wchar_t*) { return decimal(value, true); }
    CvWString getText(const char*, const wchar_t*, const wchar_t*) { return std::wstring(L"total 0"); }

private:
    // Production must format wide numbers before passing them to the EXE.
    CvWString getText(const char*, __int64);
    CvWString getText(const char*, const wchar_t*, __int64, const wchar_t*);
};

DLL dll;
DLL* const gDLL = &dll;

struct Team
{
    bool war;
    bool isAtWar(int) const { return war; }
    bool AI_shareWar(int) const { return false; }
    int AI_getAtWarCounter(int) const { return 0; }
    struct WarSuccess {
        WarSuccess operator/(int) const { return WarSuccess(); }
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
    bool isOption(int) const { return random; }
    bool isDebugMode() const { return debug; }
    bool isNetworkMultiPlayer() const { return false; }
    int getPlayerRank(PlayerTypes player) const { return player == 0 ? 8 : 10; }
    int getCivPlayersEverAlive() const { return 12; }
};

struct CvLeaderHeadInfo
{
    int base;
    int divisor;
    mutable int rankLookups;
    int getShareRelativeProgressAttitudeChangeDivisor() const { ++rankLookups; return divisor; }
    int getShareRelativeProgressCooperationAttitudeThreshold() const { return ATTITUDE_CAUTIOUS; }
    int getShareRelativeProgressAttitudeChange() const { return base; }
    int getShareRelativeProgressAttitudeChangeLimit() const { return 0; }
    int getAtWarAttitudeDivisor() const { return 0; }
    int getAtWarAttitudeChangeLimit() const { return 0; }
};

struct CvGlobals
{
    enum Define { RELATIONS_THRESH_FRIENDLY, RELATIONS_THRESH_PLEASED,
        RELATIONS_THRESH_FURIOUS, RELATIONS_THRESH_ANNOYED, AT_WAR_ATTITUDE_CHANGE };
    CvGame game;
    CvLeaderHeadInfo personality;
    bool show;
    int warBase;

    const CvGame& getGame() const { return game; }
    bool getDefineBOOL(const char*) const { return show; }
    int getDefineINT(Define id) const
    {
        const int thresholds[] = {10, 3, -10, -3};
        return id == AT_WAR_ATTITUDE_CHANGE ? warBase : thresholds[id];
    }
    const CvLeaderHeadInfo& getInfo(PlayerTypes) { return personality; }
    const CvGlobals& getInfo(AttitudeTypes) { return *this; }
    const CvGlobals& getInfo(MemoryTypes) { return *this; }
    const wchar_t* getTextKeyWide() const { return L"attitude"; }
    const wchar_t* getDescription() const { return L"memory"; }
} GC;

struct CvPlayerAI
{
    int id;
    int borders;
    int extra;
    int first;
    int memory;
    int counter;
    int cached;
    bool isHuman() const { return false; }
    int getID() const { return id; }
    int getTeam() const { return id; }
    PlayerTypes getPersonalityType() const { return id; }
    const wchar_t* getNameKey() const { return L"other"; }
    int AI_getAttitudeVal(PlayerTypes, bool) const { return cached; }
    AttitudeTypes AI_getAttitude(PlayerTypes) const { return AI_getAttitudeFromValue(cached); }
    void AI_updateAttitude(PlayerTypes, bool) { assert(false); }
    int AI_getShareRelativeProgressCounter(PlayerTypes) const { return counter; }
    int AI_getCloseBordersAttitude(PlayerTypes) const { return borders; }
    int AI_getAttitudeExtra(PlayerTypes) const { return extra; }
    int AI_getFirstImpressionAttitude(PlayerTypes) const { return first; }
    int AI_getMemoryAttitude(PlayerTypes, MemoryTypes) const { return memory; }
    int AI_getMemoryCount(PlayerTypes, MemoryTypes) const { return 1; }
    int warSuccessAttitudeDivisor() const { return 1; }

#define ZERO_ATTITUDE(name) int AI_get##name##Attitude(PlayerTypes) const { return 0; }
    ZERO_ATTITUDE(TeamSize)
    ZERO_ATTITUDE(RankDifference)
    ZERO_ATTITUDE(Peace)
    ZERO_ATTITUDE(SameReligion)
    ZERO_ATTITUDE(DifferentReligion)
    ZERO_ATTITUDE(BonusTrade)
    ZERO_ATTITUDE(OpenBorders)
    ZERO_ATTITUDE(DefensivePact)
    ZERO_ATTITUDE(RivalDefensivePact)
    ZERO_ATTITUDE(RivalVassal)
    ZERO_ATTITUDE(Expansionist)
    ZERO_ATTITUDE(ShareWar)
    ZERO_ATTITUDE(FavoriteCivic)
    ZERO_ATTITUDE(Trade)
    ZERO_ATTITUDE(RivalTrade)
#undef ZERO_ATTITUDE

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

void checkReason(const std::wstring& tooltip, const char* key, __int64 value)
{
    std::wstring plain = L": \"" + widen(key) + L"\"";
    std::wstring wide = L": \"" + widen(key) + L"_WIDE\"";
    std::wstring selected = value < INT_MIN || value > INT_MAX ? wide : plain;
    if (value != 0) {
        const std::wstring reason = decimal(value, true) + selected;
        const size_t position = tooltip.find(reason);
        assert(position != std::wstring::npos);
        assert(tooltip.find(selected, position + reason.size()) == std::wstring::npos);
    }
    if (value == 0 || selected == wide)
        assert(tooltip.find(plain) == std::wstring::npos);
    if (value == 0 || selected == plain)
        assert(tooltip.find(wide) == std::wstring::npos);
}

void check(int flags, int borders, int extra, int first, int memory,
        int base, int divisor, int counter, int warBase, __int64 expectedRank)
{
    GC.show = (flags & 1) != 0;
    GC.game.random = (flags & 2) != 0;
    GC.game.debug = (flags & 4) != 0;
    teams[0].war = (flags & 8) != 0;
    GC.warBase = warBase;
    GC.personality.base = base;
    GC.personality.divisor = divisor;
    GC.personality.rankLookups = 0;
    CvPlayerAI& player = players[0];
    player.borders = borders;
    player.extra = extra;
    player.first = first;
    player.memory = memory;
    player.counter = counter;

    const __int64 subtotal = static_cast<__int64>(borders) + extra + first + memory;
    const __int64 total = subtotal + expectedRank;
    const __int64 actualWar = teams[0].war ? std::min<__int64>(warBase, -total) : 0;
    player.cached = static_cast<int>(std::max<__int64>(-100, std::min<__int64>(100, total + actualWar)));

    CvWStringBuffer tooltip;
    CvGameTextMgr().getAttitudeString(tooltip, 0, 1);
    const bool obscure = GC.game.random && !GC.game.debug;
    const bool showRank = (GC.show || GC.game.debug) && !obscure;
    const __int64 rank = showRank ? expectedRank : 0;
    const int memoryShown = obscure ? range(memory, -1, 1) : memory;
    const __int64 displayed = static_cast<__int64>(borders) + extra +
        (showRank ? first : 0) + memoryShown + rank;
    const __int64 war = teams[0].war ? std::min<__int64>(warBase, -displayed) : 0;
    assert(GC.personality.rankLookups == (showRank ? 1 : 0));
    checkReason(tooltip, RANK, rank);
    checkReason(tooltip, WAR, war);
    const __int64 visible = displayed + war;
    std::wstring header = L"\ntotal " + decimal(visible);
    if (visible < INT_MIN || visible > INT_MAX)
        header = L"\ntotal " + decimal(visible, true);
    assert(tooltip == header || tooltip.find(header + L"\n") == 0);
    const size_t positive = tooltip.rfind(L"<positive>");
    const size_t negative = tooltip.find(L"<negative>", header.size());
    if (positive != std::wstring::npos && negative != std::wstring::npos)
        assert(positive < negative);
}

int main()
{
    players[0].id = 0;
    players[1].id = 1;
    // Both fixture leaders qualify. Their rounded fixed-point rank difference
    // from the midpoint is 652/2048, so counter 1024 adds 326.
    for (int flags = 0; flags < 16; ++flags) {
        check(flags, 8, -4, 0, 0, 6, 1, 0, -3, 6);
        check(flags, 8, -6, 0, 0, 6, 1, 0, -3, 0);
        check(flags, 2, 0, 2, 0, 6, 1, 0, -3, 6);
        check(flags, 6, -7, 0, 0, 6, 1, 0, 3, 0);
        check(flags, 2, 0, 0, 4, -4, 1, 0, 3, -4);
        check(flags, 2, 0, 0, 4, 6, 0, 0, -3, 0);
    }
    for (int flags = 0; flags < 16; ++flags) {
        check(flags, 8, -4, 0, 0, INT_MAX, 1, 1024, -3,
                static_cast<__int64>(INT_MAX) + 326);
        check(flags, 8, -4, 0, 0, INT_MIN, -1, 1024, -3,
                static_cast<__int64>(INT_MIN) - 326);
        check(flags, INT_MAX, 1, 0, 0, 6, 1, 0, -3, 6);
    }
    std::cout << "144 Dynamic Rank tooltip, war, visibility and cache cases passed\n";
}
'''


def exercise(revision):
    ai = "CvGameCoreDLL/CvPlayerAI"
    ui = "CvGameCoreDLL/CvGameTextMgr"
    parts = [
        ("PLAYER", ai, "CvPlayerAI", (
            "AI_getShareRelativeProgressAttitude", "AI_getAttitudeFromValue",
            "AI_getWarAttitude", "AI_clampAttitude",
        )),
        ("TEXT", ui, "CvGameTextMgr", ("appendToAttitudeBreakdown", "getAttitudeString")),
    ]
    fixture = FIXTURE
    for label, path, class_name, methods in parts:
        header = read_source(path + ".h", revision)
        source = read_source(path + ".cpp", revision)
        extracted = definitions(source, class_name, methods)
        if label == "PLAYER":
            start = source.index("static int const SHARE_RELATIVE_PROGRESS_SCALE")
            end = source.index("__int64 CvPlayerAI::AI_getShareRelativeProgressAttitude(")
            extracted = source[start:end] + extracted
        fixture = fixture.replace(label + "_DECLARATIONS", declarations(header, methods))
        fixture = fixture.replace(label + "_DEFINITIONS", extracted)

    with tempfile.TemporaryDirectory(prefix="dynamic-rank-tooltip-") as directory:
        source = Path(directory) / "check.cpp"
        binary = Path(directory) / "check"
        source.write_text(fixture)
        subprocess.run([
            "g++", "-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic",
            "-fno-exceptions", "-fsanitize=undefined", "-fno-sanitize-recover=all",
            str(source), "-o", str(binary),
        ], check=True)
        subprocess.run([str(binary)], cwd=directory, check=True)


if __name__ == "__main__":
    revision = sys.argv[1] if len(sys.argv) == 2 else None
    if revision is None:
        check_localization()
    exercise(revision)
# XANA: 12-07-2026 Verify the Dynamic Rank attitude breakdown (ChatGPT)
