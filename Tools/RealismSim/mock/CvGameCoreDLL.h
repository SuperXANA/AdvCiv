// Mock of the AdvCiv precompiled header: a tiny fake game world, just enough
// to compile and run the realism code outside the DLL. Not part of the mod.
#pragma once
#ifndef MOCK_PCH_H
#define MOCK_PCH_H
#include <vector>
#include <map>
#include <string>
#include <algorithm>
#include <utility>
#include <cstdlib>
#include <cstddef>
#include <cstdio>
#include <cmath>
typedef unsigned int uint;
typedef char TCHAR;
typedef wchar_t wchar;
#define MAX_CHAR 127
#define MAX_INT 0x7FFFFFFF
#define BOOST_STATIC_ASSERT(x) typedef char static_assert_mock[(x) ? 1 : -1]
extern int g_iMockAsserts;
#define FAssert(x) do { if (!(x)) { printf("FAssert failed: %s (%s:%d)\n", #x, __FILE__, __LINE__); g_iMockAsserts++; } } while(0)
#define FAssertBounds(lo, hi, x) FAssert((x) >= (lo) && (x) < (hi))
#define FErrorMsg(x) do { printf("FErrorMsg: %s (%s:%d)\n", x, __FILE__, __LINE__); g_iMockAsserts++; } while(0)
#define PROFILE_FUNC()
namespace boost { class noncopyable { protected: noncopyable() {} ~noncopyable() {}
	private: noncopyable(noncopyable const&); noncopyable& operator=(noncopyable const&); }; }

#include "CvEnumMacros.h" // the real one
enum PlayerTypes { NO_PLAYER = -1, MAX_CIV_PLAYERS = 18, BARBARIAN_PLAYER = MAX_CIV_PLAYERS, MAX_PLAYERS };
enum TeamTypes { NO_TEAM = -1, BARBARIAN_TEAM = MAX_CIV_PLAYERS, MAX_CIV_TEAMS = BARBARIAN_TEAM, MAX_TEAMS };
#include "MemoryEnum.gen.h" // extracted from the real CvEnums.h
#include "RealismEnums.gen.h" // extracted from the real CvEnums.h
enum AttitudeTypes { NO_ATTITUDE = -1, ATTITUDE_FURIOUS, ATTITUDE_ANNOYED, ATTITUDE_CAUTIOUS,
		ATTITUDE_PLEASED, ATTITUDE_FRIENDLY, NUM_ATTITUDE_TYPES };
enum LeaderHeadTypes { NO_LEADER = -1, MOCK_LEADER_A, MOCK_LEADER_B, MOCK_NUM_LEADERS };
enum CivicTypes { NO_CIVIC = -1, MOCK_CIVIC_A, MOCK_CIVIC_B };
enum ReligionTypes { NO_RELIGION = -1, MOCK_RELIGION_A, MOCK_RELIGION_B };
enum ReputationTypes { NO_REPUTATION = -1, MOCK_REPUTATION_A, MOCK_REPUTATION_B, MOCK_NUM_REPUTATIONS };
enum GameSpeedTypes { NO_GAMESPEED = -1, MOCK_GAMESPEED };
inline int mockNumMemory() { return NUM_MEMORY_TYPES; }
inline int mockNumReputation() { return MOCK_NUM_REPUTATIONS; }
#define FOR_EACH_ENUM(Name) for (Name##Types eLoop##Name = (Name##Types)0; \
		eLoop##Name < mockNum##Name(); eLoop##Name = (Name##Types)(eLoop##Name + 1))

inline int range(int iNum, int iLow, int iHigh) { return (iNum < iLow ? iLow : (iNum > iHigh ? iHigh : iNum)); }

class FDataStreamBase // In-memory buffer so that save/load round trips can be tested
{
public:
	FDataStreamBase() : m_iPos(0) {}
	void Write(int i) { m_aiData.push_back(i); }
	void Write(unsigned int u) { m_aiData.push_back((int)u); }
	void Write(bool b) { m_aiData.push_back(b ? 1 : 0); }
	void Read(int* pi) { *pi = m_aiData.at(m_iPos++); }
	void Read(unsigned int* pu) { *pu = (unsigned int)m_aiData.at(m_iPos++); }
	void Read(bool* pb) { *pb = (m_aiData.at(m_iPos++) != 0); }
	std::vector<int> m_aiData; size_t m_iPos;
};

