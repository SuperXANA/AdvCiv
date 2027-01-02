#!/usr/bin/env python3
"""C++03 host test of the SQL command net message draft.

XANA: 12-14-2026 SQL command net message (Claude)

Compiles the production CvSQLCommand and CvSQLStructs sources, the SQLite
wrappers, and the CvNetSQLCommand / sendSQLCommand code cut out of
CvMessageData.cpp and CvMessageControl.cpp, against small Civ stubs and the
bundled SQLite 3.55.0. A stand-in for the EXE (FakeDLL::sendMessageData below)
does what the real one does with a net message: serialize on the sender,
create an empty message of the same type, fill it from the bytes, execute.

This is not a Civ4 DLL build and not an in-game or two-machine test. The real
EXE's delivery order, timing and message size limit are outside its reach.

Run from the repository root: python3 tests/test_sqlite_net_command.py
SQLITE_TEST_LIBRARY may name a prebuilt SQLite 3.55.0 static library.
SQLITE_TEST_SANITIZE=1 adds ASan and UBSan.
"""
import os, pathlib, re, shutil, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
DLL=ROOT/'CvGameCoreDLL'
STUB=r'''
#ifndef TEST_CIV_H
#define TEST_CIV_H
#include <string>
#include <map>
#include <vector>
#include <sstream>
#include <fstream>
#include <algorithm>
#include <utility>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <cstdarg>
#include <climits>
#include <cmath>
#include <limits>
using std::sprintf;
namespace boost { class noncopyable { protected: noncopyable() {} ~noncopyable() {} private: noncopyable(const noncopyable&); noncopyable& operator=(const noncopyable&); }; }
namespace stdext { template<class K,class V> class hash_map : public std::map<K,V> {}; }
template<bool> struct TestStaticAssert; template<> struct TestStaticAssert<true> { enum { value=1 }; };
#define TEST_JOIN2(a,b) a##b
#define TEST_JOIN(a,b) TEST_JOIN2(a,b)
#define BOOST_STATIC_ASSERT(x) typedef char TEST_JOIN(test_static_assert_,__LINE__)[TestStaticAssert<(x)>::value]
// Failed assertions are counted, not fatal: the tests check that bad input
// is reported and then handled.
extern int g_iFailedAsserts;
#define FAssert(expr) do { if (!(expr)) g_iFailedAsserts++; } while(0)
#define FAssertMsg(expr,msg) FAssert(expr)
#define FErrorMsg(msg) FAssertMsg(false,msg)
// The constructors, conversion and operators of the production CvString, so
// that overloads resolve here as they do in the DLL. Note that construction
// and assignment from std::string stop at the first NUL.
class CvString : public std::string { public:
 CvString() {} CvString(int iLen) { reserve(static_cast<size_t>(iLen)); } CvString(const char* s) { operator=(s); } CvString(const std::string& s) { assign(s.c_str()); }
 operator const char*() const { return c_str(); }
 char& operator[](int i) { return std::string::operator[](static_cast<size_t>(i)); }
 char& operator[](std::string::size_type i) { return std::string::operator[](i); }
 char operator[](int i) const { return std::string::operator[](static_cast<size_t>(i)); }
 const CvString& operator=(const char* s) { if (s) assign(s); else clear(); return *this; }
 const CvString& operator=(const std::string& s) { assign(s.c_str()); return *this; }
 const char* GetCString() const { return c_str(); } int GetLength()const{return static_cast<int>(size());}
};
class scaled { int i; public:
 enum { MIN=INT_MIN/2048, MAX=INT_MAX/2048 };
 scaled():i(0){} scaled(int n):i(n*2048){} scaled(unsigned n):i(n*2048){}
 scaled(int n,int den):i(n*2048/den){} scaled(unsigned n,unsigned den):i(n*2048/den){}
 static scaled fromDouble(double d) { scaled r;r.i=static_cast<int>(std::floor(d*2048+0.5));return r; }
 double getDouble()const{return i/2048.0;}
};
// (The extra enumerators give the stub enums the full range of int.)
enum PlayerTypes { NO_PLAYER=-1, TEST_PLAYER_MIN=INT_MIN, TEST_PLAYER_MAX=INT_MAX };
enum LeaderHeadTypes { NO_LEADER=-1, TEST_LEADER_MIN=INT_MIN, TEST_LEADER_MAX=INT_MAX };
// XANA: 12-16-2026 What CvGame::registerInDatabase needs (Claude); used by tests/test_sqlite_savegame.py
enum CivilizationTypes { NO_CIVILIZATION=-1, TEST_CIVILIZATION_MIN=INT_MIN, TEST_CIVILIZATION_MAX=INT_MAX };
// XANA: 12-20-2026 (Claude) What CvGame::recordWar needs; the enumerators as in CvEnums.h
enum WarPlanTypes { NO_WARPLAN=-1, WARPLAN_ATTACKED_RECENT, WARPLAN_ATTACKED, WARPLAN_PREPARING_LIMITED, WARPLAN_PREPARING_TOTAL,
 WARPLAN_LIMITED, WARPLAN_TOTAL, WARPLAN_DOGPILE, NUM_WARPLAN_TYPES };
#define MIN_INT INT_MIN
typedef unsigned int uint;
// XANA: 12-21-2026 (Claude) What CvGame::recordSettings and nameParticipants ask. The types of the settings, as CvEnums.h names
// them; an info also has a name (the leader's description, the civilization's short description), which is wide text.
enum HandicapTypes { NO_HANDICAP=-1, TEST_HANDICAP_MIN=INT_MIN, TEST_HANDICAP_MAX=INT_MAX };
enum WorldSizeTypes { NO_WORLDSIZE=-1, TEST_WORLDSIZE_MIN=INT_MIN, TEST_WORLDSIZE_MAX=INT_MAX };
enum ClimateTypes { NO_CLIMATE=-1, TEST_CLIMATE_MIN=INT_MIN, TEST_CLIMATE_MAX=INT_MAX };
enum SeaLevelTypes { NO_SEALEVEL=-1, TEST_SEALEVEL_MIN=INT_MIN, TEST_SEALEVEL_MAX=INT_MAX };
enum EraTypes { NO_ERA=-1, TEST_ERA_MIN=INT_MIN, TEST_ERA_MAX=INT_MAX };
enum GameSpeedTypes { NO_GAMESPEED=-1, TEST_GAMESPEED_MIN=INT_MIN, TEST_GAMESPEED_MAX=INT_MAX };
enum CalendarTypes { NO_CALENDAR=-1, TEST_CALENDAR_MIN=INT_MIN, TEST_CALENDAR_MAX=INT_MAX };
enum VictoryTypes { NO_VICTORY=-1, TEST_VICTORY_MIN=INT_MIN, TEST_VICTORY_MAX=INT_MAX };
enum GameOptionTypes { NO_GAMEOPTION=-1, GAMEOPTION_RISE_FALL, TEST_GAMEOPTION_1, TEST_GAMEOPTION_2, TEST_GAMEOPTION_3, TEST_GAMEOPTION_4, NUM_GAMEOPTION_TYPES };
enum GameStateTypes { GAMESTATE_ON, GAMESTATE_OVER, GAMESTATE_EXTENDED }; // (as in CvEnums.h)
struct TestInfo { const char* m_szType; const wchar_t* m_szName; TestInfo():m_szType(NULL),m_szName(NULL) {} const char* getType()const{return m_szType;}
 const wchar_t* getDescription(unsigned=0)const{return m_szName;} };
// A civilization also has a short description, and that is what the game's record takes; its description is another
// text. (A leader has no short description, in the DLL as here.)
struct TestCivInfo : TestInfo { const wchar_t* m_szShortName; TestCivInfo():m_szShortName(NULL) {} const wchar_t* getShortDescription(unsigned=0)const{return m_szShortName;} };
// An XML define, as FVariableSystem.h has it: of one type, found by name or not at all. (In the DLL the number and
// the text share their bytes. Here each has its own, so that a test can tell which one was read.)
enum eVariableType { FVARTYPE_INT, FVARTYPE_STRING };
struct FVariable { eVariableType m_eType; int m_iValue; char* m_szValue; };
struct TestDefines { std::map<std::string,FVariable> m_variables;
 FVariable const* GetVariable(char const* szVariable)const { std::map<std::string,FVariable>::const_iterator it=m_variables.find(szVariable); return it==m_variables.end()?NULL:&it->second; } };
// Whether UWAI is in charge of the AI's wars (the DLL has a macro of this name)
struct TestUWAI { bool m_bEnabled; TestUWAI():m_bEnabled(true) {} bool isEnabled(bool bInBackground=false)const { return m_bEnabled&&!bInBackground; } };
inline TestUWAI& getUWAI() { static TestUWAI kUWAI; return kUWAI; }
struct TestMap { WorldSizeTypes m_eWorldSize; ClimateTypes m_eClimate; SeaLevelTypes m_eSeaLevel; int m_iWidth,m_iHeight;
 TestMap():m_eWorldSize(static_cast<WorldSizeTypes>(1)),m_eClimate(static_cast<ClimateTypes>(0)),m_eSeaLevel(static_cast<SeaLevelTypes>(1)),m_iWidth(84),m_iHeight(52) {}
 WorldSizeTypes getWorldSize()const{return m_eWorldSize;} ClimateTypes getClimate()const{return m_eClimate;} SeaLevelTypes getSeaLevel()const{return m_eSeaLevel;}
 int getGridWidth()const{return m_iWidth;} int getGridHeight()const{return m_iHeight;} };
// XANA: 12-21-2026 (Claude)
struct FILETIME { unsigned long dwLowDateTime; unsigned long dwHighDateTime; };
void GetSystemTimeAsFileTime(FILETIME* pTime);
// XANA: 12-16-2026 What CvGame::registerInDatabase needs (Claude)
enum GameMessageTypes { GAMEMESSAGE_PING, GAMEMESSAGE_SQL_COMMAND, GAMEMESSAGE_LOOP_HISTORY, GAMEMESSAGE_LOOP_RECEIPT };
enum { MAX_PLAYERS=19 };
// XANA: 12-16-2026 Per-game database in the savegame (Claude)
typedef unsigned char byte;
// One thread in these tests, unless a test says otherwise
extern unsigned long g_ulTestThread;
inline unsigned long GetCurrentThreadId() { return g_ulTestThread; }
// XANA: 12-18-2026 (Claude) What CvDatabaseManager::logEvent hands to the debugger
inline std::vector<std::string>& debugOutput() { static std::vector<std::string> kLines; return kLines; }
inline void OutputDebugStringA(const char* szText) { debugOutput().push_back(szText); }
// XANA: 12-16-2026 Per-game database in the savegame (Claude)
// The few stream functions that the draft uses, over a byte string. A read
// past the end is counted and leaves the destination as it was, so that the
// tests see what the production code makes of a message that is too short.
class FDataStreamBase { std::string m_s; size_t m_pos; public:
 int m_iOverruns;
 FDataStreamBase():m_pos(0),m_iOverruns(0) {}
 explicit FDataStreamBase(const std::string& s):m_s(s),m_pos(0),m_iOverruns(0) {}
 const std::string& bytes()const{return m_s;} size_t left()const{return m_s.size()-m_pos;} size_t position()const{return m_pos;}
 void Write(int v) { m_s.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
 void Write(int n,const char* p) { m_s.append(p,static_cast<size_t>(n)); }
 void Read(int n,char* p) { for(int i=0;i<n;i++) { if(m_pos<m_s.size()) p[i]=m_s[m_pos++]; else m_iOverruns++; } }
 void Read(int* v) { Read(static_cast<int>(sizeof(int)),reinterpret_cast<char*>(v)); }
 // XANA: 12-16-2026 Per-game database in the savegame (Claude)
 void Write(unsigned int v) { m_s.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
 void Write(int n,const byte* p) { m_s.append(reinterpret_cast<const char*>(p),static_cast<size_t>(n)); }
 void Read(int n,byte* p) { Read(n,reinterpret_cast<char*>(p)); }
 void Read(unsigned int* v) { Read(static_cast<int>(sizeof(int)),reinterpret_cast<char*>(v)); }
 // XANA: 12-16-2026 Per-game database in the savegame (Claude)
};
class CvDatabaseManager; extern CvDatabaseManager g_database;
#define DB g_database
#define SAFE_DELETE(x) do { delete (x); (x)=NULL; } while(0)
#define PROFILE_FUNC() ((void)0)
#include "CvDatabaseSchema.h"
class CvGame; class CvMessageData;
struct TestMod { CvString getFullPath()const{return ".";} const char* getName()const{return "Test Mod";} };
// XANA: 12-16-2026 The game type that CvDatabaseManager asks for (Claude)
enum GameType { GAME_NONE=-1, GAME_SP_NEW, GAME_SP_SCENARIO, GAME_SP_LOAD, GAME_MP_NEW, GAME_MP_SCENARIO, GAME_MP_LOAD,
 GAME_HOTSEAT_NEW, GAME_HOTSEAT_SCENARIO, GAME_HOTSEAT_LOAD, GAME_PBEM_NEW, GAME_PBEM_SCENARIO, GAME_PBEM_LOAD, GAME_REPLAY, NUM_GAMETYPES };
struct TestInitCore { GameType m_eType; TestInitCore():m_eType(GAME_SP_NEW),m_bPitboss(false) {} GameType getType()const{return m_eType;}
 // XANA: 01-02-2027 (Claude) The network types, and the mode of a Pitboss game, which is no type of its own
 bool m_bPitboss; bool getPitboss()const{return m_bPitboss;} bool getMultiplayer()const{return m_eType==GAME_MP_NEW||m_eType==GAME_MP_LOAD||m_eType==GAME_MP_SCENARIO;}
 // XANA: 12-21-2026 (Claude) For CvGame::recordSettings: the name is handed out by value, as CvInitCore does; a scenario is known by the game type
 std::wstring m_szMapScriptName; std::wstring getMapScriptName()const{return m_szMapScriptName;}
 bool getScenario()const{return m_eType==GAME_SP_SCENARIO||m_eType==GAME_MP_SCENARIO||m_eType==GAME_HOTSEAT_SCENARIO||m_eType==GAME_PBEM_SCENARIO;} };
// XANA: 12-18-2026 (Claude) What CvGame::showDatabaseStatus needs: the screen's messages
class CvWString : public std::wstring { public: CvWString() {} CvWString(const std::string& s):std::wstring(s.begin(),s.end()) {}
 CvWString(const std::wstring& s):std::wstring(s) {} }; // XANA: 12-21-2026 (Claude) (this line)
enum InterfaceMessageTypes { MESSAGE_TYPE_INFO, MESSAGE_TYPE_DISPLAY_ONLY, MESSAGE_TYPE_MAJOR_EVENT, MESSAGE_TYPE_MINOR_EVENT, MESSAGE_TYPE_CHAT };
enum ColorTypes { NO_COLOR=-1, TEST_COLOR_OTHER, TEST_COLOR_WARNING, TEST_COLOR_HIGHLIGHT };
struct TestMessage { PlayerTypes m_ePlayer; bool m_bForce; int m_iLength; std::string m_szText; InterfaceMessageTypes m_eType; ColorTypes m_eColor; };
struct TestUI { std::vector<TestMessage> m_messages;
 void addMessage(PlayerTypes ePlayer,bool bForce,int iLength,CvWString szString,const char* pszSound=NULL,
  InterfaceMessageTypes eType=MESSAGE_TYPE_INFO,const char* pszIcon=NULL,ColorTypes eFlashColor=NO_COLOR)
 { TestMessage m;m.m_ePlayer=ePlayer;m.m_bForce=bForce;m.m_iLength=iLength;m.m_eType=eType;m.m_eColor=eFlashColor;
   for(size_t i=0;i<szString.size();i++) m.m_szText+=static_cast<char>(szString[i]);
   m_messages.push_back(m);(void)pszSound;(void)pszIcon; } };
// XANA: 12-18-2026 (Claude)
struct TestGlobals { TestMod getModName()const{return TestMod();} CvGame& getGame()const;
 TestInitCore& getInitCore()const { static TestInitCore kInitCore; return kInitCore; }
 // XANA: 12-18-2026 (Claude)
 ColorTypes getColorType(const char* szType)const { return std::strcmp(szType,"WARNING_TEXT")==0?TEST_COLOR_WARNING:std::strcmp(szType,"HIGHLIGHT_TEXT")==0?TEST_COLOR_HIGHLIGHT:TEST_COLOR_OTHER; }
 static bool& testGraphics() { static bool bInitialized=true; return bInitialized; }
 bool IsGraphicsInitialized()const { return testGraphics(); }
 TestInfo getInfo(LeaderHeadTypes eLeader)const; TestCivInfo getInfo(CivilizationTypes eCiv)const;
 // XANA: 12-21-2026 (Claude) The infos of the settings and their numbers (defined by the test that uses them), the map, the XML defines
 TestInfo getInfo(HandicapTypes e)const; TestInfo getInfo(WorldSizeTypes e)const; TestInfo getInfo(ClimateTypes e)const; TestInfo getInfo(SeaLevelTypes e)const;
 TestInfo getInfo(EraTypes e)const; TestInfo getInfo(GameSpeedTypes e)const; TestInfo getInfo(CalendarTypes e)const; TestInfo getInfo(VictoryTypes e)const;
 TestInfo getInfo(GameOptionTypes e)const; int getNumLeaderHeadInfos()const; int getNumCivilizationInfos()const; int getNumVictoryInfos()const;
 TestMap& getMap()const { static TestMap kMap; return kMap; } TestDefines* getDefinesVarSystem()const { static TestDefines kDefines; return &kDefines; } }; extern TestGlobals GC;
struct FakeDLL { void sendMessageData(CvMessageData* pData);
 // XANA: 12-16-2026 The lines that CvDatabaseManager writes to sqlite.log (Claude)
 std::vector<std::string> m_log;
 void logMsg(const char* file,const char* line,bool=false,bool=true) { m_log.push_back(std::string(file)+": "+line); }
 TestUI m_ui; TestUI& UI() { return m_ui; } }; // XANA: 12-18-2026 (Claude)
extern FakeDLL* gDLL;
#include "CvSQLStructs.h" // part of the production precompiled header
#endif
'''
GAME_H=r'''
#ifndef TEST_GAME_H
#define TEST_GAME_H
#include "CvSeedData.h"
class CvSQLCommand;
// XANA: 12-16-2026 (Claude) Players, and the iterator over those alive, for the
// two CvGame functions that tests/test_sqlite_savegame.py takes from CvGame.cpp.
// XANA: 12-21-2026 (Claude) The numbers of the teams, with the limits as in CvEnums.h: a player has a team (below).
enum TeamTypes { NO_TEAM=-1, BARBARIAN_TEAM=18, MAX_CIV_TEAMS=BARBARIAN_TEAM, MAX_TEAMS, TEST_TEAM_MIN=INT_MIN, TEST_TEAM_MAX=INT_MAX };
class CvPlayer { public: PlayerTypes m_eID; LeaderHeadTypes m_eLeader; CivilizationTypes m_eCiv; bool m_bAlive,m_bHuman,m_bHumanDisabled,m_bMajor;
 LeaderHeadTypes m_ePersonality; // XANA: 12-21-2026 (Claude) whose personality its AI has: its own leader's, unless a test says otherwise
 bool m_bEverAlive; // XANA: 12-21-2026 (Claude) alive now or earlier: a dead player's object stays until its slot is used again
 int m_iCities; // XANA: 12-21-2026 (Claude) how many cities it has: one while it is alive, unless a test says otherwise
 int m_iTeam; // XANA: 12-21-2026 (Claude) its team: the one with the number of its slot, unless a test says otherwise
 CvPlayer(int id,int leader,int civ,bool alive,bool human,bool disabled,bool major=true):m_eID(static_cast<PlayerTypes>(id)),m_eLeader(static_cast<LeaderHeadTypes>(leader)),
  m_eCiv(static_cast<CivilizationTypes>(civ)),m_bAlive(alive),m_bHuman(human),m_bHumanDisabled(disabled),m_bMajor(major),m_ePersonality(static_cast<LeaderHeadTypes>(leader)),m_bEverAlive(alive),
  m_iCities(alive?1:0),m_iTeam(id) {}
 int getNumCities()const{return m_iCities;} TeamTypes getTeam()const{return static_cast<TeamTypes>(m_iTeam);}
 PlayerTypes getID()const{return m_eID;} LeaderHeadTypes getLeaderType()const{return m_eLeader;} CivilizationTypes getCivilizationType()const{return m_eCiv;}
 bool isHuman()const{return m_bHuman;} bool isHumanDisabled()const{return m_bHumanDisabled;} LeaderHeadTypes getPersonalityType()const{return m_ePersonality;}
 bool isAlive()const{return m_bAlive;} };
extern std::vector<CvPlayer> g_testPlayers;
// XANA: 12-18-2026 (Claude) For CvGame::showDatabaseStatus
inline CvPlayer& GET_PLAYER(PlayerTypes ePlayer) { for(size_t i=0;i<g_testPlayers.size();i++) if(g_testPlayers[i].m_eID==ePlayer) return g_testPlayers[i]; std::abort(); }
// MAJOR_CIV: alive, not the barbarians, not a minor civ (AgentPredicates.h)
// XANA: 12-21-2026 (Claude) EVER_ALIVE: alive now or earlier, minor civs included. In the DLL, PlayerIter<EVER_ALIVE>
// also hands out the barbarians' player, always and last (AgentIterator.h). A test's game that has barbarians puts
// their player last (slot 6 of the savegame test's games): alive, not a major civ and nobody's participant, and the
// game's loops ask for the participant before anything else.
// And in the DLL that iterator hands out a player twice, the second time directly after the first, once a
// newcomer has taken a slot that had a holder: CvAgents::colonyCreated adds the player to the sequence of those
// ever alive, which still has the former holder's entry (the same object), until the sequences are built anew
// (when a savegame is loaded). testListedTwice names such a slot; NO_PLAYER for none. PlayerIter<MAJOR_CIV> does
// not: CvAgents::playerDefeated has taken the former holder out of the sequence of the living.
enum TestAgentStatus { MAJOR_CIV, EVER_ALIVE };
inline PlayerTypes& testListedTwice() { static PlayerTypes eSlot=NO_PLAYER; return eSlot; }
template<TestAgentStatus eStatus> class PlayerIter { size_t m_i; bool m_bAgain;
 bool listed()const { CvPlayer const& k=g_testPlayers[m_i]; return eStatus==EVER_ALIVE ? (k.m_bEverAlive||k.m_bAlive) : (k.m_bAlive&&k.m_bMajor); }
 void skip() { while(m_i<g_testPlayers.size()&&!listed()) m_i++; } public:
 PlayerIter():m_i(0),m_bAgain(false) { skip(); } bool hasNext()const{return m_i<g_testPlayers.size();} CvPlayer& operator*()const{return g_testPlayers[m_i];}
 PlayerIter& operator++() { if(eStatus==EVER_ALIVE&&!m_bAgain&&g_testPlayers[m_i].m_eID==testListedTwice()) { m_bAgain=true;return *this; } m_bAgain=false;m_i++;skip();return *this; }
 CvPlayer* operator->()const{return &g_testPlayers[m_i];} }; // XANA: 12-21-2026 (Claude) (this line)
// XANA: 12-21-2026 (Claude) Teams, as far as CvGame::recordContact asks them (CvTeam.h): alive, a major civ, the slot of the
// leader, the turn of each contact (-1: not met), and at war or not. (The limits: see TeamTypes above.)
class CvTeam { public: bool m_bAlive,m_bMajor; PlayerTypes m_eLeader; int m_aiHasMetTurn[MAX_TEAMS]; bool m_abAtWar[MAX_TEAMS];
 CvTeam():m_bAlive(false),m_bMajor(true),m_eLeader(NO_PLAYER) { for(int i=0;i<MAX_TEAMS;i++) { m_aiHasMetTurn[i]=-1;m_abAtWar[i]=false; } }
 bool isAlive()const{return m_bAlive;} bool isMajorCiv()const{return m_bMajor;} PlayerTypes getLeaderID()const{return m_eLeader;}
 int getHasMetTurn(TeamTypes eOther)const{return m_aiHasMetTurn[eOther];} bool isAtWar(TeamTypes eOther)const{return m_abAtWar[eOther];} };
extern CvTeam g_testTeams[MAX_TEAMS];
inline CvTeam& GET_TEAM(TeamTypes eTeam) { if(eTeam<0||eTeam>=MAX_TEAMS) std::abort(); return g_testTeams[eTeam]; }
class CvGame { public: PlayerTypes m_eActive; int m_iTurn; CvGame():m_eActive(static_cast<PlayerTypes>(0)),m_iTurn(1),m_iStartTurn(0),m_uiMapSeed(11),m_uiSyncSeed(22),
  // XANA: 12-21-2026 (Claude) The settings of the game that the tests play
  m_eGameState(GAMESTATE_ON),m_eHandicap(static_cast<HandicapTypes>(1)),m_eAIHandicap(static_cast<HandicapTypes>(2)),m_eStartEra(static_cast<EraTypes>(0)),m_eGameSpeed(static_cast<GameSpeedTypes>(1)),
  m_eCalendar(static_cast<CalendarTypes>(0)),m_iStartYear(-4000),m_iMaxTurns(500),m_bScenario(false),m_uiOptions(0),m_uiVictories(0),
  m_bFinalInitialized(true),m_bMultiPlayer(false),m_bInBetweenTurns(false),m_bRiseFall(false) {}
 PlayerTypes getActivePlayer()const{return m_eActive;} int getGameTurn()const{return m_iTurn;}
 // XANA: 12-16-2026 (Claude) Declared as in CvGame.h; the bodies come from CvGame.cpp
 int m_iStartTurn; uint m_uiMapSeed,m_uiSyncSeed;
 int getStartTurn()const{return m_iStartTurn;} std::pair<uint,uint> getInitialRandSeed()const{return std::make_pair(m_uiMapSeed,m_uiSyncSeed);}
 void registerInDatabase(); void recordParticipant(CvPlayer const& kPlayer);
 // XANA: 01-02-2027 (Claude) The record of a network game: declared as in CvGame.h (tests/test_sqlite_multiplayer.py runs the two that Execute calls)
 void recordSetup(); void queryHostLabels(CvString& szSeries, CvString& szSeason) const;
 CvString readArchiveSeed(Seed::Stage& kStage, std::string& szStageState, int iBusyMilliseconds) const;
 void registerFromNetwork(PlayerTypes eSender, CvSQLCommand const& kCommand); void labelFromNetwork(PlayerTypes eSender, CvSQLCommand const& kCommand);
 bool isNetworkMultiPlayer()const{return GC.getInitCore().getMultiplayer();}
 void recordCivChange(CvPlayer const& kPlayer); // XANA: 12-23-2026 A changed civilization gets its own participant (Claude)
 // XANA: 12-21-2026 (Claude) Settings, names, personality and control: declared as in CvGame.h, and what they ask the game
 void recordSettings(); void nameParticipants();
 void recordPersonality(CvPlayer const& kPlayer, bool bFirst = false); void recordControl(CvPlayer const& kPlayer, bool bFirst = false);
 void completeDatabase(); GameStateTypes m_eGameState; GameStateTypes getGameState()const{return m_eGameState;} // (for a loaded savegame)
 HandicapTypes m_eHandicap,m_eAIHandicap; EraTypes m_eStartEra; GameSpeedTypes m_eGameSpeed; CalendarTypes m_eCalendar; int m_iStartYear,m_iMaxTurns; bool m_bScenario;
 unsigned m_uiOptions,m_uiVictories; // one bit per option that is on (but see m_bRiseFall) and per victory that is valid
 HandicapTypes getHandicapType()const{return m_eHandicap;} HandicapTypes getAIHandicap()const{return m_eAIHandicap;} EraTypes getStartEra()const{return m_eStartEra;}
 GameSpeedTypes getGameSpeedType()const{return m_eGameSpeed;} CalendarTypes getCalendar()const{return m_eCalendar;} int getStartYear()const{return m_iStartYear;}
 int getMaxTurns()const{return m_iMaxTurns;} bool isScenario()const{return m_bScenario;}
 bool isVictoryValid(VictoryTypes e)const{return e>=0&&e<32&&((m_uiVictories>>e)&1u)!=0;}
 // XANA: 12-20-2026 (Claude) The history of the game: declared as in CvGame.h
 bool isRecordingHistory() const; void giveUpHistory(const char* szEvent);
 void recordWar(PlayerTypes eDeclarer, PlayerTypes eTarget, int iDeclarerTeam, int iTargetTeam, bool bPrimaryDoW, bool bQueued, bool bRandomEvent,
   PlayerTypes eSponsor, WarPlanTypes eWarPlan, int iDeclarerUtility, int iTargetUtility,
   PlayerTypes eAgainst = NO_PLAYER, int iDeclarerBaseUtility = MIN_INT, int iTargetBaseUtility = MIN_INT,
   int iDeclarerPersonality = -1, int iAgainstPersonality = -1); // XANA: 12-21-2026 (Claude) the evaluation record: these two lines, and
 int personalityOnRecord(PlayerTypes ePlayer) const;
 void recordWarEnd(int iTeamA, int iTeamB, bool bCapitulation); void recordWarEndOfTeam(int iGoneTeam, int iOtherTeam, bool bMerged);
 void recordCapitulation(int iVassalTeam, int iMasterTeam); void endWar(int iTeamA, int iTeamB, const char* szEndKey, int iLoserTeam);
 void recordEnding(bool bStateOver, const char* szVictoryKey, PlayerTypes eWinner, int iHumansAlive, bool bTurnLimit, bool bRetired, bool bRiseFall, int iSessions);
 // XANA: 12-21-2026 (Claude) First contacts: declared as in CvGame.h
 void recordContact(TeamTypes eTeam, TeamTypes eOtherTeam, bool bFromState = false); void recordContacts();
 // The separate agreement driver supplies the real hooks. Keep the older
 // fixtures' command counts and partial team stand-ins independent of them.
 void beginAgreementHistory(bool) {}
 void refreshAgreementIdentities(TeamTypes) {}
 // XANA: 12-21-2026 (Claude) Eliminations: declared as in CvGame.h; and the scores that the game has stored, by slot (0 unless a test says otherwise)
 void recordLastCityLoss(PlayerTypes eOldOwner, PlayerTypes eNewOwner, bool bConquest); void recordElimination(CvPlayer const& kPlayer, bool bConfirmed = true);
 std::map<int,int> m_scores; int getPlayerScore(PlayerTypes ePlayer)const { std::map<int,int>::const_iterator it=m_scores.find(ePlayer); return it==m_scores.end()?0:it->second; }
 // XANA: 12-21-2026 (Claude) The ending: declared as in CvGame.h
 bool isAwaitingEnding() const; PlayerTypes autoPlayHost() const; void recordFinalStandings(PlayerTypes eAutoPlayHost);
 // XANA: 12-21-2026 (Claude) The archive file: declared as in CvGame.h
 void archiveRecord(const char* szEvent, bool bSecondChance); void archiveIfEnded();
	Seed::Stage m_kLoopHistory;
	std::string m_szLoopHistoryState;
	void clearLoopHistory();
	void readLoopHistory(FDataStreamBase* pStream, uint uiFlag);
	void writeLoopHistory(FDataStreamBase* pStream) const;
	Seed::Stage const& getLoopHistory() const;
	std::string const& getLoopHistoryState() const;
 CvString seedFromArchive(); // XANA: 12-23-2026 The seed of a new game (Claude)
 void exportDebugCopy(); // XANA: 12-23-2026 The debug copy of the game's database (Claude)
 // XANA: 01-01-2027 (Claude) The setup trace: declared as in CvGame.h (tests/test_sqlite_savegame.py runs it)
 void traceSetup(const char* szCall, int iData1 = 0, int iData2 = 0, int iData3 = 0, int iData4 = 0) const;
 // XANA: 12-18-2026 (Claude) CvGame::showDatabaseStatus, and what it asks the game
 void showDatabaseStatus();
 bool m_bFinalInitialized,m_bMultiPlayer,m_bInBetweenTurns,m_bRiseFall;
 bool isFinalInitialized()const{return m_bFinalInitialized;} bool isGameMultiPlayer()const{return m_bMultiPlayer;}
 bool isInBetweenTurns()const{return m_bInBetweenTurns;}
 bool isOption(GameOptionTypes e)const{return e==GAMEOPTION_RISE_FALL?m_bRiseFall:(e>=0&&e<NUM_GAMEOPTION_TYPES&&((m_uiOptions>>e)&1u)!=0);} }; // XANA: 12-21-2026 (Claude) per option
#endif
'''
CONTROL_H=r'''
#ifndef TEST_MESSAGE_CONTROL_H
#define TEST_MESSAGE_CONTROL_H
class CvSQLCommand;
class CvMessageControl { public: static CvMessageControl& getInstance(); bool sendSQLCommand(CvSQLCommand const& kCommand); };
#endif
'''
DATA_H=r'''
#ifndef TEST_MESSAGE_DATA_H
#define TEST_MESSAGE_DATA_H
#include "CvSQLCommand.h"
class CvMessageData { public:
 virtual ~CvMessageData() {}
 virtual void Debug(char* szAddendum) = 0;
 virtual void Execute() = 0;
 virtual void PutInBuffer(FDataStreamBase* pStream) = 0;
 virtual void SetFromBuffer(FDataStreamBase* pStream) = 0;
 GameMessageTypes getType() const { return m_eType; }
 static CvMessageData* createMessage(GameMessageTypes eType);
protected: CvMessageData(GameMessageTypes eType):m_eType(eType) {}
private: GameMessageTypes m_eType; };
@CLASS@
#endif
'''
TEST=r'''
#include "CvGameCoreDLL.h"
#define private public
#include "CvDatabaseManager.h"
#include "SQLiteConnection.h"
#include "SQLiteStatement.h"
#include "CvSQLCommand.h"
#undef private
#include "CvDatabaseFwd.h"
#include "CvMessageData.h"
#include "CvMessageControl.h"
#include "CvGame.h"
#include <cassert>
#include <iostream>
#include <set>
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:"); unsigned long g_ulTestThread=1;
// XANA: 12-23-2026 (Claude) The archive's write asks the clock (CvDatabaseManager.cpp); nothing here archives a game
void GetSystemTimeAsFileTime(FILETIME* pTime) { pTime->dwLowDateTime=0; pTime->dwHighDateTime=0; }
int g_iFailedAsserts=0; CvGame g_game; CvGame& TestGlobals::getGame()const{return g_game;}
CvMessageControl& CvMessageControl::getInstance() { static CvMessageControl c; return c; }
// XANA: 01-02-2027 (Claude) The two commands that the host of a network game sends are CvGame's to run (CvGameNetwork.cpp, which
// tests/test_sqlite_multiplayer.py compiles): here it is noted who has sent what.
std::vector<std::string> g_handed;
static void handed(const char* szWhat,PlayerTypes eSender,CvSQLCommand const& k)
{ std::ostringstream o;o<<szWhat<<" "<<eSender<<":";for(int i=0;i<k.getNumValues();i++) o<<" "<<k.getTextValue(i)<<"/"<<k.getIntValue(i);g_handed.push_back(o.str()); }
void CvGame::registerFromNetwork(PlayerTypes eSender,CvSQLCommand const& kCommand) { handed("register",eSender,kCommand); }
void CvGame::labelFromNetwork(PlayerTypes eSender,CvSQLCommand const& kCommand) { handed("label",eSender,kCommand); }
CvMessageData* CvMessageData::createMessage(GameMessageTypes eType) { return eType==GAMEMESSAGE_SQL_COMMAND ? new CvNetSQLCommand() : NULL; }

// --- Stand-in for the EXE --------------------------------------------------
typedef std::pair<GameMessageTypes,std::string> Packet;
std::vector<Packet> g_wire; // every message that was sent, in order
bool g_bDeliver=true;
// What every machine does with a received message.
static void deliver(const Packet& packet)
{
 CvMessageData* pMessage=CvMessageData::createMessage(packet.first);assert(pMessage!=NULL);
 FDataStreamBase in(packet.second);pMessage->SetFromBuffer(&in);
 char szDebug[256];pMessage->Debug(szDebug);assert(std::strlen(szDebug)<100);
 pMessage->Execute();delete pMessage;
}
// What the sender's machine does: bytes out, then the message comes back to
// the sender like to everyone else. The original object is never executed.
void FakeDLL::sendMessageData(CvMessageData* pData)
{
 FDataStreamBase out;pData->PutInBuffer(&out);Packet packet(pData->getType(),out.bytes());delete pData;
 g_wire.push_back(packet);if(g_bDeliver) deliver(packet);
}
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
// ----------------------------------------------------------------------------

static int rows(const char* table) { std::string sql("SELECT count(*) FROM ");sql+=table;SQLiteStatement s(table,sql.c_str());assert(s.exec());return s.getInt(0); }
static std::string wire(const CvSQLCommand& c) { FDataStreamBase s;c.write(&s);return s.bytes(); }
static void put(std::string& s,int v) { s.append(reinterpret_cast<const char*>(&v),sizeof(v)); }
static Packet packet(int player,const std::string& command) { std::string s;put(s,player);return Packet(GAMEMESSAGE_SQL_COMMAND,s+command); }
static void freshDatabase() { assert(DB.reset());assert(DB.isValid());assert(DB.getNumCommandsExecuted()==0); }
static const LeaderHeadTypes eLeader47=static_cast<LeaderHeadTypes>(47);
static const LeaderHeadTypes eLeader3=static_cast<LeaderHeadTypes>(3);

int main() {
 freshDatabase();
 unsigned int const uiEmptyDigest=DB.getCommandDigest();

 // 1. Every row of the command table agrees with its own SQL.
 std::set<std::string> keys;
 for (int i=0;i<NUM_SQLCOMMAND_TYPES;i++) {
  const SQLCommandInfo* info=CvSQLCommand::getInfo(static_cast<SQLCommandTypes>(i));
  assert(info!=NULL&&info->szKey!=NULL&&info->szSQL!=NULL&&*info->szKey&&*info->szSQL);
  assert(keys.insert(info->szKey).second); // cache keys are unique
  assert(info->iNumParams>=0&&info->iNumParams<=MAX_SQLCOMMAND_PARAMS);
  sqlite3_stmt* stmt=NULL;const char* tail=NULL;
  assert(sqlite3_prepare_v2(DB.m_sqlite->m_database,info->szSQL,-1,&stmt,&tail)==SQLITE_OK);
  assert(tail!=NULL&&*tail=='\0'); // exactly one statement
  assert(sqlite3_bind_parameter_count(stmt)==info->iNumParams);
  std::set<int> used;
  for (int j=0;j<info->iNumParams;j++) {
   assert(info->aParams[j].eType==SQLPARAM_INT||info->aParams[j].eType==SQLPARAM_TEXT);
   int idx=sqlite3_bind_parameter_index(stmt,info->aParams[j].szName);
   assert(idx>0&&used.insert(idx).second);
  }
  assert(sqlite3_stmt_readonly(stmt)==0); // commands are writes
  sqlite3_finalize(stmt);
 }
 assert(CvSQLCommand::getInfo(NO_SQLCOMMAND)==NULL&&CvSQLCommand::getInfo(NUM_SQLCOMMAND_TYPES)==NULL);

 // 2. The player at this machine adds a note. The only write is the one in
 //    CvNetSQLCommand::Execute, after the message has made the round trip.
 g_game.m_eActive=static_cast<PlayerTypes>(2);g_game.m_iTurn=131;
 g_bDeliver=false;
 assert(SQLLeaderNoteData().send(eLeader47,"Broke the peace of turn 90"));
 assert(g_wire.size()==1&&rows("LeaderNotes")==0&&DB.getNumCommandsExecuted()==0); // sent, not yet written
 g_bDeliver=true;deliver(g_wire[0]);
 assert(rows("LeaderNotes")==1&&DB.getNumCommandsExecuted()==1);
 assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(2),eLeader47)=="Broke the peace of turn 90");
 assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(1),eLeader47).empty());
 { SQLiteStatement s("check","SELECT iTurn FROM LeaderNotes WHERE iPlayerID=2 AND iLeaderID=47");assert(s.exec()&&s.getInt(0)==131); }
 // No SQL text and no cache key on the wire: 4 ints, type tags, one text.
 assert(g_wire[0].second.find("INSERT")==std::string::npos&&g_wire[0].second.find("LeaderNote")==std::string::npos);
 assert(g_wire[0].second.size()==4+4+4+3*8+8+26);

 // 3. A second note for the same leader replaces the first; another player's
 //    note is a separate row; clearing removes one row.
 g_game.m_iTurn=140;assert(SQLLeaderNoteData().send(eLeader47,"Made amends"));
 assert(rows("LeaderNotes")==1&&SQLLeaderNoteData().query(static_cast<PlayerTypes>(2),eLeader47)=="Made amends");
 g_game.m_eActive=static_cast<PlayerTypes>(0);assert(SQLLeaderNoteData().send(eLeader47,""));
 assert(SQLLeaderNoteData().send(eLeader3,"Trades fairly"));assert(rows("LeaderNotes")==3);
 assert(SQLLeaderNoteData().sendClear(eLeader47));assert(rows("LeaderNotes")==2);
 assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(0),eLeader47).empty());
 assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(2),eLeader47)=="Made amends");
 // One cached statement per opcode, and the next command takes that very one.
 assert(DB.m_statementPool["LeaderNoteSet"].size()==1&&DB.m_statementPool["LeaderNoteClear"].size()==1);
 { sqlite3_stmt* const pCached=DB.m_statementPool["LeaderNoteSet"][0];
   assert(SQLLeaderNoteData().send(eLeader3,"Trades fairly"));
   assert(DB.m_statementPool["LeaderNoteSet"].size()==1&&DB.m_statementPool["LeaderNoteSet"][0]==pCached); }

 // 4. A write of the simulation: executed directly, nothing is sent.
 size_t const sent=g_wire.size();
 assert(SQLWarHistoryData().record(eLeader47,eLeader3));assert(SQLWarHistoryData().record(eLeader47,eLeader3));
 assert(g_wire.size()==sent&&rows("WarHistory")==2);
 assert(SQLWarHistoryData().count(eLeader47,eLeader3)==2&&SQLWarHistoryData().count(eLeader3,eLeader47)==0);
 // ... and it cannot be sent, nor forced on others by a hand-made message.
 CvSQLCommand war(SQLCOMMAND_WAR_DECLARED);war.addInt(5).addInt(1).addInt(2);
 assert(war.isValid()&&!war.isNetworkCommand());
 int asserts=g_iFailedAsserts;assert(!CvMessageControl::getInstance().sendSQLCommand(war));
 assert(g_wire.size()==sent&&g_iFailedAsserts==asserts+1);
 int const executed=DB.getNumCommandsExecuted();unsigned int const uiDigestA=DB.getCommandDigest();
 asserts=g_iFailedAsserts;deliver(packet(0,wire(war)));
 assert(g_iFailedAsserts==asserts+1&&rows("WarHistory")==2&&DB.getNumCommandsExecuted()==executed);
 assert(executed==8&&uiDigestA!=uiEmptyDigest);

 // 5. A second machine that receives the same messages in the same order,
 //    and whose simulation records the same wars, ends up identical.
 std::vector<Packet> const session(g_wire);
 freshDatabase();assert(rows("LeaderNotes")==0&&DB.getCommandDigest()==uiEmptyDigest);
 for (size_t i=0;i<session.size();i++) deliver(session[i]);
 assert(SQLWarHistoryData().record(eLeader47,eLeader3));assert(SQLWarHistoryData().record(eLeader47,eLeader3));
 assert(rows("LeaderNotes")==2&&rows("WarHistory")==2);
 assert(DB.getNumCommandsExecuted()==executed&&DB.getCommandDigest()==uiDigestA);
 assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(2),eLeader47)=="Made amends");
 // A different order, or a write on one machine only, shows in the digest.
 freshDatabase();
 for (size_t i=session.size();i>0;i--) deliver(session[i-1]);
 assert(SQLWarHistoryData().record(eLeader47,eLeader3));assert(SQLWarHistoryData().record(eLeader47,eLeader3));
 assert(DB.getNumCommandsExecuted()==executed&&DB.getCommandDigest()!=uiDigestA);
 freshDatabase();
 for (size_t i=0;i<session.size();i++) deliver(session[i]);
 assert(SQLWarHistoryData().record(eLeader47,eLeader3));
 assert(DB.getCommandDigest()!=uiDigestA);

 // 6. Input from another machine is checked before it is used.
 freshDatabase();
 CvSQLCommand note(SQLCOMMAND_LEADER_NOTE_SET);note.addInt(1).addInt(47).addInt(9).addText("ok");
 assert(note.isValid()&&note.isNetworkCommand());
 { CvSQLCommand copy;FDataStreamBase in(wire(note));copy.read(&in);
   assert(in.left()==0&&in.m_iOverruns==0&&copy.isValid()&&copy.getType()==note.getType()&&copy.hash(7u)==note.hash(7u)); }
 // XANA: 01-02-2027 The database in network games (Claude)
 // The two commands of the host are handed to CvGame with the sender that the message names, and are not run here. (What
 // CvGame makes of them: tests/test_sqlite_multiplayer.py.) Only a whole command from a slot of the game gets that far.
 { int const before=DB.getNumCommandsExecuted();int const failed=g_iFailedAsserts;
   CvSQLCommand reg(SQLCOMMAND_GAME_REGISTER);reg.addText("0123456789abcdef").addText("rules").addInt(7);assert(reg.isNetworkCommand());
   CvSQLCommand label(SQLCOMMAND_SETTINGS_SET_LABELS);label.addText("Cup").addText("").addInt(1);assert(label.isNetworkCommand());
   deliver(packet(3,wire(reg)));deliver(packet(0,wire(label)));assert(CvMessageControl::getInstance().sendSQLCommand(reg));
   assert(g_handed.size()==3&&g_handed[0]=="register 3: 0123456789abcdef/0 rules/0 /7"&&g_handed[1]=="label 0: Cup/0 /0 /1"&&g_handed[2]=="register 0: 0123456789abcdef/0 rules/0 /7");
   deliver(packet(-1,wire(reg)));deliver(packet(MAX_PLAYERS,wire(label)));assert(g_handed.size()==3&&g_iFailedAsserts==failed);
   deliver(packet(0,wire(CvSQLCommand(SQLCOMMAND_GAME_REGISTER))));assert(g_handed.size()==3&&g_iFailedAsserts==failed+1);
   assert(DB.getNumCommandsExecuted()==before&&rows("Game")==0);
   // A value is read by its place and its type; anything else is 0 and no text
   assert(reg.getTextValue(0)=="0123456789abcdef"&&reg.getIntValue(2)==7&&reg.getTextValue(2).empty()&&reg.getIntValue(0)==0);
   assert(reg.getTextValue(-1).empty()&&reg.getTextValue(3).empty()&&reg.getIntValue(-1)==0&&reg.getIntValue(3)==0&&CvSQLCommand().getIntValue(0)==0); }
 // XANA: 01-02-2027 The database in network games (Claude)
 std::vector<std::string> bad;
 { CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(1).addInt(47).addInt(9);bad.push_back(wire(c)); }            // a value is missing
 { CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(1).addInt(47).addInt(9).addInt(5);bad.push_back(wire(c)); }  // int where text belongs
 { CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_CLEAR);c.addInt(1).addInt(47).addInt(9);bad.push_back(wire(c)); }          // one value too many
 { CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(1).addInt(47).addInt(9).addText(std::string(128,'x'));bad.push_back(wire(c)); } // text too long
 { std::string s;put(s,NUM_SQLCOMMAND_TYPES);put(s,0);bad.push_back(s); }                                             // unknown opcode
 { std::string s;put(s,-7);put(s,0);bad.push_back(s); }
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_CLEAR);put(s,-1);bad.push_back(s); }                                    // negative count
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_CLEAR);put(s,INT_MAX);bad.push_back(s); }                               // huge count
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_CLEAR);put(s,2);put(s,9);put(s,1);bad.push_back(s); }                   // unknown value type
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,4);put(s,0);put(s,1);put(s,0);put(s,47);put(s,0);put(s,9);put(s,1);put(s,INT_MAX);bad.push_back(s); } // huge text length
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,4);put(s,0);put(s,1);put(s,0);put(s,47);put(s,0);put(s,9);put(s,1);put(s,-1);bad.push_back(s); }
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,4);put(s,0);put(s,1);put(s,0);put(s,47);put(s,0);put(s,9);put(s,1);put(s,3);s.append("a\0b",3);bad.push_back(s); } // NUL inside a text
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,4);put(s,0);put(s,1);put(s,0);put(s,47);put(s,0);put(s,9);put(s,1);put(s,4);s.append("caf\xE9",4);bad.push_back(s); } // Latin-1: a byte above 127 that is not UTF-8
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 // Ill-formed UTF-8: an overlong form, a surrogate, above U+10FFFF, cut short, a continuation byte alone
 { const char* illFormed[]={"\xC0\x80","\xED\xA0\x80","\xF4\x90\x80\x80","\xE2\x82","\x80"};
   for (int k=0;k<5;k++) { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,4);put(s,0);put(s,1);put(s,0);put(s,47);put(s,0);put(s,9);put(s,1);put(s,static_cast<int>(std::strlen(illFormed[k])));s+=illFormed[k];bad.push_back(s); } }
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 std::string truncated;put(truncated,SQLCOMMAND_LEADER_NOTE_SET);put(truncated,4);put(truncated,0);put(truncated,1);put(truncated,0);put(truncated,47);put(truncated,0);put(truncated,9);put(truncated,1);put(truncated,5);truncated.append("ab",2);
 bad.push_back(truncated);                                                                                             // text shorter than announced
 { std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,MAX_SQLCOMMAND_PARAMS);for(int k=0;k<MAX_SQLCOMMAND_PARAMS;k++) { put(s,1);put(s,127);s.append(127,'x'); } bad.push_back(s); } // 8 * 127 bytes of text
 bad.push_back(std::string());                                                                                         // empty message body
 size_t const maxCommand=static_cast<size_t>(4+4+MAX_SQLCOMMAND_PARAMS*8+MAX_SQLCOMMAND_TOTAL_TEXT);
 for (size_t i=0;i<bad.size();i++) {
  CvSQLCommand c;FDataStreamBase in(bad[i]);c.read(&in);
  assert(!c.isValid()&&!c.isNetworkCommand());
  assert(in.position()<=maxCommand); // never reads more than the largest command (the 8 * 127 case is 1088 bytes long)
  asserts=g_iFailedAsserts;deliver(packet(1,bad[i]));assert(g_iFailedAsserts==asserts+1);
  asserts=g_iFailedAsserts;assert(!c.execute()&&g_iFailedAsserts==asserts+1);
  asserts=g_iFailedAsserts;assert(!CvMessageControl::getInstance().sendSQLCommand(c)&&g_iFailedAsserts==asserts+1);
 }
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 // Well-formed UTF-8 from another machine is taken as it is:
 // the same bytes in the row, and the digest of a machine that ran the command itself.
 { const char* szNote="\xE6\x96\x87\xE6\x98\x8E \xF0\x9F\x8E\xB2 caf\xC3\xA9";
   CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(1).addInt(47).addInt(9).addText(szNote);assert(c.isValid()&&c.isNetworkCommand());
   CvSQLCommand copy;FDataStreamBase in(wire(c));copy.read(&in);assert(in.left()==0&&copy.isValid()&&copy.hash(7u)==c.hash(7u)&&wire(copy)==wire(c));
   freshDatabase();deliver(packet(1,wire(c)));unsigned int const uiDelivered=DB.getCommandDigest();
   assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(1),eLeader47)==szNote);
   freshDatabase();assert(c.execute()&&DB.getCommandDigest()==uiDelivered);freshDatabase(); }
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 // The limit on all text of one command, where read() applies it: 127+127+1
 // bytes are taken in, one byte more is not. (No row of the command table
 // has three text parameters, so isValid() cannot be driven to that limit.)
 for (int extra=1;extra<=2;extra++) {
  std::string s;put(s,SQLCOMMAND_LEADER_NOTE_SET);put(s,3);
  put(s,1);put(s,127);s.append(127,'x');put(s,1);put(s,127);s.append(127,'y');put(s,1);put(s,extra);s.append(static_cast<size_t>(extra),'z');
  CvSQLCommand c;FDataStreamBase in(s);c.read(&in);
  assert(c.getNumValues()==(extra==1 ? 3 : 0)&&!c.isValid()&&in.m_iOverruns==0);
 }
 // A text that is shorter than announced becomes the same bytes on every
 // machine (NUL-filled, hence invalid), not what was on this machine's stack.
 { CvSQLCommand c;FDataStreamBase in(truncated);c.read(&in);
   assert(in.m_iOverruns==3&&c.getNumValues()==4&&c.m_values[3].szValue.size()==5&&std::memcmp(c.m_values[3].szValue.data(),"ab\0\0\0",5)==0); }
 // A sender outside the player range is turned away without a write.
 deliver(packet(-1,wire(note)));deliver(packet(MAX_PLAYERS,wire(note)));
 assert(rows("LeaderNotes")==0&&DB.getNumCommandsExecuted()==0);
 deliver(packet(MAX_PLAYERS-1,wire(note)));assert(rows("LeaderNotes")==1&&DB.getNumCommandsExecuted()==1);
 // Without an active player (e.g. before the game has one) nothing is sent.
 size_t const before=g_wire.size();g_game.m_eActive=NO_PLAYER;
 assert(!CvMessageControl::getInstance().sendSQLCommand(note)&&g_wire.size()==before);
 g_game.m_eActive=static_cast<PlayerTypes>(0);

 // 7. Text is UTF-8 and is stored as data: SQL in it is just characters, and
 //    all 127 ASCII codes (a text of the maximum length) come back unchanged.
 assert(SQLLeaderNoteData().send(eLeader3,"x'); DROP TABLE LeaderNotes; --"));
 assert(rows("LeaderNotes")==2&&SQLLeaderNoteData().query(static_cast<PlayerTypes>(0),eLeader3)=="x'); DROP TABLE LeaderNotes; --");
 { std::string ascii;for(int ch=1;ch<=127;ch++) ascii+=static_cast<char>(ch);assert(ascii.size()==static_cast<size_t>(MAX_SQLCOMMAND_TEXT_LENGTH));
   assert(SQLLeaderNoteData().send(eLeader3,CvString(ascii)));
   CvString stored=SQLLeaderNoteData().query(static_cast<PlayerTypes>(0),eLeader3);assert(stored.size()==127&&stored==ascii); }
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 // Well-formed UTF-8 goes through as the bytes that it is: sent, on the wire,
 // stored, read. Characters of two, three and four bytes; the first and the
 // last code point of each length and those next to the surrogates; a text
 // that fills the 127 bytes.
 { const char* accepted[]={"caf\xC3\xA9","Z\xC3\xBCrich \xD0\x94\xD0\xBE\xD0\xBA \xE6\x96\x87 \xF0\x9F\x8E\xB2",
     "\xC2\x80\xDF\xBF\xE0\xA0\x80\xED\x9F\xBF\xEE\x80\x80\xEF\xBF\xBF\xF0\x90\x80\x80\xF4\x8F\xBF\xBF"};
   for (int k=0;k<3;k++) { size_t const sentBefore=g_wire.size();assert(SQLLeaderNoteData().send(eLeader3,accepted[k]));
     assert(g_wire.size()==sentBefore+1&&g_wire.back().second.find(accepted[k])!=std::string::npos);
     CvString stored=SQLLeaderNoteData().query(static_cast<PlayerTypes>(0),eLeader3);assert(stored.size()==std::strlen(accepted[k])&&stored==accepted[k]); }
   std::string full;for(int k=0;k<31;k++) full+="\xF0\x9F\x8E\xB2";full+="abc";assert(full.size()==static_cast<size_t>(MAX_SQLCOMMAND_TEXT_LENGTH));
   assert(SQLLeaderNoteData().send(eLeader3,CvString(full)));assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(0),eLeader3)==full);
   // The limits of a command count bytes; length() in SQL counts characters.
   { SQLiteStatement s("utf8-length","SELECT length(szNote), length(CAST(szNote AS BLOB)) FROM LeaderNotes WHERE iPlayerID = 0 AND iLeaderID = 3");assert(s.exec()&&s.getInt(0)==34&&s.getInt(1)==127); } }
 // Anything else is refused on the sender's side: nothing is sent or written.
 { size_t const sentBefore=g_wire.size();int const executedBefore=DB.getNumCommandsExecuted();
   const char* refused[]={"caf\xE9","\xE9t\xE9",                 // Latin-1, as the game's narrow strings have it
     "\x80","a\xBF","\xC3\xC3\xA9","\xC3\xA9\xA9",                // a continuation byte without a lead byte, and the reverse
     "\xC3","\xE2\x82","\xF0\x9F\x8E","\xE2\x82" "A",             // cut short
     "\xC0\x80","\xC1\xBF","\xE0\x9F\xBF","\xF0\x8F\xBF\xBF",     // overlong forms
     "\xED\xA0\x80","\xED\xBF\xBF","\xED\xA0\xBC\xED\xBE\xB2",    // surrogates, alone and as a pair
     "\xF4\x90\x80\x80","\xF5\x80\x80\x80","\xF8\x88\x80\x80\x80","\xFE","\xFF"}; // above U+10FFFF; bytes that UTF-8 does not have
   int const iRefused=static_cast<int>(sizeof(refused)/sizeof(refused[0]));assert(iRefused==22);
   for (int k=0;k<iRefused;k++) { asserts=g_iFailedAsserts;assert(!SQLLeaderNoteData().send(eLeader3,refused[k]));assert(g_iFailedAsserts==asserts+1); }
   asserts=g_iFailedAsserts;assert(!SQLLeaderNoteData().send(eLeader3,CvString(std::string(128,'x'))));assert(g_iFailedAsserts==asserts+1);
   // 32 characters of four bytes each: 128 bytes are one too many
   { std::string tooLong;for(int k=0;k<32;k++) tooLong+="\xF0\x9F\x8E\xB2";asserts=g_iFailedAsserts;assert(!SQLLeaderNoteData().send(eLeader3,CvString(tooLong)));assert(g_iFailedAsserts==asserts+1); }
   assert(g_wire.size()==sentBefore&&DB.getNumCommandsExecuted()==executedBefore); }
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 // The digest depends on every value, not only on the opcode.
 { CvSQLCommand a(SQLCOMMAND_LEADER_NOTE_SET);a.addInt(1).addInt(47).addInt(9).addText("ok");
   CvSQLCommand b(SQLCOMMAND_LEADER_NOTE_SET);b.addInt(1).addInt(47).addInt(10).addText("ok");
   CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(1).addInt(47).addInt(9).addText("oK");
   unsigned int digest[4];const CvSQLCommand* commands[4]={&a,&b,&c,&a};
   for (int k=0;k<4;k++) { freshDatabase();assert(commands[k]->execute());digest[k]=DB.getCommandDigest(); }
   assert(digest[0]!=digest[1]&&digest[0]!=digest[2]&&digest[1]!=digest[2]&&digest[0]==digest[3]); }

 // 8. A machine without a usable database executes nothing, and its digest
 //    differs from that of a machine where the same command succeeded.
 freshDatabase();assert(note.execute());unsigned int const uiWritten=DB.getCommandDigest();
 assert(DB.uninit());assert(!DB.isValid()&&DB.getNumCommandsExecuted()==0);
 assert(!note.execute());assert(DB.getNumCommandsExecuted()==1&&DB.getCommandDigest()!=uiWritten);
 assert(SQLLeaderNoteData().query(static_cast<PlayerTypes>(1),eLeader47).empty());
 assert(SQLWarHistoryData().count(eLeader47,eLeader3)==0);
 // A statement that SQLite rejects (here: the table is gone) also counts as failed.
 freshDatabase();assert(DB.exec("DROP TABLE LeaderNotes;"));
 asserts=g_iFailedAsserts;assert(!note.execute());assert(DB.getNumCommandsExecuted()==1&&DB.getCommandDigest()!=uiWritten);
 assert(g_iFailedAsserts==asserts);
 // So does a statement that prepares and binds but fails when it runs. The
 // cached statement is usable again afterwards.
 freshDatabase();assert(SQLWarHistoryData().record(eLeader47,eLeader3));unsigned int const uiRecorded=DB.getCommandDigest();
 freshDatabase();assert(DB.exec("CREATE TRIGGER NoWar BEFORE INSERT ON WarHistory BEGIN SELECT RAISE(ABORT,'refused'); END;"));
 asserts=g_iFailedAsserts;assert(!SQLWarHistoryData().record(eLeader47,eLeader3));
 assert(g_iFailedAsserts==asserts&&rows("WarHistory")==0&&DB.getNumCommandsExecuted()==1&&DB.getCommandDigest()!=uiRecorded);
 assert(DB.exec("DROP TRIGGER NoWar;"));assert(SQLWarHistoryData().record(eLeader47,eLeader3));
 assert(rows("WarHistory")==1&&DB.getNumCommandsExecuted()==2&&DB.m_statementPool["WarDeclared"].size()==1);
 assert(DB.uninit());
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 // 9. The text functions of CvSQLCommand.
 // isWellFormedUTF8 looks at no byte beyond the length, and refuses a sequence that the length cuts.
 assert(CvSQLCommand::isWellFormedUTF8("",0)&&CvSQLCommand::isWellFormedUTF8("\xC3\xA9",2)&&!CvSQLCommand::isWellFormedUTF8("\xC3\xA9",1));
 assert(!CvSQLCommand::isWellFormedUTF8("\xE2\x82\xAC",2)&&!CvSQLCommand::isWellFormedUTF8("\xF0\x9F\x8E\xB2",3)&&CvSQLCommand::isWellFormedUTF8("ab\xFF",2));
 assert(!CvSQLCommand::isWellFormedUTF8("a\0b",3)&&!CvSQLCommand::isWellFormedUTF8(NULL,0)&&!CvSQLCommand::isWellFormedUTF8("a",-1));
 // utf8FromWide, given UTF-16 as on Windows: a high and a low surrogate are one character of four bytes.
 { wchar_t const wide[]={0x61,static_cast<wchar_t>(0xD83C),static_cast<wchar_t>(0xDFB2),0xE9,0x20AC,0x7FF,0x800,static_cast<wchar_t>(0xFFFF),0};
   std::string const utf8("a\xF0\x9F\x8E\xB2\xC3\xA9\xE2\x82\xAC\xDF\xBF\xE0\xA0\x80\xEF\xBF\xBF");
   assert(CvSQLCommand::utf8FromWide(wide)==utf8);
   // A limit cuts between characters: the bytes kept for a limit of 0, 1, 2, ... 18
   static const int kept[]={0,1,1,1,1,5,5,7,7,7,10,10,12,12,12,15,15,15,18};
   for (int max=-1;max<=20;max++) { CvString const part=CvSQLCommand::utf8FromWide(wide,max);
     assert(part==utf8.substr(0,static_cast<size_t>(kept[max<0?0:(max>18?18:max)])));assert(CvSQLCommand::isWellFormedUTF8(part.c_str(),part.GetLength())); }
   // A surrogate without its partner becomes a question mark.
   wchar_t const lone[]={static_cast<wchar_t>(0xD83C),0x62,static_cast<wchar_t>(0xDFB2),static_cast<wchar_t>(0xDFB2),static_cast<wchar_t>(0xD83C),
     static_cast<wchar_t>(0xD83C),static_cast<wchar_t>(0xDFB2),static_cast<wchar_t>(0xD83C),0};
   assert(CvSQLCommand::utf8FromWide(lone)=="?b?" "?" "?\xF0\x9F\x8E\xB2?");
   // Where wchar_t has 32 bits (this host), a unit can be a whole code point, or a number that is none.
   if (sizeof(wchar_t)>2) { std::vector<wchar_t> big;big.push_back(static_cast<wchar_t>(0x1F3B2));big.push_back(static_cast<wchar_t>(0x10FFFF));
     big.push_back(static_cast<wchar_t>(0x110000));big.push_back(static_cast<wchar_t>(-23));big.push_back(0);
     assert(CvSQLCommand::utf8FromWide(&big[0])=="\xF0\x9F\x8E\xB2\xF4\x8F\xBF\xBF?" "?"); }
   assert(CvSQLCommand::utf8FromWide(NULL).empty()&&CvSQLCommand::utf8FromWide(L"").empty());
   // Without a limit: that of a command's text. The result is a text that a command takes.
   std::vector<wchar_t> many(100,static_cast<wchar_t>(0xE9));many.push_back(0);assert(CvSQLCommand::utf8FromWide(&many[0]).size()==126);
   CvSQLCommand c(SQLCOMMAND_LEADER_NOTE_SET);c.addInt(1).addInt(47).addInt(9).addText(CvSQLCommand::utf8FromWide(&many[0]));assert(c.isValid()); }
 // asciiFromNarrow: of a narrow string of the game (ANSI code page), printable ASCII stays.
 assert(CvSQLCommand::asciiFromNarrow("AdvCiv 1.14")=="AdvCiv 1.14"&&CvSQLCommand::asciiFromNarrow("V\xF6lker\t\x7F")=="V?lker?" "?");
 assert(CvSQLCommand::asciiFromNarrow("abcdef",3)=="abc"&&CvSQLCommand::asciiFromNarrow(NULL).empty()&&CvSQLCommand::asciiFromNarrow("a",0).empty());
 // It keeps 32 and 126 and replaces 31 and 128
 assert(CvSQLCommand::asciiFromNarrow(" ~\x1F\x80")==" ~?" "?");
 // At most two texts per command: the limit on all text of a command can then never be reached
 { int texts=0;for (int i=0;i<NUM_SQLCOMMAND_TYPES;i++) { const SQLCommandInfo* info=CvSQLCommand::getInfo(static_cast<SQLCommandTypes>(i));int n=0;
     for (int j=0;j<info->iNumParams;j++) if(info->aParams[j].eType==SQLPARAM_TEXT) n++;
     assert(2*MAX_SQLCOMMAND_TEXT_LENGTH<=MAX_SQLCOMMAND_TOTAL_TEXT&&n<=2);texts+=n; } assert(texts>0); }
 // XANA: 12-21-2026 UTF-8 text in commands (Claude)
 std::cout<<"SQL command net message tests passed; runtime "<<sqlite3_libversion()<<"\n";
 return 0;
}
'''
def cut(text, start, end=None):
 """The production text from the line containing start up to (and including) end."""
 i=text.index(start)
 return text[i:] if end is None else text[i:text.index(end,i)+len(end)]
