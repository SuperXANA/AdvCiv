#!/usr/bin/env python3
"""C++03 host test of the archive file.

XANA: 12-21-2026 The archive file (Claude)

Compiles the production CvDatabaseManager (with CvArchiveDatabaseSchema.h),
CvSQLCommand, CvSQLStructs and the SQLite wrappers as the DLL has them,
against the Civ stubs of tests/test_sqlite_net_command.py and the bundled
SQLite 3.55.0, with the functions of CvGame.cpp that record a game (cut out
as in tests/test_sqlite_savegame.py), and checks on real files in its
temporary folder:

- CvDatabaseManager::archiveGame: a new file, a second game, the same game
  again (not a byte changes), a file of 0 bytes, the same game in two files,
  a second chance, and that the first record of a game stays;
- what the file holds of a game, column by column, for a game that the
  game's own functions have recorded, and for savegames of the DLL before
  this one, with rows from after the ending left out;
- every file that is left alone, byte for byte, with its reason: text, a
  short or zeroed file, WAL, UTF-16, another program's database, a table
  Game that is not the archive's, a damaged page, a game without its ending,
  an incomplete game, a row that the file's tables refuse or drop;
- a trigger and a view in the file that do not run, a database browser's
  ANALYZE, and a file of a later archive version;
- archive v1 upgraded in the transaction that writes a new game, rollback
  on failure, mixed v1/v2 records and tampering with each defeat marker;
- XANA: 01-01-2027 (Claude) the Match, a third label, which archive version 3
  adds to table Game: copied from the game, outside the record hash, a file
  of version 2 upgraded in the write of a game, and a second binary, built
  here as a DLL that knows archive version 2 only, which writes into a file
  of version 3 and whose own file this DLL upgrades;
- ANOTHER PROCESS that holds the write lock, an exclusive lock or a read
  transaction; two processes that write at once; a writer that is killed in
  the middle of its write;
- one call after another in which a different allocation of SQLite fails;
- the one event of a call: its text for the log and for the screen, news or
  a problem, SQLite's code; and that the game's image, command counter and
  digest are what they were;
- the record hash: two fixed games whose hashes are spelled out here and
  computed three times (the DLL's routine, the test's own 64-bit arithmetic,
  and Python with its own SQLite and whole numbers), every covered cell of
  every table changed, rows deleted and added, NULL beside 0 beside an empty
  text, the bounds;
- static rules for CvArchiveDatabaseSchema.h and for the text of the block
  in CvDatabaseManager.cpp;
- XANA: 12-21-2026 (Claude) the three queries that docs/SQLiteGameDatabase.md
  gives for a database browser ("What a new game would receive"): taken out
  of the docs as they stand and run, with Python's own SQLite, on a file of
  thirteen known games that archiveGame has written (every number against
  values worked out by hand below) and on the file of 100 games (each in
  under a second).

This is not a Civ4 DLL build and not an in-game test: MSVC 7.1 compiled this
code in Buildkite #47, and Windows' file layer ran it in the game's fourth
run (docs/SQLiteGameDatabase.md), for two endings. The calls of
archiveGame at a game's ending and when an ended game is loaded
(CvGame::archiveRecord, CvGame::archiveIfEnded) are tested in
tests/test_sqlite_savegame.py; here their switch is off, and every call
is the test's own.

Run from the repository root: python3 tests/test_sqlite_archive.py
SQLITE_TEST_LIBRARY may name a prebuilt SQLite 3.55.0 static library.
SQLITE_TEST_SANITIZE=1 adds ASan and UBSan.
"""
import hashlib, os, pathlib, re, shutil, sqlite3, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
DLL=ROOT/'CvGameCoreDLL'
# Two fixed games, as rows written straight into the archive's tables (plain
# ASCII; char() makes the letters beyond it: 2, 3 and 4 bytes of UTF-8).
# Game 1 has nothing but its row; game 2 has a row in every table, NULL
# beside 0 beside ''. Their record hashes, spelled out: a change to the
# recipe, to the list of columns or to these rows changes them.
FIXED_GAMES=[
 "INSERT INTO main.Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC) VALUES (1, '0123456789abcdef', 'AdvCiv.types.1', 0, 100, 'RETIRED', 0, 1, 3, '2026-12-21 00:00:00');",
 "INSERT INTO main.Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, szVictoryKey, bExtended, iSessions, iModID, szModName, szSeries, szSeason, szHandicapKey, szAIHandicapKey, szWorldSizeKey, szClimateKey, szSeaLevelKey, szStartEraKey, szGameSpeedKey, szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart, iGameSchemaVersion, szArchivedUTC) VALUES (2, 'fedcba9876543210', 'AdvCiv.types.1', 0, 210, 'VICTORY', 'VICTORY_CONQUEST', 1, 2, 14223, 'Test Mod', 'NONE', 'NONE', 'HANDICAP_NOBLE', 'HANDICAP_NOBLE', 'WORLDSIZE_SMALL', 'CLIMATE_TEMPERATE', 'SEALEVEL_MEDIUM', 'ERA_ANCIENT', 'GAMESPEED_NORMAL', 'CALENDAR_DEFAULT', -4000, 'Fractal.py', 84, 52, 0, 0, 1, 2, 3, '2026-12-21 00:00:00');",
 "INSERT INTO main.GameOption (iArchiveID, iOptionID, szOptionKey) VALUES (2, 0, 'GAMEOPTION_AGGRESSIVE_AI'), (2, 1, 'GAMEOPTION_NO_EVENTS');",
 "INSERT INTO main.GameVictory (iArchiveID, iVictoryID, szVictoryKey) VALUES (2, 0, 'VICTORY_CONQUEST');",
 "INSERT INTO main.SchemaUpgrade (iArchiveID, iToVersion, iFromVersion, iTurn) VALUES (2, 3, 2, 150);",
 "INSERT INTO main.Participant (iArchiveID, iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iParentParticipantID, iGeneration, iTurnJoined, szLeaderName, szCivName, iScore, bAlive, iTeamLeaderParticipantID, bAutoPlay) VALUES (2, 0, 0, 'LEADER_ELIZABETH', 'CIVILIZATION_ENGLAND', 1, NULL, 0, 0, char(201) || 'lisabeth ' || char(27611) || ' ' || char(120120), 'Angleterre', 1234, 1, 0, 1), (2, 1, 1, 'LEADER_PERICLES', 'CIVILIZATION_GREECE', 0, NULL, 0, 0, NULL, NULL, 0, 0, NULL, NULL), (2, 2, 1, 'LEADER_BOUDICA', 'CIVILIZATION_CELT', 0, 0, 1, 120, '', 'Gr' || char(232) || 'ce', 77, 1, 2, 0);",
 "UPDATE main.Game SET iWinnerParticipantID = 0 WHERE iArchiveID = 2;",
 "INSERT INTO main.ParticipantPersonality (iArchiveID, iPersonalityID, iParticipantID, iTurn, iWarsBefore, szLeaderKey, szPersonalityKey) VALUES (2, 0, 0, 0, 0, 'LEADER_ELIZABETH', 'LEADER_ELIZABETH'), (2, 1, 1, 0, 0, 'LEADER_PERICLES', NULL), (2, 2, 2, 120, 1, 'LEADER_BOUDICA', 'LEADER_BRENNUS');",
 "INSERT INTO main.ParticipantControl (iArchiveID, iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey) VALUES (2, 0, 0, 0, 0, 'HUMAN'), (2, 1, 0, 200, 2, 'AUTOPLAY');",
 "INSERT INTO main.Contact (iArchiveID, iParticipantID, iOtherParticipantID, iTurn, bInheritedWar) VALUES (2, 0, 1, 5, 0), (2, 0, 2, 120, 1), (2, 1, 2, 121, 0);",
 "INSERT INTO main.War (iArchiveID, iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iAgainstParticipantID, iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, iAgainstPersonalityID, iEndTurn, szEndKey, iLoserParticipantID) VALUES (2, 0, 30, 1, 0, 'DIRECT', 'TOTAL', NULL, -17, NULL, 0, -17, NULL, 1, 0, 60, 'PEACE', NULL), (2, 1, 130, 2, 1, 'HIRED', 'LIMITED', 0, 14, -2147483647, 1, 0, -2147483647, 2, NULL, NULL, NULL, NULL);",
 "INSERT INTO main.Elimination (iArchiveID, iEliminationID, iTurn, iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed) VALUES (2, 0, 200, 1, 'CONQUERED', 2, 345, 1);"]
FIXED_HASH_1='c923c2e4fca59342'
FIXED_HASH_2='1562c61b86b76980'
# The columns that the record hash leaves out: six of archive version 1, and XANA: 01-01-2027 (Claude) szMatch, the third
# label, which archive version 3 adds to table Game
UNCOVERED=('iArchiveID','szArchivedUTC','szSeries','szSeason','szRecordHash','iRecordHashVersion','szMatch')
# XANA: 12-21-2026 The summary's queries for a database browser (Claude)
# The three queries of docs/SQLiteGameDatabase.md, "What a new game would
# receive: three queries for a database browser": each is a fenced sql block
# whose first line is the comment '-- archive query: ' and one of these names.
QUERY_NAMES=('leaders','pairs','endings')
# What each must give on the file "queries.sqlite", which testQueryGames (in
# the C++ part) writes through archiveGame: thirteen games, of which ten are
# in the queries' window (the newest ten of mod ID 14223 and ruleset key
# AdvCiv.types.1). Worked out by hand from the four shapes of game there;
# the comments say where each number comes from.
#   plain (6 games): A (a person's) and B. They meet. The person retires.
#     Scores at the ending: A 900, B 2100.
#   wars (2 games): A (a person's), B, C, D. All meet but A and D.
#     C on D, HIRED (A pays): -5 to C, no value for D; base -5. Peace.
#     B on C, DIRECT: 31 to B, -40 to C; base 30 and -41. C capitulates to B.
#     D on C, DIRECT, weighed against C's master B: 12 to D, -7 to B; base
#       the same. D on B follows (FOLLOWER), without a value.
#     B conquers D's last city: D dies, and loses its wars with C and with B.
#     A on B, DIRECT: no value for A (a person), -75 to B; base -70. Running.
#     B wins by conquest. Scores: A 900, B 2100, C 1500; D is dead.
#   auto (1 game): A (the human's, AI Auto Play runs it from the first turn
#     to the end); B, E and D (one team, led by B); C. A meets B and C, B
#     meets C. C's last city is ceded to B, and C dies. D dies with a city
#     left. A colony takes C's slot, again under the leader C (another
#     civilization; its score is still 0); it meets B and A.
#     A on the colony, DIRECT: 8 to A, -3 to the colony; base the same. Running.
#     The colony conquers A's last city, and B's team wins by domination
#     before the game has declared A dead. Scores: A 900, B 2100, E 1500,
#     the colony 0; the first C and D are dead.
#   old (1 game): a savegame as the DLL of schema version 2 left it (OLD_ROWS),
#     archived when it is loaded: A (a person's), B, C, D. No contacts, no
#     scores, no record of whom a war was weighed against.
#     B on C, DIRECT, 31 (peace); C on D, HIRED, -5 (D capitulates to C);
#     B on A, DIRECT, 12 (running). B wins by conquest.
# Not in the window: the oldest game (F, a person's, and A: the turn limit),
# a game of mod ID 14224 and a game whose ruleset key a hand has changed (in
# both, F conquers A, a person's, and the game ends in a defeat).
NAME={'LEADER_A':'Alexander','LEADER_B':'Bj\u00f6rn','LEADER_C':'\u79e6\u59cb\u7687','LEADER_D':'Dido \U0001f3b2','LEADER_E':'Elizabeth','LEADER_F':'Frederick'}
QUERY_LEADERS_COLUMNS=('szLeaderKey','szLeaderName','bHumanPlayed','iAppearances','iWins','iEliminations','iConquests','iScoreSum','iScoreCount',
 'iDeclaredDirect','iDeclaredHired','iDeclaredOther','iReceivedDirect','iReceivedHired','iReceivedOther','iWarsWon','iWarsLost',
 'iDeclarerUtilitySum','iDeclarerUtilityCount','iDeclarerBaseSum','iDeclarerBaseCount','iTargetUtilitySum','iTargetUtilityCount','iTargetBaseSum','iTargetBaseCount')
QUERY_LEADERS=[
 # A as a person's: 6 plain + 2 wars + old. Score 8 x 900 (old has none). It declares on B in each of the 2 wars games
 # (DIRECT, without a value) and receives B's DIRECT war in old.
 ('LEADER_A',NAME['LEADER_A'],1, 9,0,0,0, 7200,8, 2,0,0, 1,0,0, 0,0, None,0,None,0, None,0,None,0),
 # A under Auto Play (auto): its death is not confirmed (the game has it alive: its score counts); its war is worth 8.
 ('LEADER_A',NAME['LEADER_A'],0, 1,0,1,0, 900,1, 1,0,0, 0,0,0, 0,0, 8,1,8,1, None,0,None,0),
 # B: all 10 games; wins the 2 wars games, auto and old (there as the winner whom the game names: no team leaders
 # on record); conquers D twice (C's city in auto was ceded). Score 9 x 2100. Declares on C twice (31; base 30) and,
 # in old, on C and on A (31 and 12, no base). Receives A's DIRECT and D's FOLLOWER war, twice each. Wins against C
 # (capitulation) and D (elimination), twice each. Weighed against: by D (-7; base -7) and by A (-75; base -70), twice each.
 ('LEADER_B',NAME['LEADER_B'],0, 10,4,0,2, 18900,9, 4,0,0, 2,0,2, 4,0, 105,4,60,2, -164,4,-154,4),
 # C: 2 wars + auto (twice: the one that dies, and the colony) + old. One death (ceded: nobody's conquest); the colony
 # conquers A. Scores 2 x 1500 and the colony's 0, which counts (alive); none in old. Declares HIRED three times (-5 each;
 # a base in the 2 wars games). Receives B's and D's DIRECT wars twice each, B's in old, and A's in auto. Wins against D
 # three times (two eliminations, one capitulation), loses to B twice. Weighed against by B twice (-40; base -41) and by
 # A in auto (-3); in old nobody is named.
 ('LEADER_C',NAME['LEADER_C'],0, 5,0,1,1, 3000,3, 0,3,0, 6,0,0, 3,2, -15,3,-10,2, -83,3,-85,3),
 # D: 2 wars + auto + old. Dies in both wars games and in auto, where it is a dead member of the team that wins:
 # no win, no score. Declares on C (DIRECT, 12) and on B (FOLLOWER), twice each. Receives C's HIRED war three times.
 # Loses 5 wars. C's hired wars have no value for it.
 ('LEADER_D',NAME['LEADER_D'],0, 4,0,3,0, None,0, 2,0,2, 0,3,0, 0,5, 24,2,24,2, None,0,None,0),
 # E: auto only; a living member of the winner's team.
 ('LEADER_E',NAME['LEADER_E'],0, 1,1,0,0, 1500,1, 0,0,0, 0,0,0, 0,0, None,0,None,0, None,0,None,0)]
QUERY_PAIRS_COLUMNS=('szLeaderKeyA','szLeaderNameA','szLeaderKeyB','szLeaderNameB','iGamesTogether','iGamesMet','iWarsDirect','iWarsHired','iWarsOther',
 'iDeclarerUtilitySum','iDeclarerUtilityCount','iDeclarerBaseSum','iDeclarerBaseCount','iTargetUtilitySum','iTargetUtilityCount','iTargetBaseSum','iTargetBaseCount',
 'iCapitulations','iConquests')
_NONE=(None,0,None,0,None,0,None,0)
# By pair: games together, games met, wars DIRECT/HIRED/other, the eight utility cells, capitulations, conquests.
# Together: A and B in all 10; A, B, C and D in 2 wars + auto + old; E in auto only. Auto has C twice: one game.
# Met: in old nobody (no contact rows); in auto D and E are B's team mates and have no contact rows of their own.
_PAIRS={
 ('A','B'):(10,9, 2,0,0, None,0,None,0,-150,2,-140,2, 0,0),      # A declares in the 2 wars games: no value for A, -75 to B (base -70)
 ('A','C'):(4,3, 1,0,0, 8,1,8,1,-3,1,-3,1, 0,0),                 # auto: A meets both C (one game) and declares on the colony (8 and -3)
 ('A','D'):(4,0, 0,0,0)+_NONE+(0,0),                             # never met: not in the wars games, a team mate of B's in auto
 ('A','E'):(1,0, 0,0,0)+_NONE+(0,0),
 ('B','A'):(10,9, 1,0,0)+_NONE+(0,0),                            # old: B declares on A; whom it was weighed against is not on record
 ('B','C'):(4,3, 3,0,0, 62,2,60,2,-80,2,-82,2, 2,0),             # wars: B declares (31 and -40; base 30 and -41), C capitulates; old: a war
 ('B','D'):(4,2, 0,0,0)+_NONE+(0,2),                             # B conquers D in the 2 wars games
 ('B','E'):(1,0, 0,0,0)+_NONE+(0,0),
 ('C','A'):(4,3, 0,0,0)+_NONE+(0,1),                             # the colony conquers A in auto
 ('C','B'):(4,3, 0,0,0)+_NONE+(0,0),
 ('C','C'):(1,0, 0,0,0)+_NONE+(0,0),                             # auto: two participants of one game under one leader
 ('C','D'):(4,2, 0,3,0, -10,2,-10,2,None,0,None,0, 1,0),         # the hired wars: -5, no value for D (wars); old: D capitulates to C
 ('C','E'):(1,0, 0,0,0)+_NONE+(0,0),
 ('D','A'):(4,0, 0,0,0)+_NONE+(0,0),
 ('D','B'):(4,2, 0,0,2, 24,2,24,2,-14,2,-14,2, 0,0),             # the FOLLOWER wars; and D's war on C is weighed against B (12 and -7)
 ('D','C'):(4,2, 2,0,0)+_NONE+(0,0),                             # the DIRECT wars on the vassal: their values are in the row above
 ('D','E'):(1,0, 0,0,0)+_NONE+(0,0),
 ('E','A'):(1,0, 0,0,0)+_NONE+(0,0),('E','B'):(1,0, 0,0,0)+_NONE+(0,0),('E','C'):(1,0, 0,0,0)+_NONE+(0,0),('E','D'):(1,0, 0,0,0)+_NONE+(0,0)}
