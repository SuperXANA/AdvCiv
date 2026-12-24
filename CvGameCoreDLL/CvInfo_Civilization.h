#pragma once

#ifndef CV_INFO_CIVILIZATION_H
#define CV_INFO_CIVILIZATION_H

/*  advc.003x: Cut from CvInfos.h.
	CvCivilizationInfo, CvLeaderHeadInfo, CvTraitInfo,
	CvDiplomacyInfo, CvDiplomacyResponse
	Want to precompile these. CvLeaderHeadInfo is frequently needed (by most of
	the AI code - but not only), is large and tags are added rarely. CvCivilization
	still (despite change advc.003w) plays a role in mapping building/ unit classes
	to types. */

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvCivilizationInfo
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
class CvCivilizationInfo : public CvInfoBase
{
	typedef CvInfoBase base_t;
public: // advc: All the const functions are exposed to Python
	CvCivilizationInfo();
	~CvCivilizationInfo();
	void reset(); // override

	int getDerivativeCiv() const;
	DllExport int getDefaultPlayerColor() const;
	ArtStyleTypes getArtStyleType() const { return m_eArtStyleType; }
	int getUnitArtStyleType() const;
	int getNumCityNames() const;
	int getNumLeaders() const;
	int getSelectionSoundScriptId() const;
	int getActionSoundScriptId() const;

	DllExport bool isAIPlayable() const;
	DllExport bool isPlayable() const;

	std::wstring pyGetShortDescription(uint uiForm) { return getShortDescription(uiForm); }
	DllExport const wchar* getShortDescription(uint uiForm = 0);
	const wchar* getShortDescriptionKey() const;
	std::wstring pyGetShortDescriptionKey() { return getShortDescriptionKey(); }

	std::wstring pyGetAdjective(uint uiForm) { return getAdjective(uiForm); }
	DllExport const wchar* getAdjective(uint uiForm = 0);
	const wchar* getAdjectiveKey() const;
	std::wstring pyGetAdjectiveKey() { return getAdjectiveKey(); }

	DllExport const TCHAR* getFlagTexture() const;
	const TCHAR* getArtDefineTag() const;

	// Array access:

	BuildingTypes getCivilizationBuildings(int i) const;
	UnitTypes getCivilizationUnits(int i) const;
	int getCivilizationFreeUnitsClass(int i) const;
	int getCivilizationInitialCivics(int i) const;

	DllExport bool isLeaders(int i) const;
	bool isCivilizationFreeBuildingClass(int i) const;
	bool isCivilizationFreeTechs(int i) const;
	bool isCivilizationDisableTechs(int i) const;

	std::string getCityNames(int i) const;

	const CvArtInfoCivilization* getArtInfo() const; // (not exposed to Python)
	const TCHAR* getButton() const;

	bool read(CvXMLLoadUtility* pXML);
	bool readPass2(CvXMLLoadUtility* pXML);
	#if ENABLE_XML_FILE_CACHE
	void read(FDataStreamBase* stream);
	void write(FDataStreamBase* stream);
	#endif

protected:
	int m_iDefaultPlayerColor;
	ArtStyleTypes m_eArtStyleType;
	int m_iUnitArtStyleType; // FlavorUnits by Impaler[WrG]
	int m_iNumCityNames;
	int m_iNumLeaders; // the number of leaders the Civ has, this is needed so that random leaders can be generated easily
	int m_iSelectionSoundScriptId;
	int m_iActionSoundScriptId;
	int m_iDerivativeCiv;

	bool m_bAIPlayable;
	bool m_bPlayable;

	CvString m_szArtDefineTag;
	CvWString m_szShortDescriptionKey;
	CvWString m_szAdjectiveKey;

	int* m_piCivilizationBuildings;
	int* m_piCivilizationUnits;
	int* m_piCivilizationFreeUnitsClass;
	int* m_piCivilizationInitialCivics;

