// mlp.portal: New implementation file; see comments in header.

#include "CvGameCoreDLL.h"
#include "PortalNetwork.h"
#include "CvInfo_Portal.h"
#include "CvInfo_Terrain.h"
#include "CvGamePlay.h"
#include "CvCity.h"
// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
#include "CvPlayerAI.h"
// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
#include "CvUnit.h"
#include "PlotRange.h" // includes CvMap.h, CvPlot.h


PortalNetwork::Portal::Portal()
:	iX(-1), iY(-1), eWorld(NO_PORTALWORLD), iRemoteCity(-1), iFluctuation(0),
	iFindCooldown(0), iTurnCreated(0), eStatus(PORTAL_DORMANT), eUser(NO_PLAYER),
	iCity(-1)
{}


PortalNetwork::PortalNetwork()
{
	reset();
}


void PortalNetwork::reset()
{
	m_portals.clear();
	m_bInitialized = false;
	// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	m_bLostDestinationOnLoad = false;
	// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	m_bSourcePresent = false;
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	m_bSourceAvailable = false;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	m_bUpdatingScheduledLinks = false;
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	m_iSourceCities = 0;
	m_eCalibrateNext = NO_PLAYER;
}


void PortalNetwork::init()
{
	m_bInitialized = true;
	syncWithMap();
	m_bSourcePresent = checkSourcePresent(&m_iSourceCities);
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	m_bSourceAvailable = m_bSourcePresent;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	/*	(This function can get called repeatedly at game start, namely when
		the map gets regenerated. ensureStartPortals doesn't place duplicates.) */
	if (m_bSourcePresent)
		ensureStartPortals();
	updateLinks();
}


void PortalNetwork::doTurn()
{
	PROFILE_FUNC();
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
	// The game's regular attitude update runs before this tick. Record which
	// players qualify now so a first or last live link can refresh their totals.
	bool abHadLink[MAX_PLAYERS] = {};
	if (isSourcePresent() && !m_portals.empty())
	{
		for (PlayerIter<MAJOR_CIV> it; it.hasNext(); ++it)
			abHadLink[it->getID()] = (countActiveLinks(it->getID()) > 0);
	}
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	// Compare settled link eligibility after the turn's feature changes and relinking.
	m_bUpdatingScheduledLinks = true;
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	if (!m_bInitialized) // Scenario or savegame from before the portal system
		init();
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	bool const bWasSourceAvailable = isSourcePresent();
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	{
		int iSourceCities = 0;
		bool const bSource = checkSourcePresent(&iSourceCities);
		// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
		m_bSourceAvailable = bSource;
		// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
		if (bSource != m_bSourcePresent)
		{
			m_bSourcePresent = bSource;
			if (bSource)
				sourceArrived();
			else sourceBanished();
		}
		// The mists wax and wane with the fortunes of their source
		else if (bSource && iSourceCities > m_iSourceCities)
			spawnRandomPortal();
		else if (bSource && iSourceCities < m_iSourceCities)
			fadeRandomPortal();
		m_iSourceCities = iSourceCities;
	}
	if (m_bSourcePresent)
	{
		static int const iPORTAL_PER_CIV_PERCENT = GC.getDefineINT(
				"PORTAL_PER_CIV_PERCENT", 50);
		static int const iPORTAL_SPAWN_PROB = GC.getDefineINT(
				"PORTAL_SPAWN_PROB", 40);
		int const iTarget = std::max(1,
				(PlayerIter<MAJOR_CIV>::count() * iPORTAL_PER_CIV_PERCENT) / 100);
		if (getNumPortals() < iTarget &&
			SyncRandSuccess1000(scaleProb(iPORTAL_SPAWN_PROB)))
		{
			spawnRandomPortal();
		}
	}
	else
	{	/*	Without their source, the mists that are left gradually fade.
			(Backwards b/c removePortal erases the element.) */
		static int const iPORTAL_DORMANT_FADE_PROB = GC.getDefineINT(
				"PORTAL_DORMANT_FADE_PROB", 30);
		for (int i = getNumPortals() - 1; i >= 0; i--)
		{
			if (SyncRandSuccess1000(scaleProb(iPORTAL_DORMANT_FADE_PROB)))
				removePortal(GC.getMap().getPlot(m_portals[i].iX, m_portals[i].iY));
		}
	}
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		Portal& kPortal = m_portals[i];
		if (kPortal.iFindCooldown > 0)
			kPortal.iFindCooldown--;
		if (!m_bSourcePresent || kPortal.eWorld == NO_PORTALWORLD)
			continue;
		/*	Upswings and downturns of the remote empire, disruptions of the
			portal's magic: a bounded random walk. */
		CvPortalWorldInfo const& kWorld = GC.getInfo(kPortal.eWorld);
		int const iStep = kWorld.get(CvPortalWorldInfo::FluctuationStep);
		if (iStep > 0)
		{
			kPortal.iFluctuation = range(
					kPortal.iFluctuation + SyncRandNum(2 * iStep + 1) - iStep,
					kWorld.get(CvPortalWorldInfo::FluctuationMin),
					kWorld.get(CvPortalWorldInfo::FluctuationMax));
		}
	}
	updateLinks();
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	// Unit creation callbacks during arrivals can now change features independently.
	m_bUpdatingScheduledLinks = false;
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
	bool const bSourceChanged = (bWasSourceAvailable != isSourcePresent());
	if (bSourceChanged && GC.getGame().isFinalInitialized())
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
		refreshAttitudes();
	if (!isSourcePresent())
		return;
	// (Arrivals create units, but can't add or remove portals.)
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		if (!isSourcePresent())
			break;
		// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
		Portal const& kPortal = m_portals[i];
		if (kPortal.eStatus != PORTAL_ACTIVE || kPortal.eWorld == NO_PORTALWORLD)
			continue;
		int const iProb = GC.getInfo(kPortal.eWorld).get(CvPortalWorldInfo::ArrivalProb);
		// <XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
		if (SyncRandSuccess1000(scaleProb(iProb)))
		{
			// An earlier arrival can block this mist after updateLinks ran.
			CvPlot const& kMist = GC.getMap().getPlot(kPortal.iX, kPortal.iY);
			if (getActiveManagingCity(kPortal, kMist, kPortal.eUser) != NULL)
				doArrival(kPortal);
		}
		// </XANA 12-08-2026: ChatGPT recheck Portal links before arrivals>
	}
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
	// Source transitions already use the full cache refresh above.
	if (!bSourceChanged && isSourcePresent() && GC.getGame().isFinalInitialized())
	{
		bool abLinkChanged[MAX_PLAYERS] = {};
		bool bAnyLinkChanged = false;
		for (PlayerIter<MAJOR_CIV> it; it.hasNext(); ++it)
		{
			PlayerTypes const ePlayer = it->getID();
			if (abHadLink[ePlayer] != (countActiveLinks(ePlayer) > 0))
			{
				abLinkChanged[ePlayer] = true;
				bAnyLinkChanged = true;
			}
		}
		if (bAnyLinkChanged)
			refreshAttitudes(abLinkChanged);
	}
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
}


