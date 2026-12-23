-- Open the seed, never the archive. Cross-join only for this browser report.
-- bEnabledNow and the history column intentionally describe separate worlds.
SELECT l.szLeaderKey, c.szVictoryKey, c.bRequired, c.bEnabledNow,
       l.iGames, coalesce(r.iEnabled,0) AS iEnabled,
       coalesce(r.iRetiredEnabled,0) AS iRetiredEnabled,
       coalesce(r.iWins,0) AS iWins, coalesce(r.iUnverifiedWins,0) AS iUnverifiedWins,
       CASE WHEN r.iWins>0 THEN 'WON'
            WHEN r.iUnverifiedWins>0 THEN 'CHECK_RESULT'
            WHEN r.iEnabled>0 THEN 'ENABLED_UNWON'
            ELSE 'NO_RECORDED_ENABLE' END AS history
FROM MasteryLeader l CROSS JOIN MasteryCatalog c
LEFT JOIN MasteryRoute r ON r.szLeaderKey=l.szLeaderKey AND r.szVictoryKey=c.szVictoryKey
ORDER BY l.szLeaderKey,c.szVictoryKey;
