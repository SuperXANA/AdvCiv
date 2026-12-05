"""Exercise actual World Fade cache code and lifecycle call sites with engine stand-ins."""

import argparse
from pathlib import Path
import subprocess
import tempfile


def definition(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    for end in range(opening + 1, len(source)):
        depth += (source[end] == "{") - (source[end] == "}")
        if depth == 0:
            return source[start:end + 1]
    raise ValueError("unclosed definition " + signature)


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[2])
parser.add_argument("--expect-original", action="store_true")
args = parser.parse_args()
player, game = [(args.root / "CvGameCoreDLL" / name).read_text(encoding="utf-8")
                for name in ("CvPlayer.cpp", "CvGame.cpp")]
reset = definition(player, "void CvPlayer::reset(PlayerTypes eID")
reset_blocks = [block.strip() for block in reset.split(
    "// XANA: 09-12-2026 Fantasy Gameplay Mechanics Configuration")[1::2]]
reset_blocks = ["if (!bConstructorCall && getID() != NO_PLAYER) {\n" + block + "\n}"
                if block == "updateGameplayMechanicCache();" else
                "if (!bConstructorCall) {\n" + block + "\n}"
                if block.startswith("m_aaiBonusYieldChanges.reset()") else block
                for block in reset_blocks]
init = definition(player, "bool CvPlayer::initOtherData()")
init = init[:init.index("changePersonalityType();")] + "return true;\n}"
on_read = definition(game, "void CvGame::onAllGameDataRead()")
on_read = on_read.split("// <advc.250a>")[0] + "}"
counts = on_read.index("// <advc.opt> Savegame compatibility (uiFlag<4)")
counts_end = on_read.index("// </advc.opt>", counts) + len("// </advc.opt>")
on_read = on_read[:counts] + on_read[counts_end:]
for sig, call in [
    ("void CvPlayer::init(PlayerTypes", "initOtherData()"),
    ("void CvPlayer::initInGame(PlayerTypes", "initOtherData()"),
    ("void CvPlayer::read(FDataStreamBase*", "reset();"),
]:
    d = definition(player, sig)
    assert call in d
    if call == "initOtherData()":
        assert d.index("reset(eID);") < d.index(call)
assert "m_eID" in definition(player, "void CvPlayer::read(FDataStreamBase*")
cache = "\n\n".join(definition(player, sig) for sig in (
    "void CvPlayer::updateGameplayMechanicCache()", "bool CvPlayer::isGameplayMechanicValid(",
    "void CvPlayer::initGameplayMechanicCache()", "void CvPlayer::resetGameplayMechanicCache()",
))