void PortalNetwork::write(FDataStreamBase* pStream) const
{
	// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	uint uiFlag = 1;
	// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	pStream->Write(uiFlag);
	pStream->Write(m_bInitialized);
	pStream->Write(m_bSourcePresent);
	pStream->Write(m_iSourceCities);
	pStream->Write((int)m_portals.size());
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		Portal const& kPortal = m_portals[i];
		pStream->Write(kPortal.iX);
		pStream->Write(kPortal.iY);
		// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
		CvPortalWorldInfo const* pWorld = (kPortal.eWorld != NO_PORTALWORLD ?
				&GC.getInfo(kPortal.eWorld) : NULL);
		char const* szType = (pWorld != NULL ? pWorld->getType() : NULL);
		pStream->WriteString(szType != NULL ? szType : "");
		pStream->WriteString(pWorld != NULL ? pWorld->getRemoteCityKey(kPortal.iRemoteCity) : "");
		// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
		pStream->Write(kPortal.iFluctuation);
		pStream->Write(kPortal.iFindCooldown);
		pStream->Write(kPortal.iTurnCreated);
		pStream->Write((int)kPortal.eStatus);
		pStream->Write((int)kPortal.eUser);
		pStream->Write(kPortal.iCity);
	}
}


void PortalNetwork::read(FDataStreamBase* pStream)
{
	reset();
	uint uiFlag;
	pStream->Read(&uiFlag);
	// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	FAssertMsg(uiFlag <= 1, "Unknown Portal Network save version");
	// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	pStream->Read(&m_bInitialized);
	pStream->Read(&m_bSourcePresent);
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	// Player liveness is available once CvGame::onAllGameDataRead runs.
	m_bSourceAvailable = m_bSourcePresent;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	pStream->Read(&m_iSourceCities);
	int iPortals;
	pStream->Read(&iPortals);
	for (int i = 0; i < iPortals; i++)
	{
		Portal kPortal;
		int iTmp;
		pStream->Read(&kPortal.iX);
		pStream->Read(&kPortal.iY);
		// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
		if (uiFlag == 0)
		{
			// Legacy ordinals require the original XML order.
			int iWorld, iCity;
			pStream->Read(&iWorld);
			pStream->Read(&iCity);
			if (iWorld >= 0 && iWorld < GC.getNumPortalWorldInfos())
			{
				kPortal.eWorld = static_cast<PortalWorldTypes>(iWorld);
				if (iCity >= 0 && iCity < GC.getInfo(kPortal.eWorld).getNumRemoteCities())
					kPortal.iRemoteCity = iCity;
			}
			else if (iWorld != NO_PORTALWORLD)
				m_bLostDestinationOnLoad = true;
		}
		else
		{
			std::string szWorld, szCity;
			pStream->ReadString(szWorld);
			pStream->ReadString(szCity);
			if (!szWorld.empty())
			{
				FOR_EACH_ENUM(PortalWorld)
				{
					CvPortalWorldInfo const& kWorld = GC.getInfo(eLoopPortalWorld);
					char const* szType = kWorld.getType();
					if (szType != NULL && szWorld == szType)
					{
						kPortal.eWorld = eLoopPortalWorld;
						kPortal.iRemoteCity = kWorld.findRemoteCity(szCity);
						break;
					}
				}
				if (kPortal.eWorld == NO_PORTALWORLD)
					m_bLostDestinationOnLoad = true;
			}
		}
		// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
		pStream->Read(&kPortal.iFluctuation);
		pStream->Read(&kPortal.iFindCooldown);
		pStream->Read(&kPortal.iTurnCreated);
		pStream->Read(&iTmp);
		kPortal.eStatus = (PortalStatusTypes)iTmp;
		// <XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
		// Earlier DLLs could save an attitude bonus for a mist that already led nowhere.
		if (kPortal.eWorld == NO_PORTALWORLD && kPortal.eStatus == PORTAL_ACTIVE)
			m_bLostDestinationOnLoad = true;
		// </XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
		pStream->Read(&iTmp);
		kPortal.eUser = (PlayerTypes)iTmp;
		pStream->Read(&kPortal.iCity);
		m_portals.push_back(kPortal);
	}
}

// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
void PortalNetwork::onAllGameDataRead()
{
	bool const bSourceChanged = refreshSourceAvailability();
	if (bSourceChanged || m_bLostDestinationOnLoad)
	{
		m_bLostDestinationOnLoad = false;
		// A removed XML world can leave saved trade yields behind.
		updateLinks(false);
		// <XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
		if (GC.getGame().isFinalInitialized())
			refreshAttitudes();
		// </XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
	}
}
// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>

// Called at the end of CvPlot::setFeatureType
void PortalNetwork::featureChanged(CvPlot& kPlot, FeatureTypes eOldFeature,
	FeatureTypes eNewFeature)
{
	if (!m_bInitialized) // init will sync with the map
		return;
	bool const bWasPortal = (eOldFeature != NO_FEATURE &&
			GC.getInfo(eOldFeature).isPortal());
	bool const bPortal = (eNewFeature != NO_FEATURE &&
			GC.getInfo(eNewFeature).isPortal());
	if (bWasPortal == bPortal)
		return;
	if (bPortal)
	{
		addPortal(kPlot);
		int const iPortal = findPortal(kPlot.getX(), kPlot.getY());
		if (iPortal < 0)
		{
			FErrorMsg("addPortal failed");
			return;
		}
		Portal const& kPortal = m_portals[iPortal];
		// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
		PlayerTypes const eUser = kPortal.eUser;
		if (eUser != NO_PLAYER)
		{
			if (kPortal.eStatus == PORTAL_ACTIVE)
			{
				GET_PLAYER(eUser).updateTradeRoutes();
				refreshFeatureAttitude(eUser, &kPlot);
			}
			announce(gDLL->getText("TXT_KEY_PORTAL_APPEARED"), &kPlot, eUser);
		}
		// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
		return;
	}
	int const iPortal = findPortal(kPlot.getX(), kPlot.getY());
	if (iPortal < 0)
		return;
	Portal const kOldPortal = m_portals[iPortal]; // copy
	m_portals.erase(m_portals.begin() + iPortal);
	if (kOldPortal.eUser != NO_PLAYER)
	{
		if (kOldPortal.eStatus == PORTAL_ACTIVE)
		{
			// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
			GET_PLAYER(kOldPortal.eUser).updateTradeRoutes();
			refreshFeatureAttitude(kOldPortal.eUser, NULL);
			// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
		}
		announce(gDLL->getText("TXT_KEY_PORTAL_FADED"), &kPlot, kOldPortal.eUser, false);
	}
}

// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
void PortalNetwork::refreshFeatureAttitude(PlayerTypes eUser, CvPlot const* pAddedPlot) const
{
	if (m_bUpdatingScheduledLinks || !isSourcePresent() || !GC.getGame().isFinalInitialized())
		return;
	if (pAddedPlot != NULL && !isLinked(*pAddedPlot, eUser))
		return;
	// The removed feature is already gone. Refresh when no other live link
	// remains, even if the removed scheduled link was temporarily blocked.
	if (countActiveLinks(eUser) != (pAddedPlot != NULL ? 1 : 0))
		return;
	bool abLinkChanged[MAX_PLAYERS] = {};
	abLinkChanged[eUser] = true;
	refreshAttitudes(abLinkChanged);
}
// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>

// Called by CvUnit::setXY when a unit has moved onto a portal feature
void PortalNetwork::unitEntered(CvUnit& kUnit, CvPlot const& kPlot)
{
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (!m_bInitialized || !isSourcePresent())
		return;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	int const iPortal = findPortal(kPlot.getX(), kPlot.getY());
	if (iPortal < 0)
		return;
	Portal& kPortal = m_portals[iPortal];
	if (kPortal.eWorld == NO_PORTALWORLD || kPortal.iFindCooldown > 0)
		return;
	PlayerTypes const eOwner = kUnit.getOwner();
	CvPlayer& kOwner = GET_PLAYER(eOwner);
	if (!kOwner.isMajorCiv() || kUnit.getDomainType() != DOMAIN_LAND ||
		kUnit.isAnimal())
	{
		return;
	}
	// Anyone can use a mist in unclaimed territory; otherwise only the owner.
	if (kPlot.isOwned() && kPlot.getTeam() != kUnit.getTeam())
		return;
	CvPortalWorldInfo const& kWorld = GC.getInfo(kPortal.eWorld);
	/*	The cooldown starts whether the unit finds anything or not. Otherwise,
		one could shuttle a unit in and out until something turns up. Also
		keeps the recruit created below from triggering this function again. */
	static int const iPORTAL_FIND_COOLDOWN = GC.getDefineINT("PORTAL_FIND_COOLDOWN", 10);
	kPortal.iFindCooldown = std::max(1,
			(iPORTAL_FIND_COOLDOWN * GC.getGame().getSpeedPercent()) / 100);
	if (!SyncRandSuccess100(kWorld.get(CvPortalWorldInfo::FindProb)))
		return;
	CvWString const szRemoteCity(kWorld.getRemoteCityName(kPortal.iRemoteCity));
	if (SyncRandSuccess100(kWorld.get(CvPortalWorldInfo::FindRecruitPercent)))
	{
		UnitTypes const eRecruit = chooseUnit(kPortal, eOwner, false);
		if (eRecruit != NO_UNIT)
		{
			CvUnit* pRecruit = kOwner.initUnit(eRecruit, kPlot.getX(), kPlot.getY());
			if (pRecruit != NULL)
			{
				announce(gDLL->getText("TXT_KEY_PORTAL_FIND_RECRUIT",
						kUnit.getNameKey(), pRecruit->getNameKey(),
						szRemoteCity.GetCString()), &kPlot, eOwner);
				return;
			}
		}
	}
	int const iGoldMin = kWorld.get(CvPortalWorldInfo::FindGoldMin);
	int const iGoldMax = kWorld.get(CvPortalWorldInfo::FindGoldMax);
	// <XANA 12-07-2026: ChatGPT handle the full Portal Mist gold range>
	int const iGoldOutcomes = std::max(1, iGoldMax - iGoldMin + 1);
	int iGold = iGoldMin;
	if (iGoldOutcomes > CvRandom::getRange())
	{
		// All 65,536 signed-short values span two equal halves.
		int const iHalf = iGoldOutcomes / 2;
		iGold += SyncRandNum(2) * iHalf;
		iGold += SyncRandNum(iHalf);
	}
	else iGold += SyncRandNum(iGoldOutcomes);
	// </XANA 12-07-2026: ChatGPT handle the full Portal Mist gold range>
	iGold = (iGold * (100 + kPortal.iFluctuation)) / 100;
	if (iGold <= 0)
		return;
	kOwner.changeGold(iGold);
	announce(gDLL->getText("TXT_KEY_PORTAL_FIND_GOLD", kUnit.getNameKey(), iGold,
			szRemoteCity.GetCString()), &kPlot, eOwner);
}


FeatureTypes PortalNetwork::getPortalFeature() const
{
	FOR_EACH_ENUM(Feature)
	{
		if (GC.getInfo(eLoopFeature).isPortal())
			return eLoopFeature;
	}
	return NO_FEATURE;
}


PortalNetwork::Portal const* PortalNetwork::getPortal(CvPlot const& kPlot) const
{
	int const iPortal = findPortal(kPlot.getX(), kPlot.getY());
	return (iPortal < 0 ? NULL : &m_portals[iPortal]);
}


CvCity* PortalNetwork::getManagingCity(Portal const& kPortal) const
{
	if (kPortal.eUser == NO_PLAYER || kPortal.iCity < 0)
		return NULL;
	return GET_PLAYER(kPortal.eUser).getCity(kPortal.iCity);
}


bool PortalNetwork::isTradeUnlocked(Portal const& kPortal) const
{
	if (kPortal.eWorld == NO_PORTALWORLD || kPortal.eUser == NO_PLAYER)
		return false;
	CvPortalWorldInfo const& kWorld = GC.getInfo(kPortal.eWorld);
	if (!kWorld.isTradeTechValid())
		return false;
	TechTypes const eTech = kWorld.getTradeTech();
	return (eTech == NO_TECH || GET_TEAM(kPortal.eUser).isHasTech(eTech));
}


