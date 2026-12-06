#include <cassert>
#include <iostream>

typedef int PlayerTypes;
typedef int TeamTypes;
typedef int BonusTypes;
enum { NO_PLAYER = -1, MAX_PLAYERS = 4, HUMAN, MEMBER_OF, GlobeLayer_DIRTY_BIT };
bool const original = @ORIGINAL@;

int iRoll, iRollCalls, iExpectedRange;
int SyncRandNum(int bound)
{
	++iRollCalls;
	assert(bound == iExpectedRange && iRoll >= 0 && iRoll < bound);
	return iRoll;
}
#define FAssert(x) assert(x)
#define FErrorMsg(x) assert(!(x))

struct Cache
{
	int iCalls;
	PlayerTypes eOld;
	Cache() : iCalls(0), eOld(NO_PLAYER) {}
	Cache& getCache() { return *this; }
	void onTeamLeaderChanged(PlayerTypes id) { ++iCalls; eOld = id; }
};

struct CvPlayer
{
	PlayerTypes id;
	TeamTypes team;
	bool alive, human;
	int bonusHelpCalls;
	Cache cache;
	CvPlayer() : id(NO_PLAYER), team(0), alive(false), human(false), bonusHelpCalls(0) {}
	PlayerTypes getID() const { return id; }
	TeamTypes getTeam() const { return team; }
	bool isAlive() const { return alive; }
	bool isHuman() const { return human; }
	Cache& uwai() { return cache; }
	void setBonusHelpDirty() { ++bonusHelpCalls; }
} players[MAX_PLAYERS];

CvPlayer& GET_PLAYER(PlayerTypes id)
{
	assert(id >= 0 && id < MAX_PLAYERS);
	return players[id];
}

struct Globals
{
	Globals& getInitCore() { return *this; }
	bool getHuman(PlayerTypes id) const { return GET_PLAYER(id).isHuman(); }
} GC;

bool bUWAI;
struct UWAI
{
	bool isEnabled() const { return bUWAI; }
};
UWAI getUWAI() { return UWAI(); }

template<int Status, int Relation>
struct PlayerIter
{
	static int count(TeamTypes team)
	{
		int r = 0;
		for (int i = 0; i < MAX_PLAYERS; ++i)
			if (players[i].team == team && players[i].alive && players[i].human)
				++r;
		return r;
	}
};

struct MemberIter
{
	TeamTypes team;
	int pos, next;
	explicit MemberIter(TeamTypes team_) : team(team_), pos(0), next(-1) { advance(); }
	void advance()
	{
		++next;
		while (next < MAX_PLAYERS && (players[next].team != team || !players[next].alive))
			++next;
	}
	bool hasNext() const { return next < MAX_PLAYERS; }
	CvPlayer const* operator->() const { return &GET_PLAYER(next); }
	int nextIndex() const { return pos; }
	void operator++() { ++pos; advance(); }
};

struct CvTeam
{
	PlayerTypes m_eLeader;
	int borders[2], war[2];
	explicit CvTeam(PlayerTypes leader = NO_PLAYER) : m_eLeader(leader)
	{
		borders[0] = borders[1] = war[0] = war[1] = 0;
	}
	TeamTypes getID() const { return 0; }
	PlayerTypes getLeaderID() const { return m_eLeader; }
	bool isHuman() const { return m_eLeader != NO_PLAYER && GET_PLAYER(m_eLeader).isHuman(); }
	int getAliveCount() const
	{
		int n = 0;
		for (MemberIter it(getID()); it.hasNext(); ++it)
			++n;
		return n;
	}
	int getNumMembers() const { return 4; }
	int AI_getOpenBordersCounter(TeamTypes id) const { return borders[id]; }
	void AI_setOpenBordersCounter(TeamTypes id, int v) { borders[id] = v; }
	int AI_getSharedWarSuccess(TeamTypes id) const { return war[id]; }
	void AI_setSharedWarSuccess(TeamTypes id, int v) { war[id] = v; }
	CvTeam& AI() { return *this; }
	void addOpenBorders(CvTeam& kOther, TeamTypes eTeam, int iOriginalTeamSize, int iSecondTeamSize)
	{
		(void)kOther; (void)eTeam; (void)iOriginalTeamSize; (void)iSecondTeamSize;
		@OPEN_BORDERS@
	}
	void shareWar(CvTeam const& kShareTeam, TeamTypes eLoopTeam)
	{
		(void)kShareTeam; (void)eLoopTeam;
		@SHARED_WAR@
	}
	void updateLeaderID();
	PlayerTypes getRandomMemberAlive(bool bHuman) const;
};

@UPDATE_LEADER@

@RANDOM_MEMBER@

struct UI
{
	int dirtyCalls;
	UI() : dirtyCalls(0) {}
	void setDirty(int bit, bool bSet) { assert(bit == GlobeLayer_DIRTY_BIT && bSet); ++dirtyCalls; }
};

struct DLL
{
	UI ui;
	UI& UI_call() { return ui; }
} dll;
DLL* gDLL = &dll;
#define UI() UI_call()

struct BonusStore
{
	int n;
	explicit BonusStore(int value) : n(value) {}
	void add(BonusTypes type, int delta) { assert(type == 0); n += delta; }
};

