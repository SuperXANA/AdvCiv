#include "CvGameCoreDLL.h"
#include "MultiversalConflictData.h"
#include "CvXMLLoadUtility.h"

namespace
{
	int const MAX_LORE_UTILITY = 10;
	struct Participant
	{
		std::string side;
		int iWarUtility;
	};
	typedef std::map<LeaderHeadTypes, Participant> Participants;

	void readParticipant(CvXMLLoadUtility& kXML, Participants& kParticipants)
	{
		std::string szLeader;
		Participant participant;
		kXML.GetChildXmlValByName(szLeader, "LeaderType");
		kXML.GetChildXmlValByName(participant.side, "SideType");
		kXML.GetChildXmlValByName(&participant.iWarUtility, "iWarUtility", 0);
		participant.iWarUtility = range(participant.iWarUtility, -MAX_LORE_UTILITY, MAX_LORE_UTILITY);
		int const iLeader = GC.getInfoTypeForString(szLeader.c_str(), true);
		// A mod may install the conflict file without installing all its leaders.
		if (iLeader < 0 || iLeader >= GC.getNumLeaderHeadInfos() || participant.side.empty())
			return;
		LeaderHeadTypes const eLeader = (LeaderHeadTypes)iLeader;
		if (szLeader != GC.getInfo(eLeader).getType())
			return; // The global type index also contains non-leader types.
		bool const bNew = kParticipants.insert(std::make_pair(eLeader, participant)).second;
		if (!bNew)
			FErrorMsg("Duplicate leader in a MultiversalConflict; using first participant");
	}
}

void MultiversalConflictData::readXML(CvXMLLoadUtility& kXML)
{
	m_warUtilities.clear();
	FXml* pXML = kXML.GetXML();
	CvDLLXmlIFaceBase& kParser = *gDLL->getXMLIFace();
	if (!kXML.LoadCivXml(pXML, "xml\\Civilizations\\CIV4MultiversalConflicts.xml") ||
			!kParser.LocateNode(pXML, "Civ4MultiversalConflicts/Conflict"))
		return;
	std::set<std::string> conflictTypes;
	do
	{
		std::string szConflict;
		kXML.GetChildXmlValByName(szConflict, "Type");
		if (szConflict.empty() || !conflictTypes.insert(szConflict).second)
		{
			FErrorMsg("Missing or duplicate MultiversalConflict Type");
			continue;
		}
		if (!kParser.SetToChildByTagName(pXML, "Participant"))
			continue;
		Participants participants;
		do
		{
			readParticipant(kXML, participants);
		} while (kParser.NextSibling(pXML) && kXML.SkipToNextVal());
		kParser.SetToParent(pXML);
		for (Participants::const_iterator itAgent = participants.begin();
				itAgent != participants.end(); ++itAgent)
		{
			for (Participants::const_iterator itTarget = participants.begin();
					itTarget != participants.end(); ++itTarget)
			{
				if (itAgent->second.side != itTarget->second.side)
				{
					m_warUtilities[LeaderPair(itAgent->first, itTarget->first)]
							+= itAgent->second.iWarUtility;
				}
			}
		}
	} while (kParser.NextSibling(pXML) && kXML.SkipToNextVal());
}

int MultiversalConflictData::warUtility(LeaderHeadTypes eAgentLeader, LeaderHeadTypes eTargetLeader) const
{
	UtilityMap::const_iterator it = m_warUtilities.find(LeaderPair(eAgentLeader, eTargetLeader));
	if (it == m_warUtilities.end())
		return 0;
	// Cap after summing independent conflicts so XML ordering cannot affect the result.
	if (it->second > MAX_LORE_UTILITY)
		return MAX_LORE_UTILITY;
	if (it->second < -MAX_LORE_UTILITY)
		return -MAX_LORE_UTILITY;
	return (int)it->second;
}
