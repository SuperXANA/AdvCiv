#include "CvGameCoreDLL.h"
#include "CvGame.h"
#include "CoreAI.h"
#include "CvDatabaseManager.h"
#include "CvMessageControl.h"
#include "CvMessageData.h"
#include "CvSQLCommand.h"
#include "CvSeedSnapshot.h"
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
	updateLoopReceipt(); // XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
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
	2)	the labels of its XML (SQLCOMMAND_SETTINGS_SET_LABELS);
	3)	the history of past games from its archive file, in parts
		(CvNetLoopHistory): see the block on the history below.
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
	enum { HOST_SENT_NOTHING, HOST_SENT_REGISTRATION, HOST_SENT_LABELS, HOST_SENT_HISTORY };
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
	m_iNetParts = 0;
	m_iNetBytes = 0;
	m_uiNetHash = 0;
	m_iNetSlice = 0;
	std::vector<unsigned char>().swap(m_aNetHistory);
	m_iHostSent = HOST_SENT_NOTHING;
	m_iHostWait = 0;
	std::vector<unsigned char>().swap(m_aHostHistory);
	m_iHostParts = 0;
	m_bReceiptTaken = m_bReceiptSent = false; // XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
	for (int i = 0; i < Seed::NUM_RECEIPT_VALUES; i++)
		m_aReceipt[i] = 0;
}

/*	Whether a message of the host counts that sets the record up. The same
	answer on every machine: only the message and the state of the game are
	asked. szWhat is for the log. bUnderWay: one of several that belong
	together, and not the first; what has begun on the first turn is brought
	to its end. */
bool CvGame::acceptHostMessage(PlayerTypes eSender, const char* szWhat, bool bUnderWay) const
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
	else if (!m_szLoopHistoryState.empty())
		szReason = "the game has its history";
	else if (bUnderWay)
		return true; // (without a line: there can be many)
	else if (getGameState() != GAMESTATE_ON)
		szReason = "the game is not running";
	else if (getElapsedGameTurns() > 0)
		szReason = "the first turn is over";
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
	if (m_iNetParts <= 0) // (the history is brought to its end once it has begun)
	{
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
	sendHostHistory(); // XANA: 01-02-2027 The history of past games in network games (Claude)
}

/*	Whether the message of a step is out already. If so, every call counts an
	update that it has not come back in. If not, the step is noted as sent
	before the caller sends it: nothing in the DLL shows that the EXE never
	executes a message inside of the call that sends it. */
bool CvGame::waitForHostStep(int iStep)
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
		return true;
	}
	m_iHostSent = iStep;
	m_iHostWait = 0;
	sprintf(szLine, "net message: step %d of the host goes out, slice %d", iStep, getTurnSlice());
	DB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);
	return false;
}

// Sends the command of a step, once
void CvGame::sendHostStep(int iStep, CvSQLCommand const& kCommand)
{
	if (!waitForHostStep(iStep) &&
		!CvMessageControl::getInstance().sendSQLCommand(kCommand))
	{
		endHostSetup("a message could not be sent");
	}
}

// szProblem: why the host sends no more; NULL if all is done
void CvGame::endHostSetup(const char* szProblem)
{
	m_iHostWait = -1;
	std::vector<unsigned char>().swap(m_aHostHistory);
	if (szProblem == NULL)
		return;
	char szLine[160];
	sprintf(szLine, "network game: the host sends no more: %.60s", szProblem);
	DB.logState(szLine, CvDatabaseManager::STATUS_PROBLEM);
}
// XANA: 01-02-2027 The database in network games (Claude)

// XANA: 01-02-2027 The history of past games in network games (Claude)
/*	The AI remembers past games (CvPlayerAI::AI_getLoopHistoryAttitude), and
	what it remembers is a history that CvGame holds in memory. In a network
	game it has to be the same on every machine, and there is one archive
	file per person: the host's counts.
	The host reads its file, puts the history into the bytes that a savegame
	would have of it, and sends them in parts. It does not use what it has
	read. Every machine, the host included, collects the parts, and the last
	one makes them the game's history at the same point of the game.
	Nobody else looks for an archive file. The history does not go into the
	database; a savegame has it beside the database, and a machine without
	a database has the same history as the others.
	A host without past games sends that as well: the state of a history
	that is empty (OFF, NO_FILE, EMPTY, REFUSED). So the others know that
	nothing is missing.
	All or nothing: if a part is not what it has to be, no machine gets a
	history, and the state is REFUSED. Which machine that happens on is not a
	question, as all of them see the same parts. */