	bool* m_pbLeaders;
	bool* m_pbCivilizationFreeBuildingClass;
	bool* m_pbCivilizationFreeTechs;
	bool* m_pbCivilizationDisableTechs;

	CvString* m_paszCityNames;

	mutable std::vector<CvWString> m_aszShortDescription;
	mutable std::vector<CvWString> m_aszAdjective;
};

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvLeaderPersonalityInfo
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
/*	mlp.personality: AI behavior data cut from CvLeaderHeadInfo, so that a leader
	can have several personality variants (LEADERPERSONALITY_... types defined in
	CIV4LeaderPersonalityInfos.xml and listed by the leaders in
	CIV4LeaderHeadInfos.xml). Which variant a player uses gets decided by
	CvPlayer::changePersonalityType and is stored (and saved) at CvPlayer.
	The getters have kept their names, so that
	GC.getInfo(kPlayer.getPersonalityType()).getBaseAttitude() etc. work as before.
	XML data not set by a personality element itself is inherited from its
	ParentPersonality if it names one, otherwise from LEADERPERSONALITY_DEFAULTS.
	(See CvXMLLoadUtility::SetGlobalClassInfo.) */
// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
/*	A personality can also set traits. Those replace the traits of the leader
	for AI players whose leader lists the personality; see
	CvPlayer::isPersonalityTraits. */
// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
class CvLeaderPersonalityInfo : public CvInfoBase
{
	typedef CvInfoBase base_t;
	friend class UWAI; // advc.104x (for applyPersonalityWeight)
public: // The const functions are exposed to Python
	CvLeaderPersonalityInfo();
	// advc.xmldefault: Also used for inheriting from a named parent
	CvLeaderPersonalityInfo(CvLeaderPersonalityInfo const& kOther);
	~CvLeaderPersonalityInfo();

