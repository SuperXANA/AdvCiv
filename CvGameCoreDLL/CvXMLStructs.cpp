#include "CvGameCoreDLL.h"
#include "CvXMLStructs.h"
#include "CvXMLLoadUtility.h"


// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
// Vector entries own their yield arrays, including after copies.
TerrainYieldChangeData::TerrainYieldChangeData(TerrainYieldChangeData const& kOther) :
	iTerrain(kOther.iTerrain), iTerrainLocationType(kOther.iTerrainLocationType),
	piTerrainChanges(NULL)
{
	*this = kOther;
}

TerrainYieldChangeData& TerrainYieldChangeData::operator=(TerrainYieldChangeData const& kOther)
{
	if (this != &kOther)
	{
		if (kOther.piTerrainChanges == NULL)
		{
			SAFE_DELETE_ARRAY(piTerrainChanges);
		}
		else
		{
			if (piTerrainChanges == NULL)
				piTerrainChanges = new int[NUM_YIELD_TYPES];
			std::copy(kOther.piTerrainChanges, kOther.piTerrainChanges +
					NUM_YIELD_TYPES, piTerrainChanges);
		}
		iTerrain = kOther.iTerrain;
		iTerrainLocationType = kOther.iTerrainLocationType;
	}
	return *this;
}

TerrainYieldChangeData::~TerrainYieldChangeData()
{
	SAFE_DELETE_ARRAY(piTerrainChanges);
}

int TerrainYieldChangeData::getTerrainType() const
{
	return iTerrain;
}

int TerrainYieldChangeData::getTerrainLocationType() const
{
	return iTerrainLocationType;
}

int* TerrainYieldChangeData::getYieldChangesArray() const
{
	return piTerrainChanges;
}

int TerrainYieldChangeData::getYieldChange(YieldTypes eYield) const
{
	return piTerrainChanges ? piTerrainChanges[eYield] : 0;
}

bool TerrainYieldChangeData::read(CvXMLLoadUtility* pXML)
{
	if (gDLL->getXMLIFace()->SetToChildByTagName(pXML->GetXML(), "TerrainYields"))
	{
		pXML->SetYieldArray(&piTerrainChanges);
	}
	else pXML->InitList(&piTerrainChanges, NUM_YIELD_TYPES);
	return true;
}
// XANA: 03-15-2025 FfH Civilization Terrain Yield Changes for AdvancedCiv
