#ifndef XANA_PARTNER_DIPLOMACY_FILTERS_H
#define XANA_PARTNER_DIPLOMACY_FILTERS_H
// XANA: 03-29-2025 Leader_Amd_Civilization-Specific Diplomacy Texts for AdvancedCiv
namespace xanaPartnerDiplomacy
{
// XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
// A false result means the list requested at least one unresolved key and
// none of its final entries match. Only positive filters use that result.
template<class E>
bool readFilter(CvXMLLoadUtility& kXML, bool*& pabFilter, TCHAR const* szListTag, int iCount)
{
	if (iCount <= 0)
		return true;
	FXml* pParser = kXML.GetXML();
	CvDLLXmlIFaceBase& kParser = *gDLL->getXMLIFace();
	if (!kParser.SetToChildByTagName(pParser, szListTag))
		return true;
	bool bHasUnresolvedTrue = false;
	if (kParser.SetToChild(pParser))
	{
		do
		{
			if (!kXML.SkipToNextVal())
				break;
			if (!kParser.SetToChild(pParser))
			{
				FAssertMsg(false, "Missing key in partner diplomacy filters");
				continue;
			}
			// Match the existing pair order and the engine's Boolean reader.
			CvString szKey;
			if (kXML.GetXmlVal(szKey, "") && !szKey.empty() && szKey != "NONE")
			{
				int const iKey = GC.getInfoTypeForString(szKey.c_str(), true);
				// IDs in the global map are local to their individual registries.
				TCHAR const* szCanonical = (iKey >= 0 && iKey < iCount) ?
						GC.getInfo(static_cast<E>(iKey)).getType() : NULL;
				bool bValue = false;
				bool const bReadValue = kXML.GetNextXmlVal(bValue, false);
				if (szCanonical == NULL || szKey != szCanonical)
				{
					FAssertMsg(false, "Invalid civilization or leader key in partner diplomacy filters");
					if (bReadValue && bValue)
						bHasUnresolvedTrue = true;
				}
				else if (!bReadValue)
				{
					FAssertMsg(false, "Missing or invalid boolean in partner diplomacy filters");
				}
				else
				{
					// Keep explicit false rows and last-value-wins semantics.
					// An absent or all-false optional list needs no allocation.
					if (bValue && pabFilter == NULL)
						kXML.InitList(&pabFilter, iCount, false);
					if (pabFilter != NULL)
						pabFilter[iKey] = bValue;
				}
			}
			kParser.SetToParent(pParser);
		} while (kParser.NextSibling(pParser));
		kParser.SetToParent(pParser);
	}
	kParser.SetToParent(pParser);
	if (!bHasUnresolvedTrue)
		return true;
	if (pabFilter != NULL)
	{
		for (int i = 0; i < iCount; ++i)
		{
			if (pabFilter[i])
				return true;
		}
	}
	return false;
}
// XANA: 12-07-2026 Keep unresolved positive partner filters restrictive (ChatGPT)
}
// XANA: 03-29-2025 Leader_Amd_Civilization-Specific Diplomacy Texts for AdvancedCiv
#endif