/* A cached link can go stale before the next turn's updateLinks. Do not
   select a new managing city here; only reject a link that's been disrupted. */
CvCity const* PortalNetwork::getActiveManagingCity(Portal const& kPortal,
	CvPlot const& kPlot, PlayerTypes ePlayer) const
{
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (!isSourcePresent() || ePlayer == NO_PLAYER || kPortal.eStatus != PORTAL_ACTIVE ||
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
			// <XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
			kPortal.eWorld == NO_PORTALWORLD ||
			// </XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
		kPortal.eUser != ePlayer || kPlot.getOwner() != ePlayer ||
		!kPlot.isPortal() || kPlot.getPlotGroup(ePlayer) == NULL)
	{
		return NULL;
	}
	CvCity const* pCity = getManagingCity(kPortal);
	if (pCity == NULL || pCity->isDisorder() ||
		!kPlot.isSamePlotGroup(pCity->getPlot(), ePlayer) ||
		kPlot.isVisibleEnemyUnit(ePlayer))
	{
		return NULL;
	}
	return pCity;
}


int PortalNetwork::countActiveLinks(PlayerTypes ePlayer) const
{
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (!isSourcePresent())
		return 0;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	int iLinks = 0;
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		Portal const& kPortal = m_portals[i];
		if (kPortal.eStatus != PORTAL_ACTIVE || kPortal.eUser != ePlayer)
			continue;
		CvPlot const& kPlot = GC.getMap().getPlot(kPortal.iX, kPortal.iY);
		if (getActiveManagingCity(kPortal, kPlot, ePlayer) != NULL)
			iLinks++;
	}
	return iLinks;
}


bool PortalNetwork::isLinked(CvPlot const& kPlot, PlayerTypes ePlayer) const
{
	Portal const* pPortal = getPortal(kPlot);
	return (pPortal != NULL &&
			getActiveManagingCity(*pPortal, kPlot, ePlayer) != NULL);
}


int PortalNetwork::getBaseTradeProfit(Portal const& kPortal) const
{
	if (kPortal.eWorld == NO_PORTALWORLD)
		return 0;
	return std::max(0, (GC.getInfo(kPortal.eWorld).get(CvPortalWorldInfo::TradeProfit) *
			(100 + kPortal.iFluctuation)) / 100);
}

/*	Several links don't add up; kCity gets the best that is available to it:
	the full profit of a portal that it manages or a share of the profit
	of a portal managed by a city that kCity is connected to. */
int PortalNetwork::getTradeProfit(CvCity const& kCity, Portal const** ppPortal,
	int* piSharePercent) const
{
	if (ppPortal != NULL)
		*ppPortal = NULL;
	if (piSharePercent != NULL)
		*piSharePercent = 0;
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (!isSourcePresent() || m_portals.empty() || kCity.isDisorder())
		return 0;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	static int const iPORTAL_CONNECTED_CITY_PERCENT = range(GC.getDefineINT(
			"PORTAL_CONNECTED_CITY_PERCENT", 50), 0, 100);
	PlayerTypes const eOwner = kCity.getOwner();
	int iBestProfit = 0;
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		Portal const& kPortal = m_portals[i];
		if (kPortal.eStatus != PORTAL_ACTIVE || kPortal.eUser != eOwner ||
			!isTradeUnlocked(kPortal))
		{
			continue;
		}
		CvPlot const& kPlot = GC.getMap().getPlot(kPortal.iX, kPortal.iY);
		CvCity const* pManagingCity = getActiveManagingCity(kPortal, kPlot, eOwner);
		if (pManagingCity == NULL)
			continue;
		int iSharePercent = 0;
		if (pManagingCity->getID() == kCity.getID())
			iSharePercent = 100;
		else if (iPORTAL_CONNECTED_CITY_PERCENT > 0 &&
			kCity.isConnectedTo(*pManagingCity))
		{
			iSharePercent = iPORTAL_CONNECTED_CITY_PERCENT;
		}
		int const iProfit = (getBaseTradeProfit(kPortal) * iSharePercent) / 100;
		if (iProfit > iBestProfit)
		{
			iBestProfit = iProfit;
			if (ppPortal != NULL)
				*ppPortal = &kPortal;
			if (piSharePercent != NULL)
				*piSharePercent = iSharePercent;
		}
	}
	return iBestProfit;
}


int PortalNetwork::getUserAttitude(PlayerTypes eFromPlayer, PlayerTypes eTowardPlayer) const
{
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (!isSourcePresent() || m_portals.empty())
		return 0;
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	// Personality rather than leader type, as for all other attitude modifiers.
	CvPortalLeaderInfo const* pInfo = getLeaderInfo(
			GET_PLAYER(eFromPlayer).getPersonalityType());
	if (pInfo == NULL)
		return 0;
	int const iAttitude = pInfo->get(CvPortalLeaderInfo::UserAttitude);
	if (iAttitude == 0 || countActiveLinks(eTowardPlayer) <= 0)
		return 0;
	return iAttitude;
}

/*	Each linked mist beyond the first makes portal events more frequent
	(and that's all that additional mists do). */
int PortalNetwork::getEventWeightPercent(PlayerTypes ePlayer) const
{
	static int const iPORTAL_EVENT_WEIGHT_PER_LINK = GC.getDefineINT(
			"PORTAL_EVENT_WEIGHT_PER_LINK", 50);
	static int const iPORTAL_EVENT_WEIGHT_MAX = GC.getDefineINT(
			"PORTAL_EVENT_WEIGHT_MAX", 300);
	int const iLinks = countActiveLinks(ePlayer);
	if (iLinks <= 1)
		return 100;
	// <XANA 12-07-2026: ChatGPT keep Portal event weights within RNG bounds>
	// An additional link can only increase event frequency. A negative
	// configured bonus must not become a negative trigger weight.
	__int64 const iWeightMax = std::max(100, iPORTAL_EVENT_WEIGHT_MAX);
	__int64 const iWeightPerLink = std::max(0, iPORTAL_EVENT_WEIGHT_PER_LINK);
	return static_cast<int>(std::min(iWeightMax, 100 + (iLinks - 1) * iWeightPerLink));
	// </XANA 12-07-2026: ChatGPT keep Portal event weights within RNG bounds>
}


CvPortalLeaderInfo const* PortalNetwork::getLeaderInfo(PlayerTypes ePlayer) const
{
	return getLeaderInfo(GET_PLAYER(ePlayer).getLeaderType());
}