	int getWonderConstructRand() const { return m_iWonderConstructRand; }
	int getBaseAttitude() const { return m_iBaseAttitude; }
	int getBasePeaceWeight() const { return m_iBasePeaceWeight; }
	int getPeaceWeightRand() const { return m_iPeaceWeightRand; }
	int getWarmongerRespect() const { return m_iWarmongerRespect; }
	int getEspionageWeight() const { return m_iEspionageWeight; }
	int getRefuseToTalkWarThreshold() const { return m_iRefuseToTalkWarThreshold; }
	int getNoTechTradeThreshold() const { return m_iNoTechTradeThreshold; }
	int getTechTradeKnownPercent() const { return m_iTechTradeKnownPercent; }
	int getMaxGoldTradePercent() const { return m_iMaxGoldTradePercent; }
	int getMaxGoldPerTurnTradePercent() const { return m_iMaxGoldPerTurnTradePercent; }
	// BETTER_BTS_AI_MOD, Victory Strategy AI, 03/21/10, jdog5000: START
	int getCultureVictoryWeight() const { return m_iCultureVictoryWeight; }
	int getSpaceVictoryWeight() const { return m_iSpaceVictoryWeight; }
	int getConquestVictoryWeight() const { return m_iConquestVictoryWeight; }
	int getDominationVictoryWeight() const { return m_iDominationVictoryWeight; }
	int getDiplomacyVictoryWeight() const { return m_iDiplomacyVictoryWeight; }
	// BETTER_BTS_AI_MOD: END
	int getMaxWarRand() const { return m_iMaxWarRand; }
	int getMaxWarNearbyPowerRatio() const { return m_iMaxWarNearbyPowerRatio; }
	int getMaxWarDistantPowerRatio() const { return m_iMaxWarDistantPowerRatio; }
	int getMaxWarMinAdjacentLandPercent() const { return m_iMaxWarMinAdjacentLandPercent; }
	int getLimitedWarRand() const { return m_iLimitedWarRand; }
	int getLimitedWarPowerRatio() const { return m_iLimitedWarPowerRatio; }
	int getDogpileWarRand() const { return m_iDogpileWarRand; }
	int getMakePeaceRand() const { return m_iMakePeaceRand; }
	int getDeclareWarTradeRand() const { return m_iDeclareWarTradeRand; }
	int getDemandRebukedSneakProb() const { return m_iDemandRebukedSneakProb; }
	int getDemandRebukedWarProb() const { return m_iDemandRebukedWarProb; }
	int getRazeCityProb() const { return m_iRazeCityProb; }
	int getBuildUnitProb() const { return m_iBuildUnitProb; }
	int getBaseAttackOddsChange() const { return m_iBaseAttackOddsChange; }
	int getAttackOddsChangeRand() const { return m_iAttackOddsChangeRand; }
	int getWorseRankDifferenceAttitudeChange() const { return m_iWorseRankDifferenceAttitudeChange; }
	int getBetterRankDifferenceAttitudeChange() const { return m_iBetterRankDifferenceAttitudeChange; }
	int getCloseBordersAttitudeChange() const { return m_iCloseBordersAttitudeChange; }
	int getLostWarAttitudeChange() const { return m_iLostWarAttitudeChange; }
	int getAtWarAttitudeDivisor() const { return m_iAtWarAttitudeDivisor; }
	int getAtWarAttitudeChangeLimit() const { return m_iAtWarAttitudeChangeLimit; }
	int getAtPeaceAttitudeDivisor() const { return m_iAtPeaceAttitudeDivisor; }
	int getAtPeaceAttitudeChangeLimit() const { return m_iAtPeaceAttitudeChangeLimit; }
	int getSameReligionAttitudeChange() const { return m_iSameReligionAttitudeChange; }
	int getSameReligionAttitudeDivisor() const { return m_iSameReligionAttitudeDivisor; }
	int getSameReligionAttitudeChangeLimit() const { return m_iSameReligionAttitudeChangeLimit; }
	int getDifferentReligionAttitudeChange() const { return m_iDifferentReligionAttitudeChange; }
	int getDifferentReligionAttitudeDivisor() const { return m_iDifferentReligionAttitudeDivisor; }
	int getDifferentReligionAttitudeChangeLimit() const { return m_iDifferentReligionAttitudeChangeLimit; }
	int getBonusTradeAttitudeDivisor() const { return m_iBonusTradeAttitudeDivisor; }
	int getBonusTradeAttitudeChangeLimit() const { return m_iBonusTradeAttitudeChangeLimit; }
	int getOpenBordersAttitudeDivisor() const { return m_iOpenBordersAttitudeDivisor; }
	int getOpenBordersAttitudeChangeLimit() const { return m_iOpenBordersAttitudeChangeLimit; }
	int getDefensivePactAttitudeDivisor() const { return m_iDefensivePactAttitudeDivisor; }
	int getDefensivePactAttitudeChangeLimit() const { return m_iDefensivePactAttitudeChangeLimit; }
	int getShareWarAttitudeChange() const { return m_iShareWarAttitudeChange; }
	int getShareWarAttitudeDivisor() const { return m_iShareWarAttitudeDivisor; }
	int getShareWarAttitudeChangeLimit() const { return m_iShareWarAttitudeChangeLimit; }
	int getFavoriteCivicAttitudeChange() const { return m_iFavoriteCivicAttitudeChange; }
	int getFavoriteCivicAttitudeDivisor() const { return m_iFavoriteCivicAttitudeDivisor; }
	int getFavoriteCivicAttitudeChangeLimit() const { return m_iFavoriteCivicAttitudeChangeLimit; }
	int getDemandTributeAttitudeThreshold() const { return m_iDemandTributeAttitudeThreshold; }
	int getNoGiveHelpAttitudeThreshold() const { return m_iNoGiveHelpAttitudeThreshold; }
	int getTechRefuseAttitudeThreshold() const { return m_iTechRefuseAttitudeThreshold; }
	// <advc.ctr>
	int getCityRefuseAttitudeThreshold() const { return m_iCityRefuseAttitudeThreshold; }
	int getNativeCityRefuseAttitudeThreshold() const { return m_iNativeCityRefuseAttitudeThreshold; }
	// </advc.ctr>
	int getStrategicBonusRefuseAttitudeThreshold() const { return m_iStrategicBonusRefuseAttitudeThreshold; }
	int getHappinessBonusRefuseAttitudeThreshold() const { return m_iHappinessBonusRefuseAttitudeThreshold; }
	int getHealthBonusRefuseAttitudeThreshold() const { return m_iHealthBonusRefuseAttitudeThreshold; }
	int getMapRefuseAttitudeThreshold() const { return m_iMapRefuseAttitudeThreshold; }
	int getDeclareWarRefuseAttitudeThreshold() const { return m_iDeclareWarRefuseAttitudeThreshold; }
	int getDeclareWarThemRefuseAttitudeThreshold() const { return m_iDeclareWarThemRefuseAttitudeThreshold; }
	int getStopTradingRefuseAttitudeThreshold() const { return m_iStopTradingRefuseAttitudeThreshold; }
	int getStopTradingThemRefuseAttitudeThreshold() const { return m_iStopTradingThemRefuseAttitudeThreshold; }
	int getAdoptCivicRefuseAttitudeThreshold() const { return m_iAdoptCivicRefuseAttitudeThreshold; }
	int getConvertReligionRefuseAttitudeThreshold() const { return m_iConvertReligionRefuseAttitudeThreshold; }
	int getOpenBordersRefuseAttitudeThreshold() const { return m_iOpenBordersRefuseAttitudeThreshold; }
	int getDefensivePactRefuseAttitudeThreshold() const { return m_iDefensivePactRefuseAttitudeThreshold; }
	int getPermanentAllianceRefuseAttitudeThreshold() const { return m_iPermanentAllianceRefuseAttitudeThreshold; }
	int getVassalRefuseAttitudeThreshold() const { return m_iVassalRefuseAttitudeThreshold; }
	int getVassalPowerModifier() const { return m_iVassalPowerModifier; }
	int getFreedomAppreciation() const { return m_iFreedomAppreciation; }
	int getLoveOfPeace() const { return m_iLoveOfPeace; } // advc.104

