#pragma once

#ifndef PORTAL_NETWORK_H
#define PORTAL_NETWORK_H

/*	mlp.portal: Off-map functionality tied to Portal Mist features - i.e.
	features with the bPortal flag in Civ4FeatureInfos.xml.

	A Portal Mist leads to a single off-map world (CvPortalWorldInfo), chosen
	from the list of the leader the mist was calibrated for. The mists owe their
	existence to a "portal source" leader (CvPortalLeaderInfo::Source); while no
	such leader is alive in the game, the mists don't appear and those that are
	left lie dormant and gradually fade.

	What a mist does while the source is present:
	*	Trade: A mist inside a player's borders that is on the trade network of
		one of that player's cities is linked to (managed by) the closest such
		city. Given the world's prereq tech, the managing city receives the
		world's trade profit as extra trade-route commerce, and cities connected
		to the managing city receive a share (PORTAL_CONNECTED_CITY_PERCENT).
		The link is suspended while an enemy unit stands in the mist, while
		the managing city is in disorder and when the road (or river) connection
		is cut.
	*	Arrivals: Recruits (or raiders) from the remote world occasionally come
		through a linked mist on their own. No tech requirement.
	*	Finds: A unit that walks into a mist in its owner's or in unowned
		territory may bring back gold or a recruit.
	*	Events: A plot event trigger that requires a portal feature can only
		pick a mist that is linked for the player in question, and its weight
		increases with the number of that player's linked mists.
	Several mists don't add up, except for the event weight; a city uses the
	most profitable link available to it.

	The feature on the map is the authority on whether a portal exists; this
	class merely attaches state to it. Features placed or removed by events,
	map scripts or WorldBuilder are picked up through CvPlot::setFeatureType.

	All state is kept here (i.e. with CvGame), not with any player, so that it
	doesn't depend on the portal source occupying a player slot. */

class CvPlot;
// <XANA 12-07-2026: ChatGPT refresh Portal trade before player turn accounting>
class CvPlayer;
// </XANA 12-07-2026: ChatGPT refresh Portal trade before player turn accounting>
class CvCity;
class CvUnit;
class FDataStreamBase;

enum PortalStatusTypes
{
	// No portal source alive in the game
	PORTAL_DORMANT,
	// Not inside anyone's borders. Units can still enter and find things.
	PORTAL_WILD,
	// Owned, but not on the trade network of any of the owner's cities
	PORTAL_UNCONNECTED,
	// Enemy unit in the mist
	PORTAL_BLOCKED,
	// Managing city in disorder
	PORTAL_DISORDER,
	// Linked to a city
	PORTAL_ACTIVE,
	NUM_PORTAL_STATUS_TYPES
};

class PortalNetwork
{
public:
	struct Portal
	{
		Portal();
		int iX, iY;
		PortalWorldTypes eWorld; // NO_PORTALWORLD: leads nowhere
		int iRemoteCity; // index into the world's list of remote cities
		int iFluctuation; // current percent modifier for trade profit and gold
		int iFindCooldown; // turns until a unit can find something again
		int iTurnCreated;
		/*	Link state. Recomputed once per game turn (updateLinks), saved so
			that it's valid immediately after loading. */
		PortalStatusTypes eStatus;
		PlayerTypes eUser; // owner of the plot as of the last update
		int iCity; // ID of the managing city of eUser, -1 if none.
	};

	PortalNetwork();
	void reset();
	/*	Syncs with the map and handles the arrival of the portal source if it
		is present from the start. Safe to call more than once. */
	void init();
	void doTurn();
	void read(FDataStreamBase* pStream);
	void write(FDataStreamBase* pStream) const;
	// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	void onAllGameDataRead();
	// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>

	// Notifications from the core game classes
	void featureChanged(CvPlot& kPlot, FeatureTypes eOldFeature, FeatureTypes eNewFeature);
	void unitEntered(CvUnit& kUnit, CvPlot const& kPlot);

	// <XANA 12-07-2026: ChatGPT refresh Portal trade before player turn accounting>
	void refreshTradeYields(CvPlayer& kPlayer) const;
	// </XANA 12-07-2026: ChatGPT refresh Portal trade before player turn accounting>

	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	// Refresh the live gate at identity changes or once player loading is complete.
	bool sourceLeaderChanged(LeaderHeadTypes eOldLeader, LeaderHeadTypes eNewLeader);
	bool refreshSourceAvailability();
	// Between turns, refresh the trade of cached users without rewriting their links.
	void updateLinks(bool bRecomputeLinks = true);
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
	// Refresh attitude totals while keeping worst enemies and trade memories in place.
	// A supplied mask limits the update to targets whose live link eligibility changed.
	void refreshAttitudes(bool const* abLinkChanged = NULL) const;
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal relinking>
	bool isSourcePresent() const { return m_bSourceAvailable; }
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>

