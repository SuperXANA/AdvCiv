"""Exercise the production religion-founding score before whole-tech modifiers."""

from pathlib import Path
import os
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PRIOR = "c0cf6c632348b32ec9040c632c5e8d0a4cc63c37"
SOURCE = "CvGameCoreDLL/CvPlayerAI.cpp"


# <XANA 12-07-2026: ChatGPT exercise the Hated Religion research penalty>
def scoring_loop(source):
    function = source.index("int CvPlayerAI::AI_techReligionValue(")
    start = source.index("\tint iReligionValue = 0;", function)
    end = source.index("\tif (iReligionValue <= 0)", start)
    return source[start:end]


previous = subprocess.check_output(
    ["git", "show", f"{PRIOR}:{SOURCE}"], cwd=ROOT
).decode("latin1")
current = (ROOT / SOURCE).read_text(encoding="latin1")

fixture = r"""
#include <cassert>
#include <cstring>
#include <iostream>
#include <vector>

enum TechTypes { NO_TECH = -1, TECH_TARGET, TECH_OTHER };
enum ReligionTypes { NO_RELIGION = -1, RELIGION_A, RELIGION_B, RELIGION_COUNT };
enum { GAMEOPTION_PICK_RELIGION, FLAVOR_RELIGION };

#define FOR_EACH_ENUM(Name) for (ReligionTypes eLoopReligion = RELIGION_A; \
    eLoopReligion < RELIGION_COUNT; eLoopReligion = ReligionTypes(eLoopReligion + 1))
#define FOR_EACH_ENUM2(Name, index) for (ReligionTypes index = RELIGION_A; \
    index < RELIGION_COUNT; index = ReligionTypes(index + 1))

struct CvTechInfo {
    int getNumOrTechPrereqs() const { return 0; }
    int getNumAndTechPrereqs() const { return 0; }
    TechTypes getPrereqOrTechs(int) const { return NO_TECH; }
    TechTypes getPrereqAndTechs(int) const { return NO_TECH; }
};

struct ReligionInfo {
    TechTypes tech;
    TechTypes getTechPrereq() const { return tech; }
};

struct Game {
    bool taken[RELIGION_COUNT];
    bool pickReligion;
    bool isReligionSlotTaken(ReligionTypes eReligion) const { return taken[eReligion]; }
    bool isOption(int) const { return pickReligion; }
};

struct Globals {
    ReligionInfo religions[RELIGION_COUNT];
    Game game;
    ReligionInfo const& getInfo(ReligionTypes eReligion) const { return religions[eReligion]; }
    Game const& getGame() const { return game; }
} GC;

struct Team {
    bool isHasTech(TechTypes) const { return false; }
};

Team GET_TEAM(int) { return Team(); }

struct Random {
    std::vector<int> bounds;
    int get(int iBound, const char* szLabel) {
        assert(std::strcmp(szLabel, "AI Research Religion") == 0);
        bounds.push_back(iBound);
        return iBound / 3;
    }
};

struct Player {
    int getTeam() const { return 0; }
    int countHolyCities() const { return 0; }
    int AI_getFlavorValue(int) const { return 1; }

    int previous(TechTypes eTech, ReligionTypes eFavoriteReligion,
        ReligionTypes eHateReligion, int iRaceModifier, bool bRandomize,
        Random& kRand, int& iRandomMax) const
    {
        CvTechInfo kTech;
        @PREVIOUS@
        assert(iPotentialReligions == 0);
        assert(iAvailableReligions == !GC.game.taken[RELIGION_A] + !GC.game.taken[RELIGION_B]);
        return iReligionValue;
    }

    int current(TechTypes eTech, ReligionTypes eFavoriteReligion,
        ReligionTypes eHateReligion, int iRaceModifier, bool bRandomize,
        Random& kRand, int& iRandomMax) const
    {
        CvTechInfo kTech;
        @CURRENT@
        assert(iPotentialReligions == 0);
        assert(iAvailableReligions == !GC.game.taken[RELIGION_A] + !GC.game.taken[RELIGION_B]);
        return iReligionValue;
    }
};

void check(int iExpected, int iPrior, ReligionTypes eHate, bool bRandomize = false,
    ReligionTypes eFavorite = NO_RELIGION, int iRaceModifier = 0,
    int iFirstDraw = 0, int iSecondDraw = 0)
{
    Player player;
    Random priorRandom, currentRandom;
    int iPriorRandomMax = 11, iCurrentRandomMax = 11;
    assert(player.previous(TECH_TARGET, eFavorite, eHate, iRaceModifier,
        bRandomize, priorRandom, iPriorRandomMax) == iPrior);
    assert(player.current(TECH_TARGET, eFavorite, eHate, iRaceModifier,
        bRandomize, currentRandom, iCurrentRandomMax) == iExpected);
    std::vector<int> expectedBounds;
    if (iFirstDraw > 0)
        expectedBounds.push_back(iFirstDraw);
    if (iSecondDraw > 0)
        expectedBounds.push_back(iSecondDraw);
    assert(priorRandom.bounds == expectedBounds);
    assert(currentRandom.bounds == expectedBounds);
    assert(iPriorRandomMax == 11 + iFirstDraw + iSecondDraw);
    assert(iCurrentRandomMax == iPriorRandomMax);
}

int main()
{
    GC.religions[RELIGION_A].tech = TECH_TARGET;
    GC.religions[RELIGION_B].tech = TECH_OTHER;
    check(100, 33, RELIGION_B);
    check(100, 100, NO_RELIGION);
    check(33, 33, RELIGION_A);
    check(88, 29, RELIGION_B, true, NO_RELIGION, 0, 72);
    check(29, 29, RELIGION_A, true, NO_RELIGION, 0, 72);

    GC.religions[RELIGION_B].tech = TECH_TARGET;
    GC.game.taken[RELIGION_B] = true;
    check(100, 33, RELIGION_B);
    GC.game.taken[RELIGION_B] = false;
    check(133, 66, RELIGION_B);
    check(133, 133, RELIGION_A);
    check(200, 200, NO_RELIGION);
    check(117, 58, RELIGION_B, true, NO_RELIGION, 0, 72, 72);
    check(117, 117, RELIGION_A, true, NO_RELIGION, 0, 72, 72);
    check(190, 190, RELIGION_A, false, NO_RELIGION, 40);
    check(190, 95, RELIGION_B, false, NO_RELIGION, 40);
    check(114, 74, RELIGION_B, false, RELIGION_B);
    check(184, 74, RELIGION_B, false, RELIGION_A);
    check(162, 65, RELIGION_B, true, RELIGION_A, 0, 119, 43);

    GC.game.pickReligion = true;
    check(133, 66, RELIGION_B, false, RELIGION_A);
    GC.game.taken[RELIGION_A] = true;
    GC.game.taken[RELIGION_B] = true;
    check(0, 0, RELIGION_B, true);

    std::cout << "18 production scoring scenarios passed with unchanged RNG calls.\n";
}
"""

fixture = fixture.replace("@PREVIOUS@", scoring_loop(previous))
fixture = fixture.replace("@CURRENT@", scoring_loop(current))
with tempfile.TemporaryDirectory(prefix="hated-religion-tech-") as temp:
    source = Path(temp) / "check.cpp"
    executable = source.with_suffix("")
    source.write_text(fixture)
    subprocess.run(
        [
            os.environ.get("CXX", "c++"), "-std=c++03", "-Wall", "-Wextra", "-Werror",
            "-pedantic", "-fno-exceptions", "-fsanitize=address,undefined",
            "-fno-pie", "-no-pie", str(source), "-o", str(executable),
        ],
        check=True,
    )
    subprocess.run(
        [str(executable)], check=True,
        env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "UBSAN_OPTIONS": "halt_on_error=1"},
    )
# </XANA 12-07-2026: ChatGPT exercise the Hated Religion research penalty>
