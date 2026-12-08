"""Compile the real promotion scheduling and expiry code with minimal game stubs."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def block(source, start):
    begin = source.index(start)
    opening = source.index("{", begin)
    depth = 1
    for end in range(opening + 1, len(source)):
        depth += (source[end] == "{") - (source[end] == "}")
        if depth == 0:
            return source[begin:end + 1]
    raise ValueError("unclosed C++ block")


ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path, default=ROOT / "CvGameCoreDLL/CvUnit.cpp")
parser.add_argument("--expect-original", action="store_true")
# XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
parser.add_argument("--previous-promotion-help", type=Path,
                    help="CvGameTextMgr.cpp with the unscaled promotion tooltip")
# XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
args = parser.parse_args()
source = args.source.read_text(encoding="latin-1")
marker = "// XANA: 05-17-2025 Timed Promotion Expiry Turns"
setter = block(source, "void CvUnit::setHasPromotion(")
guard = setter[setter.index("if (isHasPromotion"):setter.index("m_abHasPromotion.set")].strip()
metadata = setter.split(marker)[1]
event = block(block(source, "void CvUnit::applyEvent(EventTypes eEvent)"),
              "if (kEvent.getUnitPromotion() != NO_PROMOTION)")
expiry = block(source, "void CvUnit::doExpireTempPromotions()")
helper = "" if args.expect_original else block(source, "static int promotionExpireTurn(")
# XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
help_helper = ""
help_row = ""
if not args.expect_original:
    help_helper = block(source, "int CvUnit::getPromotionTurnsUntilExpiry(")
    help_source = (args.previous_promotion_help or ROOT / "CvGameCoreDLL/CvGameTextMgr.cpp")
    help_method = block(help_source.read_text(encoding="latin-1"),
                        "void CvGameTextMgr::parsePromotionHelp(")
    help_row = block(help_method, "if (kPromo.getExpireTurns() > 0)")
# XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)

STUB = r'''
#include <algorithm>
#include <cassert>
#include <climits>
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
#include <cstring>
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
#include <iostream>

// Match the SDK's MSVC signed 64-bit type in the 64-bit Linux host fixture.
typedef long __int64;
typedef char fixture_requires_64_bit_long[(sizeof(__int64) == 8) ? 1 : -1];
int const MAX_INT = INT_MAX;
int g_diagnostics = 0;
#define FAssertMsg(expr, text) do { if (!(expr)) { (void)(text); ++g_diagnostics; } } while (false)
#define FAssert(expr) FAssertMsg(expr, "")
#define FErrorMsg(text) FAssertMsg(false, text)

enum PromotionTypes { NO_PROMOTION = -1, PROMOTION_A, PROMOTION_B, NUM_PROMOTIONS };
#define FOR_EACH_ENUM(Promotion) \
    for (int iLoopPromotion = 0; iLoopPromotion < NUM_PROMOTIONS; ++iLoopPromotion) \
        for (PromotionTypes eLoopPromotion = static_cast<PromotionTypes>(iLoopPromotion); \
             eLoopPromotion < NUM_PROMOTIONS; eLoopPromotion = NUM_PROMOTIONS)

struct PromotionInfo {
    int duration;
    int getExpireTurns() const { return duration; }
};
struct SpeedInfo {
    int percent;
    int getTrainPercent() const { return percent; }
};
struct CvGame {
    int turn;
    int getGameTurn() const { return turn; }
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    int speedType;
    int getGameSpeedType() const { return speedType; }
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
};
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
int const NO_GAMESPEED = -1;
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
struct Globals {
    PromotionInfo promotions[NUM_PROMOTIONS];
    SpeedInfo speed;
    CvGame game;
    PromotionInfo const& getInfo(PromotionTypes id) const { return promotions[id]; }
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    SpeedInfo const& getInfo(int id) const { assert(id != NO_GAMESPEED); return speed; }
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    CvGame const& getGame() const { return game; }
} GC;

struct CvEventInfo {
    PromotionTypes promotion;
    int duration;
    PromotionTypes getUnitPromotion() const { return promotion; }
    int getPromotionExpireTurns() const { return duration; }
};

struct DeadlineMap {
    int turns[NUM_PROMOTIONS];
    bool isAnyNonDefault() const {
        for (int i = 0; i < NUM_PROMOTIONS; ++i) {
            if (turns[i] != 0)
                return true;
        }
        return false;
    }
};

class CvUnit {
    bool held[NUM_PROMOTIONS];
    DeadlineMap m_aiPromotionExpireTurns;
public:
    CvUnit() {
        for (int i = 0; i < NUM_PROMOTIONS; ++i) {
            held[i] = false;
            m_aiPromotionExpireTurns.turns[i] = 0;
        }
    }
    bool isHasPromotion(PromotionTypes id) const { return held[id]; }
    int getPromotionExpireTurn(PromotionTypes id) const { return m_aiPromotionExpireTurns.turns[id]; }
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    static int getPromotionTurnsUntilExpiry(int iTurns);
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    void setPromotionExpireTurn(PromotionTypes id, int turn) { m_aiPromotionExpireTurns.turns[id] = turn; }
    void setHasPromotion(PromotionTypes id, bool value);
    void applyPromotionEvent(CvEventInfo& kEvent);
    void doExpireTempPromotions();
};

@HELPER@
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
@HELP_HELPER@
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)

void CvUnit::setHasPromotion(PromotionTypes ePromotion, bool bNewValue)
{
    @GUARD@
    held[ePromotion] = bNewValue;
    int const iChange = (isHasPromotion(ePromotion) ? 1 : -1);
    @METADATA@
}

void CvUnit::applyPromotionEvent(CvEventInfo& kEvent)
{
    @EVENT@
}

@EXPIRY@

// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
#if !EXPECT_ORIGINAL
struct HelpBuffer {
    int rows, turns;
    void append(wchar_t const*) {}
    void append(int value) { ++rows; turns = value; }
};
struct DLL {
    int getText(char const* key, int turns) {
        assert(std::strcmp(key, "TXT_KEY_PROMOTION_EXPIRE_TURNS") == 0);
        return turns;
    }
} dll;
DLL* gDLL = &dll;

static HelpBuffer promotionHelp(PromotionInfo const& kPromo)
{
    HelpBuffer szBuffer = {0, 0};
    wchar_t const* pcNewline = L"\n";
    @HELP_ROW@
    return szBuffer;
}
#endif
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
'''

DRIVER = r'''
struct Case {
    int turn, percent, duration, deadline;
};

static void setGame(Case const& test)
{
    GC.game.turn = test.turn;
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    GC.game.speedType = 0;
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
    GC.speed.percent = test.percent;
    GC.promotions[PROMOTION_A].duration = 0;
    GC.promotions[PROMOTION_B].duration = 0;
}

static int verifySchedule(Case const& test, bool expectedMismatch = false)
{
    for (int path = 0; path < 2; ++path) {
        setGame(test);
        CvUnit unit;
        if (path == 0) {
            GC.promotions[PROMOTION_A].duration = test.duration;
            unit.setHasPromotion(PROMOTION_A, true);
        }
        else {
            CvEventInfo event = {PROMOTION_A, test.duration};
            unit.applyPromotionEvent(event);
        }
        assert(unit.isHasPromotion(PROMOTION_A));
        int const result = unit.getPromotionExpireTurn(PROMOTION_A);
        if (expectedMismatch) {
            assert(result == 0 && test.deadline == 1);
            continue;
        }
        assert(result == test.deadline);
        if (result > 0) {
            if (test.turn < result) {
                GC.game.turn = result - 1;
                unit.doExpireTempPromotions();
                assert(unit.isHasPromotion(PROMOTION_A));
            }
            GC.game.turn = result;
            unit.doExpireTempPromotions();
            assert(!unit.isHasPromotion(PROMOTION_A));
            assert(unit.getPromotionExpireTurn(PROMOTION_A) == 0);
        }
        else {
            GC.game.turn = INT_MAX;
            unit.doExpireTempPromotions();
            assert(unit.isHasPromotion(PROMOTION_A));
            assert(unit.getPromotionExpireTurn(PROMOTION_A) == result);
            unit.setHasPromotion(PROMOTION_A, false);
            assert(unit.getPromotionExpireTurn(PROMOTION_A) == 0);
        }
    }
    return 2;
}

static void verifyOverrideNoOps()
{
    Case const test = {8, 100, 3, 11};
    setGame(test);
    GC.promotions[PROMOTION_A].duration = test.duration;
    CvUnit unit;
    CvEventInfo event = {PROMOTION_A, 0};
    unit.applyPromotionEvent(event);
    assert(unit.getPromotionExpireTurn(PROMOTION_A) == 11);
    GC.game.turn = 9;
    unit.setHasPromotion(PROMOTION_A, true);
    unit.applyPromotionEvent(event);
    assert(unit.getPromotionExpireTurn(PROMOTION_A) == 11);
    event.promotion = NO_PROMOTION;
    event.duration = INT_MAX;
    unit.applyPromotionEvent(event);
    assert(unit.getPromotionExpireTurn(PROMOTION_A) == 11);
    assert(!unit.isHasPromotion(PROMOTION_B));
    event.promotion = PROMOTION_A;
    event.duration = 5;
    unit.applyPromotionEvent(event);
    assert(unit.getPromotionExpireTurn(PROMOTION_A) == 14);
    unit.setHasPromotion(PROMOTION_A, false);
    assert(unit.getPromotionExpireTurn(PROMOTION_A) == 0);
}

static void invokeOverflow(int control)
{
    CvUnit unit;
    // Product overflow even though final duration fits, or absolute addition overflow.
    Case const multiply = {0, 100, INT_MAX, INT_MAX};
    Case const add = {INT_MAX - 1, 100, 2, INT_MAX};
    Case const& test = control % 2 == 1 ? multiply : add;
    setGame(test);
    if (control <= 2) {
        GC.promotions[PROMOTION_A].duration = test.duration;
        unit.setHasPromotion(PROMOTION_A, true);
    }
    else {
        CvEventInfo event = {PROMOTION_A, test.duration};
        unit.applyPromotionEvent(event);
    }
}

// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
#if !EXPECT_ORIGINAL
static void verifyPromotionHelp()
{
    Case const cases[] = {
        {20, 67, 3, 22}, {20, 100, 3, 23}, {20, 150, 3, 24}, {20, 200, 3, 26},
        {20, 67, 7, 24}, {20, 200, 16, 52}, {20, 67, 1, 20}, {0, 67, 1, 1},
        {INT_MAX - 1, 200, 3, INT_MAX}, {20, 100, 0, 0}, {20, 100, -1, -1}
    };
    unsigned mismatches = 0;
    for (unsigned i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        Case const& test = cases[i];
        setGame(test);
        PromotionInfo const promo = {test.duration};
        HelpBuffer const rendered = promotionHelp(promo);
        assert(rendered.rows == (test.duration > 0 ? 1 : 0));
        if (test.duration <= 0)
            continue;
        int const actualTurns = test.deadline - test.turn;
        assert(rendered.turns == (EXPECT_UNSCALED_HELP ? test.duration : actualTurns));
        if (rendered.turns != actualTurns)
            ++mismatches;
    }
    GC.game.speedType = NO_GAMESPEED;
    PromotionInfo const promo = {3};
    HelpBuffer const unconfigured = promotionHelp(promo);
    assert(unconfigured.rows == 1 && unconfigured.turns == 3);
    assert(mismatches == (EXPECT_UNSCALED_HELP ? 7u : 0u));
    if (EXPECT_UNSCALED_HELP)
        std::cout << mismatches << " previous tooltip durations differ from the scheduled deadline.\n";
    else
        std::cout << "12 promotion-help cases match deadlines or context-free metadata.\n";
}
#endif
// XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)

int main(int argc, char** argv)
{
    if (argc > 1) {
        invokeOverflow(argv[1][0] - '0');
        return 0;
    }

    Case const regular[] = {
        {17, 100, INT_MIN, -1}, {0, 100, -1, -1}, {0, 100, 0, 0},
        {20, 100, 0, 0}, {0, 100, 1, 1}, {3, 67, 1, 3},
        {3, 67, 3, 5}, {3, 150, 3, 7}, {15, 37, 14, 20}
    };
    int cases = 0;
    for (unsigned i = 0; i < sizeof(regular) / sizeof(regular[0]); ++i)
        cases += verifySchedule(regular[i]);
    verifyOverrideNoOps();
    Case const sentinel = {0, 67, 1, 1};
    cases += verifySchedule(sentinel, EXPECT_ORIGINAL);
    if (EXPECT_ORIGINAL) {
        std::cout << "Original fails the turn-zero sentinel control in both paths.\n";
        return 0;
    }

    Case const boundary[] = {
        {0, 100, INT_MAX, INT_MAX}, {0, 50, INT_MAX, INT_MAX / 2},
        {20, 100, INT_MAX - 20, INT_MAX}, {INT_MAX - 1, 100, 2, INT_MAX},
        {10, INT_MAX, INT_MAX, INT_MAX}, {0, 0, 1, 1}, {7, 0, 8, 7},
        {0, INT_MIN, INT_MAX, 1}, {7, -2, 5, 7}, {0, 99, 1, 1}
    };
    int const before = g_diagnostics;
    for (unsigned i = 0; i < sizeof(boundary) / sizeof(boundary[0]); ++i)
        cases += verifySchedule(boundary[i]);
    assert(g_diagnostics == before + 4); // Two negative speed settings, both paths.
    std::cout << cases << " scheduling/expiry cases and grant/override/no-op controls passed.\n";
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
#if !EXPECT_ORIGINAL
    verifyPromotionHelp();
#endif
    // XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
}
'''

# XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)
cpp = (STUB.replace("@HELPER@", helper).replace("@GUARD@", guard).replace("@METADATA@", metadata)
       .replace("@EVENT@", event).replace("@EXPIRY@", expiry)
       .replace("@HELP_HELPER@", help_helper).replace("@HELP_ROW@", help_row))
cpp = ((cpp + DRIVER).replace("EXPECT_ORIGINAL", "1" if args.expect_original else "0")
       .replace("EXPECT_UNSCALED_HELP", "1" if args.previous_promotion_help else "0"))
# XANA: 12-08-2026 Check promotion help against real scheduled deadlines (ChatGPT)

with tempfile.TemporaryDirectory(prefix="promotion-expiry-") as directory:
    test_file = Path(directory) / "deadline.cpp"
    target = Path(directory) / "deadline"
    test_file.write_text(cpp)
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++03", "-pedantic", "-Wall", "-Wextra",
                    "-Werror", "-fno-exceptions", "-fno-pie", "-no-pie", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=undefined", str(test_file), "-o", str(target)], check=True)
    runtime_env = os.environ.copy()
    runtime_env.setdefault("ASAN_OPTIONS", "detect_leaks=0")  # This stub has no game allocator.
    subprocess.run([str(target)], check=True, env=runtime_env)
    if args.expect_original:
        for control in range(1, 5):
            run = subprocess.run([str(target), str(control)], capture_output=True, text=True,
                                 env=runtime_env)
            assert run.returncode != 0 and "signed integer overflow" in run.stderr, run.stderr
        print("Original hits signed overflow in both scheduling paths for both multiplication and addition.")
