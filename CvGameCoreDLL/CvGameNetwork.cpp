#include "CvGameCoreDLL.h"
#include "CvGame.h"
#include "CoreAI.h"
#include "CvDatabaseManager.h"
#include "CvMessageControl.h"
#include "CvSQLCommand.h"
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
	resetNetworkSetup(); // XANA: 01-02-2027 The database in network games (Claude)
}

/*	The network's part of an update, on every PC. A savegame that is loaded
	gets here too, and the EXE has set the type of the game by then, which it
	has not while the savegame is read. */
void CvGame::updateNetworkGame()
{
	if (!isNetworkMultiPlayer() || isPitboss() || !isFinalInitialized())
		return;
	bool const bSettled = updateHostNote();
	updateNetworkProbe();
	// XANA: 01-02-2027 The database in network games (Claude)
	if (bSettled && GC.getInitCore().isLocalHost())
		updateHostSetup();
	// XANA: 01-02-2027 The database in network games (Claude)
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

// XANA: 01-02-2027 The database in network games (Claude)
/*	How a new network game gets its record: one source for all machines.
	The host sends, from its updates, one step at a time:
	1)	the game's registration (CvNetSQLCommand with SQLCOMMAND_GAME_REGISTER):
		the game ID, which it makes from its clock and the game's random seeds,
		the key of the ruleset and the start turn;
	2)	the labels of its XML (SQLCOMMAND_SETTINGS_SET_LABELS).
	Each step waits until the message of the one before has been executed on
	the host itself. Then it has been executed everywhere: the EXE runs every
	message on every machine, in the same order and at the same point of the
	game. Nobody writes anything when he sends.
	Everybody, the host included, takes the host's messages on the first turn
	only, and each of them once. Who sends first is the host from then on
	(m_eNetHost): that is a rule that all machines can apply alike, and a
	second machine that takes itself for the host changes nothing. The sender
	is what the message says; a player with a tampered DLL could be the first.
	The rest is about each machine's own database. A machine without one
	goes along without records, and the game is the same for it. */
namespace
{
	// The steps of the host, as m_iHostSent counts them
	enum { HOST_SENT_NOTHING, HOST_SENT_REGISTRATION, HOST_SENT_LABELS };
	/*	The host starts in the fifth update, about a second into the game. By then
		every machine has reached its updates, and the initial autosave is done.
		(Messages that are sent during the setup are lost: advc.190c.) */
	int const FIRST_HOST_SLICE = 4;
	// After so many updates the log says that a message has not come back yet
	int const LONG_HOST_WAIT = 80;

	// 16 hexadecimal digits in small letters, as SQLGameData::makeGameID makes them
	bool isGameID(CvString const& szGameID)
	{
		if (szGameID.length() != 16)
			return false;
		for (int i = 0; i < 16; i++)
		{
			char const c = szGameID[i];
			if ((c < '0' || c > '9') && (c < 'a' || c > 'f'))
				return false;
		}
		return true;
	}
}

// Called by resetNetworkGame, and by regenerateMap: the record starts over
void CvGame::resetNetworkSetup()
{
	m_eNetHost = NO_PLAYER;
	m_bNetRegistered = false;
	m_bNetLabelled = false;
	m_iHostSent = HOST_SENT_NOTHING;
	m_iHostWait = 0;
}

/*	Whether a message of the host counts that sets the record up. The same
	answer on every machine: only the message and the state of the game are
	asked. szWhat is for the log. */
bool CvGame::acceptHostMessage(PlayerTypes eSender, const char* szWhat) const
{
	const char* szReason = NULL;
	int const iSender = eSender; // (the value has come from another machine)
	if (!isNetworkMultiPlayer())
		szReason = "this is no network game";
	else if (!isFinalInitialized())
		szReason = "the game is not set up yet";
	else if (iSender < 0 || iSender >= MAX_CIV_PLAYERS ||
		(!GET_PLAYER(eSender).isHuman() && !GET_PLAYER(eSender).isHumanDisabled()))
	{
		szReason = "the sender is not a person";
	}
	else if (m_eNetHost != NO_PLAYER && eSender != m_eNetHost)
		szReason = "another player is the host";
	else if (getGameState() != GAMESTATE_ON)
		szReason = "the game is not running";
	else if (getElapsedGameTurns() > 0)
		szReason = "the first turn is over";
	else if (!m_szLoopHistoryState.empty())
		szReason = "the game has its history";
	char szLine[160];
	if (szReason == NULL)
	{
		sprintf(szLine, "net message: %.30s from player %d, slice %d", szWhat, iSender, getTurnSlice());
		DB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);
		return true;
	}
	sprintf(szLine, "net message: %.30s from player %d, slice %d, ignored: %.40s",
			szWhat, iSender, getTurnSlice(), szReason);
	DB.logState(szLine, CvDatabaseManager::STATUS_PROBLEM);
	return false;
}

