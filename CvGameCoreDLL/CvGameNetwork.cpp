#include "CvGameCoreDLL.h"
#include "CvGame.h"
#include "CvDatabaseManager.h"
#include <algorithm>

// XANA: 01-02-2027 The host of a network game (Claude)
/*	What CvGame does about Loop Memory in a network game (LAN, direct IP or
	the internet; not hotseat, PBEM or Pitboss). See docs/SQLiteMultiplayer.md.
	Two kinds of code are in this file, and they must be kept apart:
	-	What a PC does on its own: everything that CvGame::updateNetworkGame
		calls. It may ask which PC this is (CvInitCore::isLocalHost), log and
		send net messages. It must not change anything that the game computes
		with.
	-	What all PCs do alike, called by Execute of a net message. It may
		use the message and the state of the game, and nothing that one PC has
		to itself: not isLocalHost, no file, no XML of the archive, and not
		whether this PC's database is there.
	tests/test_sqlite_multiplayer.py compiles this file as it is and plays
	two PCs against each other. */

namespace
{
	/*	How many updates may pass until the EXE has a clear answer. The DLL's
		own timers count four updates a second (CvGame::getMaxTurnLen). */
	int const MAX_HOST_NOTES = 100;
	// The lines "net probe" of the updates: turns that have one, and all of them
	int const MAX_NET_PROBE_TURNS = 5;
	int const MAX_NET_PROBES = 40;

	/*	The numbers that say who this PC and its player are: this PC's network
		ID, the active player, its network ID as the init core has it, and the
		one that the EXE gives. */
	void askNetwork(int aiNumbers[4])
	{
		CvInitCore const& kInitCore = GC.getInitCore();
		PlayerTypes const eActive = kInitCore.getActivePlayer();
		aiNumbers[0] = gDLL->GetLocalNetworkID();
		aiNumbers[1] = eActive;
		aiNumbers[2] = (eActive == NO_PLAYER ? -1 : kInitCore.getNetID(eActive));
		aiNumbers[3] = (eActive == NO_PLAYER ? -1 : gDLL->getAssignedNetworkID(eActive));
	}
}

// Called by reset, also for the constructor's call
void CvGame::resetNetworkGame()
{
	m_iHostNotes = 0;
	m_iNetProbes = 0;
	m_iNetProbeTurns = 0;
	m_iNetProbeTurn = -1;
	for (int i = 0; i < 4; i++)
		m_aiNetProbe[i] = -1;
}

/*	The network's part of an update, on every PC. A savegame that is loaded
	gets here too, and the EXE has set the type of the game by then, which it
	has not while the savegame is read. */
void CvGame::updateNetworkGame()
{
	if (!isNetworkMultiPlayer() || isPitboss() || !isFinalInitialized())
		return;
	updateHostNote();
	updateNetworkProbe();
}

/*	Settles whether this PC is the host, and says so once in the log. Returns
	whether it is settled. CvGame::init has asked already, but nothing in the
	DLL shows that the EXE knows the active player and the IDs by then, and a
	loaded savegame does not pass through init. So the updates ask again, and
	their first clear answer is kept for the rest of the game.
	If there is none within MAX_HOST_NOTES updates, this PC does not take
	itself for the host. */
bool CvGame::updateHostNote()
{
	if (m_iHostNotes < 0)
		return true;
	CvInitCore& kInitCore = GC.getInitCore();
	bool const bNotedBefore = kInitCore.isLocalHost();
	CvInitCore::LocalHostStatus const eStatus = kInitCore.noteLocalHost();
	switch (eStatus)
	{
	case CvInitCore::LOCAL_HOST_YES:
		DB.logState(bNotedBefore ? "network game: this PC is the host" :
				"network game: this PC is the host (not known in CvGame::init)",
				CvDatabaseManager::STATUS_LOG_ONLY);
		break;
	case CvInitCore::LOCAL_HOST_NO:
		if (bNotedBefore)
		{
			DB.logState("network game: another PC is the host (not so in CvGame::init)",
					CvDatabaseManager::STATUS_PROBLEM);
		}
		else DB.logState("network game: another PC is the host", CvDatabaseManager::STATUS_LOG_ONLY);
		break;
	default:
		if (++m_iHostNotes < MAX_HOST_NOTES)
			return false;
		DB.logState(eStatus == CvInitCore::LOCAL_HOST_CONFLICT ?
				"network game: this PC has the host's ID, but not its player" :
				"network game: unclear whether this PC is the host",
				CvDatabaseManager::STATUS_PROBLEM);
	}
	m_iHostNotes = -1;
	return true;
}

/*	One line for the log about who this PC is, if this is a network game.
	szWhere names the place in the DLL. isFMPMgrHost is logged only to find
	out what it says in a LAN game: nothing else in the DLL has asked for it.
	The line has up to 185 characters, of which the log keeps 160; with the
	numbers of an ordinary game it has about 130. */
void CvGame::probeNetwork(const char* szWhere) const
{
	if (!isNetworkMultiPlayer())
		return;
	int aiNumbers[4];
	askNetwork(aiNumbers);
	char szLine[256];
	sprintf(szLine, "net probe: %.20s, turn %d, slice %d, local ID %d, active %d, "
			"its ID %d, assigned %d, lobby host %d, pitboss %d, host %d",
			szWhere != NULL ? szWhere : "?", getGameTurn(), getTurnSlice(),
			aiNumbers[0], aiNumbers[1], aiNumbers[2], aiNumbers[3],
			gDLL->isFMPMgrHost() ? 1 : 0, isPitboss() ? 1 : 0,
			GC.getInitCore().isLocalHost() ? 1 : 0);
	DB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);
}

/*	The lines "net probe" of the updates: the first update, the first one of
	each of the next turns, and whenever one of the four numbers is not what
	it was. (XANA has seen a network ID in the DLL that changed from turn to
	turn. Nothing in the DLL explains that.) */
void CvGame::updateNetworkProbe()
{
	if (m_iNetProbes >= MAX_NET_PROBES)
		return;
	int aiNumbers[4];
	askNetwork(aiNumbers);
	bool const bChanged = (m_iNetProbes > 0 &&
			!std::equal(aiNumbers, aiNumbers + 4, m_aiNetProbe));
	bool const bTurn = (m_iNetProbes == 0 ||
			(getGameTurn() != m_iNetProbeTurn && m_iNetProbeTurns < MAX_NET_PROBE_TURNS));
	if (!bChanged && !bTurn)
		return;
	probeNetwork(bChanged ? "changed" : "update");
	m_iNetProbes++;
	if (bTurn)
	{
		m_iNetProbeTurns++;
		m_iNetProbeTurn = getGameTurn();
	}
	std::copy(aiNumbers, aiNumbers + 4, m_aiNetProbe);
}
// XANA: 01-02-2027 The host of a network game (Claude)