QUERY_PAIRS=[('LEADER_'+a,NAME['LEADER_'+a],'LEADER_'+b,NAME['LEADER_'+b])+_PAIRS[(a,b)] for (a,b) in sorted(_PAIRS)]
QUERY_ENDINGS_COLUMNS=('szEndKey','iGames')
QUERY_ENDINGS=[('RETIRED',6),('VICTORY',4)]
# The three lines of each query that choose its window, as the docs have them, and what stands in them: the
# values of this DLL (checked against the sources below) and the newest ten games.
QUERY_WINDOW=("  WHERE iModID = 14223 ","    AND szRulesetKey = 'AdvCiv.types.1' ","  LIMIT 10 ")
# Words that an SQLite of 2014 does not know (3.8.3 is the first with WITH: no window functions, FILTER, RETURNING,
# NULLS FIRST, TRUE and FALSE, RIGHT and FULL joins, iif, format, concat, string_agg, unixepoch, JSON, ->, IS DISTINCT
# FROM), and words that a statement which only reads does not have. In any spelling.
QUERY_FORBIDDEN=r'\b(OVER|FILTER|RETURNING|STRICT|MATERIALIZED|NULLS|TRUE|FALSE|RIGHT|FULL|iif|format|concat|concat_ws|string_agg|unixepoch|json\w*|INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER|ATTACH|DETACH|PRAGMA|VACUUM)\b|->|\bIS\s+(NOT\s+)?DISTINCT\b'
# XANA: 12-21-2026 The summary's queries for a database browser (Claude)
TEST=r'''
#include "CvGameCoreDLL.h"
#include "CvGame.h"
#define private public
#include "CvDatabaseManager.h"
#include "SQLiteConnection.h"
#include "CvSQLCommand.h"
#undef private
#include "CvDatabaseFwd.h"
#include "CvGameDatabaseSchema.h"
#include "CvArchiveDatabaseSchema.h"
#include <cassert>
#include <iostream>
#include <fstream>
#include <sstream>
#include <set>
#include <cstdio>
#include <unistd.h>      // (this test runs on the host only: other processes, files, a clock)
#include <sys/time.h>
#include <sys/stat.h>
#include <sys/wait.h>
CvDatabaseManager g_database; TestGlobals GC; unsigned long g_ulTestThread=1;
// What the stand-in for CvDatabaseManager::getLocationForFile hands out (see the
// driver), how often it was asked, and how often it was told to make the folders.
CvString testDatabasePath("archive.sqlite"); int g_iPathLookups=0; int g_iPathFolders=0;
static CvGame g_game; CvGame& TestGlobals::getGame()const { return g_game; }
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
int g_iFailedAsserts=0;
std::vector<CvPlayer> g_testPlayers;
CvTeam g_testTeams[MAX_TEAMS];
// Leaders and civilizations. In UTF-8 the second leader's name has a character
// of two bytes, the third's has three of three bytes, the fourth's one of four
// (two units here, as on Windows); the second civilization's has one of two.
static const char* const LEADERS[]={"LEADER_A","LEADER_B","LEADER_C","LEADER_D","LEADER_E","LEADER_F"};
static const char* const CIVS[]={"CIVILIZATION_A","CIVILIZATION_B","CIVILIZATION_C","CIVILIZATION_D","CIVILIZATION_E","CIVILIZATION_F"};
static const wchar_t NAME_1[]={'B','j',0xF6,'r','n',0};
static const wchar_t NAME_2[]={0x79E6,0x59CB,0x7687,0};
static const wchar_t NAME_3[]={'D','i','d','o',' ',static_cast<wchar_t>(0xD83C),static_cast<wchar_t>(0xDFB2),0};
static const wchar_t CIV_1[]={'N','o','r','v',0xE8,'g','e',0};
static const wchar_t* const LEADER_NAMES[]={L"Alexander",NAME_1,NAME_2,NAME_3,L"Elizabeth",L"Frederick"};
static const wchar_t* const CIV_NAMES[]={L"Greece",CIV_1,L"China",L"Carthage",L"England",L"Germany"};
static const int NUM_LEADERS=static_cast<int>(sizeof(LEADERS)/sizeof(LEADERS[0])),NUM_CIVS=static_cast<int>(sizeof(CIVS)/sizeof(CIVS[0]));
TestInfo TestGlobals::getInfo(LeaderHeadTypes e)const { assert(e>=0&&e<NUM_LEADERS);TestInfo i;i.m_szType=LEADERS[e];i.m_szName=LEADER_NAMES[e];return i; }
TestCivInfo TestGlobals::getInfo(CivilizationTypes e)const { assert(e>=0&&e<NUM_CIVS);TestCivInfo i;i.m_szType=CIVS[e];i.m_szName=L"the description of a civilization";i.m_szShortName=CIV_NAMES[e];return i; }
int TestGlobals::getNumLeaderHeadInfos()const { return NUM_LEADERS; }
int TestGlobals::getNumCivilizationInfos()const { return NUM_CIVS; }
static const char* g_handicapKeys[]={"HANDICAP_SETTLER","HANDICAP_NOBLE","HANDICAP_DEITY"};
static const char* g_worldKeys[]={"WORLDSIZE_DUEL","WORLDSIZE_STANDARD"};
static const char* g_climateKeys[]={"CLIMATE_TEMPERATE","CLIMATE_ARID"};
static const char* g_seaLevelKeys[]={"SEALEVEL_LOW","SEALEVEL_MEDIUM"};
static const char* g_eraKeys[]={"ERA_ANCIENT","ERA_CLASSICAL"};
static const char* g_speedKeys[]={"GAMESPEED_QUICK","GAMESPEED_NORMAL"};
static const char* g_calendarKeys[]={"CALENDAR_DEFAULT","CALENDAR_SEASONS"};
static const char* g_victoryKeys[]={"VICTORY_SCORE","VICTORY_TIME","VICTORY_CONQUEST","VICTORY_DOMINATION"};
static const char* g_optionKeys[NUM_GAMEOPTION_TYPES]={"GAMEOPTION_RISE_FALL","GAMEOPTION_AGGRESSIVE_AI","GAMEOPTION_NO_BARBARIANS","GAMEOPTION_RANDOM_PERSONALITIES","GAMEOPTION_NO_EVENTS"};
template<size_t N> static TestInfo keyInfo(const char* (&keys)[N],int e) { assert(e>=0&&e<static_cast<int>(N));TestInfo i;i.m_szType=keys[e];return i; }
TestInfo TestGlobals::getInfo(HandicapTypes e)const { return keyInfo(g_handicapKeys,e); }
TestInfo TestGlobals::getInfo(WorldSizeTypes e)const { return keyInfo(g_worldKeys,e); }
TestInfo TestGlobals::getInfo(ClimateTypes e)const { return keyInfo(g_climateKeys,e); }
TestInfo TestGlobals::getInfo(SeaLevelTypes e)const { return keyInfo(g_seaLevelKeys,e); }
TestInfo TestGlobals::getInfo(EraTypes e)const { return keyInfo(g_eraKeys,e); }
TestInfo TestGlobals::getInfo(GameSpeedTypes e)const { return keyInfo(g_speedKeys,e); }
TestInfo TestGlobals::getInfo(CalendarTypes e)const { return keyInfo(g_calendarKeys,e); }
TestInfo TestGlobals::getInfo(VictoryTypes e)const { return keyInfo(g_victoryKeys,e); }
TestInfo TestGlobals::getInfo(GameOptionTypes e)const { return keyInfo(g_optionKeys,e); }
int TestGlobals::getNumVictoryInfos()const { return static_cast<int>(sizeof(g_victoryKeys)/sizeof(g_victoryKeys[0])); }
static FILETIME g_clock={1000,2000};
void GetSystemTimeAsFileTime(FILETIME* pTime) { *pTime=g_clock; }
typedef std::string Bytes;
// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
// CvDatabaseManager::formatUTC against Python's calendar: the first and the last second of days around the ends of
// months, years, centuries and leap days, moments chosen at random, and what lies beyond the year 9999.
struct ClockCase { unsigned long uiHigh, uiLow; const char* szExpected; };
static const ClockCase CLOCK_CASES[]={
@CLOCK_CASES@
};
static void checkClock()
{
	int const n=static_cast<int>(sizeof(CLOCK_CASES)/sizeof(CLOCK_CASES[0]));
	for(int i=0;i<n;i++)
	{ char out[20];std::memset(out,'#',sizeof(out));CvDatabaseManager::formatUTC(CLOCK_CASES[i].uiHigh,CLOCK_CASES[i].uiLow,out);
	  if(out[19]!='\0'||std::strcmp(out,CLOCK_CASES[i].szExpected)!=0) { std::cerr<<"formatUTC("<<CLOCK_CASES[i].uiHigh<<", "<<CLOCK_CASES[i].uiLow<<"): expected "<<CLOCK_CASES[i].szExpected<<"\n";assert(false); } }
	std::printf("the archive's clock: %d moments as Python's calendar has them\n",n);
}
// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
static std::string g_self;                                         // this program, for the runs in a process of their own

// ---- helpers ------------------------------------------------------------
static sqlite3* raw() { return DB.m_sqlite->m_database; }
static void newGame() { bool ok=DB.reset()&&DB.isValid();assert(ok);(void)ok; }
static const std::string& lastLog() { assert(!gDLL->m_log.empty());return gDLL->m_log.back(); }
static void must(sqlite3* db,const std::string& sql) { char* e=NULL; if(sqlite3_exec(db,sql.c_str(),NULL,NULL,&e)!=SQLITE_OK) { std::fprintf(stderr,"SQL failed (%d): %s\n  %.600s\n",sqlite3_extended_errcode(db),e?e:"",sql.c_str()); std::abort(); } }
// All rows: columns joined by '|', rows by ';'. NULL as "-".
static std::string text(sqlite3* db,const std::string& sql)
{ sqlite3_stmt* s=NULL; std::string out; int rc=sqlite3_prepare_v2(db,sql.c_str(),-1,&s,NULL); if(rc!=SQLITE_OK) { std::fprintf(stderr,"prepare failed: %s\n  %.600s\n",sqlite3_errmsg(db),sql.c_str()); std::abort(); }
  bool first=true; while((rc=sqlite3_step(s))==SQLITE_ROW) { if(!first) out+=";"; first=false; for(int i=0;i<sqlite3_column_count(s);i++) { const unsigned char* t=sqlite3_column_text(s,i); if(i) out+="|"; out+=t?reinterpret_cast<const char*>(t):"-"; } }
  if(rc!=SQLITE_DONE) { std::fprintf(stderr,"step failed: %s\n  %.600s\n",sqlite3_errmsg(db),sql.c_str()); std::abort(); }
  sqlite3_finalize(s); return out; }
static std::string game(const std::string& sql) { return text(raw(),sql); }
static std::vector<std::string> split(const std::string& s,char c) { std::vector<std::string> v; std::string cur; for(size_t i=0;i<s.size();i++) { if(s[i]==c) { v.push_back(cur); cur.clear(); } else cur+=s[i]; } v.push_back(cur); return v; }
static sqlite3* open(const char* path) { sqlite3* db=NULL; int rc=sqlite3_open_v2(path,&db,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE,NULL); assert(rc==SQLITE_OK); (void)rc; return db; }
static void closeDb(sqlite3* db) { int rc=sqlite3_close(db); assert(rc==SQLITE_OK); (void)rc; }
// What a connection of its own finds in a file
static std::string in(const char* path,const std::string& sql) { sqlite3* db=open(path); std::string s=text(db,sql); closeDb(db); return s; }
static void change(const char* path,const std::string& sql) { sqlite3* db=open(path); must(db,sql); closeDb(db); }
static bool exists(const std::string& path) { return access(path.c_str(),F_OK)==0; }
static Bytes fileBytes(const std::string& path) { std::ifstream f(path.c_str(),std::ios::binary); assert(f.good()); std::ostringstream s; s<<f.rdbuf(); return s.str(); }
static void writeFile(const std::string& path,const Bytes& b) { std::ofstream f(path.c_str(),std::ios::binary|std::ios::trunc); f.write(b.data(),static_cast<std::streamsize>(b.size())); assert(f.good()); }
static std::string journalOf(const std::string& path) { return path+"-journal"; }
static void removeFile(const std::string& path) { std::remove(path.c_str()); std::remove(journalOf(path).c_str()); std::remove((path+"-wal").c_str()); std::remove((path+"-shm").c_str()); }
static double now() { timeval t; gettimeofday(&t,NULL); return static_cast<double>(t.tv_sec)+static_cast<double>(t.tv_usec)/1e6; }
static Bytes imageOf(sqlite3* db) { sqlite3_int64 n=0;unsigned char* p=sqlite3_serialize(db,"main",&n,0);assert(p!=NULL);Bytes s(reinterpret_cast<const char*>(p),static_cast<size_t>(n));sqlite3_free(p);return s; }
static unsigned fnv(const Bytes& b) { unsigned h=2166136261u; for(size_t i=0;i<b.size();i++) h=(h^static_cast<unsigned char>(b[i]))*16777619u; return h; }
static void put(Bytes& out,unsigned v) { out.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
// A savegame section as CvDatabaseManager::saveImage lays it out, and its load into a new game
static bool load(const Bytes& image,int commands=7,unsigned digest=7u)
{ Bytes s;put(s,static_cast<unsigned>(image.size()));put(s,fnv(image));put(s,static_cast<unsigned>(commands));put(s,digest);s+=image;
  newGame();FDataStreamBase stream(s);bool const ok=DB.loadImage(&stream);assert(stream.left()==0&&stream.m_iOverruns==0&&ok==DB.isValid());return ok; }
// The XML defines that the game finds
static void defineInt(const char* name,int value) { static char notText[]="NOT A TEXT";FVariable v;v.m_eType=FVARTYPE_INT;v.m_iValue=value;v.m_szValue=notText;GC.getDefinesVarSystem()->m_variables[name]=v; }
static std::map<std::string,std::string> g_defineTexts;
static void defineText(const char* name,const char* value) { std::string& s=g_defineTexts[name];s=value;FVariable v;v.m_eType=FVARTYPE_STRING;v.m_iValue=987654;v.m_szValue=const_cast<char*>(s.c_str());GC.getDefinesVarSystem()->m_variables[name]=v; }
static PlayerTypes P(int slot) { return static_cast<PlayerTypes>(slot); }
static TeamTypes T(int team) { return static_cast<TeamTypes>(team); }

// An archive file as the DLL makes one: the steps, and the two numbers in the header.
static void makeArchive(sqlite3* db,const char* from=NULL,const char* to=NULL,int version=SQL_ARCHIVE_SCHEMA_VERSION)
{ must(db,"BEGIN IMMEDIATE;");
  for(int i=0;i<ArchiveDatabaseSchema::iNumSteps;i++)
  { if(ArchiveDatabaseSchema::aSteps[i].iVersion>version) continue;
    std::string sql(ArchiveDatabaseSchema::aSteps[i].szSQL);
    // (a test can ask for a table that differs from the DLL's in one place)
    if(from!=NULL) { size_t const at=sql.find(from); if(at!=std::string::npos) sql.replace(at,std::strlen(from),to); }
    must(db,sql); }
  std::ostringstream s; s<<"PRAGMA main.application_id = "<<SQL_ARCHIVE_APPLICATION_ID<<"; PRAGMA main.user_version = "<<version<<"; COMMIT;"; must(db,s.str()); }
static std::string recordHash(sqlite3* db,int id,int version=1) { char h[17]; const char* why=NULL; bool ok=CvDatabaseManager::computeRecordHash(db,id,version,h,why); assert(ok==(why==NULL)&&(ok?std::strlen(h)==16:h[0]=='\0')); return ok?std::string(h):std::string("! ")+why; }
static std::string intact(sqlite3* db,int id) { const char* why=NULL; bool ok=CvDatabaseManager::isRecordIntact(db,id,why); assert(ok==(why==NULL)); return ok?"intact":why; }
static std::string intactIn(const char* path,int id) { sqlite3* db=open(path); std::string s=intact(db,id); closeDb(db); return s; }
// Every game of a file: its hash is the stored one. Returns how many games there are.
static int allIntact(const char* path)
{ sqlite3* db=open(path); std::vector<std::string> ids=split(text(db,"SELECT iArchiveID FROM main.Game ORDER BY iArchiveID;"),';'); int n=0;
  for(size_t i=0;i<ids.size();i++) { if(ids[i].empty()) continue; std::string const s=intact(db,std::atoi(ids[i].c_str())); if(s!="intact") { std::fprintf(stderr,"game %s of %s: %s\n",ids[i].c_str(),path,s.c_str()); std::abort(); } n++; }
  assert(text(db,"PRAGMA integrity_check;")=="ok"&&text(db,"PRAGMA foreign_key_check;").empty());
  closeDb(db); return n; }
static const char* const COUNTS="SELECT (SELECT count(*) FROM Game) || '/' || (SELECT count(*) FROM GameOption) || '/' || (SELECT count(*) FROM GameVictory) || '/' || (SELECT count(*) FROM SchemaUpgrade) || '/' || (SELECT count(*) FROM Participant) || '/' || (SELECT count(*) FROM ParticipantPersonality) || '/' || (SELECT count(*) FROM ParticipantControl) || '/' || (SELECT count(*) FROM Contact) || '/' || (SELECT count(*) FROM War) || '/' || (SELECT count(*) FROM Elimination);";

// ---- the call under test -------------------------------------------------
// CvDatabaseManager::archiveGame, and what must hold whatever it answers: it
// writes one line; the game's image, command counter and digest are what they
// were; no assertion fails; and the line gives the game's image as it is.
struct Result
{ bool in;            // the answer: the game is in the file
  std::string said;   // the event of the log's line
  int code;           // "SQLite error N" of that line
  std::string kind;   // what the screen is to get: "news", "problem", or "log" for nothing
  std::string screen; // the screen's first line, without "SQLite: " and from ". " on
  std::string details;// its second line
  double seconds; };
// (For the run in which memory runs out, see sweepMode: which allocation of the call is to fail, and how many it has made.)
static long g_allocations=0,g_failAt=0;static bool g_armed=false;
static Result archive(const char* event="game ended: VICTORY, turn 210",bool second=false,int wait=300)
{
	{ CvString e,d;bool p=false;DB.takeStatus(e,d,p); }                 // (what waited for the screen is not this call's)
	bool const valid=DB.isValid();
	Bytes const image=valid?imageOf(raw()):Bytes();int const commands=DB.getNumCommandsExecuted();unsigned const digest=DB.getCommandDigest();
	size_t const lines=gDLL->m_log.size();int const asserts=g_iFailedAsserts;
	Result r;double const start=now();
	g_allocations=0;g_armed=(g_failAt>0);
	r.in=DB.archiveGame(event,second,wait);
	g_armed=false;r.seconds=now()-start;
	assert(gDLL->m_log.size()==lines+1&&g_iFailedAsserts==asserts&&DB.isValid()==valid);
	assert((valid?imageOf(raw()):Bytes())==image&&DB.getNumCommandsExecuted()==commands&&DB.getCommandDigest()==digest);
	std::string const& line=lastLog();size_t const at=line.find(": thread ");
	assert(line.compare(0,12,"sqlite.log: ")==0&&at!=std::string::npos&&debugOutput().back()==line);
	r.said=line.substr(12,at-12);
	r.code=-1;{ size_t const e=line.find(", SQLite error ");assert(e!=std::string::npos);r.code=std::atoi(line.c_str()+e+15); }
	// The line carries the size and the hash of the game's image, like the line of the ending before it
	if(valid&&sqlite3_txn_state(raw(),"main")==SQLITE_TXN_NONE)
	{ char numbers[64];std::sprintf(numbers,", image %d bytes, hash %08x, ",static_cast<int>(image.size()),fnv(image));assert(line.find(numbers)!=std::string::npos); }
	CvString e,d;bool problem=false;
	if(DB.takeStatus(e,d,problem))
	{ r.kind=problem?"problem":"news";std::string const s(e.c_str());assert(s.compare(0,8,"SQLite: ")==0);
	  size_t const end=s.find(". ");assert(end!=std::string::npos);r.screen=s.substr(8,end-8);r.details=d.c_str();
	  // The screen has 90 characters for an event (XANA: 01-01-2027 (Claude) 60 until then): what it shows is where the log's line begins, and whole
	  assert(r.screen.size()<=90&&r.said.compare(0,r.screen.size(),r.screen)==0);
	  assert(r.said.size()==r.screen.size()||r.said.compare(r.screen.size(),2," (")==0); }
	else r.kind="log";
	// In the file: "; archived" or "; archived before". Not in it: a problem, and why.
	std::string const head=std::string(event)+"; ";assert(r.said.compare(0,head.size(),head)==0);
	std::string const rest=r.said.substr(head.size());
	// (Where memory runs out, an event can fail to read the game's records for the screen, and counts as a problem for that.)
	if(r.in) assert(rest.compare(0,8,"archived")==0&&(r.kind!="problem"||g_failAt>0));
	else assert(rest.compare(0,14,"NOT archived: ")==0&&r.kind=="problem");
	if(r.code!=0) { char words[48];std::sprintf(words," SQLite error %d (",r.code);assert(r.kind=="log"||r.details.find(words)!=std::string::npos); }
	else assert(r.details.find(" SQLite error ")==std::string::npos);
	return r;
}
// The same, where the reason and SQLite's code are all that is asked: "" for a game that is archived
static std::string refusal(const Result& r) { if(r.in) return ""; std::ostringstream s;s<<r.said.substr(r.said.find("NOT archived: ")+14)<<"|"<<r.code;return s.str(); }
static std::string refused(const char* event="game ended: VICTORY, turn 210",bool second=false) { return refusal(archive(event,second)); }
// (says what it got where that is not what the test expects)
static bool is(const std::string& got,const std::string& expected) { if(got!=expected) std::fprintf(stderr,"expected \"%s\", got \"%s\"\n",expected.c_str(),got.c_str()); return got==expected; }

// ---- the test's own record hash ------------------------------------------
// 64-bit FNV-1a with a 64-bit type, over the stream as the docs describe it,
// from the test's own lists of tables, columns and keys.
struct Fnv { sqlite3_uint64 h; Fnv():h((static_cast<sqlite3_uint64>(0xcbf29ce4u)<<32)|0x84222325u) {}
 void byte(unsigned b) { h=(h^(b&0xffu))*((static_cast<sqlite3_uint64>(1)<<40)|0x1b3u); }
 void word(unsigned w) { byte(w>>24); byte(w>>16); byte(w>>8); byte(w); } };
static const char* const OWN_LIST[][3]={
 {"Game","szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, szVictoryKey, iWinnerParticipantID, bExtended, iSessions, iModID, szModName, szHandicapKey, szAIHandicapKey, szWorldSizeKey, szClimateKey, szSeaLevelKey, szStartEraKey, szGameSpeedKey, szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart, iGameSchemaVersion","iArchiveID"},
 {"GameOption","iOptionID, szOptionKey","iOptionID"},{"GameVictory","iVictoryID, szVictoryKey","iVictoryID"},
 {"SchemaUpgrade","iToVersion, iFromVersion, iTurn","iToVersion"},
 {"Participant","iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iParentParticipantID, iGeneration, iTurnJoined, szLeaderName, szCivName, iScore, bAlive, iTeamLeaderParticipantID, bAutoPlay","iParticipantID"},
 {"ParticipantPersonality","iPersonalityID, iParticipantID, iTurn, iWarsBefore, szLeaderKey, szPersonalityKey","iPersonalityID"},
 {"ParticipantControl","iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey","iControlID"},
 {"Contact","iParticipantID, iOtherParticipantID, iTurn, bInheritedWar","iParticipantID, iOtherParticipantID"},
 {"War","iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iAgainstParticipantID, iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, iAgainstPersonalityID, iEndTurn, szEndKey, iLoserParticipantID","iWarID"},
 {"Elimination","iEliminationID, iTurn, iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed","iEliminationID"},
 {"War","iWarID, iPersonalitiesBefore","iWarID"},
 {"Elimination","iEliminationID, iPersonalitiesBefore","iEliminationID"}};
static std::string ownHash(sqlite3* db,int id,int version=1)
{
	assert(version==1||version==2);
	Fnv f; f.byte('V'); f.word(static_cast<unsigned>(version));
	unsigned const lists=version==1?10:sizeof(OWN_LIST)/sizeof(OWN_LIST[0]);
	for(unsigned t=0;t<lists;t++)
	{
		f.byte('T'); f.byte(t);
		std::ostringstream q; q<<"SELECT "<<OWN_LIST[t][1]<<" FROM main."<<OWN_LIST[t][0]<<" WHERE iArchiveID = "<<id<<" ORDER BY "<<OWN_LIST[t][2]<<";";
		sqlite3_stmt* s=NULL; int rc=sqlite3_prepare_v2(db,q.str().c_str(),-1,&s,NULL); assert(rc==SQLITE_OK);
		while((rc=sqlite3_step(s))==SQLITE_ROW)
		{
			f.byte('R');
			for(int i=0;i<sqlite3_column_count(s);i++)
			{
				int const type=sqlite3_column_type(s,i);
				if(type==SQLITE_NULL) { f.byte('N'); f.word(0); }
				else if(type==SQLITE_INTEGER) { sqlite3_uint64 v=static_cast<sqlite3_uint64>(sqlite3_column_int64(s,i)); f.byte('I'); f.word(8); f.word(static_cast<unsigned>(v>>32)); f.word(static_cast<unsigned>(v&0xffffffffu)); }
				else if(type==SQLITE_TEXT) { const unsigned char* p=sqlite3_column_text(s,i); int n=sqlite3_column_bytes(s,i); f.byte('S'); f.word(static_cast<unsigned>(n)); for(int k=0;k<n;k++) f.byte(p[k]); }
				else { sqlite3_finalize(s); return "! type"; }
			}
		}
		assert(rc==SQLITE_DONE); sqlite3_finalize(s);
	}
	char out[32]; std::sprintf(out,"%08x%08x",static_cast<unsigned>(f.h>>32),static_cast<unsigned>(f.h&0xffffffffu)); return out;
}

// ---- two fixed games ----------------------------------------------------
// Rows written straight into the archive's tables (the driver hands the text
// over as FIXED_GAMES, and computes the two hashes a third time, with
// Python's own SQLite and whole numbers). Game 1 has nothing but its row;
// game 2 has a row in every table, NULL beside 0 beside ''.
extern const char* const FIXED_GAMES;
static const char* const FIXED_HASH_1="@FIXED_HASH_1@";
static const char* const FIXED_HASH_2="@FIXED_HASH_2@";

static void testFixedGames()
{
	removeFile("fixed.sqlite");
	sqlite3* db=open("fixed.sqlite"); makeArchive(db,NULL,NULL,1); must(db,"PRAGMA foreign_keys = ON;");
	must(db,"BEGIN IMMEDIATE;"); must(db,FIXED_GAMES);
	// inside the write transaction ...
	if(recordHash(db,1)!=FIXED_HASH_1||recordHash(db,2)!=FIXED_HASH_2) { std::fprintf(stderr,"the fixed games hash to %s and %s\n",recordHash(db,1).c_str(),recordHash(db,2).c_str()); std::abort(); }
	assert(ownHash(db,1)==FIXED_HASH_1&&ownHash(db,2)==FIXED_HASH_2);
	must(db,std::string("UPDATE main.Game SET szRecordHash = '")+FIXED_HASH_1+"', iRecordHashVersion = 1 WHERE iArchiveID = 1; UPDATE main.Game SET szRecordHash = '"+FIXED_HASH_2+"', iRecordHashVersion = 1 WHERE iArchiveID = 2; COMMIT;");
	// ... and from another connection afterwards
	sqlite3* other=open("fixed.sqlite");
	assert(recordHash(other,1)==FIXED_HASH_1&&recordHash(other,2)==FIXED_HASH_2&&intact(other,1)=="intact"&&intact(other,2)=="intact");
	assert(text(other,"PRAGMA integrity_check; ")=="ok"&&text(other,"PRAGMA foreign_key_check;")=="");
	assert(text(other,"SELECT hex(szLeaderName) FROM Participant WHERE iParticipantID = 0;")=="C3896C6973616265746820E6AF9B20F09D94B8");
	// What the hash leaves out can change: the labels, the time, the game's number in the file.
	must(other,"UPDATE Game SET szSeries = 'League', szSeason = NULL, szArchivedUTC = '2030-01-01 00:00:00' WHERE iArchiveID = 2;");
	assert(intact(other,2)=="intact");
	must(other,"UPDATE Game SET iArchiveID = 9 WHERE iArchiveID = 1;"); assert(intact(other,9)=="intact"&&recordHash(other,1)=="! no such game"&&intact(other,1)=="no such game");
	must(other,"UPDATE Game SET iArchiveID = 1 WHERE iArchiveID = 9;");
	// What the check says of a row that it cannot use
	std::string const h2(FIXED_HASH_2);
	must(other,"UPDATE Game SET szRecordHash = upper(szRecordHash) WHERE iArchiveID = 2;"); assert(intact(other,2)=="the record hash does not match");
	// (each of its 16 digits counts)
	for(size_t i=0;i<16;i++) { std::string wrong(h2);wrong[i]=(wrong[i]=='0'?'1':'0');must(other,"UPDATE Game SET szRecordHash = '"+wrong+"' WHERE iArchiveID = 2;");assert(intact(other,2)=="the record hash does not match"); }
	must(other,"UPDATE Game SET szRecordHash = NULL WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET szRecordHash = '"+h2.substr(0,14)+"', iRecordHashVersion = 1 WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET szRecordHash = '"+h2+"x' WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET szRecordHash = CAST('"+h2+"' AS BLOB) WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET szRecordHash = '"+h2+"', iRecordHashVersion = 3 WHERE iArchiveID = 2;"); assert(intact(other,2)=="a record hash version that this DLL does not know");
	must(other,"UPDATE Game SET iRecordHashVersion = '1x' WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET iRecordHashVersion = 0 WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET iRecordHashVersion = NULL WHERE iArchiveID = 2;"); assert(intact(other,2)=="no record hash");
	must(other,"UPDATE Game SET iRecordHashVersion = 1 WHERE iArchiveID = 2;"); assert(intact(other,2)=="intact");
	{ char h[17]; const char* why=NULL; assert(!CvDatabaseManager::computeRecordHash(other,2,3,h,why)&&std::string(why)=="a record hash version that this DLL does not know"&&h[0]=='\0'); }
	// NULL, 0 and an empty text are three things, also where the bytes around them are the same
	const char* const kinds[]={"0","''","x''","0.5","NULL"}; std::string of[5];
	for(int i=0;i<5;i++) { must(other,std::string("UPDATE War SET iLoserParticipantID = ")+kinds[i]+" WHERE iArchiveID = 2 AND iWarID = 0;"); of[i]=recordHash(other,2); }
	assert(of[4]==FIXED_HASH_2&&of[0].size()==16&&of[1].size()==16&&of[0]!=of[1]&&of[0]!=of[4]&&of[1]!=of[4]);
	// (an empty blob and a number that is not whole: no game writes either, and there is no hash)
	assert(of[2]=="! a cell that is neither an integer nor a text"&&of[3]==of[2]);
	// A value that moves into the next cell, the next row or the next table
	must(other,"UPDATE War SET iDeclarerUtility = NULL, iTargetUtility = -17 WHERE iArchiveID = 2 AND iWarID = 0;"); assert(recordHash(other,2)!=FIXED_HASH_2&&recordHash(other,2).size()==16);
	must(other,"UPDATE War SET iDeclarerUtility = -17, iTargetUtility = NULL WHERE iArchiveID = 2 AND iWarID = 0;"); assert(recordHash(other,2)==FIXED_HASH_2);
	must(other,"UPDATE Participant SET szLeaderKey = 'LEADER_PERICLESCIVILIZATION_GREECE', szCivKey = '' WHERE iArchiveID = 2 AND iParticipantID = 1;"); assert(recordHash(other,2)!=FIXED_HASH_2);
	must(other,"UPDATE Participant SET szLeaderKey = 'LEADER_PERICLES', szCivKey = 'CIVILIZATION_GREECE' WHERE iArchiveID = 2 AND iParticipantID = 1;"); assert(recordHash(other,2)==FIXED_HASH_2);
	must(other,"DELETE FROM GameOption WHERE iArchiveID = 2 AND iOptionID = 1; INSERT INTO GameVictory VALUES (2, 1, 'GAMEOPTION_NO_EVENTS');"); assert(recordHash(other,2)!=FIXED_HASH_2);
	must(other,"DELETE FROM GameVictory WHERE iArchiveID = 2 AND iVictoryID = 1; INSERT INTO GameOption VALUES (2, 1, 'GAMEOPTION_NO_EVENTS');"); assert(recordHash(other,2)==FIXED_HASH_2);
	// A number beyond 32 bits is taken whole: its two halves are both in the stream
	must(other,"UPDATE War SET iDeclarerUtility = 4294967296 - 17 WHERE iArchiveID = 2 AND iWarID = 0;"); { std::string const high=recordHash(other,2); assert(high.size()==16&&high!=FIXED_HASH_2&&high==ownHash(other,2));
	  must(other,"UPDATE War SET iDeclarerUtility = 8589934592 - 17 WHERE iArchiveID = 2 AND iWarID = 0;"); assert(recordHash(other,2)!=high&&recordHash(other,2)==ownHash(other,2)); }
	must(other,"UPDATE War SET iDeclarerUtility = -17 WHERE iArchiveID = 2 AND iWarID = 0;"); assert(recordHash(other,2)==FIXED_HASH_2);
	// A row that belongs to another game is not this game's
	must(other,"UPDATE Contact SET iArchiveID = 1 WHERE iArchiveID = 2 AND iParticipantID = 1;"); assert(recordHash(other,2)!=FIXED_HASH_2&&recordHash(other,1)!=FIXED_HASH_1);
	must(other,"UPDATE Contact SET iArchiveID = 2 WHERE iArchiveID = 1;"); assert(recordHash(other,2)==FIXED_HASH_2&&recordHash(other,1)==FIXED_HASH_1);
	// Temporary tables of the same names, which a bare name would find first, are not read
	{ std::vector<std::string> names=split(text(other,"SELECT name FROM main.sqlite_schema WHERE type = 'table' ORDER BY name;"),';'); assert(names.size()==10);
	  for(size_t i=0;i<names.size();i++) must(other,"CREATE TEMP TABLE "+names[i]+" AS SELECT * FROM main."+names[i]+" WHERE iArchiveID < 0;");
	  assert(text(other,"SELECT count(*) FROM Contact;")=="0"&&text(other,"SELECT count(*) FROM main.Contact;")=="3"&&recordHash(other,2)==FIXED_HASH_2&&recordHash(other,1)==FIXED_HASH_1&&intact(other,1)=="intact");
	  for(size_t i=0;i<names.size();i++) must(other,"DROP TABLE temp."+names[i]+";"); }
	// One game ID, one row; and every reference to a participant is a foreign key (db has them switched on)
	assert(sqlite3_exec(db,"INSERT INTO main.Game (szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC) VALUES ('0123456789abcdef', 'x', 0, 1, 'RETIRED', 0, 1, 3, 'now');",NULL,NULL,NULL)==SQLITE_CONSTRAINT&&sqlite3_extended_errcode(db)==2067);
	assert(text(db,"SELECT name || ':' || (SELECT count(DISTINCT id) FROM pragma_foreign_key_list(name)) FROM main.sqlite_schema WHERE type = 'table' ORDER BY name;")=="Contact:3;Elimination:3;Game:1;GameOption:1;GameVictory:1;Participant:3;ParticipantControl:2;ParticipantPersonality:2;SchemaUpgrade:1;War:8");
	{ const char* const refs[]={"UPDATE main.War SET iDeclarerParticipantID = 7","UPDATE main.War SET iTargetParticipantID = 7","UPDATE main.War SET iSponsorParticipantID = 7","UPDATE main.War SET iAgainstParticipantID = 7","UPDATE main.War SET iLoserParticipantID = 7",
	    "UPDATE main.Elimination SET iParticipantID = 7","UPDATE main.Elimination SET iTakerParticipantID = 7","UPDATE main.Contact SET iOtherParticipantID = 7 WHERE iParticipantID = 1 AND","UPDATE main.Contact SET iParticipantID = 7 WHERE iParticipantID = 1 AND","UPDATE main.ParticipantPersonality SET iParticipantID = 7",
	    "UPDATE main.Participant SET iParentParticipantID = 7","UPDATE main.Participant SET iTeamLeaderParticipantID = 7","UPDATE main.Game SET iWinnerParticipantID = 7","UPDATE main.GameOption SET iArchiveID = 7","UPDATE main.GameVictory SET iArchiveID = 7","UPDATE main.SchemaUpgrade SET iArchiveID = 7","UPDATE main.Participant SET iArchiveID = 7",
	    "UPDATE main.ParticipantControl SET iParticipantID = 7","UPDATE main.War SET iDeclarerPersonalityID = 7","UPDATE main.War SET iAgainstPersonalityID = 7"};
	  for(size_t i=0;i<sizeof(refs)/sizeof(refs[0]);i++) { std::string sql(refs[i]); sql+=(sql.find(" WHERE ")==std::string::npos?" WHERE iArchiveID = 2;":" iArchiveID = 2;"); int rc=sqlite3_exec(db,sql.c_str(),NULL,NULL,NULL); assert(rc==SQLITE_CONSTRAINT&&sqlite3_extended_errcode(db)==787); (void)rc; }
	  assert(recordHash(db,2)==FIXED_HASH_2); }
	// The bounds: a text of 255 bytes is taken and one of 256 is not; 100000 rows are taken and 100001 are not
	must(other,"UPDATE Participant SET szCivName = replace(hex(zeroblob(255)), '00', 'x') WHERE iArchiveID = 2 AND iParticipantID = 1;"); assert(recordHash(other,2).size()==16&&recordHash(other,2)==ownHash(other,2));
	must(other,"UPDATE Participant SET szCivName = replace(hex(zeroblob(256)), '00', 'x') WHERE iArchiveID = 2 AND iParticipantID = 1;"); assert(recordHash(other,2)=="! a text that is too long"&&intact(other,2)=="a text that is too long");
	must(other,"UPDATE Participant SET szCivName = NULL WHERE iArchiveID = 2 AND iParticipantID = 1;"); assert(recordHash(other,2)==FIXED_HASH_2);
	must(other,"BEGIN; WITH RECURSIVE n(i) AS (SELECT 2 UNION ALL SELECT i + 1 FROM n WHERE i < 99999) INSERT INTO GameOption SELECT 2, i, 'GAMEOPTION_X' FROM n;");
	assert(text(other,"SELECT count(*) FROM GameOption WHERE iArchiveID = 2;")=="100000"&&recordHash(other,2).size()==16&&recordHash(other,2)==ownHash(other,2));
	must(other,"INSERT INTO GameOption VALUES (2, 100000, 'GAMEOPTION_X');"); assert(recordHash(other,2)=="! too many rows"&&recordHash(other,1)==FIXED_HASH_1);
	must(other,"ROLLBACK;"); assert(recordHash(other,2)==FIXED_HASH_2);
	// A file that is no archive: no hash and no crash
	sqlite3* none=open(":memory:"); assert(recordHash(none,1)=="! the record cannot be read"&&intact(none,1)=="the record cannot be read"); closeDb(none);
	closeDb(other); closeDb(db);
	std::printf("two fixed games: record hashes %s and %s, from the DLL's routine and from the test's own\n",FIXED_HASH_1,FIXED_HASH_2);
}

// ---- every cell ---------------------------------------------------------
// Driven by the file's own tables, not by the list of the hash: every column
// of every table of the file is covered, except the six that the hash is
// meant to leave out. A new column or table that the list forgets fails here.
struct Tally { int applied, same, nohash; Tally():applied(0),same(0),nohash(0) {} };
// Applies one change inside a savepoint and takes it back. Returns false if the table refused it or the cell is as before.
static bool changeCell(sqlite3* db,const std::string& sql,const std::string& look,int game,const std::vector<int>& ids,const std::vector<std::string>& before,Tally& t,bool bExpectSame=false)
{
	std::string const was=look.empty()?"":text(db,look);
	must(db,"SAVEPOINT s;");
	bool applied=(sqlite3_exec(db,sql.c_str(),NULL,NULL,NULL)==SQLITE_OK&&sqlite3_changes(db)>0);
	if(applied&&!look.empty()&&text(db,look)==was) applied=false;   // (the column's affinity gave the old value back)
	if(applied)
	{
		t.applied++;
		for(size_t i=0;i<ids.size();i++)
		{
			std::string const now=recordHash(db,ids[i],2);
			// (the check says the same: "intact" is said of a game only while its rows are those of its hash)
			assert((now==before[i])==(intact(db,ids[i])=="intact"));
			if(ids[i]!=game) { if(now!=before[i]) { std::fprintf(stderr,"another game changed: %s\n",sql.c_str()); std::abort(); } }
			else if(now==before[i]) { t.same++; if(!bExpectSame) std::fprintf(stderr,"not noticed: %s\n",sql.c_str()); }
			else if(now[0]=='!') t.nohash++;
			else assert(now==ownHash(db,ids[i],2));
		}
	}
	must(db,"ROLLBACK TO s; RELEASE s;");
	return applied;
}
static void testEveryCell(sqlite3* db,int game,int minCells)
{
	std::vector<int> ids; std::vector<std::string> before;
	{ std::vector<std::string> g=split(text(db,"SELECT iArchiveID FROM main.Game ORDER BY iArchiveID;"),';'); for(size_t i=0;i<g.size();i++) { ids.push_back(std::atoi(g[i].c_str())); before.push_back(recordHash(db,ids.back(),2)); assert(before.back().size()==16&&before.back()==ownHash(db,ids.back(),2)&&intact(db,ids.back())=="intact"); } }
	assert(ids.size()>=3);
	std::set<std::string> left; left.insert("iArchiveID"); left.insert("szArchivedUTC"); left.insert("szSeries"); left.insert("szSeason"); left.insert("szRecordHash"); left.insert("iRecordHashVersion");
	left.insert("szMatch");   // XANA: 01-01-2027 (Claude) the third label (archive version 3): outside the hash like the other two
	std::vector<std::string> tables=split(text(db,"SELECT name FROM main.sqlite_schema WHERE type = 'table' ORDER BY name;"),';');
	assert(tables.size()==10);
	Tally cell,kind,gone,added,swapped,uncovered; int cells=0;
	std::ostringstream g; g<<game;
	must(db,"BEGIN;");
	for(size_t t=0;t<tables.size();t++)
	{
		std::string const T=tables[t];
		std::vector<std::string> info=split(text(db,"SELECT name, pk FROM pragma_table_info('"+T+"');"),';');
		std::vector<std::string> cols; std::vector<bool> key; std::string order,sel;
		for(size_t i=0;i<info.size();i++) { std::vector<std::string> f=split(info[i],'|'); cols.push_back(f[0]); key.push_back(f[1]!="0"); if(key.back()) order+=(order.empty()?"":", ")+f[0]; sel+=(i?" || '|' || quote(":"quote(")+f[0]+")"; }
		// (quote() of a text holds no '|' or ';' in these games)
		std::vector<std::string> rows=split(text(db,"SELECT "+sel+" FROM main."+T+" WHERE iArchiveID = "+g.str()+" ORDER BY "+order+";"),';');
		if(rows.size()==1&&rows[0].empty()) rows.clear();
		assert(!rows.empty());   // (the game of this test has a row in every table)
		for(size_t r=0;r<rows.size();r++)
		{
			std::vector<std::string> v=split(rows[r],'|'); assert(v.size()==cols.size());
			std::string where=" WHERE "; for(size_t i=0,k=0;i<cols.size();i++) if(key[i]) { where+=(k++?" AND ":"")+cols[i]+" = "+v[i]; }
			for(size_t c=0;c<cols.size();c++)
			{
				std::string const set="UPDATE main."+T+" SET "+cols[c]+" = ", look="SELECT typeof("+cols[c]+") || quote("+cols[c]+") FROM main."+T+where+";";
				if(left.count(cols[c]))
				{
					if(cols[c][0]=='s'&&cols[c]!="szRecordHash") { Tally u; changeCell(db,set+"'other'"+where+";","",game,ids,before,u,true); assert(u.applied==1&&u.same==1); uncovered.applied++; }
					continue;
				}
				cells++;
				bool const isNull=(v[c]=="NULL"), isText=(v[c][0]=='\'');
				std::vector<std::string> to;
				if(isNull) { to.push_back("0"); to.push_back("''"); }
				else if(isText) { to.push_back(v[c]+" || 'x'"); to.push_back("'x' || "+v[c]); to.push_back("NULL"); to.push_back("0"); if(v[c]!="''") { to.push_back("''"); to.push_back("substr("+v[c]+", 2)"); } }
				else if(key[c]) to.push_back(v[c]+" + 1000003");
				else { to.push_back(v[c]+" + 1"); to.push_back("-("+v[c]+") - 1"); to.push_back(v[c]+" + 4294967296"); to.push_back("NULL"); to.push_back("''"); }
				int n=0; for(size_t i=0;i<to.size();i++) if(changeCell(db,set+to[i]+where+";",look,game,ids,before,cell)) n++;
				assert(n>=1);   // (every covered cell was changed at least once)
				// a floating point number and a blob, which only a hand can put there
				changeCell(db,set+"1.5"+where+";",look,game,ids,before,kind); changeCell(db,set+"x'41'"+where+";",look,game,ids,before,kind);
				// the value of the next row, and of the next covered cell
				if(r+1<rows.size()&&!key[c]) { std::vector<std::string> w=split(rows[r+1],'|'); std::string where2=" WHERE "; for(size_t i=0,k=0;i<cols.size();i++) if(key[i]) { where2+=(k++?" AND ":"")+cols[i]+" = "+w[i]; }
					if(w[c]!=v[c]) changeCell(db,set+w[c]+where+"; UPDATE main."+T+" SET "+cols[c]+" = "+v[c]+where2+";","",game,ids,before,swapped); }
				if(c+1<cols.size()&&!key[c]&&!key[c+1]&&!left.count(cols[c+1])&&v[c+1]!=v[c]) changeCell(db,set+v[c+1]+", "+cols[c+1]+" = "+v[c]+where+";","",game,ids,before,swapped);
			}
			if(T!="Game")
			{
				changeCell(db,"DELETE FROM main."+T+where+";","",game,ids,before,gone);
				std::string list; bool moved=false; for(size_t i=cols.size();i-->0;) { std::string x=cols[i]; if(key[i]&&!moved&&cols[i]!="iArchiveID") { x+=" + 1000003"; moved=true; } list=(i?", ":"")+x+list; }
				changeCell(db,"INSERT INTO main."+T+" SELECT "+list+" FROM main."+T+where+";","",game,ids,before,added);
			}
		}
	}
	must(db,"ROLLBACK;");
	for(size_t i=0;i<ids.size();i++) assert(recordHash(db,ids[i],2)==before[i]);
	std::printf("every cell: %d covered cells of game %d; %d changes of a value, %d swaps, %d rows deleted, %d rows added, all noticed; %d numbers and blobs, of which %d gave no hash; %d changes of a label or the time, none noticed\n",
		cells,game,cell.applied,swapped.applied,gone.applied,added.applied,kind.applied,kind.nohash,uncovered.applied);
	assert(cells>=minCells&&cell.same==0&&cell.nohash==0&&swapped.same==0&&gone.same==0&&added.same==0&&kind.same==0&&kind.nohash>0&&uncovered.applied==4);   // XANA: 01-01-2027 (Claude) 4: the time and three labels (3 before the Match)
	assert(gone.applied>=8&&added.applied>=8&&swapped.applied>0);
}

// ---- games --------------------------------------------------------------
// The functions that the game's hooks call, as CvGame.cpp has them, against
// the stand-ins for players and teams (tests/test_sqlite_savegame.py tests
// these functions; here they make the games that are archived).
static void seat(size_t index,bool human,bool autoPlay) { g_testPlayers[index].m_bHuman=human;g_testPlayers[index].m_bHumanDisabled=autoPlay; }
static void meet(int a,int b) { if(g_testTeams[a].m_aiHasMetTurn[b]>=0) return; g_testTeams[a].m_aiHasMetTurn[b]=g_game.m_iTurn;g_testTeams[b].m_aiHasMetTurn[a]=g_game.m_iTurn;g_game.recordContact(T(a),T(b)); }
static void loseLastCity(size_t index,int taker,bool conquest) { g_testPlayers[index].m_iCities=0;g_game.recordLastCityLoss(g_testPlayers[index].getID(),P(taker),conquest); }
static void die(size_t index) { g_game.recordElimination(g_testPlayers[index]);g_testPlayers[index].m_bAlive=false;g_testPlayers[index].m_iCities=0; }
// What CvGame::setWinner and CvGame::setGameState do for the record when the
// team of slot leader wins: the Auto Play script ends Auto Play in the victory
// event, then the standings are written with what was noted before, then the ending.
static void win(int leader,const char* victory="VICTORY_CONQUEST") // XANA: 12-21-2026 (Claude) victory: which one, for a game of the docs' queries
{ PlayerTypes const host=g_game.autoPlayHost();
  for(size_t i=0;i<g_testPlayers.size();i++) if(g_testPlayers[i].m_bHumanDisabled) { seat(i,true,false);g_game.recordControl(g_testPlayers[i]); }
  g_game.m_eGameState=GAMESTATE_OVER;g_game.recordFinalStandings(host);g_game.recordEnding(true,victory,P(leader),1,false,false,false,2); }
// ... and when the human player retires
static void retire() { g_game.m_eGameState=GAMESTATE_OVER;g_game.recordFinalStandings(NO_PLAYER);g_game.recordEnding(true,"",NO_PLAYER,1,false,true,false,1); }
// How every game of this test is set up. (SQL_ARCHIVE_WRITE 0: the XML's
// switch for the archive, which CvGame::archiveRecord asks when a game has
// recorded its ending. With 0 an ending of this test adds one line to the
// log and writes no file: every call of archiveGame here is the test's own.
// What the game does with the switch on, at its ending and when an ended
// game is loaded, is tested in tests/test_sqlite_savegame.py.)
static void settings()
{ defineInt("SAVE_VERSION",14223);defineText("SQL_ARCHIVE_SERIES","League");defineText("SQL_ARCHIVE_SEASON","NONE");defineInt("SQL_ARCHIVE_WRITE",0);
  g_game.m_uiOptions=(1u<<1)|(1u<<4);g_game.m_uiVictories=(1u<<2)|(1u<<3);GC.getInitCore().m_szMapScriptName=L"Fractal.py";GC.getInitCore().m_eType=GAME_SP_NEW; }
// A registered game of four on turn 0: the human in slot 0, the AI in slots 1
// to 3, each a team by itself. The number makes the game's ID.
static void startGame(int number)
{ g_testPlayers.clear();
  g_testPlayers.push_back(CvPlayer(0,0,0,true,true,false));g_testPlayers.push_back(CvPlayer(1,1,1,true,false,false));
  g_testPlayers.push_back(CvPlayer(2,2,2,true,false,false));g_testPlayers.push_back(CvPlayer(3,3,3,true,false,false));
  for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
  for(int i=0;i<4;i++) { g_testTeams[i].m_bAlive=true;g_testTeams[i].m_eLeader=P(i); }
  g_game.m_eGameState=GAMESTATE_ON;g_game.m_scores.clear();g_game.m_scores[0]=900;g_game.m_scores[1]=2100;g_game.m_scores[2]=1500;g_game.m_scores[3]=140;
  g_clock.dwLowDateTime=1000u+static_cast<unsigned>(number);
  newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=0;g_game.registerInDatabase();assert(SQLGameData().isRegistered()); }
// That game played: contacts, a war that was weighed and ended in peace, a
// change of personality, a span of AI Auto Play, a hired war, a death by
// conquest, a colony in the dead player's slot, a war that is running at the
// end, Auto Play again, a last city lost on the last turn, and the victory of
// slot 1 on turn 210 (or no ending).
static void playGame(int number,bool end=true)
{ startGame(number);
  g_game.m_iTurn=3;meet(0,1);g_game.m_iTurn=9;meet(0,2);g_game.m_iTurn=12;meet(1,2);g_game.m_iTurn=20;meet(1,3);g_game.m_iTurn=25;meet(0,3);
  g_game.m_iTurn=30;g_game.recordWar(P(1),P(2),1,2,true,false,false,NO_PLAYER,WARPLAN_TOTAL,31,-40,P(2),31,-40,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(2)));
  g_game.m_iTurn=50;g_game.recordWarEnd(1,2,false);
  g_game.m_iTurn=60;g_testPlayers[2].m_ePersonality=static_cast<LeaderHeadTypes>(0);g_game.recordPersonality(g_testPlayers[2]);
  g_game.m_iTurn=70;seat(0,false,true);g_game.recordControl(g_testPlayers[0]);g_game.m_iTurn=80;seat(0,true,false);g_game.recordControl(g_testPlayers[0]);
  g_game.m_iTurn=90;g_game.recordWar(P(2),P(3),2,3,true,false,false,P(1),WARPLAN_LIMITED,-5,MIN_INT,P(3),-5,MIN_INT,g_game.personalityOnRecord(P(2)),g_game.personalityOnRecord(P(3)));
  g_game.m_iTurn=120;loseLastCity(3,2,true);die(3);g_game.recordWarEndOfTeam(3,2,false);
  g_game.m_iTurn=150;g_testPlayers[3]=CvPlayer(3,4,4,true,false,false);g_game.m_scores[3]=77;g_game.recordParticipant(g_testPlayers[3]);
  { bool const parent=SQLParticipantData().setParent(P(3),P(1),150);assert(parent);(void)parent; }
  // (the colony's team is a new one: nobody has met it)
  g_testTeams[3]=CvTeam();g_testTeams[3].m_bAlive=true;g_testTeams[3].m_eLeader=P(3);for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i].m_aiHasMetTurn[3]=-1;meet(1,3);
  g_game.m_iTurn=200;g_game.recordWar(P(0),P(1),0,1,true,true,false,NO_PLAYER,WARPLAN_LIMITED,MIN_INT,MIN_INT);
  g_game.m_iTurn=205;seat(0,false,true);g_game.recordControl(g_testPlayers[0]);
  if(!end) return;
  g_game.m_iTurn=210;loseLastCity(2,1,true);win(1);assert(SQLGameData().isEnded()&&DB.isValid()); }
static std::string gameID() { return SQLGameData().queryGameID().c_str(); }

// What the file holds of a game, table by table: every column but the game's
// number, the time and the hash itself (of the time its length, of the hash
// its version). The two names as the bytes that the file has.
// XANA: 01-01-2027 (Claude) With the Match, behind the two other labels: a file of archive version 3 or later.
static std::string dump(sqlite3* db,int id)
{ std::ostringstream w;w<<" WHERE iArchiveID = "<<id<<" ";std::string const of=w.str();
  return
   "Game "+text(db,"SELECT szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, szVictoryKey, iWinnerParticipantID, bExtended, iSessions, iModID, szModName, szSeries, szSeason, szMatch, szHandicapKey, szAIHandicapKey, szWorldSizeKey, szClimateKey, szSeaLevelKey, "   // XANA: 01-01-2027 (Claude) szMatch
     "szStartEraKey, szGameSpeedKey, szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart, iGameSchemaVersion, length(szArchivedUTC), iRecordHashVersion FROM main.Game"+of+";")
   +"\nGameOption "+text(db,"SELECT iOptionID, szOptionKey FROM main.GameOption"+of+"ORDER BY iOptionID;")
   +"\nGameVictory "+text(db,"SELECT iVictoryID, szVictoryKey FROM main.GameVictory"+of+"ORDER BY iVictoryID;")
   +"\nSchemaUpgrade "+text(db,"SELECT iFromVersion, iToVersion, iTurn FROM main.SchemaUpgrade"+of+"ORDER BY iToVersion;")
   +"\nParticipant "+text(db,"SELECT iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iParentParticipantID, iGeneration, iTurnJoined, iif(szLeaderName IS NULL, NULL, hex(szLeaderName)), iif(szCivName IS NULL, NULL, hex(szCivName)), iScore, bAlive, iTeamLeaderParticipantID, bAutoPlay FROM main.Participant"+of+"ORDER BY iParticipantID;")
   +"\nParticipantPersonality "+text(db,"SELECT iPersonalityID, iParticipantID, iTurn, iWarsBefore, szLeaderKey, szPersonalityKey FROM main.ParticipantPersonality"+of+"ORDER BY iPersonalityID;")
   +"\nParticipantControl "+text(db,"SELECT iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey FROM main.ParticipantControl"+of+"ORDER BY iControlID;")
   +"\nContact "+text(db,"SELECT iParticipantID, iOtherParticipantID, iTurn, bInheritedWar FROM main.Contact"+of+"ORDER BY iParticipantID, iOtherParticipantID;")
   +"\nWar "+text(db,"SELECT iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iAgainstParticipantID, iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, iAgainstPersonalityID, iEndTurn, szEndKey, iLoserParticipantID, iPersonalitiesBefore FROM main.War"+of+"ORDER BY iWarID;")
   +"\nElimination "+text(db,"SELECT iEliminationID, iTurn, iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed, iPersonalitiesBefore FROM main.Elimination"+of+"ORDER BY iEliminationID;")+"\n"; }
static std::string dumpOf(const char* path,int id) { sqlite3* db=open(path);std::string const s=dump(db,id);closeDb(db);return s; }
// The same from the game's own tables, by the test's own reading of them: for
// a game whose database holds nothing from after its ending. (ended: the
// version of its schema, the 19 characters of the time, hash version 2)
static std::string dumpOfGame()
{ sqlite3* db=raw();std::ostringstream v;v<<SQL_SCHEMA_VERSION;
  return
   "Game "+text(db,"SELECT g.szGameID, g.szRulesetKey, g.iStartTurn, e.iEndTurn, e.szEndKey, e.szVictoryKey, e.iWinnerParticipantID, e.bExtended, e.iSessions, s.iModID, s.szModName, s.szSeries, s.szSeason, s.szMatch, s.szHandicapKey, s.szAIHandicapKey, s.szWorldSizeKey, s.szClimateKey, s.szSeaLevelKey, "   // XANA: 01-01-2027 (Claude) s.szMatch
     "s.szStartEraKey, s.szGameSpeedKey, s.szCalendarKey, s.iStartYear, s.szMapScriptName, s.iMapWidth, s.iMapHeight, s.iMaxTurns, s.bScenario, s.bUWAI, s.iMajorCivsAtStart, "+v.str()+", 19, 2 FROM Game AS g, GameEnd AS e LEFT JOIN GameSettings AS s;")
   +"\nGameOption "+text(db,"SELECT iOptionID, szOptionKey FROM GameOption ORDER BY iOptionID;")
   +"\nGameVictory "+text(db,"SELECT iVictoryID, szVictoryKey FROM GameVictory ORDER BY iVictoryID;")
   +"\nSchemaUpgrade "+text(db,"SELECT iFromVersion, iToVersion, iTurn FROM SchemaUpgrade ORDER BY iToVersion;")
   +"\nParticipant "+text(db,"SELECT p.iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iParentParticipantID, iGeneration, iTurnJoined, (SELECT iif(szLeaderName IS NULL, NULL, hex(szLeaderName)) FROM ParticipantName AS n WHERE n.iParticipantID = p.iParticipantID), "
     "(SELECT iif(szCivName IS NULL, NULL, hex(szCivName)) FROM ParticipantName AS n WHERE n.iParticipantID = p.iParticipantID), (SELECT iScore FROM ParticipantEnd AS c WHERE c.iParticipantID = p.iParticipantID), (SELECT bAlive FROM ParticipantEnd AS c WHERE c.iParticipantID = p.iParticipantID), "
     "(SELECT iTeamLeaderParticipantID FROM ParticipantEnd AS c WHERE c.iParticipantID = p.iParticipantID), (SELECT bAutoPlay FROM ParticipantEnd AS c WHERE c.iParticipantID = p.iParticipantID) FROM Participant AS p ORDER BY p.iParticipantID;")
   +"\nParticipantPersonality "+text(db,"SELECT iPersonalityID, iParticipantID, iTurn, iWarsBefore, szLeaderKey, szPersonalityKey FROM ParticipantPersonality ORDER BY iPersonalityID;")
   +"\nParticipantControl "+text(db,"SELECT iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey FROM ParticipantControl ORDER BY iControlID;")
   +"\nContact "+text(db,"SELECT iParticipantID, iOtherParticipantID, iTurn, bInheritedWar FROM Contact ORDER BY iParticipantID, iOtherParticipantID;")
   +"\nWar "+text(db,"SELECT w.iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, (SELECT iAgainstParticipantID FROM WarEvaluation AS x WHERE x.iWarID = w.iWarID), "
     "(SELECT iDeclarerBaseUtility FROM WarEvaluation AS x WHERE x.iWarID = w.iWarID), (SELECT iTargetBaseUtility FROM WarEvaluation AS x WHERE x.iWarID = w.iWarID), (SELECT iDeclarerPersonalityID FROM WarEvaluation AS x WHERE x.iWarID = w.iWarID), "
     "(SELECT iAgainstPersonalityID FROM WarEvaluation AS x WHERE x.iWarID = w.iWarID), iEndTurn, szEndKey, iLoserParticipantID, iPersonalitiesBefore FROM War AS w ORDER BY w.iWarID;")
   +"\nElimination "+text(db,"SELECT iEliminationID, iTurn, iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed, iPersonalitiesBefore FROM Elimination ORDER BY iEliminationID;")+"\n"; }
// The game of playGame in the file, spelled out ("ID" stands for its game ID).
// XANA: 01-01-2027 (Claude) No Match ("-" behind the season), and the game's schema version is 8 (7 until then).
static const char* const PLAYED=
 "Game ID|AdvCiv.types.1|0|210|VICTORY|VICTORY_CONQUEST|1|0|2|14223|Test Mod|League|-|-|HANDICAP_NOBLE|HANDICAP_DEITY|WORLDSIZE_STANDARD|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|ERA_ANCIENT|GAMESPEED_NORMAL|CALENDAR_DEFAULT|-4000|Fractal.py|84|52|500|0|1|4|8|19|2\n"
 "GameOption 0|GAMEOPTION_AGGRESSIVE_AI;1|GAMEOPTION_NO_EVENTS\n"
 "GameVictory 0|VICTORY_CONQUEST;1|VICTORY_DOMINATION\n"
 "SchemaUpgrade \n"
 "Participant 0|0|LEADER_A|CIVILIZATION_A|1|-|0|0|416C6578616E646572|477265656365|900|1|0|1;1|1|LEADER_B|CIVILIZATION_B|0|-|0|0|426AC3B6726E|4E6F7276C3A86765|2100|1|1|0;"
   "2|2|LEADER_C|CIVILIZATION_C|0|-|0|0|E7A7A6E5A78BE79A87|4368696E61|1500|1|2|0;3|3|LEADER_D|CIVILIZATION_D|0|-|0|0|4469646F20F09F8EB2|4361727468616765|0|0|-|-;"
   "4|3|LEADER_E|CIVILIZATION_E|0|1|1|150|456C697A6162657468|456E676C616E64|77|1|4|0\n"
 "ParticipantPersonality 0|0|0|0|LEADER_A|LEADER_A;1|1|0|0|LEADER_B|LEADER_B;2|2|0|0|LEADER_C|LEADER_C;3|3|0|0|LEADER_D|LEADER_D;4|2|60|1|LEADER_C|LEADER_A;5|4|150|2|LEADER_E|LEADER_E\n"
 "ParticipantControl 0|0|0|0|HUMAN;1|0|70|1|AUTOPLAY;2|0|80|1|HUMAN;3|0|205|3|AUTOPLAY;4|0|210|3|HUMAN\n"
 "Contact 0|1|3|0;0|2|9|0;0|3|25|0;1|2|12|0;1|3|20|0;1|4|150|0\n"
 "War 0|30|1|2|DIRECT|TOTAL|-|31|-40|2|31|-40|1|2|50|PEACE|-|-;1|90|2|3|HIRED|LIMITED|1|-5|-|3|-5|-|4|3|120|ELIMINATION|3|-;2|200|0|1|QUEUED|LIMITED|-|-|-|-|-|-|-|-|-|-|-|-\n"
 "Elimination 0|120|3|CONQUERED|2|140|1|5;1|210|2|CONQUERED|1|1500|0|6\n";
static std::string played() { std::string s(PLAYED);s.replace(s.find("ID"),2,gameID());return s; }

// ---- a new file, a second game, the same game again -----------------------
static void testWrites()
{
	settings();
	const char* const file="archive.sqlite";testDatabasePath=file;removeFile(file);
	// 1. No file yet: it is made, with the archive's tables, and the game is in it.
	playGame(1);std::string const first=gameID();std::string const firstRows=dumpOfGame();
	int const lookups=g_iPathLookups,folders=g_iPathFolders;
	Result r=archive();
	assert(r.in&&r.kind=="news"&&r.code==0);
	assert(g_iPathLookups==lookups+1&&g_iPathFolders==folders+1);              // (one look for the path, and its folders are asked for)
	std::string const hash1=in(file,"SELECT szRecordHash FROM Game WHERE iArchiveID = 1;");
	assert(hash1.size()==16&&r.said=="game ended: VICTORY, turn 210; archived (game 1 of the file, record hash "+hash1+")");
	assert(r.screen=="game ended: VICTORY, turn 210; archived"&&r.details.find(" Image ")!=std::string::npos);
	// The file: the archive's marks, SQLite's own page size, UTF-8, a rollback journal that is gone
	assert(in(file,"PRAGMA application_id;")=="1131824961"&&in(file,"PRAGMA user_version;")=="3"&&in(file,"PRAGMA page_size;")=="4096"&&in(file,"PRAGMA encoding;")=="UTF-8"&&in(file,"PRAGMA journal_mode;")=="delete");
	assert(!exists(journalOf(file))&&allIntact(file)==1);
	// Its tables are those of the steps, and nothing else
	{ sqlite3* model=open(":memory:");makeArchive(model);const char* const schema="SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name;";
	  assert(in(file,schema)==text(model,schema)&&in(file,"SELECT count(*) FROM sqlite_schema;")=="11");closeDb(model); }
	// Its rows: spelled out, and the same as the test's own reading of the game's tables
	if(dumpOfGame()!=played()||dumpOf(file,1)!=played()) { std::cerr<<"expected:\n"<<played()<<"the game has:\n"<<dumpOfGame()<<"the file has:\n"<<dumpOf(file,1);assert(false); }
	// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
	// (the time is the clock's, in UTC: 19 characters, a date and a time of day. The test's clock stands at 2000 * 2^32 + 1000
	// steps of 100 nanoseconds after January 1, 1601: 9 days, 22 hours, 36 minutes and 33 seconds.)
	assert(in(file,"SELECT szArchivedUTC || '|' || typeof(szArchivedUTC) FROM Game;")=="1601-01-10 22:36:33|text");
	checkClock();
	// XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
	Bytes const one=fileBytes(file);
	std::printf("a new file with one game of 4 participants: %d bytes (the game's image has %d)\n",static_cast<int>(one.size()),static_cast<int>(imageOf(raw()).size()));
	// 2. A second game: the next number; the first one is as it was.
	playGame(2);std::string const second=gameID();assert(second!=first);
	r=archive();
	assert(r.in&&r.kind=="news"&&r.said.find("; archived (game 2 of the file, record hash ")!=std::string::npos&&allIntact(file)==2);
	assert(dumpOf(file,2)==dumpOfGame()&&dumpOf(file,1)==firstRows);
	assert(in(file,"SELECT group_concat(szGameID, ',') FROM (SELECT szGameID FROM Game ORDER BY iArchiveID);")==first+","+second);
	// (the same play under another ID: another record hash, and with the first one's ID the first one's hash)
	assert(in(file,"SELECT szRecordHash FROM Game WHERE iArchiveID = 2;")!=hash1);
	{ sqlite3* db=open(file);must(db,"BEGIN; UPDATE Game SET szGameID = 'x' WHERE iArchiveID = 1; UPDATE Game SET szGameID = '"+first+"' WHERE iArchiveID = 2;");assert(recordHash(db,2,2)==hash1);must(db,"ROLLBACK;");closeDb(db); }
	Bytes const two=fileBytes(file);
	// 3. The same game again: the file has it, and not a byte changes. News at an ending ...
	r=archive();
	assert(r.in&&r.kind=="news"&&r.said=="game ended: VICTORY, turn 210; archived before (game 2 of the file)"&&r.screen=="game ended: VICTORY, turn 210; archived before"&&fileBytes(file)==two);
	// ... and for the log only when a savegame of the ended game has been loaded
	r=archive("loaded an ended game",true);
	assert(r.in&&r.kind=="log"&&r.said=="loaded an ended game; archived before (game 2 of the file)"&&fileBytes(file)==two&&!exists(journalOf(file)));
	// Another ending of the first game (an earlier savegame of it, loaded and retired from): the first record stays.
	playGame(1,false);g_game.m_iTurn=207;retire();assert(gameID()==first&&game("SELECT szEndKey FROM GameEnd;")=="RETIRED");
	r=archive("game ended: RETIRED, turn 207");
	assert(r.in&&r.said=="game ended: RETIRED, turn 207; archived before (game 1 of the file)"&&fileBytes(file)==two);
	assert(in(file,"SELECT szEndKey || iEndTurn FROM Game WHERE iArchiveID = 1;")=="VICTORY210");
	// 4. A file of 0 bytes is a new archive.
	const char* const empty="empty.sqlite";removeFile(empty);writeFile(empty,Bytes());testDatabasePath=empty;
	playGame(1);r=archive();
	assert(r.in&&r.said.find("; archived (game 1 of the file, record hash "+hash1)!=std::string::npos&&fileBytes(empty).size()==one.size()&&allIntact(empty)==1);
	// 5. The same game in two files: the same record hash, whatever its number is there.
	const char* const other="other.sqlite";removeFile(other);testDatabasePath=other;
	playGame(3);r=archive();assert(r.in);playGame(4);r=archive();assert(r.in);
	playGame(1);r=archive();assert(r.in&&r.said=="game ended: VICTORY, turn 210; archived (game 3 of the file, record hash "+hash1+")");
	assert(dumpOf(other,3)==dumpOf(file,1)&&allIntact(other)==3);
	// 6. A second chance for a game that the file does not have: archived, and that is news. For a file that is not there: made.
	playGame(5);r=archive("loaded an ended game",true);
	assert(r.in&&r.kind=="news"&&r.said.find("loaded an ended game; archived (game 4 of the file, record hash ")==0&&r.screen=="loaded an ended game; archived"&&allIntact(other)==4);
	const char* const retry="retry.sqlite";removeFile(retry);testDatabasePath=retry;
	r=archive("loaded an ended game",true);
	assert(r.in&&r.kind=="news"&&r.said.find("loaded an ended game; archived (game 1 of the file")==0&&allIntact(retry)==1);
	// 7. A victory that could not be archived, and a retirement of the same game (the same game ID: an earlier savegame of it,
	// loaded and retired from) that reaches the file first. The second chance of the victory finds the game there and leaves it.
	removeFile(retry);playGame(6);Bytes const victory=imageOf(raw());
	testDatabasePath="";r=archive();assert(!r.in&&!exists(retry));
	testDatabasePath=retry;playGame(6,false);g_game.m_iTurn=208;retire();
	r=archive("game ended: RETIRED, turn 208");assert(r.in&&r.said.find("; archived (game 1 of the file")!=std::string::npos);
	Bytes const retired=fileBytes(retry);
	{ bool const loaded=load(victory);assert(loaded&&game("SELECT szEndKey FROM GameEnd;")=="VICTORY");(void)loaded; }
	r=archive("loaded an ended game",true);
	assert(r.in&&r.kind=="log"&&r.said=="loaded an ended game; archived before (game 1 of the file)"&&fileBytes(retry)==retired);
	assert(in(retry,"SELECT szEndKey || iEndTurn FROM Game;")=="RETIRED208"&&allIntact(retry)==1);
	// (and at an ending it is news that says the same)
	r=archive();assert(r.in&&r.kind=="news"&&r.screen=="game ended: VICTORY, turn 210; archived before"&&fileBytes(retry)==retired);
	// 8. What the game records on the turn of its ending, before the ending, is in the file: a contact, a change of
	// personality, a war that begins and a war that ends on that turn (and, as in every game of playGame, a change of control
	// and a death). The turn conditions of the copy leave out what is later than the ending, not what is of its turn.
	{ const char* const last="lastturn.sqlite";removeFile(last);testDatabasePath=last;
	  playGame(7,false);g_game.m_iTurn=210;
	  meet(2,3);g_testPlayers[1].m_ePersonality=static_cast<LeaderHeadTypes>(2);g_game.recordPersonality(g_testPlayers[1]);
	  g_game.recordWar(P(2),P(3),2,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,7,-9,P(3),7,-9,g_game.personalityOnRecord(P(2)),g_game.personalityOnRecord(P(3)));
	  g_game.recordWarEnd(0,1,false);
	  loseLastCity(2,1,true);win(1);assert(SQLGameData().isEnded()&&DB.isValid());
	  r=archive();assert(r.in&&allIntact(last)==1);
	  if(dumpOf(last,1)!=dumpOfGame()) { std::cerr<<"the game has:\n"<<dumpOfGame()<<"the file has:\n"<<dumpOf(last,1);assert(false); }
	  assert(is(in(last,"SELECT (SELECT count(*) FROM Contact WHERE iTurn = 210) || '/' || (SELECT count(*) FROM ParticipantPersonality WHERE iTurn = 210) || '/' || (SELECT count(*) FROM ParticipantControl WHERE iTurn = 210) || '/' || "
	    "(SELECT count(*) FROM War WHERE iStartTurn = 210) || '/' || (SELECT count(*) FROM War WHERE iEndTurn = 210 AND szEndKey = 'PEACE') || '/' || (SELECT count(*) FROM Elimination WHERE iTurn = 210);"),"1/1/1/1/1/1"));
	  removeFile(last); }
	std::printf("writes: a new file, a second game, the same game again, an empty file, two files, a second chance, the first record stays, the rows of the ending's own turn\n");
}

// ---- what is left alone ---------------------------------------------------
// A database file made by statements, as another program could have left it
static Bytes database(const std::string& sql) { removeFile("make.sqlite");sqlite3* db=open("make.sqlite");must(db,sql);closeDb(db);Bytes const b=fileBytes("make.sqlite");removeFile("make.sqlite");return b; }
// An archive as the DLL makes one (but for one place in a step, if asked), and what a hand has done to it afterwards
static Bytes archiveWith(const std::string& sql,const char* from=NULL,const char* to=NULL)
{ removeFile("make.sqlite");sqlite3* db=open("make.sqlite");makeArchive(db,from,to);must(db,sql);closeDb(db);Bytes const b=fileBytes("make.sqlite");removeFile("make.sqlite");return b; }
// The file with this content, and a game that is not in it: the reason, and
// the file byte for byte as it was, with no other file beside it.
static bool leftAlone(const char* file,const Bytes& content,const char* reason,bool second=false)
{ removeFile(file);writeFile(file,content);std::string const name(file);
  std::string const said=refusal(archive(second?"loaded an ended game":"game ended: VICTORY, turn 210",second));
  bool const same=(fileBytes(file)==content&&!exists(journalOf(file))&&!exists(name+"-wal")&&!exists(name+"-shm"));
  if(said!=reason||!same) std::fprintf(stderr,"expected \"%s\", got \"%s\"%s\n",reason,said.c_str(),same?"":"; the file has changed, or a file is left beside it");
  return said==reason&&same; }
static void testRefusals()
{
	settings();
	const char* const file="refused.sqlite";testDatabasePath=file;
	playGame(10);std::string const id=gameID();
	// Before any file: no database, another thread than the database's, inside a transaction. The path is not even asked for.
	{ int const lookups=g_iPathLookups;removeFile(file);
	  g_ulTestThread=2;Result r=archive("game ended: RISE_FALL, turn 1500");g_ulTestThread=1;
	  // (the longest ending and a reason of 12 characters: 60 characters, the longest line that the archive makes for the
	  // screen; XANA: 01-01-2027 (Claude) the screen keeps 90 of an event since that day)
	  assert(!r.in&&r.said=="game ended: RISE_FALL, turn 1500; NOT archived: wrong thread"&&r.screen==r.said&&r.screen.size()==60&&r.code==0);
	  must(raw(),"BEGIN IMMEDIATE;");assert(is(refused(),"transaction|0"));must(raw(),"ROLLBACK;");
	  must(raw(),"BEGIN; SELECT count(*) FROM Game;");assert(is(refused(),"transaction|0"));must(raw(),"ROLLBACK;");
	  assert(DB.uninit());assert(is(refused(),"no database|0"));
	  assert(g_iPathLookups==lookups&&!exists(file)); }
	playGame(10);
	// No path: what Windows said about it goes to the log, not to the screen.
	{ testDatabasePath="";Result r=archive();
	  assert(!r.in&&r.said=="game ended: VICTORY, turn 210; NOT archived: no path (folder 2, error 5)"&&r.screen=="game ended: VICTORY, turn 210; NOT archived: no path"&&r.code==0); }
	// A path that cannot be opened (its folder is not there; it is a folder itself): SQLite's code 14. Not a file at all.
	testDatabasePath="nofolder/archive.sqlite";assert(is(refused(),"open failed|14")&&!exists("nofolder"));
	mkdir("folder.sqlite",0700);testDatabasePath="folder.sqlite";assert(is(refused(),"open failed|14"));rmdir("folder.sqlite");
	testDatabasePath=":memory:";assert(is(refused(),"not a file (the file's first bytes)|0"));
	testDatabasePath=file;
	// A problem on screen carries SQLite's code and SQLite's words for it
	{ testDatabasePath="nofolder/archive.sqlite";Result r=archive();assert(r.kind=="problem"&&r.details.find(" SQLite error 14 (unable to open database file).")!=std::string::npos);testDatabasePath=file; }
	// Not a database by its first bytes: text, a file that is shorter than a header, and a
	// file whose first bytes are gone. Such a file is never taken for a new one.
	Bytes const good=archiveWith("");assert(good.size()%4096==0&&good.size()>=11*4096);
	assert(leftAlone(file,Bytes(5000,'x'),"not SQLite (the file's first bytes)|0"));
	assert(leftAlone(file,Bytes("SQLite format 3\0",16)+Bytes(83,'\0'),"not SQLite (the file's first bytes)|0"));
	// (Two bytes, not one: the file layer of this host gives a file of one byte as an empty one, for the sake of a file
	// system that cannot have empty files; SQLite itself then takes it for a new database. Windows' layer has no such rule.)
	assert(leftAlone(file,Bytes(2,'\0'),"not SQLite (the file's first bytes)|0"));
	assert(leftAlone(file,Bytes(4096,'\0'),"not SQLite (the file's first bytes)|0"));
	{ Bytes zeroed(good);zeroed.replace(0,100,Bytes(100,'\0'));assert(leftAlone(file,zeroed,"not SQLite (the file's first bytes)|0"));assert(leftAlone(file,zeroed,"not SQLite (the file's first bytes)|0",true)); }
	// A database in WAL mode (also the archive itself, if somebody has switched it), and one in UTF-16
	{ Bytes const wal=database("PRAGMA journal_mode = WAL; CREATE TABLE T (x);");assert(wal.size()>=4096&&wal[18]==2&&wal[19]==2);
	  assert(leftAlone(file,wal,"WAL mode (the file's first bytes)|0"));
	  Bytes const ours=archiveWith("PRAGMA journal_mode = WAL;");assert(ours[18]==2&&leftAlone(file,ours,"WAL mode (the file's first bytes)|0"));
	  Bytes marked(good);marked[18]=2;assert(leftAlone(file,marked,"WAL mode (the file's first bytes)|0"));marked=good;marked[19]=2;assert(leftAlone(file,marked,"WAL mode (the file's first bytes)|0"));
	  Bytes const utf16=database("PRAGMA encoding = 'UTF-16le'; CREATE TABLE T (x);");assert(utf16[59]==2&&leftAlone(file,utf16,"UTF-16 (the file's first bytes)|0"));
	  Bytes const big=database("PRAGMA encoding = 'UTF-16be'; CREATE TABLE T (x);");assert(big[59]==3&&leftAlone(file,big,"UTF-16 (the file's first bytes)|0"));
	  for(int at=56;at<59;at++) { marked=good;marked[static_cast<size_t>(at)]=1;assert(leftAlone(file,marked,"UTF-16 (the file's first bytes)|0")); } }
	// Somebody else's database: another application's; one without any mark, with tables or without; one that is
	// empty but for another application's mark. None of them is a new archive: only a file of 0 bytes is.
	assert(leftAlone(file,database("PRAGMA application_id = 12345; CREATE TABLE T (x);"),"not ours (application_id)|0"));
	{ Bytes const marked=database("PRAGMA application_id = 12345;");assert(marked.size()==4096&&marked[59]==0&&leftAlone(file,marked,"not ours (application_id)|0")); }
	{ Bytes const bare=database("CREATE TABLE T (x); DROP TABLE T; VACUUM;");assert(bare.size()==4096&&leftAlone(file,bare,"not ours (application_id)|0")); }
	assert(leftAlone(file,database("CREATE TABLE T (x);"),"not ours (application_id)|0"));
	// A table named Game that holds this game's ID is no archive: not at an ending, and not for the look of a second chance.
	{ std::string const foreign="CREATE TABLE Game (iArchiveID INTEGER PRIMARY KEY, szGameID TEXT NOT NULL UNIQUE); INSERT INTO Game VALUES (1, '"+id+"');";
	  assert(leftAlone(file,database(foreign),"not ours (application_id)|0"));assert(leftAlone(file,database(foreign),"not ours (application_id)|0",true));
	  // ... nor with the archive's application_id and no version, or with both marks and not the archive's tables
	  assert(leftAlone(file,database("PRAGMA application_id = 1131824961; "+foreign),"not ours (user_version)|0",true));
	  assert(leftAlone(file,database("PRAGMA application_id = 1131824961; PRAGMA user_version = 1; "+foreign),"not ours (table Contact)|0"));
	  assert(leftAlone(file,database("PRAGMA application_id = 1131824961; PRAGMA user_version = 1; "+foreign),"not ours (table Contact)|0",true)); }
	// The archive's marks and tables but for one: a version below this DLL's, a table that is missing, a column that
	// is missing, of another type, in another place, or that allows what the archive's does not.
	{ std::string const row="INSERT INTO main.Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC) VALUES (1, '"+id+"', 'x', 0, 1, 'RETIRED', 0, 1, 3, 'now');";
	  assert(leftAlone(file,archiveWith("PRAGMA user_version = 0;"+row),"not ours (user_version)|0"));assert(leftAlone(file,archiveWith("PRAGMA user_version = 0;"+row),"not ours (user_version)|0",true));
	  assert(leftAlone(file,archiveWith("PRAGMA user_version = -1;"),"not ours (user_version)|0"));
	  assert(leftAlone(file,archiveWith("PRAGMA application_id = 1131824962;"+row),"not ours (application_id)|0",true));
	  assert(leftAlone(file,archiveWith("DROP TABLE main.Elimination;"+row),"not ours (table Elimination)|0"));assert(leftAlone(file,archiveWith("DROP TABLE main.Elimination;"+row),"not ours (table Elimination)|0",true));
	  assert(leftAlone(file,archiveWith(row,"iWarsBefore INTEGER NOT NULL, szControlKey","szControlKey"),"not ours (table ParticipantControl)|0",true));
	  assert(leftAlone(file,archiveWith(row,"iTurn INTEGER NOT NULL, bInheritedWar","iTurn TEXT NOT NULL, bInheritedWar"),"not ours (table Contact)|0"));
	  assert(leftAlone(file,archiveWith(row,"iScore INTEGER, bConfirmed INTEGER NOT NULL, ","bConfirmed INTEGER NOT NULL, iScore INTEGER, "),"not ours (table Elimination)|0"));
	  assert(leftAlone(file,archiveWith(row,"szOptionKey TEXT NOT NULL, ","szOptionKey TEXT, "),"not ours (table GameOption)|0"));
	  assert(leftAlone(file,archiveWith(row,"iArchiveID INTEGER PRIMARY KEY, ","iArchiveID INTEGER, "),"not ours (table Game)|0",true));
	  // (the control: that row in the archive's own tables is the game, for a second chance)
	  removeFile(file);writeFile(file,archiveWith(row));Result r=archive("loaded an ended game",true);assert(r.in&&r.said=="loaded an ended game; archived before (game 1 of the file)"); }
	// A damaged file: SQLite says so (11) wherever the damage is, and the file is left as it is. Every page of an
	// archive with two games in turn (the write touches them all), the bytes behind the header, a file that is cut short.
	{ removeFile(file);playGame(11);Result r=archive();assert(r.in);playGame(12);r=archive();assert(r.in);Bytes const sound=fileBytes(file);
	  playGame(10);int refusedPages=0;std::set<std::string> reasons;size_t const pages=sound.size()/4096;assert(pages>=12);
	  for(size_t page=0;page<=pages;page++)
	  { Bytes damaged(sound);
	    if(page==0) damaged.replace(100,3996,Bytes(3996,'\xA5'));                 // page 1 behind the header
	    else if(page==pages) damaged.resize(sound.size()-4096);                   // the last page is gone
	    else damaged.replace(page*4096,4096,Bytes(4096,'\xA5'));
	    removeFile(file);writeFile(file,damaged);r=archive();
	    // (the reason is "unreadable" with the step, also where SQLite notices while a number is being read)
	    if(r.in||r.code!=11||refusal(r).compare(0,12,"unreadable (")!=0||fileBytes(file)!=damaged||exists(journalOf(file))) { std::fprintf(stderr,"page %d damaged: %s, code %d\n",static_cast<int>(page)+1,r.said.c_str(),r.code);assert(false); }
	    refusedPages++;reasons.insert(refusal(r)); }
	  std::string all;for(std::set<std::string>::const_iterator it=reasons.begin();it!=reasons.end();++it) all+=(all.empty()?"":"; ")+*it;
	  std::printf("a damaged file: %d places, each refused with SQLite's code 11 and the file left as it was (%s)\n",refusedPages,all.c_str()); }
	// A number in the file that is no number, or the last one: no game is added, and the reason says so. One below the last: taken.
	{ playGame(10);
	  assert(leftAlone(file,archiveWith("INSERT INTO GameOption VALUES ('x', 0, 'GAMEOPTION_X');"),"no number (the highest number in the file)|0"));
	  assert(leftAlone(file,archiveWith("INSERT INTO War (iArchiveID, iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey) VALUES (2147483647, 1, 5, 0, 1, 'DIRECT', 'TOTAL');"),"no number (the highest number in the file)|0"));
	  removeFile(file);writeFile(file,archiveWith("INSERT INTO Contact VALUES (2147483646, 0, 1, 5, 0);"));
	  Result r=archive();assert(r.in&&r.said.find("; archived (game 2147483647 of the file, record hash ")!=std::string::npos&&intactIn(file,2147483647)=="intact");
	  // Rows that a hand has left under the number of a game whose row it deleted (a program without foreign keys
	  // allows that): the next game gets the number above them, and so do the games after it.
	  removeFile(file);playGame(11);r=archive();assert(r.in);playGame(12);r=archive();assert(r.in);
	  change(file,"DELETE FROM Game WHERE iArchiveID = 2;");assert(in(file,"SELECT count(*) FROM Contact WHERE iArchiveID = 2;")=="6");
	  playGame(13);r=archive();assert(r.in&&r.said.find("; archived (game 3 of the file")!=std::string::npos);
	  playGame(12);r=archive();assert(r.in&&r.said.find("; archived (game 4 of the file")!=std::string::npos&&in(file,"SELECT iArchiveID FROM Game ORDER BY iArchiveID;")=="1;3;4");
	  // A game whose row a hand has given another number is still that game: found, and not written again.
	  change(file,"PRAGMA foreign_keys = OFF; UPDATE Game SET iArchiveID = -5 WHERE iArchiveID = 4;");Bytes const moved=fileBytes(file);
	  r=archive();assert(r.in&&r.said=="game ended: VICTORY, turn 210; archived before (game -5 of the file)"&&fileBytes(file)==moved);
	  change(file,"PRAGMA foreign_keys = OFF; UPDATE Game SET iArchiveID = 3000000000 WHERE iArchiveID = -5;");
	  r=archive("loaded an ended game",true);assert(r.in&&r.said=="loaded an ended game; archived before"); }
	// The number of a new game is above the highest that ANY table of the file holds: a row left behind in each of the ten
	// tables in turn, under number 40 (no game has it), and the game becomes game 41 of the file.
	{ const char* const stray[]={
	    "INSERT INTO Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC) VALUES (40, 'left behind', 'x', 0, 1, 'RETIRED', 0, 1, 3, 'now');",
	    "INSERT INTO GameOption VALUES (40, 0, 'GAMEOPTION_X');",
	    "INSERT INTO GameVictory VALUES (40, 0, 'VICTORY_X');",
	    "INSERT INTO SchemaUpgrade VALUES (40, 3, 2, 5);",
	    "INSERT INTO Participant (iArchiveID, iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iGeneration, iTurnJoined) VALUES (40, 0, 0, 'LEADER_X', 'CIVILIZATION_X', 0, 0, 0);",
	    "INSERT INTO ParticipantPersonality (iArchiveID, iPersonalityID, iParticipantID, iTurn, iWarsBefore) VALUES (40, 0, 0, 0, 0);",
	    "INSERT INTO ParticipantControl VALUES (40, 0, 0, 0, 0, 'HUMAN');",
	    "INSERT INTO Contact VALUES (40, 0, 1, 5, 0);",
	    "INSERT INTO War (iArchiveID, iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, szCauseKey, szWarPlanKey) VALUES (40, 1, 5, 0, 1, 'DIRECT', 'TOTAL');",
	    "INSERT INTO Elimination (iArchiveID, iEliminationID, iTurn, iParticipantID, szCauseKey, bConfirmed) VALUES (40, 0, 5, 0, 'OTHER', 1);" };
	  assert(sizeof(stray)/sizeof(stray[0])==static_cast<size_t>(ArchiveDatabaseSchema::iNumRecordHash1));
	  for(size_t i=0;i<sizeof(stray)/sizeof(stray[0]);i++)
	  { removeFile(file);writeFile(file,archiveWith(stray[i]));Result const r=archive();
	    if(!r.in||r.said.find("; archived (game 41 of the file, record hash ")==std::string::npos) { std::fprintf(stderr,"a row left behind (%s): %s\n",stray[i],r.said.c_str());assert(false); }
	    assert(intactIn(file,41)=="intact"); } }
	// A game without its ending: nothing is written. A file that was not there stays empty; one that was stays as it is.
	{ playGame(14,false);removeFile(file);Result r=archive();
	  assert(!r.in&&r.said=="game ended: VICTORY, turn 210; NOT archived: no ending"&&r.code==0&&exists(file)&&fileBytes(file).empty()&&!exists(journalOf(file)));
	  assert(leftAlone(file,good,"no ending|0"));startGame(15);assert(leftAlone(file,good,"no ending|0",true));
	  // (and the empty file that such a call leaves is a new archive for the next)
	  removeFile(file);r=archive();assert(!r.in);playGame(14);r=archive();assert(r.in&&allIntact(file)==1); }
	// A game that this DLL has recorded from its start and that lacks a name, an end row or its settings: something went wrong
	// in the recording, and nothing is written. With a row that says "upgraded from an older savegame" it is taken as it is.
	{ const char* const lacks[]={"DELETE FROM ParticipantName WHERE iParticipantID = 2;","DELETE FROM ParticipantEnd WHERE iParticipantID = 3;","DELETE FROM GameOption; DELETE FROM GameVictory; DELETE FROM GameSettings;"};
	  for(int i=0;i<3;i++) { playGame(16);must(raw(),lacks[i]);assert(leftAlone(file,good,"incomplete (check 9)|0")); }
	  playGame(16);must(raw(),std::string(lacks[0])+lacks[1]+lacks[2]+"INSERT INTO SchemaUpgrade (iFromVersion, iToVersion, iTurn) VALUES (2, 3, 100);");
	  removeFile(file);writeFile(file,good);Result r=archive();
	  assert(r.in&&in(file,"SELECT count(*) || '/' || count(szLeaderName) || '/' || count(bAlive) || '/' || (SELECT quote(iModID) FROM Game) || '/' || (SELECT count(*) FROM GameOption) FROM Participant;")=="5/4/4/NULL/0"&&allIntact(file)==1); }
	// A text in the game's own tables that is longer than a record takes (no command writes one; a savegame that
	// a hand has changed can hold it): no hash, so nothing is written. One byte shorter is taken.
	{ playGame(17);must(raw(),"UPDATE ParticipantName SET szCivName = replace(hex(zeroblob(256)), '00', 'x') WHERE iParticipantID = 1;");
	  assert(leftAlone(file,good,"no hash (a text that is too long)|0"));
	  must(raw(),"UPDATE ParticipantName SET szCivName = substr(szCivName, 2) WHERE iParticipantID = 1;");
	  removeFile(file);writeFile(file,good);Result r=archive();assert(r.in&&in(file,"SELECT length(szCivName) FROM Participant WHERE iParticipantID = 1;")=="255"&&allIntact(file)==1); }
	// A row of the game that the file's tables refuse: the game's own row, which went in first, is gone with the rest.
	// Here a participant has "joined after the ending" (a game whose turn number went back), so its row is not copied,
	// and the rows that name it have nobody to name.
	{ playGame(18);must(raw(),"UPDATE Participant SET iTurnJoined = 300 WHERE iParticipantID = 2;");
	  assert(leftAlone(file,good,"write failed (the game's other rows)|787"));
	  removeFile(file);Result r=archive();assert(!r.in&&r.code==787&&fileBytes(file).empty());
	  playGame(19);r=archive();assert(r.in);Bytes const with=fileBytes(file);
	  playGame(18);must(raw(),"UPDATE Participant SET iTurnJoined = 300 WHERE iParticipantID = 2;");
	  r=archive();assert(is(refusal(r),"write failed (the game's other rows)|787")&&fileBytes(file)==with&&in(file,"SELECT count(*) FROM Game;")=="1"&&r.details.find(" SQLite error 787 (")!=std::string::npos); }
	// Rows that the file's tables drop without a word (tables that a hand has made, with a rule that ignores a second row):
	// the count before the commit notices, and nothing is written. A contact; a participant that other rows need (787).
	{ playGame(20);
	  assert(leftAlone(file,archiveWith("","PRIMARY KEY (iArchiveID, iParticipantID, iOtherParticipantID), ","PRIMARY KEY (iArchiveID, iParticipantID, iOtherParticipantID), UNIQUE (iArchiveID, iParticipantID) ON CONFLICT IGNORE, "),"incomplete (check 6)|0"));
	  assert(leftAlone(file,archiveWith("","PRIMARY KEY (iArchiveID, iControlID), ","PRIMARY KEY (iArchiveID, iControlID), UNIQUE (iArchiveID, szControlKey) ON CONFLICT IGNORE, "),"incomplete (check 5)|0"));
	  assert(leftAlone(file,archiveWith("","PRIMARY KEY (iArchiveID, iOptionID)","PRIMARY KEY (iArchiveID, iOptionID), UNIQUE (iArchiveID) ON CONFLICT IGNORE"),"incomplete (check 0)|0"));
	  assert(leftAlone(file,archiveWith("","PRIMARY KEY (iArchiveID, iParticipantID), ","PRIMARY KEY (iArchiveID, iParticipantID), UNIQUE (iArchiveID, bHumanAtJoin, iGeneration) ON CONFLICT IGNORE, "),"write failed (the game's other rows)|787")); }
	std::printf("left alone, each with its reason: text, short and zeroed files, WAL, UTF-16, other programs' databases, a foreign table Game, tables that are not the archive's, damage, numbers, no ending, incomplete games, a long text, a conflict, dropped rows\n");
}

// ---- what a hand or a later DLL has added --------------------------------
static void testAdditions()
{
	settings();
	const char* const file="added.sqlite";testDatabasePath=file;
	// A trigger and a view that somebody has put into the file do not run in the game.
	removeFile(file);playGame(30);Result r=archive();assert(r.in);
	change(file,"CREATE TABLE Note (szText TEXT); CREATE TRIGGER Spy AFTER INSERT ON Participant BEGIN INSERT INTO Note VALUES ('participant ' || new.iParticipantID); END;"
	  "CREATE TRIGGER Stop BEFORE INSERT ON Game BEGIN SELECT RAISE(ABORT, 'stopped'); END; CREATE TRIGGER Late AFTER UPDATE ON Game BEGIN DELETE FROM Contact; END;"
	  "CREATE VIEW Wars AS SELECT * FROM War;");
	playGame(31);r=archive();
	assert(r.in&&r.said.find("; archived (game 2 of the file")!=std::string::npos&&in(file,"SELECT count(*) FROM Note;")=="0"&&in(file,"SELECT count(*) FROM Contact;")=="12"&&allIntact(file)==2);
	// (they are there, and they work for a connection that has not switched them off)
	{ sqlite3* db=open(file);int const rc=sqlite3_exec(db,"INSERT INTO Game (szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC) VALUES ('x', 'x', 0, 1, 'RETIRED', 0, 1, 3, 'now');",NULL,NULL,NULL);
	  assert(rc==SQLITE_CONSTRAINT&&sqlite3_extended_errcode(db)==1811&&text(db,"SELECT count(*) FROM Wars;")=="6");(void)rc;closeDb(db); }
	// What a database browser's ANALYZE leaves in the file does not make it another program's.
	change(file,"DROP TRIGGER Stop; DROP TRIGGER Spy; DROP TRIGGER Late; ANALYZE;");assert(in(file,"SELECT count(*) FROM sqlite_schema WHERE name = 'sqlite_stat1';")=="1");
	playGame(32);r=archive();assert(r.in&&r.said.find("; archived (game 3 of the file")!=std::string::npos&&allIntact(file)==3);
	// A file that a later DLL has upgraded: another table, more columns behind the archive's, a higher version. This DLL
	// writes its games into it as before, and leaves the version alone.
	change(file,"CREATE TABLE Later (iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), iLaterID INTEGER NOT NULL, PRIMARY KEY (iArchiveID, iLaterID)) WITHOUT ROWID;"
	  "ALTER TABLE War ADD COLUMN iLater INTEGER; ALTER TABLE Game ADD COLUMN szLater TEXT NOT NULL DEFAULT 'later'; PRAGMA user_version = 7;");
	playGame(33);r=archive();
	assert(r.in&&r.said.find("; archived (game 4 of the file")!=std::string::npos&&in(file,"PRAGMA user_version;")=="7"&&allIntact(file)==4);
	assert(in(file,"SELECT szLater || '|' || (SELECT count(*) || '/' || count(iLater) FROM War WHERE iArchiveID = 4) FROM Game WHERE iArchiveID = 4;")=="later|3/0");
	r=archive("loaded an ended game",true);assert(r.in&&r.kind=="log"&&r.said=="loaded an ended game; archived before (game 4 of the file)");
	std::printf("additions: a trigger and a view do not run, ANALYZE, a file of a later archive version\n");
}

// ---- savegames of the DLL before this one, and rows from after the ending --
// A per-game image of schema version v: the steps of the header up to v, then
// the rows, written by plain statements. (CvDatabaseManager::loadImage takes
// it if the tables' own rules hold for the rows.)
static Bytes image(const std::string& rows,int v=SQL_SCHEMA_VERSION)
{
	sqlite3* db=open(":memory:"); must(db,"PRAGMA page_size = 1024; PRAGMA foreign_keys = ON;");
	for(int i=0;i<GameDatabaseSchema::iNumSteps;i++) { if(GameDatabaseSchema::aSteps[i].iVersion<=v) must(db,GameDatabaseSchema::aSteps[i].szSQL); }
	must(db,rows); std::ostringstream s; s<<"PRAGMA user_version = "<<v<<";"; must(db,s.str());
	assert(text(db,"PRAGMA integrity_check;")=="ok"&&text(db,"PRAGMA foreign_key_check;")=="");
	Bytes const b=imageOf(db); closeDb(db); return b;
}
// A small game as the DLL of schema version 2 left it: four participants (the
// last one a colony), three wars, the ending on turn 100.
static const char* const OLD_ROWS=
 "INSERT INTO Game VALUES (1, 'aaaaaaaaaaaaaaaa', 'AdvCiv.types.1', 0);"
 "INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0), (1, 1, 'LEADER_B', 'CIVILIZATION_B', 0, NULL, 0, 0), (2, 2, 'LEADER_C', 'CIVILIZATION_C', 0, NULL, 0, 0), (3, 3, 'LEADER_D', 'CIVILIZATION_D', 0, 1, 1, 60);"
 "INSERT INTO War (iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, iDeclarerTeamID, iTargetTeamID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iEndTurn, szEndKey, iLoserParticipantID) VALUES (0, 20, 1, 2, 1, 2, 'DIRECT', 'TOTAL', NULL, 31, -40, 50, 'PEACE', NULL), (1, 70, 2, 3, 2, 3, 'HIRED', 'LIMITED', 1, -5, NULL, 90, 'CAPITULATION', 3), (2, 95, 1, 0, 1, 0, 'DIRECT', 'LIMITED', NULL, 12, NULL, NULL, NULL, NULL);"
 "INSERT INTO GameEnd VALUES (1, 100, 'VICTORY', 'VICTORY_CONQUEST', 1, 1, 2);";
// What this DLL records on top of that (schema version 3).
static const char* const NEW_ROWS=
 // XANA: 01-01-2027 (Claude) The settings by their columns, those of version 3: the table has a column more since schema
 // version 8 (szMatch, which these rows leave NULL), and the same rows go into images of versions 3 to 8.
 "INSERT INTO GameSettings (iSingleton, iModID, szModName, szSeries, szSeason, szHandicapKey, szAIHandicapKey, szWorldSizeKey, szClimateKey, szSeaLevelKey, szStartEraKey, "
 "szGameSpeedKey, szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart) "
 "VALUES (1, 14223, 'Test Mod', 'NONE', 'Season 1', 'HANDICAP_NOBLE', 'HANDICAP_NOBLE', 'WORLDSIZE_SMALL', 'CLIMATE_TEMPERATE', 'SEALEVEL_MEDIUM', 'ERA_ANCIENT', 'GAMESPEED_NORMAL', 'CALENDAR_DEFAULT', -4000, 'Fractal.py', 84, 52, 0, 0, 1, 3);"
 "INSERT INTO GameOption VALUES (0, 'GAMEOPTION_AGGRESSIVE_AI'), (1, 'GAMEOPTION_NO_EVENTS'); INSERT INTO GameVictory VALUES (0, 'VICTORY_CONQUEST');"
 "INSERT INTO ParticipantName VALUES (0, 'A' || char(233), 'Civ A'), (1, 'B', 'Civ B'), (2, 'C', NULL), (3, 'D', 'Civ D');"
 "INSERT INTO ParticipantPersonality VALUES (0, 0, 0, 0, 'LEADER_A', 'LEADER_A'), (1, 1, 0, 0, 'LEADER_B', 'LEADER_B'), (2, 2, 0, 0, 'LEADER_C', 'LEADER_C'), (3, 3, 60, 1, 'LEADER_D', 'LEADER_D'), (4, 2, 80, 2, 'LEADER_C', 'LEADER_A');"
 "INSERT INTO ParticipantControl VALUES (0, 0, 0, 0, 'HUMAN'), (1, 0, 40, 1, 'AUTOPLAY');"
 "INSERT INTO Contact VALUES (0, 1, 3, 0), (0, 2, 9, 0), (1, 2, 4, 1), (1, 3, 60, 0), (2, 3, 61, 0);"
 "INSERT INTO WarEvaluation VALUES (0, 2, 31, -40, 1, 2), (1, 1, -5, NULL, 2, 1), (2, 0, 12, NULL, 1, 0);"
 "INSERT INTO LastCityLoss (iParticipantID, iTurn, szCauseKey, iTakerParticipantID) VALUES (3, 91, 'CONQUERED', 2);"
 "INSERT INTO Elimination (iEliminationID, iTurn, iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed) VALUES (0, 91, 3, 'CONQUERED', 2, 140, 1), (1, 100, 2, 'CEDED', 1, 1500, 0);"
 "INSERT INTO ParticipantEnd VALUES (0, 900, 1, 0, 1), (1, 2100, 1, 1, 0), (2, 1500, 1, 1, 0), (3, 0, 0, NULL, NULL);";
// The row that a savegame of the DLL before gets when this DLL loads it.
static const char* const UPGRADED="INSERT INTO SchemaUpgrade (iFromVersion, iToVersion, iTurn) VALUES (2, 3, 100);";
// What the DLL before went on recording after the ending, and what a later
// row of every other kind would look like: a colony that joined on turn 107
// in a slot used before, declared a war, was declared on, paid for a war,
// met others, changed its personality, took a last city and lost its own;
// the end of a war that was running at the ending; an upgrade on a later turn.
static const char* const LATE_ROWS=
 "INSERT INTO Participant VALUES (4, 3, 'LEADER_E', 'CIVILIZATION_E', 0, 2, 1, 107);"
 "INSERT INTO War (iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, iDeclarerTeamID, iTargetTeamID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iEndTurn, szEndKey, iLoserParticipantID) VALUES (3, 108, 4, 0, 40, 0, 'DIRECT', 'TOTAL', NULL, 7, -9, NULL, NULL, NULL), (4, 109, 1, 4, 1, 40, 'HIRED', 'LIMITED', 2, 3, -8, 115, 'CAPITULATION', 4), (5, 110, 0, 2, 0, 2, 'HIRED', 'LIMITED', 4, 1, 2, NULL, NULL, NULL);"
 "UPDATE War SET iEndTurn = 112, szEndKey = 'CAPITULATION', iLoserParticipantID = 0 WHERE iWarID = 2;";
static const char* const LATE_NEW_ROWS=
 "INSERT INTO ParticipantName VALUES (4, 'E', 'Civ E'); INSERT INTO ParticipantPersonality VALUES (5, 4, 107, 3, 'LEADER_E', 'LEADER_E'), (6, 4, 111, 6, 'LEADER_E', 'LEADER_A'), (7, 0, 113, 6, 'LEADER_A', 'LEADER_B');"
 "INSERT INTO ParticipantControl VALUES (2, 0, 105, 3, 'HUMAN'), (3, 4, 107, 3, 'AI');"
 "INSERT INTO Contact VALUES (0, 4, 107, 0), (1, 4, 108, 1), (2, 4, 108, 0);"
 "INSERT INTO WarEvaluation VALUES (3, 0, 7, -9, 5, 0), (4, 4, 3, -8, 1, 6);"
 "INSERT INTO Elimination (iEliminationID, iTurn, iParticipantID, szCauseKey, iTakerParticipantID, iScore, bConfirmed) VALUES (2, 114, 2, 'CONQUERED', 4, 800, 1), (3, 120, 4, 'CEDED', 0, 55, 0);"
 "INSERT INTO SchemaUpgrade (iFromVersion, iToVersion, iTurn) VALUES (2, 3, 125);";
// That game in the file (without the rows from after its ending, whatever the image holds of them)
static const char* const FIXTURE=
 "Game aaaaaaaaaaaaaaaa|AdvCiv.types.1|0|100|VICTORY|VICTORY_CONQUEST|1|1|2|14223|Test Mod|NONE|Season 1|-|HANDICAP_NOBLE|HANDICAP_NOBLE|WORLDSIZE_SMALL|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|ERA_ANCIENT|GAMESPEED_NORMAL|CALENDAR_DEFAULT|-4000|Fractal.py|84|52|0|0|1|3|8|19|2\n"
 "GameOption 0|GAMEOPTION_AGGRESSIVE_AI;1|GAMEOPTION_NO_EVENTS\n"
 "GameVictory 0|VICTORY_CONQUEST\n"
 "SchemaUpgrade \n"
 "Participant 0|0|LEADER_A|CIVILIZATION_A|1|-|0|0|41C3A9|4369762041|900|1|0|1;1|1|LEADER_B|CIVILIZATION_B|0|-|0|0|42|4369762042|2100|1|1|0;2|2|LEADER_C|CIVILIZATION_C|0|-|0|0|43|-|1500|1|1|0;3|3|LEADER_D|CIVILIZATION_D|0|1|1|60|44|4369762044|0|0|-|-\n"
 "ParticipantPersonality 0|0|0|0|LEADER_A|LEADER_A;1|1|0|0|LEADER_B|LEADER_B;2|2|0|0|LEADER_C|LEADER_C;3|3|60|1|LEADER_D|LEADER_D;4|2|80|2|LEADER_C|LEADER_A\n"
 "ParticipantControl 0|0|0|0|HUMAN;1|0|40|1|AUTOPLAY\n"
 "Contact 0|1|3|0;0|2|9|0;1|2|4|1;1|3|60|0;2|3|61|0\n"
 "War 0|20|1|2|DIRECT|TOTAL|-|31|-40|2|31|-40|1|2|50|PEACE|-|-;1|70|2|3|HIRED|LIMITED|1|-5|-|1|-5|-|2|1|90|CAPITULATION|3|-;2|95|1|0|DIRECT|LIMITED|-|12|-|0|12|-|1|0|-|-|-|-\n"
 "Elimination 0|91|3|CONQUERED|2|140|1|-;1|100|2|CEDED|1|1500|0|-\n";
static std::string replaced(std::string s,const std::string& from,const std::string& to) { size_t const at=s.find(from);assert(at!=std::string::npos);s.replace(at,from.size(),to);return s; }
// Loads the image as a savegame's and archives it as CvGame does when an ended game has been loaded
static Result archiveLoaded(const Bytes& img,bool complete=false)
{ bool const loaded=load(img);assert(loaded);(void)loaded;
  if(complete) { g_game.m_eGameState=GAMESTATE_EXTENDED;g_game.m_iTurn=240;g_game.completeDatabase();assert(DB.isValid()); }
  return archive("loaded an ended game",true); }
static void testOldSavegames()
{
	settings();
	const char* const file="old.sqlite";testDatabasePath=file;removeFile(file);
	std::string const oldRows(OLD_ROWS),newRows(NEW_ROWS);
	// 1. The game with everything that this DLL records, written by plain statements: every row is in the file.
	Result r=archiveLoaded(image(oldRows+newRows));
	assert(r.in&&r.kind=="news"&&r.said.find("loaded an ended game; archived (game 1 of the file, record hash ")==0&&allIntact(file)==1);
	if(dumpOf(file,1)!=FIXTURE) { std::cerr<<"expected:\n"<<FIXTURE<<"the file has:\n"<<dumpOf(file,1);assert(false); }
	assert(in(file,COUNTS)=="1/2/1/0/4/5/2/5/3/2");
	std::string const hash=in(file,"SELECT szRecordHash FROM Game;");
	// XANA: 01-01-2027 (Claude) The same game with a Match in its settings: the Match is in the file, and the record hash is
	// the one that the game has without it.
	removeFile(file);r=archiveLoaded(image(oldRows+newRows+"UPDATE GameSettings SET szMatch = 'Final';"));
	assert(r.in&&allIntact(file)==1&&dumpOf(file,1)==replaced(FIXTURE,"|NONE|Season 1|-|","|NONE|Season 1|Final|")&&in(file,"SELECT szRecordHash FROM Game;")==hash);
	// XANA: 12-22-2026 A completed Build A game upgrades only its working notes.
	// XANA: 01-01-2027 (Claude) (to schema version 8, 7 until then: in the note of the upgrade)
	removeFile(file);r=archiveLoaded(image(oldRows+newRows,3),true);
	assert(r.in&&allIntact(file)==1&&dumpOf(file,1)==replaced(FIXTURE,"SchemaUpgrade \n","SchemaUpgrade 3|8|240\n"));
	// The last pre-marker save has a capitulation, a conquest and a mid-war personality change.
	// Neither defeat can be assigned a retrospective event boundary on upgrade.
	removeFile(file);r=archiveLoaded(image(oldRows+newRows,6),true);
	assert(r.in&&allIntact(file)==1&&dumpOf(file,1)==replaced(FIXTURE,"SchemaUpgrade \n","SchemaUpgrade 6|8|240\n"));
	// XANA: 01-01-2027 (Claude) A savegame of the DLL before this one (schema version 7: everything but the Match's column):
	// upgraded at the load, with the note of that, and in the file without a Match, whatever the XML says of one by then.
	defineText("SQL_ARCHIVE_MATCH","Final");removeFile(file);r=archiveLoaded(image(oldRows+newRows,7),true);defineText("SQL_ARCHIVE_MATCH","NONE");
	assert(r.in&&allIntact(file)==1&&dumpOf(file,1)==replaced(FIXTURE,"SchemaUpgrade \n","SchemaUpgrade 7|8|240\n")&&in(file,"SELECT typeof(szMatch) FROM Game;")=="null");
	// The upgrade row alone cannot excuse standings missing from a game begun under Build A.
	removeFile(file);r=archiveLoaded(image(oldRows+newRows+"DELETE FROM ParticipantEnd WHERE iParticipantID = 1;",3),true);
	assert(is(refusal(r),"incomplete (check 9)|0")&&fileBytes(file).empty());
	// 2. A savegame from extended play, with rows of every kind from after the ending: the file gets the game as it ended. The late
	// rows stay out, the end of a war that ended later too, the foreign keys hold, and but for the upgrade's row the record is the same.
	removeFile(file);r=archiveLoaded(image(oldRows+newRows+LATE_ROWS+LATE_NEW_ROWS+
		"UPDATE War SET iPersonalitiesBefore = 7 WHERE iWarID = 2;"));
	assert(r.in&&allIntact(file)==1&&in(file,COUNTS)=="1/2/1/1/4/5/2/5/3/2");
	assert(dumpOf(file,1)==replaced(FIXTURE,"SchemaUpgrade \n","SchemaUpgrade 2|3|125\n")&&in(file,"SELECT szRecordHash FROM Game;")!=hash);
	{ sqlite3* db=open(file);must(db,"DELETE FROM SchemaUpgrade;");assert(recordHash(db,1,2)==hash);closeDb(db); }
	// (in the image they are all there)
	assert(game("SELECT (SELECT count(*) FROM Participant) || '/' || (SELECT count(*) FROM War) || '/' || (SELECT count(*) FROM Contact) || '/' || (SELECT count(*) FROM Elimination) || '/' || (SELECT iEndTurn FROM War WHERE iWarID = 2);")=="5/6/8/4/112");
	// Rows of the ending's own turn cannot be told apart from the game's, and stay.
	removeFile(file);r=archiveLoaded(image(oldRows+UPGRADED+"INSERT INTO Participant VALUES (4, 3, 'LEADER_E', 'CIVILIZATION_E', 0, 2, 1, 100); INSERT INTO War (iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, iDeclarerTeamID, iTargetTeamID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iEndTurn, szEndKey, iLoserParticipantID) VALUES (3, 100, 4, 0, 40, 0, 'DIRECT', 'TOTAL', NULL, 7, -9, 100, 'PEACE', NULL);"));
	assert(r.in&&in(file,COUNTS)=="1/0/0/1/5/0/0/0/4/0"&&in(file,"SELECT iEndTurn || szEndKey FROM War WHERE iWarID = 3;")=="100PEACE"&&allIntact(file)==1);
	// 3. A savegame of the DLL before, upgraded, with nothing of version 3 but the upgrade's row: archived, and what was
	// never recorded is NULL there (settings, names, scores, evaluations), its lists empty.
	removeFile(file);r=archiveLoaded(image(oldRows+UPGRADED));
	assert(r.in&&in(file,COUNTS)=="1/0/0/1/4/0/0/0/3/0"&&allIntact(file)==1);
	assert(in(file,"SELECT quote(iModID) || quote(szModName) || quote(szSeries) || quote(szHandicapKey) || quote(iStartYear) || quote(bUWAI) || quote(iMajorCivsAtStart) || iWinnerParticipantID || (SELECT count(szLeaderName) + count(szCivName) + count(iScore) + count(bAlive) + count(iTeamLeaderParticipantID) + count(bAutoPlay) FROM Participant) "
	  "|| (SELECT count(iAgainstParticipantID) + count(iDeclarerBaseUtility) + count(iTargetBaseUtility) + count(iDeclarerPersonalityID) + count(iAgainstPersonalityID) FROM War) || (SELECT count(iDeclarerUtility) FROM War) FROM Game;")=="NULLNULLNULLNULLNULLNULLNULL1003");
	std::string const bare=in(file,"SELECT szRecordHash FROM Game;");
	// ... the same with its rows from extended play: the same record
	removeFile(file);r=archiveLoaded(image(oldRows+LATE_ROWS+UPGRADED));
	assert(r.in&&in(file,COUNTS)=="1/0/0/1/4/0/0/0/3/0"&&in(file,"SELECT szRecordHash FROM Game;")==bare&&allIntact(file)==1);
	// 4. A real savegame of schema version 2, as the game loads it: upgraded, then completed with its names and settings
	// (CvGame::completeDatabase), then archived. A colony of extended play and its war stay out; a war that was running at
	// the ending has no end, whatever came later.
	{ const char* const ended=
	    "INSERT INTO Game VALUES (1, '0123456789abcdef', 'AdvCiv.types.1', 0);"
	    "INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0), (1, 1, 'LEADER_B', 'CIVILIZATION_B', 0, NULL, 0, 0), (2, 2, 'LEADER_C', 'CIVILIZATION_C', 0, NULL, 0, 0), (3, 3, 'LEADER_D', 'CIVILIZATION_D', 0, 0, 1, 120), (4, 2, 'LEADER_E', 'CIVILIZATION_E', 0, 1, 1, 220);"
	    "INSERT INTO War (iWarID, iStartTurn, iDeclarerParticipantID, iTargetParticipantID, iDeclarerTeamID, iTargetTeamID, szCauseKey, szWarPlanKey, iSponsorParticipantID, iDeclarerUtility, iTargetUtility, iEndTurn, szEndKey, iLoserParticipantID) VALUES (0, 40, 0, 1, 0, 1, 'DIRECT', 'TOTAL', NULL, 37, -12, 90, 'CAPITULATION', 1), (1, 200, 3, 1, 3, 1, 'HIRED', 'LIMITED', 0, NULL, NULL, 230, 'PEACE', NULL), (2, 225, 4, 0, 2, 0, 'DIRECT', 'TOTAL', NULL, 5, NULL, NULL, NULL, NULL);"
	    "INSERT INTO GameEnd VALUES (1, 210, 'VICTORY', 'VICTORY_CONQUEST', 0, 1, 2);";
	  removeFile(file);size_t const lines=gDLL->m_log.size();
	  r=archiveLoaded(image(ended,2),true);
	  assert(gDLL->m_log[lines+1].find("sqlite.log: loaded and upgraded from version 2: thread 1")==0&&lastLog().find("sqlite.log: loaded an ended game; archived (game 1 of the file")==0);
	  assert(r.in&&r.kind=="news"&&r.screen=="loaded an ended game; archived"&&allIntact(file)==1&&in(file,COUNTS)=="1/2/2/1/4/0/0/0/2/0");
	  std::string const expect=
	   "Game 0123456789abcdef|AdvCiv.types.1|0|210|VICTORY|VICTORY_CONQUEST|0|1|2|14223|Test Mod|League|-|-|HANDICAP_NOBLE|HANDICAP_DEITY|WORLDSIZE_STANDARD|CLIMATE_TEMPERATE|SEALEVEL_MEDIUM|ERA_ANCIENT|GAMESPEED_NORMAL|CALENDAR_DEFAULT|-4000|Fractal.py|84|52|500|0|1|3|8|19|2\n"
	   "GameOption 0|GAMEOPTION_AGGRESSIVE_AI;1|GAMEOPTION_NO_EVENTS\nGameVictory 0|VICTORY_CONQUEST;1|VICTORY_DOMINATION\nSchemaUpgrade 2|8|240\n"
	   "Participant 0|0|LEADER_A|CIVILIZATION_A|1|-|0|0|416C6578616E646572|477265656365|-|-|-|-;1|1|LEADER_B|CIVILIZATION_B|0|-|0|0|426AC3B6726E|4E6F7276C3A86765|-|-|-|-;"
	   "2|2|LEADER_C|CIVILIZATION_C|0|-|0|0|E7A7A6E5A78BE79A87|4368696E61|-|-|-|-;3|3|LEADER_D|CIVILIZATION_D|0|0|1|120|4469646F20F09F8EB2|4361727468616765|-|-|-|-\n"
	   "ParticipantPersonality \nParticipantControl \nContact \n"
	   "War 0|40|0|1|DIRECT|TOTAL|-|37|-12|-|-|-|-|-|90|CAPITULATION|1|-;1|200|3|1|HIRED|LIMITED|0|-|-|-|-|-|-|-|-|-|-|-\nElimination \n";
	  if(dumpOf(file,1)!=expect) { std::cerr<<"expected:\n"<<expect<<"the file has:\n"<<dumpOf(file,1);assert(false); }
	  // The same savegame without the completion (no test of the game does that; it shows what the rule is for): a database
	  // that says "never upgraded" and has no settings has not been recorded as this DLL records.
	  removeFile(file);r=archiveLoaded(image(ended,2));assert(is(refusal(r),"incomplete (check 9)|0")&&fileBytes(file).empty());
	  // A savegame of schema version 1 has no ending on record, whatever the game's state is.
	  removeFile(file);r=archiveLoaded(image("INSERT INTO Game VALUES (1, '0123456789abcdef', 'AdvCiv.types.1', 0); INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0);",1),true);
	  assert(is(refusal(r),"no ending|0")&&fileBytes(file).empty()); }
	// 5. A game that was recorded from its start and lacks something: not archived (see testRefusals); here for the game of the plain
	// statements, each of the three, and with an upgrade's row archived as it is.
	{ removeFile(file);r=archiveLoaded(image(oldRows+newRows));assert(r.in);Bytes const with=fileBytes(file);
	  const char* const lacks[]={"DELETE FROM ParticipantName WHERE iParticipantID = 2;","DELETE FROM ParticipantEnd WHERE iParticipantID = 3;","DELETE FROM GameSettings;"};
	  for(int i=0;i<3;i++) { r=archiveLoaded(image(oldRows+newRows+lacks[i]+"UPDATE Game SET szGameID = 'ffffffffffffffff';"));assert(is(refusal(r),"incomplete (check 9)|0")&&fileBytes(file)==with); }
	  r=archiveLoaded(image(oldRows+newRows+lacks[0]+lacks[1]+lacks[2]+UPGRADED+"UPDATE Game SET szGameID = 'ffffffffffffffff';"));
	  assert(r.in&&in(file,"SELECT count(*) || '/' || count(szLeaderName) || '/' || count(bAlive) FROM Participant WHERE iArchiveID = 2;")=="4/3/3"&&allIntact(file)==2); }
	// 6. A participant that the file's table drops without a word, where no other row needs it: the count notices.
	{ removeFile(file);sqlite3* db=open(file);makeArchive(db,"PRIMARY KEY (iArchiveID, iParticipantID), ","PRIMARY KEY (iArchiveID, iParticipantID), UNIQUE (iArchiveID, iTurnJoined, iGeneration) ON CONFLICT IGNORE, ");closeDb(db);Bytes const made=fileBytes(file);
	  r=archiveLoaded(image("INSERT INTO Game VALUES (1, 'bbbbbbbbbbbbbbbb', 'AdvCiv.types.1', 0); INSERT INTO Participant VALUES (0, 0, 'LEADER_A', 'CIVILIZATION_A', 1, NULL, 0, 0), (1, 1, 'LEADER_B', 'CIVILIZATION_B', 0, NULL, 0, 0);"
	    "INSERT INTO GameEnd VALUES (1, 100, 'RETIRED', NULL, NULL, 0, 1);"+std::string(UPGRADED)));
	  assert(is(refusal(r),"incomplete (check 3)|0")&&fileBytes(file)==made); }
	// 7. A rule of a later archive version that a game of this DLL cannot meet: the file's own tables refuse the game.
	{ removeFile(file);sqlite3* db=open(file);makeArchive(db);must(db,"ALTER TABLE main.Elimination ADD COLUMN iNeeded INTEGER NOT NULL DEFAULT 0 CHECK (iNeeded > 0);");closeDb(db);Bytes const made=fileBytes(file);
	  r=archiveLoaded(image(oldRows+newRows));assert(is(refusal(r),"write failed (the game's other rows)|275")&&fileBytes(file)==made); }
	// 8. No column that the savegame may leave empty is NOT NULL in the file (the copy would fail on such a game). Asked of
	// the two sets of tables themselves, with an image attached as the copy has it.
	{ removeFile(file);sqlite3* a=open(file);makeArchive(a);must(a,"ATTACH DATABASE ':memory:' AS game;");
	  Bytes const img=image(oldRows+newRows);unsigned char* p=static_cast<unsigned char*>(sqlite3_malloc64(img.size()));assert(p!=NULL);std::memcpy(p,img.data(),img.size());
	  int rc=sqlite3_deserialize(a,"game",p,static_cast<sqlite3_int64>(img.size()),static_cast<sqlite3_int64>(img.size()),SQLITE_DESERIALIZE_FREEONCLOSE);assert(rc==SQLITE_OK);(void)rc;
	  assert(text(a,"WITH Source (szGameTable, szArchiveTable, bLeftJoined) AS (VALUES ('Game', 'Game', 0), ('GameEnd', 'Game', 0), ('GameSettings', 'Game', 1), ('GameOption', 'GameOption', 0), ('GameVictory', 'GameVictory', 0), ('SchemaUpgrade', 'SchemaUpgrade', 0), "
	    "('Participant', 'Participant', 0), ('ParticipantName', 'Participant', 1), ('ParticipantEnd', 'Participant', 1), ('ParticipantPersonality', 'ParticipantPersonality', 0), ('ParticipantControl', 'ParticipantControl', 0), ('Contact', 'Contact', 0), "
	    "('War', 'War', 0), ('WarEvaluation', 'War', 1), ('Elimination', 'Elimination', 0)) "
	    "SELECT s.szGameTable || '.' || g.name FROM Source AS s JOIN pragma_table_info(s.szGameTable, 'game') AS g JOIN pragma_table_info(s.szArchiveTable, 'main') AS a ON a.name = g.name "
	    "WHERE a.\"notnull\" = 1 AND a.pk = 0 AND (s.bLeftJoined = 1 OR (g.\"notnull\" = 0 AND g.pk = 0) OR (s.szGameTable = 'War' AND g.name IN ('iEndTurn', 'szEndKey', 'iLoserParticipantID'))) ORDER BY 1;")=="");
	  // And every column of the savegame's tables has its place in the file, but for the keys that only the savegame
	  // needs (the row of a table with one row, a war's two team numbers) and the working table of last cities.
	  assert(text(a,"SELECT group_concat(m.name || '.' || c.name, ' ') FROM game.sqlite_schema AS m JOIN pragma_table_info(m.name, 'game') AS c WHERE m.type = 'table' AND m.name <> 'LastCityLoss' AND m.name NOT LIKE 'Seed%' "
	    "AND NOT EXISTS (SELECT 1 FROM main.sqlite_schema AS t JOIN pragma_table_info(t.name, 'main') AS d WHERE t.type = 'table' AND d.name = c.name AND t.name = CASE m.name WHEN 'GameEnd' THEN 'Game' WHEN 'GameSettings' THEN 'Game' "
	    "WHEN 'ParticipantName' THEN 'Participant' WHEN 'ParticipantEnd' THEN 'Participant' WHEN 'WarEvaluation' THEN 'War' ELSE m.name END);")=="Game.iSingleton War.iDeclarerTeamID War.iTargetTeamID GameEnd.iSingleton GameSettings.iSingleton");
	  // No statement of the copy, of the checks or of the hash needs SQLite's temporary storage, an automatic index or its sorter.
	  std::vector<std::string> all;all.push_back(ArchiveDatabaseSchema::szFindGame);all.push_back(ArchiveDatabaseSchema::szHighestArchiveID);
	  for(int i=0;i<ArchiveDatabaseSchema::iNumCheckRows;i++) all.push_back(ArchiveDatabaseSchema::aCheckRows[i]);
	  all.push_back(ArchiveDatabaseSchema::szCopyGame);all.push_back(ArchiveDatabaseSchema::szStoreHash);all.push_back(ArchiveDatabaseSchema::szStoredHash);
	  for(int i=0;i<ArchiveDatabaseSchema::iNumCopyRows;i++) all.push_back(ArchiveDatabaseSchema::aCopyRows[i]);
	  for(int i=0;i<ArchiveDatabaseSchema::iNumRecordHash1;i++) all.push_back(ArchiveDatabaseSchema::aRecordHash1[i]);
	  for(int i=0;i<ArchiveDatabaseSchema::iNumRecordHash2Extra;i++) all.push_back(ArchiveDatabaseSchema::aRecordHash2Extra[i]);
	  all.push_back("INSERT INTO main.GameOption SELECT iArchiveID, iOptionID + 100, szOptionKey FROM main.GameOption;");   // (the control: this one needs a temporary table)
	  assert(all.size()==38);
	  for(size_t i=0;i<all.size();i++)
	  { sqlite3_stmt* s=NULL;rc=sqlite3_prepare_v2(a,("EXPLAIN "+all[i]).c_str(),-1,&s,NULL);assert(rc==SQLITE_OK);int bad=0;
	    while((rc=sqlite3_step(s))==SQLITE_ROW) { std::string const op=reinterpret_cast<const char*>(sqlite3_column_text(s,1)); if(op=="OpenEphemeral"||op=="OpenAutoindex"||op=="SorterOpen"||op=="OpenPseudo"||op=="VOpen") bad++; }
	    sqlite3_finalize(s);if((bad>0)!=(i+1==all.size())) { std::fprintf(stderr,"temporary storage: %s\n",all[i].c_str());assert(false); } }
	  closeDb(a); }
	// 9. Every cell of a copied game that has a row in every table, beside two other games.
	{ removeFile(file);r=archiveLoaded(image(oldRows+UPGRADED));assert(r.in);playGame(40);r=archive();assert(r.in);
	  r=archiveLoaded(image(oldRows+newRows+LATE_ROWS+LATE_NEW_ROWS+"UPDATE Game SET szGameID = 'eeeeeeeeeeeeeeee';"));assert(r.in&&allIntact(file)==3);
	  sqlite3* db=open(file);testEveryCell(db,3,170);closeDb(db); }
	std::printf("old savegames: rows from after the ending stay out, a savegame of schema version 2, what was never recorded, incomplete games, no temporary storage\n");
}

// ---- other processes ------------------------------------------------------
// Another program that holds the file: this test's own binary, run as
// "hold <file> <how> <release file>". It says "holding" once it has its lock
// and lets go when the release file appears (or after half a minute, so that
// it does not outlive a test that has failed).
struct Holder
{ FILE* m_pipe; std::string m_release;
  Holder(const char* file,const char* how):m_pipe(NULL),m_release(std::string(file)+".release")
  { std::remove(m_release.c_str());std::string const command=g_self+" hold "+file+" "+how+" "+m_release;
    m_pipe=popen(command.c_str(),"r");assert(m_pipe!=NULL);
    char line[64];bool const holding=(std::fgets(line,sizeof(line),m_pipe)!=NULL&&std::string(line)=="holding\n");assert(holding);(void)holding; }
  void release() { writeFile(m_release,"x");int const status=pclose(m_pipe);m_pipe=NULL;assert(WIFEXITED(status)&&WEXITSTATUS(status)==0);(void)status;std::remove(m_release.c_str()); }
  ~Holder() { assert(m_pipe==NULL); } };
static int holdMode(const char* file,const std::string& how,const char* release)
{ sqlite3* db=NULL;if(sqlite3_open_v2(file,&db,SQLITE_OPEN_READWRITE,NULL)!=SQLITE_OK) return 2;
  // ("locks": the locks of an exclusive holder, taken through the file layer itself, for a file that SQLite cannot read
  // as a database: no statement would get them)
  sqlite3_file* held=NULL;
  if(how=="locks")
  { if(sqlite3_file_control(db,"main",SQLITE_FCNTL_FILE_POINTER,&held)!=SQLITE_OK||held==NULL||held->pMethods==NULL) return 3;
    if(held->pMethods->xLock(held,SQLITE_LOCK_SHARED)!=SQLITE_OK||held->pMethods->xLock(held,SQLITE_LOCK_RESERVED)!=SQLITE_OK||held->pMethods->xLock(held,SQLITE_LOCK_EXCLUSIVE)!=SQLITE_OK) return 3; }
  else must(db,how=="immediate"?"BEGIN IMMEDIATE;":how=="exclusive"?"BEGIN EXCLUSIVE;":"BEGIN; SELECT count(*) FROM sqlite_schema;");
  std::cout<<"holding"<<std::endl;
  double const start=now();
  while(access(release,F_OK)!=0) { if(now()-start>30.0) return 4; usleep(2000); }
  if(held!=NULL) { if(held->pMethods->xUnlock(held,SQLITE_LOCK_NONE)!=SQLITE_OK) return 3; }
  else must(db,"ROLLBACK;");
  closeDb(db);return 0; }
// A game that is archived by a process of its own: "race <file> <game> <start
// file> <second chance>". It plays the game, says "ready", waits for the start
// file and prints what archiveGame's event says.
static int raceMode(const char* file,int number,const char* start,bool second)
{ settings();testDatabasePath=file;playGame(number);
  std::cout<<"ready"<<std::endl;
  double const since=now();
  while(access(start,F_OK)!=0) { if(now()-since>30.0) return 4; usleep(200); }
  Result const r=archive("race",second,5000);
  std::cout<<r.said<<"|"<<r.code<<"|"<<r.kind<<std::endl;return 0; }
struct Racer
{ FILE* m_pipe;
  Racer(const char* file,int number,const char* start,bool second=false):m_pipe(NULL)
  { std::ostringstream command;command<<g_self<<" race "<<file<<" "<<number<<" "<<start<<" "<<(second?1:0);
    m_pipe=popen(command.str().c_str(),"r");assert(m_pipe!=NULL);
    char line[64];bool const ready=(std::fgets(line,sizeof(line),m_pipe)!=NULL&&std::string(line)=="ready\n");assert(ready);(void)ready; }
  std::string result() { char line[256];bool const told=(std::fgets(line,sizeof(line),m_pipe)!=NULL);assert(told);(void)told;int const status=pclose(m_pipe);m_pipe=NULL;assert(WIFEXITED(status)&&WEXITSTATUS(status)==0);(void)status;
    std::string s(line);assert(!s.empty()&&s[s.size()-1]=='\n');return s.substr(0,s.size()-1); } };
// A writer that dies in the middle of its write: "die <file> <game>". SQLite's
// file layer is asked to delete the journal when everything is in the file and
// before the write counts; this process ends there, as if it had been killed.
static int dieOnDelete(sqlite3_vfs*,const char* name,int) { std::string const s(name);if(s.size()>8&&s.compare(s.size()-8,8,"-journal")==0) _exit(3);return SQLITE_OK; }
static int dieMode(const char* file,int number)
{ static sqlite3_vfs shim=*sqlite3_vfs_find(NULL);shim.zName="dies";shim.xDelete=dieOnDelete;
  int const rc=sqlite3_vfs_register(&shim,1);assert(rc==SQLITE_OK);(void)rc;
  settings();testDatabasePath=file;playGame(number);
  DB.archiveGame("dying",false,300);return 0; }      // (not reached)
static void killedWriter(const char* file,int number)
{ std::ostringstream command;command<<g_self<<" die "<<file<<" "<<number;int const status=std::system(command.str().c_str());
  assert(WIFEXITED(status)&&WEXITSTATUS(status)==3);(void)status; }

static void testProcesses()
{
	settings();
	const char* const file="held.sqlite";testDatabasePath=file;removeFile(file);
	playGame(50);Result r=archive();assert(r.in);
	// 1. Another program holds the write lock (a database browser with a change that it has not saved). A game that is not
	// in the file waits for the time that it was given and gives up; the file is left as it is. Afterwards it is archived.
	{ Bytes const before=fileBytes(file);playGame(51);
	  Holder holder(file,"immediate");
	  r=archive("game ended: VICTORY, turn 210",false,400);
	  assert(!r.in&&r.said=="game ended: VICTORY, turn 210; NOT archived: file busy (BEGIN IMMEDIATE)"&&r.screen=="game ended: VICTORY, turn 210; NOT archived: file busy"&&r.code==5);
	  assert(r.details.find(" SQLite error 5 (database is locked).")!=std::string::npos&&r.seconds>=0.2&&r.seconds<3.0&&fileBytes(file)==before);
	  // A second chance for a game that the file has does not wait for the lock, and reports no failure ...
	  playGame(50);r=archive("loaded an ended game",true,2000);
	  assert(r.in&&r.kind=="log"&&r.said=="loaded an ended game; archived before (game 1 of the file)"&&r.seconds<1.0&&fileBytes(file)==before);
	  // ... while at an ending the same game waits like any other (the look without a lock is the second chance's)
	  r=archive("game ended: VICTORY, turn 210",false,400);assert(is(refusal(r),"file busy (BEGIN IMMEDIATE)|5")&&r.seconds>=0.2);
	  // ... and a second chance for a game that the file does not have waits and fails
	  playGame(51);r=archive("loaded an ended game",true,400);assert(is(refusal(r),"file busy (BEGIN IMMEDIATE)|5")&&r.kind=="problem"&&fileBytes(file)==before);
	  holder.release();
	  r=archive("loaded an ended game",true,400);assert(r.in&&r.kind=="news"&&allIntact(file)==2); }
	// 2. Another program holds the file exclusively: not even a look is possible.
	{ Bytes const before=fileBytes(file);playGame(52);
	  Holder holder(file,"exclusive");
	  r=archive("game ended: VICTORY, turn 210",false,400);assert(is(refusal(r),"file busy (ATTACH)|5")&&r.seconds>=0.2&&r.seconds<3.0&&fileBytes(file)==before);
	  playGame(50);r=archive("loaded an ended game",true,400);assert(is(refusal(r),"file busy (ATTACH)|5")&&fileBytes(file)==before);
	  holder.release();
	  playGame(52);r=archive();assert(r.in&&allIntact(file)==3); }
	// 3. Another program is reading the file (an open read transaction): the copy is made, and its commit cannot get through.
	// Nothing of it stays, in the file or beside it.
	{ Bytes const before=fileBytes(file);playGame(53);
	  Holder holder(file,"read");
	  r=archive("game ended: VICTORY, turn 210",false,400);assert(is(refusal(r),"file busy (COMMIT)|5")&&r.seconds>=0.2&&r.seconds<3.0&&fileBytes(file)==before&&!exists(journalOf(file)));
	  playGame(50);r=archive("loaded an ended game",true,400);assert(r.in&&r.kind=="log"&&fileBytes(file)==before);
	  holder.release();
	  playGame(53);r=archive();assert(r.in&&allIntact(file)==4); }
	// 4. Two processes at once, ten times each: two games into a file that is not there (one of them makes it), two games
	// into a file that is, and the same game twice (one writes it, the other one finds it), as an ending and as a second chance.
	{ const char* const raced="raced.sqlite";const char* const start="raced.start";int made=0,found=0;
	  for(int round=0;round<40;round++)
	  { int const kind=round%4;std::remove(start);
	    if(kind==0||kind==2) removeFile(raced);
	    int const before=exists(raced)?allIntact(raced):0;
	    int const a=100+2*round,b=(kind<2?a+1:a);
	    Racer first(raced,a,start,kind==3),second(raced,b,start,kind==3);
	    writeFile(start,"x");
	    std::string const one=first.result(),two=second.result();std::remove(start);
	    bool const wroteOne=(one.find("race; archived (game ")==0),wroteTwo=(two.find("race; archived (game ")==0);
	    bool const hadOne=(one.find("race; archived before (game ")==0),hadTwo=(two.find("race; archived before (game ")==0);
	    bool ok;
	    if(kind<2) ok=(wroteOne&&wroteTwo&&allIntact(raced)==before+2);
	    else ok=(((wroteOne&&hadTwo)||(hadOne&&wroteTwo))&&allIntact(raced)==before+1);
	    if(!ok) { std::fprintf(stderr,"round %d: \"%s\" and \"%s\", %d games\n",round,one.c_str(),two.c_str(),allIntact(raced));assert(false); }
	    if(kind==0) made++;
	    if(kind>=2) found++;
	    assert(!exists(journalOf(raced))&&in(raced,"SELECT count(*) || '/' || count(DISTINCT szGameID) || '/' || max(iArchiveID) FROM Game;")==(kind==0?"2/2/2":kind==1?"4/4/4":kind==2?"1/1/1":"2/2/2")); }
	  std::printf("two processes at once: %d times a new file, %d times the same game; every game in the file once\n",made,found); }
	// 5. A writer that is killed in the middle of the first write to a file: the file is all there, and beside it the journal
	// that says "not yet". The next write finds that, SQLite puts the file right (empty again), and the game is archived.
	{ const char* const killed="killed.sqlite";removeFile(killed);
	  killedWriter(killed,60);assert(exists(killed)&&exists(journalOf(killed))&&fileBytes(killed).size()>=11*4096);
	  Bytes const whole=fileBytes(killed),journal=fileBytes(journalOf(killed));
	  testDatabasePath=killed;playGame(61);r=archive();
	  assert(r.in&&r.said.find("; archived (game 1 of the file")!=std::string::npos&&!exists(journalOf(killed))&&allIntact(killed)==1&&in(killed,"SELECT szGameID FROM Game;")==gameID());
	  // The same state with the file's first bytes not there yet (a machine that lost power can leave that): the file is no
	  // database by its first bytes, but the journal beside it says what happened, and SQLite puts it right as well.
	  for(int zeroed=0;zeroed<2;zeroed++)
	  { removeFile(killed);Bytes torn(whole);torn.replace(0,zeroed==0?100:4096,Bytes(zeroed==0?100:4096,'\0'));writeFile(killed,torn);writeFile(journalOf(killed),journal);
	    r=archive(zeroed==0?"game ended: VICTORY, turn 210":"loaded an ended game",zeroed==1);
	    assert(r.in&&r.said.find("; archived (game 1 of the file")!=std::string::npos&&!exists(journalOf(killed))&&allIntact(killed)==1);
	    // ... and without that journal the same bytes are a file that is left alone (see testRefusals)
	    assert(leftAlone(killed,torn,"not SQLite (the file's first bytes)|0")); }
	  // That torn file and its journal while another program holds the file exclusively (one that is putting it right,
	  // say): SQLite cannot have its look. The reason says that the file is busy, not that it is no database, and
	  // nothing is touched. When the other program lets go, the game is archived.
	  { removeFile(killed);Bytes torn(whole);torn.replace(0,100,Bytes(100,'\0'));writeFile(killed,torn);writeFile(journalOf(killed),journal);
	    Holder holder(killed,"locks");
	    r=archive("game ended: VICTORY, turn 210",false,400);
	    assert(is(refusal(r),"file busy (the recovery of a journal)|5")&&r.seconds>=0.2&&r.seconds<3.0&&fileBytes(killed)==torn&&fileBytes(journalOf(killed))==journal);
	    holder.release();
	    r=archive();assert(r.in&&r.said.find("; archived (game 1 of the file")!=std::string::npos&&!exists(journalOf(killed))&&allIntact(killed)==1); }
	  // A journal that is no journal beside a file that is no database: SQLite gets its look, and the file stays as it is.
	  { removeFile(killed);Bytes const letter(5000,'x');writeFile(killed,letter);writeFile(journalOf(killed),Bytes(600,'j'));
	    r=archive();assert(is(refusal(r),"not SQLite (the file's first bytes)|0")&&fileBytes(killed)==letter); }
	  // A journal left beside an empty file (a write that died before anything reached the file): a new archive.
	  { removeFile(killed);writeFile(killed,Bytes());writeFile(journalOf(killed),journal);
	    r=archive();assert(r.in&&!exists(journalOf(killed))&&allIntact(killed)==1); }
	  // A writer that is killed while it adds a game to a file that has one: the next write finds the file as it was before
	  // (the first game whole), and adds its own.
	  removeFile(killed);playGame(61);r=archive();assert(r.in);Bytes const one=fileBytes(killed);
	  killedWriter(killed,62);assert(exists(journalOf(killed))&&fileBytes(killed)!=one);
	  playGame(63);r=archive("loaded an ended game",true);
	  assert(r.in&&r.said.find("; archived (game 2 of the file")!=std::string::npos&&!exists(journalOf(killed))&&allIntact(killed)==2&&dumpOf(killed,2)==dumpOfGame());
	  playGame(61);assert(dumpOf(killed,1)==dumpOfGame());
	  testDatabasePath=file; }
	std::printf("other processes: a write lock, an exclusive lock and a reader held by another process; two writers at once; a writer that was killed\n");
}

// ---- sizes ---------------------------------------------------------------
// A whole game of 18 civs, as tests/test_sqlite_savegame.py plays it for its
// size: every pair has met (153 contacts), 32 wars with an evaluation, 40
// changes of personality, 12 civs conquered, a victory.
static void playLargeGame(int number)
{ g_testPlayers.clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();g_game.m_eGameState=GAMESTATE_ON;g_game.m_scores.clear();
  for(int i=0;i<18;i++) { g_testPlayers.push_back(CvPlayer(i,i%5,i%5,true,false,i==0));g_testTeams[i].m_bAlive=true;g_testTeams[i].m_eLeader=P(i);g_game.m_scores[i]=1000+i; }
  g_clock.dwLowDateTime=5000u+static_cast<unsigned>(number);newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=0;g_game.registerInDatabase();
  for(int i=0;i<18;i++) for(int j=i+1;j<18;j++) { g_game.m_iTurn=1+i+j;meet(i,j); }
  for(int k=0;k<40;k++) { g_game.m_iTurn=50+k;g_testPlayers[static_cast<size_t>(k%18)].m_ePersonality=static_cast<LeaderHeadTypes>((k+1+k%18)%5);g_game.recordPersonality(g_testPlayers[static_cast<size_t>(k%18)]); }
  for(int k=0;k<32;k++) { int const a=k%18,b=(k*7+5)%18;if(a==b) continue;g_game.m_iTurn=100+k;
    g_game.recordWar(P(a),P(b),a,b,true,false,false,NO_PLAYER,WARPLAN_TOTAL,40-k,-k,P(b),40-k,-k,g_game.personalityOnRecord(P(a)),g_game.personalityOnRecord(P(b))); }
  for(int k=1;k<=12;k++) { g_game.m_iTurn=200+k;loseLastCity(static_cast<size_t>(k),17,true);die(static_cast<size_t>(k)); }
  g_game.m_iTurn=300;win(17);assert(DB.isValid()&&SQLGameData().isEnded()); }
static void testSizes()
{
	settings();
	const char* const file="sizes.sqlite";testDatabasePath=file;removeFile(file);
	int sizes[101];std::string rows;double seconds=0;
	for(int n=1;n<=100;n++)
	{ playLargeGame(n);Result const r=archive();assert(r.in);seconds+=r.seconds;sizes[n]=static_cast<int>(fileBytes(file).size());
	  if(n==1) rows=in(file,COUNTS); }
	assert(is(rows,"1/2/2/0/18/55/2/153/32/12")&&allIntact(file)==100);
	std::printf("sizes: a file with one game of 18 civs (rows %s; its image has %d bytes) %d bytes, with 2 games %d, with 10 games %d, with 100 games %d: %d bytes a game; one write takes %.1f ms\n",
	  rows.c_str(),static_cast<int>(imageOf(raw()).size()),sizes[1],sizes[2],sizes[10],sizes[100],(sizes[100]-sizes[10])/90,seconds*10.0);
	{ double const start=now();int const games=allIntact(file);std::printf("sizes: %d record hashes checked in %.0f ms\n",games,(now()-start)*1000.0); }
	// XANA: 12-21-2026 (Claude) (step A14) What the load of an ended game costs when the file has the game, which
	// is the ordinary case: the look of a second chance, here for the last of the 100 games; not a byte changes.
	{ Bytes const before=fileBytes(file);double look=0;
	  for(int k=0;k<20;k++) { Result const r=archive("loaded an ended game",true);assert(r.in&&is(r.said,"loaded an ended game; archived before (game 100 of the file)")&&r.kind=="log");look+=r.seconds; }
	  assert(fileBytes(file)==before);std::printf("sizes: the look of a second chance for a game that the file of 100 games has takes %.1f ms\n",look*50.0); }
}

// ---- the docs' queries ------------------------------------------------------
// XANA: 12-21-2026 The summary's queries for a database browser (Claude)
// The file on which the driver runs the three queries of docs/SQLiteGameDatabase.md
// ("What a new game would receive: three queries for a database browser"), with
// Python's own SQLite: thirteen games, recorded by the functions of CvGame.cpp
// and written by archiveGame. Ten are in the queries' window, the newest ten of
// this mod's ID and ruleset key, in four shapes (plainGame, warsGame, autoGame,
// and a savegame of the DLL before this one, OLD_ROWS, archived when it is loaded).
// Three must not count: the oldest game, which is the eleventh of its kind; a game
// of another mod ID; and a game whose ruleset key a hand has changed in the file.
// What the queries must give is spelled out in the driver (QUERY_LEADERS,
// QUERY_PAIRS, QUERY_ENDINGS): a change to a game here changes the numbers there.
// A new database and one player per leader given, on turn 0 and not registered
// yet: slot 0 is a person's, every slot a team by itself. The scores that the
// game has stored, by slot: 900, 2100, 1500, 140, 310.
static void setUpQueryGame(int number,const int* leaders,int players)
{ static const int SCORES[]={900,2100,1500,140,310};
  g_testPlayers.clear();for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i]=CvTeam();
  g_game.m_eGameState=GAMESTATE_ON;g_game.m_scores.clear();
  for(int i=0;i<players;i++)
  { g_testPlayers.push_back(CvPlayer(i,leaders[i],leaders[i],true,i==0,false));g_testTeams[i].m_bAlive=true;g_testTeams[i].m_eLeader=P(i);g_game.m_scores[i]=SCORES[i]; }
  g_clock.dwLowDateTime=9000u+static_cast<unsigned>(number);
  newGame();g_game.m_iStartTurn=0;g_game.m_iTurn=0; }
// "plain": A, a person's, and B meet on turn 5; the person retires on turn 40.
static void plainGame(int number)
{ static const int WHO[]={0,1};setUpQueryGame(number,WHO,2);g_game.registerInDatabase();
  g_game.m_iTurn=5;meet(0,1);g_game.m_iTurn=40;retire(); }
// "wars": A (a person's), B, C and D. All meet but A and D.
static void warsGame(int number)
{ static const int WHO[]={0,1,2,3};setUpQueryGame(number,WHO,4);g_game.registerInDatabase();
  g_game.m_iTurn=3;meet(0,1);g_game.m_iTurn=4;meet(0,2);g_game.m_iTurn=5;meet(1,2);g_game.m_iTurn=6;meet(1,3);g_game.m_iTurn=7;meet(2,3);
  // Turn 20: A pays C to declare on D. Worth -5 to C; D has no value. Peace on turn 25.
  g_game.m_iTurn=20;g_game.recordWar(P(2),P(3),2,3,true,false,false,P(0),WARPLAN_LIMITED,-5,MIN_INT,P(3),-5,MIN_INT,g_game.personalityOnRecord(P(2)),g_game.personalityOnRecord(P(3)));
  g_game.m_iTurn=25;g_game.recordWarEnd(2,3,false);
  // Turn 30: B declares on C. Worth 31 to B and -40 to C; without what the archive adds, 30 and -41. C capitulates on turn 50.
  g_game.m_iTurn=30;g_game.recordWar(P(1),P(2),1,2,true,false,false,NO_PLAYER,WARPLAN_TOTAL,31,-40,P(2),30,-41,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(2)));
  g_game.m_iTurn=50;g_game.recordWarEnd(1,2,true);g_game.recordCapitulation(2,1);
  // Turn 60: D declares on C, which is B's vassal now: weighed against B, 12 to D and -7 to B. D's war on B follows, without a value.
  g_game.m_iTurn=60;g_game.recordWar(P(3),P(2),3,2,true,false,false,NO_PLAYER,WARPLAN_LIMITED,12,-7,P(1),12,-7,g_game.personalityOnRecord(P(3)),g_game.personalityOnRecord(P(1)));
  g_game.recordWar(P(3),P(1),3,1,false,false,false,NO_PLAYER,WARPLAN_LIMITED,MIN_INT,MIN_INT);
  // Turn 80: B conquers D's last city. D dies, and its two wars end with it.
  g_game.m_iTurn=80;loseLastCity(3,1,true);die(3);g_game.recordWarEndOfTeam(3,2,false);g_game.recordWarEndOfTeam(3,1,false);
  // Turn 90: the person declares on B: no value for A, -75 to B (-70 without what the archive adds). The war is running at the end.
  g_game.m_iTurn=90;g_game.recordWar(P(0),P(1),0,1,true,false,false,NO_PLAYER,WARPLAN_TOTAL,MIN_INT,-75,P(1),MIN_INT,-70,g_game.personalityOnRecord(P(0)),g_game.personalityOnRecord(P(1)));
  // Turn 100: B wins.
  g_game.m_iTurn=100;win(1); }
// "auto": A is the human's, with AI Auto Play running it from the first turn to
// the end; B, E and D are one team, which B leads; C.
static void autoGame(int number)
{ static const int WHO[]={0,1,4,2,3};setUpQueryGame(number,WHO,5);
  g_testPlayers[2].m_iTeam=1;g_testTeams[2]=CvTeam();g_testPlayers[4].m_iTeam=1;g_testTeams[4]=CvTeam();g_game.registerInDatabase();
  seat(0,false,true);g_game.recordControl(g_testPlayers[0]);
  g_game.m_iTurn=1;meet(0,1);g_game.m_iTurn=2;meet(1,3);g_game.m_iTurn=3;meet(0,3);
  // Turn 40: C's last city goes to B in a deal (ceded, not conquered), and C dies.
  g_game.m_iTurn=40;loseLastCity(3,1,false);die(3);
  // Turn 50: D dies with a city left (no change of owner is the cause). Its team lives on.
  g_game.m_iTurn=50;die(4);
  // Turn 60: a colony of B's takes C's slot, again under the leader C (another civilization); its score is still 0.
  // It meets B, and A a turn later.
  g_game.m_iTurn=60;g_testPlayers[3]=CvPlayer(3,2,5,true,false,false);g_game.m_scores[3]=0;g_game.recordParticipant(g_testPlayers[3]);
  { bool const parent=SQLParticipantData().setParent(P(3),P(1),60);assert(parent);(void)parent; }
  g_testTeams[3]=CvTeam();g_testTeams[3].m_bAlive=true;g_testTeams[3].m_eLeader=P(3);for(int i=0;i<MAX_TEAMS;i++) g_testTeams[i].m_aiHasMetTurn[3]=-1;
  meet(1,3);g_game.m_iTurn=61;meet(0,3);
  // Turn 90: A, which Auto Play runs, declares on the colony: 8 to A, -3 to the colony.
  g_game.m_iTurn=90;g_game.recordWar(P(0),P(3),0,3,true,false,false,NO_PLAYER,WARPLAN_TOTAL,8,-3,P(3),8,-3,g_game.personalityOnRecord(P(0)),g_game.personalityOnRecord(P(3)));
  // Turn 95: the colony conquers A's last city, and B's team wins by domination before the game has declared A dead.
  g_game.m_iTurn=95;loseLastCity(0,3,true);win(1,"VICTORY_DOMINATION"); }
// The oldest game: F, a person's, and A. The turn limit ends it.
static void oldGame(int number)
{ static const int WHO[]={5,0};setUpQueryGame(number,WHO,2);g_game.registerInDatabase();
  g_game.m_iTurn=5;meet(0,1);g_game.m_iTurn=500;g_game.m_eGameState=GAMESTATE_OVER;g_game.recordFinalStandings(NO_PLAYER);g_game.recordEnding(true,"",NO_PLAYER,1,true,false,false,1); }
// A game that the queries' window must leave out, under the mod ID given: F
// declares on A, a person's, conquers it, and the game ends in a defeat.
static void conquestGame(int number,int modID)
{ static const int WHO[]={0,5};defineInt("SAVE_VERSION",modID);setUpQueryGame(number,WHO,2);g_game.registerInDatabase();defineInt("SAVE_VERSION",14223);
  g_game.m_iTurn=5;meet(0,1);
  g_game.m_iTurn=30;g_game.recordWar(P(1),P(0),1,0,true,false,false,NO_PLAYER,WARPLAN_TOTAL,50,MIN_INT,P(0),50,MIN_INT,g_game.personalityOnRecord(P(1)),g_game.personalityOnRecord(P(0)));
  g_game.m_iTurn=60;loseLastCity(0,1,true);die(0);g_game.recordWarEndOfTeam(0,1,false);
  g_game.m_eGameState=GAMESTATE_OVER;g_game.recordFinalStandings(NO_PLAYER);g_game.recordEnding(true,"",NO_PLAYER,0,false,false,false,1); }
static void testQueryGames()
{
	settings();
	const char* const file="queries.sqlite";testDatabasePath=file;removeFile(file);
	for(int n=1;n<=13;n++)
	{ std::ostringstream id;id<<n;
	  // (Game 12: a savegame of an ended game from the DLL of schema version 2, completed and archived as CvGame does at a load)
	  if(n==12) { Result const r=archiveLoaded(image(OLD_ROWS,2),true);assert(r.in&&r.said.find("loaded an ended game; archived (game 12 of the file, record hash ")==0); }
	  else
	  { if(n==1) oldGame(n); else if(n==3) conquestGame(n,14224); else if(n==8) conquestGame(n,14223);
	    else if(n==4||n==10) warsGame(n); else if(n==7) autoGame(n); else plainGame(n);
	    assert(SQLGameData().isEnded()&&DB.isValid());
	    Result const r=archive();assert(r.in); }
	  assert(is(in(file,"SELECT max(iArchiveID) FROM main.Game;"),id.str())); }
	assert(allIntact(file)==13);
	assert(is(in(file,"SELECT group_concat(szEndKey, ' ') FROM (SELECT szEndKey FROM main.Game ORDER BY iArchiveID);"),
	  "TIME RETIRED DEFEAT VICTORY RETIRED RETIRED VICTORY DEFEAT RETIRED VICTORY RETIRED VICTORY RETIRED"));
	assert(is(in(file,"SELECT group_concat(iArchiveID, ' ') FROM main.Game WHERE iModID <> 14223 OR szRulesetKey <> 'AdvCiv.types.1';"),"3"));
	// A hand changes the ruleset key of game 8. The key is under the record hash: the DLL's check of the game
	// notices, and no other game is touched. A query cannot tell (it leaves the game out for its key).
	change(file,"UPDATE main.Game SET szRulesetKey = 'Other.types.9' WHERE iArchiveID = 8;");
	assert(intactIn(file,8)!="intact"&&intactIn(file,7)=="intact"&&intactIn(file,9)=="intact");
	std::printf("the docs' queries: a file of 13 games for them, ten in their window (6 that are retired from, 2 with wars, 1 under AI Auto Play, 1 from a savegame of schema version 2)\n");
}
// XANA: 12-21-2026 The summary's queries for a database browser (Claude)

// ---- memory that runs out -------------------------------------------------
// "sweep": one call of archiveGame after another, and in each a different
// allocation inside SQLite fails. Whatever fails: no crash, nothing released
// twice or kept (the test's own list of what SQLite holds, and the sanitizers),
// the game as it was, and the file either as it was or sound with the game in it.
static sqlite3_mem_methods g_memory;static std::set<void*>* g_held=NULL;
static bool failsNow() { return g_armed&&++g_allocations==g_failAt; }
static void* sweepMalloc(int n) { if(failsNow()) return NULL;void* p=g_memory.xMalloc(n);if(p!=NULL) g_held->insert(p);return p; }
static void sweepFree(void* p) { if(p==NULL) return;if(g_held->erase(p)!=1) { std::fprintf(stderr,"released twice, or never taken: %p\n",p);std::abort(); } g_memory.xFree(p); }
static void* sweepRealloc(void* p,int n) { if(failsNow()) return NULL;void* q=g_memory.xRealloc(p,n);if(q!=NULL) { g_held->erase(p);g_held->insert(q); } return q; }
static int sweepMode(int stride,bool bare)
{ static std::set<void*> held;g_held=&held;
  int rc=sqlite3_config(SQLITE_CONFIG_GETMALLOC,&g_memory);assert(rc==SQLITE_OK);
  // ("bare": without the store of small blocks that SQLite keeps for each connection, so that every small allocation
  // is one that can fail as well; only the last part runs so, the file that is not the archive's)
  if(bare) { rc=sqlite3_config(SQLITE_CONFIG_LOOKASIDE,0,0);assert(rc==SQLITE_OK); }
  sqlite3_mem_methods methods=g_memory;methods.xMalloc=sweepMalloc;methods.xFree=sweepFree;methods.xRealloc=sweepRealloc;
  rc=sqlite3_config(SQLITE_CONFIG_MALLOC,&methods);assert(rc==SQLITE_OK);(void)rc;
  settings();const char* const file="sweep.sqlite";testDatabasePath=file;removeFile(file);
  playGame(70);Result r=archive();assert(r.in);Bytes const base=fileBytes(file);
  playGame(71);
  for(int pass=(bare?2:0);pass<2;pass++)                                // a second chance with a file that has another game; an ending with no file there
  { int in=0,out=0,memory=0;long calls=0;std::map<std::string,int> said;
    for(long n=1;;n+=(n<300?1:stride))
    { removeFile(file);if(pass==0) writeFile(file,base);
      size_t const before=held.size();
      g_failAt=n;r=archive("sweep",pass==0,300);g_failAt=0;calls++;
      long const made=g_allocations;
      // Nothing of the call is still held: its connection is closed, the copy of the image released
      if(held.size()>before+8) { std::fprintf(stderr,"allocation %ld failed: %d blocks more are held than before\n",n,static_cast<int>(held.size()-before));std::abort(); }
      assert(!exists(journalOf(file)));
      if(r.in) { in++;assert(allIntact(file)==(pass==0?2:1)); }
      else { out++;said[refusal(r)]++;if(r.code==SQLITE_NOMEM) memory++;assert(pass==0?fileBytes(file)==base:(!exists(file)||fileBytes(file).empty()));
             // (memory that ran out is not told as a finding about the file or about the game)
             std::string const why=refusal(r);const char* const findings[]={"incomplete","no number","no ending","not ours","not SQLite","WAL mode","UTF-16","read-only","not a file"};
             for(size_t f=0;f<sizeof(findings)/sizeof(findings[0]);f++) if(why.compare(0,std::strlen(findings[f]),findings[f])==0) { std::fprintf(stderr,"allocation %ld failed: %s\n",n,why.c_str());std::abort(); } }
      if(made<n) { assert(r.in);break; }                                // (no allocation of this call failed: it has made fewer)
    }
    std::printf("memory that runs out, %s: %ld calls, each with another allocation failing; %d not archived, with SQLite error 7 and the file as it was (%d different reasons), %d archived all the same\n",
      pass==0?"a second chance and a file with another game":"an ending and no file yet",calls,out,static_cast<int>(said.size()),in);
    // (Archived all the same: SQLite can do without some of its allocations, and a look that fails leaves the decision to the locked part.)
    assert(out>100&&memory==out&&in>10&&said.count("no image (sqlite3_deserialize)|7")==1&&said.count("write failed (the game's other rows)|7")==1&&said.count("open failed|7")==1); }
  // A file that has the archive's marks, a row with this game's ID, and tables that differ from the archive's in one
  // place: whichever allocation fails while the file is being identified (at an ending and at a second chance in turn),
  // it is never taken for the archive. The game is not "archived before", and not a byte of the file changes.
  { Bytes const other=archiveWith("INSERT INTO main.Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC) VALUES (1, '"+gameID()+"', 'x', 0, 1, 'RETIRED', 0, 1, 3, 'now');",
      "szOptionKey TEXT NOT NULL, ","szOptionKey TEXT, ");
    int memory=0,told=0;long calls=0;
    for(long n=1;;n+=(n<300?1:stride))
    { removeFile(file);writeFile(file,other);
      g_failAt=n;r=archive("sweep",calls%2==1,300);g_failAt=0;calls++;
      long const made=g_allocations;
      if(r.in||fileBytes(file)!=other||exists(journalOf(file))) { std::fprintf(stderr,"allocation %ld failed: %s\n",n,r.said.c_str());std::abort(); }
      if(r.code==SQLITE_NOMEM) memory++;
      else { assert(is(refusal(r),"not ours (table GameOption)|0"));told++; }
      if(made<n) break; }
    std::printf("memory that runs out, a file that is not the archive's%s: %ld calls; %d with SQLite error 7, %d with what the file lacks, never taken for the archive\n",bare?" (every small allocation too)":"",calls,memory,told);
    assert(memory>100&&told>10); }
  assert(DB.uninit());return 0; }

// ---- a file that this user may only read ----------------------------------
// "readonly": SQLite opens such a file for reading, and the archive says so.
// (The test may run as a user whom no file refuses; SQLite is told by the
// file's name instead to open it for reading only.)
static int readonlyMode()
{ int const rc=sqlite3_config(SQLITE_CONFIG_URI,1);assert(rc==SQLITE_OK);(void)rc;
  settings();const char* const file="readonly.sqlite";removeFile(file);testDatabasePath=file;
  playGame(80);Result r=archive();assert(r.in);Bytes const before=fileBytes(file);
  playGame(81);testDatabasePath="file:readonly.sqlite?mode=ro";
  r=archive();assert(is(refusal(r),"read-only|0")&&fileBytes(file)==before&&!exists(journalOf(file)));
  // (the game that the file has is found all the same when its savegame is loaded: nothing is to be written)
  r=archive("loaded an ended game",true);assert(is(refusal(r),"read-only|0"));
  testDatabasePath=file;r=archive();assert(r.in&&allIntact(file)==2);
  assert(DB.uninit());std::printf("a file that may only be read: left as it is, and the reason says so\n");return 0; }

// Upgrade and copy share one transaction. The old hashes stay at version
// one even when a new game has both kinds of event boundary.
static void testArchiveUpgrade()
{
	settings();
	const char* const file="upgrade.sqlite";
	removeFile(file);
	testDatabasePath=file;
	sqlite3* db=open(file);
	makeArchive(db,NULL,NULL,1);
	must(db,FIXED_GAMES);
	must(db,std::string("UPDATE Game SET iRecordHashVersion = 1, szRecordHash = CASE iArchiveID WHEN 1 THEN '")+
			FIXED_HASH_1+"' ELSE '"+FIXED_HASH_2+"' END;");
	closeDb(db);
	assert(in(file,"PRAGMA user_version;")=="1"&&allIntact(file)==2);
	Bytes const before=fileBytes(file);

	// A replay leaves v1 untouched both on the read-only check during load
	// and after taking the write lock during a second ending of the game.
	playGame(90);
	must(raw(),"UPDATE Game SET szGameID = 'fedcba9876543210';");
	assert(archive("loaded an ended game",true).in&&fileBytes(file)==before);
	assert(archive().in&&fileBytes(file)==before);

	// Rejecting the game after the two ALTERs must also roll back the DDL.
	playGame(91);
	must(raw(),"DELETE FROM ParticipantEnd WHERE iParticipantID = 1;");
	assert(is(refused(),"incomplete (check 9)|0")&&fileBytes(file)==before);

	// Game 3 has both a capitulation and a conquest, with four personalities.
	warsGame(92);
	// XANA: 01-01-2027 (Claude) The file is of version 3 now: the steps of version 2 and the one of version 3 (the Match,
	// which no game of this file has) ran in the write of this game.
	assert(archive().in&&in(file,"PRAGMA user_version;")=="3"&&allIntact(file)==3);
	assert(in(file,"SELECT count(*) || '|' || count(szMatch) FROM Game;")=="3|0"&&in(file,"SELECT name FROM pragma_table_info('Game') ORDER BY cid DESC LIMIT 1;")=="szMatch");
	db=open(file);
	assert(text(db,"SELECT iRecordHashVersion FROM Game ORDER BY iArchiveID;")=="1;1;2");
	assert(recordHash(db,1)==FIXED_HASH_1&&recordHash(db,2)==FIXED_HASH_2);
	assert(recordHash(db,3,2)==ownHash(db,3,2));
	assert(text(db,"SELECT iPersonalitiesBefore FROM War WHERE iArchiveID = 2 ORDER BY iWarID;")=="-;-");
	assert(text(db,"SELECT iPersonalitiesBefore FROM Elimination WHERE iArchiveID = 2;")=="-");
	assert(text(db,"SELECT iPersonalitiesBefore FROM War WHERE iArchiveID = 3 ORDER BY iWarID;")=="-;4;-;-;-");
	assert(text(db,"SELECT iPersonalitiesBefore FROM Elimination WHERE iArchiveID = 3;")=="4");
	const char* const tables[]={"War","Elimination"};
	for(int i=0;i<2;i++)
	{
		must(db,std::string("BEGIN; UPDATE ")+tables[i]+" SET iPersonalitiesBefore = 3 WHERE iArchiveID = 3 AND iPersonalitiesBefore = 4;");
		assert(sqlite3_changes(db)==1&&intact(db,3)=="the record hash does not match");
		assert(intact(db,2)=="intact");
		must(db,"ROLLBACK;");
	}
	closeDb(db);
	Bytes const after=fileBytes(file);
	assert(archive().in&&fileBytes(file)==after&&allIntact(file)==3);
	std::printf("archive upgrade: v1 replay and rollback, mixed hashes, v2 capitulation and conquest markers passed\n");
}

// ---- the Match: a third label, archive version 3 ------------------------------
// XANA: 01-01-2027 Game labels typed in the game (Claude)
// Table Game of the file has the Match of a game since archive version 3, in a column behind those of version 1. It
// is copied from the game's settings, NULL for a game without one, and outside the record hash like the other two
// labels. A file of an earlier version gets the column in the write of the first game that this DLL adds to it.
static const char* const MATCHES="SELECT iArchiveID || ':' || ifnull(szMatch, '-') FROM main.Game ORDER BY iArchiveID;";   // (a row per game, joined by ';')
static const char* const HAS_MATCH="SELECT count(*) FROM pragma_table_info('Game') WHERE name = 'szMatch';";
static void testMatch()
{
	assert(SQL_ARCHIVE_SCHEMA_VERSION==3);
	settings();
	const char* const file="match.sqlite";testDatabasePath=file;removeFile(file);
	// 1. A new file is of version 3, and the Match is the last column of its table Game. A game with a Match has it
	// there; the file's row is the game's, column by column.
	defineText("SQL_ARCHIVE_MATCH","Final");playGame(100);assert(game("SELECT szSeries, szSeason, szMatch FROM GameSettings;")=="League|-|Final");
	Result r=archive();
	assert(r.in&&in(file,"PRAGMA user_version;")=="3"&&in(file,"SELECT name FROM pragma_table_info('Game') ORDER BY cid DESC LIMIT 1;")=="szMatch");
	assert(in(file,"SELECT szSeries, szSeason, szMatch, typeof(szMatch) FROM Game;")=="League|-|Final|text"&&dumpOf(file,1)==dumpOfGame()&&allIntact(file)==1);
	std::string const hash=in(file,"SELECT szRecordHash, iRecordHashVersion FROM Game;");assert(hash.size()==18);
	// A game without a Match (the XML says NONE, as the mod's does): NULL, not an empty text.
	defineText("SQL_ARCHIVE_MATCH","NONE");playGame(101);assert(game("SELECT typeof(szMatch) FROM GameSettings;")=="null");
	r=archive();assert(r.in&&in(file,MATCHES)=="1:Final;2:-"&&in(file,"SELECT typeof(szMatch) FROM Game WHERE iArchiveID = 2;")=="null"&&dumpOf(file,2)==dumpOfGame()&&allIntact(file)==2);
	// The record hash covers no label. The first game once more, without its Match, in a file of its own: the same
	// hash. And a Match that a hand changes, clears or adds leaves every record of the file intact.
	{ const char* const other="match2.sqlite";removeFile(other);testDatabasePath=other;playGame(100);
	  r=archive();assert(r.in&&in(other,"SELECT typeof(szMatch) FROM Game;")=="null"&&in(other,"SELECT szRecordHash, iRecordHashVersion FROM Game;")==hash);testDatabasePath=file;
	  change(file,"UPDATE Game SET szMatch = 'Semi' WHERE iArchiveID = 1; UPDATE Game SET szMatch = 'a hand' WHERE iArchiveID = 2;");assert(allIntact(file)==2);
	  change(file,"UPDATE Game SET szMatch = NULL WHERE iArchiveID = 1;");assert(allIntact(file)==2);
	  change(file,"UPDATE Game SET szMatch = 'Final' WHERE iArchiveID = 1; UPDATE Game SET szMatch = NULL WHERE iArchiveID = 2;");assert(in(file,MATCHES)=="1:Final;2:-"); }
	// A game that the file has keeps the record that it has, Match and all: told again with another Match, at a
	// second ending and at a load, not a byte of the file changes.
	{ Bytes const before=fileBytes(file);defineText("SQL_ARCHIVE_MATCH","Another");playGame(100);assert(game("SELECT szMatch FROM GameSettings;")=="Another");
	  r=archive();assert(r.in&&r.said.find("; archived before (game 1 of the file)")!=std::string::npos&&fileBytes(file)==before);
	  r=archive("loaded an ended game",true);assert(r.in&&r.kind=="log"&&fileBytes(file)==before);defineText("SQL_ARCHIVE_MATCH","NONE"); }
	// 2. A file of archive version 2, as the DLL before this one left it: the steps of versions 1 and 2, and the two
	// fixed games, one under a record hash of version 1 and one under a hash of version 2. (The run "older" below
	// does this with a file that a binary of that version has made.)
	{ const char* const old="match_v2.sqlite";removeFile(old);testDatabasePath=old;
	  sqlite3* db=open(old);makeArchive(db,NULL,NULL,2);must(db,FIXED_GAMES);
	  std::string const second=recordHash(db,2,2);assert(second.size()==16&&second!=FIXED_HASH_2);
	  must(db,std::string("UPDATE Game SET iRecordHashVersion = 1, szRecordHash = '")+FIXED_HASH_1+"' WHERE iArchiveID = 1; UPDATE Game SET iRecordHashVersion = 2, szRecordHash = '"+second+"' WHERE iArchiveID = 2;");
	  closeDb(db);
	  std::string const hashes=std::string(FIXED_HASH_1)+"|1;"+second+"|2";
	  assert(in(old,"PRAGMA user_version;")=="2"&&in(old,HAS_MATCH)=="0"&&allIntact(old)==2&&in(old,"SELECT szRecordHash, iRecordHashVersion FROM Game ORDER BY iArchiveID;")==hashes);
	  Bytes const before=fileBytes(old);
	  // Nothing is upgraded for a game that the file has: not at the look of a second chance, which only reads, and
	  // not under the write lock, where the upgrade is rolled back with the rest.
	  defineText("SQL_ARCHIVE_MATCH","Final");playGame(102);must(raw(),"UPDATE Game SET szGameID = 'fedcba9876543210';");
	  assert(archive("loaded an ended game",true).in&&fileBytes(old)==before);assert(archive().in&&fileBytes(old)==before);
	  // Nor for a game that the file refuses: the new column goes with the game.
	  playGame(103);must(raw(),"DELETE FROM ParticipantEnd WHERE iParticipantID = 1;");assert(is(refused(),"incomplete (check 9)|0")&&fileBytes(old)==before&&in(old,HAS_MATCH)=="0");
	  // A game that the file takes: the file is of version 3 from this write on, the game is in it with its Match, and
	  // the two older games are what they were: without a Match, under the hashes that they had, and intact.
	  playGame(104);r=archive();assert(r.in&&r.said.find("; archived (game 3 of the file")!=std::string::npos);
	  assert(in(old,"PRAGMA user_version;")=="3"&&in(old,HAS_MATCH)=="1"&&in(old,MATCHES)=="1:-;2:-;3:Final"&&allIntact(old)==3&&dumpOf(old,3)==dumpOfGame());
	  assert(in(old,"SELECT szRecordHash, iRecordHashVersion FROM Game WHERE iArchiveID < 3 ORDER BY iArchiveID;")==hashes&&in(old,"PRAGMA integrity_check;")=="ok");
	  db=open(old);assert(recordHash(db,1)==FIXED_HASH_1&&recordHash(db,2,2)==second&&ownHash(db,2,2)==second&&recordHash(db,3,2)==ownHash(db,3,2));closeDb(db);
	  // (and the next game finds a file of version 3: its rows, and nothing else)
	  defineText("SQL_ARCHIVE_MATCH","NONE");playGame(105);r=archive();assert(r.in&&in(old,"PRAGMA user_version;")=="3"&&in(old,MATCHES)=="1:-;2:-;3:Final;4:-"&&allIntact(old)==4); }
	// (The file "match.sqlite" stays as it is, for the run "older".)
	testDatabasePath=file;assert(in(file,MATCHES)=="1:Final;2:-"&&allIntact(file)==2);
	std::printf("the Match: in the file of a game that has one and NULL otherwise, outside the record hash, a file of version 2 upgraded in the write of a game (not for a game that it has or refuses)\n");
}
// A DLL that knows archive version 2 only, the version before the Match. The driver builds it from this DLL's sources
// with the archive's version number, steps and copy statement as that DLL had them, and runs it after the tests
// above. (Its games have a Match in their own database, which that copy statement does not ask for.)
static int olderMode()
{
	assert(SQL_ARCHIVE_SCHEMA_VERSION==2&&std::string(ArchiveDatabaseSchema::szCopyGame).find("szMatch")==std::string::npos);
	for(int i=0;i<ArchiveDatabaseSchema::iNumSteps;i++) assert(ArchiveDatabaseSchema::aSteps[i].iVersion<=2);
	settings();defineText("SQL_ARCHIVE_MATCH","Older");
	// 1. The file of version 3 that the tests above have left, with two games: it takes this DLL's game like any
	// other, stays of version 3, and the new game has no Match there. The games that it had are untouched.
	const char* const file="match.sqlite";testDatabasePath=file;
	assert(in(file,"PRAGMA user_version;")=="3"&&in(file,MATCHES)=="1:Final;2:-"&&allIntact(file)==2);
	std::string const first=dumpOf(file,1),second=dumpOf(file,2);
	playGame(110);assert(game("SELECT szMatch FROM GameSettings;")=="Older");
	Result r=archive();assert(r.in&&r.kind=="news"&&r.said.find("; archived (game 3 of the file, record hash ")!=std::string::npos);
	assert(in(file,"PRAGMA user_version;")=="3"&&in(file,MATCHES)=="1:Final;2:-;3:-"&&in(file,"SELECT typeof(szMatch) FROM Game WHERE iArchiveID = 3;")=="null"&&allIntact(file)==3);
	assert(dumpOf(file,1)==first&&dumpOf(file,2)==second&&dumpOf(file,3)==replaced(dumpOfGame(),"|League|-|Older|","|League|-|-|"));
	// (and it finds its game there when the savegame is loaded)
	r=archive("loaded an ended game",true);assert(r.in&&r.kind=="log"&&r.said=="loaded an ended game; archived before (game 3 of the file)");
	// 2. A file of its own making is of version 2, without the column: two games, for this DLL to upgrade (the run "after").
	const char* const made="older_made.sqlite";removeFile(made);testDatabasePath=made;
	playGame(111);r=archive();assert(r.in);warsGame(112);r=archive();assert(r.in);
	assert(in(made,"PRAGMA user_version;")=="2"&&in(made,HAS_MATCH)=="0"&&in(made,"SELECT group_concat(iRecordHashVersion, ',') FROM Game;")=="2,2"&&allIntact(made)==2);
	assert(DB.uninit());
	std::printf("a DLL of archive version 2: it writes its game into a file of version 3 (no Match, the version kept), and makes a file of version 2\n");
	return 0;
}
// This DLL again, after the run "older": the two files that the DLL of archive version 2 has written to.
static int afterMode()
{
	assert(SQL_ARCHIVE_SCHEMA_VERSION==3);settings();
	// 1. The file of version 3 with that DLL's game in it: every record intact, and the next game goes in with its Match.
	const char* const file="match.sqlite";testDatabasePath=file;
	assert(in(file,"PRAGMA user_version;")=="3"&&in(file,MATCHES)=="1:Final;2:-;3:-"&&allIntact(file)==3);
	defineText("SQL_ARCHIVE_MATCH","Semi");playGame(120);Result r=archive();
	assert(r.in&&in(file,"PRAGMA user_version;")=="3"&&in(file,MATCHES)=="1:Final;2:-;3:-;4:Semi"&&allIntact(file)==4&&dumpOf(file,4)==dumpOfGame());
	// 2. The file of version 2 that that DLL has made: upgraded in the write of this game. Its two games have no Match,
	// the hashes that they had, and are intact; a second write finds a file of version 3.
	const char* const made="older_made.sqlite";testDatabasePath=made;
	assert(in(made,"PRAGMA user_version;")=="2"&&in(made,HAS_MATCH)=="0"&&allIntact(made)==2);
	std::string const hashes=in(made,"SELECT szRecordHash, iRecordHashVersion FROM Game ORDER BY iArchiveID;");
	playGame(121);r=archive();assert(r.in&&r.said.find("; archived (game 3 of the file, record hash ")!=std::string::npos);
	assert(in(made,"PRAGMA user_version;")=="3"&&in(made,MATCHES)=="1:-;2:-;3:Semi"&&allIntact(made)==3&&dumpOf(made,3)==dumpOfGame());
	assert(in(made,"SELECT szRecordHash, iRecordHashVersion FROM Game WHERE iArchiveID < 3 ORDER BY iArchiveID;")==hashes&&in(made,"PRAGMA integrity_check;")=="ok"&&in(made,"PRAGMA foreign_key_check;")=="");
	Bytes const after=fileBytes(made);assert(archive().in&&fileBytes(made)==after);
	assert(DB.uninit());
	std::printf("after a DLL of archive version 2: its game in the file of version 3 is intact beside games with a Match, and its own file is upgraded to version 3 with its records intact\n");
	return 0;
}
// XANA: 01-01-2027 Game labels typed in the game (Claude)

int main(int argc,char** argv)
{
	g_self=argv[0];
	std::string const mode=(argc>1?argv[1]:"");
	if(mode=="hold"&&argc==5) return holdMode(argv[2],argv[3],argv[4]);
	if(mode=="race"&&argc==6) return raceMode(argv[2],std::atoi(argv[3]),argv[4],std::atoi(argv[5])!=0);
	if(mode=="die"&&argc==4) return dieMode(argv[2],std::atoi(argv[3]));
	if((mode=="sweep"||mode=="bare")&&argc==3) return sweepMode(std::atoi(argv[2]),mode=="bare");
	if(mode=="readonly") return readonlyMode();
	if(mode=="older") return olderMode();   // XANA: 01-01-2027 (Claude) the binary of archive version 2 (see the driver)
	if(mode=="after") return afterMode();
	assert(mode.empty());
	testFixedGames();
	// every cell of fixed game 2, beside game 1 and a second copy of game 2
	{ sqlite3* db=open(":memory:");makeArchive(db);must(db,FIXED_GAMES);
	  std::string more(FIXED_GAMES);more=more.substr(more.find("INSERT INTO main.Game (iArchiveID, szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, szVictoryKey"));
	  for(size_t at;(at=more.find("(2, "))!=std::string::npos;) more.replace(at,4,"(3, ");
	  size_t at=more.find("fedcba9876543210");more.replace(at,16,"0000000000000003");at=more.find("WHERE iArchiveID = 2");more.replace(at,20,"WHERE iArchiveID = 3");
	  must(db,more);assert(recordHash(db,3,2)!=recordHash(db,2,2)&&text(db,"SELECT count(*) FROM War WHERE iArchiveID = 3;")=="2");
	  for(int id=1;id<=3;id++) { std::ostringstream s;s<<"UPDATE main.Game SET szRecordHash = '"<<recordHash(db,id,2)<<"', iRecordHashVersion = 2 WHERE iArchiveID = "<<id<<";";must(db,s.str()); }
	  testEveryCell(db,2,125);closeDb(db); }
	testWrites();testArchiveUpgrade();testRefusals();testAdditions();testOldSavegames();testProcesses();testSizes();
	testQueryGames(); // XANA: 12-21-2026 The summary's queries for a database browser (Claude)
	testMatch(); // XANA: 01-01-2027 Game labels typed in the game (Claude)
	assert(DB.uninit());assert(g_iFailedAsserts==0);
	std::printf("SQLite archive tests passed; runtime %s\n",sqlite3_libversion());
	return 0;
}
'''
# XANA: 12-23-2026 The archive's time stamp without floating point (Claude)
def clock_cases():
 """Rows for CLOCK_CASES: the two halves of a FILETIME and what Python's calendar says of it."""
 import datetime, random
 epoch=datetime.datetime(1601,1,1);day=86400;top=datetime.datetime(9999,12,31,23,59,59)
 seconds=set([0,1,day-1,day,858993459])
 for y,m,dd in ((1601,12,31),(1700,2,28),(1700,3,1),(1900,2,28),(1900,3,1),(1999,12,31),(2000,2,28),(2000,2,29),(2000,3,1),(2000,12,31),
   (2024,2,29),(2026,12,23),(2027,1,1),(2028,2,29),(2028,3,1),(2100,2,28),(2100,3,1),(2400,2,29),(9999,12,31)):
  s=int((datetime.datetime(y,m,dd)-epoch).total_seconds())
  seconds.update((s-1,s,s+day-1))
 rng=random.Random(20261223)
 seconds.update(rng.randrange(0,int((top-epoch).total_seconds())+1) for _ in range(2000))
 seconds.update(rng.randrange(int((datetime.datetime(2020,1,1)-epoch).total_seconds()),int((datetime.datetime(2040,1,1)-epoch).total_seconds())) for _ in range(2000))
 rows=[]
 for s in sorted(seconds):
  ticks=s*10000000+rng.randrange(0,10000000)
  rows.append(' { %du, %du, "%s" },'%(ticks>>32,ticks&0xffffffff,(epoch+datetime.timedelta(seconds=s)).strftime('%Y-%m-%d %H:%M:%S').rjust(19,'0')))
 last=int((top-epoch).total_seconds())
 for s in (last+1,last+day,last*3,(2**64-1)//10000000):
  ticks=min(s*10000000,2**64-1)
  rows.append(' { %du, %du, "9999-12-31 23:59:59" },'%(ticks>>32,ticks&0xffffffff))
 rows.append(' { 4294967295u, 4294967295u, "9999-12-31 23:59:59" }')
 return '\n'.join(rows)
# XANA: 12-23-2026 The archive's time stamp without floating point (Claude)

def header():
 """CvArchiveDatabaseSchema.h without its comments, its quoted pieces, and its statements list by list (the pieces of each joined)."""
 text=(DLL/'CvArchiveDatabaseSchema.h').read_text()
 body=re.sub(r'/\*.*?\*/','',text,flags=re.S);body=re.sub(r'//[^\n]*','',body)
 pieces=re.findall(r'"((?:[^"\\]|\\.)*)"',body)
 def statements(name):
  part=body.split(name,1)[1].split('\n\t};' if '[]' in name else ';\n',1)[0]
  return [''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',m)) for m in re.findall(r'((?:"(?:[^"\\]|\\.)*"\s*)+)',part)]
 # XANA: 12-23-2026 The reader of the seed (Claude): its seed reads come last, as one more list
 SEED_READS=['szSeedCandidates =','szSeedCount =','szSeedGame =','szSeedOld =','szSeedVictories =','szSeedParticipants =','szSeedPersonalities =','szSeedControls =','szSeedContacts =','szSeedWars =','szSeedEliminations =','szSeedWars2 =','szSeedEliminations2 =']
 return body,pieces,[statements(name) for name in ['aSteps[] =','szFindGame =','szHighestArchiveID =','szCopyGame =','aCopyRows[] =','aCheckRows[] =','szStoreHash =','szStoredHash =','aRecordHash1[] =','aRecordHash2Extra[] =']]+[[st for name in SEED_READS for st in statements(name)]]
# XANA: 12-21-2026 A comment mark inside a quoted piece (Claude)
def quoted(text):
 """The quoted pieces of C++ source text as a compiler reads it: a comment mark inside a quoted piece begins no comment."""
 pieces=[];i=0
 while i<len(text):
  if text.startswith('//',i): i=text.find('\n',i);i=len(text) if i<0 else i
  elif text.startswith('/*',i): i=text.find('*/',i+2);i=len(text) if i<0 else i+2
  elif text[i] in '"\'':
   j=i+1
   while j<len(text) and text[j]!=text[i]: j+=2 if text[j]=='\\' else 1
   if text[i]=='"': pieces.append(text[i+1:j])
   i=j+1
  else: i+=1
 return pieces
# XANA: 12-21-2026 A comment mark inside a quoted piece (Claude)
def static_checks():
 """The rules that the text of CvArchiveDatabaseSchema.h and of the block in CvDatabaseManager.cpp has to keep."""
 body,pieces,(steps,find,highest,game,rows,checks,store,stored,hash1,extra,seed_reads)=header()
 # XANA: 12-21-2026 (Claude) header() removes comments with patterns that do not know a quoted piece from code: a
 # comment mark inside a quoted piece would hide what follows it from every rule here, the two frozen hashes
 # included. So the quoted pieces that header() finds must be the ones that a compiler reads. (A comment on a
 # statement is C++ text beside it.)
 assert quoted((DLL/'CvArchiveDatabaseSchema.h').read_text())==pieces,'a comment mark inside a quoted piece of CvArchiveDatabaseSchema.h, which the frozen hashes would not see'
 assert body.count('"')==2*len(pieces) and '\\' not in ''.join(pieces)
 for piece in pieces: assert len(piece)<2000,'a quoted piece of %d characters'%len(piece)
 everything=steps+find+highest+game+rows+checks+store+stored+hash1+extra
 assert [len(x) for x in (steps,find,highest,game,rows,checks,store,stored,hash1,extra,seed_reads)]==[13,1,1,1,10,10,1,1,10,2,13] and len(''.join(everything+seed_reads))==len(''.join(pieces)),'a statement that the test cannot read'
 # XANA: 12-23-2026 The reader of the seed (Claude)
 # Its reads only read: one SELECT each, from the file's own tables by their full names, of one game (?1) but for the
 # list of games, in the order of a key unless the answer is one row, and with no word that writes or asks the clock.
 for st in seed_reads:
  assert st.startswith('SELECT ') and st.endswith(';') and st.count(';')==1 and ' FROM main.' in st and not re.search(r'\b(?:FROM|JOIN)\s+(?!main\.)',st),st
  assert not re.search(r'\b(INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER|ATTACH|DETACH|PRAGMA|VACUUM|BEGIN|COMMIT|game\.|temp\.|random|now|datetime)\b',st),st
  assert '?1' in st and (' ORDER BY ' in st or st.startswith('SELECT count(*) ') or 'WHERE iArchiveID = ?1;' in st),st
 assert [re.search(r' FROM main\.(\w+)',st).group(1) for st in seed_reads]==['Game','Game','Game','SchemaUpgrade','GameVictory','Participant','ParticipantPersonality','ParticipantControl','Contact','War','Elimination','War','Elimination']
 assert seed_reads[11:]==[q.replace(' FROM main.', ', iPersonalitiesBefore FROM main.') for q in seed_reads[9:11]]
 # XANA: 12-23-2026 The reader of the seed (Claude)
 # New steps append nullable columns to the frozen v1 definitions.
 schema=(DLL/'CvDatabaseSchema.h').read_text()
 # XANA: 01-01-2027 (Claude) Archive version 3 (2 until then): one step more, the column of the Match. The record hash is
 # of version 2 as before.
 assert '#define SQL_ARCHIVE_SCHEMA_VERSION (3)\n' in schema and '#define SQL_ARCHIVE_APPLICATION_ID (1131824961)\n' in schema and '#define SQL_RECORD_HASH_VERSION (2)\n' in schema
 assert re.findall(r'\{\s*(\d+)\s*,',body.split('aSteps[] =',1)[1].split('\n\t};',1)[0])==['1']*10+['2']*2+['3']
 steps,added=steps[:10],steps[10:]
 assert added==['ALTER TABLE main.%s ADD COLUMN iPersonalitiesBefore INTEGER;'%t for t in ('War','Elimination')]+['ALTER TABLE main.Game ADD COLUMN szMatch TEXT;']
 # The Match is a label: for people, outside the record hash and of no account to the seed. The step and the copy of
 # the game's row name it (the copy as the last column, from the game's settings), and nothing else does: no hash
 # list, no read of the seed, no check, and no line of CvDatabaseManager.cpp.
 assert [st.count('szMatch') for st in game]==[2] and game[0].count(', iGameSchemaVersion, szArchivedUTC, szMatch) SELECT ?1, ')==1 and game[0].count(' ?2, ?3, s.szMatch FROM game.Game AS g ')==1
 assert not [st for st in find+highest+rows+checks+store+stored+hash1+extra+seed_reads if 'szMatch' in st],'the Match is named outside the step and the copy of the game\'s row'
 assert 'szMatch' not in (DLL/'CvDatabaseManager.cpp').read_text() and 'szMatch' not in (DLL/'CvDatabaseManager.h').read_text() and 'szMatch' not in (DLL/'CvSeedData.h').read_text()
 assert extra==['SELECT i%sID, iPersonalitiesBefore FROM main.%s WHERE iArchiveID = ?1 ORDER BY i%sID LIMIT ?2;'%(t,t,t) for t in ('War','Elimination')]
 assert 1131824961==int.from_bytes(b'CvGA','big')
 for st in everything:
  assert st.endswith(';') and st.count(';')==1,st
  if st in added: continue  # The exact two ALTER statements were verified above. (XANA: 01-01-2027 (Claude) And the third, of the Match.)
  assert not re.search(r'\b(STRICT|PRAGMA|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|ATTACH|IF\s+NOT\s+EXISTS|REAL|BLOB|ANY|TEMP|TEMPORARY|TRIGGER|VIEW|ALTER|DROP|DELETE|REPLACE|IGNORE|CHECK|DEFAULT|AUTOINCREMENT|DEFERRABLE|random|last_insert_rowid)\b',st,re.I),st
  # Every table is named with its schema. (REFERENCES takes none: it means the table's own.)
  assert not re.search(r'\b(?:FROM|JOIN|INTO|UPDATE|TABLE|INDEX)\s+(?!(?:main|game)\.[A-Za-z]+\b)',st),'a table without its schema: '+st
 for st in steps:
  assert re.match(r'CREATE TABLE main\.[A-Za-z]+ \(',st) and re.search(r'\)( WITHOUT ROWID)?;$',st) and 'now' not in st,st
 assert sum(1 for st in steps if st.endswith(') WITHOUT ROWID;'))==9 and steps[0].startswith('CREATE TABLE main.Game (iArchiveID INTEGER PRIMARY KEY, szGameID TEXT NOT NULL UNIQUE, ')
 tables=[re.match(r'CREATE TABLE main\.(\w+) ',st).group(1) for st in steps]
 assert tables==['Game','GameOption','GameVictory','SchemaUpgrade','Participant','ParticipantPersonality','ParticipantControl','Contact','War','Elimination']
 # The copy reads the image only and sorts nothing; the clock is asked once; nothing is written for a game without its ending.
 for st in game+rows:
  assert not re.search(r'ORDER\s+BY|GROUP\s+BY|DISTINCT|UNION|LIMIT',st,re.I),st
  assert not re.search(r'\b(?:FROM|JOIN)\s+main\.',st),'the copy reads a table of the file: '+st
  assert st.count('?1')==1 and st.count('?2')==(1 if st is game[0] else 0),st
  assert 'FROM game.Game AS g CROSS JOIN game.GameEnd AS e ON e.iSingleton = g.iSingleton' in st or 'FROM game.GameEnd AS e' in st,'a copy statement that does not begin at the ending: '+st
 # XANA: 12-23-2026 (Claude) The moment of the write is a text that the DLL binds (?3); no statement asks SQLite for the time.
 for st in everything: assert not re.search(r"\bnow\b|datetime|julianday|strftime|unixepoch|\bdate\(|\btime\(",st),'a statement asks SQLite for the time: '+st
 for st in list(game)+list(rows): assert st.count('?3')==(1 if st is game[0] else 0),'?3 is the moment of the write, in the game\'s row only: '+st
 # XANA: 01-01-2027 (Claude) (the Match follows the moment of the write: the last column of the copy, as it is the last of the file's table)
 assert "?2, ?3, s.szMatch FROM game.Game AS g" in game[0] and game[0].startswith('INSERT INTO main.Game (iArchiveID, szGameID, ') and 'SELECT ?1, g.szGameID, ' in game[0]
 assert 'iWinnerParticipantID' not in game[0],'the winner is written once its participant is there'
 assert [re.match(r'(?:INSERT INTO|UPDATE) main\.(\w+)',st).group(1) for st in rows]==['GameOption','GameVictory','SchemaUpgrade','Participant','Game','ParticipantPersonality','ParticipantControl','Contact','War','Elimination'],'the order of the foreign keys'
 for cond in ['CROSS JOIN game.Participant AS p ON p.iTurnJoined <= e.iEndTurn','CROSS JOIN game.ParticipantPersonality AS y ON y.iTurn <= e.iEndTurn','CROSS JOIN game.ParticipantControl AS k ON k.iTurn <= e.iEndTurn','CROSS JOIN game.Contact AS c ON c.iTurn <= e.iEndTurn',
   'CROSS JOIN game.War AS w ON w.iStartTurn <= e.iEndTurn','CROSS JOIN game.Elimination AS x ON x.iTurn <= e.iEndTurn','CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.iEndTurn END',
   'CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.szEndKey END','CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.iLoserParticipantID END','CASE WHEN w.iEndTurn <= e.iEndTurn THEN w.iPersonalitiesBefore END','LEFT JOIN game.WarEvaluation AS v ON v.iWarID = w.iWarID',
   'LEFT JOIN game.ParticipantName AS n ON n.iParticipantID = p.iParticipantID','LEFT JOIN game.ParticipantEnd AS c ON c.iParticipantID = p.iParticipantID','CROSS JOIN game.SchemaUpgrade AS u;']:
  assert sum(st.count(cond) for st in rows)==1,cond
 # Each copy names the columns of its table, all of them (the winner and the hash follow by UPDATE), in the table's order.
 columns={}
 for table,st in zip(tables,steps): columns[table]=re.findall(r'[(,] ?([a-z]+[A-Z]\w*) (?:INTEGER|TEXT)',st)
 for st in game+[r for r in rows if r.startswith('INSERT')]:
  m=re.match(r'INSERT INTO main\.(\w+) \(([A-Za-z, ]+)\) SELECT ',st);assert m,st
  left=[c for c in columns[m.group(1)] if c not in ('iWinnerParticipantID','szRecordHash','iRecordHashVersion')] if m.group(1)=='Game' else columns[m.group(1)]
  if m.group(1) in ('War','Elimination'): left=left+['iPersonalitiesBefore']
  if m.group(1)=='Game': left=left+['szMatch']   # XANA: 01-01-2027 (Claude) the column of archive version 3, behind those of version 1
  assert m.group(2).split(', ')==left,'the copy of %s does not name the table\'s columns in their order'%m.group(1)
 # The number of a new game looks at every table of the file.
 assert highest[0]=='SELECT max(0, '+', '.join('ifnull((SELECT max(iArchiveID) FROM main.%s), 0)'%t for t in tables)+');',highest[0]
 # The counts before the commit: a table each, under the condition that its copy statement has, and without that statement's other joins.
 counted=[]
 for st,copied in zip(checks[:-1],[r for r in rows if r.startswith('INSERT')]):
  m=re.match(r'SELECT \(SELECT count\(\*\) FROM main\.(\w+) WHERE iArchiveID = \?1\) - \(SELECT count\(\*\) FROM game\.GameEnd AS e CROSS JOIN game\.(\w+) AS (\w)( ON [A-Za-z. <=]+)?\);$',st)
  assert m and m.group(1)==m.group(2) and re.match(r'INSERT INTO main\.%s '%m.group(1),copied),st
  assert ('CROSS JOIN game.%s AS %s%s'%(m.group(2),m.group(3),m.group(4) or '')) in copied and 'LEFT JOIN' not in st,st
  counted.append(m.group(1))
 assert counted==tables[1:],counted
 last=checks[-1]
 assert last.startswith('SELECT CASE WHEN EXISTS (SELECT 1 FROM game.SchemaUpgrade WHERE iFromVersion < 3) THEN 0 ELSE ') and last.endswith(' END;') and 'main.' not in last
 for need in ['NOT EXISTS (SELECT 1 FROM game.GameSettings)','NOT EXISTS (SELECT 1 FROM game.ParticipantName AS n WHERE n.iParticipantID = p.iParticipantID)','NOT EXISTS (SELECT 1 FROM game.ParticipantEnd AS c WHERE c.iParticipantID = p.iParticipantID)','CROSS JOIN game.Participant AS p ON p.iTurnJoined <= e.iEndTurn']: assert last.count(need)==1,need
 # The record hash: bounded, in the order of the key, every column of the table but the six that it leaves out, in the table's order.
 # (XANA: 01-01-2027 (Claude) The tables of version 1: what a later version has added is in a list of its own, or in none, as the Match.)
 for i,(table,st) in enumerate(zip(tables,hash1)):
  m=re.match(r'SELECT ([A-Za-z, ]+) FROM main\.(\w+) WHERE iArchiveID = \?1 (?:ORDER BY ([A-Za-z, ]+) )?LIMIT \?2;$',st);assert m and m.group(2)==table,st
  assert (m.group(3) is not None)==(i>0),st
  assert m.group(1).split(', ')==[c for c in columns[table] if c not in UNCOVERED],'record hash list 1 does not cover the columns of %s in their order'%table
  key=re.search(r'PRIMARY KEY \(iArchiveID, ([A-Za-z, ]+)\)',steps[i])
  assert i==0 or m.group(3)==key.group(1),'the rows of %s are not hashed in the order of their key'%table
 # FROZEN once a DLL with them has been released: files on players' disks carry these texts, and hashes made from this list.
 FROZEN={'steps of archive version 1':(steps,'15483a7519c7ba355ebdef3dd6344a7460c6e4eeb6ae03b4c01639add5fdf81d'),
         'record hash list 1':(hash1,'8f691299c4746842419a65ee11237c60ef541518c41a01c3de46da300d730cbf')}
 for name,(sts,h) in FROZEN.items():
  got=hashlib.sha256('\n'.join(sts).encode('ascii')).hexdigest()
  assert got==h,'the %s were changed (hash %s); add a step with a new version, or a new list, instead'%(name,got)
 # The block in CvDatabaseManager.cpp: before the line where the tests cut the file, and the header in that file only.
 manager=(DLL/'CvDatabaseManager.cpp').read_text();cut=manager.index('static CvString toUTF8(CvWString const& szWide)')
 for name in ['bool CvDatabaseManager::archiveGame(const char* szEvent, bool bSecondChance,\n\tint iBusyMilliseconds)\n{','bool CvDatabaseManager::computeRecordHash(','bool CvDatabaseManager::isRecordIntact(']: assert 0<manager.find(name)<cut,name
 assert manager.count('#include "CvArchiveDatabaseSchema.h"')==1 and not any('CvArchiveDatabaseSchema.h' in f.read_text(errors='replace') for f in list(DLL.glob('*.cpp'))+list(DLL.glob('*.h')) if f.name not in ('CvDatabaseManager.cpp','CvArchiveDatabaseSchema.h','CvDatabaseSchema.h'))
 assert manager.index('#include "CvGameDatabaseSchema.h"')<manager.index('#include "CvArchiveDatabaseSchema.h"')
 assert '\tbool archiveGame(const char* szEvent, bool bSecondChance, int iBusyMilliseconds = 2000);\n' in (DLL/'CvDatabaseManager.h').read_text()
 tag='// XANA: 12-21-2026 The archive file (Claude)\n';start=manager.index(tag+'/*\tThe archive file (docs/SQLiteGameDatabase.md)');block=manager[start:manager.index(tag,start+len(tag))]
 code=re.sub(r'/\*.*?\*/','',block,flags=re.S);code=re.sub(r'//[^\n]*','',code)
 # A reason is what the screen shows after "; NOT archived: ", where it has room for 12 characters.
 reasons=set(re.findall(r'notArchived\(kOutcome, (?:\w+ != SQLITE_OK \? )?(?:busyOr\(\w+, )?"([^"]*)"',code))|set(re.findall(r'return "([^"]*)";',code.split('const char* lookAtArchiveFile(',1)[1].split('bool isFileThere(',1)[0]))
 reasons|=set(re.findall(r'\? "([^"]*)" : szOtherwise',code))|set(re.findall(r': \(iError == SQLITE_OK \? NULL : "([^"]*)"\)',code))|set(re.findall(r'\) :\s+"([^"]*)", iError,',code))
 assert reasons==set(['no database','wrong thread','transaction','no path','open failed','settings','read-only','not a file','unreadable','not SQLite','WAL mode','UTF-16','file busy','no image','no lock',
   'not created','not ours','no number','no ending','write failed','incomplete','no hash']),sorted(reasons)
 assert max(len(r) for r in reasons)==12 and code.count('notArchived(kOutcome, ')==len(re.findall(r'notArchived\(kOutcome, (?:"|busyOr\(|szRefused,|\w+ != SQLITE_OK \? busyOr\()',code))
 assert '"%.60s; NOT archived: %.12s"' in code and '"%.60s; %s", szEvent, kOutcome.bBefore ? "archived before" : "archived"' in code
 # The copy of the image belongs to SQLite from the call that takes it: nothing in the block releases anything.
 # Only the flag-30 debug copy grows to receive the frozen history.
 assert 'sqlite3_free' not in code and 'SQLITE_DESERIALIZE_READONLY' not in code
 assert re.findall(r'sqlite3_deserialize\((\w+), "[^"]+", pImage, iBytes, iBytes,\s*([^)]*)\)',code)==[
  ('pArchive','SQLITE_DESERIALIZE_FREEONCLOSE'),
  ('pCopy','SQLITE_DESERIALIZE_FREEONCLOSE | SQLITE_DESERIALIZE_RESIZEABLE')]
 # Every function of SQLite that the block calls is one that the console check makes in the MSVC build (BuildSQLite), or
 # that the DLL's code from before the archive makes. A call that neither makes gets a checked line in check-file.h first.
 ran=''.join(f.read_text(errors='replace') for f in sorted((DLL/'BuildSQLite').glob('check*')))+manager[:start]+''.join((DLL/n).read_text() for n in ['SQLiteConnection.cpp','SQLiteStatement.cpp','SQLiteTransaction.cpp'])
 calls=set(re.findall(r'\b(sqlite3_\w+)\(',code))|set(re.findall(r'->(x[A-Z]\w+)\(',code))
 assert len(calls)>=25 and not [c for c in calls if not re.search(r'\b%s\('%c,ran)],'calls of SQLite that neither the console check nor the DLL\'s older code makes: %r'%sorted(c for c in calls if not re.search(r'\b%s\('%c,ran))
 # No statement of the block names a table without its schema
 for lit in re.findall(r'"((?:[^"\\]|\\.)*)"',code):
  assert not re.search(r'\b(?:FROM|JOIN|INTO|UPDATE)\s+(?!(?:main|game)\.)[A-Za-z]',lit),'a table without its schema in CvDatabaseManager.cpp: '+lit
 # The order of the write: what needs no look at the file, the file's first bytes, the settings, the first read, the image,
 # the look of a second chance, read-only, the lock, the copy, the commit. And one way out that closes the connection.
 write=code[code.index('void writeGameToArchive('):code.index('bool CvDatabaseManager::archiveGame(')]
 order=['"PRAGMA temp_store = MEMORY;"','lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError);','isFileThere(szJournal)','"SELECT count(*) FROM main.sqlite_schema;"','szRefused = judgeArchiveHeader(iFileBytes, aHeader);',
   '"PRAGMA foreign_keys = ON;"','SQLITE_DBCONFIG_ENABLE_TRIGGER','SQLITE_DBCONFIG_ENABLE_VIEW','"ATTACH DATABASE \':memory:\' AS game;"','sqlite3_serialize(pGame, "main", &iBytes, 0);','sqlite3_deserialize(pArchive, "game", pImage, iBytes, iBytes,',
   'if (bSecondChance && iFileBytes > 0)','if (identifyArchive(pArchive, szWhich, iLookError) == ARCHIVE_IS_OURS &&','findArchivedGame(pArchive, bFound, iArchiveID) && bFound)','sqlite3_db_readonly(pArchive, "main") != 0','"BEGIN IMMEDIATE;"','if (archiveUnderLock(pArchive, kOutcome))','"COMMIT;"','"ROLLBACK;"']
 at=[write.find(o) for o in order];assert -1 not in at and at==sorted(at),'the order of things in writeGameToArchive: %r'%[o for o,a in zip(order,at) if a<0]
 # The connection's settings are made and read back. No run can show two of them: no statement of the copy needs temporary
 # storage, and a view cannot stand in for a table of the archive (the identification compares NOT NULL and the key, which
 # the columns of a view do not have), so nothing here ever reads one.
 for setting in ['"PRAGMA temp_store = MEMORY;", NULL, NULL, NULL) != SQLITE_OK ||\n\t\t\t!readInteger(pArchive, "PRAGMA temp_store;", 0, iAnswer) || iAnswer != 2)',
   '"PRAGMA foreign_keys = ON;", NULL, NULL, NULL) != SQLITE_OK ||\n\t\t\t!readInteger(pArchive, "PRAGMA foreign_keys;", 0, iAnswer) || iAnswer != 1)',
   'if (sqlite3_db_config(pArchive, SQLITE_DBCONFIG_ENABLE_TRIGGER, 0, &iTriggers) != SQLITE_OK ||\n\t\t\tsqlite3_db_config(pArchive, SQLITE_DBCONFIG_ENABLE_VIEW, 0, &iViews) != SQLITE_OK ||\n\t\t\tiTriggers != 0 || iViews != 0)']:
  assert write.count(setting)==1,'a setting of the archive\'s connection: '+setting
 call=code[code.index('bool CvDatabaseManager::archiveGame('):code.index('bool CvDatabaseManager::computeRecordHash(')]
 assert call.count('sqlite3_open_v2(')==1 and call.count('sqlite3_close(pArchive)')==1 and call.count('return')==1 and call.index('writeGameToArchive(')<call.index('sqlite3_close(pArchive)')<call.index('logState(szLog,')
 assert 'getLocationForFile(szFailure, true)' in call and call.index('isValid()')<call.index('m_uiOwnerThread')<call.index('sqlite3_txn_state(')<call.index('getLocationForFile(')<call.index('sqlite3_open_v2(')<call.index('sqlite3_busy_timeout(pArchive, iBusyMilliseconds);')
 assert 'SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, NULL);' in call
 # Under the lock: a new archive is a file of 0 bytes; any other is identified; then the copy, whose gate is the game's own row.
 lock=code[code.index('bool archiveUnderLock('):code.index('void writeGameToArchive(')]
 assert lock.index('lookAtArchiveFile(')<lock.index('if (iFileBytes == 0)')<lock.index('runSchemaSteps(pArchive, ArchiveDatabaseSchema::aSteps,')<lock.index('identifyArchive(pArchive, szWhich, iError)')<lock.index('return copyGameToArchive(pArchive, SQL_SCHEMA_VERSION, kOutcome);')
 copy=code[code.index('bool copyGameToArchive('):code.index('const int ARCHIVE_HEADER_BYTES')]
 assert (copy.index('findArchivedGame(')<copy.index('szHighestArchiveID')<copy.index('GetSystemTimeAsFileTime(&kNow);')<copy.index('execCopyGame(pArchive, iNewID, iGameSchemaVersion, szNowUTC)')<copy.index('if (sqlite3_changes(pArchive) != 1)\n\t\t\treturn notArchived(kOutcome, "no ending", SQLITE_OK, NULL);')
  <copy.index('ArchiveDatabaseSchema::aCopyRows[i]')<copy.index('ArchiveDatabaseSchema::aCheckRows[i]')<copy.index('hashRecord(pArchive, iNewID, SQL_RECORD_HASH_VERSION,')<copy.index('ArchiveDatabaseSchema::szStoreHash'))
def recipe():
 """The record hashes of the two fixed games, a third time: Python's own SQLite, whole numbers, and the description of
 the docs. The tables in their order; of each, every column in the table's order but the six; the rows by their key."""
 steps=header()[2][0][:10]  # Resolve the two fixed games by v1 rules only.
 db=sqlite3.connect(':memory:')
 for st in steps: db.execute(st)
 for st in FIXED_GAMES: db.execute(st)
 def record_hash(game):
  out=bytearray(b'V'+(1).to_bytes(4,'big'))
  for place,st in enumerate(steps):
   table=re.match(r'CREATE TABLE main\.(\w+) ',st).group(1)
   info=db.execute('PRAGMA main.table_info(%s)'%table).fetchall()
   covered=[r[1] for r in info if r[1] not in UNCOVERED];key=[r[1] for r in sorted(info,key=lambda r:r[5]) if r[5]>0 and r[1]!='iArchiveID']
   out+=b'T'+bytes([place])
   for row in db.execute('SELECT %s FROM main.%s WHERE iArchiveID = ?%s'%(', '.join(covered),table,' ORDER BY '+', '.join(key) if key else ''),(game,)):
    out+=b'R'
    for value in row:
     if value is None: out+=b'N'+bytes(4)
     elif isinstance(value,int): out+=b'I'+(8).to_bytes(4,'big')+value.to_bytes(8,'big',signed=True)
     elif isinstance(value,str): raw=value.encode('utf-8');out+=b'S'+len(raw).to_bytes(4,'big')+raw
     else: raise AssertionError(value)
  h=0xcbf29ce484222325
  for b in out: h=((h^b)*0x100000001b3)&0xFFFFFFFFFFFFFFFF
  return '%016x'%h,len(out)
 return record_hash(1),record_hash(2)
# XANA: 12-21-2026 The summary's queries for a database browser (Claude)
def docs_queries():
 """The three queries, as docs/SQLiteGameDatabase.md has them: {name: text}. Each is a fenced sql block whose
 first line names it; a block that is missing, renamed, twice there or out of order fails here."""
 docs=(ROOT/'docs/SQLiteGameDatabase.md').read_text(encoding='utf-8')
 blocks=re.findall(r'^```sql\n(-- archive query: ([^\n]*)\n.*?)^```\n',docs,re.S|re.M)
 found=[name for _,name in blocks]
 assert found==list(QUERY_NAMES),'the sql blocks of docs/SQLiteGameDatabase.md that begin with "-- archive query: " are %r, not %r'%(found,list(QUERY_NAMES))
 queries=dict((name,text) for text,name in blocks)
 # The defaults of the window are this DLL's: the mod's ID from the XML, the ruleset key from the header
 mod=re.search(r'<DefineName>SAVE_VERSION</DefineName>\s*<iDefineIntVal>(\d+)</iDefineIntVal>',(ROOT/'Assets/XML/GlobalDefines_advc.xml').read_text(encoding='latin-1')).group(1)
 ruleset=re.search(r'^#define SQL_RULESET_KEY "([^"]+)"',(DLL/'CvDatabaseSchema.h').read_text(),re.M).group(1)
 assert QUERY_WINDOW[0]=='  WHERE iModID = %s '%mod and QUERY_WINDOW[1]=="    AND szRulesetKey = '%s' "%ruleset,(mod,ruleset)
 for name in QUERY_NAMES:
  text=queries[name]
  # The window is chosen in the first lines, once, and each of its three lines says that it is to be edited
  assert text.count('WITH Newest (iArchiveID) AS (\n  SELECT iArchiveID FROM Game\n')==1,name
  for line in QUERY_WINDOW: assert text.count(line)==1 and re.search(re.escape(line)+r' *-- edit: ',text),(name,line)
  assert text.count('  ORDER BY iArchiveID DESC\n')==1,'the query "%s" of the docs does not take the newest games'%name
  assert text.index(QUERY_WINDOW[0])<text.index(QUERY_WINDOW[1])<text.index('  ORDER BY iArchiveID DESC\n')<text.index(QUERY_WINDOW[2]),name
  # One statement, which only reads, in the SQL of 2014: no word of a later SQLite (a rule for the text; no SQLite of 2014 has run it)
  code=re.sub(r'--[^\n]*','',text)
  assert code.count(';')==1 and code.rstrip().endswith(';'),name
  bad=re.search(QUERY_FORBIDDEN,re.sub(r"'[^']*'",'',code),re.I)
  assert not bad,'the query "%s" of the docs has "%s"'%(name,bad.group(0))
  assert max(len(line) for line in text.split('\n'))<=100,name
 return queries
def run_docs_queries(d):
 """Runs the docs' three queries with Python's own SQLite (not the DLL's 3.55.0: a database browser has another
 one too) on two files that the compiled test has left in its folder: the thirteen known games, every number
 against the values worked out by hand above; and the 100 games of the sizes, each query in under a second."""
 import time
 queries=docs_queries()
 expected={'leaders':(QUERY_LEADERS_COLUMNS,QUERY_LEADERS),'pairs':(QUERY_PAIRS_COLUMNS,QUERY_PAIRS),'endings':(QUERY_ENDINGS_COLUMNS,QUERY_ENDINGS)}
 def run(db,text):
  cursor=db.execute(text);columns=tuple(c[0] for c in cursor.description);rows=cursor.fetchall()
  return columns,rows
 def edited(text,line,value):
  """The query with one line of its window edited, as the docs say a reader may"""
  at=QUERY_WINDOW.index(line);new=line.replace(("14223","'AdvCiv.types.1'","10")[at],value);assert new!=line and text.count(line)==1
  return text.replace(line,new)
 known=sqlite3.connect((d/'queries.sqlite').as_uri()+'?mode=ro',uri=True)   # (for reading only)
 try:
  before=(d/'queries.sqlite').read_bytes()
  assert known.execute('SELECT count(*) FROM Game').fetchone()==(13,)
  for name in QUERY_NAMES:
   columns,rows=run(known,queries[name]);want_columns,want=expected[name]
   assert columns==want_columns,'the query "%s" of the docs gives the columns %r'%(name,columns)
   for row in rows:
    for value in row: assert value is None or type(value) in (int,str),(name,row)
   if rows!=want:
    for got,exp in zip(rows,want):
     if got!=exp: raise AssertionError('the query "%s" of the docs: expected\n %r\ngot\n %r\n%s'%(name,exp,got,
      ', '.join('%s %r for %r'%(c,g,e) for c,g,e in zip(columns,got,exp) if g!=e)))
    raise AssertionError('the query "%s" of the docs gives %d rows, not %d: %r'%(name,len(rows),len(want),[r[:4] for r in rows]))
  # The window, edited as the docs say: every game of the mod and ruleset (-1: the oldest game counts too, with
  # its turn limit and its leader F), the newest game alone, another mod's ID, another ruleset key.
  endings=queries['endings'];leaders=queries['leaders'];pairs=queries['pairs']
  assert run(known,edited(endings,QUERY_WINDOW[2],'-1'))[1]==[('RETIRED',6),('TIME',1),('VICTORY',4)]
  assert run(known,edited(endings,QUERY_WINDOW[2],'1'))[1]==[('RETIRED',1)]
  assert run(known,edited(endings,QUERY_WINDOW[2],'2'))[1]==[('RETIRED',1),('VICTORY',1)]
  assert run(known,edited(endings,QUERY_WINDOW[2],'11'))[1]==[('RETIRED',6),('TIME',1),('VICTORY',4)]
  assert run(known,edited(endings,QUERY_WINDOW[0],'14224'))[1]==[('DEFEAT',1)]
  assert run(known,edited(endings,QUERY_WINDOW[1],"'Other.types.9'"))[1]==[('DEFEAT',1)]
  assert run(known,edited(endings,QUERY_WINDOW[0],'0'))[1]==[]
  everyone=run(known,edited(leaders,QUERY_WINDOW[2],'-1'))[1]
  assert [r[:4] for r in everyone]==[('LEADER_A',NAME['LEADER_A'],1,9),('LEADER_A',NAME['LEADER_A'],0,2),('LEADER_B',NAME['LEADER_B'],0,10),
   ('LEADER_C',NAME['LEADER_C'],0,5),('LEADER_D',NAME['LEADER_D'],0,4),('LEADER_E',NAME['LEADER_E'],0,1),('LEADER_F',NAME['LEADER_F'],1,1)],everyone
  assert [r[:6] for r in run(known,edited(pairs,QUERY_WINDOW[2],'1'))[1]]==[('LEADER_A',NAME['LEADER_A'],'LEADER_B',NAME['LEADER_B'],1,1),('LEADER_B',NAME['LEADER_B'],'LEADER_A',NAME['LEADER_A'],1,1)]
  # In the other mod's game F conquers A, a person's: a DIRECT war worth 50 to F and won, a death, a conquest
  foreign=run(known,edited(leaders,QUERY_WINDOW[0],'14224'))[1]
  assert foreign==[('LEADER_A',NAME['LEADER_A'],1, 1,0,1,0, None,0, 0,0,0, 1,0,0, 0,1, None,0,None,0, None,0,None,0),
   ('LEADER_F',NAME['LEADER_F'],0, 1,0,0,1, 2100,1, 1,0,0, 0,0,0, 1,0, 50,1,50,1, None,0,None,0)],foreign
  assert run(known,edited(pairs,QUERY_WINDOW[0],'14224'))[1]==[('LEADER_A',NAME['LEADER_A'],'LEADER_F',NAME['LEADER_F'],1,1, 0,0,0)+_NONE+(0,0),
   ('LEADER_F',NAME['LEADER_F'],'LEADER_A',NAME['LEADER_A'],1,1, 1,0,0, 50,1,50,1,None,0,None,0, 0,1)]
 finally: known.close()
 assert (d/'queries.sqlite').read_bytes()==before and not (d/'queries.sqlite-journal').exists()
 # XANA: 12-21-2026 (Claude) A leader under several names (games in several languages): a row shows the last, in the
 # order of their bytes, of the names that the row's own participants have. The known games give every leader one name,
 # so min() in place of max() passed here. A hand therefore changes three names in a copy of the file: B is "Bjorn" in
 # game 13 and "Bj\u00f8rn" in game 2 (before and after "Bj\u00f6rn" in bytes), and A is "Alexandros" in game 7, the one
 # in which AI Auto Play runs it.
 shutil.copyfile(d/'queries.sqlite',d/'names.sqlite')
 named=sqlite3.connect(str(d/'names.sqlite'))
 try:
  for name,game,key in (('Bjorn',13,'LEADER_B'),('Bj\u00f8rn',2,'LEADER_B'),('Alexandros',7,'LEADER_A')):
   assert named.execute('UPDATE Participant SET szLeaderName = ? WHERE iArchiveID = ? AND szLeaderKey = ?',(name,game,key)).rowcount==1
  named.commit()
  # leaders: A as a person's keeps its name (game 7 is not among those participants), A as the AI's has the new one,
  # B has the last of its three
  want=[(r[0],'Alexandros' if r[0]=='LEADER_A' and r[2]==0 else 'Bj\u00f8rn' if r[0]=='LEADER_B' else r[1])+r[2:] for r in QUERY_LEADERS]
  got=run(named,queries['leaders'])[1]
  assert want!=QUERY_LEADERS and got==want,[r[:3] for r in got]
  # pairs: game 7 has A with each of the others; games 2 and 13 have B with A alone
  def shown(leader,other,name): return 'Alexandros' if leader=='LEADER_A' else 'Bj\u00f8rn' if (leader,other)==('LEADER_B','LEADER_A') else name
  want=[(r[0],shown(r[0],r[2],r[1]),r[2],shown(r[2],r[0],r[3]))+r[4:] for r in QUERY_PAIRS]
  got=run(named,queries['pairs'])[1]
  assert want!=QUERY_PAIRS and got==want,[r[:4] for r in got]
 finally: named.close()
 # The file of 100 games of 18 civs (839,680 bytes): each query as the docs have it (the newest ten games) and with
 # the window opened to all 100, the best of three runs each, in under a second.
 large=sqlite3.connect((d/'sizes.sqlite').as_uri()+'?mode=ro',uri=True)
 try:
  assert large.execute('SELECT count(*) FROM Game').fetchone()==(100,)
  times=[]
  for name in QUERY_NAMES:
   for text in (queries[name],edited(queries[name],QUERY_WINDOW[2],'-1')):
    best=None
    for again in range(3):
     start=time.perf_counter();columns,rows=run(large,text);took=time.perf_counter()-start;best=took if best is None else min(best,took)
    assert rows and best<1.0,'the query "%s" of the docs took %.2f s on the file of 100 games'%(name,best)
    times.append((best,len(rows)))
  assert run(large,queries['endings'])[1]==[('VICTORY',10)] and run(large,edited(queries['endings'],QUERY_WINDOW[2],'-1'))[1]==[('VICTORY',100)]
  # (18 civs of five leaders, one of them the human's with AI Auto Play running it: five rows, every one the AI's; and 25 pairs)
  assert times[0][1]==5 and times[1][1]==5 and times[2][1]==25 and times[3][1]==25
 finally: large.close()
 print("the docs' queries (leaders, pairs, endings), run by Python's SQLite %s: every number of the known games as worked out by hand; "
  'on the file of 100 games %s ms for the newest ten and %s ms for all 100'%(sqlite3.sqlite_version,
  ', '.join('%.2f'%(1000*t[0]) for t in times[0::2]),', '.join('%.2f'%(1000*t[0]) for t in times[1::2])))
# XANA: 12-21-2026 The summary's queries for a database browser (Claude)
with tempfile.TemporaryDirectory(prefix='advciv-sqlarchive-') as td:
 d=pathlib.Path(td)
 static_checks()
 (h1,n1),(h2,n2)=recipe()
 assert (h1,h2)==(FIXED_HASH_1,FIXED_HASH_2),'the record hashes of the two fixed games, by Python\'s recipe: %s (a stream of %d bytes) and %s (%d bytes)'%(h1,n1,h2,n2)
 net=(ROOT/'tests/test_sqlite_net_command.py').read_text()
 part=lambda name: re.search(r"^%s=r'''(.*?)^'''"%name,net,re.S|re.M).group(1)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand','CvSQLStructs']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvDatabaseQuery.h','CvSeedData.h','CvSeedSnapshot.h']: shutil.copy(DLL/n,d)
 (d/'sqlite').mkdir();shutil.copy(DLL/'sqlite/sqlite3.h',d/'sqlite')
 # As in the other tests, only the Windows path discovery is replaced. Here the stand-in also counts how often it is asked, and
 # how often for the folders; and it fails as the real one does, with what Windows said.
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; extern int g_iPathLookups, g_iPathFolders; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool bMakeFolder) { g_iPathLookups++; if (bMakeFolder) g_iPathFolders++; szFailure = (testDatabasePath.empty() ? "folder 2, error 5" : ""); return testDatabasePath; }\n''';manager.write_text(s)
 (d/'CvGameCoreDLL.h').write_text(part('STUB'));(d/'CvGame.h').write_text(part('GAME_H'));(d/'CvMessageControl.h').write_text(part('CONTROL_H'))
 quoted=lambda t:'"%s"'%t.replace('\\','\\\\').replace('"','\\"')
 (d/'test.cpp').write_text(TEST.replace('@CLOCK_CASES@',clock_cases()).replace('@FIXED_HASH_1@',FIXED_HASH_1).replace('@FIXED_HASH_2@',FIXED_HASH_2)+'\nconst char* const FIXED_GAMES=\n'+'\n'.join(' '+quoted(st) for st in FIXED_GAMES)+';\n')
 # The functions of CvGame.cpp that record a game, exactly as CvGame.cpp has them (see tests/test_sqlite_savegame.py).
 game_cpp=(DLL/'CvGame.cpp').read_text()
 start=game_cpp.index('void CvGame::registerInDatabase()\n');end=game_cpp.index('// XANA: 12-16-2026 Per-game database in the savegame (Claude)\n',start)
 # XANA: 01-01-2027 (Claude) CvSQLCommand.h: the cut has CvGame::getGameLabel, which asks CvSQLCommand for a label as a command stores it (CvGame.cpp includes the header)
 (d/'game_glue.cpp').write_text('#include "CvGameCoreDLL.h"\n#include "CvGame.h"\n#include "CvDatabaseManager.h"\n#include "CvSeedSnapshot.h"\n#include "CvSQLCommand.h"\n#line 1 "CvGame.cpp (cut)"\n'+game_cpp[start:end])
 lib=os.environ.get('SQLITE_TEST_LIBRARY')
 if not lib:
  # Use exactly the same upstream core source manifest as the Windows build.
  manifest=(DLL/'BuildSQLite/Makefile.sqlite').read_text()
  sources=re.findall(r'\$\(SQLITE_OBJ_DIR\)\\([a-zA-Z0-9_]+)\.obj',manifest.split('sqlite_dll:',1)[0])
  sources=list(dict.fromkeys(sources));assert len(sources)==87
  objects=[]
  for name in sources:
   obj=d/(name+'.o');objects.append(str(obj))
   subprocess.run(['gcc','-std=c89','-w','-DSQLITE_CORE','-DSQLITE_THREADSAFE=0','-DSQLITE_ENABLE_DESERIALIZE','-DSQLITE_OMIT_LOAD_EXTENSION',
                   '-DSQLITE_DISABLE_INTRINSIC=1','-DSQLITE_HAVE_C99_MATH_FUNCS=0','-I',str(DLL/'sqlite'),'-c',str(DLL/'sqlite'/(name+'.c')),'-o',str(obj)],check=True)
  lib=str(d/'libsqlite3_3550.a');subprocess.run(['ar','rcs',lib]+objects,check=True)
 flags=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-I',str(d)]
 sanitize=bool(os.environ.get('SQLITE_TEST_SANITIZE'))
 # Any report of UBSan ends the run, as in the other tests
 if sanitize: flags[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
 sources=[str(d/(n+'.cpp')) for n in names]+[str(d/'game_glue.cpp')]
 subprocess.run(flags+sources+[str(d/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test')],check=True)
 subprocess.run([str(d/'test')],check=True,cwd=d)
 run_docs_queries(d) # XANA: 12-21-2026 The summary's queries for a database browser (Claude)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # A DLL that knows archive version 2 only, the version before the Match: this DLL's sources, with the archive's version
 # number, its list of steps and its copy statement put back to what the DLL before this one had. (The copy statement by
 # its hash: the text of that DLL's header.) It writes into the file of version 3 that the run above has left, and makes
 # a file of version 2, which this DLL's binary then upgrades.
 older=d/'older';older.mkdir()
 for f in d.iterdir():
  if f.suffix in ('.h','.cpp'): shutil.copy(f,older)
 shutil.copytree(d/'sqlite',older/'sqlite')
 def put_back(name,changes):
  text=(older/name).read_text()
  for now,before in changes:
   assert text.count(now)==1,(name,now);text=text.replace(now,before)
  (older/name).write_text(text)
 put_back('CvDatabaseSchema.h',[('#define SQL_ARCHIVE_SCHEMA_VERSION (3)\n','#define SQL_ARCHIVE_SCHEMA_VERSION (2)\n')])
 put_back('CvArchiveDatabaseSchema.h',[('\t\t{ 3, "ALTER TABLE main.Game ADD COLUMN szMatch TEXT;" },\n',''),
  ('"bUWAI, iMajorCivsAtStart, iGameSchemaVersion, szArchivedUTC, szMatch) "\n','"bUWAI, iMajorCivsAtStart, iGameSchemaVersion, szArchivedUTC) "\n'),
  ('"s.bUWAI, s.iMajorCivsAtStart, ?2, ?3, s.szMatch "\n','"s.bUWAI, s.iMajorCivsAtStart, ?2, ?3 "\n')])
 before=re.sub(r'//[^\n]*','',re.sub(r'/\*.*?\*/','',(older/'CvArchiveDatabaseSchema.h').read_text(),flags=re.S))
 copy_before=''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',before.split('szCopyGame =',1)[1].split(';\n',1)[0]))
 assert hashlib.sha256(copy_before.encode('ascii')).hexdigest()=='053961c69b2299645bb61425b005924a1278b10e427c955aa107908d035f7290','the copy statement of archive version 2'
 assert 'szMatch' not in before and re.findall(r'\{\s*(\d+)\s*,',before.split('aSteps[] =',1)[1].split('\n\t};',1)[0])==['1']*10+['2']*2
 flags_older=[f if f!=str(d) else str(older) for f in flags]
 subprocess.run(flags_older+[str(older/(n+'.cpp')) for n in names]+[str(older/'game_glue.cpp'),str(older/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test_older')],check=True)
 subprocess.run([str(d/'test_older'),'older'],check=True,cwd=d)
 subprocess.run([str(d/'test'),'after'],check=True,cwd=d)
 # XANA: 01-01-2027 Game labels typed in the game (Claude)
 # In processes of their own, because they set up SQLite before its first use: memory that runs out (each of the first 300
 # allocations of a call in turn, then every second one; every fifth one where the sanitizers slow each call down), the
 # last part of that once more with every small allocation counted, and a file that may only be read.
 subprocess.run([str(d/'test'),'sweep','5' if sanitize else '2'],check=True,cwd=d)
 subprocess.run([str(d/'test'),'bare','5' if sanitize else '2'],check=True,cwd=d)
 subprocess.run([str(d/'test'),'readonly'],check=True,cwd=d)
 # The Release build of the DLL compiles FAssert away, and /W4 /WX turns some warnings into errors: tests/test_sqlite_savegame.py
 # imitates both for the production files, CvDatabaseManager.cpp with this block among them.
print('static rules for the archive\'s tables, the copy, the record hash and the write: passed')
