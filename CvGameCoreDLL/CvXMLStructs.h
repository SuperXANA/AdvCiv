#pragma once

#ifndef CVXMLSTRUCTS_H
#define CVXMLSTRUCTS_H

class CvXMLLoadUtility;

// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
struct TerrainYieldChangeData
{
	TerrainYieldChangeData(int iIndex, int iLocationType) : iTerrain(iIndex), iTerrainLocationType(iLocationType),
	piTerrainChanges(NULL) {}
	TerrainYieldChangeData(TerrainYieldChangeData const& kOther);
	TerrainYieldChangeData& operator=(TerrainYieldChangeData const& kOther);
	~TerrainYieldChangeData();
	
	int getTerrainType() const;
	int getTerrainLocationType() const;
	
	int* getYieldChangesArray() const;
	int getYieldChange(YieldTypes eYield) const;
	
	bool read(CvXMLLoadUtility* pXML);
	
	int iTerrain;
	int iTerrainLocationType;
	int* piTerrainChanges;
};
// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv

#endif	// CVXMLSTRUCTS_H
