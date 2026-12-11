// ChatGPT draft: RememberedConflict, current Loop state.
#pragma once
#ifndef REMEMBERED_CONFLICT_GAME_H
#define REMEMBERED_CONFLICT_GAME_H

#include "RememberedConflictStore.h"

class RememberedConflictGame
{
public:
	RememberedConflictGame();
	void reset();
	void start();
	void regenerate();
	void observeTeams();
	void meet(TeamTypes eAgent, TeamTypes eTarget);
	void selectPlan(TeamTypes eAgent, TeamTypes eTarget, WarPlanTypes ePlan, int iBaseUtility);
	void changePlan(TeamTypes eAgent, TeamTypes eTarget, WarPlanTypes eNewPlan);
	void declaration(TeamTypes eAgent, TeamTypes eTarget, WarPlanTypes ePlan,
			bool bPrimary, PlayerTypes eSponsor, bool bRandomEvent, bool bFromPlan);
	int utility(LeaderHeadTypes eAgent, LeaderHeadTypes eTarget) const;
	void finish();
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;

private:
	typedef RememberedConflictStore::Pair Pair;
	typedef std::pair<TeamTypes,TeamTypes> Teams;
	struct Plan
	{
		Pair personalities;
		WarPlanTypes goal;
		int turn;
		int baseUtility;
	};
	typedef std::map<Teams,Plan> Plans;
	typedef std::map<Pair,bool> Contacts; // true if the personalities fought in this Loop
	std::string m_gameID;
	RememberedConflictStore::Snapshot m_history;
	Contacts m_contacts;
	Plans m_plans;
	std::vector<RememberedConflictStore::WarEvent> m_events;
	bool m_closed;
	bool m_published;
	bool collecting() const { return !m_gameID.empty() && !m_closed; }
};

#endif