class CvRandom
{
public:
	CvRandom() : m_ulSeed(0) {}
	void init(unsigned long ulSeed) { m_ulSeed = ulSeed; }
	unsigned short get(int iNum, TCHAR const* szMsg = NULL)
	{
		m_ulSeed = (m_ulSeed * 1103515245ul + 12345ul) & 0xFFFFFFFFul;
		return (unsigned short)(((m_ulSeed >> 16) * (unsigned long)iNum) / 65536ul);
	}
private:
	unsigned long m_ulSeed;
};

#ifdef REALISM_OFFER_TEST
// The offer fixture supplies deterministic values for the two different hashes.
extern int turnHash, pleaHash, turnCalls, pleaCalls;
#endif
// Mirrors the subset of ScaledNum<2048,int> that the realism code uses.
// Only operations that the real class also offers may be added here.
class scaled
{
	// ScaledNum<2048,int> uses signed Win32 MulDiv, rounding to nearest.
	// The inputs here are in range, so no platform overflow sentinel is needed.
	static int nearest(long long n, long long d)
	{
		if (d < 0) { n = -n; d = -d; }
		return (int)((n + (n < 0 ? -d : d) / 2) / d);
	}
public:
	scaled() : m_i(0) {}
	scaled(int i) : m_i(i * 2048) {}
	scaled(int iNum, int iDen) : m_i(nearest((long long)iNum * 2048, iDen)) {}
	static scaled epsilon() { return scaled(1, 2048); }
	static scaled fromDouble(double d) { scaled r; r.m_i = (int)(d * 2048 + (d > 0 ? 0.5 : -0.5)); return r; }
#ifdef REALISM_OFFER_TEST
	static scaled hash(int turn, PlayerTypes player)
	{
		FAssert(turn == 100 && player == 0);
		++turnCalls;
		return scaled(turnHash, 2048);
	}
	static scaled hash(std::vector<int> const& x, PlayerTypes player)
	{
		FAssert(x.size() == 2 && x[0] == 100 && x[1] > 0 && player == 0);
		++pleaCalls;
		return scaled(pleaHash, 2048);
	}
	void exponentiate(scaled r) { *this = fromDouble(std::pow(getDouble(), r.getDouble())); }
	bool operator<=(scaled r) const { return m_i <= r.m_i; }
	bool operator>=(scaled r) const { return m_i >= r.m_i; }
#else
	static scaled hash(std::vector<int> const& x, PlayerTypes ePlayer = NO_PLAYER)
	{
		// CvGameCoreUtils::intHash with no capital plot in the mock world.
		// Use unsigned arithmetic to specify 32-bit wraparound.
		uint ul = 0;
		for (size_t i = 0; i < x.size(); i++) ul = (ul + (uint)x[i]) * 31u;
		CvRandom rng; rng.init(ul); scaled r; r.m_i = rng.get(2048); return r;
	}
#endif
	int round() const { return (m_i >= 0 ? (m_i + 1024) / 2048 : -((-m_i + 1024) / 2048)); }
	int uround() const { return round(); }
	scaled abs() const { scaled r; r.m_i = (m_i < 0 ? -m_i : m_i); return r; }
	bool isNegative() const { return m_i < 0; }
	bool isPositive() const { return m_i > 0; }
	template<typename T> void increaseTo(T lo) { if (*this < lo) *this = lo; }
	template<typename T> void decreaseTo(T hi) { if (*this > hi) *this = hi; }
	template<typename L, typename H> void clamp(L lo, H hi) { increaseTo(lo); decreaseTo(hi); }
	bool operator<(scaled r) const { return m_i < r.m_i; }
	bool operator>(scaled r) const { return m_i > r.m_i; }
	bool operator<(int i) const { return m_i < i * 2048; }
	bool operator>(int i) const { return m_i > i * 2048; }
	bool operator==(int i) const { return m_i == i * 2048; }
	scaled& operator+=(scaled r) { m_i += r.m_i; return *this; }
	scaled& operator-=(scaled r) { m_i -= r.m_i; return *this; }
	scaled& operator*=(scaled r) { m_i = nearest((long long)m_i * r.m_i, 2048); return *this; }
	scaled& operator/=(scaled r) { m_i = nearest((long long)m_i * 2048, r.m_i); return *this; }
	scaled& operator+=(int i) { m_i += i * 2048; return *this; }
	scaled& operator-=(int i) { m_i -= i * 2048; return *this; }
	scaled& operator*=(int i) { m_i *= i; return *this; }
	scaled& operator/=(int i) { m_i = nearest(m_i, i); return *this; }
	scaled operator-() const { scaled r; r.m_i = -m_i; return r; }
	scaled operator+(int i) const { scaled r(*this); r += i; return r; }
	scaled operator-(int i) const { scaled r(*this); r -= i; return r; }
	scaled operator*(int i) const { scaled r(*this); r *= i; return r; }
	scaled operator/(int i) const { scaled r(*this); r /= i; return r; }
	void write(FDataStreamBase* pStream) const { pStream->Write(m_i); }
	void read(FDataStreamBase* pStream) { pStream->Read(&m_i); }
	double getDouble() const { return m_i / 2048.0; }
private:
	int m_i;
};
inline scaled operator+(scaled a, scaled b) { a += b; return a; }
inline scaled operator-(scaled a, scaled b) { a -= b; return a; }
inline scaled operator*(scaled a, scaled b) { a *= b; return a; }
inline scaled operator/(scaled a, scaled b) { a /= b; return a; }
inline scaled operator+(int i, scaled b) { return scaled(i) + b; }
inline scaled operator-(int i, scaled b) { return scaled(i) - b; }
#define fixp(dConstExpr) scaled::fromDouble(dConstExpr)
inline scaled per100(int i) { return scaled(i, 100); }

