#include "CvGameCoreDLL.h"
#include "CvXMLStructs.h"
#include "CvXMLLoadUtility.h"
#include <cstring>
#include "CvInfo_Tech.h"
#include "CvInfo_RandomEvent.h"
#include "CvInfo_Unit.h"

// XANA: 10-31-2026 Validate preference key categories (ChatGPT)
namespace
{
	// XANA: 12-07-2026 Validate optional preference owners (ChatGPT)
	template<class EnumType>
	int findPreferenceInfoID(CvString const& szType, int iCandidate, int iInfoCount)
	{
		if (iCandidate < 0)
			return -1;
		if (iCandidate >= iInfoCount)
		{
			FAssertMsg(false, "Preference type index is outside its info category");
			return -1;
		}
		char const* szCanonicalType = GC.getInfo(static_cast<EnumType>(iCandidate)).getType();
		if (szCanonicalType == NULL || std::strcmp(szCanonicalType, szType.c_str()) != 0)
		{
			FAssertMsg(false, "Preference type belongs to a different info category");
			return -1;
		}
		return iCandidate;
	}

	template<class EnumType>
	bool readPreferenceInfoID(CvXMLLoadUtility* pXML, int& iResult,
		char const* szTag, int iInfoCount)
	{
		iResult = -1;
		CvString szType;
		if (!pXML->GetChildXmlValByName(szType, szTag))
			return false;
		iResult = findPreferenceInfoID<EnumType>(szType,
			GC.getInfoTypeForString(szType.c_str()), iInfoCount);
		return iResult >= 0;
	}

	template<class EnumType>
	void readOptionalPreferenceOwner(CvXMLLoadUtility* pXML, int& iOwner,
		char const* szTag, int iInfoCount)
	{
		CvString szType;
		if (pXML->GetChildXmlValByName(szType, szTag, "") && !szType.empty())
		{
			int const iCandidate = (szType.compare("NONE") == 0 ? -1 : pXML->FindInInfoClass(szType));
			iOwner = findPreferenceInfoID<EnumType>(szType, iCandidate, iInfoCount);
		}
	}
	// XANA: 12-07-2026 Validate optional preference owners (ChatGPT)
}
// XANA: 10-31-2026 Validate preference key categories (ChatGPT)

// XANA: 12-07-2026 Validate optional preference owners (ChatGPT)
void readPreferenceOwners(CvXMLLoadUtility* pXML, int& iLeader, int& iCivilization,
	char const* szLeaderTag, char const* szCivilizationTag)
{
	readOptionalPreferenceOwner<LeaderHeadTypes>(pXML, iLeader, szLeaderTag, GC.getNumLeaderHeadInfos());
	readOptionalPreferenceOwner<CivilizationTypes>(pXML, iCivilization, szCivilizationTag,
		GC.getNumCivilizationInfos());
}
// XANA: 12-07-2026 Validate optional preference owners (ChatGPT)


// XANA: 04-26-2025 Favorite Technologies for Advanced Civ
int TechPreferenceData::getTechType() const
{
	return iTech;
}

int TechPreferenceData::getTechValueModifierPercent() const
{
	return iTechValueModifierPercent;
}

bool TechPreferenceData::isPreferredChoice() const
{
	return bPreferredChoice;
}

bool TechPreferenceData::isNotPreferredChoice() const
{
	return bNotPreferredChoice;
}

bool TechPreferenceData::read(CvXMLLoadUtility* pXML)
{
	// Caller already positioned the XML cursor on this preference record.
	if (!readPreferenceInfoID<TechTypes>(pXML, iTech, "TechType", GC.getNumTechInfos()))
		return false;
	pXML->GetChildXmlValByName(&iTechValueModifierPercent, "iTechValueModifierPercent", 0);
	pXML->GetChildXmlValByName(&bPreferredChoice, "bPreferredChoice", false, false);
	pXML->GetChildXmlValByName(&bNotPreferredChoice, "bNotPreferredChoice", false, false);
	return true;
}
// XANA: 04-26-2025 Favorite Technologies for Advanced Civ


// XANA: 09-05-2026 Event Preferences for AI Decision-Making Process
int EventPreferenceData::getEventType() const
{
	return iEvent;
}

int EventPreferenceData::getEventValueModifierPercent() const
{
	return iEventValueModifierPercent;
}