	// Array access:

	int getFlavorValue(int i) const;
	int getContactRand(int i) const;
	int getContactDelay(int i) const;
	int getMemoryDecayRand(int i) const;
	int getMemoryAttitudePercent(int i) const;
	int getNoWarAttitudeProb(int i) const;
	int getUnitAIWeightModifier(int i) const;
	int getImprovementWeightModifier(int i) const;
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	bool hasTrait(int i) const;
	// Whether this personality sets any traits (of its own or inherited)
	bool isAnyTrait() const { return (m_pbTraits != NULL); }
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)

	// (not exposed to Python)
	#if ENABLE_XML_FILE_CACHE
	void read(FDataStreamBase* stream);
	void write(FDataStreamBase* stream);
	#endif
	bool read(CvXMLLoadUtility* pXML);

protected:
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	/*	NULL unless at least one trait is set. Needs to be declared before
		m_iWonderConstructRand, so that the copy-ctor's memcpy leaves it alone;
		gets copied separately. Not AI weight data, i.e. deliberately absent
		from UWAI::applyPersonalityWeight. */
	bool* m_pbTraits;
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	/*	True if copy-constructed, i.e. from the defaults type or from a
		named parent. Absent XML elements then leave the copied data alone.
		Needs to be declared before m_iWonderConstructRand (see copy-ctor). */
	bool m_bInherited;
	/*	advc.xmldefault (note): The copy-ctor relies on m_iWonderConstructRand
		being the first of the data members that get copied and on all data
		members after it being either primitive or arrays that the copy-ctor
		re-allocates. I.e. don't add strings or STL containers below. */
	/*	Also note: Data members added here should also be added to the list
		in UWAI::applyPersonalityWeight */
	int m_iWonderConstructRand;
	int m_iBaseAttitude;
	int m_iBasePeaceWeight;
	int m_iPeaceWeightRand;
	int m_iWarmongerRespect;
	int m_iEspionageWeight;
	int m_iRefuseToTalkWarThreshold;
	int m_iNoTechTradeThreshold;
	int m_iTechTradeKnownPercent;
	int m_iMaxGoldTradePercent;
	int m_iMaxGoldPerTurnTradePercent;
	// BETTER_BTS_AI_MOD; Victory Strategy AI, 03/21/10, jdog5000: START
	int m_iCultureVictoryWeight;
	int m_iSpaceVictoryWeight;
	int m_iConquestVictoryWeight;
	int m_iDominationVictoryWeight;
	int m_iDiplomacyVictoryWeight;
	// BETTER_BTS_AI_MOD: END
	int m_iMaxWarRand;
	int m_iMaxWarNearbyPowerRatio;
	int m_iMaxWarDistantPowerRatio;
	int m_iMaxWarMinAdjacentLandPercent;
	int m_iLimitedWarRand;
	int m_iLimitedWarPowerRatio;
	int m_iDogpileWarRand;
	int m_iMakePeaceRand;
	int m_iDeclareWarTradeRand;
	int m_iDemandRebukedSneakProb;
	int m_iDemandRebukedWarProb;
	int m_iRazeCityProb;
	int m_iBuildUnitProb;
	int m_iBaseAttackOddsChange;
	int m_iAttackOddsChangeRand;
	int m_iWorseRankDifferenceAttitudeChange;
	int m_iBetterRankDifferenceAttitudeChange;
	int m_iCloseBordersAttitudeChange;
	int m_iLostWarAttitudeChange;
	int m_iAtWarAttitudeDivisor;
	int m_iAtWarAttitudeChangeLimit;
	int m_iAtPeaceAttitudeDivisor;
	int m_iAtPeaceAttitudeChangeLimit;
	int m_iSameReligionAttitudeChange;
	int m_iSameReligionAttitudeDivisor;
	int m_iSameReligionAttitudeChangeLimit;
	int m_iDifferentReligionAttitudeChange;
	int m_iDifferentReligionAttitudeDivisor;
	int m_iDifferentReligionAttitudeChangeLimit;
	int m_iBonusTradeAttitudeDivisor;
	int m_iBonusTradeAttitudeChangeLimit;
	int m_iOpenBordersAttitudeDivisor;
	int m_iOpenBordersAttitudeChangeLimit;
	int m_iDefensivePactAttitudeDivisor;
	int m_iDefensivePactAttitudeChangeLimit;
	int m_iShareWarAttitudeChange;
	int m_iShareWarAttitudeDivisor;
	int m_iShareWarAttitudeChangeLimit;
	int m_iFavoriteCivicAttitudeChange;
	int m_iFavoriteCivicAttitudeDivisor;
	int m_iFavoriteCivicAttitudeChangeLimit;
	int m_iDemandTributeAttitudeThreshold;
	int m_iNoGiveHelpAttitudeThreshold;
	int m_iTechRefuseAttitudeThreshold;
	// <advc.ctr>
	int m_iCityRefuseAttitudeThreshold;
	int m_iNativeCityRefuseAttitudeThreshold; // </advc.ctr>
	int m_iStrategicBonusRefuseAttitudeThreshold;
	int m_iHappinessBonusRefuseAttitudeThreshold;
	int m_iHealthBonusRefuseAttitudeThreshold;
	int m_iMapRefuseAttitudeThreshold;
	int m_iDeclareWarRefuseAttitudeThreshold;
	int m_iDeclareWarThemRefuseAttitudeThreshold;
	int m_iStopTradingRefuseAttitudeThreshold;
	int m_iStopTradingThemRefuseAttitudeThreshold;
	int m_iAdoptCivicRefuseAttitudeThreshold;
	int m_iConvertReligionRefuseAttitudeThreshold;
	int m_iOpenBordersRefuseAttitudeThreshold;
	int m_iDefensivePactRefuseAttitudeThreshold;
	int m_iPermanentAllianceRefuseAttitudeThreshold;
	int m_iVassalRefuseAttitudeThreshold;
	int m_iVassalPowerModifier;
	int m_iFreedomAppreciation;
	int m_iLoveOfPeace; // advc.104

	/*	Caveat: UWAI::applyPersonalityWeight depends on these being implemented
		as int arrays */
	int* m_piFlavorValue;
	int* m_piContactRand;
	int* m_piContactDelay;
	int* m_piMemoryDecayRand;
	int* m_piMemoryAttitudePercent;
	int* m_piNoWarAttitudeProb;
	int* m_piUnitAIWeightModifier;
	int* m_piImprovementWeightModifier;

	void readInt(CvXMLLoadUtility& kXML, int& r, TCHAR const* szName,
			int iDefault = MIN_INT) const;
	void readAttitude(CvXMLLoadUtility& kXML, int& r, TCHAR const* szName) const;
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
	void readTraits(CvXMLLoadUtility& kXML);
	// XANA: 12-24-2026 Let personality variants override leader traits (Claude)
};

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvLeaderHeadInfo
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
/*	mlp.personality: The AI behavior data has moved into CvLeaderPersonalityInfo.
	What remains here is the leader's identity - text, art, music, traits,
	favorite civic and religion - and the list of personality variants.
	(The traits here can be replaced by those of a personality variant;
	see CvPlayer::isPersonalityTraits.) */