CvPortalLeaderInfo const* PortalNetwork::getLeaderInfo(LeaderHeadTypes eLeader) const
{
	if (eLeader == NO_LEADER)
		return NULL;
	if (m_aeLeaderInfo.size() != (size_t)GC.getNumLeaderHeadInfos())
	{	// Set up the cache
		m_aeLeaderInfo.assign(GC.getNumLeaderHeadInfos(), NO_PORTALLEADER);
		FOR_EACH_ENUM(PortalLeader)
		{
			LeaderHeadTypes const eInfoLeader = GC.getInfo(eLoopPortalLeader).getLeader();
			if (eInfoLeader != NO_LEADER)
				m_aeLeaderInfo[eInfoLeader] = eLoopPortalLeader;
		}
	}
	PortalLeaderTypes const eInfo = m_aeLeaderInfo[eLeader];
	if (eInfo == NO_PORTALLEADER)
		return NULL;
	return &GC.getInfo(eInfo);
}


bool PortalNetwork::spawnPortal(CvPlot& kPlot, PlayerTypes eCalibrateFor, bool bForce)
{
	if (eCalibrateFor < NO_PLAYER || eCalibrateFor >= MAX_PLAYERS)
		return false;
	FeatureTypes const eFeature = getPortalFeature();
	if (eFeature == NO_FEATURE || !isValidSite(kPlot, bForce))
		return false;
	// addPortal (via featureChanged) will take it from here
	m_eCalibrateNext = eCalibrateFor;
	kPlot.setFeatureType(eFeature);
	m_eCalibrateNext = NO_PLAYER;
	return kPlot.isPortal();
}


bool PortalNetwork::removePortal(CvPlot& kPlot)
{
	if (!kPlot.isPortal())
		return false;
	kPlot.setFeatureType(NO_FEATURE); // featureChanged will erase the data
	return true;
}


bool PortalNetwork::recalibrate(CvPlot const& kPlot, PlayerTypes eCalibrateFor)
{
	if (eCalibrateFor < NO_PLAYER || eCalibrateFor >= MAX_PLAYERS)
		return false;
	int const iPortal = findPortal(kPlot.getX(), kPlot.getY());
	if (iPortal < 0)
		return false;
	// <XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
	Portal& kPortal = m_portals[iPortal];
	PlayerTypes const eUser = kPortal.eUser;
	bool const bWasLinked = (getActiveManagingCity(kPortal, kPlot, eUser) != NULL);
	calibrate(kPortal, eCalibrateFor);
	bool const bIsLinked = (getActiveManagingCity(kPortal, kPlot, eUser) != NULL);
	if (kPortal.eStatus == PORTAL_ACTIVE)
		GET_PLAYER(eUser).updateTradeRoutes();
	if (bWasLinked != bIsLinked)
		refreshFeatureAttitude(eUser, bIsLinked ? &kPlot : NULL);
	// </XANA 12-08-2026: ChatGPT exclude mists without a destination from live links>
	return true;
}


int PortalNetwork::findPortal(int iX, int iY) const
{
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		if (m_portals[i].iX == iX && m_portals[i].iY == iY)
			return (int)i;
	}
	return -1;
}


void PortalNetwork::addPortal(CvPlot const& kPlot)
{
	if (findPortal(kPlot.getX(), kPlot.getY()) >= 0)
		return;
	Portal kPortal;
	kPortal.iX = kPlot.getX();
	kPortal.iY = kPlot.getY();
	kPortal.iTurnCreated = GC.getGame().getGameTurn();
	calibrate(kPortal, m_eCalibrateNext);
	updateLink(kPortal);
	m_portals.push_back(kPortal);
}

/*	Makes sure that there is data for every portal feature on the map
	and only for those. */
void PortalNetwork::syncWithMap()
{
	CvMap const& kMap = GC.getMap();
	for (int i = getNumPortals() - 1; i >= 0; i--)
	{
		if (!kMap.isPlot(m_portals[i].iX, m_portals[i].iY) ||
			!kMap.getPlot(m_portals[i].iX, m_portals[i].iY).isPortal())
		{
			m_portals.erase(m_portals.begin() + i);
		}
	}
	FOR_EACH_ENUM(PlotNum)
	{
		CvPlot const& kPlot = kMap.getPlotByIndex(eLoopPlotNum);
		if (kPlot.isPortal())
			addPortal(kPlot);
	}
}

/*	Chooses the world that the portal leads to - from the list of the
	leader of eCalibrateFor - and a city in that world. */
void PortalNetwork::calibrate(Portal& kPortal, PlayerTypes eCalibrateFor)
{
	kPortal.eWorld = NO_PORTALWORLD;
	kPortal.iRemoteCity = -1;
	kPortal.iFluctuation = 0;
	int const iWorlds = GC.getNumPortalWorldInfos();
	if (iWorlds <= 0)
		return;
	if (eCalibrateFor == NO_PLAYER)
	{
		CvPlot const& kPlot = GC.getMap().getPlot(kPortal.iX, kPortal.iY);
		if (kPlot.isOwned() && GET_PLAYER(kPlot.getOwner()).isMajorCiv())
			eCalibrateFor = kPlot.getOwner();
		else eCalibrateFor = closestMajorCiv(kPlot);
	}
	std::vector<int> aiWeights(iWorlds, 0);
	int const iMaxWeight = CvRandom::getRange();
	int iTotalWeight = 0;
	if (eCalibrateFor != NO_PLAYER)
	{
		CvPortalLeaderInfo const* pInfo = getLeaderInfo(eCalibrateFor);
		if (pInfo != NULL)
		{
			FOR_EACH_ENUM(PortalWorld)
			{
				int const iWeight = std::max(0,
						pInfo->getWorldWeight(eLoopPortalWorld));
				// Reject the pool before either addition or the RNG can overflow.
				if (iWeight > iMaxWeight - iTotalWeight)
				{
					FAssertMsg(false, "Portal Mist world weights exceed the synchronized RNG range");
					return; // The portal is still uncalibrated.
				}
				aiWeights[eLoopPortalWorld] = iWeight;
				iTotalWeight += iWeight;
			}
		}
	}
	if (iTotalWeight <= 0)
	{	// A leader without ties to any particular world: Any world will do.
		if (iWorlds > iMaxWeight)
		{
			FAssertMsg(false, "Portal Mist world count exceeds the synchronized RNG range");
			return;
		}
		aiWeights.assign(iWorlds, 1);
		iTotalWeight = iWorlds;
	}
	int iRoll = SyncRandNum(iTotalWeight);
	FOR_EACH_ENUM(PortalWorld)
	{
		iRoll -= aiWeights[eLoopPortalWorld];
		if (iRoll < 0)
		{
			kPortal.eWorld = eLoopPortalWorld;
			break;
		}
	}
	if (kPortal.eWorld == NO_PORTALWORLD)
	{
		FErrorMsg("Failed to choose a portal world");
		return;
	}
	CvPortalWorldInfo const& kWorld = GC.getInfo(kPortal.eWorld);
	if (kWorld.getNumRemoteCities() > 0)
		kPortal.iRemoteCity = SyncRandNum(kWorld.getNumRemoteCities());
	kPortal.iFluctuation = range(0,
			kWorld.get(CvPortalWorldInfo::FluctuationMin),
			kWorld.get(CvPortalWorldInfo::FluctuationMax));
}


