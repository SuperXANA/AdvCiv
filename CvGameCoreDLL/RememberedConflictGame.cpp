#include "CvGameCoreDLL.h"
#include "RememberedConflictGame.h"
#include "CoreAI.h"

// ChatGPT draft: Only confirmed decisions of the representative team leaders
// provide scores. A declaration in the opposite direction is not a negative score.
namespace
{
	typedef RememberedConflictStore::Pair Pair;

	bool singlePlayer()
	{
		CvGame const& kGame = GC.getGame();
		return !kGame.isNetworkMultiPlayer() && !kGame.isPbem() &&
				!kGame.isHotSeat() && !kGame.isPitboss();
	}

	bool personalities(TeamTypes eAgent, TeamTypes eTarget, Pair& out)
	{
		if (eAgent == eTarget || !GET_TEAM(eAgent).isMajorCiv() ||
			!GET_TEAM(eTarget).isMajorCiv())
			return false;
		PlayerTypes const eFirst = GET_TEAM(eAgent).getLeaderID();
		PlayerTypes const eSecond = GET_TEAM(eTarget).getLeaderID();
		if (eFirst == NO_PLAYER || eSecond == NO_PLAYER)
			return false;
		LeaderHeadTypes const eA = GET_PLAYER(eFirst).getPersonalityType();
		LeaderHeadTypes const eB = GET_PLAYER(eSecond).getPersonalityType();
		if (eA == NO_LEADER || eB == NO_LEADER)
			return false;
		out = Pair(GC.getInfo(eA).getType(), GC.getInfo(eB).getType());
		return true;
	}

	WarPlanTypes goal(WarPlanTypes ePlan)
	{
		if (ePlan == WARPLAN_PREPARING_TOTAL)
			return WARPLAN_TOTAL;
		if (ePlan == WARPLAN_PREPARING_LIMITED)
			return WARPLAN_LIMITED;
		return ePlan;
	}

	void writePair(FDataStreamBase* pStream, Pair const& kPair)
	{
		pStream->WriteString(kPair.first);
		pStream->WriteString(kPair.second);
	}

	void readPair(FDataStreamBase* pStream, Pair& kPair)
	{
		pStream->ReadString(kPair.first);
		pStream->ReadString(kPair.second);
	}
}

RememberedConflictGame::RememberedConflictGame() : m_closed(false), m_published(false) {}

void RememberedConflictGame::reset()
{
	m_gameID.clear();
	m_history.clear();
	m_contacts.clear();
	m_plans.clear();
	m_events.clear();
	m_closed = m_published = false;
}

void RememberedConflictGame::start()
{
	reset();
	// Separate local SQLite archives cannot supply deterministic multiplayer AI.
	if (!singlePlayer())
		return;
	RememberedConflictStore::newGameID(m_gameID);
	if (!m_gameID.empty())
		RememberedConflictStore::loadSnapshot(m_gameID,
				GC.getDefineINT("UWAI_WEIGHT_REMEMBERED_CONFLICT"), m_history);
}

void RememberedConflictGame::regenerate()
{
	if (!collecting())
		return;
	m_contacts.clear();
	m_plans.clear();
	m_events.clear();
}

int RememberedConflictGame::utility(LeaderHeadTypes eAgent, LeaderHeadTypes eTarget) const
{
	if (m_history.empty() || eAgent == NO_LEADER || eTarget == NO_LEADER)
		return 0;
	Pair const kPair(GC.getInfo(eAgent).getType(), GC.getInfo(eTarget).getType());
	RememberedConflictStore::Snapshot::const_iterator it = m_history.find(kPair);
	return (it == m_history.end() ? 0 : it->second);
}

void RememberedConflictGame::meet(TeamTypes eAgent, TeamTypes eTarget)
{
	Pair kPair;
	if (!collecting() || !personalities(eAgent, eTarget, kPair))
		return;
	bool const bWar = GET_TEAM(eAgent).isAtWar(eTarget);
	// Once a war is observed, peace later in this same game cannot erase it.
	bool& bFirst = m_contacts[kPair];
	bFirst = bFirst || bWar;
	bool& bSecond = m_contacts[Pair(kPair.second, kPair.first)];
	bSecond = bSecond || bWar;
}

