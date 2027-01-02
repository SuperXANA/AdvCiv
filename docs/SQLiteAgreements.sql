-- Read-only inspection of a schema 3 CvGameArchive.sqlite.
-- These queries inspect the stored evidence. They do not recompute record hashes.

-- One row per game. A NULL count means unavailable. A zero applies only
-- to the observation window. UPGRADE never vouches for earlier turns.
SELECT g.iArchiveID, g.szGameID,
       CASE WHEN c.iFromTurn IS NULL THEN 'UNAVAILABLE'
            WHEN c.szSourceKey = 'UPGRADE' THEN 'PARTIAL'
            ELSE 'FROM_SETUP' END AS coverage,
       c.iFromTurn, g.iEndTurn,
       CASE WHEN c.iFromTurn IS NOT NULL THEN
         (SELECT count(*) FROM Agreement a WHERE a.iArchiveID = g.iArchiveID)
       END AS intervals
FROM Game g
LEFT JOIN AgreementCoverage c ON c.iArchiveID = g.iArchiveID AND g.iRecordHashVersion = 3
ORDER BY g.iArchiveID;

-- One row per treaty. An active agreement has no recorded cancellation.
SELECT a.iArchiveID, a.iAgreementID, a.szKindKey, a.iTeamA, a.iTeamB,
       a.szOriginKey, a.iStartTurn, f.iEndTurn,
       coalesce(f.szEndKey, 'ACTIVE_AT_END') AS outcome,
       coalesce(f.iEndTurn, g.iEndTurn) - a.iStartTurn AS observedTurns
FROM Agreement a
JOIN Game g USING (iArchiveID)
JOIN AgreementCoverage c USING (iArchiveID)
LEFT JOIN AgreementEnd f USING (iArchiveID, iAgreementID)
WHERE g.iRecordHashVersion = 3
ORDER BY a.iArchiveID, a.iAgreementID;

-- Slices for attribution. Retain zero-turn changes for audit. A missing key
-- is unknown. Do not coalesce it to a leader's final personality.
WITH slices AS (
    SELECT d.*, a.szKindKey,
           lead(d.iTurn, 1, coalesce(f.iEndTurn, g.iEndTurn)) OVER (
               PARTITION BY d.iArchiveID, d.iAgreementID ORDER BY d.iIdentityID
           ) AS untilTurn
    FROM AgreementIdentity d
    JOIN Agreement a USING (iArchiveID, iAgreementID)
    JOIN Game g USING (iArchiveID)
    JOIN AgreementCoverage c USING (iArchiveID)
    LEFT JOIN AgreementEnd f USING (iArchiveID, iAgreementID)
    WHERE g.iRecordHashVersion = 3
)
SELECT d.iArchiveID, d.iAgreementID, d.szKindKey, d.iIdentityID,
       d.iTurn, d.untilTurn, d.untilTurn - d.iTurn AS observedTurns,
       d.iParticipantA, p.szLeaderKey AS leaderA, p.szPersonalityKey AS personalityA,
       d.iParticipantB, q.szLeaderKey AS leaderB, q.szPersonalityKey AS personalityB
FROM slices d
LEFT JOIN ParticipantPersonality p ON p.iArchiveID = d.iArchiveID
 AND p.iPersonalityID = (
     SELECT max(iPersonalityID) FROM ParticipantPersonality
     WHERE iArchiveID = d.iArchiveID AND iParticipantID = d.iParticipantA
       AND iPersonalityID < d.iPersonalitiesBefore)
LEFT JOIN ParticipantPersonality q ON q.iArchiveID = d.iArchiveID
 AND q.iPersonalityID = (
     SELECT max(iPersonalityID) FROM ParticipantPersonality
     WHERE iArchiveID = d.iArchiveID AND iParticipantID = d.iParticipantB
       AND iPersonalityID < d.iPersonalitiesBefore)
ORDER BY d.iArchiveID, d.iAgreementID, d.iIdentityID;