#ifdef REALISM_OFFER_TEST
#include "OfferWorld.h"
#else
// ---- The fake world: one team per player, all state in plain public arrays
#define MOCK_PLAYERS MAX_CIV_PLAYERS
struct MockWorld
{
	int iTurn;
	uint uiMapSeed;
	int iElapsedTurns;
	bool bEditor;
	bool GetWorldBuilderMode() const { return bEditor; }
	bool bFinalInitialized;
	int iKnownPlayers; // First N slots have met each other
	int aiPower[MOCK_PLAYERS];
	bool abHuman[MOCK_PLAYERS];
	int aaiAttitude[MOCK_PLAYERS][MOCK_PLAYERS]; // of [i] toward [j]
	bool aabWar[MOCK_PLAYERS][MOCK_PLAYERS];
	int aaiWarSuccess[MOCK_PLAYERS][MOCK_PLAYERS]; // of [i] against [j]
	bool aabOpenBorders[MOCK_PLAYERS][MOCK_PLAYERS];
	bool aabDefensivePact[MOCK_PLAYERS][MOCK_PLAYERS];
	bool aabShareWar[MOCK_PLAYERS][MOCK_PLAYERS];
	int aaiBonusTrade[MOCK_PLAYERS][MOCK_PLAYERS];
	int aaiRivalTradeAttitude[MOCK_PLAYERS][MOCK_PLAYERS];
	int aiNumWars[MOCK_PLAYERS];
	int aiWarSuccessRating[MOCK_PLAYERS];
	TeamTypes aeWorstEnemy[MOCK_PLAYERS];
	ReligionTypes aeReligion[MOCK_PLAYERS];
	int aiConversionTimer[MOCK_PLAYERS];
	LeaderHeadTypes aePersonality[MOCK_PLAYERS];
};
extern MockWorld g_world;