PlayerTypes PortalNetwork::closestMajorCiv(CvPlot const& kPlot) const
{
	PlayerTypes eBestPlayer = NO_PLAYER;
	int iBestDist = MAX_INT;
	for (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)
	{
		CvPlot const* pCenter = (itPlayer->getCapital() != NULL ?
				itPlayer->getCapital()->plot() : itPlayer->getStartingPlot());
		if (pCenter == NULL)
			continue;
		int const iDist = plotDistance(&kPlot, pCenter);
		if (iDist < iBestDist)
		{
			iBestDist = iDist;
			eBestPlayer = itPlayer->getID();
		}
	}
	return eBestPlayer;
}

/*	Whether a leader that the mists depend on is alive in the game.
	The out-param is the number of cities that those leaders own. */
bool PortalNetwork::checkSourcePresent(int* piSourceCities) const
{
	bool bFound = false;
	int iCities = 0;
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	// An alive change can be visible before CvAgents refreshes its iterators.
	FOR_EACH_ENUM(CivPlayer)
	{
		CvPlayer const& kPlayer = GET_PLAYER(static_cast<PlayerTypes>(eLoopCivPlayer));
		if (!kPlayer.isAlive())
			continue;
		CvPortalLeaderInfo const* pInfo = getLeaderInfo(kPlayer.getLeaderType());
		if (pInfo != NULL && pInfo->get(CvPortalLeaderInfo::Source))
		{
			if (piSourceCities == NULL)
				return true;
			bFound = true;
			iCities += kPlayer.getNumCities();
		}
	}
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (piSourceCities != NULL)
		*piSourceCities = iCities;
	// For testing, and for games that aren't supposed to depend on a source.
	static bool const bPORTAL_REQUIRE_SOURCE = GC.getDefineBOOL(
			"PORTAL_REQUIRE_SOURCE", true);
	return (bFound || !bPORTAL_REQUIRE_SOURCE);
}


// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
bool PortalNetwork::sourceLeaderChanged(LeaderHeadTypes eOldLeader, LeaderHeadTypes eNewLeader)
{
	if (!m_bInitialized || !m_bSourcePresent || eOldLeader == eNewLeader)
		return false;
	CvPortalLeaderInfo const* pOldInfo = getLeaderInfo(eOldLeader);
	CvPortalLeaderInfo const* pNewInfo = getLeaderInfo(eNewLeader);
	if ((pOldInfo == NULL || !pOldInfo->get(CvPortalLeaderInfo::Source)) &&
		(pNewInfo == NULL || !pNewInfo->get(CvPortalLeaderInfo::Source)))
	{
		return false;
	}
	return refreshSourceAvailability();
}


bool PortalNetwork::refreshSourceAvailability()
{
	if (!m_bInitialized)
		return false;
	bool const bAvailable = m_bSourcePresent && checkSourcePresent();
	bool const bChanged = (m_bSourceAvailable != bAvailable);
	m_bSourceAvailable = bAvailable;
	return bChanged;
}
// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>


void PortalNetwork::sourceArrived()
{
	ensureStartPortals();
	announce(gDLL->getText("TXT_KEY_PORTAL_SOURCE_ARRIVED"), NULL, NO_PLAYER, false);
}


void PortalNetwork::sourceBanished()
{
	// (updateLinks will set every portal to dormant)
	announce(gDLL->getText("TXT_KEY_PORTAL_SOURCE_BANISHED"));
}

/*	Places the mists that some leaders are guaranteed to have near their
	capital (or near their starting plot while they have no city). */
void PortalNetwork::ensureStartPortals()
{
	static int const iPORTAL_START_RANGE = std::max(1, GC.getDefineINT(
			"PORTAL_START_RANGE", 2));
	for (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)
	{
		CvPortalLeaderInfo const* pInfo = getLeaderInfo(itPlayer->getID());
		if (pInfo == NULL)
			continue;
		int const iWanted = pInfo->get(CvPortalLeaderInfo::StartPortals);
		if (iWanted <= 0)
			continue;
		CvPlot const* pCenter = (itPlayer->getCapital() != NULL ?
				itPlayer->getCapital()->plot() : itPlayer->getStartingPlot());
		if (pCenter == NULL)
			continue;
		int iFound = 0;
		for (SquareIter itPlot(*pCenter, iPORTAL_START_RANGE, false);
			itPlot.hasNext(); ++itPlot)
		{
			if (itPlot->isPortal())
				iFound++;
		}
		/*	Second pass: Rather replace a forest (or whichever feature)
			than break the guarantee. */
		for (int iPass = 0; iPass < 2 && iFound < iWanted; iPass++)
		{
			bool const bIgnoreFeature = (iPass == 1);
			std::vector<CvPlot*> apSites;
			for (SquareIter itPlot(*pCenter, iPORTAL_START_RANGE, false);
				itPlot.hasNext(); ++itPlot)
			{
				if (itPlot->sameArea(*pCenter) && isValidSite(*itPlot, bIgnoreFeature))
					apSites.push_back(&*itPlot);
			}
			while (iFound < iWanted && !apSites.empty())
			{
				int const iPick = SyncRandNum((int)apSites.size());
				// (Min. distance: Checked again b/c we may have just placed a mist)
				if (spawnPortal(*apSites[iPick], itPlayer->getID(), bIgnoreFeature))
					iFound++;
				apSites.erase(apSites.begin() + iPick);
			}
		}
	}
}


