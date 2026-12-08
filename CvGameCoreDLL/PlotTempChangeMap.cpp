#include "CvGameCoreDLL.h"
#include "PlotTempChangeMap.h"
// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
#include "CoreAI.h"
#include "CvMap.h"
#include "PlotRange.h"
#include "CvInfo_Terrain.h"
// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
#include <algorithm>
#include <climits>

// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ
// ChatGPT refinement: retain the existing signed-short timer storage.
namespace
{
	int clampTempTimer(int iValue)
	{
		return std::max(0, std::min(iValue, static_cast<int>(SHRT_MAX)));
	}

	int addTempTimer(int iCurrent, int iChange)
	{
		iCurrent = clampTempTimer(iCurrent);
		if (iChange > 0)
			return iCurrent + std::min(iChange, static_cast<int>(SHRT_MAX) - iCurrent);
		if (iChange < -iCurrent)
			return 0;
		return iCurrent + iChange;
	}
}


void PlotTempChangeMap::setRealTerrainType(CvPlot const& kPlot, TerrainTypes eNewValue)
{
	setRealTerrainType(kPlot.plotNum(), eNewValue);
}


void PlotTempChangeMap::setRealFeatureType(CvPlot const& kPlot, FeatureTypes eFeature, int iVariety)
{
	setRealFeatureType(kPlot.plotNum(), eFeature, iVariety);
}


void PlotTempChangeMap::setRealBonusType(CvPlot const& kPlot, BonusTypes eBonus)
{
	setRealBonusType(kPlot.plotNum(), eBonus);
}


void PlotTempChangeMap::setRealImprovementType(CvPlot const& kPlot, ImprovementTypes eImprovement)
{
	setRealImprovementType(kPlot.plotNum(), eImprovement);
}


void PlotTempChangeMap::setRealRouteType(CvPlot const& kPlot, RouteTypes eRoute)
{
	setRealRouteType(kPlot.plotNum(), eRoute);
}


void PlotTempChangeMap::setTempTerrainType(CvPlot const& kPlot, TerrainTypes eNewValue)
{
	setTempTerrainType(kPlot.plotNum(), eNewValue);
}


void PlotTempChangeMap::setTempFeatureType(CvPlot const& kPlot, FeatureTypes eFeature, int iVariety)
{
	setTempFeatureType(kPlot.plotNum(), eFeature, iVariety);
}


void PlotTempChangeMap::setTempBonusType(CvPlot const& kPlot, BonusTypes eBonus)
{
	setTempBonusType(kPlot.plotNum(), eBonus);
}


void PlotTempChangeMap::setTempImprovementType(CvPlot const& kPlot, ImprovementTypes eImprovement)
{
	setTempImprovementType(kPlot.plotNum(), eImprovement);
}


void PlotTempChangeMap::setTempRouteType(CvPlot const& kPlot, RouteTypes eRoute)
{
	setTempRouteType(kPlot.plotNum(), eRoute);
}


void PlotTempChangeMap::setTempTerrainTimer(CvPlot const& kPlot, int iNewValue)
{
	setTempTerrainTimer(kPlot.plotNum(), iNewValue);
}


void PlotTempChangeMap::setTempFeatureTimer(CvPlot const& kPlot, int iNewValue)
{
	setTempFeatureTimer(kPlot.plotNum(), iNewValue);
}


void PlotTempChangeMap::setTempBonusTimer(CvPlot const& kPlot, int iNewValue)
{
	setTempBonusTimer(kPlot.plotNum(), iNewValue);
}


void PlotTempChangeMap::setTempImprovementTimer(CvPlot const& kPlot, int iNewValue)
{
	setTempImprovementTimer(kPlot.plotNum(), iNewValue);
}


void PlotTempChangeMap::setTempRouteTimer(CvPlot const& kPlot, int iNewValue)
{
	setTempRouteTimer(kPlot.plotNum(), iNewValue);
}


// XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
void PlotTempChangeMap::changeTempTerrainTimer(CvPlot& kPlot, int iChange)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	int const iTurnsLeft = getTempTerrainTimer(ePlotNum);
	// The adjustment applies to the current stage only.
	if (iTurnsLeft > 0 && iChange <= -iTurnsLeft)
		tickTerrain(kPlot, iTurnsLeft);
	else changeTempTerrainTimer(ePlotNum, iChange);
}


void PlotTempChangeMap::changeTempFeatureTimer(CvPlot& kPlot, int iChange)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	int const iTurnsLeft = getTempFeatureTimer(ePlotNum);
	if (iTurnsLeft > 0 && iChange <= -iTurnsLeft)
		tickFeature(kPlot, iTurnsLeft);
	else changeTempFeatureTimer(ePlotNum, iChange);
}
// XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)


void PlotTempChangeMap::changeTempBonusTimer(CvPlot const& kPlot, int iChange)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	changeTempBonusTimer(ePlotNum, iChange);
}


void PlotTempChangeMap::changeTempImprovementTimer(CvPlot const& kPlot, int iChange)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	changeTempImprovementTimer(ePlotNum, iChange);
}


void PlotTempChangeMap::changeTempRouteTimer(CvPlot const& kPlot, int iChange)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	changeTempRouteTimer(ePlotNum, iChange);
}


void PlotTempChangeMap::setRealTerrainType(PlotNumTypes ePlotNum, TerrainTypes eNewValue)
{
	m_RealTerrainTypeMap.set(ePlotNum, eNewValue);
}


void PlotTempChangeMap::setRealFeatureType(PlotNumTypes ePlotNum, FeatureTypes eFeature, int iVariety)
{
	m_RealFeatureTypeMap.set(ePlotNum, eFeature);
	m_RealFeatureVarietyMap.set(ePlotNum, iVariety);
}


void PlotTempChangeMap::setRealBonusType(PlotNumTypes ePlotNum, BonusTypes eBonus)
{
	m_RealBonusTypeMap.set(ePlotNum, eBonus);
}


void PlotTempChangeMap::setRealImprovementType(PlotNumTypes ePlotNum, ImprovementTypes eImprovement)
{
	m_RealImprovementTypeMap.set(ePlotNum, eImprovement);
}


void PlotTempChangeMap::setRealRouteType(PlotNumTypes ePlotNum, RouteTypes eRoute)
{
	m_RealRouteTypeMap.set(ePlotNum, eRoute);
}


void PlotTempChangeMap::setTempTerrainType(PlotNumTypes ePlotNum, TerrainTypes eNewValue)
{
	m_TempTerrainTypeMap.set(ePlotNum, eNewValue);
}


void PlotTempChangeMap::setTempFeatureType(PlotNumTypes ePlotNum, FeatureTypes eFeature, int iVariety)
{
	m_TempFeatureTypeMap.set(ePlotNum, eFeature);
	m_TempFeatureVarietyMap.set(ePlotNum, iVariety);
}


void PlotTempChangeMap::setTempBonusType(PlotNumTypes ePlotNum, BonusTypes eBonus)
{
	m_TempBonusTypeMap.set(ePlotNum, eBonus);
}


void PlotTempChangeMap::setTempImprovementType(PlotNumTypes ePlotNum, ImprovementTypes eImprovement)
{
	m_TempImprovementTypeMap.set(ePlotNum, eImprovement);
}


void PlotTempChangeMap::setTempRouteType(PlotNumTypes ePlotNum, RouteTypes eRoute)
{
	m_TempRouteTypeMap.set(ePlotNum, eRoute);
}


void PlotTempChangeMap::setTempTerrainTimer(PlotNumTypes ePlotNum, int iNewValue)
{
	// XANA: 12-03-2026 World Fade
	if (iNewValue > 0)
		m_bAnyTerrainOrFeatureChange = true;
	m_TempTerrainTimerMap.set(ePlotNum, clampTempTimer(iNewValue));
}


