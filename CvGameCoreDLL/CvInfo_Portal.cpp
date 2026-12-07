// mlp.portal: New implementation file; see comments in header.

#include "CvGameCoreDLL.h"
#include "CvInfo_Portal.h"
#include "CvXMLLoadUtility.h"

namespace
{
	// Global type IDs are only meaningful in their own info class.
	template<typename InfoTypes>
	bool resolvePortalInfo(CvString const& szType, int iLength, InfoTypes& eResult)
	{
		int const iIndex = GC.getInfoTypeForString(szType.c_str(), true);
		if (iIndex < 0 || iIndex >= iLength)
			return false;
		InfoTypes const eIndex = static_cast<InfoTypes>(iIndex);
		TCHAR const* szCanonical = GC.getInfo(eIndex).getType();
		if (szCanonical == NULL || strcmp(szType.c_str(), szCanonical) != 0)
			return false;
		eResult = eIndex;
		return true;
	}

	/*	Reads (type string, int) pairs under szRootTagName into a vector indexed
		by the enum values of the type strings. The vector remains empty if
		there are no pairs or only pairs with a value of 0. */
	template<typename InfoTypes>
	void readWeights(CvXMLLoadUtility& kXML, std::vector<int>& kWeights,
		TCHAR const* szRootTagName, TCHAR const* szKeyTagName, int iLength)
	{
		kWeights.clear();
		if (iLength <= 0)
			return;
		CvDLLXmlIFaceBase& kParser = *gDLL->getXMLIFace();
		FXml* pXml = kXML.GetXML();
		if (!kParser.SetToChildByTagName(pXml, szRootTagName))
			return;
		if (kParser.SetToChild(pXml))
		{
			while (kXML.SkipToNextVal())
			{
				CvString szKey;
				int iWeight = 0;
				InfoTypes eKey = static_cast<InfoTypes>(-1);
				if (kXML.GetChildXmlValByName(szKey, szKeyTagName, "") &&
						resolvePortalInfo(szKey, iLength, eKey) &&
						kXML.GetChildXmlValByName(&iWeight, "iWeight", 0))
				{
					if (iWeight != 0 && kWeights.empty())
						kWeights.assign(iLength, 0);
					if (!kWeights.empty())
						kWeights[eKey] = iWeight;
				}
				else FAssertMsg(false, "Invalid typed Portal Mist weight entry");
				if (!kParser.NextSibling(pXml))
					break;
			}
			kParser.SetToParent(pXml);
		}
		kParser.SetToParent(pXml);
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
	m_eTradeTech = NO_TECH;
	m_bTradeTechValid = true;
	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(), "PrereqTradeTech"))
	{
		CvString szTextVal;
		bool const bRead = pXML->GetXmlVal(szTextVal, "");
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
		m_bTradeTechValid = bRead && (szTextVal.empty() || szTextVal.compare("NONE") == 0 ||
				resolvePortalInfo(szTextVal, GC.getNumTechInfos(), m_eTradeTech));
		FAssertMsg(m_bTradeTechValid, "Invalid Portal Mist trade prerequisite technology");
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
	readWeights<UnitClassTypes>(*pXML, m_aiRecruitWeight, "Recruits",
			"UnitClassType", GC.getNumUnitClassInfos());
	readWeights<UnitClassTypes>(*pXML, m_aiRaiderWeight, "Raiders",
			"UnitClassType", GC.getNumUnitClassInfos());
	return true;
}


CvWString CvPortalWorldInfo::getRemoteCityName(int iIndex) const
{
	if (iIndex < 0 || iIndex >= getNumRemoteCities())
		return getDescription(); // Fall back on the name of the world
	return gDLL->getText(m_aszRemoteCities[iIndex]);
}

// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
char const* CvPortalWorldInfo::getRemoteCityKey(int iIndex) const
{
	if (iIndex < 0 || iIndex >= getNumRemoteCities())
		return "";
	return m_aszRemoteCities[iIndex].c_str();
}

int CvPortalWorldInfo::findRemoteCity(std::string const& szKey) const
{
	if (!szKey.empty())
	{
		for (int i = 0; i < getNumRemoteCities(); i++)
		{
			if (szKey == getRemoteCityKey(i))
				return i;
		}
	}
	return -1;
}
// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>


bool CvPortalLeaderInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML))
		return false;
	FAssert(get(StartPortals) >= 0);
	{
		CvString szTextVal;
		if (!pXML->GetChildXmlValByName(szTextVal, "LeaderType", "") ||
				!resolvePortalInfo(szTextVal, GC.getNumLeaderHeadInfos(), m_eLeader))
		{
			FAssertMsg(false, "Invalid Portal Mist leader type");
			m_eLeader = NO_LEADER;
		}
	}
	readWeights<PortalWorldTypes>(*pXML, m_aiWorldWeight, "PortalWorlds",
			"PortalWorldType", GC.getNumPortalWorldInfos());
	return true;
}
