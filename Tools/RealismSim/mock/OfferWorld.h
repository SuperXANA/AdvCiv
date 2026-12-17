// Test doubles for the one-sided trade path. One AI, one human and a foreign master.
// The extracted code decides the route, amount, UWAI result and memory writes.
#include "CvAIVectorMemory.h"
using std::vector;
#define FAssertMsg(test, msg) FAssert(test)
#define SQR(x) ((x) * (x))
inline bool operator<=(int n, scaled r) { return scaled(n) <= r; }
inline scaled operator*(int n, scaled r) { return r * n; }
inline scaled operator/(int n, scaled r) { return scaled(n) / r; }

enum { NO_WARPLAN, WARPLAN_LIMITED, WARPLAN_TOTAL, TRADE_GOLD, TRADE_RESOURCES,
	TRADE_VASSAL, TRADE_SURRENDER, TRADE_GOLD_PER_TURN, CONTACT_GIVE_HELP,
	GAMEOPTION_RISE_FALL, MAJOR_CIV, ENEMY_OF, NO_DENIAL };
typedef int BonusTypes;
struct TradeData { int m_eItemType, m_iData; };
template<class T> struct CLinkList
{
	T m_data;
	int count;
	CLinkList(int item = -1) : count(item < 0 ? 0 : 1) { m_data.m_eItemType = item; m_data.m_iData = 0; }
	int getLength() const { return count; }
	CLinkList const* head() const { return this; }
};
typedef CLinkList<TradeData> Items;
#define FOR_EACH_TRADE_ITEM(list) for (TradeData const* pItem = (list).count ? &(list).m_data : NULL; pItem; pItem = NULL)
struct CvDeal
{
	static bool isVassalTributeDeal(Items const* list) { return list->m_data.m_eItemType == TRADE_RESOURCES; }
};
inline bool goldDeal(Items const& list) { return list.count && list.m_data.m_eItemType == TRADE_GOLD; }
inline bool endWarDeal(Items const&) { return false; }
inline bool isLiberationTrade(PlayerTypes, PlayerTypes, Items const&, Items const&) { return false; }

struct Offer
{
	TeamTypes team[3], master[3];
	int power[3], inherited, cost, grants, met, helpThreshold, tributeThreshold, contact;
	int limited, total, helpAttitude, demands, recent, demandCalls, pleaCalls, evaluations;
	bool capitulated[3], uwai, peace, cannotDeclare, sneak, land, plan, atWar;
	bool warFocus, pact, denied, inconsistent;
} o;

struct CvGame
{
	int getGameTurn() const { return 100; }
	bool isOption(int) const { return false; }
	CvGame& getRiseFall() { return *this; }
	bool isCooperationRestricted(PlayerTypes) const { return false; }
	bool isSquareDeal(Items const&, Items const&, PlayerTypes) const { return true; }
	void substituteDiploText(bool) {}
	int pessimisticDealVal(PlayerTypes, int, Items const&) const { return -1; }
};
struct CvGlobals
{
	enum { RELATIONS_THRESH_FRIENDLY = 10, RELATIONS_THRESH_PLEASED = 3,
		RELATIONS_THRESH_ANNOYED = -3, RELATIONS_THRESH_FURIOUS = -10 };
	int mode;
	CvGame game;
	CvGame& getGame() { return game; }
	CvGlobals* getDefinesVarSystem() { return this; }
	bool GetValue(const char*, int& v) const { v = mode; return true; }
	int getDefineINT(int id) const { return id; }
	CvGlobals& getInfo(int) { return *this; }
	int getNoGiveHelpAttitudeThreshold() const { return o.helpThreshold; }
	int getVassalRefuseAttitudeThreshold() const { return o.tributeThreshold; }
	int getContactRand(int type) const { FAssert(type == CONTACT_GIVE_HELP); return o.contact; }
} GC;

struct UWAIReport { UWAIReport(bool) {} };
struct WarEvalParameters { WarEvalParameters(TeamTypes, TeamTypes, UWAIReport&) {} };
struct WarEvaluator
{
	WarEvaluator(WarEvalParameters&) {}
	int evaluate(int plan, int turns = 0) const
	{
		++o.evaluations;
		return plan == WARPLAN_LIMITED ? o.limited : o.total;
	}
};
namespace UWAI
{
	struct Team
	{
		scaled utilityToTradeVal(scaled u) const { return u * 10; }
		scaled reparationsToHuman(scaled u) const;
	};
	struct Player
	{
		PlayerTypes m_eAgent;
		scaled prideRating() const { return 0; }
		scaled utilityToTradeVal(scaled u) const { return u * 10; }
		bool considerDemand(PlayerTypes, int) const;
		bool considerPlea(PlayerTypes, int) const;
	};
}
struct Controller { bool isEnabled() const { return o.uwai; } };
inline Controller getUWAI() { return Controller(); }