bool PortalNetwork::isValidSite(CvPlot const& kPlot, bool bIgnoreFeature) const
{
	FeatureTypes const eFeature = getPortalFeature();
	if (eFeature == NO_FEATURE)
		return false;
	if (kPlot.isWater() || kPlot.isImpassable() || kPlot.isPortal() ||
		kPlot.isImproved() || kPlot.getBonusType() != NO_BONUS ||
		// Checks the terrain types allowed through XML; rules out cities and peaks.
		!kPlot.canHaveFeature(eFeature, bIgnoreFeature))
	{
		return false;
	}
	static int const iPORTAL_MIN_DISTANCE = GC.getDefineINT("PORTAL_MIN_DISTANCE", 4);
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		if (plotDistance(kPlot.getX(), kPlot.getY(),
			m_portals[i].iX, m_portals[i].iY) < iPORTAL_MIN_DISTANCE)
		{
			return false;
		}
	}
	return true;
}

/*	Samples plots at random. Cheaper than enumerating all valid sites,
	and it lets us prefer claimed territory (where the mist will matter
	right away) without ruling out the wilderness. */
bool PortalNetwork::spawnRandomPortal()
{
	CvMap const& kMap = GC.getMap();
	int const iAttempts = 100;
	for (int i = 0; i < iAttempts; i++)
	{
		CvPlot& kPlot = kMap.getPlotByIndex(SyncRandNum(kMap.numPlots()));
		if (i < (2 * iAttempts) / 3 && !kPlot.isOwned())
			continue;
		if (isValidSite(kPlot, false))
			return spawnPortal(kPlot);
	}
	return false;
}


bool PortalNetwork::fadeRandomPortal()
{
	if (m_portals.empty())
		return false;
	Portal const& kPortal = m_portals[SyncRandNum(getNumPortals())];
	return removePortal(GC.getMap().getPlot(kPortal.iX, kPortal.iY));
}


void PortalNetwork::updateLink(Portal& kPortal) const
{
	kPortal.eUser = NO_PLAYER;
	kPortal.iCity = -1;
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	if (!isSourcePresent())
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	{
		kPortal.eStatus = PORTAL_DORMANT;
		return;
	}
	CvPlot const& kPlot = GC.getMap().getPlot(kPortal.iX, kPortal.iY);
	PlayerTypes const eOwner = kPlot.getOwner();
	if (eOwner == NO_PLAYER || !GET_PLAYER(eOwner).isMajorCiv())
	{
		kPortal.eStatus = PORTAL_WILD;
		return;
	}
	kPortal.eUser = eOwner;
	/*	The managing city: closest city of the owner on the same trade network.
		That requires a route or river on the mist's plot. */
	CvCity const* pBestCity = NULL;
	if (kPlot.getPlotGroup(eOwner) != NULL)
	{
		int iBestDist = MAX_INT;
		FOR_EACH_CITY(pCity, GET_PLAYER(eOwner))
		{
			if (!kPlot.isSamePlotGroup(pCity->getPlot(), eOwner))
				continue;
			int const iDist = plotDistance(&kPlot, pCity->plot());
			if (iDist < iBestDist)
			{
				iBestDist = iDist;
				pBestCity = pCity;
			}
		}
	}
	if (pBestCity == NULL)
	{
		kPortal.eStatus = PORTAL_UNCONNECTED;
		return;
	}
	kPortal.iCity = pBestCity->getID();
	if (kPlot.isVisibleEnemyUnit(eOwner))
		kPortal.eStatus = PORTAL_BLOCKED;
	else if (pBestCity->isDisorder())
		kPortal.eStatus = PORTAL_DISORDER;
	else kPortal.eStatus = PORTAL_ACTIVE;
}

/*	Recomputes the link state of all portals and lets the cities of the
	(old and new) users recalculate their trade yield. */
// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
void PortalNetwork::updateLinks(bool bRecomputeLinks)
{
	bool abUpdate[MAX_PLAYERS] = {};
	int const iPasses = (bRecomputeLinks ? 2 : 1);
	for (int iPass = 0; iPass < iPasses; iPass++)
	{
		for (size_t i = 0; i < m_portals.size(); i++)
		{
			Portal& kPortal = m_portals[i];
			if (iPass == 1)
				updateLink(kPortal);
			if (kPortal.eStatus == PORTAL_ACTIVE && kPortal.eUser != NO_PLAYER)
				abUpdate[kPortal.eUser] = true;
		}
	}
	for (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)
	{
		// <XANA 12-07-2026: ChatGPT refresh Portal trade without reselecting partners>
		if (!itPlayer->isAlive() || !abUpdate[itPlayer->getID()])
			continue;
		if (bRecomputeLinks)
			itPlayer->updateTradeRoutes();
		else
		{
			FOR_EACH_CITY_VAR(pCity, *itPlayer)
				pCity->updateTradeYields();
		}
		// </XANA 12-07-2026: ChatGPT refresh Portal trade without reselecting partners>
	}
}
// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>

// <XANA 12-07-2026: ChatGPT refresh Portal trade before player turn accounting>
void PortalNetwork::refreshTradeYields(CvPlayer& kPlayer) const
{
	if (!isSourcePresent())
		return;
	for (size_t i = 0; i < m_portals.size(); i++)
	{
		Portal const& kPortal = m_portals[i];
		if (kPortal.eStatus != PORTAL_ACTIVE || kPortal.eUser != kPlayer.getID())
			continue;
		// The live link may have been disrupted or restored since the last yield update.
		// Reuse the stored ordinary trade partners without rewriting the scheduled links.
		FOR_EACH_CITY_VAR(pCity, kPlayer)
			pCity->updateTradeYields();
		return;
	}
}
// </XANA 12-07-2026: ChatGPT refresh Portal trade before player turn accounting>

// <XANA 12-07-2026: ChatGPT refresh Portal diplomacy without mutating trade memory>
// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
void PortalNetwork::refreshAttitudes(bool const* abLinkChanged) const
{
	for (PlayerAIIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)
	{
		if (abLinkChanged != NULL)
		{
			CvPortalLeaderInfo const* pInfo = getLeaderInfo(itPlayer->getPersonalityType());
			if (pInfo == NULL || pInfo->get(CvPortalLeaderInfo::UserAttitude) == 0)
				continue;
		}
		for (PlayerIter<MAJOR_CIV> itTarget; itTarget.hasNext(); ++itTarget)
		{
			if (abLinkChanged == NULL || abLinkChanged[itTarget->getID()])
				itPlayer->AI_updateAttitude(itTarget->getID(), false);
		}
	}
}
// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
// </XANA 12-07-2026: ChatGPT refresh Portal diplomacy without mutating trade memory>