namespace
{
	/*	What a history may have in a network game: 66 parts. 49 leaders with 712
		pairs have about 20,000 bytes, and 343 rows of victories add 16,000.
		No code of the DLL reads the victories yet; packHostHistory leaves
		them out if the history does not fit. */
	int const MAX_NET_HISTORY_BYTES = 256 * 1024;
	/*	At most so many parts are under way at any time, one more per update.
		How the EXE takes several large messages in a row has not been seen. */
	int const MAX_PARTS_UNDER_WAY = 4;
	// The game waits for the file no longer than that: the others wait as well
	int const NET_BUSY_MILLISECONDS = 250;

	int countParts(int iBytes)
	{
		return (iBytes + CvNetLoopHistory::MAX_PART_BYTES - 1) / CvNetLoopHistory::MAX_PART_BYTES;
	}

	int partBytes(int iTotalBytes, int iPart)
	{
		return std::min<int>(CvNetLoopHistory::MAX_PART_BYTES,
				iTotalBytes - iPart * CvNetLoopHistory::MAX_PART_BYTES);
	}
}

// The host: reads its past games. Nothing of this game has changed afterwards.
void CvGame::makeHostHistory()
{
	Seed::Stage kStage;
	std::string szState;
	if (DB.isValid() && SQLGameData().isRegistered())
		readArchiveSeed(kStage, szState, NET_BUSY_MILLISECONDS);
	else
	{
		// (The reader needs the game's ID and labels, and the thread of its database)
		szState = "REFUSED";
		DB.logState("seed: left out: no database on the host", CvDatabaseManager::STATUS_PROBLEM);
	}
	packHostHistory(kStage, szState);
}

/*	A history as the bytes that go to everybody, in m_aHostHistory, which is
	never empty afterwards. What is too large goes without its victories, or
	not at all. */
void CvGame::packHostHistory(Seed::Stage& kStage, std::string const& szState)
{
	char szLine[160];
	std::vector<unsigned char> aBytes;
	bool bOK = (Seed::encodeSnapshot(kStage, szState, aBytes) &&
			static_cast<int>(aBytes.size()) <= MAX_NET_HISTORY_BYTES);
	if (!bOK && !kStage.victories.empty())
	{
		sprintf(szLine, "seed: too large for the network, sent without its %d rows of victories",
				static_cast<int>(kStage.victories.size()));
		DB.logState(szLine, CvDatabaseManager::STATUS_LOG_ONLY);
		std::vector<Seed::Victory>().swap(kStage.victories);
		std::vector<Seed::Label>().swap(kStage.labels); // (which only the victories refer to)
		bOK = (Seed::encodeSnapshot(kStage, szState, aBytes) &&
				static_cast<int>(aBytes.size()) <= MAX_NET_HISTORY_BYTES);
	}
	if (!bOK)
	{
		DB.logState("seed: left out: too large for the network", CvDatabaseManager::STATUS_PROBLEM);
		if (!Seed::encodeSnapshot(Seed::Stage(), "REFUSED", aBytes))
			aBytes.assign(1, 0); // (no memory: a part that everybody refuses)
	}
	m_aHostHistory.swap(aBytes);
	m_iHostParts = 0;
}

/*	The host's third step: one part per update, as long as not too many are
	under way. The last one that arrives gives the game its history, and then
	updateHostSetup ends. */
void CvGame::sendHostHistory()
{
	if (m_aHostHistory.empty())
		makeHostHistory();
	int const iTotalBytes = static_cast<int>(m_aHostHistory.size());
	if (m_iHostParts >= countParts(iTotalBytes) ||
		m_iHostParts - m_iNetParts >= MAX_PARTS_UNDER_WAY)
	{
		waitForHostStep(HOST_SENT_HISTORY);
		return;
	}
	if (m_iHostSent < HOST_SENT_HISTORY)
		waitForHostStep(HOST_SENT_HISTORY); // (the line in the log, once)
	int const iPart = m_iHostParts;
	m_iHostParts++;
	m_iHostWait = 0;
	if (!CvMessageControl::getInstance().sendLoopHistory(getInitialRandSeed().second,
		Seed::SnapshotCodec::checksum(&m_aHostHistory[0], iTotalBytes), iTotalBytes, iPart,
		&m_aHostHistory[iPart * CvNetLoopHistory::MAX_PART_BYTES], partBytes(iTotalBytes, iPart)))
	{
		endHostSetup("a message could not be sent");
	}
}

/*	Execute of CvNetLoopHistory. Every number is looked at before it is used:
	it has come from another machine. Parts have to come in order. One that
	is here already is passed over; one that comes too early, or that does
	not fit to the first, ends it. */