class CvLeaderHeadInfo : public CvInfoBase
{
	typedef CvInfoBase base_t;
	friend class UWAI; // advc.104x (for applyPersonalityWeight)
public: // advc: All the const functions are exposed to Python except those added by mods
	CvLeaderHeadInfo();
	CvLeaderHeadInfo(CvLeaderHeadInfo const& kOther); // advc.xmldefault
	~CvLeaderHeadInfo();

	CivicTypes getFavoriteCivic() const { return m_eFavoriteCivic; }
	ReligionTypes getFavoriteReligion() const { return m_eFavoriteReligion; }
	// <mlp.personality> (exposed to Python)
	int getNumPersonalities() const { return (int)m_aeiPersonalities.size(); }
	LeaderPersonalityTypes getPersonality(int i) const;
	int getPersonalityWeight(int i) const;
	// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
	/*	The first-listed personality with a positive weight (weight 0: never
		rolled, only assigned through Python). If all the listed weights
		are 0 (which gets reported as an XML error), then the first-listed
		personality. NO_LEADERPERSONALITY if none are listed. */
	// XANA: 12-24-2026 Let leaders list event-only personality variants (Claude)
	LeaderPersonalityTypes getDefaultPersonality() const;
	bool isPersonality(LeaderPersonalityTypes ePersonality) const;
	/*	Leaders whose personalities this leader can additionally receive
		when the Random Personalities option is enabled. If there are none,
		then the personalities of all leaders are eligible. */
	int getNumRandomPersonalityLeaders() const
	{
		return (int)m_aeiRandomPersonalityLeaders.size();
	}
	LeaderHeadTypes getRandomPersonalityLeader(int i) const;
	int getRandomPersonalityLeaderWeight(int i) const;
	// Wrappers for Python (which has no converter for LeaderPersonalityTypes)
	int pyGetPersonality(int i) const { return getPersonality(i); }
	int pyGetDefaultPersonality() const { return getDefaultPersonality(); }
	bool pyIsPersonality(int iPersonality) const
	{
		return isPersonality(static_cast<LeaderPersonalityTypes>(iPersonality));
	}
	int pyGetRandomPersonalityLeader(int i) const { return getRandomPersonalityLeader(i); }
	// </mlp.personality>