/*	Something comes through an active portal on its own accord:
	raiders, or recruits for the managing city. */
void PortalNetwork::doArrival(Portal const& kPortal)
{
	CvCity const* pCity = getManagingCity(kPortal);
	if (pCity == NULL || kPortal.eWorld == NO_PORTALWORLD)
		return;
	PlayerTypes const eUser = kPortal.eUser;
	CvPortalWorldInfo const& kWorld = GC.getInfo(kPortal.eWorld);
	CvWString const szRemoteCity(kWorld.getRemoteCityName(kPortal.iRemoteCity));
	CvPlot& kMist = GC.getMap().getPlot(kPortal.iX, kPortal.iY);
	if (!GC.getGame().isOption(GAMEOPTION_NO_BARBARIANS) &&
		SyncRandSuccess100(kWorld.get(CvPortalWorldInfo::RaidPercent)))
	{
		UnitTypes const eRaider = chooseUnit(kPortal, eUser, true);
		// The raiders emerge in the mist unless someone is standing there
		CvPlot const* pRaidPlot = (kMist.isUnit() ? NULL : &kMist);
		if (pRaidPlot == NULL)
		{
			FOR_EACH_ADJ_PLOT(kMist)
			{
				if (!pAdj->isWater() && !pAdj->isImpassable() && !pAdj->isCity() &&
					!pAdj->isUnit() && pAdj->sameArea(kMist))
				{
					pRaidPlot = pAdj;
					break;
				}
			}
		}
		if (eRaider != NO_UNIT && pRaidPlot != NULL)
		{
			GET_PLAYER(BARBARIAN_PLAYER).initUnit(eRaider,
					pRaidPlot->getX(), pRaidPlot->getY(), UNITAI_ATTACK);
			announce(gDLL->getText("TXT_KEY_PORTAL_RAID", szRemoteCity.GetCString(),
					pCity->getNameKey()), &kMist, eUser, false);
			return;
		}
	}
	UnitTypes const eRecruit = chooseUnit(kPortal, eUser, false);
	if (eRecruit == NO_UNIT)
		return;
	CvUnit const* pRecruit = GET_PLAYER(eUser).initUnit(eRecruit,
			pCity->getX(), pCity->getY());
	if (pRecruit == NULL)
		return;
	announce(gDLL->getText("TXT_KEY_PORTAL_ARRIVAL", pRecruit->getNameKey(),
			szRemoteCity.GetCString(), pCity->getNameKey()), pCity->plot(), eUser);
}

/*	Weighted random choice among the unit classes that the portal's world
	can send, limited to land units that eForPlayer has the tech for. */
UnitTypes PortalNetwork::chooseUnit(Portal const& kPortal, PlayerTypes eForPlayer,
	bool bRaider) const
{
	if (kPortal.eWorld == NO_PORTALWORLD)
		return NO_UNIT;
	CvPortalWorldInfo const& kWorld = GC.getInfo(kPortal.eWorld);
	if (bRaider ? !kWorld.isAnyRaider() : !kWorld.isAnyRecruit())
		return NO_UNIT;
	CvCivilization const& kCiv = GET_PLAYER(bRaider ? BARBARIAN_PLAYER : eForPlayer).
			getCivilization();
	CvTeam const& kTechTeam = GET_TEAM(eForPlayer);
	std::vector<UnitTypes> aeUnits;
	std::vector<int> aiWeights;
	int iTotalWeight = 0;
	FOR_EACH_ENUM(UnitClass)
	{
		int const iWeight = (bRaider ? kWorld.getRaiderWeight(eLoopUnitClass) :
				kWorld.getRecruitWeight(eLoopUnitClass));
		if (iWeight <= 0)
			continue;
		UnitTypes const eUnit = kCiv.getUnit(eLoopUnitClass);
		if (eUnit == NO_UNIT)
			continue;
		CvUnitInfo const& kUnit = GC.getInfo(eUnit);
		if (kUnit.getDomainType() != DOMAIN_LAND)
			continue;
		TechTypes const eTech = kUnit.getPrereqAndTech();
		if (eTech != NO_TECH && !kTechTeam.isHasTech(eTech))
			continue;
		// <XANA 12-05-2026: ChatGPT Portal unit technology prerequisites>
		// Additional required techs apply to recruits and raiders alike.
		bool bMissingTech = false;
		for (int i = 0; i < kUnit.getNumPrereqAndTechs(); i++)
		{
			if (!kTechTeam.isHasTech(kUnit.getPrereqAndTechs(i)))
			{
				bMissingTech = true;
				break;
			}
		}
		if (bMissingTech)
			continue;
		// </XANA 12-05-2026: ChatGPT Portal unit technology prerequisites>
		if (iWeight > CvRandom::getRange() - iTotalWeight)
		{
			FAssertMsg(false, "Portal Mist unit weights exceed the synchronized RNG range");
			return NO_UNIT;
		}
		aeUnits.push_back(eUnit);
		aiWeights.push_back(iWeight);
		iTotalWeight += iWeight;
	}
	if (iTotalWeight <= 0)
		return NO_UNIT;
	int iRoll = SyncRandNum(iTotalWeight);
	for (size_t i = 0; i < aeUnits.size(); i++)
	{
		iRoll -= aiWeights[i];
		if (iRoll < 0)
			return aeUnits[i];
	}
	return NO_UNIT;
}

// ePlayer: recipient; NO_PLAYER: all major civs.
void PortalNetwork::announce(CvWString const& szText, CvPlot const* pPlot,
	PlayerTypes ePlayer, bool bGood) const
{
	ColorTypes const eColor = GC.getColorType(bGood ? "GREEN" : "RED");
	for (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)
	{
		if (ePlayer != NO_PLAYER && itPlayer->getID() != ePlayer)
			continue;
		if (pPlot != NULL)
		{
			gDLL->UI().addMessage(itPlayer->getID(), false, -1, szText, *pPlot,
					NULL, MESSAGE_TYPE_MINOR_EVENT, NULL, eColor);
		}
		else
		{
			gDLL->UI().addMessage(itPlayer->getID(), false, -1, szText,
					NULL, MESSAGE_TYPE_MAJOR_EVENT, NULL, eColor);
		}
	}
}

// Adjusts a per-turn probability to the game speed
int PortalNetwork::scaleProb(int iProb)
{
	if (iProb <= 0)
		return 0;
	return std::max(1, (iProb * 100) / std::max(1, GC.getGame().getSpeedPercent()));
}