void PlotTempChangeMap::setTempFeatureTimer(PlotNumTypes ePlotNum, int iNewValue)
{
	// XANA: 12-03-2026 World Fade
	if (iNewValue > 0)
		m_bAnyTerrainOrFeatureChange = true;
	m_TempFeatureTimerMap.set(ePlotNum, clampTempTimer(iNewValue));
}


void PlotTempChangeMap::setTempBonusTimer(PlotNumTypes ePlotNum, int iNewValue)
{
	m_TempBonusTimerMap.set(ePlotNum, clampTempTimer(iNewValue));
}


void PlotTempChangeMap::setTempImprovementTimer(PlotNumTypes ePlotNum, int iNewValue)
{
	m_TempImprovementTimerMap.set(ePlotNum, clampTempTimer(iNewValue));
}


void PlotTempChangeMap::setTempRouteTimer(PlotNumTypes ePlotNum, int iNewValue)
{
	m_TempRouteTimerMap.set(ePlotNum, clampTempTimer(iNewValue));
}


void PlotTempChangeMap::changeTempTerrainTimer(PlotNumTypes ePlotNum, int iChange)
{
	m_TempTerrainTimerMap.set(ePlotNum, addTempTimer(getTempTerrainTimer(ePlotNum), iChange));
}


void PlotTempChangeMap::changeTempFeatureTimer(PlotNumTypes ePlotNum, int iChange)
{
	m_TempFeatureTimerMap.set(ePlotNum, addTempTimer(getTempFeatureTimer(ePlotNum), iChange));
}


void PlotTempChangeMap::changeTempBonusTimer(PlotNumTypes ePlotNum, int iChange)
{
	m_TempBonusTimerMap.set(ePlotNum, addTempTimer(getTempBonusTimer(ePlotNum), iChange));
}


void PlotTempChangeMap::changeTempImprovementTimer(PlotNumTypes ePlotNum, int iChange)
{
	m_TempImprovementTimerMap.set(ePlotNum, addTempTimer(getTempImprovementTimer(ePlotNum), iChange));
}


void PlotTempChangeMap::changeTempRouteTimer(PlotNumTypes ePlotNum, int iChange)
{
	m_TempRouteTimerMap.set(ePlotNum, addTempTimer(getTempRouteTimer(ePlotNum), iChange));
}


// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
PlotTempChangeMap::PlotTempChangeMap()
:	m_eWorldAxis(NO_PLOT_CHANGE_AXIS), m_iWorldFadeProgress(0),
	m_iWorldFadeRate(100), m_bAnyTerrainOrFeatureChange(false)
{}


void PlotTempChangeMap::setTerrainStage(CvPlot const& kPlot,
	PlotChangeAxisTypes eAxis, int iDepth, int iStageTurns)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	m_TerrainAxisMap.set(ePlotNum, eAxis);
	m_TerrainDepthMap.set(ePlotNum, range(iDepth, 0, MAX_CHAR));
	m_TerrainStageTurnsMap.set(ePlotNum, clampTempTimer(iStageTurns));
}


void PlotTempChangeMap::setFeatureStage(CvPlot const& kPlot,
	PlotChangeAxisTypes eAxis, int iDepth, int iStageTurns)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	m_FeatureAxisMap.set(ePlotNum, eAxis);
	m_FeatureDepthMap.set(ePlotNum, range(iDepth, 0, MAX_CHAR));
	m_FeatureStageTurnsMap.set(ePlotNum, clampTempTimer(iStageTurns));
}


void PlotTempChangeMap::endTerrainChange(CvPlot const& kPlot)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	setTempTerrainTimer(ePlotNum, 0);
	setRealTerrainType(ePlotNum, NO_TERRAIN);
	setTempTerrainType(ePlotNum, NO_TERRAIN);
	m_TerrainAxisMap.set(ePlotNum, NO_PLOT_CHANGE_AXIS);
	m_TerrainDepthMap.set(ePlotNum, 0);
	m_TerrainStageTurnsMap.set(ePlotNum, 0);
}