bool EventPreferenceData::isPreferredChoice() const
{
	return bPreferredChoice;
}

bool EventPreferenceData::isNotPreferredChoice() const
{
	return bNotPreferredChoice;
}

bool EventPreferenceData::read(CvXMLLoadUtility* pXML)
{
	// Caller already positioned the XML cursor on this preference record.
	if (!readPreferenceInfoID<EventTypes>(pXML, iEvent, "Event", GC.getNumEventInfos()))
		return false;
	pXML->GetChildXmlValByName(&iEventValueModifierPercent, "iEventValueModifierPercent", 0);
	pXML->GetChildXmlValByName(&bPreferredChoice, "bPreferredChoice", false, false);
	pXML->GetChildXmlValByName(&bNotPreferredChoice, "bNotPreferredChoice", false, false);
	return true;
}
// XANA: 09-05-2026 Event Preferences for AI Decision-Making Process


// XANA: 06-07-2025 Leader-Specific Favorite Unit Combat Type
int UnitCombatPreferenceData::getUnitCombatType() const
{
	return iUnitCombat;
}

int UnitCombatPreferenceData::getUnitValueModifierPercent() const
{
	return iUnitValueModifierPercent;
}

bool UnitCombatPreferenceData::isPreferredChoice() const
{
	return bPreferredChoice;
}

bool UnitCombatPreferenceData::isNotPreferredChoice() const
{
	return bNotPreferredChoice;
}

bool UnitCombatPreferenceData::read(CvXMLLoadUtility* pXML)
{
	// Caller already positioned the XML cursor on this preference record.
	if (!readPreferenceInfoID<UnitCombatTypes>(pXML, iUnitCombat, "UnitCombatType", GC.getNumUnitCombatInfos()))
		return false;
	pXML->GetChildXmlValByName(&iUnitValueModifierPercent, "iUnitValueModifierPercent", 0);
	pXML->GetChildXmlValByName(&bPreferredChoice, "bPreferredChoice", false, false);
	pXML->GetChildXmlValByName(&bNotPreferredChoice, "bNotPreferredChoice", false, false);
	return true;
}

int UnitClassPreferenceData::getUnitClassType() const
{
	return iUnitClass;
}

int UnitClassPreferenceData::getUnitValueModifierPercent() const
{
	return iUnitValueModifierPercent;
}

bool UnitClassPreferenceData::isPreferredChoice() const
{
	return bPreferredChoice;
}

bool UnitClassPreferenceData::isNotPreferredChoice() const
{
	return bNotPreferredChoice;
}

bool UnitClassPreferenceData::read(CvXMLLoadUtility* pXML)
{
	// Caller already positioned the XML cursor on this preference record.
	if (!readPreferenceInfoID<UnitClassTypes>(pXML, iUnitClass, "UnitClassType", GC.getNumUnitClassInfos()))
		return false;
	pXML->GetChildXmlValByName(&iUnitValueModifierPercent, "iUnitValueModifierPercent", 0);
	pXML->GetChildXmlValByName(&bPreferredChoice, "bPreferredChoice", false, false);
	pXML->GetChildXmlValByName(&bNotPreferredChoice, "bNotPreferredChoice", false, false);
	return true;
}

int UnitPreferenceData::getUnitType() const
{
	return iUnit;
}

int UnitPreferenceData::getUnitValueModifierPercent() const
{
	return iUnitValueModifierPercent;
}

bool UnitPreferenceData::isPreferredChoice() const
{
	return bPreferredChoice;
}

bool UnitPreferenceData::isNotPreferredChoice() const
{
	return bNotPreferredChoice;
}

bool UnitPreferenceData::read(CvXMLLoadUtility* pXML)
{
	// Caller already positioned the XML cursor on this preference record.
	if (!readPreferenceInfoID<UnitTypes>(pXML, iUnit, "UnitType", GC.getNumUnitInfos()))
		return false;
	pXML->GetChildXmlValByName(&iUnitValueModifierPercent, "iUnitValueModifierPercent", 0);
	pXML->GetChildXmlValByName(&bPreferredChoice, "bPreferredChoice", false, false);
	pXML->GetChildXmlValByName(&bNotPreferredChoice, "bNotPreferredChoice", false, false);
	return true;
}
// XANA: 06-07-2025 Leader-Specific Favorite Unit Combat Type
