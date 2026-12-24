// advc.003x: Cut from CvInfos.cpp

#include "CvGameCoreDLL.h"
#include "CvXMLLoadUtility.h"


CvCivilizationInfo::CvCivilizationInfo() :
m_iDefaultPlayerColor(NO_PLAYERCOLOR),
m_eArtStyleType(NO_ARTSTYLE),
m_iUnitArtStyleType(NO_UNIT_ARTSTYLE),
m_iNumCityNames(0),
m_iNumLeaders(0),
m_iSelectionSoundScriptId(0),
m_iActionSoundScriptId(0),
m_iDerivativeCiv(NO_CIVILIZATION),
m_bPlayable(false),
m_bAIPlayable(false),
m_piCivilizationBuildings(NULL),
m_piCivilizationUnits(NULL),
m_piCivilizationFreeUnitsClass(NULL),
m_piCivilizationInitialCivics(NULL),
m_pbLeaders(NULL),
m_pbCivilizationFreeBuildingClass(NULL),
m_pbCivilizationFreeTechs(NULL),
m_pbCivilizationDisableTechs(NULL),
m_paszCityNames(NULL)
{}

CvCivilizationInfo::~CvCivilizationInfo()
{
	SAFE_DELETE_ARRAY(m_piCivilizationBuildings);
	SAFE_DELETE_ARRAY(m_piCivilizationUnits);
	SAFE_DELETE_ARRAY(m_piCivilizationFreeUnitsClass);
	SAFE_DELETE_ARRAY(m_piCivilizationInitialCivics);
	SAFE_DELETE_ARRAY(m_pbLeaders);
	SAFE_DELETE_ARRAY(m_pbCivilizationFreeBuildingClass);
	SAFE_DELETE_ARRAY(m_pbCivilizationFreeTechs);
	SAFE_DELETE_ARRAY(m_pbCivilizationDisableTechs);
	SAFE_DELETE_ARRAY(m_paszCityNames);
}

void CvCivilizationInfo::reset()
{
	base_t::reset();

	m_aszAdjective.clear();
	m_aszShortDescription.clear();
}

int CvCivilizationInfo::getDerivativeCiv() const
{
	return m_iDerivativeCiv;
}

int CvCivilizationInfo::getDefaultPlayerColor() const
{
	return m_iDefaultPlayerColor;
}

int CvCivilizationInfo::getUnitArtStyleType() const
{
	return m_iUnitArtStyleType;
}

int CvCivilizationInfo::getNumCityNames() const
{
	return m_iNumCityNames;
}

int CvCivilizationInfo::getNumLeaders() const
{
	return m_iNumLeaders;
}

int CvCivilizationInfo::getSelectionSoundScriptId() const
{
	return m_iSelectionSoundScriptId;
}

int CvCivilizationInfo::getActionSoundScriptId() const
{
	return m_iActionSoundScriptId;
}

bool CvCivilizationInfo::isAIPlayable() const
{
	return m_bAIPlayable;
}

bool CvCivilizationInfo::isPlayable() const
{
	return m_bPlayable;
}

const wchar* CvCivilizationInfo::getShortDescription(uint uiForm)
{
	while(m_aszShortDescription.size() <= uiForm)
	{
		m_aszShortDescription.push_back(gDLL->getObjectText(m_szShortDescriptionKey,
			m_aszShortDescription.size()));
	}
	return m_aszShortDescription[uiForm];
}

const wchar* CvCivilizationInfo::getShortDescriptionKey() const
{
	return m_szShortDescriptionKey;
}

const wchar* CvCivilizationInfo::getAdjective(uint uiForm)
{
	while(m_aszAdjective.size() <= uiForm)
		m_aszAdjective.push_back(gDLL->getObjectText(m_szAdjectiveKey, m_aszAdjective.size()));

	return m_aszAdjective[uiForm];
}

const wchar* CvCivilizationInfo::getAdjectiveKey() const
{
	return m_szAdjectiveKey;
}

const TCHAR* CvCivilizationInfo::getFlagTexture() const
{
	return ARTFILEMGR.getCivilizationArtInfo(getArtDefineTag())->getPath();
}

const TCHAR* CvCivilizationInfo::getArtDefineTag() const
{
	return m_szArtDefineTag;
}

BuildingTypes CvCivilizationInfo::getCivilizationBuildings(int i) const
{
	FAssertBounds(0, GC.getNumBuildingClassInfos(), i);
	return m_piCivilizationBuildings ? (BuildingTypes)m_piCivilizationBuildings[i] : NO_BUILDING; // advc.003t
}

UnitTypes CvCivilizationInfo::getCivilizationUnits(int i) const
{
	FAssertBounds(0, GC.getNumUnitClassInfos(), i);
	return m_piCivilizationUnits ? (UnitTypes)m_piCivilizationUnits[i] : NO_UNIT; // advc.003t
}

int CvCivilizationInfo::getCivilizationFreeUnitsClass(int i) const
{
	FAssertBounds(0, GC.getNumUnitClassInfos(), i);
	return m_piCivilizationFreeUnitsClass ? m_piCivilizationFreeUnitsClass[i] : NO_UNITCLASS; // advc.003t
}

int CvCivilizationInfo::getCivilizationInitialCivics(int i) const
{
	FAssertBounds(0, GC.getNumCivicOptionInfos(), i);
	return m_piCivilizationInitialCivics ? m_piCivilizationInitialCivics[i] : NO_CIVIC; // advc.003t
}

bool CvCivilizationInfo::isLeaders(int i) const
{
	FAssertBounds(0, GC.getNumLeaderHeadInfos(), i);
	return m_pbLeaders ? m_pbLeaders[i] : false;
}

bool CvCivilizationInfo::isCivilizationFreeBuildingClass(int i) const
{
	FAssertBounds(0, GC.getNumBuildingClassInfos(), i);
	return m_pbCivilizationFreeBuildingClass ? m_pbCivilizationFreeBuildingClass[i] : false;
}

bool CvCivilizationInfo::isCivilizationFreeTechs(int i) const
{
	FAssertBounds(0, GC.getNumTechInfos(), i);
	return m_pbCivilizationFreeTechs ? m_pbCivilizationFreeTechs[i] : false;
}

bool CvCivilizationInfo::isCivilizationDisableTechs(int i) const
{
	FAssertBounds(0, GC.getNumTechInfos(), i);
	return m_pbCivilizationDisableTechs ? m_pbCivilizationDisableTechs[i] : false;
}

const CvArtInfoCivilization* CvCivilizationInfo::getArtInfo() const
{
	return ARTFILEMGR.getCivilizationArtInfo(getArtDefineTag());
}

const TCHAR* CvCivilizationInfo::getButton() const
{
	return getArtInfo()->getButton();
}

std::string CvCivilizationInfo::getCityNames(int i) const
{
	FAssertMsg(i < getNumCityNames(), "Index out of bounds");
	FAssertMsg(i > -1, "Index out of bounds");
	return m_paszCityNames[i];
}

#if ENABLE_XML_FILE_CACHE
void CvCivilizationInfo::read(FDataStreamBase* stream)
{
	base_t::read(stream);
	uint uiFlag=0;
	stream->Read(&uiFlag);

	stream->Read(&m_iDefaultPlayerColor);
	stream->Read((int*)&m_eArtStyleType);
	stream->Read(&m_iUnitArtStyleType); // FlavorUnits by Impaler[WrG]
	stream->Read(&m_iNumCityNames);
	stream->Read(&m_iNumLeaders);
	stream->Read(&m_iSelectionSoundScriptId);
	stream->Read(&m_iActionSoundScriptId);
	stream->Read(&m_iDerivativeCiv);
	stream->Read(&m_bAIPlayable);
	stream->Read(&m_bPlayable);
	stream->ReadString(m_szArtDefineTag);
	stream->ReadString(m_szShortDescriptionKey);
	stream->ReadString(m_szAdjectiveKey);
	SAFE_DELETE_ARRAY(m_piCivilizationBuildings);
	m_piCivilizationBuildings = new int[GC.getNumBuildingClassInfos()];
	stream->Read(GC.getNumBuildingClassInfos(), m_piCivilizationBuildings);
	SAFE_DELETE_ARRAY(m_piCivilizationUnits);
	m_piCivilizationUnits = new int[GC.getNumUnitClassInfos()];
	stream->Read(GC.getNumUnitClassInfos(), m_piCivilizationUnits);
	SAFE_DELETE_ARRAY(m_piCivilizationFreeUnitsClass);
	m_piCivilizationFreeUnitsClass = new int[GC.getNumUnitClassInfos()];
	stream->Read(GC.getNumUnitClassInfos(), m_piCivilizationFreeUnitsClass);
	SAFE_DELETE_ARRAY(m_piCivilizationInitialCivics);
	m_piCivilizationInitialCivics = new int[GC.getNumCivicOptionInfos()];
	stream->Read(GC.getNumCivicOptionInfos(), m_piCivilizationInitialCivics);
	SAFE_DELETE_ARRAY(m_pbLeaders);
	m_pbLeaders = new bool[GC.getNumLeaderHeadInfos()];
	stream->Read(GC.getNumLeaderHeadInfos(), m_pbLeaders);
	SAFE_DELETE_ARRAY(m_pbCivilizationFreeBuildingClass);
	m_pbCivilizationFreeBuildingClass = new bool[GC.getNumBuildingClassInfos()];
	stream->Read(GC.getNumBuildingClassInfos(), m_pbCivilizationFreeBuildingClass);
	SAFE_DELETE_ARRAY(m_pbCivilizationFreeTechs);
	m_pbCivilizationFreeTechs = new bool[GC.getNumTechInfos()];
	stream->Read(GC.getNumTechInfos(), m_pbCivilizationFreeTechs);
	SAFE_DELETE_ARRAY(m_pbCivilizationDisableTechs);
	m_pbCivilizationDisableTechs = new bool[GC.getNumTechInfos()];
	stream->Read(GC.getNumTechInfos(), m_pbCivilizationDisableTechs);
	SAFE_DELETE_ARRAY(m_paszCityNames);
	m_paszCityNames = new CvString[m_iNumCityNames];
	stream->ReadString(m_iNumCityNames, m_paszCityNames);
}

void CvCivilizationInfo::write(FDataStreamBase* stream)
{
	base_t::write(stream);
	uint uiFlag=0;
	stream->Write(uiFlag);

	stream->Write(m_iDefaultPlayerColor);
	stream->Write(m_eArtStyleType);
	stream->Write(m_iUnitArtStyleType);
	stream->Write(m_iNumCityNames);
	stream->Write(m_iNumLeaders);
	stream->Write(m_iSelectionSoundScriptId);
	stream->Write(m_iActionSoundScriptId);
	stream->Write(m_iDerivativeCiv);
	stream->Write(m_bAIPlayable);
	stream->Write(m_bPlayable);
	stream->WriteString(m_szArtDefineTag);
	stream->WriteString(m_szShortDescriptionKey);
	stream->WriteString(m_szAdjectiveKey);
	stream->Write(GC.getNumBuildingClassInfos(), m_piCivilizationBuildings);
	stream->Write(GC.getNumUnitClassInfos(), m_piCivilizationUnits);
	stream->Write(GC.getNumUnitClassInfos(), m_piCivilizationFreeUnitsClass);
	stream->Write(GC.getNumCivicOptionInfos(), m_piCivilizationInitialCivics);
	stream->Write(GC.getNumLeaderHeadInfos(), m_pbLeaders);
	stream->Write(GC.getNumBuildingClassInfos(), m_pbCivilizationFreeBuildingClass);
	stream->Write(GC.getNumTechInfos(), m_pbCivilizationFreeTechs);
	stream->Write(GC.getNumTechInfos(), m_pbCivilizationDisableTechs);
	stream->WriteString(m_iNumCityNames, m_paszCityNames);
}
#endif