	const TCHAR* getArtDefineTag() const;

	// Array access:

	bool hasTrait(int i) const;

	int getDiploPeaceIntroMusicScriptIds(int i) const;
	int getDiploPeaceMusicScriptIds(int i) const;
	int getDiploWarIntroMusicScriptIds(int i) const;
	int getDiploWarMusicScriptIds(int i) const;

	// (not exposed to Python)
	DllExport const CvArtInfoLeaderhead* getArtInfo() const;
	const TCHAR* getLeaderHead() const;
	const TCHAR* getButton() const;
	#if ENABLE_XML_FILE_CACHE
	void read(FDataStreamBase* stream);
	void write(FDataStreamBase* stream);
	#endif
	bool read(CvXMLLoadUtility* pXML);
	// mlp.personality: Leader types aren't known in the first pass
	bool readPass2(CvXMLLoadUtility* pXML);

protected:
	/*	mlp.personality (note): The copy-ctor copies these one by one;
		data members added here need to be added there too. */
	CivicTypes m_eFavoriteCivic;
	ReligionTypes m_eFavoriteReligion;

	CvString m_szArtDefineTag;

	bool* m_pbTraits;

	int* m_piDiploPeaceIntroMusicScriptIds;
	int* m_piDiploPeaceMusicScriptIds;
	int* m_piDiploWarIntroMusicScriptIds;
	int* m_piDiploWarMusicScriptIds;
	// <mlp.personality> (type, weight) in XML order
	std::vector<std::pair<LeaderPersonalityTypes,int> > m_aeiPersonalities;
	std::vector<std::pair<LeaderHeadTypes,int> > m_aeiRandomPersonalityLeaders;
	// </mlp.personality>
	// XANA: 12-08-2026 Stage the winning random personality leader list (ChatGPT)
	std::vector<std::pair<CvString,int> > m_asziRandomPersonalityLeaders;
	CvString m_szRandomPersonalityLeadersFile;
	// XANA: 12-08-2026 Stage the winning random personality leader list (ChatGPT)
};

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvTraitInfo
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
class CvTraitInfo : /* <advc.tag> */ public CvXMLInfo
{
	typedef CvXMLInfo base_t;
protected:
	void addElements(ElementList& kElements) const
	{
		base_t::addElements(kElements);
		kElements.addInt(FREE_CITY_CULTURE, "FreeCityCulture");
	}
public:
	enum IntElementTypes
	{
		FREE_CITY_CULTURE = CvXMLInfo::NUM_INT_ELEMENT_TYPES, // advc.908b
		NUM_INT_ELEMENT_TYPES
	};
	int get(IntElementTypes e) const
	{
		return base_t::get(static_cast<base_t::IntElementTypes>(e));
	} // </advc.tag>