	// The feature type that this class places. NO_FEATURE if XML defines none.
	FeatureTypes getPortalFeature() const;
	int getNumPortals() const { return (int)m_portals.size(); }
	Portal const& getPortalAt(int iIndex) const
	{
		FAssertBounds(0, m_portals.size(), iIndex);
		return m_portals[iIndex];
	}
	Portal const* getPortal(CvPlot const& kPlot) const;
	/*	The city of the user that manages the portal. NULL if the portal isn't
		linked or if the city has been lost since the last update. */
	CvCity* getManagingCity(Portal const& kPortal) const;
	// Whether the portal's user meets the tech requirement for trade
	bool isTradeUnlocked(Portal const& kPortal) const;
	// Linked mists of ePlayer, regardless of the tech requirement.
	int countActiveLinks(PlayerTypes ePlayer) const;
	// Whether kPlot holds a mist that is linked for ePlayer
	bool isLinked(CvPlot const& kPlot, PlayerTypes ePlayer) const;
	/*	Trade profit that kCity receives through the portal network, at
		times-100 precision. The out-params say which portal that profit comes
		from and what share of that portal's profit kCity gets. */
	int getTradeProfit(CvCity const& kCity, Portal const** ppPortal = NULL,
			int* piSharePercent = NULL) const;
	// Trade profit of a portal's managing city before city modifiers, times 100
	int getBaseTradeProfit(Portal const& kPortal) const;
	/*	Attitude change of eFromPlayer toward eTowardPlayer on account of
		eTowardPlayer's use of the mists */
	int getUserAttitude(PlayerTypes eFromPlayer, PlayerTypes eTowardPlayer) const;
	// Multiplier (percent) for event triggers that require a portal feature
	int getEventWeightPercent(PlayerTypes ePlayer) const;
	// Info for the leader of ePlayer. NULL if XML defines none.
	CvPortalLeaderInfo const* getLeaderInfo(PlayerTypes ePlayer) const;
	CvPortalLeaderInfo const* getLeaderInfo(LeaderHeadTypes eLeader) const;

	/*	For events and scripts. spawnPortal places the feature unless
		the plot is unsuitable (bForce: existing feature gets replaced).
		eCalibrateFor: whose leader determines the destination;
		NO_PLAYER: plot owner or, failing that, the closest major civ. */
	bool spawnPortal(CvPlot& kPlot, PlayerTypes eCalibrateFor = NO_PLAYER,
			bool bForce = false);
	bool removePortal(CvPlot& kPlot);
	// Chooses a new destination. Returns false if kPlot holds no portal.
	bool recalibrate(CvPlot const& kPlot, PlayerTypes eCalibrateFor = NO_PLAYER);

private:
	std::vector<Portal> m_portals;
	bool m_bInitialized;
	// <XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	bool m_bLostDestinationOnLoad;
	// </XANA 12-07-2026: ChatGPT save Portal destinations by XML key>
	// <XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	bool m_bSourcePresent; // Serialized snapshot for scheduled transitions.
	bool m_bSourceAvailable; // Derived gate for current gameplay.
	// </XANA 12-07-2026: ChatGPT suspend Portal Mist when the source disappears>
	int m_iSourceCities; // city count of the portal source as of the last turn
	// Not saved; only set while spawnPortal places a feature.
	PlayerTypes m_eCalibrateNext;
	mutable std::vector<PortalLeaderTypes> m_aeLeaderInfo; // cache; by LeaderHeadTypes
	// <XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>
	bool m_bUpdatingScheduledLinks; // Transient state for the scheduled Portal tick.
	void refreshFeatureAttitude(PlayerTypes eUser, CvPlot const* pAddedPlot) const;
	// </XANA 12-07-2026: ChatGPT refresh attitudes after Portal feature changes>

	int findPortal(int iX, int iY) const;
	void addPortal(CvPlot const& kPlot);
	void syncWithMap();
	void calibrate(Portal& kPortal, PlayerTypes eCalibrateFor);
	PlayerTypes closestMajorCiv(CvPlot const& kPlot) const;
	bool checkSourcePresent(int* piSourceCities = NULL) const;
	void sourceArrived();
	void sourceBanished();
	void ensureStartPortals();
	bool isValidSite(CvPlot const& kPlot, bool bIgnoreFeature) const;
	bool spawnRandomPortal();
	bool fadeRandomPortal();
	CvCity const* getActiveManagingCity(Portal const& kPortal,
			CvPlot const& kPlot, PlayerTypes ePlayer) const;
	void updateLink(Portal& kPortal) const;
	void doArrival(Portal const& kPortal);
	UnitTypes chooseUnit(Portal const& kPortal, PlayerTypes eForPlayer, bool bRaider) const;
	void announce(CvWString const& szText, CvPlot const* pPlot = NULL,
			PlayerTypes ePlayer = NO_PLAYER, bool bGood = true) const;
	static int scaleProb(int iProb);
};

#endif