struct CvTeamAI
{
	TeamTypes id;
	TeamTypes getID() const { return id; }
	bool isVassal(TeamTypes t) const { return id != t && o.master[id] == t; }
	bool isAVassal() const { return o.master[id] != id; }
	bool isCapitulated() const { return o.capitulated[id]; }
	bool isHuman() const { return id == 1; }
	TeamTypes getMasterTeam() const { return o.master[id]; }
	int AI_getAttitudeVal(TeamTypes, bool, bool) const { return o.inherited; }
	int getPower(bool) const { return o.power[id]; }
	bool isHasMet(TeamTypes) const { return true; }
	int AI_getHasMetCounter(TeamTypes) const { return o.met; }
	bool AI_isLandTarget(TeamTypes) const { return o.land; }
	int AI_getWarPlan(TeamTypes) const { return o.plan ? WARPLAN_LIMITED : NO_WARPLAN; }
	int getDefensivePactCount() const { return o.pact ? 1 : 0; }
	bool isAtWar(TeamTypes) const { return o.atWar; }
	bool isForcePeace(TeamTypes) const { return o.peace; }
	bool canDeclareWar(TeamTypes t) const { return !o.peace && !o.cannotDeclare && !isAVassal() && o.master[t] != id; }
	bool AI_isSneakAttackReady(TeamTypes t = NO_TEAM) const { return t == NO_TEAM && o.sneak; }
	TeamTypes AI_getWorstEnemy() const { return NO_TEAM; }
	int AI_declareWarTrade(TeamTypes, TeamTypes, bool) const { return NO_DENIAL; }
	bool AI_acceptSurrender(TeamTypes) const { return false; }
	int AI_surrenderTrade(TeamTypes, int) const { return NO_DENIAL; }
	UWAI::Team uwai() const { return UWAI::Team(); }
} teams[3];
template<int, int> struct TeamIter
{
	TeamIter(TeamTypes) {}
	bool hasNext() const { return false; }
	void operator++() {}
	CvTeamAI* operator->() const { return NULL; }
};
inline CvTeamAI& GET_TEAM(TeamTypes t) { return teams[t]; }
inline TeamTypes TEAMID(PlayerTypes p) { return o.team[p]; }
inline CvTeamAI& GET_TEAM(PlayerTypes p) { return teams[TEAMID(p)]; }

struct CvPlayerAI
{
	PlayerTypes id;
	CvAIVectorMemory* m_pMemory;
	int m_aiAttitude[3];
	PlayerTypes getID() const { return id; }
	TeamTypes getTeam() const { return TEAMID(id); }
	TeamTypes getMasterTeam() const { return GET_TEAM(id).getMasterTeam(); }
	bool isHuman() const { return id == 1; }
	bool isBarbarian() const { return false; }
	bool isAlive() const { return true; }
	bool isMajorCiv() const { return true; }
	int getPersonalityType() const { return 0; }
	static int AI_getRealismMode();
	bool AI_isRealismRelevant(PlayerTypes) const;
	DiplomacyProfile const* AI_profile(PlayerTypes) const;
#include "OfferRapport.gen.h"
	void AI_updateAttitudeShift(PlayerTypes, DiplomacyProfile&) const;
	int AI_getTrustValue(PlayerTypes) const;
	int AI_getAttitudeShift(PlayerTypes) const;
	int AI_getAttitudeVal(PlayerTypes, bool = true) const;
	static AttitudeTypes AI_getAttitudeFromValue(int);
	AttitudeTypes AI_getAttitude(PlayerTypes p, bool forced = true) const
	{ return AI_getAttitudeFromValue(AI_getAttitudeVal(p, forced)); }
	AttitudeTypes AI_getEffectiveAttitude(PlayerTypes, bool = true) const;
	scaled AI_prDenyHelp() const;
	bool AI_considerOffer(PlayerTypes, Items const&, Items const&, int, int, bool);
	bool beforeFix(PlayerTypes, Items const&, Items const&, int, int, bool);
	bool vanilla(PlayerTypes, Items const&, Items const&, int, int, bool);
	int getTradeDenial(PlayerTypes, TradeData const&) const { return o.denied ? -1 : NO_DENIAL; }
	bool AI_checkMaxGold(Items const&, PlayerTypes) const { return true; }
	bool AI_checkCivicReligionConsistency(Items const&) const { return !o.inconsistent; }
	int AI_dealVal(PlayerTypes, Items const& list, bool, int, bool, bool, bool) const
	{ return list.count ? o.cost : 0; }
	bool AI_isFocusWar() const { return o.warFocus; }
	int AI_bonusVal(int, int) const { return id == 1 ? 2 : 1; }
	int AI_getPeacetimeGrantValue(PlayerTypes) const { return o.grants; }
	int AI_getMemoryAttitude(PlayerTypes, MemoryTypes m) const { FAssert(m == MEMORY_GIVE_HELP); return o.helpAttitude; }
	int AI_getMemoryCount(PlayerTypes, MemoryTypes m) const { return m == MEMORY_MADE_DEMAND ? o.demands : o.recent; }
	void AI_rememberEvent(PlayerTypes, MemoryTypes m) { FAssert(m == MEMORY_MADE_DEMAND); o.demands += 2; }
	void AI_changeMemoryCount(PlayerTypes, MemoryTypes m, int n) { FAssert(m == MEMORY_MADE_DEMAND_RECENT); o.recent += n; }
	UWAI::Player uwai() const { UWAI::Player p = { id }; return p; }
} players[3];
typedef CvPlayerAI CvPlayer;
inline CvPlayerAI& GET_PLAYER(PlayerTypes p) { return players[p]; }