class CvLeaderHeadInfo
{
public:
	CvLeaderHeadInfo()
	: iSameReligionAttitudeChangeLimit(4),
	  iFavoriteCivicAttitudeChangeLimit(4),
	  iShareWarAttitudeChangeLimit(3),
	  iAtWarAttitudeChangeLimit(-2),
	  iAtPeaceAttitudeChangeLimit(2) {}
	int iSameReligionAttitudeChangeLimit;
	int iFavoriteCivicAttitudeChangeLimit;
	int iShareWarAttitudeChangeLimit;
	int iAtWarAttitudeChangeLimit;
	int iAtPeaceAttitudeChangeLimit;
	int aiDecayRand[NUM_MEMORY_TYPES];
	int aiAttitudePercent[NUM_MEMORY_TYPES];
	int getMemoryDecayRand(int i) const { return aiDecayRand[i]; }
	int getMemoryAttitudePercent(int i) const { return aiAttitudePercent[i]; }
	int getSameReligionAttitudeChangeLimit() const { return iSameReligionAttitudeChangeLimit; }
	int getFavoriteCivicAttitudeChangeLimit() const { return iFavoriteCivicAttitudeChangeLimit; }
	int getShareWarAttitudeChangeLimit() const { return iShareWarAttitudeChangeLimit; }
	int iWarmongerRespect, iBaseAttitude, iBasePeaceWeight;
	int getWarmongerRespect() const { return iWarmongerRespect; }
	int getBaseAttitude() const { return iBaseAttitude; }
	int getBasePeaceWeight() const { return iBasePeaceWeight; }
	int getAtWarAttitudeChangeLimit() const { return iAtWarAttitudeChangeLimit; }
	int getAtPeaceAttitudeChangeLimit() const { return iAtPeaceAttitudeChangeLimit; }
	int getOpenBordersAttitudeChangeLimit() const { return 2; }
	int getDefensivePactAttitudeChangeLimit() const { return 2; }
	int getBonusTradeAttitudeChangeLimit() const { return 2; }
};
class CvGameSpeedInfo { public: int getGoldenAgePercent() const { return 100; } };
class FVariableSystem
{
public:
	std::map<std::string, int> defines;
	bool GetValue(char const* szVariable, int& iValue) const
	{
		std::map<std::string, int>::const_iterator it = defines.find(szVariable);
		if (it == defines.end()) { iValue = 0; return false; }
		iValue = it->second; return true;
	}
};
class CvInitCore { public: uint getMapRandSeed() const { return 4711u; } };
class CvGame
{
public:
	int getGameTurn() const { return g_world.iTurn; }
	int getElapsedGameTurns() const { return g_world.iElapsedTurns; }
	void replaceMap(uint seed, bool bAutomated);
	bool isFinalInitialized() const { return g_world.bFinalInitialized; }
	GameSpeedTypes getGameSpeedType() const { return MOCK_GAMESPEED; }
	std::pair<uint,uint> getInitialRandSeed() const { return std::make_pair(g_world.uiMapSeed, 654321u); }
};
class CvGlobals
{
public:
	static CvGlobals& getInstance();
	bool getDefineBOOL(char const* name) const { return std::string(name) == "ENABLE_130L"; }
	CvGame& getGame() { return m_game; }
	CvInitCore& getInitCore() { return m_initCore; }
	CvLeaderHeadInfo& getInfo(LeaderHeadTypes e) { return m_aLeaders[e]; }
	CvGameSpeedInfo& getInfo(GameSpeedTypes) { return m_speed; }
	FVariableSystem* getDefinesVarSystem() { return &m_vars; }
	CvGame m_game; CvInitCore m_initCore; CvGameSpeedInfo m_speed; FVariableSystem m_vars;
	CvLeaderHeadInfo m_aLeaders[MOCK_NUM_LEADERS];
};
#define GC CvGlobals::getInstance()

class CvTeamAI
{
public:
	TeamTypes m_eID;
	TeamTypes getID() const { return m_eID; }
	int getPower(bool bIncludeVassals) const { return g_world.aiPower[m_eID]; }
	bool isAtWar(TeamTypes e) const { return g_world.aabWar[m_eID][e]; }
	scaled AI_getWarSuccess(TeamTypes e) const { return g_world.aaiWarSuccess[m_eID][e]; }
	bool isOpenBorders(TeamTypes e) const { return g_world.aabOpenBorders[m_eID][e]; }
	bool isDefensivePact(TeamTypes e) const { return g_world.aabDefensivePact[m_eID][e]; }
	bool AI_shareWar(TeamTypes e) const { return g_world.aabShareWar[m_eID][e]; }
	int getNumWars(bool bIgnoreMinors = true, bool bIgnoreVassals = false) const { return g_world.aiNumWars[m_eID]; }
	int AI_getWarSuccessRating() const { return g_world.aiWarSuccessRating[m_eID]; }
	TeamTypes AI_getWorstEnemy() const { return g_world.aeWorstEnemy[m_eID]; }
	bool isHasMet(TeamTypes e) const { return m_eID < g_world.iKnownPlayers && e < g_world.iKnownPlayers; }
	bool isAVassal() const { return false; }
	bool isVassal(TeamTypes) const { return false; }
};
typedef CvTeamAI CvTeam;

