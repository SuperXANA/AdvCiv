#include "CvGameCoreDLL.h"
#include "CvLoopMastery.h"

// XANA: 12-22-2026 Isolated C++03 reducer for a frozen Build B summary.
// No SQLite access, RNG, persistent members of game classes or AI changes.
namespace LoopMastery
{
	namespace
	{
		bool validKey(std::string const& s)
		{
			if (s.empty() || s.size() > 127)
				return false;
			for (std::string::size_type i = 0; i < s.size(); ++i)
			{
				if (s[i] < 32 || s[i] > 126)
					return false;
			}
			return true;
		}
	}

	bool Summary::add(Game const& g)
	{
		if (m_bFailed)
			return false;
		m_bFailed = true;
		bool const bWon = (g.szEnd == "VICTORY");
		bool const bRetired = (g.szEnd == "RETIRED");
		if (g.iArchiveID <= 0 || (m_iLast > 0 && g.iArchiveID >= m_iLast) ||
			g.aPlayers.empty() || g.aPlayers.size() > 4096 ||
			g.aszEnabled.size() > 128 || g.iWinner < -1)
			return false;
		if (bWon ? !validKey(g.szVictory) : (!g.szVictory.empty() || g.iWinner != -1))
			return false;
		if (!bWon && !bRetired && g.szEnd != "DEFEAT" && g.szEnd != "TIME" &&
			g.szEnd != "RISE_FALL" && g.szEnd != "OTHER")
			return false;

		typedef std::set<std::string> Keys;
		Keys enabled;
		for (size_t j = 0; j < g.aszEnabled.size(); ++j)
		{
			if (!validKey(g.aszEnabled[j]))
				return false;
			enabled.insert(g.aszEnabled[j]);
		}

		typedef std::map<std::string, bool> Results;
		Results outcomes;
		std::set<int> ids;
		for (size_t i = 0; i < g.aPlayers.size(); ++i)
		{
			Participant const& p = g.aPlayers[i];
			if (!validKey(p.szLeader) || p.iID < 0 || p.iTeamLeader < -1 ||
				p.iAlive < -1 || p.iAlive > 1 || !ids.insert(p.iID).second)
				return false;
			bool& won = outcomes[p.szLeader];
			// An explicit winner can be slot zero. Never join two NULLs.
			if (g.iWinner >= 0 && (p.iID == g.iWinner ||
				(p.iTeamLeader == g.iWinner && p.iAlive == 1)))
				won = true;
		}
		if (g.iWinner >= 0 && ids.count(g.iWinner) == 0)
			return false;
		for (size_t k = 0; k < g.aPlayers.size(); ++k)
		{
			int const iTeam = g.aPlayers[k].iTeamLeader;
			if (iTeam >= 0 && ids.count(iTeam) == 0)
				return false;
		}
		for (Results::const_iterator it = outcomes.begin(); it != outcomes.end(); ++it)
		{
			Leader& l = m_leaders[it->first];
			if (m_leaders.size() > 512)
				return false;
			// Each counter advances at most once per positive, decreasing
			// archive ID, hence at most INT_MAX times in a fresh summary.
			++l.iGames;
			int const iBefore = (int)l.routes.size();
			for (Keys::const_iterator key = enabled.begin(); key != enabled.end(); ++key)
			{
				Route& r = l.routes[*key];
				++r.iEnabled;
				if (bRetired)
					++r.iRetiredEnabled;
				if (it->second && *key == g.szVictory)
					++r.iWins;
			}
			if (it->second && enabled.count(g.szVictory) == 0)
				++l.routes[g.szVictory].iUnverifiedWins;
			m_iPairs += (int)l.routes.size() - iBefore;
			if (m_iPairs > 8192)
				return false;
		}
		m_iLast = g.iArchiveID;
		m_bFailed = false;
		return true;
	}

	bool Progress::apply(Outcome eOutcome, std::string szRoute,
		std::set<std::string> const& required)
	{
		if (required.empty() || required.size() > 128 ||
			(!m_required.empty() && m_required != required))
			return false;
		if (eOutcome == REQUIRED_WIN)
		{
			if (required.count(szRoute) == 0)
				return false;
		}
		else if (!szRoute.empty() || (eOutcome != NEUTRAL && eOutcome != LOSS &&
			eOutcome != FORFEIT && eOutcome != OTHER_WIN))
			return false;
		if (m_required.empty())
		{
			for (std::set<std::string>::const_iterator key = required.begin();
				key != required.end(); ++key)
			{
				if (!validKey(*key))
					return false;
			}
			m_required = required;
		}
		if (eOutcome == REQUIRED_WIN)
		{
			// Keep the longest suffix whose routes are all different.
			for (std::vector<std::string>::iterator it = aszRun.begin();
				it != aszRun.end(); ++it)
			{
				if (*it == szRoute)
				{
					aszRun.erase(aszRun.begin(), it + 1);
					break;
				}
			}
			aszRun.push_back(szRoute);
			collected.insert(szRoute);
			if (aszRun.size() == required.size())
				bStrictAward = true;
			if (collected.size() == required.size())
				bCollectionAward = true;
			return true;
		}
		if (eOutcome != NEUTRAL)
			aszRun.clear();
		return true;
	}
}
