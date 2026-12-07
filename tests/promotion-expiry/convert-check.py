"""Test the actual promotion conversion loop with game and EnumMap stand-ins."""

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
args = parser.parse_args()
source = args.source.read_text()
conversion = block(source, "void CvUnit::convert(CvUnit* pUnit)")
promotion_loop = block(conversion, "FOR_EACH_ENUM(Promotion)")
setter = block(source, "void CvUnit::setHasPromotion(")
guard = setter[setter.index("if (isHasPromotion"):setter.index("m_abHasPromotion.set")].strip()
mark = "// XANA: 05-17-2025 Timed Promotion Expiry Turns"
timing = setter.split(mark)[1]
expire = block(source, "void CvUnit::doExpireTempPromotions()")
deadline_signature = "static int promotionExpireTurn("
deadline = block(source, deadline_signature) if deadline_signature in source else ""

STUB = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <iostream>

typedef long __int64;
typedef char fixture_requires_64_bit_long[(sizeof(__int64) == 8) ? 1 : -1];
#define MAX_INT INT_MAX
#define FAssertMsg(test, msg) assert(test)

enum PromotionTypes { PROMOTION_A, PROMOTION_B, PROMOTION_C, NUM_PROMOTIONS };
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
    int getGameSpeedType() const { return 0; }
};
struct Globals {
    PromotionInfo promotions[NUM_PROMOTIONS];
    SpeedInfo speed;
    CvGame game;
    PromotionInfo const& getInfo(PromotionTypes id) const { return promotions[id]; }
    SpeedInfo const& getInfo(int) const { return speed; }
    CvGame const& getGame() const { return game; }
} GC;

@DEADLINE_HELPER@

struct UnitInfo {
    bool free[NUM_PROMOTIONS];
    UnitInfo() { for (int i = 0; i < NUM_PROMOTIONS; ++i) free[i] = false; }
    bool getFreePromotions(PromotionTypes id) const { return free[id]; }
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
    UnitInfo const* m_pUnitInfo;
    bool held[NUM_PROMOTIONS];
    DeadlineMap m_aiPromotionExpireTurns;
public:
    explicit CvUnit(UnitInfo const& info) : m_pUnitInfo(&info) {
        for (int i = 0; i < NUM_PROMOTIONS; ++i) {
            held[i] = false;
            m_aiPromotionExpireTurns.turns[i] = 0;
        }
    }
    bool isHasPromotion(PromotionTypes id) const { return held[id]; }
    int getPromotionExpireTurn(PromotionTypes id) const { return m_aiPromotionExpireTurns.turns[id]; }
    void setPromotionExpireTurn(PromotionTypes id, int turn) {
        assert(turn >= -1);
        m_aiPromotionExpireTurns.turns[id] = turn;
    }
    void setHasPromotion(PromotionTypes id, bool value);
    void convert(CvUnit* pUnit);
    void doExpireTempPromotions();
};

void CvUnit::setHasPromotion(PromotionTypes ePromotion, bool bNewValue)
{
    PROMOTION_GUARD
    held[ePromotion] = bNewValue;
    int const iChange = (isHasPromotion(ePromotion) ? 1 : -1);
    PROMOTION_TIMING
}
void CvUnit::convert(CvUnit* pUnit)
{
    CONVERSION_LOOP
}
EXPIRY
'''

CHECK = r'''
static int scheduled(int turn, int duration, int speed)
{
    return duration < 0 ? -1 : duration == 0 ? 0 : turn + duration * speed / 100;
}