bool CvCivilizationInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML))
		return false;

	// Get the Text from Text/Civ4GameTextXML.xml
	pXML->GetChildXmlValByName(m_szShortDescriptionKey, "ShortDescription");
	pXML->GetChildXmlValByName(m_szAdjectiveKey, "Adjective");

	pXML->SetInfoIDFromChildXmlVal(m_iDefaultPlayerColor, "DefaultPlayerColor");

	pXML->GetChildXmlValByName(m_szArtDefineTag, "ArtDefineTag");

	pXML->SetGlobalTypeFromChildXmlVal((int&)m_eArtStyleType, "ArtStyleType");
	{
		CvString szTextVal;
		pXML->GetChildXmlValByName(szTextVal, "UnitArtStyleType",
				""); // advc.006b: Barbarians and Minor Civs don't have one
		m_iUnitArtStyleType = pXML->FindInInfoClass(szTextVal);
		pXML->GetChildXmlValByName(szTextVal, "CivilizationSelectionSound");
		m_iSelectionSoundScriptId = (szTextVal.GetLength() > 0) ? gDLL->getAudioTagIndex(szTextVal.GetCString(), AUDIOTAG_3DSCRIPT) : -1;
		pXML->GetChildXmlValByName(szTextVal, "CivilizationActionSound");
		m_iActionSoundScriptId = (szTextVal.GetLength() > 0) ? gDLL->getAudioTagIndex(szTextVal.GetCString(), AUDIOTAG_3DSCRIPT) : -1;
	}
	pXML->GetChildXmlValByName(&m_bPlayable, "bPlayable");
	pXML->GetChildXmlValByName(&m_bAIPlayable, "bAIPlayable");
	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(), "Cities"))
	{
		pXML->SetStringList(&m_paszCityNames, &m_iNumCityNames);
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
	}
	// advc: Reduce code duplication
	for (int i = 0; i < 2; i++)
	{
		bool bBuildings = (i == 0);
		if (!gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),
			bBuildings ? "Buildings" : "Units"))
		{
			continue;
		}
		if (pXML->SkipToNextVal())
		{
			int** piUniques;
			if (bBuildings)
			{
				piUniques = &m_piCivilizationBuildings;
				pXML->InitBuildingDefaults(piUniques);
			}
			else
			{
				piUniques = &m_piCivilizationUnits;
				pXML->InitUnitDefaults(piUniques);
			}
			int iNumSibs = gDLL->getXMLIFace()->GetNumChildren(pXML->GetXML());
			if (iNumSibs > 0 && gDLL->getXMLIFace()->SetToChild(pXML->GetXML()))
			{
				FAssert(iNumSibs <= (bBuildings ? GC.getNumBuildingClassInfos() : GC.getNumUnitClassInfos()));
				char szClassVal[256]; // holds the text value of the relevant classinfo
				CvString szTextVal;
				for (int j = 0; j < iNumSibs; j++)
				{
					if (pXML->GetChildXmlVal(szClassVal))
					{
						int iClassIndex = pXML->FindInInfoClass(szClassVal);
						if (iClassIndex > -1)
						{
							pXML->GetNextXmlVal(szTextVal);
							(*piUniques)[iClassIndex] = pXML->FindInInfoClass(szTextVal);
						}
						else FAssert(iClassIndex > -1);
						gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
					}
					if (!gDLL->getXMLIFace()->NextSibling(pXML->GetXML()))
						break;
				}
				gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
			}
		}
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
	}

	pXML->SetVariableListTagPair(&m_piCivilizationFreeUnitsClass, "FreeUnitClasses", GC.getNumUnitClassInfos());
	pXML->SetVariableListTagPair(&m_pbCivilizationFreeBuildingClass, "FreeBuildingClasses", GC.getNumBuildingClassInfos());
	pXML->SetVariableListTagPair(&m_pbCivilizationFreeTechs, "FreeTechs", GC.getNumTechInfos());
	pXML->SetVariableListTagPair(&m_pbCivilizationDisableTechs, "DisableTechs", GC.getNumTechInfos());

	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),"InitialCivics"))
	{
		if (pXML->SkipToNextVal())
		{
			int iNumSibs = gDLL->getXMLIFace()->GetNumChildren(pXML->GetXML());
			pXML->InitList(&m_piCivilizationInitialCivics, GC.getNumCivicOptionInfos());
			if (iNumSibs > 0)
			{
				CvString szTextVal;
				if (pXML->GetChildXmlVal(szTextVal))
				{
					FAssert(iNumSibs <= GC.getNumCivicOptionInfos());
					for (int j = 0; j < iNumSibs; j++)
					{
						m_piCivilizationInitialCivics[j] = pXML->FindInInfoClass(szTextVal);
						if (!pXML->GetNextXmlVal(szTextVal))
							break;
					}
					gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
				}
			}
		}
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
	}

	pXML->SetVariableListTagPair(&m_pbLeaders, "Leaders", GC.getNumLeaderHeadInfos());
	CvString szTextVal;
	pXML->GetChildXmlValByName(szTextVal, "CivilizationSelectionSound");

	return true;
}

bool CvCivilizationInfo::readPass2(CvXMLLoadUtility* pXML)
{
	pXML->SetInfoIDFromChildXmlVal(m_iDerivativeCiv, "DerivativeCiv");
	return true;
}

// <advc.xmldefault>
namespace
{
	template<typename T>
	void allocCopy(T*& pDst, T* pSrc, int iSize)
	{
		if (pSrc != NULL)
		{
			pDst = new T[iSize];
			memcpy(pDst, pSrc, iSize * sizeof(T));
		}
	}
} // </advc.xmldefault>

// <mlp.personality> Mostly cut from CvLeaderHeadInfo
CvLeaderPersonalityInfo::CvLeaderPersonalityInfo() :
m_pbTraits(NULL), // XANA: 12-24-2026 Personality traits (Claude)
m_bInherited(false),
m_iWonderConstructRand(0),
m_iBaseAttitude(0),
m_iBasePeaceWeight(0),
m_iPeaceWeightRand(0),
m_iWarmongerRespect(0),
m_iEspionageWeight(0),
m_iRefuseToTalkWarThreshold(0),
m_iNoTechTradeThreshold(0),
m_iTechTradeKnownPercent(0),
m_iMaxGoldTradePercent(0),
m_iMaxGoldPerTurnTradePercent(0),
// BETTER_BTS_AI_MOD, Victory Strategy AI, 03/21/10, jdog5000: START
m_iCultureVictoryWeight(0),
m_iSpaceVictoryWeight(0),
m_iConquestVictoryWeight(0),
m_iDominationVictoryWeight(0),
m_iDiplomacyVictoryWeight(0),
// BETTER_BTS_AI_MOD: END
m_iMaxWarRand(0),
m_iMaxWarNearbyPowerRatio(0),
m_iMaxWarDistantPowerRatio(0),
m_iMaxWarMinAdjacentLandPercent(0),
m_iLimitedWarRand(0),
m_iLimitedWarPowerRatio(0),
m_iDogpileWarRand(0),
m_iMakePeaceRand(0),
m_iDeclareWarTradeRand(0),
m_iDemandRebukedSneakProb(0),
m_iDemandRebukedWarProb(0),
m_iRazeCityProb(0),
m_iBuildUnitProb(0),
m_iBaseAttackOddsChange(0),
m_iAttackOddsChangeRand(0),
m_iWorseRankDifferenceAttitudeChange(0),
m_iBetterRankDifferenceAttitudeChange(0),
m_iCloseBordersAttitudeChange(0),
m_iLostWarAttitudeChange(0),
m_iAtWarAttitudeDivisor(0),
m_iAtWarAttitudeChangeLimit(0),
m_iAtPeaceAttitudeDivisor(0),
m_iAtPeaceAttitudeChangeLimit(0),
m_iSameReligionAttitudeChange(0),
m_iSameReligionAttitudeDivisor(0),
m_iSameReligionAttitudeChangeLimit(0),
m_iDifferentReligionAttitudeChange(0),
m_iDifferentReligionAttitudeDivisor(0),
m_iDifferentReligionAttitudeChangeLimit(0),
m_iBonusTradeAttitudeDivisor(0),
m_iBonusTradeAttitudeChangeLimit(0),
m_iOpenBordersAttitudeDivisor(0),
m_iOpenBordersAttitudeChangeLimit(0),
m_iDefensivePactAttitudeDivisor(0),
m_iDefensivePactAttitudeChangeLimit(0),
m_iShareWarAttitudeChange(0),
m_iShareWarAttitudeDivisor(0),
m_iShareWarAttitudeChangeLimit(0),
m_iFavoriteCivicAttitudeChange(0),
m_iFavoriteCivicAttitudeDivisor(0),
m_iFavoriteCivicAttitudeChangeLimit(0),
m_iDemandTributeAttitudeThreshold(NO_ATTITUDE),
m_iNoGiveHelpAttitudeThreshold(NO_ATTITUDE),
m_iTechRefuseAttitudeThreshold(NO_ATTITUDE),
/*	<advc.ctr> The initial values matter when a mod-mod neither sets these
	thresholds individually nor defines LEADER_DEFAULTS (advc.xmldefault). */
m_iCityRefuseAttitudeThreshold(ATTITUDE_CAUTIOUS),
m_iNativeCityRefuseAttitudeThreshold(ATTITUDE_PLEASED), // </advc.ctr>
m_iStrategicBonusRefuseAttitudeThreshold(NO_ATTITUDE),
m_iHappinessBonusRefuseAttitudeThreshold(NO_ATTITUDE),
m_iHealthBonusRefuseAttitudeThreshold(NO_ATTITUDE),
m_iMapRefuseAttitudeThreshold(NO_ATTITUDE),
m_iDeclareWarRefuseAttitudeThreshold(NO_ATTITUDE),
m_iDeclareWarThemRefuseAttitudeThreshold(NO_ATTITUDE),
m_iStopTradingRefuseAttitudeThreshold(NO_ATTITUDE),
m_iStopTradingThemRefuseAttitudeThreshold(NO_ATTITUDE),
m_iAdoptCivicRefuseAttitudeThreshold(NO_ATTITUDE),
m_iConvertReligionRefuseAttitudeThreshold(NO_ATTITUDE),
m_iOpenBordersRefuseAttitudeThreshold(NO_ATTITUDE),
m_iDefensivePactRefuseAttitudeThreshold(NO_ATTITUDE),
m_iPermanentAllianceRefuseAttitudeThreshold(NO_ATTITUDE),
m_iVassalRefuseAttitudeThreshold(NO_ATTITUDE),
m_iVassalPowerModifier(0),
m_iFreedomAppreciation(0),
m_iLoveOfPeace(0),
m_piFlavorValue(NULL),
m_piContactRand(NULL),
m_piContactDelay(NULL),
m_piMemoryDecayRand(NULL),
m_piMemoryAttitudePercent(NULL),
m_piNoWarAttitudeProb(NULL),
m_piUnitAIWeightModifier(NULL),
m_piImprovementWeightModifier(NULL)
{}

/*	advc.xmldefault: For copying the defaults type.
	mlp.personality: Or a named parent; see CvXMLLoadUtility::SetGlobalClassInfo. */