void RememberedConflictGame::observeTeams()
{
	if (!collecting())
		return;
	// Covers scenarios, permanent alliances and colony leaders inheriting contact.
	for (TeamIter<MAJOR_CIV> itA; itA.hasNext(); ++itA)
	{
		for (TeamIter<MAJOR_CIV> itB; itB.hasNext(); ++itB)
		{
			if (itA->getID() < itB->getID() && itA->isHasMet(itB->getID()))
				meet(itA->getID(), itB->getID());
		}
	}
}

void RememberedConflictGame::selectPlan(TeamTypes eAgent, TeamTypes eTarget,
		WarPlanTypes ePlan, int iBaseUtility)
{
	Pair kPair;
	if (!collecting() || GET_TEAM(eAgent).isHuman() || iBaseUtility == INT_MIN ||
		(goal(ePlan) != WARPLAN_TOTAL && goal(ePlan) != WARPLAN_LIMITED) ||
		!personalities(eAgent, eTarget, kPair))
		return;
	Plan& kPlan = m_plans[Teams(eAgent, eTarget)];
	kPlan.personalities = kPair;
	kPlan.goal = goal(ePlan);
	kPlan.turn = GC.getGame().getGameTurn();
	kPlan.baseUtility = iBaseUtility;
}

void RememberedConflictGame::changePlan(TeamTypes eAgent, TeamTypes eTarget,
		WarPlanTypes eNewPlan)
{
	if (m_plans.empty())
		return;
	Plans::iterator it = m_plans.find(Teams(eAgent, eTarget));
	if (it != m_plans.end() && it->second.goal != goal(eNewPlan))
		m_plans.erase(it);
}

void RememberedConflictGame::declaration(TeamTypes eAgent, TeamTypes eTarget,
		WarPlanTypes ePlan, bool bPrimary, PlayerTypes eSponsor, bool bRandomEvent, bool bFromPlan)
{
	Pair kPair;
	if (!collecting() || !personalities(eAgent, eTarget, kPair))
		return;
	m_contacts[kPair] = true;
	m_contacts[Pair(kPair.second, kPair.first)] = true;
	RememberedConflictStore::WarEvent kEvent;
	kEvent.personalities = kPair;
	kEvent.primary = bPrimary;
	kEvent.sponsored = (eSponsor != NO_PLAYER);
	kEvent.randomEvent = bRandomEvent;
	kEvent.declarationTurn = GC.getGame().getGameTurn();
	kEvent.warPlan = (ePlan == NO_WARPLAN ? GET_TEAM(eAgent).AI_getWarPlan(eTarget) : ePlan);
	Teams const kTeams(eAgent, eTarget);
	Plans::iterator it = m_plans.find(kTeams);
	if (it != m_plans.end() && bFromPlan && bPrimary && !kEvent.sponsored && !bRandomEvent &&
		!GET_TEAM(eAgent).isHuman() && !GET_TEAM(eAgent).isAVassal() &&
		it->second.personalities == kPair && it->second.goal == goal((WarPlanTypes)kEvent.warPlan))
	{
		kEvent.hasUtility = true;
		kEvent.utility = it->second.baseUtility;
		kEvent.evaluationTurn = it->second.turn;
	}
	m_events.push_back(kEvent);
	m_plans.erase(kTeams);
	m_plans.erase(Teams(eTarget, eAgent));
}

void RememberedConflictGame::finish()
{
	if (m_gameID.empty() || m_published)
		return;
	if (!m_closed)
	{
		observeTeams();
		m_closed = true;
		m_plans.clear();
	}
	typedef std::pair<__int64,int> Total;
	std::map<Pair,Total> totals;
	for (size_t i = 0; i < m_events.size(); i++)
	{
		RememberedConflictStore::WarEvent const& kEvent = m_events[i];
		if (!kEvent.hasUtility)
			continue;
		Total& t = totals[kEvent.personalities];
		t.first += kEvent.utility;
		t.second++;
	}
	std::map<Pair,int> rows;
	for (Contacts::const_iterator it = m_contacts.begin(); it != m_contacts.end(); ++it)
	{
		std::map<Pair,Total>::const_iterator found = totals.find(it->first);
		if (found != totals.end())
			rows[it->first] = RememberedConflictStore::perGameScore(
					found->second.first, found->second.second);
		else if (!it->second)
			rows[it->first] = 0;
	}
	m_published = RememberedConflictStore::finishGame(m_gameID, rows, m_events);
}