void PlotTempChangeMap::endFeatureChange(CvPlot const& kPlot)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	setTempFeatureTimer(ePlotNum, 0);
	setRealFeatureType(ePlotNum, NO_FEATURE, -1);
	setTempFeatureType(ePlotNum, NO_FEATURE, -1);
	m_FeatureAxisMap.set(ePlotNum, NO_PLOT_CHANGE_AXIS);
	m_FeatureDepthMap.set(ePlotNum, 0);
	m_FeatureStageTurnsMap.set(ePlotNum, 0);
}


void PlotTempChangeMap::setWorldAxis(PlotChangeAxisTypes eAxis)
{
	if (eAxis < 0 || eAxis >= GC.getNumPlotChangeAxisInfos())
		eAxis = NO_PLOT_CHANGE_AXIS;
	m_eWorldAxis = eAxis;
	m_iWorldFadeProgress = 0;
	m_iWorldFadeRate = (eAxis == NO_PLOT_CHANGE_AXIS ? 100 :
			GC.getInfo(eAxis).getFadeRateBase());
}

// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
unsigned int PlotTempChangeMap::drawWideFadeRandom(unsigned int uiOutcomes, CvRandom& kRand)
{
	if (uiOutcomes <= static_cast<unsigned int>(CvRandom::getRange()))
	{
		FAssertMsg(false, "Wide World Fade roll must exceed the ordinary RNG range");
		return 0;
	}
	int iBits = 0;
	for (unsigned int uiMaximum = uiOutcomes - 1; uiMaximum > 0; uiMaximum >>= 1)
		iBits++;
	// CvRandom can draw a power of two of up to 15 bits at once.
	unsigned int uiRoll;
	do
	{
		uiRoll = 0;
		for (int iRemaining = iBits; iRemaining > 0;)
		{
			int const iChunkBits = std::min(iRemaining, 15);
			uiRoll = (uiRoll << iChunkBits) | kRand.get(1 << iChunkBits, CALL_LOC_STR);
			iRemaining -= iChunkBits;
		}
	} while (uiRoll >= uiOutcomes);
	return uiRoll;
}
// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits

/*	The pace of the whole-map change is not fixed: each axis says in XML what
	speeds it up or slows it down. The pace is a percentage of one timer tick
	per turn. The part that doesn't make a whole tick is carried over, so a
	pace of 50 moves the timers every other turn and a pace of 150 moves them
	twice on every other turn. Only the random part uses a random number, and
	that one is synchronized, so all machines in a network game agree. */
