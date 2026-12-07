#pragma once

#ifndef CV_INFO_PORTAL_H
#define CV_INFO_PORTAL_H

/*	mlp.portal: Storage classes for the XML data of the Portal Mist system
	(off-map worlds reachable through Portal Mist features). See PortalNetwork.h.
	Not exposed to Python. */

/*	An off-map world on the far side of a Portal Mist. The "remote empire"
	doesn't exist mechanically; it's represented by a list of city names,
	fixed base yields and a bounded random fluctuation. */
class CvPortalWorldInfo : public CvXMLInfo
{
	typedef CvXMLInfo base_t;
protected:
	void addElements(ElementList& kElements) const
	{
		base_t::addElements(kElements);
		kElements.addInt(TradeProfit, "TradeProfit");
		kElements.addInt(FluctuationMin, "FluctuationMin", -30);
		kElements.addInt(FluctuationMax, "FluctuationMax", 30);
		kElements.addInt(FluctuationStep, "FluctuationStep", 5);
		kElements.addInt(ArrivalProb, "ArrivalProb");
		kElements.addInt(RaidPercent, "RaidPercent");
		kElements.addInt(FindProb, "FindProb");
		kElements.addInt(FindRecruitPercent, "FindRecruitPercent");
		kElements.addInt(FindGoldMin, "FindGoldMin");
		kElements.addInt(FindGoldMax, "FindGoldMax");
	}
public:
	enum IntElementTypes // (stored as short)
	{	/*	Trade profit of the linked city at times-100 precision, before
			modifiers. Same scale as the "base profit" of a trade route. */
		TradeProfit = base_t::NUM_INT_ELEMENT_TYPES,
		/*	The current state of the remote economy/ the portal's magic is
			a percent modifier that takes a random walk between Min and Max
			in steps of at most Step per game turn. */
		FluctuationMin,
		FluctuationMax,
		FluctuationStep,
		/*	Chance (permille, per game turn, at Normal speed) that something
			comes through an active portal on its own accord. */
		ArrivalProb,
		// Share of those arrivals that are hostile raiders
		RaidPercent,
		/*	Chance (percent) that a unit entering the mist brings something
			back, subject to PORTAL_FIND_COOLDOWN. */
		FindProb,
		// Share of the finds that are recruits; the rest are gold.
		FindRecruitPercent,
		// Gold payout range (at Normal speed)
		FindGoldMin,
		FindGoldMax,
		NUM_INT_ELEMENT_TYPES
	};
	int get(IntElementTypes e) const
	{
		return base_t::get(static_cast<base_t::IntElementTypes>(e));
	}
	CvPortalWorldInfo() : m_eTradeTech(NO_TECH), m_bTradeTechValid(true) {}
	// Tech that the portal's user needs for the trade link; NO_TECH: none.
	TechTypes getTradeTech() const { return m_eTradeTech; }
	bool isTradeTechValid() const { return m_bTradeTechValid; }
	// Text keys of the cities on the far side
	int getNumRemoteCities() const { return (int)m_aszRemoteCities.size(); }
	CvWString getRemoteCityName(int iIndex) const;
	// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	char const* getRemoteCityKey(int iIndex) const;
	int findRemoteCity(std::string const& szKey) const;
	// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	// Weights for choosing what comes through. 0 if the class can't appear.
	int getRecruitWeight(UnitClassTypes eUnitClass) const
	{
		return getWeight(m_aiRecruitWeight, eUnitClass);
	}
	int getRaiderWeight(UnitClassTypes eUnitClass) const
	{
		return getWeight(m_aiRaiderWeight, eUnitClass);
	}
	bool isAnyRecruit() const { return !m_aiRecruitWeight.empty(); }
	bool isAnyRaider() const { return !m_aiRaiderWeight.empty(); }
	bool read(CvXMLLoadUtility* pXML);

protected:
	TechTypes m_eTradeTech;
	bool m_bTradeTechValid;
	/*	(std::vector rather than arrays b/c CvXMLLoadUtility::SetGlobalClassInfo
		requires copy-constructors) */
	std::vector<CvString> m_aszRemoteCities;
	std::vector<int> m_aiRecruitWeight; // empty or one per unit class
	std::vector<int> m_aiRaiderWeight; // same

	static int getWeight(std::vector<int> const& kWeights, int iIndex)
	{
		if (kWeights.empty())
			return 0;
		FAssertBounds(0, kWeights.size(), iIndex);
		return kWeights[iIndex];
	}
};

/*	Per-leader portal data. Kept apart from CvLeaderHeadInfo so that all the
	portal XML is in one place (same approach as CvTruLeaderInfo) and b/c
	CvLeaderHeadInfo gets copied bitwise (advc.xmldefault). Leaders without
	an entry don't interact with the portal system in any special way. */
class CvPortalLeaderInfo : public CvXMLInfo
{
	typedef CvXMLInfo base_t;
protected:
	void addElements(ElementList& kElements) const
	{
		base_t::addElements(kElements);
		kElements.addInt(StartPortals, "StartPortals");
		kElements.addInt(UserAttitude, "UserAttitude");
		kElements.addBool(Source, "Source", false);
	}
public:
	enum IntElementTypes
	{	/*	Number of Portal Mists guaranteed near the leader's start whenever
			the portal source enters the world */
		StartPortals = base_t::NUM_INT_ELEMENT_TYPES,
		/*	Attitude of this leader toward players that hold an active
			portal link. Negative: envy; positive: fascination. */
		UserAttitude,
		NUM_INT_ELEMENT_TYPES
	};
	enum BoolElementTypes
	{	/*	Whether the Portal Mists depend on this leader being alive in the
			game (Nul-Marluk) */
		Source = base_t::NUM_BOOL_ELEMENT_TYPES,
		NUM_BOOL_ELEMENT_TYPES
	};
	int get(IntElementTypes e) const
	{
		return base_t::get(static_cast<base_t::IntElementTypes>(e));
	}
	bool get(BoolElementTypes e) const
	{
		return base_t::get(static_cast<base_t::BoolElementTypes>(e));
	}
	CvPortalLeaderInfo() : m_eLeader(NO_LEADER) {}
	LeaderHeadTypes getLeader() const { return m_eLeader; }
	/*	Weight for choosing the world that a Portal Mist calibrated for this
		leader leads to. 0 if the leader has no ties to eWorld. */
	int getWorldWeight(PortalWorldTypes eWorld) const
	{
		if (m_aiWorldWeight.empty())
			return 0;
		FAssertBounds(0, m_aiWorldWeight.size(), eWorld);
		return m_aiWorldWeight[eWorld];
	}
	bool read(CvXMLLoadUtility* pXML);

protected:
	LeaderHeadTypes m_eLeader;
	std::vector<int> m_aiWorldWeight; // empty or one per portal world
};

#endif
