-- archive query: leaders
-- One row per leader in the window, apart for the participants that a
-- person played (bHumanPlayed 1) and those that the AI played (0).
WITH Newest (iArchiveID) AS (
  SELECT iArchiveID FROM Game
  WHERE iModID = 14223                      -- edit: the mod's ID
    AND szRulesetKey = 'AdvCiv.types.1'     -- edit: the ruleset key
  ORDER BY iArchiveID DESC
  LIMIT 10                                  -- edit: the newest N games; -1 for all
),
Fact (iArchiveID, iParticipantID, szFact, szCause, iValue, iBaseValue) AS (
  -- A participant, with its score if it was alive when the game ended
  SELECT p.iArchiveID, p.iParticipantID, 'appearance', '',
         CASE WHEN p.bAlive = 1 THEN p.iScore END, NULL
  FROM Newest CROSS JOIN Participant AS p ON p.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A win: the winner, and each living member of the winner's team
  SELECT p.iArchiveID, p.iParticipantID, 'win', '', NULL, NULL
  FROM Newest CROSS JOIN Game AS g ON g.iArchiveID = Newest.iArchiveID
  CROSS JOIN Participant AS p ON p.iArchiveID = g.iArchiveID
  WHERE p.iParticipantID = g.iWinnerParticipantID
     OR (p.iTeamLeaderParticipantID = g.iWinnerParticipantID AND p.bAlive = 1)
  UNION ALL
  -- A death
  SELECT x.iArchiveID, x.iParticipantID, 'elimination', '', NULL, NULL
  FROM Newest CROSS JOIN Elimination AS x ON x.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A conquest: the last city of another participant taken
  SELECT x.iArchiveID, x.iTakerParticipantID, 'conquest', '', NULL, NULL
  FROM Newest CROSS JOIN Elimination AS x ON x.iArchiveID = Newest.iArchiveID
  WHERE x.szCauseKey = 'CONQUERED' AND x.iTakerParticipantID IS NOT NULL
  UNION ALL
  -- A war declared, with what it was worth to the declarer
  SELECT w.iArchiveID, w.iDeclarerParticipantID, 'declared',
         CASE WHEN w.szCauseKey IN ('DIRECT', 'HIRED') THEN w.szCauseKey
              ELSE 'OTHER' END,
         w.iDeclarerUtility, w.iDeclarerBaseUtility
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- A war received
  SELECT w.iArchiveID, w.iTargetParticipantID, 'received',
         CASE WHEN w.szCauseKey IN ('DIRECT', 'HIRED') THEN w.szCauseKey
              ELSE 'OTHER' END,
         NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  UNION ALL
  -- What a war was worth to the side that its declarer was weighed
  -- against: the target, or the target's master
  SELECT w.iArchiveID, w.iAgainstParticipantID, 'weighed', '',
         w.iTargetUtility, w.iTargetBaseUtility
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iAgainstParticipantID IS NOT NULL
  UNION ALL
  -- A war lost (by capitulation or elimination) ...
  SELECT w.iArchiveID, w.iLoserParticipantID, 'war lost', '', NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iLoserParticipantID IS NOT NULL
  UNION ALL
  -- ... and the same war won by the other side
  SELECT w.iArchiveID,
         CASE WHEN w.iLoserParticipantID = w.iDeclarerParticipantID
              THEN w.iTargetParticipantID ELSE w.iDeclarerParticipantID END,
         'war won', '', NULL, NULL
  FROM Newest CROSS JOIN War AS w ON w.iArchiveID = Newest.iArchiveID
  WHERE w.iLoserParticipantID IS NOT NULL
)
SELECT p.szLeaderKey,
       max(p.szLeaderName) AS szLeaderName,
       CASE WHEN p.bHumanAtJoin = 1 AND ifnull(p.bAutoPlay, 0) = 0
            THEN 1 ELSE 0 END AS bHumanPlayed,
       sum(f.szFact = 'appearance') AS iAppearances,
       sum(f.szFact = 'win') AS iWins,
       sum(f.szFact = 'elimination') AS iEliminations,
       sum(f.szFact = 'conquest') AS iConquests,
       sum(CASE WHEN f.szFact = 'appearance' THEN f.iValue END) AS iScoreSum,
       count(CASE WHEN f.szFact = 'appearance' THEN f.iValue END) AS iScoreCount,
       sum(f.szFact = 'declared' AND f.szCause = 'DIRECT') AS iDeclaredDirect,
       sum(f.szFact = 'declared' AND f.szCause = 'HIRED') AS iDeclaredHired,
       sum(f.szFact = 'declared' AND f.szCause = 'OTHER') AS iDeclaredOther,
       sum(f.szFact = 'received' AND f.szCause = 'DIRECT') AS iReceivedDirect,
       sum(f.szFact = 'received' AND f.szCause = 'HIRED') AS iReceivedHired,
       sum(f.szFact = 'received' AND f.szCause = 'OTHER') AS iReceivedOther,
       sum(f.szFact = 'war won') AS iWarsWon,
       sum(f.szFact = 'war lost') AS iWarsLost,
       sum(CASE WHEN f.szFact = 'declared' THEN f.iValue END) AS iDeclarerUtilitySum,
       count(CASE WHEN f.szFact = 'declared' THEN f.iValue END) AS iDeclarerUtilityCount,
       sum(CASE WHEN f.szFact = 'declared' THEN f.iBaseValue END) AS iDeclarerBaseSum,
       count(CASE WHEN f.szFact = 'declared' THEN f.iBaseValue END) AS iDeclarerBaseCount,
       sum(CASE WHEN f.szFact = 'weighed' THEN f.iValue END) AS iTargetUtilitySum,
       count(CASE WHEN f.szFact = 'weighed' THEN f.iValue END) AS iTargetUtilityCount,
       sum(CASE WHEN f.szFact = 'weighed' THEN f.iBaseValue END) AS iTargetBaseSum,
       count(CASE WHEN f.szFact = 'weighed' THEN f.iBaseValue END) AS iTargetBaseCount
FROM Fact AS f
CROSS JOIN Participant AS p
  ON p.iArchiveID = f.iArchiveID AND p.iParticipantID = f.iParticipantID
GROUP BY p.szLeaderKey, bHumanPlayed
ORDER BY p.szLeaderKey, bHumanPlayed DESC;
