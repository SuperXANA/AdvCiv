#pragma once

#ifndef CV_INFO_GAMEPLAYMECHANIC_H
#define CV_INFO_GAMEPLAYMECHANIC_H

// XANA: 09-12-2026 Fantasy Gameplay Mechanics Configuration
class CvPlayer;

enum YieldChangeLocationTypes
{
	NO_YIELD_CHANGE_LOCATION = -1,
	INLAND_ONLY,
	RIVERSIDE_ONLY,
	NUM_YIELD_CHANGE_LOCATION_TYPES
};

//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
//  class : CvGameplayMechanicInfo
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
class CvGameplayMechanicInfo : public CvInfoBase
{
	typedef CvInfoBase base_t;
public: // advc: All the const functions are exposed to Python
	CvGameplayMechanicInfo();
	~CvGameplayMechanicInfo();

	LeaderHeadTypes getLeaderType() const { return static_cast<LeaderHeadTypes>(m_iLeaderType); }
	CivilizationTypes getCivilizationType() const { return static_cast<CivilizationTypes>(m_iCivilizationType); }
	
	bool isNoFoodPopulationGrowth() const { return m_bNoFoodPopulationGrowth; }

	// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ
	PlotChangeAxisTypes getElysiumPlotChangeAxis() const { return static_cast<PlotChangeAxisTypes>(m_iElysiumPlotChangeAxis); } // FfH2 - Armageddon Counter - Positive ( N > 0)
	PlotChangeAxisTypes getGehennaPlotChangeAxis() const { return static_cast<PlotChangeAxisTypes>(m_iGehennaPlotChangeAxis); } // FfH2 - Armageddon Counter - Negative ( N < 0)
	// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ
	
	// XANA: 10-19-2025 FfH Civilization Bonus Yield Changes for AdvancedCiv
	int getBonusYieldChangesSize() const;
	// XANA: 10-19-2025 FfH Civilization Bonus Yield Changes for AdvancedCiv
	
	// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
	int getTerrainYieldChangesSize() const;
	// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
	
	// XANA: 10-18-2025 FfH Civilization Feature Yield Changes for AdvancedCiv
	int getFeatureYieldChangesSize() const;
	// XANA: 10-18-2025 FfH Civilization Feature Yield Changes for AdvancedCiv

	// Array access:
	
	// XANA: 10-19-2025 FfH Civilization Bonus Yield Changes for AdvancedCiv
	BonusTypes getYieldChangeBonusType(int i) const;
	bool isBonusHasYieldChanges(int i) const;
	int getBonusYieldChanges(int i, int j) const;
	// XANA: 10-19-2025 FfH Civilization Bonus Yield Changes for AdvancedCiv
	
	// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
	TerrainTypes getYieldChangeTerrainType(int i, YieldChangeLocationTypes eLocation) const;
	bool isTerrainHasYieldChanges(int i, YieldChangeLocationTypes eLocation) const;
	int getTerrainYieldChanges(int i, int j, YieldChangeLocationTypes eLocation) const;
	// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
	
	// XANA: 10-18-2025 FfH Civilization Feature Yield Changes for AdvancedCiv
	FeatureTypes getYieldChangeFeatureType(int i) const;
	bool isFeatureHasYieldChanges(int i) const;
	int getFeatureYieldChanges(int i, int j) const;
	// XANA: 10-18-2025 FfH Civilization Feature Yield Changes for AdvancedCiv

	bool read(CvXMLLoadUtility* pXML);
	bool readPass3();

protected:
	int m_iLeaderType;
	int m_iCivilizationType;
	
	// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ
	int m_iElysiumPlotChangeAxis;
	int m_iGehennaPlotChangeAxis;
	// XANA: 04-26-2025 FfH Terrain Type Changes for Advanced Civ
	
	bool m_bNoFoodPopulationGrowth;
	
	// XANA: 10-19-2025 FfH Civilization Bonus Yield Changes for AdvancedCiv
	std::vector<std::pair<BonusTypes, int*> > m_apBonusYieldChanges;
	// XANA: 10-19-2025 FfH Civilization Bonus Yield Changes for AdvancedCiv
	
	// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
	std::vector<TerrainYieldChangeData> m_aTerrainYieldChanges;
	// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
	
	// XANA: 10-18-2025 FfH Civilization Feature Yield Changes for AdvancedCiv
	std::vector<std::pair<FeatureTypes, int*> > m_apFeatureYieldChanges;
	// XANA: 10-18-2025 FfH Civilization Feature Yield Changes for AdvancedCiv
};

// XANA: 09-12-2026 Fantasy Gameplay Mechanics Configuration

#endif