	// advc: All the const functions are exposed to Python except those added by mods
	CvTraitInfo();
	~CvTraitInfo();

	int getHealth() const;
	int getHappiness() const;
	int getMaxAnarchy() const;
	int getUpkeepModifier() const;
	int getLevelExperienceModifier() const;
	int getGreatPeopleRateModifier() const;
	int getGreatGeneralRateModifier() const;
	int getDomesticGreatGeneralRateModifier() const;
	int getMaxGlobalBuildingProductionModifier() const;
	int getMaxTeamBuildingProductionModifier() const;
	int getMaxPlayerBuildingProductionModifier() const;

	const TCHAR* getShortDescription() const;
	void setShortDescription(const TCHAR* szVal);

	// Array access:

	int getExtraYieldThreshold(int i) const;
	// advc.908a:
	DEF_SHORT_INFO_ENUM_MAP(ExtraYieldNaturalThreshold, Yield, YieldChangeMap);
	int getTradeYieldModifier(int i) const;
	int getCommerceChange(int i) const;
	int getCommerceModifier(int i) const;

	bool isFreePromotion(int i) const; // advc.003t: Return type was int
	bool isAnyFreePromotion() const { return (m_pabFreePromotion != NULL); } // advc.003t
	bool isFreePromotionUnitCombat(int i) const; // advc.003t: Return type was int