CvLeaderPersonalityInfo::CvLeaderPersonalityInfo(CvLeaderPersonalityInfo const& kOther)
:	m_pbTraits(NULL), // XANA: 12-24-2026 Personality traits (Claude)
	m_bInherited(true)
{
	/*	Better not to memcpy the base class. (It gets default-constructed;
		type and text keys are read from XML in any case.)
		m_iWonderConstructRand is the first data member to be copied;
		all that follow are ints or int arrays - which get re-allocated below. */
	size_t const uiOffset = reinterpret_cast<char const*>(&m_iWonderConstructRand) -
			reinterpret_cast<char const*>(this);
	memcpy(&m_iWonderConstructRand, &kOther.m_iWonderConstructRand,
			sizeof(CvLeaderPersonalityInfo) - uiOffset);
	allocCopy(m_piFlavorValue, kOther.m_piFlavorValue, GC.getNumFlavorTypes());
	allocCopy(m_piContactRand, kOther.m_piContactRand, NUM_CONTACT_TYPES);
	allocCopy(m_piContactDelay, kOther.m_piContactDelay, NUM_CONTACT_TYPES);
	allocCopy(m_piMemoryDecayRand, kOther.m_piMemoryDecayRand, NUM_MEMORY_TYPES);
	allocCopy(m_piMemoryAttitudePercent, kOther.m_piMemoryAttitudePercent, NUM_MEMORY_TYPES);
	allocCopy(m_piNoWarAttitudeProb, kOther.m_piNoWarAttitudeProb, NUM_ATTITUDE_TYPES);
	allocCopy(m_piUnitAIWeightModifier, kOther.m_piUnitAIWeightModifier, NUM_UNITAI_TYPES);
	allocCopy(m_piImprovementWeightModifier, kOther.m_piImprovementWeightModifier, GC.getNumImprovementInfos());
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	// (Not covered by the memcpy above)
	allocCopy(m_pbTraits, kOther.m_pbTraits, GC.getNumTraitInfos());
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
}

CvLeaderPersonalityInfo::~CvLeaderPersonalityInfo()
{
	SAFE_DELETE_ARRAY(m_pbTraits); // XANA: 12-24-2026 Personality traits (Claude)
	SAFE_DELETE_ARRAY(m_piFlavorValue);
	SAFE_DELETE_ARRAY(m_piContactRand);
	SAFE_DELETE_ARRAY(m_piContactDelay);
	SAFE_DELETE_ARRAY(m_piMemoryDecayRand);
	SAFE_DELETE_ARRAY(m_piMemoryAttitudePercent);
	SAFE_DELETE_ARRAY(m_piNoWarAttitudeProb);
	SAFE_DELETE_ARRAY(m_piUnitAIWeightModifier);
	SAFE_DELETE_ARRAY(m_piImprovementWeightModifier);
}

int CvLeaderPersonalityInfo::getFlavorValue(int i) const
{
	FAssertBounds(0, GC.getNumFlavorTypes(), i);
	return m_piFlavorValue ? m_piFlavorValue[i] : 0;
}

int CvLeaderPersonalityInfo::getContactRand(int i) const
{
	FAssertBounds(0, NUM_CONTACT_TYPES, i);
	return m_piContactRand ? m_piContactRand[i] : 0;
}

int CvLeaderPersonalityInfo::getContactDelay(int i) const
{
	FAssertBounds(0, NUM_CONTACT_TYPES, i);
	return m_piContactDelay ? m_piContactDelay[i] : 0;
}

int CvLeaderPersonalityInfo::getMemoryDecayRand(int i) const
{
	FAssertBounds(0, NUM_MEMORY_TYPES, i);
	return m_piMemoryDecayRand ? m_piMemoryDecayRand[i] : -1;
}

int CvLeaderPersonalityInfo::getMemoryAttitudePercent(int i) const
{
	FAssertBounds(0, NUM_MEMORY_TYPES, i);
	return m_piMemoryAttitudePercent ? m_piMemoryAttitudePercent[i] : 0;
}

int CvLeaderPersonalityInfo::getNoWarAttitudeProb(int i) const
{
	FAssertBounds(0, NUM_ATTITUDE_TYPES, i);
	return m_piNoWarAttitudeProb ? m_piNoWarAttitudeProb[i] : 0;
}

int CvLeaderPersonalityInfo::getUnitAIWeightModifier(int i) const
{
	FAssertBounds(0, NUM_UNITAI_TYPES, i);
	return m_piUnitAIWeightModifier ? m_piUnitAIWeightModifier[i] : 0;
}

int CvLeaderPersonalityInfo::getImprovementWeightModifier(int i) const
{
	FAssertBounds(0, GC.getNumImprovementInfos(), i);
	return m_piImprovementWeightModifier ? m_piImprovementWeightModifier[i] : 0;
}

// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
bool CvLeaderPersonalityInfo::hasTrait(int i) const
{
	FAssertBounds(0, GC.getNumTraitInfos(), i);
	return m_pbTraits ? m_pbTraits[i] : false;
}
// XANA: 12-24-2026 Let personality variants override leader traits (Claude)

#if ENABLE_XML_FILE_CACHE
void CvLeaderPersonalityInfo::read(FDataStreamBase* stream)
{
	base_t::read(stream);
	uint uiFlag=0;
	stream->Read(&uiFlag);

	stream->Read(&m_iWonderConstructRand);
	stream->Read(&m_iBaseAttitude);
	stream->Read(&m_iBasePeaceWeight);
	stream->Read(&m_iPeaceWeightRand);
	stream->Read(&m_iWarmongerRespect);
	stream->Read(&m_iEspionageWeight);
	stream->Read(&m_iRefuseToTalkWarThreshold);
	stream->Read(&m_iNoTechTradeThreshold);
	stream->Read(&m_iTechTradeKnownPercent);
	stream->Read(&m_iMaxGoldTradePercent);
	stream->Read(&m_iMaxGoldPerTurnTradePercent);
	// BETTER_BTS_AI_MOD, Victory Strategy AI, 03/21/10, jdog5000: START
	stream->Read(&m_iCultureVictoryWeight);
	stream->Read(&m_iSpaceVictoryWeight);
	stream->Read(&m_iConquestVictoryWeight);
	stream->Read(&m_iDominationVictoryWeight);
	stream->Read(&m_iDiplomacyVictoryWeight);
	// BETTER_BTS_AI_MOD: END
	stream->Read(&m_iMaxWarRand);
	stream->Read(&m_iMaxWarNearbyPowerRatio);
	stream->Read(&m_iMaxWarDistantPowerRatio);
	stream->Read(&m_iMaxWarMinAdjacentLandPercent);
	stream->Read(&m_iLimitedWarRand);
	stream->Read(&m_iLimitedWarPowerRatio);
	stream->Read(&m_iDogpileWarRand);
	stream->Read(&m_iMakePeaceRand);
	stream->Read(&m_iDeclareWarTradeRand);
	stream->Read(&m_iDemandRebukedSneakProb);
	stream->Read(&m_iDemandRebukedWarProb);
	stream->Read(&m_iRazeCityProb);
	stream->Read(&m_iBuildUnitProb);
	stream->Read(&m_iBaseAttackOddsChange);
	stream->Read(&m_iAttackOddsChangeRand);
	stream->Read(&m_iWorseRankDifferenceAttitudeChange);
	stream->Read(&m_iBetterRankDifferenceAttitudeChange);
	stream->Read(&m_iCloseBordersAttitudeChange);
	stream->Read(&m_iLostWarAttitudeChange);
	stream->Read(&m_iAtWarAttitudeDivisor);
	stream->Read(&m_iAtWarAttitudeChangeLimit);
	stream->Read(&m_iAtPeaceAttitudeDivisor);
	stream->Read(&m_iAtPeaceAttitudeChangeLimit);
	stream->Read(&m_iSameReligionAttitudeChange);
	stream->Read(&m_iSameReligionAttitudeDivisor);
	stream->Read(&m_iSameReligionAttitudeChangeLimit);
	stream->Read(&m_iDifferentReligionAttitudeChange);
	stream->Read(&m_iDifferentReligionAttitudeDivisor);
	stream->Read(&m_iDifferentReligionAttitudeChangeLimit);
	stream->Read(&m_iBonusTradeAttitudeDivisor);
	stream->Read(&m_iBonusTradeAttitudeChangeLimit);
	stream->Read(&m_iOpenBordersAttitudeDivisor);
	stream->Read(&m_iOpenBordersAttitudeChangeLimit);
	stream->Read(&m_iDefensivePactAttitudeDivisor);
	stream->Read(&m_iDefensivePactAttitudeChangeLimit);
	stream->Read(&m_iShareWarAttitudeChange);
	stream->Read(&m_iShareWarAttitudeDivisor);
	stream->Read(&m_iShareWarAttitudeChangeLimit);
	stream->Read(&m_iFavoriteCivicAttitudeChange);
	stream->Read(&m_iFavoriteCivicAttitudeDivisor);
	stream->Read(&m_iFavoriteCivicAttitudeChangeLimit);
	stream->Read(&m_iDemandTributeAttitudeThreshold);
	stream->Read(&m_iNoGiveHelpAttitudeThreshold);
	stream->Read(&m_iTechRefuseAttitudeThreshold);
	// <advc.ctr>
	stream->Read(&m_iCityRefuseAttitudeThreshold);
	stream->Read(&m_iNativeCityRefuseAttitudeThreshold); // </advc.ctr>
	stream->Read(&m_iStrategicBonusRefuseAttitudeThreshold);
	stream->Read(&m_iHappinessBonusRefuseAttitudeThreshold);
	stream->Read(&m_iHealthBonusRefuseAttitudeThreshold);
	stream->Read(&m_iMapRefuseAttitudeThreshold);
	stream->Read(&m_iDeclareWarRefuseAttitudeThreshold);
	stream->Read(&m_iDeclareWarThemRefuseAttitudeThreshold);
	stream->Read(&m_iStopTradingRefuseAttitudeThreshold);
	stream->Read(&m_iStopTradingThemRefuseAttitudeThreshold);
	stream->Read(&m_iAdoptCivicRefuseAttitudeThreshold);
	stream->Read(&m_iConvertReligionRefuseAttitudeThreshold);
	stream->Read(&m_iOpenBordersRefuseAttitudeThreshold);
	stream->Read(&m_iDefensivePactRefuseAttitudeThreshold);
	stream->Read(&m_iPermanentAllianceRefuseAttitudeThreshold);
	stream->Read(&m_iVassalRefuseAttitudeThreshold);
	stream->Read(&m_iVassalPowerModifier);
	stream->Read(&m_iFreedomAppreciation);
	stream->Read(&m_iLoveOfPeace); // advc.104
	SAFE_DELETE_ARRAY(m_piFlavorValue);
	m_piFlavorValue = new int[GC.getNumFlavorTypes()];
	stream->Read(GC.getNumFlavorTypes(), m_piFlavorValue);
	SAFE_DELETE_ARRAY(m_piContactRand);
	m_piContactRand = new int[NUM_CONTACT_TYPES];
	stream->Read(NUM_CONTACT_TYPES, m_piContactRand);
	SAFE_DELETE_ARRAY(m_piContactDelay);
	m_piContactDelay = new int[NUM_CONTACT_TYPES];
	stream->Read(NUM_CONTACT_TYPES, m_piContactDelay);
	SAFE_DELETE_ARRAY(m_piMemoryDecayRand);
	m_piMemoryDecayRand = new int[NUM_MEMORY_TYPES];
	stream->Read(NUM_MEMORY_TYPES, m_piMemoryDecayRand);
	SAFE_DELETE_ARRAY(m_piMemoryAttitudePercent);
	m_piMemoryAttitudePercent = new int[NUM_MEMORY_TYPES];
	stream->Read(NUM_MEMORY_TYPES, m_piMemoryAttitudePercent);
	SAFE_DELETE_ARRAY(m_piNoWarAttitudeProb);
	m_piNoWarAttitudeProb = new int[NUM_ATTITUDE_TYPES];
	stream->Read(NUM_ATTITUDE_TYPES, m_piNoWarAttitudeProb);
	SAFE_DELETE_ARRAY(m_piUnitAIWeightModifier);
	m_piUnitAIWeightModifier = new int[NUM_UNITAI_TYPES];
	stream->Read(NUM_UNITAI_TYPES, m_piUnitAIWeightModifier);
	SAFE_DELETE_ARRAY(m_piImprovementWeightModifier);
	m_piImprovementWeightModifier = new int[GC.getNumImprovementInfos()];
	stream->Read(GC.getNumImprovementInfos(), m_piImprovementWeightModifier);
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	SAFE_DELETE_ARRAY(m_pbTraits);
	bool bAnyTrait = false;
	stream->Read(&bAnyTrait);
	if (bAnyTrait)
	{
		m_pbTraits = new bool[GC.getNumTraitInfos()];
		stream->Read(GC.getNumTraitInfos(), m_pbTraits);
	}
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
}