with tempfile.TemporaryDirectory(prefix='advciv-sqlnet-') as td:
 d=pathlib.Path(td)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand','CvSQLStructs']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvDatabaseQuery.h','CvSeedData.h']: shutil.copy(DLL/n,d)   # XANA: 12-21-2026 (Claude) CvArchiveDatabaseSchema.h
 (d/'sqlite').mkdir();shutil.copy(DLL/'sqlite/sqlite3.h',d/'sqlite')
 # As in test_sqlite_wrappers.py: only the Windows path discovery is replaced.
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text();s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool) { szFailure = (testDatabasePath.empty() ? "test: no path" : ""); return testDatabasePath; }\n''';manager.write_text(s)
 # XANA: 12-16-2026 (Claude) The schema is compiled in. SQL_EXAMPLE_COMMANDS adds the
 # example commands and their two tables, which must be those of the fixture.
 fixture=re.sub(r'--[^\n]*','',(ROOT/'tests/fixtures/sqlite/net_command_example.sql').read_text())
 compiled=''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',(DLL/'CvGameDatabaseSchema.h').read_text().split('#ifdef SQL_EXAMPLE_COMMANDS',1)[1].split('#endif',1)[0]))
 squeeze=lambda t: re.sub(r'\s+','',t)
 assert squeeze(fixture.split('PRAGMA user_version')[0])==squeeze(compiled),'the example tables in CvGameDatabaseSchema.h differ from the fixture'
 # The message class and the sender, exactly as they are in the DLL sources.
 data_h=(DLL/'CvMessageData.h').read_text();data_cpp=(DLL/'CvMessageData.cpp').read_text();control_cpp=(DLL/'CvMessageControl.cpp').read_text()
 assert 'case GAMEMESSAGE_SQL_COMMAND:\n\t\treturn new CvNetSQLCommand();' in data_cpp
 assert re.search(r'GAMEMESSAGE_MOD_NET_MESSAGE,\n(\tGAMEMESSAGE_\w+,[^\n]*\n)*\tGAMEMESSAGE_SQL_COMMAND,[^\n]*\n(\tGAMEMESSAGE_LOOP_\w+,[^\n]*\n)*ENUM_END\(GameMessage, GAMEMESSAGE\)',(DLL/'CvEnums.h').read_text())   # (behind the EXE's own)
 (d/'CvMessageData.h').write_text(DATA_H.replace('@CLASS@',cut(data_h,'class CvNetSQLCommand : public CvMessageData','\n};')))
 (d/'net_message.cpp').write_text('#include "CvGameCoreDLL.h"\n#include "CvMessageData.h"\n#include "CvMessageControl.h"\n#include "CvGame.h"\n'
  'namespace { PlayerTypes getActivePlayer() { return GC.getGame().getActivePlayer(); } bool isActive() { return getActivePlayer()!=NO_PLAYER; } }\n'
  +cut(data_cpp,'CvNetSQLCommand::CvNetSQLCommand(PlayerTypes ePlayer) :','// XANA: 12-14-2026 SQL command net message (Claude)\n')+cut(control_cpp,'bool CvMessageControl::sendSQLCommand(CvSQLCommand const& kCommand)','// XANA: 12-14-2026 SQL command net message (Claude)\n'))
 (d/'CvGameCoreDLL.h').write_text(STUB);(d/'CvGame.h').write_text(GAME_H);(d/'CvMessageControl.h').write_text(CONTROL_H);(d/'test.cpp').write_text(TEST)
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
 cmd=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-DSQL_EXAMPLE_COMMANDS','-I',str(d)]+[str(d/(n+'.cpp')) for n in names]+[str(d/'net_message.cpp'),str(d/'test.cpp'),lib,'-ldl','-lpthread','-o',str(d/'test')]
 # XANA: 12-16-2026 (Claude) Any report of UBSan ends the run
 if os.environ.get('SQLITE_TEST_SANITIZE'):cmd[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
 subprocess.run(cmd,check=True);subprocess.run([str(d/'test')],check=True,cwd=d)
