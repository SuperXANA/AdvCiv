// mlp.portal: New implementation file; see comments in header.

#include "CvGameCoreDLL.h"
#include "CvInfo_Portal.h"
#include "CvXMLLoadUtility.h"

namespace
{
	/*	Reads (type string, int) pairs under szRootTagName into a vector indexed
		by the enum values of the type strings. The vector remains empty if
		there are no pairs or only pairs with a value of 0. */
	void readWeights(CvXMLLoadUtility& kXML, std::vector<int>& kWeights,
		TCHAR const* szRootTagName, int iLength)
	{
		kWeights.clear();
		if (iLength <= 0)
			return;
		int* piTmp = NULL;
		kXML.SetVariableListTagPair(&piTmp, szRootTagName, iLength);
		if (piTmp == NULL)
			return;
		kWeights.assign(piTmp, piTmp + iLength);
		SAFE_DELETE_ARRAY(piTmp);
	}
}


bool CvPortalWorldInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML))
		return false;
	FAssert(get(FluctuationMin) <= get(FluctuationMax));
	FAssert(get(FluctuationMin) > -100);
	FAssert(get(FluctuationStep) >= 0);
	FAssertBounds(0, 1001, get(ArrivalProb));
	FAssertBounds(0, 101, get(RaidPercent));
	FAssertBounds(0, 101, get(FindProb));
	FAssertBounds(0, 101, get(FindRecruitPercent));
	FAssert(get(FindGoldMin) <= get(FindGoldMax));
	{
		CvString szTextVal;
		pXML->GetChildXmlValByName(szTextVal, "PrereqTradeTech", "");
		m_eTradeTech = (szTextVal.empty() ? NO_TECH :
				(TechTypes)GC.getInfoTypeForString(szTextVal));
	}
	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(), "RemoteCities"))
	{
		CvString* paszTmp = NULL;
		int iSize = 0;
		pXML->SetStringList(&paszTmp, &iSize);
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
		m_aszRemoteCities.clear();
		for (int i = 0; i < iSize; i++)
			m_aszRemoteCities.push_back(paszTmp[i]);
		SAFE_DELETE_ARRAY(paszTmp);
	}
	readWeights(*pXML, m_aiRecruitWeight, "Recruits", GC.getNumUnitClassInfos());
	readWeights(*pXML, m_aiRaiderWeight, "Raiders", GC.getNumUnitClassInfos());
	return true;
}


CvWString CvPortalWorldInfo::getRemoteCityName(int iIndex) const
{
	if (iIndex < 0 || iIndex >= getNumRemoteCities())
		return getDescription(); // Fall back on the name of the world
	return gDLL->getText(m_aszRemoteCities[iIndex]);
}


bool CvPortalLeaderInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML))
		return false;
	FAssert(get(StartPortals) >= 0);
	{
		CvString szTextVal;
		pXML->GetChildXmlValByName(szTextVal, "LeaderType");
		m_eLeader = (LeaderHeadTypes)GC.getInfoTypeForString(szTextVal);
	}
	readWeights(*pXML, m_aiWorldWeight, "PortalWorlds", GC.getNumPortalWorldInfos());
	return true;
}