void CvLeaderPersonalityInfo::write(FDataStreamBase* stream)
{
	base_t::write(stream);
	uint uiFlag = 0;
	stream->Write(uiFlag);

	stream->Write(m_iWonderConstructRand);
	stream->Write(m_iBaseAttitude);
	stream->Write(m_iBasePeaceWeight);
	stream->Write(m_iPeaceWeightRand);
	stream->Write(m_iWarmongerRespect);
	stream->Write(m_iEspionageWeight);
	stream->Write(m_iRefuseToTalkWarThreshold);
	stream->Write(m_iNoTechTradeThreshold);
	stream->Write(m_iTechTradeKnownPercent);
	stream->Write(m_iMaxGoldTradePercent);
	stream->Write(m_iMaxGoldPerTurnTradePercent);
	// BETTER_BTS_AI_MOD, Victory Strategy AI, 03/21/10, jdog5000: START
	stream->Write(m_iCultureVictoryWeight);
	stream->Write(m_iSpaceVictoryWeight);
	stream->Write(m_iConquestVictoryWeight);
	stream->Write(m_iDominationVictoryWeight);
	stream->Write(m_iDiplomacyVictoryWeight);
	// BETTER_BTS_AI_MOD: END
	stream->Write(m_iMaxWarRand);
	stream->Write(m_iMaxWarNearbyPowerRatio);
	stream->Write(m_iMaxWarDistantPowerRatio);
	stream->Write(m_iMaxWarMinAdjacentLandPercent);
	stream->Write(m_iLimitedWarRand);
	stream->Write(m_iLimitedWarPowerRatio);
	stream->Write(m_iDogpileWarRand);
	stream->Write(m_iMakePeaceRand);
	stream->Write(m_iDeclareWarTradeRand);
	stream->Write(m_iDemandRebukedSneakProb);
	stream->Write(m_iDemandRebukedWarProb);
	stream->Write(m_iRazeCityProb);
	stream->Write(m_iBuildUnitProb);
	stream->Write(m_iBaseAttackOddsChange);
	stream->Write(m_iAttackOddsChangeRand);
	stream->Write(m_iWorseRankDifferenceAttitudeChange);
	stream->Write(m_iBetterRankDifferenceAttitudeChange);
	stream->Write(m_iCloseBordersAttitudeChange);
	stream->Write(m_iLostWarAttitudeChange);
	stream->Write(m_iAtWarAttitudeDivisor);
	stream->Write(m_iAtWarAttitudeChangeLimit);
	stream->Write(m_iAtPeaceAttitudeDivisor);
	stream->Write(m_iAtPeaceAttitudeChangeLimit);
	stream->Write(m_iSameReligionAttitudeChange);
	stream->Write(m_iSameReligionAttitudeDivisor);
	stream->Write(m_iSameReligionAttitudeChangeLimit);
	stream->Write(m_iDifferentReligionAttitudeChange);
	stream->Write(m_iDifferentReligionAttitudeDivisor);
	stream->Write(m_iDifferentReligionAttitudeChangeLimit);
	stream->Write(m_iBonusTradeAttitudeDivisor);
	stream->Write(m_iBonusTradeAttitudeChangeLimit);
	stream->Write(m_iOpenBordersAttitudeDivisor);
	stream->Write(m_iOpenBordersAttitudeChangeLimit);
	stream->Write(m_iDefensivePactAttitudeDivisor);
	stream->Write(m_iDefensivePactAttitudeChangeLimit);
	stream->Write(m_iShareWarAttitudeChange);
	stream->Write(m_iShareWarAttitudeDivisor);
	stream->Write(m_iShareWarAttitudeChangeLimit);
	stream->Write(m_iFavoriteCivicAttitudeChange);
	stream->Write(m_iFavoriteCivicAttitudeDivisor);
	stream->Write(m_iFavoriteCivicAttitudeChangeLimit);
	stream->Write(m_iDemandTributeAttitudeThreshold);
	stream->Write(m_iNoGiveHelpAttitudeThreshold);
	stream->Write(m_iTechRefuseAttitudeThreshold);
	// <advc.ctr>
	stream->Write(m_iCityRefuseAttitudeThreshold);
	stream->Write(m_iNativeCityRefuseAttitudeThreshold); // </advc.ctr>
	stream->Write(m_iStrategicBonusRefuseAttitudeThreshold);
	stream->Write(m_iHappinessBonusRefuseAttitudeThreshold);
	stream->Write(m_iHealthBonusRefuseAttitudeThreshold);
	stream->Write(m_iMapRefuseAttitudeThreshold);
	stream->Write(m_iDeclareWarRefuseAttitudeThreshold);
	stream->Write(m_iDeclareWarThemRefuseAttitudeThreshold);
	stream->Write(m_iStopTradingRefuseAttitudeThreshold);
	stream->Write(m_iStopTradingThemRefuseAttitudeThreshold);
	stream->Write(m_iAdoptCivicRefuseAttitudeThreshold);
	stream->Write(m_iConvertReligionRefuseAttitudeThreshold);
	stream->Write(m_iOpenBordersRefuseAttitudeThreshold);
	stream->Write(m_iDefensivePactRefuseAttitudeThreshold);
	stream->Write(m_iPermanentAllianceRefuseAttitudeThreshold);
	stream->Write(m_iVassalRefuseAttitudeThreshold);
	stream->Write(m_iVassalPowerModifier);
	stream->Write(m_iFreedomAppreciation);
	stream->Write(m_iLoveOfPeace); // advc.104
	stream->Write(GC.getNumFlavorTypes(), m_piFlavorValue);
	stream->Write(NUM_CONTACT_TYPES, m_piContactRand);
	stream->Write(NUM_CONTACT_TYPES, m_piContactDelay);
	stream->Write(NUM_MEMORY_TYPES, m_piMemoryDecayRand);
	stream->Write(NUM_MEMORY_TYPES, m_piMemoryAttitudePercent);
	stream->Write(NUM_ATTITUDE_TYPES, m_piNoWarAttitudeProb);
	stream->Write(NUM_UNITAI_TYPES, m_piUnitAIWeightModifier);
	stream->Write(GC.getNumImprovementInfos(), m_piImprovementWeightModifier);
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	bool const bAnyTrait = isAnyTrait();
	stream->Write(bAnyTrait);
	if (bAnyTrait)
		stream->Write(GC.getNumTraitInfos(), m_pbTraits);
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
}
#endif