int main()
{
    // The source might have a normal metadata timer, an event override, or no
    // deadline at all. The target may already have generated this promotion
    // during initialization (unit type, trait, class, or unit-combat grant).
    int const prior[] = {-1, 0, 104, 110, 112};
    int const durations[] = {-1, 0, 3, 9};
    int const speeds[] = {67, 100, 150};
    int cases = 0;
    int mismatches = 0;
    int controls = 0;
    for (unsigned s = 0; s < sizeof(speeds) / sizeof(speeds[0]); ++s)
    for (unsigned d = 0; d < sizeof(durations) / sizeof(durations[0]); ++d)
    for (unsigned p = 0; p < sizeof(prior) / sizeof(prior[0]); ++p)
    for (int targetFree = 0; targetFree < 2; ++targetFree)
    for (int targetHeld = 0; targetHeld < 2; ++targetHeld)
    for (int sourceHeld = 0; sourceHeld < 2; ++sourceHeld)
    {
        GC.game.turn = 105;
        GC.speed.percent = speeds[s];
        GC.promotions[PROMOTION_A].duration = durations[d];
        GC.promotions[PROMOTION_B].duration = 5;
        GC.promotions[PROMOTION_C].duration = -1;
        UnitInfo oldInfo, newInfo;
        newInfo.free[PROMOTION_A] = targetFree != 0;
        newInfo.free[PROMOTION_B] = true;
        CvUnit from(oldInfo), dest(newInfo);
        if (sourceHeld) {
            from.setHasPromotion(PROMOTION_A, true);
            from.setPromotionExpireTurn(PROMOTION_A, prior[p]);
        }
        if (targetHeld)
            dest.setHasPromotion(PROMOTION_A, true);
        dest.setHasPromotion(PROMOTION_B, true);
        dest.setHasPromotion(PROMOTION_C, true);
        dest.convert(&from);
        bool const held = sourceHeld || targetFree;
        int const deadline = sourceHeld ? prior[p] :
                targetFree ? scheduled(105, durations[d], speeds[s]) : 0;
        if (dest.isHasPromotion(PROMOTION_A) != held ||
                dest.getPromotionExpireTurn(PROMOTION_A) != deadline) {
            ++mismatches;
            if (!sourceHeld)
                ++controls;
        }
        assert(dest.isHasPromotion(PROMOTION_B));
        assert(dest.getPromotionExpireTurn(PROMOTION_B) == scheduled(105, 5, speeds[s]));
        // Existing baseline conversion removes a target-only non-type-free
        // promotion. This correction does not change that held-state policy.
        assert(!dest.isHasPromotion(PROMOTION_C));
        assert(dest.getPromotionExpireTurn(PROMOTION_C) == 0);
        // A due or overdue carried promotion still expires on the ordinary pass.
        dest.doExpireTempPromotions();
        if (!EXPECT_ORIGINAL && held && deadline > 0 && deadline <= GC.game.turn) {
            assert(!dest.isHasPromotion(PROMOTION_A));
            assert(dest.getPromotionExpireTurn(PROMOTION_A) == 0);
        }
        if (!EXPECT_ORIGINAL && held && (deadline <= 0 || deadline > GC.game.turn))
            assert(dest.isHasPromotion(PROMOTION_A));
        ++cases;
    }
    std::cout << cases << " conversion cases: " << mismatches
              << " deadline mismatches, " << controls << " non-carried mismatches" << std::endl;
    assert(controls == 0);
    if (EXPECT_ORIGINAL)
        assert(mismatches == 216);
    else
        assert(mismatches == 0);
}
'''

body = STUB.replace("PROMOTION_GUARD", guard).replace("PROMOTION_TIMING", timing)
body = body.replace("CONVERSION_LOOP", promotion_loop).replace("EXPIRY", expire)
body = body.replace("@DEADLINE_HELPER@", deadline)
body += CHECK.replace("EXPECT_ORIGINAL", "true" if args.expect_original else "false")

with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / "convert.cpp"
    program = Path(temp) / "convert-check"
    path.write_text(body)
    opts = ["-std=c++03", "-fno-exceptions", "-Wall", "-Wextra", "-Werror", "-pedantic-errors"]
    if os.environ.get("EXPIRY_CONVERT_SANITIZE", "1") != "0":
        opts += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"]
    subprocess.run([os.environ.get("CXX", "g++"), *opts, str(path), "-o", str(program)],
                   check=True)
    subprocess.run([str(program)], env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"},
                   check=True)