void RememberedConflictGame::write(FDataStreamBase* pStream) const
{
	pStream->WriteString(m_gameID);
	pStream->Write(m_closed);
	pStream->Write(m_published);
	pStream->Write((int)m_history.size());
	for (RememberedConflictStore::Snapshot::const_iterator it = m_history.begin();
		it != m_history.end(); ++it)
	{
		writePair(pStream, it->first);
		pStream->Write(it->second);
	}
	pStream->Write((int)m_contacts.size());
	for (Contacts::const_iterator it = m_contacts.begin(); it != m_contacts.end(); ++it)
	{
		writePair(pStream, it->first);
		pStream->Write(it->second);
	}
	pStream->Write((int)m_plans.size());
	for (Plans::const_iterator it = m_plans.begin(); it != m_plans.end(); ++it)
	{
		pStream->Write(it->first.first);
		pStream->Write(it->first.second);
		Plan const& kPlan = it->second;
		writePair(pStream, kPlan.personalities);
		pStream->Write(kPlan.goal);
		pStream->Write(kPlan.turn);
		pStream->Write(kPlan.baseUtility);
	}
	pStream->Write((int)m_events.size());
	for (size_t i = 0; i < m_events.size(); i++)
	{
		RememberedConflictStore::WarEvent const& kEvent = m_events[i];
		writePair(pStream, kEvent.personalities);
		pStream->Write(kEvent.declarationTurn);
		pStream->Write(kEvent.evaluationTurn);
		pStream->Write(kEvent.warPlan);
		pStream->Write(kEvent.hasUtility);
		pStream->Write(kEvent.utility);
		pStream->Write(kEvent.primary);
		pStream->Write(kEvent.sponsored);
		pStream->Write(kEvent.randomEvent);
	}
}

void RememberedConflictGame::read(FDataStreamBase* pStream)
{
	reset();
	pStream->ReadString(m_gameID);
	pStream->Read(&m_closed);
	pStream->Read(&m_published);
	int iCount;
	pStream->Read(&iCount);
	for (int i = 0; i < iCount; i++)
	{
		Pair kPair;
		readPair(pStream, kPair);
		pStream->Read(&m_history[kPair]);
	}
	pStream->Read(&iCount);
	for (int i = 0; i < iCount; i++)
	{
		Pair kPair;
		readPair(pStream, kPair);
		pStream->Read(&m_contacts[kPair]);
	}
	pStream->Read(&iCount);
	for (int i = 0; i < iCount; i++)
	{
		int iAgent, iTarget, iGoal;
		pStream->Read(&iAgent);
		pStream->Read(&iTarget);
		Plan kPlan;
		readPair(pStream, kPlan.personalities);
		pStream->Read(&iGoal);
		kPlan.goal = (WarPlanTypes)iGoal;
		pStream->Read(&kPlan.turn);
		pStream->Read(&kPlan.baseUtility);
		m_plans[Teams((TeamTypes)iAgent, (TeamTypes)iTarget)] = kPlan;
	}
	pStream->Read(&iCount);
	for (int i = 0; i < iCount; i++)
	{
		RememberedConflictStore::WarEvent kEvent;
		readPair(pStream, kEvent.personalities);
		pStream->Read(&kEvent.declarationTurn);
		pStream->Read(&kEvent.evaluationTurn);
		pStream->Read(&kEvent.warPlan);
		pStream->Read(&kEvent.hasUtility);
		pStream->Read(&kEvent.utility);
		pStream->Read(&kEvent.primary);
		pStream->Read(&kEvent.sponsored);
		pStream->Read(&kEvent.randomEvent);
		m_events.push_back(kEvent);
	}
	if (!singlePlayer())
		reset(); // An imported SP save must not introduce a local multiplayer archive.
	else if (m_closed && !m_published)
		finish(); // The previously unavailable DB can be retried from a completed save.
}
