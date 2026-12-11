#pragma once
#ifndef MULTIVERSAL_CONFLICT_DATA_H
#define MULTIVERSAL_CONFLICT_DATA_H

class CvXMLLoadUtility;

// Character identities and sides shared by every Loop with this XML.
class MultiversalConflictData
{
public:
	void readXML(CvXMLLoadUtility& kXML);
	int warUtility(LeaderHeadTypes eAgentLeader, LeaderHeadTypes eTargetLeader) const;
private:
	typedef std::pair<LeaderHeadTypes, LeaderHeadTypes> LeaderPair;
	typedef std::map<LeaderPair, __int64> UtilityMap;
	UtilityMap m_warUtilities;
};

#endif
