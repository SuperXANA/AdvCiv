-- Lab scratch connection only. Input rows have passed scope and hash checks.
-- SGame contains a canonical winning key or NULL. SEnabled is deduplicated.
-- Group inside each game before grouping across games.
WITH Entry AS (
 SELECT g.id, p.leader, g.ending, g.victory,
        max(CASE WHEN g.ending='VICTORY' AND g.winner IS NOT NULL AND
          (p.pid=g.winner OR (p.team=g.winner AND p.alive=1))
          THEN 1 ELSE 0 END) AS credited
 FROM SGame g JOIN SPlayer p ON p.id=g.id
 GROUP BY g.id,p.leader
), Fact AS (
 SELECT a.leader, e.route, 1 AS enabled, (a.ending='RETIRED') AS retired,
        CASE WHEN a.credited AND a.victory=e.route THEN 1 ELSE 0 END AS won,
        0 AS unverified
 FROM Entry a JOIN SEnabled e ON e.id=a.id
 UNION ALL
 SELECT a.leader, a.victory, 0, 0, 0, 1 FROM Entry a
 WHERE a.credited=1 AND NOT EXISTS (
   SELECT 1 FROM SEnabled e WHERE e.id=a.id AND e.route=a.victory)
)
SELECT leader,route,sum(enabled),sum(retired),sum(won),sum(unverified)
FROM Fact GROUP BY leader,route ORDER BY leader,route;
