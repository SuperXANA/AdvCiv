#pragma once

#ifndef _CYMESSAGECONTROL_H
#define _CYMESSAGECONTROL_H

namespace python = boost::python;

class CyMessageControl
{
public:
	void sendPushOrder(int iCityID, int eOrder, int iData, bool bAlt, bool bShift, bool bCtrl); // K-Mod note: the arguments here no longer match CvMessageControl::sendPushOrder.  Sorry about that.
	void sendDoTask(int iCity, int eTask, int iData1, int iData2, bool bOption, bool bAlt, bool bShift, bool bCtrl);
	void sendTurnComplete();
	void sendUpdateCivics(boost::python::list& iCivics);
	void sendResearch(int eTech, bool bShift);
	void sendPlayerOption (int /*PlayerOptionTypes*/ eOption, bool bValue);
	void sendEspionageSpendingWeightChange (int /*TeamTypes*/ eTargetTeam, int iChange);
	void sendAdvancedStartAction	(int /*AdvancedStartActionTypes*/ eAction, int /*PlayerTypes*/ ePlayer, int iX, int iY, int iData, bool bAdd);
	void sendModNetMessage(int iData1, int iData2, int iData3, int iData4, int iData5);
	void sendConvert(int /*ReligionTypes*/ iReligion);
	void sendEmpireSplit(int /*PlayerTypes*/ ePlayer, int iAreaId);
#ifdef SQL_EXAMPLE_COMMANDS // XANA: 12-16-2026 Not in the DLL; see CvSQLCommand.h (Claude)
	// XANA: 12-14-2026 SQL command net message (Claude)
	// Example entry points for Python screens; see SQLLeaderNoteData
	bool sendSQLLeaderNote(int /*LeaderHeadTypes*/ eLeader, std::string szNote);
	bool sendSQLLeaderNoteClear(int /*LeaderHeadTypes*/ eLeader);
	// XANA: 12-14-2026 SQL command net message (Claude)
#endif // SQL_EXAMPLE_COMMANDS

	//	Helper function to determine the first bad connection...
	int GetFirstBadConnection();
	int GetConnState(int iPlayer);
};

#endif // _CYMESSAGECONTROL_H
