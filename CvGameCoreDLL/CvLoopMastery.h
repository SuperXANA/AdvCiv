#pragma once
#ifndef CV_LOOP_MASTERY_H
#define CV_LOOP_MASTERY_H

// XANA: 12-22-2026 Build B experiment. No DLL hooks or archive writes.
// Temporary state on the owner thread. Feed one verified, in-scope game
// at a time, in descending archive ID order. Keys are canonical XML types.
#include <map>
#include <set>
#include <string>
#include <vector>

namespace LoopMastery
{
	struct Participant
	{
		Participant() : iID(-1), iTeamLeader(-1), iAlive(-1) {}
		std::string szLeader;
		int iID;
		int iTeamLeader; // -1 when unknown
		int iAlive; // -1 when unknown, 0 or 1 otherwise
	};

	struct Game
	{
		Game() : iArchiveID(0), iWinner(-1) {}
		int iArchiveID;
		std::string szEnd;
		std::string szVictory; // empty for non-victories
		int iWinner; // -1 for SQL NULL
		std::vector<Participant> aPlayers;
		std::vector<std::string> aszEnabled;
	};

	struct Route
	{
		Route() : iEnabled(0), iRetiredEnabled(0), iWins(0), iUnverifiedWins(0) {}
		int iEnabled, iRetiredEnabled, iWins, iUnverifiedWins;
	};
	typedef std::map<std::string, Route> Routes;
	struct Leader
	{
		Leader() : iGames(0) {}
		int iGames;
		Routes routes;
	};
	typedef std::map<std::string, Leader> Leaders;

	class Summary
	{
	public:
		Summary() : m_iLast(0), m_iPairs(0), m_bFailed(false) {}
		// False invalidates this entire staging object. Never publish a prefix.
		bool add(Game const& kGame);
		Leaders const* result() const { return m_bFailed ? NULL : &m_leaders; }
	private:
		Leaders m_leaders;
		int m_iLast;
		int m_iPairs;
		bool m_bFailed;
	};

	// Official results require independent enrollment and timeline checks.
	// Call once per eligible profile in ascending enrollment order. Only a
	// win on a required route takes a key. Other ordinary wins break the run.
	enum Outcome { NEUTRAL, LOSS, FORFEIT, OTHER_WIN, REQUIRED_WIN };
	struct Progress
	{
		Progress() : bStrictAward(false), bCollectionAward(false) {}
		std::vector<std::string> aszRun;
		std::set<std::string> collected;
		bool bStrictAward, bCollectionAward;
		bool apply(Outcome eOutcome, std::string szRoute,
				std::set<std::string> const& required);
	private:
		std::set<std::string> m_required;
	};
}
#endif