int PlotTempChangeMap::doWorldFadeTurn()
{
	if (m_eWorldAxis == NO_PLOT_CHANGE_AXIS)
		return 1;
	CvPlotChangeAxisInfo const& kAxis = GC.getInfo(m_eWorldAxis);
	// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	__int64 iRate = kAxis.getFadeRateBase();
	// War and peace: the Windigos feed on strife
	if (kAxis.getFadeRateWarModifier() != 0 || kAxis.getFadeRatePeaceBonus() != 0)
	{
		int iTeams = 0;
		int iTeamsAtWar = 0;
		for (TeamIter<MAJOR_CIV> itTeam; itTeam.hasNext(); ++itTeam)
		{
			iTeams++;
			// Wars against barbarians and minor civs don't count
			if (itTeam->getNumWars() > 0)
				iTeamsAtWar++;
		}
		if (iTeamsAtWar > 0)
			iRate += (static_cast<__int64>(kAxis.getFadeRateWarModifier()) * iTeamsAtWar) /
					std::max(1, iTeams);
		else iRate += kAxis.getFadeRatePeaceBonus();
	}
	// Dominance: Daybreaker's sun burns longest over a world with one master
	if (kAxis.getFadeRateScoreLeadModifier() != 0)
	{
		int iCivs = 0;
		int iBestScore = 0;
		__int64 iTotalScore = 0;
		for (PlayerIter<MAJOR_CIV> itPlayer; itPlayer.hasNext(); ++itPlayer)
		{
			int const iScore = std::max(0, GC.getGame().getPlayerScore(itPlayer->getID()));
			iCivs++;
			iTotalScore += iScore;
			iBestScore = std::max(iBestScore, iScore);
		}
		if (iCivs > 1)
		{
			__int64 const iOthersAverage = (iTotalScore - iBestScore) / (iCivs - 1);
			/*	How far the leader is ahead of the rest, in percent of the
				rest's average. Capped so that a runaway game can't push the
				pace out of all proportion. */
			int iLeadPercent = 200;
			if (iOthersAverage > 0)
			{
				iLeadPercent = static_cast<int>(std::min<__int64>(200,
						(100 * (iBestScore - iOthersAverage)) / iOthersAverage));
			}
			else if (iBestScore <= 0)
				iLeadPercent = 0; // nobody has scored yet
			iRate += (static_cast<__int64>(kAxis.getFadeRateScoreLeadModifier()) * iLeadPercent) / 100;
		}
	}
	// Whim: the Everfree does as it pleases
	if (kAxis.getFadeRateRandom() > 0)
	{
		int const iRandom = kAxis.getFadeRateRandom();
		unsigned int const uiOutcomes = 2u * static_cast<unsigned int>(iRandom) + 1;
		if (uiOutcomes <= static_cast<unsigned int>(CvRandom::getRange()))
			iRate += SyncRandNum(static_cast<int>(uiOutcomes)) - iRandom;
		else iRate += static_cast<__int64>(drawWideFadeRandom(uiOutcomes, syncRand())) - iRandom;
	}
	int const iMinRate = std::max(0, kAxis.getFadeRateMin());
	int const iAuthoredMaxRate = std::max(0, kAxis.getFadeRateMax());
	FAssertMsg(iMinRate <= iAuthoredMaxRate, "World Fade minimum rate exceeds maximum");
	// If the bounds are inverted, fall back to the authored minimum.
	int const iMaxRate = std::max(iMinRate, iAuthoredMaxRate);
	m_iWorldFadeRate = static_cast<int>(std::max<__int64>(iMinRate, std::min<__int64>(iRate, iMaxRate)));
	__int64 const iProgress = static_cast<__int64>(m_iWorldFadeProgress) + m_iWorldFadeRate;
	int const iTicks = static_cast<int>(iProgress / 100);
	m_iWorldFadeProgress = static_cast<int>(iProgress % 100);
	// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	return iTicks;
}

// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
/*	Advance the terrain timer up to its next expiry and return the ticks used.
	When a staged change runs out of turns with more than one step left, the plot
	moves one step back toward its real terrain and the timer starts over;
	otherwise the real terrain returns. */
int PlotTempChangeMap::tickTerrain(CvPlot& kPlot, int iTicks)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	int const iUsed = std::min(iTicks, getTempTerrainTimer(ePlotNum));
	changeTempTerrainTimer(ePlotNum, -iUsed);
	if (getTempTerrainTimer(ePlotNum) > 0)
		return iUsed;
	TerrainTypes const eReal = getRealTerrainType(ePlotNum);
	PlotChangeAxisTypes const eAxis = m_TerrainAxisMap.get(ePlotNum);
	int const iDepth = m_TerrainDepthMap.get(ePlotNum);
	if (eAxis != NO_PLOT_CHANGE_AXIS && iDepth > 1 && eReal != NO_TERRAIN)
	{
		TerrainTypes const eStaged = kPlot.getAxisTerrain(eAxis, iDepth - 1, eReal);
		if (eStaged != eReal)
		{
			m_TerrainDepthMap.set(ePlotNum, iDepth - 1);
			setTempTerrainType(ePlotNum, eStaged);
			setTempTerrainTimer(ePlotNum, std::max(1, m_TerrainStageTurnsMap.get(ePlotNum)));
			kPlot.setTerrainType(eStaged);
			return iUsed;
		}
	}
	endTerrainChange(kPlot);
	if (eReal != NO_TERRAIN)
		kPlot.setTerrainType(eReal);
	return iUsed;
}