bool CvLeaderPersonalityInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML))
		return false;
	CvXMLLoadUtility& kXML = *pXML;
	/*	(The ParentPersonality element has already been handled by
		CvXMLLoadUtility::SetGlobalClassInfo - through the copy-ctor.) */

	readInt(kXML, m_iWonderConstructRand, "iWonderConstructRand");
	readInt(kXML, m_iBaseAttitude, "iBaseAttitude");
	readInt(kXML, m_iBasePeaceWeight, "iBasePeaceWeight");
	readInt(kXML, m_iPeaceWeightRand, "iPeaceWeightRand");
	readInt(kXML, m_iWarmongerRespect, "iWarmongerRespect");
	readInt(kXML, m_iEspionageWeight, "iEspionageWeight");
	readInt(kXML, m_iRefuseToTalkWarThreshold, "iRefuseToTalkWarThreshold");
	readInt(kXML, m_iNoTechTradeThreshold, "iNoTechTradeThreshold");
	readInt(kXML, m_iTechTradeKnownPercent, "iTechTradeKnownPercent");
	readInt(kXML, m_iMaxGoldTradePercent, "iMaxGoldTradePercent");
	readInt(kXML, m_iMaxGoldPerTurnTradePercent, "iMaxGoldPerTurnTradePercent");
	// BETTER_BTS_AI_MOD, Victory Strategy AI, 03/21/10, jdog5000: START
	/*	advc: Default value changed from 0 to 30, and XML schema now also
		optional in XML schema. Also set by advc.default, but I want this
		to be optional even for mod-mods that don't use advc.default. */
	readInt(kXML, m_iCultureVictoryWeight, "iCultureVictoryWeight", 30);
	readInt(kXML, m_iSpaceVictoryWeight, "iSpaceVictoryWeight", 30);
	readInt(kXML, m_iConquestVictoryWeight, "iConquestVictoryWeight", 30);
	readInt(kXML, m_iDominationVictoryWeight, "iDominationVictoryWeight", 30);
	readInt(kXML, m_iDiplomacyVictoryWeight, "iDiplomacyVictoryWeight", 30);
	// BETTER_BTS_AI_MOD: END
	readInt(kXML, m_iMaxWarRand, "iMaxWarRand");
	readInt(kXML, m_iMaxWarNearbyPowerRatio, "iMaxWarNearbyPowerRatio");
	readInt(kXML, m_iMaxWarDistantPowerRatio, "iMaxWarDistantPowerRatio");
	readInt(kXML, m_iMaxWarMinAdjacentLandPercent, "iMaxWarMinAdjacentLandPercent");
	readInt(kXML, m_iLimitedWarRand, "iLimitedWarRand");
	readInt(kXML, m_iLimitedWarPowerRatio, "iLimitedWarPowerRatio");
	readInt(kXML, m_iDogpileWarRand, "iDogpileWarRand");
	readInt(kXML, m_iMakePeaceRand, "iMakePeaceRand");
	readInt(kXML, m_iDeclareWarTradeRand, "iDeclareWarTradeRand");
	readInt(kXML, m_iDemandRebukedSneakProb, "iDemandRebukedSneakProb");
	readInt(kXML, m_iDemandRebukedWarProb, "iDemandRebukedWarProb");
	readInt(kXML, m_iRazeCityProb, "iRazeCityProb");
	readInt(kXML, m_iBuildUnitProb, "iBuildUnitProb");
	readInt(kXML, m_iBaseAttackOddsChange, "iBaseAttackOddsChange");
	readInt(kXML, m_iAttackOddsChangeRand, "iAttackOddsChangeRand");
	readInt(kXML, m_iWorseRankDifferenceAttitudeChange, "iWorseRankDifferenceAttitudeChange");
	readInt(kXML, m_iBetterRankDifferenceAttitudeChange, "iBetterRankDifferenceAttitudeChange");
	readInt(kXML, m_iCloseBordersAttitudeChange, "iCloseBordersAttitudeChange");
	readInt(kXML, m_iLostWarAttitudeChange, "iLostWarAttitudeChange");
	readInt(kXML, m_iAtWarAttitudeDivisor, "iAtWarAttitudeDivisor");
	readInt(kXML, m_iAtWarAttitudeChangeLimit, "iAtWarAttitudeChangeLimit");
	readInt(kXML, m_iAtPeaceAttitudeDivisor, "iAtPeaceAttitudeDivisor");
	readInt(kXML, m_iAtPeaceAttitudeChangeLimit, "iAtPeaceAttitudeChangeLimit");
	readInt(kXML, m_iSameReligionAttitudeChange, "iSameReligionAttitudeChange");
	readInt(kXML, m_iSameReligionAttitudeDivisor, "iSameReligionAttitudeDivisor");
	readInt(kXML, m_iSameReligionAttitudeChangeLimit, "iSameReligionAttitudeChangeLimit");
	readInt(kXML, m_iDifferentReligionAttitudeChange, "iDifferentReligionAttitudeChange");
	readInt(kXML, m_iDifferentReligionAttitudeDivisor, "iDifferentReligionAttitudeDivisor");
	readInt(kXML, m_iDifferentReligionAttitudeChangeLimit, "iDifferentReligionAttitudeChangeLimit");
	readInt(kXML, m_iBonusTradeAttitudeDivisor, "iBonusTradeAttitudeDivisor");
	readInt(kXML, m_iBonusTradeAttitudeChangeLimit, "iBonusTradeAttitudeChangeLimit");
	readInt(kXML, m_iOpenBordersAttitudeDivisor, "iOpenBordersAttitudeDivisor");
	readInt(kXML, m_iOpenBordersAttitudeChangeLimit, "iOpenBordersAttitudeChangeLimit");
	readInt(kXML, m_iDefensivePactAttitudeDivisor, "iDefensivePactAttitudeDivisor");
	readInt(kXML, m_iDefensivePactAttitudeChangeLimit, "iDefensivePactAttitudeChangeLimit");
	readInt(kXML, m_iShareWarAttitudeChange, "iShareWarAttitudeChange");
	readInt(kXML, m_iShareWarAttitudeDivisor, "iShareWarAttitudeDivisor");
	readInt(kXML, m_iShareWarAttitudeChangeLimit, "iShareWarAttitudeChangeLimit");
	readInt(kXML, m_iFavoriteCivicAttitudeChange, "iFavoriteCivicAttitudeChange");
	readInt(kXML, m_iFavoriteCivicAttitudeDivisor, "iFavoriteCivicAttitudeDivisor");
	readInt(kXML, m_iFavoriteCivicAttitudeChangeLimit, "iFavoriteCivicAttitudeChangeLimit");
	readInt(kXML, m_iVassalPowerModifier, "iVassalPowerModifier");
	readInt(kXML, m_iFreedomAppreciation, "iFreedomAppreciation");
	readInt(kXML, m_iLoveOfPeace, "iLoveOfPeace", 0); // advc.104
	FAssertMsg(m_iLoveOfPeace >= 0, "Should use WarUtilityAspect::Bellicosity instead"); // advc.104

	/*	advc.xmldefault: Rewrote the loading of attitude thresholds
		so that missing elements are tolerated if the attitude threshold
		was already set by the copy-constructor. */
	readAttitude(kXML, m_iDemandTributeAttitudeThreshold,
			"DemandTributeAttitudeThreshold");
	readAttitude(kXML, m_iNoGiveHelpAttitudeThreshold,
			"NoGiveHelpAttitudeThreshold");
	readAttitude(kXML, m_iTechRefuseAttitudeThreshold,
			"TechRefuseAttitudeThreshold");
	// <advc.ctr>
	readAttitude(kXML, m_iCityRefuseAttitudeThreshold,
			"CityRefuseAttitudeThreshold");
	readAttitude(kXML, m_iNativeCityRefuseAttitudeThreshold,
			"NativeCityRefuseAttitudeThreshold");
	// </advc.ctr>
	readAttitude(kXML, m_iStrategicBonusRefuseAttitudeThreshold,
			"StrategicBonusRefuseAttitudeThreshold");
	readAttitude(kXML, m_iHappinessBonusRefuseAttitudeThreshold,
			"HappinessBonusRefuseAttitudeThreshold");
	readAttitude(kXML, m_iHealthBonusRefuseAttitudeThreshold,
			"HealthBonusRefuseAttitudeThreshold");
	readAttitude(kXML, m_iMapRefuseAttitudeThreshold,
			"MapRefuseAttitudeThreshold");
	readAttitude(kXML, m_iDeclareWarRefuseAttitudeThreshold,
			"DeclareWarRefuseAttitudeThreshold");
	readAttitude(kXML, m_iDeclareWarThemRefuseAttitudeThreshold,
			"DeclareWarThemRefuseAttitudeThreshold");
	readAttitude(kXML, m_iStopTradingRefuseAttitudeThreshold,
			"StopTradingRefuseAttitudeThreshold");
	readAttitude(kXML, m_iStopTradingThemRefuseAttitudeThreshold,
			"StopTradingThemRefuseAttitudeThreshold");
	readAttitude(kXML, m_iAdoptCivicRefuseAttitudeThreshold,
			"AdoptCivicRefuseAttitudeThreshold");
	readAttitude(kXML, m_iConvertReligionRefuseAttitudeThreshold,
			"ConvertReligionRefuseAttitudeThreshold");
	readAttitude(kXML, m_iOpenBordersRefuseAttitudeThreshold,
			"OpenBordersRefuseAttitudeThreshold");
	readAttitude(kXML, m_iDefensivePactRefuseAttitudeThreshold,
			"DefensivePactRefuseAttitudeThreshold");
	readAttitude(kXML, m_iPermanentAllianceRefuseAttitudeThreshold,
			"PermanentAllianceRefuseAttitudeThreshold");
	readAttitude(kXML, m_iVassalRefuseAttitudeThreshold,
			"VassalRefuseAttitudeThreshold");

	pXML->SetVariableListTagPair(&m_piFlavorValue, "Flavors", GC.getNumFlavorTypes());
	pXML->SetVariableListTagPair(&m_piContactRand, "ContactRands", NUM_CONTACT_TYPES);
	pXML->SetVariableListTagPair(&m_piContactDelay, "ContactDelays", NUM_CONTACT_TYPES);
	pXML->SetVariableListTagPair(&m_piMemoryDecayRand, "MemoryDecays", NUM_MEMORY_TYPES);
	pXML->SetVariableListTagPair(&m_piMemoryAttitudePercent, "MemoryAttitudePercents", NUM_MEMORY_TYPES);
	pXML->SetVariableListTagPair(&m_piNoWarAttitudeProb, "NoWarAttitudeProbs", NUM_ATTITUDE_TYPES);
	pXML->SetVariableListTagPair(&m_piUnitAIWeightModifier, "UnitAIWeightModifiers", NUM_UNITAI_TYPES);
	pXML->SetVariableListTagPair(&m_piImprovementWeightModifier, "ImprovementWeightModifiers", GC.getNumImprovementInfos());
	readTraits(kXML); // XANA: 12-24-2026 Personality traits (Claude)
	// <advc.xmldefault>
	#ifdef FASSERT_ENABLE
	if (!isDefaultsType())
	{
		// XANA: 12-07-2026 Validate optional personality contact arrays (ChatGPT)
		// ContactDelays can be present when ContactRands is absent.
		if (m_piContactRand != NULL)
		{
			FOR_EACH_ENUM(Contact)
				FAssert(m_piContactRand[eLoopContact] >= 0);
		}
		// XANA: 12-07-2026 Validate optional personality contact arrays (ChatGPT)
		FAssert(m_piMemoryAttitudePercent == NULL || m_piMemoryAttitudePercent[MEMORY_TRADED_TECH_TO_US] != -1);
	}
	#endif // </advc.xmldefault>
	return true;
}

/*	advc.xmldefault: If the element isn't found, keep the data set by the
	copy-ctor. (mlp.personality: Had only done that for nonzero data,
	but, when inheriting from a named parent, 0 should be inherited too.) */
void CvLeaderPersonalityInfo::readInt(CvXMLLoadUtility& kXML, int& r,
	TCHAR const* szName, int iDefault) const
{
	if (m_bInherited)
		iDefault = r;
	kXML.GetChildXmlValByName(&r, szName, iDefault);
}

/*	Attitude thresholds have always been optional in the DLL (unless
	the defaults type had set them to ATTITUDE_FURIOUS, i.e. to 0). */
void CvLeaderPersonalityInfo::readAttitude(CvXMLLoadUtility& kXML, int& r,
	TCHAR const* szName) const
{
	CvString szTextVal;
	kXML.GetChildXmlValByName(szTextVal, szName, "");
	if (!szTextVal.IsEmpty())
		r = CvXMLLoadUtility::FindInInfoClass(szTextVal);
} // </mlp.personality>

// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
/*	Traits are optional. Unlike the other lists, they don't get merged with
	an inherited list (cf. the Personalities in CvLeaderHeadInfo::read): Once
	an element lists any trait, only the traits that it sets to 1 count; if it
	sets none to 1, then the traits of the leader are back in effect. No (or
	an empty) Traits element leaves the inherited traits alone. */
void CvLeaderPersonalityInfo::readTraits(CvXMLLoadUtility& kXML)
{
	int const iTraits = GC.getNumTraitInfos();
	std::vector<bool> abTraits(iTraits, false);
	int iEntries = 0;
	{	// (No two tag pair iterators should exist in the same scope)
		CvXMLLoadUtility::XMLTagPairIterator<bool> it(kXML, "Traits");
		CvString szKey;
		for (std::pair<int,bool> ibPair = it.next(&szKey); ibPair.first != -1;
			ibPair = it.next(&szKey))
		{
			// The global type map shares numeric indices between info classes.
			TCHAR const* szType = (ibPair.first >= 0 && ibPair.first < iTraits) ?
					GC.getInfo(static_cast<TraitTypes>(ibPair.first)).getType() : NULL;
			if (szType == NULL || szKey.compare(szType) != 0)
			{
				char szMessage[1024];
				sprintf(szMessage, "%s: Traits need to be TRAIT types.\n"
						"Current XML file is: %s", m_szType.c_str(),
						GC.getCurrentXMLFile().GetCString());
				CvXMLLoadUtility::reportError(szMessage);
				continue;
			}
			abTraits[ibPair.first] = ibPair.second;
			iEntries++;
		}
	}
	if (isDefaultsType())
	{
		/*	Would get copied into (almost) all personalities. (A defaults type
			could even have copied traits from a named parent.) */
		if (iEntries > 0)
		{
			char szMessage[1024];
			sprintf(szMessage, "%s: The defaults type can't set Traits.\n"
					"Current XML file is: %s", m_szType.c_str(),
					GC.getCurrentXMLFile().GetCString());
			CvXMLLoadUtility::reportError(szMessage);
		}
		SAFE_DELETE_ARRAY(m_pbTraits);
		return;
	}
	if (iEntries <= 0)
		return;
	// Replace - don't merge with - a list copied from the parent
	SAFE_DELETE_ARRAY(m_pbTraits);
	for (int i = 0; i < iTraits; i++)
	{
		if (!abTraits[i])
			continue;
		if (m_pbTraits == NULL) // Remains NULL if no trait is set
		{
			m_pbTraits = new bool[iTraits];
			for (int j = 0; j < iTraits; j++)
				m_pbTraits[j] = false;
		}
		m_pbTraits[i] = true;
	}
}
// XANA: 12-24-2026 Let personality variants override leader traits (Claude)

CvLeaderHeadInfo::CvLeaderHeadInfo() :
m_eFavoriteCivic(NO_CIVIC),
m_eFavoriteReligion(NO_RELIGION),
m_pbTraits(NULL),
m_piDiploPeaceIntroMusicScriptIds(NULL),
m_piDiploPeaceMusicScriptIds(NULL),
m_piDiploWarIntroMusicScriptIds(NULL),
m_piDiploWarMusicScriptIds(NULL)
{}

/*	advc.xmldefault: For copying the defaults type.
	mlp.personality: No longer through memcpy - which mustn't be used on
	the personality lists (nor, strictly speaking, on the art tag). */
CvLeaderHeadInfo::CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther)
:	m_eFavoriteCivic(kOther.m_eFavoriteCivic),
	m_eFavoriteReligion(kOther.m_eFavoriteReligion),
	m_szArtDefineTag(kOther.m_szArtDefineTag),
	m_pbTraits(NULL),
	m_piDiploPeaceIntroMusicScriptIds(NULL),
	m_piDiploPeaceMusicScriptIds(NULL),
	m_piDiploWarIntroMusicScriptIds(NULL),
	m_piDiploWarMusicScriptIds(NULL),
	m_aeiPersonalities(kOther.m_aeiPersonalities),
	m_aeiRandomPersonalityLeaders(kOther.m_aeiRandomPersonalityLeaders)
{
	allocCopy(m_pbTraits, kOther.m_pbTraits, GC.getNumTraitInfos());
	allocCopy(m_piDiploPeaceIntroMusicScriptIds, kOther.m_piDiploPeaceIntroMusicScriptIds, GC.getNumEraInfos());
	allocCopy(m_piDiploPeaceMusicScriptIds, kOther.m_piDiploPeaceMusicScriptIds, GC.getNumEraInfos());
	allocCopy(m_piDiploWarIntroMusicScriptIds, kOther.m_piDiploWarIntroMusicScriptIds, GC.getNumEraInfos());
	allocCopy(m_piDiploWarMusicScriptIds, kOther.m_piDiploWarMusicScriptIds, GC.getNumEraInfos());
}