	bool read(CvXMLLoadUtility* pXML);

protected:
	int m_iHealth;
	int m_iHappiness;
	int m_iMaxAnarchy;
	int m_iUpkeepModifier;
	int m_iLevelExperienceModifier;
	int m_iGreatPeopleRateModifier;
	int m_iGreatGeneralRateModifier;
	int m_iDomesticGreatGeneralRateModifier;
	int m_iMaxGlobalBuildingProductionModifier;
	int m_iMaxTeamBuildingProductionModifier;
	int m_iMaxPlayerBuildingProductionModifier;

	CvString m_szShortDescription;

	int* m_paiExtraYieldThreshold;
	int* m_paiTradeYieldModifier;
	int* m_paiCommerceChange;
	int* m_paiCommerceModifier;

	bool* m_pabFreePromotion;
	bool* m_pabFreePromotionUnitCombat;
};

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvDiplomacyResponse (helper for DiplomacyInfo)
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
class CvDiplomacyResponse
{
public: // advc: All the const functions are exposed to Python (some const qualifiers added by me)
	CvDiplomacyResponse();
	~CvDiplomacyResponse(); // advc: was virtual

	int getNumDiplomacyText() const;
	// advc.003j: Disabled the unused setters and bool* getters
	//void setNumDiplomacyText(int i);

	bool getCivilizationTypes(int i) const;
	//bool* getCivilizationTypes() const;
	//void setCivilizationTypes(int i, bool bVal);

	bool getLeaderHeadTypes(int i) const;
	//bool* getLeaderHeadTypes() const;
	//void setLeaderHeadTypes(int i, bool bVal);

	bool getAttitudeTypes(int i) const;
	//bool* getAttitudeTypes() const;
	//void setAttitudeTypes(int i, bool bVal);

	bool getDiplomacyPowerTypes(int i) const;
	//bool* getDiplomacyPowerTypes() const;
	//void setDiplomacyPowerTypes(int i, bool bVal);

	const TCHAR* getDiplomacyText(int i) const;
	const CvString* getDiplomacyText() const;
	void setDiplomacyText(int i, CvString szText);
	#if ENABLE_XML_FILE_CACHE
	void read(FDataStreamBase* stream);
	void write(FDataStreamBase* stream);
	#endif
	bool read(CvXMLLoadUtility* pXML);

protected:
	int m_iNumDiplomacyText;
	bool* m_pbCivilizationTypes;
	bool* m_pbLeaderHeadTypes;
	bool* m_pbAttitudeTypes;
	bool* m_pbDiplomacyPowerTypes;
	CvString* m_paszDiplomacyText;
};

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvDiplomacyInfo
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
class CvDiplomacyInfo : public CvInfoBase
{
friend class CvXMLLoadUtility;
public: // advc: All the const functions are exposed to Python
	~CvDiplomacyInfo();
	//void uninit(); // advc: Merged into destructor

	CvDiplomacyResponse const& getResponse(int iNum) const;
	// advc.705: (underscore avoids ambiguity in Python export)
	CvDiplomacyResponse& getResponse_(int iNum);
	int getNumResponses() const;

	bool getCivilizationTypes(int i, int j) const;
	bool getLeaderHeadTypes(int i, int j) const;
	bool getAttitudeTypes(int i, int j) const;
	bool getDiplomacyPowerTypes(int i, int j) const;

	int getNumDiplomacyText(int i) const;

	const TCHAR* getDiplomacyText(int i, int j) const;
	#if ENABLE_XML_FILE_CACHE
	void read(FDataStreamBase* stream);
	void write(FDataStreamBase* stream);
	#endif
	bool read(CvXMLLoadUtility* pXML);

protected:
	std::vector<CvDiplomacyResponse*> m_pResponses;
};

#endif
