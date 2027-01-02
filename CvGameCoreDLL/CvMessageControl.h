#ifndef CV_MESSAGE_CONTROL
#define CV_MESSAGE_CONTROL

class CvSQLCommand; // XANA: 12-14-2026 SQL command net message (Claude)

class CvMessageControl
{
public:
	DllExport static CvMessageControl& getInstance();
	void sendExtendedGame();
	void sendAutoMoves();
	void sendTurnComplete();
	//void sendPushOrder(int iCityID, OrderTypes eOrder, int iData, bool bAlt, bool bShift, bool bCtrl);
	void sendPushOrder(int iCityID, OrderTypes eOrder, int iData, bool bSave, bool bPop, int iPosition); // K-Mod
	void sendPopOrder(int iCity, int iNum);
	void sendDoTask(int iCityID, TaskTypes eTask, int iData1, int iData2, bool bOption, bool bAlt, bool bShift, bool bCtrl);
	void sendUpdateCivics(CivicMap const& kCivics);
	void sendResearch(TechTypes eTech, int iDiscover, bool bShift);
	void sendEspionageSpendingWeightChange(TeamTypes eTargetTeam, int iChange);
	DllExport void sendAdvancedStartAction(AdvancedStartActionTypes eAction, PlayerTypes ePlayer, int iX, int iY, int iData, bool bAdd);
	void sendModNetMessage(int iData1, int iData2, int iData3, int iData4, int iData5);
	void sendConvert(ReligionTypes eReligion);
	void sendEmpireSplit(PlayerTypes ePlayer, int iAreaId);
	void sendFoundReligion(PlayerTypes ePlayer, ReligionTypes eReligion, ReligionTypes eSlotReligion);
	DllExport void sendLaunch(PlayerTypes ePlayer, VictoryTypes eVictory);
	void sendEventTriggered(PlayerTypes ePlayer, EventTypes eEvent, int iEventTriggeredId);
	DllExport void sendJoinGroup(int iUnitID, int iHeadID);
	void sendPushMission(int iUnitID, MissionTypes eMission, int iData1, int iData2,
			MovementFlags eFlags, bool bShift,
			bool bModified); // advc.011b
	void sendAutoMission(int iUnitID);
	void sendDoCommand(int iUnitID, CommandTypes eCommand, int iData1, int iData2, bool bAlt);
	void sendPercentChange(CommerceTypes eCommerce, int iChange);
	void sendChangeVassal(TeamTypes eMasterTeam, bool bVassal, bool bCapitulated);
	void sendChooseElection(int iSelection, int iVoteId);
	void sendDiploVote(int iVoteId, PlayerVoteTypes eChoice);
	DllExport void sendChangeWar(TeamTypes eRivalTeam, bool bWar);
	DllExport void sendPing(int iX, int iY);
	void sendFPTest(int iResult); // advc.003g
	void sendCivLeaderSetup(CvInitCore const& kInitCore); // advc.190c
	// XANA: 12-14-2026 SQL command net message (Claude)
	/*	For database writes that a player causes through the UI. Returns
		whether a message was sent. The write itself happens later, in
		CvNetSQLCommand::Execute, on every machine. */
	bool sendSQLCommand(CvSQLCommand const& kCommand);
	// XANA: 12-14-2026 SQL command net message (Claude)
	// XANA: 01-02-2027 The history of past games in network games (Claude)
	/*	A part of the history that the host of a network game gives to all
		(CvNetLoopHistory). Returns whether a message was sent. */
	bool sendLoopHistory(unsigned int uiGame, unsigned int uiHash, int iTotalBytes,
			int iPart, unsigned char const* pBytes, int iBytes);
	// XANA: 01-02-2027 The history of past games in network games (Claude)
	// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
	// pValues: Seed::NUM_RECEIPT_VALUES numbers (CvNetLoopReceipt)
	bool sendLoopReceipt(unsigned int const* pValues);
	// XANA: 01-02-2027 Whether the machines of a network game agree (Claude)
};


#endif