test = r"""
#include <cstdlib>
#include <cstdio>

enum { MAX_PLAYERS = 4, NO_PLAYER = -1 };
typedef int PlayerTypes;
enum SlotStatus { SS_CLOSED, SS_TAKEN, SS_COMPUTER };
enum LeaderHeadTypes { NO_LEADER = -1, FIRST_LEADER, SECOND_LEADER, NUM_LEADERS };
enum CivilizationTypes { NO_CIVILIZATION = -1, FIRST_CIV, SECOND_CIV, NUM_CIVS };
enum GameplayMechanicTypes { NO_GAMEPLAY_MECHANIC = -1, MECHANIC0, MECHANIC1, MECHANIC2 };
enum YieldChangeLocationTypes { NO_YIELD_CHANGE_LOCATION = -1, INLAND_ONLY, RIVERSIDE_ONLY,
                                NUM_YIELD_CHANGE_LOCATION_TYPES };
enum YieldTypes { YIELD_FOOD, YIELD_PRODUCTION, YIELD_COMMERCE };
enum TerrainTypes { NO_TERRAIN = -1, TERRAIN };
enum BonusTypes { BONUS };
enum FeatureTypes { FEATURE };

template <class T> T safeIntCast(int value) { return static_cast<T>(value); }
#define FErrorMsg(msg) do { std::fputs(msg, stderr); std::abort(); } while (0)
#define FOR_EACH_ENUM(Kind) \
    for (Kind##Types eLoop##Kind = static_cast<Kind##Types>(0); eLoop##Kind < GC.count##Kind(); \
         eLoop##Kind = static_cast<Kind##Types>(eLoop##Kind + 1))

struct CvGameplayMechanicInfo {
    LeaderHeadTypes leader;
    CivilizationTypes civilization;
    bool fallow;
    int base;
    LeaderHeadTypes getLeaderType() const { return leader; }
    CivilizationTypes getCivilizationType() const { return civilization; }
    bool isNoFoodPopulationGrowth() const { return fallow; }
    int getBonusYieldChangesSize() const { return 1; }
    bool isBonusHasYieldChanges(int) const { return true; }
    BonusTypes getYieldChangeBonusType(int) const { return BONUS; }
    int getBonusYieldChanges(int, int yield) const { return base + yield; }
    int getTerrainYieldChangesSize() const { return 2; }
    bool isTerrainHasYieldChanges(int i, YieldChangeLocationTypes loc) const { return i == loc; }
    TerrainTypes getYieldChangeTerrainType(int, YieldChangeLocationTypes) const { return TERRAIN; }
    int getTerrainYieldChanges(int, int yield, YieldChangeLocationTypes loc) const
    { return loc == INLAND_ONLY ? base + yield + 10 : -base - yield - 20; }
    int getFeatureYieldChangesSize() const { return 1; }
    bool isFeatureHasYieldChanges(int) const { return true; }
    FeatureTypes getYieldChangeFeatureType(int) const { return FEATURE; }
    int getFeatureYieldChanges(int, int yield) const { return base + yield + 30; }
};

struct Globals {
    CvGameplayMechanicInfo mechanics[3];
    int count;
    int identityLookups;
    int mechanicLookups;
    bool agentCacheReady;
    bool everAliveCache[MAX_PLAYERS];
    SlotStatus slots[MAX_PLAYERS];
    LeaderHeadTypes leaders[MAX_PLAYERS];
    CivilizationTypes civilizations[MAX_PLAYERS];
    int countYield() const { return 3; }
    int countGameplayMechanic() const { return count; }
    int getNumLeaderHeadInfos() const { return NUM_LEADERS; }
    int getNumCivilizationInfos() const { return NUM_CIVS; }
    CvGameplayMechanicInfo& getInfo(int i) { ++mechanicLookups; return mechanics[i]; }
    Globals& getInitCore() { return *this; }
    Globals& getAgents() { return *this; }
    void gameStart(bool fromSave);
    SlotStatus getSlotStatus(PlayerTypes id) const { return slots[id]; }
} GC;

struct Map {
    int yields[3];
    Map() { reset(); }
    void reset() { for (int i = 0; i < 3; ++i) yields[i] = 0; }
    void add(int, int yield, short value) { yields[yield] += value; }
};

struct CvPlayer {
    CvPlayer() : id(NO_PLAYER), m_bNoFoodPopulationGrowth(false), alive(false), everAlive(false), aliveFood(0) {}
    PlayerTypes id;
    bool m_bNoFoodPopulationGrowth, alive, everAlive;
    int aliveFood;
    Map m_aaiBonusYieldChanges, m_aaiTerrainYieldChanges, m_aaiTerrainRiverYieldChanges, m_aaiFeatureYieldChanges;
    PlayerTypes getID() const { return id; }
    LeaderHeadTypes getLeaderType() const
    { ++GC.identityLookups; return id >= 0 && id < MAX_PLAYERS ? GC.leaders[id] : NO_LEADER; }
    CivilizationTypes getCivilizationType() const
    { ++GC.identityLookups; return id >= 0 && id < MAX_PLAYERS ? GC.civilizations[id] : NO_CIVILIZATION; }
    void initAlerts() {}
    void setAlive(bool value) { alive = value; everAlive |= value; aliveFood = m_aaiBonusYieldChanges.yields[0]; }
    bool initOtherData();
    void reset(PlayerTypes playerId, bool bConstructorCall = false) {
        (void)bConstructorCall;
        id = playerId;
        alive = false;
        @RESET@
    }
    void init(PlayerTypes playerId) { reset(playerId); initOtherData(); }
    void initInGame(PlayerTypes playerId) { reset(playerId); initOtherData(); }
    void read(PlayerTypes playerId, bool wasAlive, bool wasEverAlive)
    { reset(NO_PLAYER); id = playerId; alive = wasAlive; everAlive = wasEverAlive; }
    void updateGameplayMechanicCache();
    void resetGameplayMechanicCache();
    void initGameplayMechanicCache();
    bool isGameplayMechanicValid(GameplayMechanicTypes eMechanic) const;
    bool hasProfile(int sum, int count, bool fallow) const {
        for (int y = 0; y < 3; ++y) {
            if (m_aaiBonusYieldChanges.yields[y] != sum + count * y ||
                m_aaiTerrainYieldChanges.yields[y] != sum + count * (10 + y) ||
                m_aaiTerrainRiverYieldChanges.yields[y] != -sum - count * (20 + y) ||
                m_aaiFeatureYieldChanges.yields[y] != sum + count * (30 + y))
                return false;
        }
        return m_bNoFoodPopulationGrowth == fallow;
    }
};

CvPlayer players[MAX_PLAYERS];
void Globals::gameStart(bool fromSave)
{
    for (int i = 0; i < MAX_PLAYERS; ++i)
        everAliveCache[i] = players[i].everAlive;
    agentCacheReady = fromSave;
}

enum { EVER_ALIVE };
template <int Mode> struct PlayerIter {
    int pos;
    PlayerIter() : pos(0) {
        if (!GC.agentCacheReady) std::abort();
        find();
    }
    void find() { while (pos < MAX_PLAYERS && !GC.everAliveCache[pos]) ++pos; }
    bool hasNext() const { return pos < MAX_PLAYERS; }
    void operator++() { ++pos; find(); }
    CvPlayer* operator->() { return &players[pos]; }
};

struct CvGame { void onAllGameDataRead(); };
@CACHE@
@INIT@
@READ@

int failures = 0, cases = 0;
void check(bool success, char const* name)
{
    ++cases;
    if (!success) {
        ++failures;
        std::printf("failed: %s\n", name);
    }
}

int main()
{
    CvGameplayMechanicInfo const wildcard = {NO_LEADER, NO_CIVILIZATION, false, 1};
    CvGameplayMechanicInfo const specific = {FIRST_LEADER, FIRST_CIV, true, 5};
    CvGameplayMechanicInfo const other = {SECOND_LEADER, SECOND_CIV, false, -3};
    GC.count = 3;
    GC.mechanics[0] = wildcard; GC.mechanics[1] = specific; GC.mechanics[2] = other;
    GC.slots[0] = SS_TAKEN; GC.slots[1] = SS_COMPUTER; GC.slots[2] = SS_CLOSED; GC.slots[3] = SS_CLOSED;
    GC.leaders[0] = FIRST_LEADER; GC.civilizations[0] = FIRST_CIV;
    GC.leaders[1] = SECOND_LEADER; GC.civilizations[1] = SECOND_CIV;
    GC.leaders[2] = FIRST_LEADER; GC.civilizations[2] = FIRST_CIV;
    GC.leaders[3] = SECOND_LEADER; GC.civilizations[3] = SECOND_CIV;

    players[0].init(0);
    check(players[0].hasProfile(6, 2, true), "fresh matching plus wildcard");
    check(players[0].aliveFood == 6, "fresh before alive notification");
    players[1].initInGame(1);
    check(players[1].hasProfile(-2, 2, false), "late new identity");
    check(players[1].aliveFood == -2, "late before alive notification");
    players[2].init(2);
    check(players[2].hasProfile(0, 0, false) && !players[2].alive, "closed slot");

    int before = GC.mechanicLookups;
    players[0].reset(0);
    check(players[0].hasProfile(0, 0, false), "explicit reset clears only");
    check(GC.mechanicLookups == before, "reset does not resolve profiles");
    GC.gameStart(true); // Simulate loading over a different previous cached sequence.
    players[0].read(0, true, true);
    players[1].read(1, true, true);
    players[2].read(2, false, false);
    players[3].read(3, false, true);
    check(!GC.everAliveCache[3], "old sequence excludes newly restored dormant player");
    check(players[0].hasProfile(0, 0, false), "pre-load-hook cache empty");
    CvGame game;
    game.onAllGameDataRead();
    check(players[0].hasProfile(6, 2, true), "postload original identity");
    check(players[1].hasProfile(-2, 2, false), "postload second identity");
    check(players[2].hasProfile(0, 0, false), "postload never alive");
    check(players[3].hasProfile(-2, 2, false) && !players[3].alive, "postload eligible defeated player");
    players[3].setAlive(true);
    check(players[3].aliveFood == -2, "reactivation retains profile without reset");
    game.onAllGameDataRead();
    check(players[0].hasProfile(6, 2, true), "repeated postload does not accumulate");

    CvPlayer temporary;
    before = GC.identityLookups;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false) && GC.identityLookups == before, "NO_PLAYER");
    temporary.id = MAX_PLAYERS;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false) && GC.identityLookups == before, "one-past player");
    temporary.id = 0;
    GC.leaders[0] = NO_LEADER;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false), "unassigned leader is not wildcard");
    GC.leaders[0] = NUM_LEADERS;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false), "one-past leader");
    GC.leaders[0] = FIRST_LEADER;
    GC.civilizations[0] = NO_CIVILIZATION;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false), "unassigned civilization is not wildcard");
    GC.civilizations[0] = NUM_CIVS;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false), "one-past civilization");
    GC.civilizations[0] = FIRST_CIV;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(6, 2, true), "valid identity after invalid");
    GC.count = 0;
    temporary.updateGameplayMechanicCache();
    check(temporary.hasProfile(0, 0, false), "no records clears stale data");

    std::printf("%d cases, %d failures\n", cases, failures);
    return failures ? 1 : 0;
}
"""
test = (test.replace("@RESET@", "\n".join(reset_blocks)).replace("@INIT@", init)
        .replace("@READ@", on_read).replace("@CACHE@", cache))
with tempfile.TemporaryDirectory(prefix="world-fade-cache-") as tmp:
    cpp = Path(tmp) / "test.cpp"
    binary = Path(tmp) / "test"
    cpp.write_text(test, encoding="utf-8")
    subprocess.run(
        ["g++", "-std=c++03", "-fno-exceptions", "-pedantic-errors", "-Wall", "-Wextra",
         "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", str(cpp), "-o", str(binary)],
        check=True,
    )
    run = subprocess.run([str(binary)], text=True, stdout=subprocess.PIPE)
    print(run.stdout, end="")
    if args.expect_original:
        for name in ("fresh matching plus wildcard", "late new identity", "postload original identity",
                     "unassigned leader is not wildcard", "reset does not resolve profiles"):
            assert "failed: " + name + "\n" in run.stdout
    if run.returncode != int(args.expect_original):
        raise SystemExit("unexpected cache-test exit status " + str(run.returncode))