struct CvCity
{
	BonusStore m_aiNumBonuses;
	bool active, capital, corp, verify;
	int processed, corpUpdates;
	CvCity(int count, bool isActive, bool isCapital, bool isCorp) : m_aiNumBonuses(count),
			active(isActive), capital(isCapital), corp(isCorp), verify(false), processed(0), corpUpdates(0) {}
	bool hasBonus(BonusTypes type) const { assert(type == 0); return m_aiNumBonuses.n > 0; }
	void processBonus(BonusTypes type, int delta) { assert(type == 0); processed += delta; }
	bool isCorporationBonus(BonusTypes type) const { assert(type == 0); return corp; }
	void updateCorporation(bool bVerify) { ++corpUpdates; verify = bVerify; }
	bool isActiveOwned() const { return active; }
	bool isCapital() const { return capital; }
	PlayerTypes getOwner() const { return 0; }
	void changeNumBonuses(BonusTypes eBonus, int iChange, bool bVerifyProduction);
};

@CHANGE_BONUS@

void clearPlayers()
{
	for (int i = 0; i < MAX_PLAYERS; ++i)
	{
		players[i] = CvPlayer();
		players[i].id = i;
	}
}

void checkContacts()
{
	int cases = 0, biased = 0;
	for (int row = 1; row < 81; ++row)
	{
		clearPlayers();
		int states = row, humans = 0;
		for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			int const state = states % 3;
			states /= 3;
			players[i].alive = (state != 0);
			players[i].human = (state == 2);
			if (players[i].human)
				++humans;
		}
		bUWAI = false;
		CvTeam team(0);
		team.updateLeaderID();
		assert(team.isHuman() == (humans > 0));
		for (int human = 0; human < 2; ++human)
		{
			bool const humanOnly = human && humans > 0;
			iExpectedRange = humanOnly ? humans : team.getAliveCount();
			int target = 0;
			for (int i = 0; i < MAX_PLAYERS; ++i)
			{
				if (!players[i].alive || (humanOnly && !players[i].human))
					continue;
				iRoll = target++;
				iRollCalls = 0;
				if (team.getRandomMemberAlive(human != 0) != i)
				{
					assert(original && humanOnly);
					++biased;
				}
				assert(iRollCalls == 1);
				++cases;
			}
			assert(target == iExpectedRange);
		}
	}
	assert((biased > 0) == original);
	std::cout << cases << " deterministic member-selection cases, " << biased << " incorrect recipients\n";
}

void checkLeaderCache()
{
	for (int i = 0; i < 4; ++i)
	{
		clearPlayers();
		bUWAI = !!(i & 1);
		players[1].human = true;
		players[1].alive = !!(i & 2);
		CvTeam team(0);
		team.updateLeaderID();
		assert(team.getLeaderID() == 1);
		assert(players[1].cache.iCalls == (bUWAI && (original || players[1].alive) ? 1 : 0));
		const int count = players[1].cache.iCalls;
		if (count > 0)
			assert(players[1].cache.eOld == 0);
		team.updateLeaderID();
		assert(players[1].cache.iCalls == count);
	}
}

void checkTeamCounters()
{
	CvTeam team, other, share;
	other.borders[0] = 12;
	other.borders[1] = 24;
	team.addOpenBorders(other, 1, 3, 1);
	assert(other.borders[0] == (original ? 12 : 15));
	assert(other.borders[1] == 24);
	team.war[0] = 7;
	share.war[0] = 13;
	team.war[1] = 21;
	share.war[1] = 13;
	team.shareWar(share, 0);
	team.shareWar(share, 1);
	assert(team.war[0] == (original ? 7 : 13));
	assert(team.war[1] == 21);
}

void checkResourceUI()
{
	int cases = 0;
	for (int count = 0; count < 3; ++count)
	for (int delta = -count; delta <= 2; ++delta)
	for (int flags = 0; flags < 16; ++flags)
	{
		clearPlayers();
		dll.ui.dirtyCalls = 0;
		CvCity city(count, !!(flags & 1), !!(flags & 2), !!(flags & 4));
		city.changeNumBonuses(0, delta, !!(flags & 8));
		assert(city.m_aiNumBonuses.n == count + delta);
		assert(city.processed == ((count + delta > 0) - (count > 0)));
		assert(city.corpUpdates == (delta != 0 && (flags & 4) ? 1 : 0));
		assert(city.verify == (city.corpUpdates && (flags & 8)));
		const int invalidates = !original && delta != 0 && (flags & 3) == 3 ? 1 : 0;
		assert(dll.ui.dirtyCalls == invalidates && players[0].bonusHelpCalls == invalidates);
		++cases;
	}
	std::cout << cases << " resource mutations checked for active-capital UI invalidation\n";
}

int main()
{
	checkContacts();
	checkLeaderCache();
	checkTeamCounters();
	checkResourceUI();
	if (original)
		std::cout << "Original source reproduces mixed-team bias, dead-leader cache handoff, omitted alliance counters, and stale resource UI.\n";
	else
		std::cout << "Baseline restoration matches all extracted team and resource UI checks.\n";
}