class CvAIVectorMemory;
struct DiplomacyProfile;
class CvPlayerAI
{
public:
	CvPlayerAI();
	~CvPlayerAI();
	PlayerTypes getID() const { return m_eID; }
	TeamTypes getTeam() const { return (TeamTypes)m_eID; }
	bool isBarbarian() const { return false; }
	bool isAVassal() const { return false; }
	int m_aaiMemoryCount[MOCK_PLAYERS][NUM_MEMORY_TYPES];
	int* m_aiAttitude; // points into the mock world's attitude matrix
	int AI_getMemoryCount(PlayerTypes, MemoryTypes) const;
	int AI_getMemoryAttitude(PlayerTypes, MemoryTypes) const;
	void AI_changeCachedAttitude(PlayerTypes, int);
	void AI_changeMemoryCount(PlayerTypes, MemoryTypes, int);
	void AI_setMemoryCount(PlayerTypes, MemoryTypes, int);
	void AI_rememberEvent(PlayerTypes, MemoryTypes);
	bool isHuman() const { return g_world.abHuman[m_eID]; }
	bool isAlive() const { return true; }
	bool isMajorCiv() const { return true; }
	LeaderHeadTypes getPersonalityType() const { return g_world.aePersonality[m_eID]; }
	ReligionTypes getStateReligion() const { return g_world.aeReligion[m_eID]; }
	CivicTypes getFavoriteCivic() const { return NO_CIVIC; }
	bool isCivic(CivicTypes) const { return false; }
	int getConversionTimer() const { return g_world.aiConversionTimer[m_eID]; }
	int getRevolutionTimer() const { return 0; }
	int AI_getAttitudeVal(PlayerTypes e, bool bForced = true) const { return g_world.aaiAttitude[m_eID][e]; }
	static AttitudeTypes AI_getAttitudeFromValue(int iVal)
	{
		return (iVal >= 10 ? ATTITUDE_FRIENDLY : (iVal >= 3 ? ATTITUDE_PLEASED :
				(iVal <= -10 ? ATTITUDE_FURIOUS : (iVal <= -3 ? ATTITUDE_ANNOYED : ATTITUDE_CAUTIOUS))));
	}
	AttitudeTypes AI_getAttitude(PlayerTypes e, bool bForced = true) const { return AI_getAttitudeFromValue(AI_getAttitudeVal(e, bForced)); }
	int AI_getBonusTradeCounter(PlayerTypes e) const { return g_world.aaiBonusTrade[m_eID][e]; }
	int AI_getPeacetimeTradeValue(PlayerTypes e) const { return 0; }
	int AI_getRivalTradeAttitude(PlayerTypes e) const { return g_world.aaiRivalTradeAttitude[m_eID][e]; }
	int AI_getReputationAttitude(PlayerTypes, ReputationTypes) const { return 0; }
	CvAIVectorMemory& memory() { return *m_pMemory; }
	CvAIVectorMemory const& memory() const { return *m_pMemory; }
// The real declarations, extracted from CvPlayerAI.h (all public here so that the simulation can call them)
#define protected public
#include "RealismDecl.gen.h"
#undef protected
public:
	PlayerTypes m_eID;
	bool m_bWasFinancialTrouble;
	CvAIVectorMemory* m_pMemory;
};
typedef CvPlayerAI CvPlayer;
CvPlayerAI& mockPlayer(PlayerTypes e);
CvTeamAI& mockTeam(TeamTypes e);
inline CvTeamAI& mockTeam(PlayerTypes e) { return mockTeam(mockPlayer(e).getTeam()); }
#define GET_PLAYER(x) mockPlayer(x)
#define GET_TEAM(x) mockTeam(x)
#define TEAMID(ePlayer) (mockPlayer(ePlayer).getTeam())

enum MockAgentStatus { MAJOR_CIV };
enum MockAgentRelation { KNOWN_TO };
template<MockAgentStatus eSTATUS, MockAgentRelation eRELATION>
class PlayerAIIter
{
public:
	PlayerAIIter(TeamTypes) : m_i(0) {}
	bool hasNext() const { return m_i < MOCK_PLAYERS; }
	PlayerAIIter& operator++() { m_i++; return *this; }
	CvPlayerAI& operator*() const { return mockPlayer((PlayerTypes)m_i); }
	CvPlayerAI* operator->() const { return &mockPlayer((PlayerTypes)m_i); }
private:
	int m_i;
};
#endif
#endif