CvLeaderHeadInfo::~CvLeaderHeadInfo()
{
	SAFE_DELETE_ARRAY(m_pbTraits);
	SAFE_DELETE_ARRAY(m_piDiploPeaceIntroMusicScriptIds);
	SAFE_DELETE_ARRAY(m_piDiploPeaceMusicScriptIds);
	SAFE_DELETE_ARRAY(m_piDiploWarIntroMusicScriptIds);
	SAFE_DELETE_ARRAY(m_piDiploWarMusicScriptIds);
}

// <mlp.personality>
LeaderPersonalityTypes CvLeaderHeadInfo::getPersonality(int i) const
{
	FAssertBounds(0, getNumPersonalities(), i);
	return m_aeiPersonalities[i].first;
}

int CvLeaderHeadInfo::getPersonalityWeight(int i) const
{
	FAssertBounds(0, getNumPersonalities(), i);
	return m_aeiPersonalities[i].second;
}

LeaderPersonalityTypes CvLeaderHeadInfo::getDefaultPersonality() const
{
	if (m_aeiPersonalities.empty())
		return NO_LEADERPERSONALITY;
	// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
	/*	A weight of 0 means that the variant doesn't get rolled, only
		assigned through Python (e.g. by an event). Not a proper default. */
	for (size_t i = 0; i < m_aeiPersonalities.size(); i++)
	{
		if (m_aeiPersonalities[i].second > 0)
			return m_aeiPersonalities[i].first;
	}
	// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
	return m_aeiPersonalities[0].first;
}

bool CvLeaderHeadInfo::isPersonality(LeaderPersonalityTypes ePersonality) const
{
	for (size_t i = 0; i < m_aeiPersonalities.size(); i++)
	{
		if (m_aeiPersonalities[i].first == ePersonality)
			return true;
	}
	return false;
}

LeaderHeadTypes CvLeaderHeadInfo::getRandomPersonalityLeader(int i) const
{
	FAssertBounds(0, getNumRandomPersonalityLeaders(), i);
	return m_aeiRandomPersonalityLeaders[i].first;
}

int CvLeaderHeadInfo::getRandomPersonalityLeaderWeight(int i) const
{
	FAssertBounds(0, getNumRandomPersonalityLeaders(), i);
	return m_aeiRandomPersonalityLeaders[i].second;
} // </mlp.personality>

const TCHAR* CvLeaderHeadInfo::getButton() const
{
	const CvArtInfoLeaderhead * pLeaderheadArtInfo;
	pLeaderheadArtInfo = getArtInfo();
	if (pLeaderheadArtInfo != NULL)
		return pLeaderheadArtInfo->getButton();

	else return NULL;
}

const TCHAR* CvLeaderHeadInfo::getArtDefineTag() const
{
	return m_szArtDefineTag;
}

bool CvLeaderHeadInfo::hasTrait(int i) const
{
	FAssertBounds(0, GC.getNumTraitInfos(), i);
	return m_pbTraits ? m_pbTraits[i] : false;
}

int CvLeaderHeadInfo::getDiploPeaceIntroMusicScriptIds(int i) const
{
	FAssertBounds(0, GC.getNumEraInfos(), i);
	return m_piDiploPeaceIntroMusicScriptIds ? m_piDiploPeaceIntroMusicScriptIds[i]
			// advc.003t: CvLeaderHeadInfo::read sets the music script ids to 0 by default, so 0 works.
			: 0;
}

int CvLeaderHeadInfo::getDiploPeaceMusicScriptIds(int i) const
{
	FAssertBounds(0, GC.getNumEraInfos(), i);
	return m_piDiploPeaceMusicScriptIds ? m_piDiploPeaceMusicScriptIds[i] : 0; // advc.003t
}

int CvLeaderHeadInfo::getDiploWarIntroMusicScriptIds(int i) const
{
	FAssertBounds(0, GC.getNumEraInfos(), i);
	return m_piDiploWarIntroMusicScriptIds ? m_piDiploWarIntroMusicScriptIds[i] : 0; // advc.003t
}

int CvLeaderHeadInfo::getDiploWarMusicScriptIds(int i) const
{
	FAssertBounds(0, GC.getNumEraInfos(), i);
	return m_piDiploWarMusicScriptIds ? m_piDiploWarMusicScriptIds[i] : 0; // advc.003t
}

const TCHAR* CvLeaderHeadInfo::getLeaderHead() const
{
	const CvArtInfoLeaderhead * pLeaderheadArtInfo;
	pLeaderheadArtInfo = getArtInfo();
	if (pLeaderheadArtInfo != NULL)
		return pLeaderheadArtInfo->getNIF();

	return NULL;
}

#if ENABLE_XML_FILE_CACHE
void CvLeaderHeadInfo::read(FDataStreamBase* stream)
{
	base_t::read(stream);
	uint uiFlag=0;
	stream->Read(&uiFlag);

	stream->Read((int*)&m_eFavoriteCivic);
	stream->Read((int*)&m_eFavoriteReligion);
	stream->ReadString(m_szArtDefineTag);
	SAFE_DELETE_ARRAY(m_pbTraits);
	m_pbTraits = new bool[GC.getNumTraitInfos()];
	stream->Read(GC.getNumTraitInfos(), m_pbTraits);
	SAFE_DELETE_ARRAY(m_piDiploPeaceIntroMusicScriptIds);
	m_piDiploPeaceIntroMusicScriptIds = new int[GC.getNumEraInfos()];
	stream->Read(GC.getNumEraInfos(), m_piDiploPeaceIntroMusicScriptIds);
	SAFE_DELETE_ARRAY(m_piDiploPeaceMusicScriptIds);
	m_piDiploPeaceMusicScriptIds = new int[GC.getNumEraInfos()];
	stream->Read(GC.getNumEraInfos(), m_piDiploPeaceMusicScriptIds);
	SAFE_DELETE_ARRAY(m_piDiploWarIntroMusicScriptIds);
	m_piDiploWarIntroMusicScriptIds = new int[GC.getNumEraInfos()];
	stream->Read(GC.getNumEraInfos(), m_piDiploWarIntroMusicScriptIds);
	SAFE_DELETE_ARRAY(m_piDiploWarMusicScriptIds);
	m_piDiploWarMusicScriptIds = new int[GC.getNumEraInfos()];
	stream->Read(GC.getNumEraInfos(), m_piDiploWarMusicScriptIds);
	// <mlp.personality>
	{
		int iSize;
		stream->Read(&iSize);
		m_aeiPersonalities.resize(iSize);
		for (int i = 0; i < iSize; i++)
		{
			stream->Read((int*)&m_aeiPersonalities[i].first);
			stream->Read(&m_aeiPersonalities[i].second);
		}
		stream->Read(&iSize);
		m_aeiRandomPersonalityLeaders.resize(iSize);
		for (int i = 0; i < iSize; i++)
		{
			stream->Read((int*)&m_aeiRandomPersonalityLeaders[i].first);
			stream->Read(&m_aeiRandomPersonalityLeaders[i].second);
		}
	} // </mlp.personality>
}

void CvLeaderHeadInfo::write(FDataStreamBase* stream)
{
	base_t::write(stream);
	uint uiFlag = 0;
	stream->Write(uiFlag);

	stream->Write(m_eFavoriteCivic);
	stream->Write(m_eFavoriteReligion);
	stream->WriteString(m_szArtDefineTag);
	stream->Write(GC.getNumTraitInfos(), m_pbTraits);
	stream->Write(GC.getNumEraInfos(), m_piDiploPeaceIntroMusicScriptIds);
	stream->Write(GC.getNumEraInfos(), m_piDiploPeaceMusicScriptIds);
	stream->Write(GC.getNumEraInfos(), m_piDiploWarIntroMusicScriptIds);
	stream->Write(GC.getNumEraInfos(), m_piDiploWarMusicScriptIds);
	// <mlp.personality>
	stream->Write(getNumPersonalities());
	for (int i = 0; i < getNumPersonalities(); i++)
	{
		stream->Write(m_aeiPersonalities[i].first);
		stream->Write(m_aeiPersonalities[i].second);
	}
	stream->Write(getNumRandomPersonalityLeaders());
	for (int i = 0; i < getNumRandomPersonalityLeaders(); i++)
	{
		stream->Write(m_aeiRandomPersonalityLeaders[i].first);
		stream->Write(m_aeiRandomPersonalityLeaders[i].second);
	} // </mlp.personality>
}
#endif

const CvArtInfoLeaderhead* CvLeaderHeadInfo::getArtInfo() const
{
	return ARTFILEMGR.getLeaderheadArtInfo( getArtDefineTag());
}

bool CvLeaderHeadInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML))
		return false;

	pXML->GetChildXmlValByName(m_szArtDefineTag, "ArtDefineTag",
			// advc.xmldefault:
			m_szArtDefineTag.empty() ? NULL : m_szArtDefineTag.c_str());
	// <mlp.personality>
	{
		std::vector<std::pair<LeaderPersonalityTypes,int> > aeiPersonalities;
		{	// (No two tag pair iterators should exist in the same scope)
			CvXMLLoadUtility::XMLTagPairIterator<int> it(*pXML, "Personalities");
			CvString szKey;
			for (std::pair<int,int> iiPair = it.next(&szKey); iiPair.first != -1;
				iiPair = it.next(&szKey))
			{
				// The global type map shares numeric indices between info classes.
				TCHAR const* szType = (iiPair.first >= 0 &&
						iiPair.first < GC.getNumLeaderPersonalityInfos()) ?
						GC.getInfo(static_cast<LeaderPersonalityTypes>(iiPair.first)).getType() : NULL;
				// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
				// (An iWeight of 0 is fine: listed, but never rolled.)
				if (szType == NULL || szKey.compare(szType) != 0 ||
					iiPair.second < 0)
				{
					char szMessage[1024];
					sprintf(szMessage, "%s: Personalities need to be "
							"LEADERPERSONALITY types with an iWeight of 0 or more.\n"
							"Current XML file is: %s", m_szType.c_str(),
							GC.getCurrentXMLFile().GetCString());
					CvXMLLoadUtility::reportError(szMessage);
					continue;
				}
				// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
				aeiPersonalities.push_back(std::make_pair(
						static_cast<LeaderPersonalityTypes>(iiPair.first),
						iiPair.second));
			}
		}
		// Replace - don't merge with - a list copied from the defaults type
		if (!aeiPersonalities.empty())
			m_aeiPersonalities.swap(aeiPersonalities);
		if (m_aeiPersonalities.empty() && !isDefaultsType())
		{
			char szMessage[1024];
			sprintf(szMessage, "%s doesn't list any Personalities. Every leader "
					"needs at least one.\nCurrent XML file is: %s",
					m_szType.c_str(), GC.getCurrentXMLFile().GetCString());
			CvXMLLoadUtility::reportError(szMessage);
			// So that the game can at least be started
			if (GC.getNumLeaderPersonalityInfos() > 0)
			{
				m_aeiPersonalities.push_back(std::make_pair(
						static_cast<LeaderPersonalityTypes>(0), 1));
			}
		}
		// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
		if (!isDefaultsType())
		{
			bool bAnyRollable = false;
			for (size_t i = 0; i < m_aeiPersonalities.size(); i++)
			{
				if (m_aeiPersonalities[i].second > 0)
					bAnyRollable = true;
			}
			if (!bAnyRollable && !m_aeiPersonalities.empty())
			{
				char szMessage[1024];
				sprintf(szMessage, "%s: At least one of the Personalities needs "
						"to have a positive iWeight.\nCurrent XML file is: %s",
						m_szType.c_str(), GC.getCurrentXMLFile().GetCString());
				CvXMLLoadUtility::reportError(szMessage);
			}
		}
		// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
	} // </mlp.personality>
	pXML->SetInfoIDFromChildXmlVal(m_eFavoriteCivic,
			"FavoriteCivic");
	pXML->SetInfoIDFromChildXmlVal(m_eFavoriteReligion,
			"FavoriteReligion");

	pXML->SetVariableListTagPair(&m_pbTraits, "Traits", GC.getNumTraitInfos());
	pXML->SetVariableListTagPairForAudioScripts(&m_piDiploPeaceIntroMusicScriptIds, "DiplomacyIntroMusicPeace", GC.getNumEraInfos());
	pXML->SetVariableListTagPairForAudioScripts(&m_piDiploPeaceMusicScriptIds, "DiplomacyMusicPeace", GC.getNumEraInfos());
	// <advc.xmldefault>
	#ifdef FASSERT_ENABLE
	if (!isDefaultsType() && m_piDiploPeaceMusicScriptIds != NULL)
	{
		FOR_EACH_ENUM(Era)
			FAssert(m_piDiploPeaceMusicScriptIds[eLoopEra] >= 0);
	}
	#endif // </advc.xmldefault>
	pXML->SetVariableListTagPairForAudioScripts(&m_piDiploWarIntroMusicScriptIds, "DiplomacyIntroMusicWar", GC.getNumEraInfos());
	pXML->SetVariableListTagPairForAudioScripts(&m_piDiploWarMusicScriptIds, "DiplomacyMusicWar", GC.getNumEraInfos());

	// XANA: 12-08-2026 Stage the winning random personality leader list (ChatGPT)
	// Keep this record's raw keys until forward references can be resolved.
	// An omitted or empty list leaves Random Personalities unrestricted.
	m_aeiRandomPersonalityLeaders.clear();
	m_asziRandomPersonalityLeaders.clear();
	FXml* pNode = pXML->GetXML();
	CvDLLXmlIFaceBase& kXML = *gDLL->getXMLIFace();
	if (kXML.SetToChildByTagName(pNode, "RandomPersonalityLeaders"))
	{
		if (kXML.SetToChild(pNode))
		{
			while (pXML->SkipToNextVal())
			{
				CvString szLeader;
				int iWeight = 0;
				if (pXML->GetChildXmlValByName(szLeader, "LeaderType", "") &&
					pXML->GetChildXmlValByName(&iWeight, "iWeight", 0))
				{
					m_asziRandomPersonalityLeaders.push_back(std::make_pair(szLeader, iWeight));
				}
				if (!kXML.NextSibling(pNode))
					break;
			}
			kXML.SetToParent(pNode);
		}
		kXML.SetToParent(pNode);
	}
	if (!m_asziRandomPersonalityLeaders.empty())
		m_szRandomPersonalityLeadersFile = GC.getCurrentXMLFile();
	// XANA: 12-08-2026 Stage the winning random personality leader list (ChatGPT)
	return true;
}

