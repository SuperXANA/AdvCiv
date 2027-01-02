#include "CvGameCoreDLL.h"
#include "CvMessageControl.h"
#include "CvMessageData.h"
#include "CvGame.h"

CvMessageControl& CvMessageControl::getInstance()
{
	static CvMessageControl m_sInstance;
	return m_sInstance;
}

// advc: Make the active-player stuff a little less repetitive
namespace
{
	__inline PlayerTypes getActivePlayer()
	{
		return GC.getGame().getActivePlayer();
	}
	__inline bool isActive()
	{
		return (getActivePlayer() != NO_PLAYER);
	}
}

void CvMessageControl::sendExtendedGame()
{
	if (isActive())
		gDLL->sendMessageData(new CvNetExtendedGame(getActivePlayer()));
}

void CvMessageControl::sendAutoMoves()
{
	if (isActive())
		gDLL->sendMessageData(new CvNetAutoMoves(getActivePlayer()));
}

void CvMessageControl::sendTurnComplete()
{
	if (isActive())
		gDLL->sendMessageData(new CvNetTurnComplete(getActivePlayer()));
}

void CvMessageControl::sendPushOrder(int iCityID, OrderTypes eOrder, int iData,
	//bool bAlt, bool bShift, bool bCtrl)
	bool bSave, bool bPop, int iPosition) // K-Mod
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetPushOrder(getActivePlayer(),
				iCityID, eOrder, iData, bSave, bPop, iPosition));
	}
}

void CvMessageControl::sendPopOrder(int iCity, int iNum)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetPopOrder(getActivePlayer(), iCity, iNum));
}

void CvMessageControl::sendDoTask(int iCity, TaskTypes eTask, int iData1, int iData2,
	bool bOption, bool bAlt, bool bShift, bool bCtrl)
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetDoTask(getActivePlayer(),
				iCity, eTask, iData1, iData2, bOption, bAlt, bShift, bCtrl));
	}
}

void CvMessageControl::sendUpdateCivics(/* advc.enum: */ CivicMap const& kCivics)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetUpdateCivics(getActivePlayer(), kCivics));
}

void CvMessageControl::sendResearch(TechTypes eTech, int iDiscover, bool bShift)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetResearch(getActivePlayer(), eTech, iDiscover, bShift));
}

void CvMessageControl::sendEspionageSpendingWeightChange(TeamTypes eTargetTeam, int iChange)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetEspionageChange(getActivePlayer(), eTargetTeam, iChange));
}

void CvMessageControl::sendAdvancedStartAction(AdvancedStartActionTypes eAction,
	PlayerTypes ePlayer, int iX, int iY, int iData, bool bAdd)
{
	gDLL->sendMessageData(new CvNetAdvancedStartAction(eAction,
			ePlayer, iX, iY, iData, bAdd));
}

void CvMessageControl::sendModNetMessage(
	int iData1, int iData2, int iData3, int iData4, int iData5)
{
	gDLL->sendMessageData(new CvNetModNetMessage(
			iData1, iData2, iData3, iData4, iData5));
}

void CvMessageControl::sendConvert(ReligionTypes eReligion)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetConvert(getActivePlayer(), eReligion));
}

void CvMessageControl::sendEmpireSplit(PlayerTypes ePlayer, int iAreaId)
{
	gDLL->sendMessageData(new CvNetEmpireSplit(ePlayer, iAreaId));
}

void CvMessageControl::sendFoundReligion(PlayerTypes ePlayer,
	ReligionTypes eReligion, ReligionTypes eSlotReligion)
{
	gDLL->sendMessageData(new CvNetFoundReligion(ePlayer, eReligion, eSlotReligion));
}

void CvMessageControl::sendLaunch(PlayerTypes ePlayer, VictoryTypes eVictory)
{
	gDLL->sendMessageData(new CvNetLaunchSpaceship(ePlayer, eVictory));
}

void CvMessageControl::sendEventTriggered(PlayerTypes ePlayer,
	EventTypes eEvent, int iEventTriggeredId)
{
	gDLL->sendMessageData(new CvNetEventTriggered(ePlayer, eEvent, iEventTriggeredId));
}

void CvMessageControl::sendJoinGroup(int iUnitID, int iHeadID)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetJoinGroup(getActivePlayer(), iUnitID, iHeadID));
}