// Advance the feature timer up to its next expiry; see tickTerrain.
int PlotTempChangeMap::tickFeature(CvPlot& kPlot, int iTicks)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	int const iUsed = std::min(iTicks, getTempFeatureTimer(ePlotNum));
	changeTempFeatureTimer(ePlotNum, -iUsed);
	if (getTempFeatureTimer(ePlotNum) > 0)
		return iUsed;
	std::pair<FeatureTypes,int> kReal = getRealFeatureType(ePlotNum);
	PlotChangeAxisTypes const eAxis = m_FeatureAxisMap.get(ePlotNum);
	int const iDepth = m_FeatureDepthMap.get(ePlotNum);
	/*	A city may have been founded here while the plot's real feature was
		hidden. City plots have no feature; founding one clears whatever is
		visible, and what was hidden must not come back underneath it. */
	if (kPlot.isCity())
	{
		endFeatureChange(kPlot);
		kPlot.setFeatureType(NO_FEATURE, -1);
		return iUsed;
	}
	if (eAxis != NO_PLOT_CHANGE_AXIS && iDepth > 1)
	{
		/*	The steps are worked out from the real terrain, which the terrain
			layer may still be hiding. */
		FeatureTypes const eStaged = kPlot.getAxisFeature(eAxis, iDepth - 1,
				kReal.first, kPlot.getRealTerrainType());
		if (eStaged != kReal.first)
		{
			m_FeatureDepthMap.set(ePlotNum, iDepth - 1);
			setTempFeatureType(ePlotNum, eStaged, -1);
			setTempFeatureTimer(ePlotNum, std::max(1, m_FeatureStageTurnsMap.get(ePlotNum)));
			kPlot.setFeatureType(eStaged, -1);
			return iUsed;
		}
	}
	endFeatureChange(kPlot);
	kPlot.setFeatureType(kReal.first, kReal.second);
	return iUsed;
}
// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ


bool PlotTempChangeMap::update(CvPlot& kPlot, int iWorldTicks)
{
	PlotNumTypes const ePlotNum = kPlot.plotNum();
	// XANA: 12-03-2026 World Fade: staged changes, and the world's own pace
	/*	The feature goes first: its steps are worked out from the real
		terrain, which is only on record while the terrain timer runs. */
	if (getTempFeatureTimer(ePlotNum) > 0)
	{
		int const iTicks = (m_eWorldAxis != NO_PLOT_CHANGE_AXIS &&
				m_FeatureAxisMap.get(ePlotNum) == m_eWorldAxis ? iWorldTicks : 1);
		// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
		for (int iRemaining = iTicks; iRemaining > 0 && getTempFeatureTimer(ePlotNum) > 0;)
			iRemaining -= tickFeature(kPlot, iRemaining);
		// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	}
	if (getTempTerrainTimer(ePlotNum) > 0)
	{
		int const iTicks = (m_eWorldAxis != NO_PLOT_CHANGE_AXIS &&
				m_TerrainAxisMap.get(ePlotNum) == m_eWorldAxis ? iWorldTicks : 1);
		// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
		for (int iRemaining = iTicks; iRemaining > 0 && getTempTerrainTimer(ePlotNum) > 0;)
			iRemaining -= tickTerrain(kPlot, iRemaining);
		// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	}
	// XANA: 12-03-2026 World Fade
	if (getTempBonusTimer(ePlotNum) > 0)
	{
		changeTempBonusTimer(ePlotNum, -1);
		if (getTempBonusTimer(ePlotNum) == 0)
		{
			BonusTypes const eReal = getRealBonusType(ePlotNum);
			setRealBonusType(ePlotNum, NO_BONUS);
			setTempBonusType(ePlotNum, NO_BONUS);
			kPlot.setBonusType(eReal);
		}
	}
	if (getTempImprovementTimer(ePlotNum) > 0)
	{
		changeTempImprovementTimer(ePlotNum, -1);	
		if (getTempImprovementTimer(ePlotNum) == 0)
		{
			ImprovementTypes const eReal = getRealImprovementType(ePlotNum);
			setRealImprovementType(ePlotNum, NO_IMPROVEMENT);
			setTempImprovementType(ePlotNum, NO_IMPROVEMENT);
			kPlot.setImprovementType(eReal);
		}
	}
	if (getTempRouteTimer(ePlotNum) > 0)
	{
		changeTempRouteTimer(ePlotNum, -1);
		if (getTempRouteTimer(ePlotNum) == 0)
		{
			RouteTypes const eReal = getRealRouteType(ePlotNum);
			setRealRouteType(ePlotNum, NO_ROUTE);
			setTempRouteType(ePlotNum, NO_ROUTE);
			kPlot.setRouteType(eReal);
		}
	}
	// XANA: 12-03-2026 World Fade
	return (getTempTerrainTimer(ePlotNum) > 0 || getTempFeatureTimer(ePlotNum) > 0);
}
// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ

// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
bool RealPlotView::m_bActive = false;

RealPlotView::RealPlotView() : m_bOutermost(false)
{
	if (m_bActive)
		return;
	m_bActive = m_bOutermost = true;
	CvMap& kMap = GC.getMap();
	if (!kMap.getPlotTempChangeMap().isAnyTerrainOrFeatureChange())
		return; // the usual case once the world has settled
	FOR_EACH_ENUM(PlotNum)
		cover(kMap.getPlotByIndex(eLoopPlotNum));
}


RealPlotView::RealPlotView(CvPlot const& kCenter, int iRange) : m_bOutermost(false)
{
	if (m_bActive)
		return;
	m_bActive = m_bOutermost = true;
	if (!GC.getMap().getPlotTempChangeMap().isAnyTerrainOrFeatureChange())
		return;
	if (iRange <= 0)
	{	// The plot itself isn't modified for good; see the class comment.
		cover(const_cast<CvPlot&>(kCenter));
		return;
	}
	for (SquareIter itPlot(kCenter, iRange); itPlot.hasNext(); ++itPlot)
		cover(*itPlot);
}


RealPlotView::~RealPlotView()
{
	if (!m_bOutermost)
		return;
	for (size_t i = 0; i < m_aSaved.size(); i++)
	{
		SavedPlot const& kSaved = m_aSaved[i];
		kSaved.pPlot->setTempChangeView(kSaved.eTerrain, kSaved.eFeature, kSaved.iVariety);
	}
	m_bActive = false;
}


void RealPlotView::cover(CvPlot& kPlot)
{
	PlotTempChangeMap const& kTempChanges = GC.getMap().getPlotTempChangeMap();
	bool const bTerrain = (kTempChanges.getTempTerrainTimer(kPlot) > 0 &&
			kTempChanges.getRealTerrainType(kPlot) != NO_TERRAIN);
	bool const bFeature = (kTempChanges.getTempFeatureTimer(kPlot) > 0);
	if (!bTerrain && !bFeature)
		return;
	SavedPlot kSaved;
	kSaved.pPlot = &kPlot;
	kSaved.eTerrain = kPlot.getTerrainType();
	kSaved.eFeature = kPlot.getFeatureType();
	kSaved.iVariety = kPlot.getFeatureVariety();
	m_aSaved.push_back(kSaved);
	std::pair<FeatureTypes,int> const kRealFeature = kTempChanges.getRealFeatureType(kPlot);
	kPlot.setTempChangeView(
			bTerrain ? kTempChanges.getRealTerrainType(kPlot) : kSaved.eTerrain,
			bFeature ? kRealFeature.first : kSaved.eFeature,
			bFeature ? kRealFeature.second : kSaved.iVariety);
}
// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