/*	The host's registration has arrived. kCommand is valid and a
	SQLCOMMAND_GAME_REGISTER (CvNetSQLCommand::Execute).
	The ruleset and the start turn come along to be compared: if this machine
	has others, its DLL is another one, or the game is out of step already.
	It then gives its database up, like a game that cannot be registered in
	single player. */
void CvGame::registerFromNetwork(PlayerTypes eSender, CvSQLCommand const& kCommand)
{
	if (!acceptHostMessage(eSender, "registration"))
		return;
	if (m_bNetRegistered)
	{
		DB.logState("registration ignored: the second one", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	m_eNetHost = eSender;
	m_bNetRegistered = true;
	// From here on, this is about the database of this machine
	if (!DB.isValid())
	{
		DB.logState("not registered: no database on this PC", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	if (!DB.isOwnerThread())
	{
		DB.logState("not registered: wrong thread", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	if (SQLGameData().isRegistered())
	{
		DB.logState("registration ignored: the game has its row", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	CvString const szGameID(kCommand.getTextValue(0));
	const char* szReason = NULL;
	if (!isGameID(szGameID))
		szReason = "no game ID";
	else if (kCommand.getTextValue(1) != SQL_RULESET_KEY)
		szReason = "another ruleset";
	else if (kCommand.getIntValue(2) != getStartTurn())
		szReason = "another start turn";
	else if (!kCommand.execute())
	{
		szReason = "the row could not be written";
		DB.noteError(DB.lastError());
	}
	char szLine[160];
	if (szReason != NULL)
	{
		sprintf(szLine, "no database: the host's registration is refused (%.40s)", szReason);
		DB.logEvent(szLine, 0, 0, CvDatabaseManager::STATUS_PROBLEM);
		DB.uninit();
		return;
	}
	recordSetup();
	if (!DB.isValid())
		return; // (given up, and said)
	sprintf(szLine, "game registered: %.16s, by the host (player %d)", szGameID.c_str(), eSender);
	DB.logState(szLine, CvDatabaseManager::STATUS_NEWS);
	exportDebugCopy();
}

/*	The host's labels have arrived (a valid SQLCOMMAND_SETTINGS_SET_LABELS).
	They are free text; the log says only how long they are. */
void CvGame::labelFromNetwork(PlayerTypes eSender, CvSQLCommand const& kCommand)
{
	if (!acceptHostMessage(eSender, "labels"))
		return;
	if (m_bNetLabelled)
	{
		DB.logState("labels ignored: the second ones", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	m_eNetHost = eSender;
	m_bNetLabelled = true;
	char szLine[160];
	/*	Whether UWAI plans the AI's wars comes from the XML and the options of
		each machine. If it differs, the AIs differ: say so at once. */
	int const iUWAI = (getUWAI().isEnabled() ? 1 : 0);
	if (kCommand.getIntValue(2) != iUWAI)
	{
		sprintf(szLine, "UWAI is %s here and not on the host: the game will go out of sync",
				iUWAI != 0 ? "on" : "off");
		DB.logState(szLine, CvDatabaseManager::STATUS_PROBLEM);
	}
	if (!DB.isValid() || !DB.isOwnerThread() || !SQLSettingsData().isRecorded())
	{
		DB.logState("no labels: the game has no settings on record on this PC",
				CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	if (!kCommand.execute())
	{
		DB.noteError(DB.lastError());
		DB.logState("no labels: they could not be written", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	sprintf(szLine, "labels of the host: series %d bytes, season %d bytes",
			static_cast<int>(kCommand.getTextValue(0).length()),
			static_cast<int>(kCommand.getTextValue(1).length()));
	DB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);
}

/*	The host's part in an update, from the first one on that knows that this
	PC is the host: sends the next step once the one before has come back.
	Nothing here changes the game: sending is all that it does.
	A savegame can be from before a step. What is missing is then sent, if it
	is still the first turn; what the game has is not sent again. */
void CvGame::updateHostSetup()
{
	if (m_iHostWait < 0)
		return;
	if (!m_szLoopHistoryState.empty())
	{
		endHostSetup(NULL);
		return;
	}
	if (getTurnSlice() < FIRST_HOST_SLICE)
		return;
	if (m_eNetHost != NO_PLAYER && m_eNetHost != getActivePlayer())
	{
		endHostSetup("another player acts as the host");
		return;
	}
	if (getGameState() != GAMESTATE_ON)
	{
		endHostSetup("the game is not running");
		return;
	}
	if (getElapsedGameTurns() > 0)
	{
		endHostSetup("the first turn is over");
		return;
	}
	if (!m_bNetRegistered && !(DB.isValid() && SQLGameData().isRegistered()))
	{
		CvSQLCommand kCommand(SQLCOMMAND_GAME_REGISTER);
		if (m_iHostSent < HOST_SENT_REGISTRATION)
		{
			FILETIME kNow;
			GetSystemTimeAsFileTime(&kNow);
			std::pair<uint,uint> const kSeeds = getInitialRandSeed(); // (map, sync)
			kCommand.addText(SQLGameData::makeGameID(kNow.dwHighDateTime,
					kNow.dwLowDateTime, kSeeds.first, kSeeds.second));
			kCommand.addText(SQL_RULESET_KEY);
			kCommand.addInt(getStartTurn());
		}
		sendHostStep(HOST_SENT_REGISTRATION, kCommand);
		return;
	}
	if (!m_bNetLabelled)
	{
		CvSQLCommand kCommand(SQLCOMMAND_SETTINGS_SET_LABELS);
		if (m_iHostSent < HOST_SENT_LABELS)
		{
			CvString szSeries;
			CvString szSeason;
			queryHostLabels(szSeries, szSeason);
			/*	Free text from the game's narrow strings, as in
				SQLSettingsData::setLabels: what is printable ASCII, cut to
				what a command takes. (Labels on record pass unchanged.) */
			kCommand.addText(CvSQLCommand::asciiFromNarrow(szSeries.c_str()));
			kCommand.addText(CvSQLCommand::asciiFromNarrow(szSeason.c_str()));
			kCommand.addInt(getUWAI().isEnabled() ? 1 : 0);
		}
		sendHostStep(HOST_SENT_LABELS, kCommand);
		return;
	}
	endHostSetup(NULL);
}

/*	Sends the command of a step, once. After that, every call counts an update
	that the message has not come back in. */
void CvGame::sendHostStep(int iStep, CvSQLCommand const& kCommand)
{
	char szLine[160];
	if (m_iHostSent >= iStep)
	{
		if (++m_iHostWait == LONG_HOST_WAIT)
		{
			sprintf(szLine, "net message: step %d of the host is not back after %d updates",
					iStep, m_iHostWait);
			DB.logState(szLine, CvDatabaseManager::STATUS_PROBLEM);
		}
		return;
	}
	/*	First noted, then sent: nothing in the DLL shows that the EXE never
		executes a message inside of the call that sends it. */
	m_iHostSent = iStep;
	m_iHostWait = 0;
	sprintf(szLine, "net message: step %d of the host goes out, slice %d", iStep, getTurnSlice());
	DB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);
	if (!CvMessageControl::getInstance().sendSQLCommand(kCommand))
		endHostSetup("a message could not be sent");
}

// szProblem: why the host sends no more; NULL if all is done
void CvGame::endHostSetup(const char* szProblem)
{
	m_iHostWait = -1;
	if (szProblem == NULL)
		return;
	char szLine[160];
	sprintf(szLine, "network game: the host sends no more: %.60s", szProblem);
	DB.logState(szLine, CvDatabaseManager::STATUS_PROBLEM);
}
// XANA: 01-02-2027 The database in network games (Claude)