void CvMessageControl::sendPushMission(int iUnitID, MissionTypes eMission,
	int iData1, int iData2, MovementFlags eFlags, bool bShift,
	bool bModified) // advc.011b
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetPushMission(getActivePlayer(),
				iUnitID, eMission, iData1, iData2, eFlags, bShift,
				bModified)); // advc.011b
	}
}

void CvMessageControl::sendAutoMission(int iUnitID)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetAutoMission(getActivePlayer(), iUnitID));
}

void CvMessageControl::sendDoCommand(int iUnitID, CommandTypes eCommand,
	int iData1, int iData2, bool bAlt)
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetDoCommand(getActivePlayer(),
				iUnitID, eCommand, iData1, iData2, bAlt));
	}
}

void CvMessageControl::sendPercentChange(CommerceTypes eCommerce, int iChange)
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetPercentChange(getActivePlayer(),
				eCommerce, iChange));
	}
}

void CvMessageControl::sendChangeVassal(TeamTypes eMasterTeam,
	bool bVassal, bool bCapitulated)
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetChangeVassal(getActivePlayer(),
				eMasterTeam, bVassal, bCapitulated));
	}
}

void CvMessageControl::sendChooseElection(int iSelection, int iVoteId)
{
	if (isActive())
	{
		gDLL->sendMessageData(new CvNetChooseElection(getActivePlayer(),
				iSelection, iVoteId));
	}
}

void CvMessageControl::sendDiploVote(int iVoteId, PlayerVoteTypes eChoice)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetDiploVote(getActivePlayer(), iVoteId, eChoice));
}

void CvMessageControl::sendChangeWar(TeamTypes eRivalTeam, bool bWar)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetChangeWar(getActivePlayer(), eRivalTeam, bWar));
}

void CvMessageControl::sendPing(int iX, int iY)
{
	if (isActive())
		gDLL->sendMessageData(new CvNetPing(getActivePlayer(), iX, iY));
}
// advc.003g:
void CvMessageControl::sendFPTest(int iResult)
{
	gDLL->sendMessageData(new CvNetFPTest(getActivePlayer(), iResult));
}
// advc.190c:
void CvMessageControl::sendCivLeaderSetup(CvInitCore const& kInitCore)
{
	gDLL->sendMessageData(new CvNetCivLeaderSetup(getActivePlayer(), &kInitCore));
}
// XANA: 12-14-2026 SQL command net message (Claude)
/*	Call this from code that runs on one machine only (widgets, popups,
	Python screens). The active player is the player at this machine, so the
	message says who caused the write.
	Do not call this from code that every machine runs by itself (doTurn,
	AI, combat, events, CvMessageData::Execute): there, every machine with a
	player at it would send its own copy, and every database would receive
	the write once per copy. Such code calls CvSQLCommand::execute directly.
	(XANA: 01-02-2027 (Claude) CvGame::updateNetworkGame is such code, and lets
	the host alone send.) */
bool CvMessageControl::sendSQLCommand(CvSQLCommand const& kCommand)
{
	if (!isActive())
		return false;
	// Checked here so that a programming error is caught on the sender's side
	if (!kCommand.isNetworkCommand())
	{
		FErrorMsg("Not sending an invalid or local-only SQL command");
		return false;
	}
	// As everywhere in this file, the message object is left to the EXE
	gDLL->sendMessageData(new CvNetSQLCommand(getActivePlayer(), kCommand));
	return true;
}
// XANA: 12-14-2026 SQL command net message (Claude)
// XANA: 01-02-2027 The history of past games in network games (Claude)
bool CvMessageControl::sendLoopHistory(unsigned int uiGame, unsigned int uiHash,
	int iTotalBytes, int iPart, unsigned char const* pBytes, int iBytes)
{
	if (!isActive())
		return false;
	gDLL->sendMessageData(new CvNetLoopHistory(getActivePlayer(), uiGame, uiHash,
			iTotalBytes, iPart, pBytes, iBytes));
	return true;
}
// XANA: 01-02-2027 The history of past games in network games (Claude)
// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
bool CvMessageControl::sendLoopReceipt(unsigned int const* pValues)
{
	if (!isActive())
		return false;
	gDLL->sendMessageData(new CvNetLoopReceipt(getActivePlayer(), pValues));
	return true;
}
// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
