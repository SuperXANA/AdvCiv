#pragma once

#ifndef CVPLOTCHANGEMAP_H
#define CVPLOTCHANGEMAP_H

#include "CvPlot.h"

// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ

class FDataStreamBase;
// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
class CvRandom;
// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits

class PlotTempChangeMap
{
public:
	// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	PlotTempChangeMap();
	// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	void reset()
	{
		m_RealTerrainTypeMap.reset();
		m_RealFeatureTypeMap.reset();
		m_RealFeatureVarietyMap.reset();
		m_RealBonusTypeMap.reset();
		m_RealImprovementTypeMap.reset();
		m_RealRouteTypeMap.reset();
		
		m_TempTerrainTypeMap.reset();
		m_TempFeatureTypeMap.reset();
		m_TempFeatureVarietyMap.reset();
		m_TempBonusTypeMap.reset();
		m_TempImprovementTypeMap.reset();
		m_TempRouteTypeMap.reset();
		
		m_TempTerrainTimerMap.reset();
		m_TempFeatureTimerMap.reset();
		m_TempBonusTimerMap.reset();
		m_TempImprovementTimerMap.reset();
		m_TempRouteTimerMap.reset();
		// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
		m_TerrainAxisMap.reset();
		m_FeatureAxisMap.reset();
		m_TerrainDepthMap.reset();
		m_FeatureDepthMap.reset();
		m_TerrainStageTurnsMap.reset();
		m_FeatureStageTurnsMap.reset();
		m_eWorldAxis = NO_PLOT_CHANGE_AXIS;
		m_iWorldFadeProgress = 0;
		m_iWorldFadeRate = 100;
		m_bAnyTerrainOrFeatureChange = false;
		// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	}
	/*	XANA: 12-03-2026 bStageData says whether the stream has the staged-change
		data that map save flag 9 added. */
	void read(FDataStreamBase* pStream, bool bStageData)
	{
		m_RealTerrainTypeMap.read(pStream);
		m_RealFeatureTypeMap.read(pStream);
		m_RealFeatureVarietyMap.read(pStream);
		m_RealBonusTypeMap.read(pStream);
		m_RealImprovementTypeMap.read(pStream);
		m_RealRouteTypeMap.read(pStream);
		
		m_TempTerrainTypeMap.read(pStream);
		m_TempFeatureTypeMap.read(pStream);
		m_TempFeatureVarietyMap.read(pStream);
		m_TempBonusTypeMap.read(pStream);
		m_TempImprovementTypeMap.read(pStream);
		m_TempRouteTypeMap.read(pStream);
		
		m_TempTerrainTimerMap.read(pStream);
		m_TempFeatureTimerMap.read(pStream);
		m_TempBonusTimerMap.read(pStream);
		m_TempImprovementTimerMap.read(pStream);
		m_TempRouteTimerMap.read(pStream);
		// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
		if (bStageData)
		{
			m_TerrainAxisMap.read(pStream);
			m_FeatureAxisMap.read(pStream);
			m_TerrainDepthMap.read(pStream);
			m_FeatureDepthMap.read(pStream);
			m_TerrainStageTurnsMap.read(pStream);
			m_FeatureStageTurnsMap.read(pStream);
			int iWorldAxis = NO_PLOT_CHANGE_AXIS;
			pStream->Read(&iWorldAxis);
			pStream->Read(&m_iWorldFadeProgress);
			pStream->Read(&m_iWorldFadeRate);
			// Consume the complete record before falling back to normal timer ticks.
			if (iWorldAxis < 0 || iWorldAxis >= GC.getNumPlotChangeAxisInfos())
				setWorldAxis(NO_PLOT_CHANGE_AXIS);
			else
				m_eWorldAxis = static_cast<PlotChangeAxisTypes>(iWorldAxis);
		}
		/*	Not saved. Assume that there are changes; the first pass over the
			plots in CvMap::doTurn sets this right. */
		m_bAnyTerrainOrFeatureChange = true;
		// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	}
	void write(FDataStreamBase* pStream) const
	{
		m_RealTerrainTypeMap.write(pStream);
		m_RealFeatureTypeMap.write(pStream);
		m_RealFeatureVarietyMap.write(pStream);
		m_RealBonusTypeMap.write(pStream);
		m_RealImprovementTypeMap.write(pStream);
		m_RealRouteTypeMap.write(pStream);
		
		m_TempTerrainTypeMap.write(pStream);
		m_TempFeatureTypeMap.write(pStream);
		m_TempFeatureVarietyMap.write(pStream);
		m_TempBonusTypeMap.write(pStream);
		m_TempImprovementTypeMap.write(pStream);
		m_TempRouteTypeMap.write(pStream);
		
		m_TempTerrainTimerMap.write(pStream);
		m_TempFeatureTimerMap.write(pStream);
		m_TempBonusTimerMap.write(pStream);
		m_TempImprovementTimerMap.write(pStream);
		m_TempRouteTimerMap.write(pStream);
		// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
		m_TerrainAxisMap.write(pStream);
		m_FeatureAxisMap.write(pStream);
		m_TerrainDepthMap.write(pStream);
		m_FeatureDepthMap.write(pStream);
		m_TerrainStageTurnsMap.write(pStream);
		m_FeatureStageTurnsMap.write(pStream);
		pStream->Write(static_cast<int>(m_eWorldAxis));
		pStream->Write(m_iWorldFadeProgress);
		pStream->Write(m_iWorldFadeRate);
		// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	}
	TerrainTypes getRealTerrainType(CvPlot const& kPlot) const
	{
		return getRealTerrainType(kPlot.plotNum());
	}
	std::pair<FeatureTypes,int> getRealFeatureType(CvPlot const& kPlot) const
	{
		return getRealFeatureType(kPlot.plotNum());
	}
	BonusTypes getRealBonusType(CvPlot const& kPlot) const
	{
		return getRealBonusType(kPlot.plotNum());
	}
	ImprovementTypes getRealImprovementType(CvPlot const& kPlot) const
	{
		return getRealImprovementType(kPlot.plotNum());
	}
	RouteTypes getRealRouteType(CvPlot const& kPlot) const
	{
		return getRealRouteType(kPlot.plotNum());
	}
	int getTempTerrainTimer(CvPlot const& kPlot) const
	{
		return getTempTerrainTimer(kPlot.plotNum());
	}
	int getTempFeatureTimer(CvPlot const& kPlot) const
	{
		return getTempFeatureTimer(kPlot.plotNum());
	}
	int getTempBonusTimer(CvPlot const& kPlot) const
	{
		return getTempBonusTimer(kPlot.plotNum());
	}
	int getTempImprovementTimer(CvPlot const& kPlot) const
	{
		return getTempImprovementTimer(kPlot.plotNum());
	}
	int getTempRouteTimer(CvPlot const& kPlot) const
	{
		return getTempRouteTimer(kPlot.plotNum());
	}
	
	void setRealTerrainType(CvPlot const& kPlot, TerrainTypes eNewValue);
	void setRealFeatureType(CvPlot const& kPlot, FeatureTypes eFeature, int iVariety);
	void setRealBonusType(CvPlot const& kPlot, BonusTypes eBonus);
	void setRealImprovementType(CvPlot const& kPlot, ImprovementTypes eImprovement);
	void setRealRouteType(CvPlot const& kPlot, RouteTypes eRoute);
	
	void setTempTerrainType(CvPlot const& kPlot, TerrainTypes eNewValue);
	void setTempFeatureType(CvPlot const& kPlot, FeatureTypes eFeature, int iVariety);
	void setTempBonusType(CvPlot const& kPlot, BonusTypes eBonus);
	void setTempImprovementType(CvPlot const& kPlot, ImprovementTypes eImprovement);
	void setTempRouteType(CvPlot const& kPlot, RouteTypes eRoute);
	
	void setTempTerrainTimer(CvPlot const& kPlot, int iNewValue);
	void setTempFeatureTimer(CvPlot const& kPlot, int iNewValue);
	void setTempBonusTimer(CvPlot const& kPlot, int iNewValue);
	void setTempImprovementTimer(CvPlot const& kPlot, int iNewValue);
	void setTempRouteTimer(CvPlot const& kPlot, int iNewValue);
	
	// XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
	void changeTempTerrainTimer(CvPlot& kPlot, int iChange);
	void changeTempFeatureTimer(CvPlot& kPlot, int iChange);
	// XANA: 12-08-2026 Apply expiry when a World Fade timer is reduced to zero (ChatGPT)
	void changeTempBonusTimer(CvPlot const& kPlot, int iChange);
	void changeTempImprovementTimer(CvPlot const& kPlot, int iChange);
	void changeTempRouteTimer(CvPlot const& kPlot, int iChange);
	
	// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	/*	A staged change remembers which axis caused it, how many steps along
		that axis the plot is away from its real state (the depth) and how
		many turns each step lasts. A plain timed change, as set through
		CvPlot::setTempTerrainType, has no axis and depth 0. */
	/*	What the temporary-change code last put on the plot. CvPlot compares
		against these to tell its own writes from everybody else's. */
	TerrainTypes getTempTerrainType(CvPlot const& kPlot) const
	{
		return m_TempTerrainTypeMap.get(kPlot.plotNum());
	}
	FeatureTypes getTempFeatureType(CvPlot const& kPlot) const
	{
		return m_TempFeatureTypeMap.get(kPlot.plotNum());
	}
	PlotChangeAxisTypes getTerrainAxis(CvPlot const& kPlot) const
	{
		return m_TerrainAxisMap.get(kPlot.plotNum());
	}
	PlotChangeAxisTypes getFeatureAxis(CvPlot const& kPlot) const
	{
		return m_FeatureAxisMap.get(kPlot.plotNum());
	}
	int getTerrainDepth(CvPlot const& kPlot) const
	{
		return m_TerrainDepthMap.get(kPlot.plotNum());
	}
	int getFeatureDepth(CvPlot const& kPlot) const
	{
		return m_FeatureDepthMap.get(kPlot.plotNum());
	}
	void setTerrainStage(CvPlot const& kPlot, PlotChangeAxisTypes eAxis, int iDepth, int iStageTurns);
	void setFeatureStage(CvPlot const& kPlot, PlotChangeAxisTypes eAxis, int iDepth, int iStageTurns);
	// Forget the change on this layer without touching the plot itself
	void endTerrainChange(CvPlot const& kPlot);
	void endFeatureChange(CvPlot const& kPlot);

	/*	The whole-map change, if any. Plots whose change was caused by this
		axis count down at the world's pace (see doWorldFadeTurn) rather than
		by one per turn. */
	PlotChangeAxisTypes getWorldAxis() const { return m_eWorldAxis; }
	void setWorldAxis(PlotChangeAxisTypes eAxis);
	// Percent of one timer tick per turn, as of the latest turn
	int getWorldFadeRate() const { return m_iWorldFadeRate; }
	/*	Works out this turn's pace and returns how many ticks the
		whole-map change advances by (usually 1, sometimes 0 or 2). */
	int doWorldFadeTurn();
	// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	static unsigned int drawWideFadeRandom(unsigned int uiOutcomes, CvRandom& kRand);
	// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	bool isAnyTerrainOrFeatureChange() const { return m_bAnyTerrainOrFeatureChange; }
	void setAnyTerrainOrFeatureChange(bool b) { m_bAnyTerrainOrFeatureChange = b; }

	/*	Counts the timers of kPlot down and applies what runs out.
		Returns true if the plot still has a terrain or feature change. */
	bool update(CvPlot& kPlot, int iWorldTicks = 1);
	// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ

private:
	// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
	ArrayEnumMap<PlotNumTypes,PlotChangeAxisTypes> m_TerrainAxisMap;
	ArrayEnumMap<PlotNumTypes,PlotChangeAxisTypes> m_FeatureAxisMap;
	ArrayEnumMap<PlotNumTypes,int,char> m_TerrainDepthMap;
	ArrayEnumMap<PlotNumTypes,int,char> m_FeatureDepthMap;
	ArrayEnumMap<PlotNumTypes,int,short> m_TerrainStageTurnsMap;
	ArrayEnumMap<PlotNumTypes,int,short> m_FeatureStageTurnsMap;
	PlotChangeAxisTypes m_eWorldAxis;
	int m_iWorldFadeProgress; // percent; carries the remainder from turn to turn
	int m_iWorldFadeRate;
	bool m_bAnyTerrainOrFeatureChange; // not saved
	// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	int tickTerrain(CvPlot& kPlot, int iTicks);
	int tickFeature(CvPlot& kPlot, int iTicks);
	// XANA: 12-07-2026 Keep World Fade timing within numeric and RNG limits
	// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ

	ArrayEnumMap<PlotNumTypes,TerrainTypes> m_RealTerrainTypeMap;
	ArrayEnumMap<PlotNumTypes,FeatureTypes> m_RealFeatureTypeMap;
	ArrayEnumMap<PlotNumTypes,int,short> m_RealFeatureVarietyMap;
	ArrayEnumMap<PlotNumTypes,BonusTypes> m_RealBonusTypeMap;
	ArrayEnumMap<PlotNumTypes,ImprovementTypes> m_RealImprovementTypeMap;
	ArrayEnumMap<PlotNumTypes,RouteTypes> m_RealRouteTypeMap;
	
	ArrayEnumMap<PlotNumTypes,TerrainTypes> m_TempTerrainTypeMap;
	ArrayEnumMap<PlotNumTypes,FeatureTypes> m_TempFeatureTypeMap;
	ArrayEnumMap<PlotNumTypes,int,short> m_TempFeatureVarietyMap;
	ArrayEnumMap<PlotNumTypes,BonusTypes> m_TempBonusTypeMap;
	ArrayEnumMap<PlotNumTypes,ImprovementTypes> m_TempImprovementTypeMap;
	ArrayEnumMap<PlotNumTypes,RouteTypes> m_TempRouteTypeMap;
	
	ArrayEnumMap<PlotNumTypes,int,short> m_TempTerrainTimerMap;
	int getTempTerrainTimer(PlotNumTypes ePlotNum) const
	{
		return m_TempTerrainTimerMap.get(ePlotNum);
	}
	
	ArrayEnumMap<PlotNumTypes,int,short> m_TempFeatureTimerMap;
	int getTempFeatureTimer(PlotNumTypes ePlotNum) const
	{
		return m_TempFeatureTimerMap.get(ePlotNum);
	}
	ArrayEnumMap<PlotNumTypes,int,short> m_TempBonusTimerMap;
	int getTempBonusTimer(PlotNumTypes ePlotNum) const
	{
		return m_TempBonusTimerMap.get(ePlotNum);
	}
	
	ArrayEnumMap<PlotNumTypes,int,short> m_TempImprovementTimerMap;
	int getTempImprovementTimer(PlotNumTypes ePlotNum) const
	{
		return m_TempImprovementTimerMap.get(ePlotNum);
	}
	
	ArrayEnumMap<PlotNumTypes,int,short> m_TempRouteTimerMap;
	int getTempRouteTimer(PlotNumTypes ePlotNum) const
	{
		return m_TempRouteTimerMap.get(ePlotNum);
	}
	TerrainTypes getRealTerrainType(PlotNumTypes ePlotNum) const
	{
		return m_RealTerrainTypeMap.get(ePlotNum);
	}
	std::pair<FeatureTypes,int> getRealFeatureType(PlotNumTypes ePlotNum) const
	{
		return std::make_pair(m_RealFeatureTypeMap.get(ePlotNum), m_RealFeatureVarietyMap.get(ePlotNum));
	}
	BonusTypes getRealBonusType(PlotNumTypes ePlotNum) const
	{
		return m_RealBonusTypeMap.get(ePlotNum);
	}
	ImprovementTypes getRealImprovementType(PlotNumTypes ePlotNum) const
	{
		return m_RealImprovementTypeMap.get(ePlotNum);
	}
	RouteTypes getRealRouteType(PlotNumTypes ePlotNum) const
	{
		return m_RealRouteTypeMap.get(ePlotNum);
	}
	
	void setRealTerrainType(PlotNumTypes ePlotNum, TerrainTypes eNewValue);
	void setRealFeatureType(PlotNumTypes ePlotNum, FeatureTypes eFeature, int iVariety);
	void setRealBonusType(PlotNumTypes ePlotNum, BonusTypes eBonus);
	void setRealImprovementType(PlotNumTypes ePlotNum, ImprovementTypes eImprovement);
	void setRealRouteType(PlotNumTypes ePlotNum, RouteTypes eRoute);
	
	void setTempTerrainType(PlotNumTypes ePlotNum, TerrainTypes eNewValue);
	void setTempFeatureType(PlotNumTypes ePlotNum, FeatureTypes eFeature, int iVariety);
	void setTempBonusType(PlotNumTypes ePlotNum, BonusTypes eBonus);
	void setTempImprovementType(PlotNumTypes ePlotNum, ImprovementTypes eImprovement);
	void setTempRouteType(PlotNumTypes ePlotNum, RouteTypes eRoute);
	
	void setTempTerrainTimer(PlotNumTypes ePlotNum, int iNewValue);
	void setTempFeatureTimer(PlotNumTypes ePlotNum, int iNewValue);
	void setTempBonusTimer(PlotNumTypes ePlotNum, int iNewValue);
	void setTempImprovementTimer(PlotNumTypes ePlotNum, int iNewValue);
	void setTempRouteTimer(PlotNumTypes ePlotNum, int iNewValue);
	
	void changeTempTerrainTimer(PlotNumTypes ePlotNum, int iChange);
	void changeTempFeatureTimer(PlotNumTypes ePlotNum, int iChange);
	void changeTempBonusTimer(PlotNumTypes ePlotNum, int iChange);
	void changeTempImprovementTimer(PlotNumTypes ePlotNum, int iChange);
	void changeTempRouteTimer(PlotNumTypes ePlotNum, int iChange);
};

// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ

// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ
/*	While an object of this class exists, the plots it covers show their real
	terrain and feature to every reader, as if no temporary change were there.
	This is for code that judges what a plot will be worth in the long run,
	namely the AI's city-site evaluation: a site under a hundred turns of
	snow is still a fine site. Nothing but the three stored values is touched:
	no yields, visibility, plot groups or graphics are updated, and the
	destructor puts the visible values back. So this must not be kept alive
	across anything that changes plots.
	The default constructor covers the whole map; the other one only the plots
	within iRange of kCenter. Views don't nest: while one exists, a further
	one does nothing. */
class RealPlotView
{
public:
	RealPlotView();
	RealPlotView(CvPlot const& kCenter, int iRange);
	~RealPlotView();
private:
	struct SavedPlot
	{
		CvPlot* pPlot;
		TerrainTypes eTerrain;
		FeatureTypes eFeature;
		int iVariety;
	};
	std::vector<SavedPlot> m_aSaved;
	bool m_bOutermost;
	static bool m_bActive;
	void cover(CvPlot& kPlot);
	// not copyable
	RealPlotView(RealPlotView const&);
	RealPlotView& operator=(RealPlotView const&);
};
// XANA: 12-03-2026 World Fade (staged temporary plot changes) for Advanced Civ

#endif	// CVPLOTCHANGEMAP_H