/*	mlp.personality: The leaders listed here can be defined further down in
	the XML file, so this can't happen in the first pass. */
// XANA: 12-08-2026 Resolve random personality leaders once after registration (ChatGPT)
bool CvLeaderHeadInfo::readPass2(CvXMLLoadUtility*)
{
	// The loader can revisit this final object through multiple XML records.
	// Resolve its staged list on the first visit only.
	for (size_t i = 0; i < m_asziRandomPersonalityLeaders.size(); i++)
	{
		CvString const& szKey = m_asziRandomPersonalityLeaders[i].first;
		if (szKey.empty() || szKey == "NONE")
			continue;
		int const iLeader = GC.getInfoTypeForString(szKey, true);
		int const iWeight = m_asziRandomPersonalityLeaders[i].second;
		TCHAR const* szType = (iLeader >= 0 && iLeader < GC.getNumLeaderHeadInfos()) ?
				GC.getInfo(static_cast<LeaderHeadTypes>(iLeader)).getType() : NULL;
		if (szType == NULL || szKey.compare(szType) != 0 || iWeight < 0)
		{
			CvString const szMessage = CvString::format("%s: RandomPersonalityLeaders entry %s "
					"needs a LEADER type with a non-negative iWeight.\nCurrent XML file is: %s",
					m_szType.c_str(), szKey.c_str(), m_szRandomPersonalityLeadersFile.c_str());
			CvXMLLoadUtility::reportError(szMessage.c_str());
			continue;
		}
		if (iWeight > 0)
			m_aeiRandomPersonalityLeaders.push_back(std::make_pair(
					static_cast<LeaderHeadTypes>(iLeader), iWeight));
	}
	m_asziRandomPersonalityLeaders.clear();
	m_szRandomPersonalityLeadersFile.clear();
	return true;
}
// XANA: 12-08-2026 Resolve random personality leaders once after registration (ChatGPT)

CvTraitInfo::CvTraitInfo() :
m_iHealth(0),
m_iHappiness(0),
m_iMaxAnarchy(0),
m_iUpkeepModifier(0),
m_iLevelExperienceModifier(0),
m_iGreatPeopleRateModifier(0),
m_iGreatGeneralRateModifier(0),
m_iDomesticGreatGeneralRateModifier(0),
m_iMaxGlobalBuildingProductionModifier(0),
m_iMaxTeamBuildingProductionModifier(0),
m_iMaxPlayerBuildingProductionModifier(0),
m_paiExtraYieldThreshold(NULL),
m_paiTradeYieldModifier(NULL),
m_paiCommerceChange(NULL),
m_paiCommerceModifier(NULL),
m_pabFreePromotionUnitCombat(NULL),
m_pabFreePromotion(NULL)
{}

CvTraitInfo::~CvTraitInfo()
{
	SAFE_DELETE_ARRAY(m_paiExtraYieldThreshold);
	SAFE_DELETE_ARRAY(m_paiTradeYieldModifier);
	SAFE_DELETE_ARRAY(m_paiCommerceChange);
	SAFE_DELETE_ARRAY(m_paiCommerceModifier);
	SAFE_DELETE_ARRAY(m_pabFreePromotionUnitCombat);
	SAFE_DELETE_ARRAY(m_pabFreePromotion);
}

int CvTraitInfo::getHealth() const
{
	return m_iHealth;
}

int CvTraitInfo::getHappiness() const
{
	return m_iHappiness;
}

int CvTraitInfo::getMaxAnarchy() const
{
	return m_iMaxAnarchy;
}

int CvTraitInfo::getUpkeepModifier() const
{
	return m_iUpkeepModifier;
}

int CvTraitInfo::getLevelExperienceModifier() const
{
	return m_iLevelExperienceModifier;
}

int CvTraitInfo::getGreatPeopleRateModifier() const
{
	return m_iGreatPeopleRateModifier;
}

int CvTraitInfo::getGreatGeneralRateModifier() const
{
	return m_iGreatGeneralRateModifier;
}

int CvTraitInfo::getDomesticGreatGeneralRateModifier() const
{
	return m_iDomesticGreatGeneralRateModifier;
}

int CvTraitInfo::getMaxGlobalBuildingProductionModifier() const
{
	return m_iMaxGlobalBuildingProductionModifier;
}

int CvTraitInfo::getMaxTeamBuildingProductionModifier() const
{
	return m_iMaxTeamBuildingProductionModifier;
}

int CvTraitInfo::getMaxPlayerBuildingProductionModifier() const
{
	return m_iMaxPlayerBuildingProductionModifier;
}

const TCHAR* CvTraitInfo::getShortDescription() const
{
	return m_szShortDescription;
}

void CvTraitInfo::setShortDescription(const TCHAR* szVal)
{
	m_szShortDescription = szVal;
}

// Arrays  // advc.003t: FAssertBounds calls added

int CvTraitInfo::getExtraYieldThreshold(int i) const
{
	FAssertBounds(0, NUM_YIELD_TYPES, i);
	return m_paiExtraYieldThreshold ? m_paiExtraYieldThreshold[i] : 0; // advc.003t
}

int CvTraitInfo::getTradeYieldModifier(int i) const
{
	FAssertBounds(0, NUM_YIELD_TYPES, i);
	return m_paiTradeYieldModifier ? m_paiTradeYieldModifier[i] : 0; // advc.003t
}

int CvTraitInfo::getCommerceChange(int i) const
{
	FAssertBounds(0, NUM_COMMERCE_TYPES, i);
	return m_paiCommerceChange ? m_paiCommerceChange[i] : 0; // advc.003t
}

int CvTraitInfo::getCommerceModifier(int i) const
{
	FAssertBounds(0, NUM_COMMERCE_TYPES, i);
	return m_paiCommerceModifier ? m_paiCommerceModifier[i] : 0; // advc.003t
}

bool CvTraitInfo::isFreePromotion(int i) const // advc.003t: Return type was int
{
	FAssertBounds(0, GC.getNumPromotionInfos(), i);
	return m_pabFreePromotion ? m_pabFreePromotion[i] : false;
}

bool CvTraitInfo::isFreePromotionUnitCombat(int i) const // advc.003t: Return type was int
{
	FAssertBounds(0, GC.getNumUnitCombatInfos(), i);
	return m_pabFreePromotionUnitCombat ? m_pabFreePromotionUnitCombat[i] : false;
}

bool CvTraitInfo::read(CvXMLLoadUtility* pXML)
{
	if (!base_t::read(pXML)) // advc.tag
		return false;
	{
		CvString szTextVal;
		pXML->GetChildXmlValByName(szTextVal, "ShortDescription");
		setShortDescription(szTextVal);
	}
	pXML->GetChildXmlValByName(&m_iHealth, "iHealth");
	pXML->GetChildXmlValByName(&m_iHappiness, "iHappiness");
	pXML->GetChildXmlValByName(&m_iMaxAnarchy, "iMaxAnarchy");
	pXML->GetChildXmlValByName(&m_iUpkeepModifier, "iUpkeepModifier");
	pXML->GetChildXmlValByName(&m_iLevelExperienceModifier, "iLevelExperienceModifier");
	pXML->GetChildXmlValByName(&m_iGreatPeopleRateModifier, "iGreatPeopleRateModifier");
	pXML->GetChildXmlValByName(&m_iGreatGeneralRateModifier, "iGreatGeneralRateModifier");
	pXML->GetChildXmlValByName(&m_iDomesticGreatGeneralRateModifier, "iDomesticGreatGeneralRateModifier");
	pXML->GetChildXmlValByName(&m_iMaxGlobalBuildingProductionModifier, "iMaxGlobalBuildingProductionModifier");
	pXML->GetChildXmlValByName(&m_iMaxTeamBuildingProductionModifier, "iMaxTeamBuildingProductionModifier");
	pXML->GetChildXmlValByName(&m_iMaxPlayerBuildingProductionModifier, "iMaxPlayerBuildingProductionModifier");

	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),
		"ExtraYieldThresholds"))
	{
		pXML->SetYieldArray(&m_paiExtraYieldThreshold);
	}
	else pXML->InitList(&m_paiExtraYieldThreshold, NUM_YIELD_TYPES);
	// <advc.908a>
	pXML->SetYieldList(ExtraYieldNaturalThreshold(), "ExtraYieldNaturalThresholds");
	#ifdef FASSERT_ENABLE
	FOR_EACH_ENUM(Yield)
	{
		FAssert(getExtraYieldNaturalThreshold(eLoopYield) >= 0);
	}
	#endif // </advc.908a>
	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),
		"TradeYieldModifiers"))
	{
		pXML->SetYieldArray(&m_paiTradeYieldModifier);
	}
	else pXML->InitList(&m_paiTradeYieldModifier, NUM_YIELD_TYPES);

	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),
		"CommerceChanges"))
	{
		pXML->SetCommerceArray(&m_paiCommerceChange);
	}
	else pXML->InitList(&m_paiCommerceChange, NUM_COMMERCE_TYPES);

	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),
		"CommerceModifiers"))
	{
		pXML->SetCommerceArray(&m_paiCommerceModifier);
	}
	else pXML->InitList(&m_paiCommerceModifier, NUM_COMMERCE_TYPES);

	pXML->SetVariableListTagPair(&m_pabFreePromotion, "FreePromotions", GC.getNumPromotionInfos());

	pXML->SetVariableListTagPair(&m_pabFreePromotionUnitCombat, "FreePromotionUnitCombats", GC.getNumUnitCombatInfos());

	return true;
}