void CvGame::receiveLoopHistory(PlayerTypes eSender, unsigned int uiGame, unsigned int uiHash,
	int iTotalBytes, int iPart, unsigned char const* pBytes, int iBytes)
{
	bool const bUnderWay = (m_iNetParts > 0);
	if (!acceptHostMessage(eSender, "history", bUnderWay))
		return;
	if (uiGame != getInitialRandSeed().second)
	{
		DB.logState("history ignored: it is for another game", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	if (iPart >= 0 && iPart < m_iNetParts)
	{
		DB.logState("history: a part came again", CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	if (!bUnderWay)
	{
		m_eNetHost = eSender;
		m_iNetSlice = getTurnSlice();
		if (iTotalBytes < 1 || iTotalBytes > MAX_NET_HISTORY_BYTES)
		{
			installLoopHistory("its size");
			return;
		}
		m_iNetBytes = iTotalBytes;
		m_uiNetHash = uiHash;
		m_aNetHistory.reserve(static_cast<size_t>(iTotalBytes));
	}
	else if (iTotalBytes != m_iNetBytes || uiHash != m_uiNetHash)
	{
		installLoopHistory("parts of two histories");
		return;
	}
	if (iPart != m_iNetParts)
	{
		installLoopHistory("a part is missing");
		return;
	}
	if (iBytes != partBytes(m_iNetBytes, iPart))
	{
		installLoopHistory("the length of a part");
		return;
	}
	m_aNetHistory.insert(m_aNetHistory.end(), pBytes, pBytes + iBytes);
	m_iNetParts++;
	if (static_cast<int>(m_aNetHistory.size()) < m_iNetBytes)
		return;
	installLoopHistory(Seed::SnapshotCodec::checksum(&m_aNetHistory[0], m_iNetBytes) ==
			m_uiNetHash ? NULL : "its hash");
}

/*	Makes the bytes that are here the game's history, or notes that it has
	none because of szProblem. Every machine gets here at the same point of
	the game, with the same bytes. Nothing but these bytes may decide. */
void CvGame::installLoopHistory(const char* szProblem)
{
	clearLoopHistory();
	if (szProblem == NULL && (!Seed::decodeSnapshot(&m_aNetHistory[0], m_iNetBytes,
		m_kLoopHistory, m_szLoopHistoryState) || m_szLoopHistoryState.empty()))
	{
		szProblem = "its format";
	}
	if (szProblem == NULL)
		szProblem = SQLSeedData::validate(m_kLoopHistory);
	char szLine[200];
	if (szProblem != NULL)
	{
		clearLoopHistory();
		m_szLoopHistoryState = "REFUSED";
		sprintf(szLine, "network game: history REFUSED: %.40s (part %d, slice %d)",
				szProblem, m_iNetParts, getTurnSlice());
	}
	else
	{
		sprintf(szLine, "network game: history %.12s, %d bytes, hash %08x, "
				"%d leaders, %d pairs, %d parts, slices %d to %d", m_szLoopHistoryState.c_str(),
				m_iNetBytes, m_uiNetHash, static_cast<int>(m_kLoopHistory.leaders.size()),
				static_cast<int>(m_kLoopHistory.pairs.size()), m_iNetParts,
				m_iNetSlice, getTurnSlice());
	}
	std::vector<unsigned char>().swap(m_aNetHistory);
	/*	Who has met before now has an attitude without the history. The
		evaluations of wars that the screens of this machine have kept go by
		those attitudes too. */
	if (!m_kLoopHistory.pairs.empty())
		refreshLoopAttitudes();
	getUWAI().invalidateUICache();
	DB.logState(szLine, szProblem != NULL ? CvDatabaseManager::STATUS_PROBLEM :
			CvDatabaseManager::STATUS_LOG_ONLY);
	traceLoopMemory("network");
	exportDebugCopy();
}
// XANA: 01-02-2027 The history of past games in network games (Claude)

// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
/*	A wrong history on one machine does not show by itself. The game's own test
	(calculateSyncChecksum) has only attitudes, and those differ only once two
	leaders have met who are in the history and who remember: perhaps
	fifty turns later, and then without a hint of the cause. So each
	machine sends a receipt: hashes of what it has. Each machine compares those
	of the others with its own, and the log says MATCH or not.
	The record in the database is compared as well, for the log only. It can
	differ in a game that is well: it has the names of the leaders in the
	language of the machine. That is why no such number may go into
	calculateSyncChecksum. */
namespace
{
	// How many turns the receipt waits for a history that has begun to arrive
	int const MAX_HISTORY_TURNS = 3;
}

/*	In an update of every machine: takes the numbers and sends them, once per
	game, as soon as the game has its history, or when the first turn is over
	without one; in a loaded game at once. All machines get here in the same
	update, so that their databases have run the same commands by then.
	A history that is still on its way when the first turn ends is waited for,
	but not for ever: its last part could be lost. */
void CvGame::updateLoopReceipt()
{
	if (m_bReceiptSent)
		return;
	if (!m_bReceiptTaken)
	{
		if (m_szLoopHistoryState.empty() &&
			getElapsedGameTurns() <= (m_iNetParts > 0 ? MAX_HISTORY_TURNS : 0))
		{
			return;
		}
		takeLoopReceipt();
	}
	if (getActivePlayer() == NO_PLAYER)
		return; // (the next update tries again; the numbers stay)
	m_bReceiptSent = true;
	if (!CvMessageControl::getInstance().sendLoopReceipt(m_aReceipt))
		DB.logState("net receipt: could not be sent", CvDatabaseManager::STATUS_PROBLEM);
}

void CvGame::takeLoopReceipt()
{
	m_bReceiptTaken = true;
	std::pair<uint,uint> const kSeeds = getInitialRandSeed(); // (map, sync)
	m_aReceipt[Seed::RECEIPT_SYNC_SEED] = kSeeds.second;
	m_aReceipt[Seed::RECEIPT_MAP_SEED] = kSeeds.first;
	// The history as it is in use, not the bytes that came
	std::vector<unsigned char> aBytes;
	if (Seed::encodeSnapshot(getLoopHistory(), getLoopHistoryState(), aBytes))
	{
		int const iBytes = static_cast<int>(aBytes.size());
		m_aReceipt[Seed::RECEIPT_HISTORY_BYTES] = static_cast<unsigned int>(iBytes);
		m_aReceipt[Seed::RECEIPT_HISTORY_HASH] = Seed::SnapshotCodec::checksum(&aBytes[0], iBytes);
	}
	m_aReceipt[Seed::RECEIPT_RECORD] = (DB.isValid() && SQLGameData().isRegistered() ? 1 : 0);
	m_aReceipt[Seed::RECEIPT_COMMANDS] = static_cast<unsigned int>(DB.getNumCommandsExecuted());
	m_aReceipt[Seed::RECEIPT_DIGEST] = DB.getCommandDigest();
}

/*	Execute of CvNetLoopReceipt. pValues is what the sender has, m_aReceipt
	what this machine had in the same update. Writes to the log and changes
	nothing: what it finds is different on every machine. */
void CvGame::compareLoopReceipt(PlayerTypes eSender, unsigned int const* pValues) const
{
	char szLine[256];
	if (!m_bReceiptTaken)
	{
		sprintf(szLine, "net receipt of player %d: this PC has none of its own yet", eSender);
		DB.logState(szLine, CvDatabaseManager::STATUS_PROBLEM);
		return;
	}
	bool const bHistory = (
			pValues[Seed::RECEIPT_HISTORY_HASH] == m_aReceipt[Seed::RECEIPT_HISTORY_HASH] &&
			pValues[Seed::RECEIPT_HISTORY_BYTES] == m_aReceipt[Seed::RECEIPT_HISTORY_BYTES]);
	bool const bSeeds = (
			pValues[Seed::RECEIPT_SYNC_SEED] == m_aReceipt[Seed::RECEIPT_SYNC_SEED] &&
			pValues[Seed::RECEIPT_MAP_SEED] == m_aReceipt[Seed::RECEIPT_MAP_SEED]);
	bool const bRecords = (
			pValues[Seed::RECEIPT_RECORD] != 0 && m_aReceipt[Seed::RECEIPT_RECORD] != 0);
	bool const bSameRecords = (
			pValues[Seed::RECEIPT_COMMANDS] == m_aReceipt[Seed::RECEIPT_COMMANDS] &&
			pValues[Seed::RECEIPT_DIGEST] == m_aReceipt[Seed::RECEIPT_DIGEST]);
	// Two numbers: the sender's, and the one of this PC
	sprintf(szLine, "net receipt of player %d: history %s %08x|%08x, %u|%u bytes; seeds %s; "
			"records %s, %u|%u commands", eSender, bHistory ? "MATCH" : "MISMATCH",
			pValues[Seed::RECEIPT_HISTORY_HASH], m_aReceipt[Seed::RECEIPT_HISTORY_HASH],
			pValues[Seed::RECEIPT_HISTORY_BYTES], m_aReceipt[Seed::RECEIPT_HISTORY_BYTES],
			bSeeds ? "MATCH" : "MISMATCH",
			!bRecords ? "missing" : (bSameRecords ? "MATCH" : "differ"),
			pValues[Seed::RECEIPT_COMMANDS], m_aReceipt[Seed::RECEIPT_COMMANDS]);
	DB.logState(szLine, bHistory && bSeeds ? CvDatabaseManager::STATUS_LOG_ONLY :
			CvDatabaseManager::STATUS_PROBLEM);
}
// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
