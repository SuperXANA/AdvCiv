-- archive query: endings
-- The games of the window by the kind of their ending.
WITH Newest (iArchiveID) AS (
  SELECT iArchiveID FROM Game
  WHERE iModID = 14223                      -- edit: the mod's ID
    AND szRulesetKey = 'AdvCiv.types.1'     -- edit: the ruleset key
  ORDER BY iArchiveID DESC
  LIMIT 10                                  -- edit: the newest N games; -1 for all
)
SELECT g.szEndKey, count(*) AS iGames
FROM Newest CROSS JOIN Game AS g ON g.iArchiveID = Newest.iArchiveID
GROUP BY g.szEndKey
ORDER BY g.szEndKey;