CvDiplomacyResponse::CvDiplomacyResponse() :
m_iNumDiplomacyText(0),
m_pbCivilizationTypes(NULL),
m_pbLeaderHeadTypes(NULL),
m_pbAttitudeTypes(NULL),
m_pbDiplomacyPowerTypes(NULL),
m_paszDiplomacyText(NULL)
{}

CvDiplomacyResponse::~CvDiplomacyResponse()
{
	SAFE_DELETE_ARRAY(m_pbCivilizationTypes);
	SAFE_DELETE_ARRAY(m_pbLeaderHeadTypes);
	SAFE_DELETE_ARRAY(m_pbAttitudeTypes);
	SAFE_DELETE_ARRAY(m_pbDiplomacyPowerTypes);
	SAFE_DELETE_ARRAY(m_paszDiplomacyText);
}

int CvDiplomacyResponse::getNumDiplomacyText() const
{
	return m_iNumDiplomacyText;
}

/*void CvDiplomacyResponse::setNumDiplomacyText(int i)
{
	m_iNumDiplomacyText = i;
}*/

bool CvDiplomacyResponse::getCivilizationTypes(int i) const
{
	FAssertBounds(0, GC.getNumCivilizationInfos(), i);
	return (m_pbCivilizationTypes != NULL ? m_pbCivilizationTypes[i] : false); // advc.003t
}

/*bool* CvDiplomacyResponse::getCivilizationTypes() const
{
	return m_pbCivilizationTypes;
}*/

/*void CvDiplomacyResponse::setCivilizationTypes(int i, bool bVal)
{
	FAssertMsg(i < GC.getNumCivilizationInfos(), "Index out of bounds");
	FAssertMsg(i > -1, "Index out of bounds");
	m_pbCivilizationTypes[i] = bVal;
}*/

bool CvDiplomacyResponse::getLeaderHeadTypes(int i) const
{
	FAssertBounds(0, GC.getNumLeaderHeadInfos(), i);
	return (m_pbLeaderHeadTypes != NULL ? m_pbLeaderHeadTypes[i] : false); // advc.003t
}

/*bool* CvDiplomacyResponse::getLeaderHeadTypes() const
{
	return m_pbLeaderHeadTypes;
}*/

/*void CvDiplomacyResponse::setLeaderHeadTypes(int i, bool bVal)
{
	FAssertMsg(i < GC.getNumLeaderHeadInfos(), "Index out of bounds");
	FAssertMsg(i > -1, "Index out of bounds");
	m_pbLeaderHeadTypes[i] = bVal;
}*/

bool CvDiplomacyResponse::getAttitudeTypes(int i) const
{
	FAssertBounds(0, NUM_ATTITUDE_TYPES, i);
	return (m_pbAttitudeTypes != NULL ? m_pbAttitudeTypes[i] : false); // advc.003t
}

/*bool* CvDiplomacyResponse::getAttitudeTypes() const
{
	return m_pbAttitudeTypes;
}*/

/*void CvDiplomacyResponse::setAttitudeTypes(int i, bool bVal)
{
	FAssertMsg(i < NUM_ATTITUDE_TYPES, "Index out of bounds");
	FAssertMsg(i > -1, "Index out of bounds");
	m_pbAttitudeTypes[i] = bVal;
}*/

bool CvDiplomacyResponse::getDiplomacyPowerTypes(int i) const
{
	FAssertBounds(0, NUM_DIPLOMACYPOWER_TYPES, i);
	return (m_pbDiplomacyPowerTypes != NULL ? m_pbDiplomacyPowerTypes[i] : false); // advc.003t
}

/*bool* CvDiplomacyResponse::getDiplomacyPowerTypes() const
{
	return m_pbDiplomacyPowerTypes;
}*/

/*void CvDiplomacyResponse::setDiplomacyPowerTypes(int i, bool bVal)
{
	FAssertMsg(i < NUM_DIPLOMACYPOWER_TYPES, "Index out of bounds");
	FAssertMsg(i > -1, "Index out of bounds");
	m_pbDiplomacyPowerTypes[i] = bVal;
}*/

const TCHAR* CvDiplomacyResponse::getDiplomacyText(int i) const
{
	return m_paszDiplomacyText[i];
}

const CvString* CvDiplomacyResponse::getDiplomacyText() const
{
	return m_paszDiplomacyText;
}

void CvDiplomacyResponse::setDiplomacyText(int i, CvString szText)
{
	FAssertBounds(0, getNumDiplomacyText(), i);
	m_paszDiplomacyText[i] = szText;
}

#if ENABLE_XML_FILE_CACHE
void CvDiplomacyResponse::read(FDataStreamBase* stream)
{
	uint uiFlag=0;
	stream->Read(&uiFlag);

	stream->Read(&m_iNumDiplomacyText);
	SAFE_DELETE_ARRAY(m_pbCivilizationTypes);
	m_pbCivilizationTypes = new bool[GC.getNumCivilizationInfos()];
	stream->Read(GC.getNumCivilizationInfos(), m_pbCivilizationTypes);
	SAFE_DELETE_ARRAY(m_pbLeaderHeadTypes);
	m_pbLeaderHeadTypes = new bool[GC.getNumLeaderHeadInfos()];
	stream->Read(GC.getNumLeaderHeadInfos(), m_pbLeaderHeadTypes);
	SAFE_DELETE_ARRAY(m_pbAttitudeTypes);
	m_pbAttitudeTypes = new bool[NUM_ATTITUDE_TYPES];
	stream->Read(NUM_ATTITUDE_TYPES, m_pbAttitudeTypes);
	SAFE_DELETE_ARRAY(m_pbDiplomacyPowerTypes);
	m_pbDiplomacyPowerTypes = new bool[NUM_DIPLOMACYPOWER_TYPES];
	stream->Read(NUM_DIPLOMACYPOWER_TYPES, m_pbDiplomacyPowerTypes);
	SAFE_DELETE_ARRAY(m_paszDiplomacyText);
	m_paszDiplomacyText = new CvString[m_iNumDiplomacyText];
	stream->ReadString(m_iNumDiplomacyText, m_paszDiplomacyText);
}

void CvDiplomacyResponse::write(FDataStreamBase* stream)
{
	uint uiFlag=0;
	stream->Write(uiFlag);

	stream->Write(m_iNumDiplomacyText);
	stream->Write(GC.getNumCivilizationInfos(), m_pbCivilizationTypes);
	stream->Write(GC.getNumLeaderHeadInfos(), m_pbLeaderHeadTypes);
	stream->Write(NUM_ATTITUDE_TYPES, m_pbAttitudeTypes);
	stream->Write(NUM_DIPLOMACYPOWER_TYPES, m_pbDiplomacyPowerTypes);
	stream->WriteString(m_iNumDiplomacyText, m_paszDiplomacyText);
}
#endif

bool CvDiplomacyResponse::read(CvXMLLoadUtility* pXML)
{
	pXML->SetVariableListTagPair(&m_pbCivilizationTypes, "Civilizations", GC.getNumCivilizationInfos());
	pXML->SetVariableListTagPair(&m_pbLeaderHeadTypes, "Leaders", GC.getNumLeaderHeadInfos());
	pXML->SetVariableListTagPair(&m_pbAttitudeTypes, "Attitudes", NUM_ATTITUDE_TYPES);
	pXML->SetVariableListTagPair(&m_pbDiplomacyPowerTypes, "DiplomacyPowers", NUM_DIPLOMACYPOWER_TYPES);
	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(), "DiplomacyText"))
	{
		pXML->SetStringList(&m_paszDiplomacyText, &m_iNumDiplomacyText);
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
	}
	return true;
}

CvDiplomacyInfo::~CvDiplomacyInfo()
{
	// note - Response member vars allocated by CvXmlLoadUtility
	for (std::vector<CvDiplomacyResponse*>::iterator it = m_pResponses.begin(); it != m_pResponses.end(); ++it)
		SAFE_DELETE(*it);
	m_pResponses.clear();
}

CvDiplomacyResponse const& CvDiplomacyInfo::getResponse(int iNum) const
{
	return *m_pResponses[iNum];
}
// <advc.705>
CvDiplomacyResponse& CvDiplomacyInfo::getResponse_(int iNum)
{
	return *m_pResponses[iNum];
} // </advc.705>

int CvDiplomacyInfo::getNumResponses() const
{
	return m_pResponses.size();
}

bool CvDiplomacyInfo::getCivilizationTypes(int i, int j) const
{
	FAssertBounds(0, getNumResponses(), i);
	FAssertBounds(0, GC.getNumCivilizationInfos(), j);
	return m_pResponses[i]->getCivilizationTypes(j);
}

bool CvDiplomacyInfo::getLeaderHeadTypes(int i, int j) const
{
	FAssertBounds(0, getNumResponses(), i);
	FAssertBounds(0, GC.getNumLeaderHeadInfos(), j);
	return m_pResponses[i]->getLeaderHeadTypes(j);
}

bool CvDiplomacyInfo::getAttitudeTypes(int i, int j) const
{
	FAssertBounds(0, getNumResponses(), i);
	FAssertBounds(0, NUM_ATTITUDE_TYPES, j);
	return m_pResponses[i]->getAttitudeTypes(j);
}

bool CvDiplomacyInfo::getDiplomacyPowerTypes(int i, int j) const
{
	FAssertBounds(0, getNumResponses(), i);
	FAssertBounds(0, NUM_DIPLOMACYPOWER_TYPES, j);
	return m_pResponses[i]->getDiplomacyPowerTypes(j);
}

int CvDiplomacyInfo::getNumDiplomacyText(int i) const
{
	FAssertBounds(0, getNumResponses(), i);
	return m_pResponses[i]->getNumDiplomacyText();
}

const TCHAR* CvDiplomacyInfo::getDiplomacyText(int i, int j) const
{
	FAssertBounds(0, getNumResponses(), i);
	FAssertBounds(0, getNumDiplomacyText(i), j);
	return m_pResponses[i]->getDiplomacyText(j);
}

#if ENABLE_XML_FILE_CACHE
void CvDiplomacyInfo::read(FDataStreamBase* stream)
{
	CvInfoBase::read(stream);
	uint uiFlag=0;
	stream->Read(&uiFlag);

	int iNumResponses;
	stream->Read(&iNumResponses);
	for (int uiIndex = 0; uiIndex < iNumResponses; ++uiIndex)
	{
		CvDiplomacyResponse* pResponse = new CvDiplomacyResponse;
		pResponse->read(stream);
		m_pResponses.push_back(pResponse);
	}
}

void CvDiplomacyInfo::write(FDataStreamBase* stream)
{
	CvInfoBase::write(stream);
	uint uiFlag=0;
	stream->Write(uiFlag);

	int iNumResponses = m_pResponses.size();
	stream->Write(iNumResponses);
	for (int uiIndex = 0; uiIndex < iNumResponses; ++uiIndex)
		m_pResponses[uiIndex]->write(stream);
}
#endif
bool CvDiplomacyInfo::read(CvXMLLoadUtility* pXML)
{
	if (!CvInfoBase::read(pXML))
		return false;

	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(),"Responses"))
	{
		int iNewResponses = gDLL->getXMLIFace()->NumOfChildrenByTagName(pXML->GetXML(), "Response");
		// advc.006b: GetChildXmlValByName can't handle comments
		FAssertMsg(iNewResponses > 0, "XML comment inside Responses?");
		gDLL->getXMLIFace()->SetToChild(pXML->GetXML());

		for (int i = 0; i < iNewResponses; i++)
		{
			CvDiplomacyResponse* pNewResponse = new CvDiplomacyResponse;
			pNewResponse->read(pXML);
			m_pResponses.push_back(pNewResponse);

			if (!gDLL->getXMLIFace()->NextSibling(pXML->GetXML()))
				break;
		}
		gDLL->getXMLIFace()->SetToParent(pXML->GetXML());
	}
	gDLL->getXMLIFace()->SetToParent(pXML->GetXML());

	return true;
}
