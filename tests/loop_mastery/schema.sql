-- Proposal for a NEW per-game schema step. Never run against the archive.
-- Duplicate the scope identifiers for independent lab inspection.
CREATE TABLE MasterySeed (
    iOne INTEGER PRIMARY KEY CHECK (iOne = 1),
    iPolicy INTEGER NOT NULL CHECK (iPolicy BETWEEN 1 AND 2147483647),
    iModID INTEGER NOT NULL,
    szRulesetKey TEXT NOT NULL,
    szScope TEXT NOT NULL CHECK (szScope IN ('ALL','SERIES','SEASON')),
    szSeries TEXT, szSeason TEXT,
    iHorizon INTEGER NOT NULL CHECK (iHorizon BETWEEN -1 AND 1000),
    iConsidered INTEGER NOT NULL CHECK (iConsidered BETWEEN 0 AND 2147483647),
    iRejected INTEGER NOT NULL CHECK (iRejected BETWEEN 0 AND iConsidered),
    CHECK (szScope <> 'ALL' OR szSeries IS NULL),
    CHECK (szScope = 'SEASON' OR szSeason IS NULL)
) STRICT;

-- All recognized ordinary types, including currently disabled ones.
CREATE TABLE MasteryCatalog (
    szVictoryKey TEXT PRIMARY KEY CHECK (length(szVictoryKey) BETWEEN 1 AND 127),
    bEnabledNow INTEGER NOT NULL CHECK (bEnabledNow IN (0,1)),
    bRequired INTEGER NOT NULL CHECK (bRequired IN (0,1))
) STRICT, WITHOUT ROWID;

-- One appearance per game and joining leader, pooled across controllers.
CREATE TABLE MasteryLeader (
    szLeaderKey TEXT PRIMARY KEY CHECK (length(szLeaderKey) BETWEEN 1 AND 127),
    iGames INTEGER NOT NULL CHECK (iGames BETWEEN 1 AND 2147483647)
) STRICT, WITHOUT ROWID;

-- A key outside today's catalog remains auditable. It awards nothing.
CREATE TABLE MasteryRoute (
    szLeaderKey TEXT NOT NULL REFERENCES MasteryLeader(szLeaderKey),
    szVictoryKey TEXT NOT NULL CHECK (length(szVictoryKey) BETWEEN 1 AND 127),
    iEnabled INTEGER NOT NULL CHECK (iEnabled BETWEEN 0 AND 2147483647),
    iRetiredEnabled INTEGER NOT NULL CHECK (iRetiredEnabled BETWEEN 0 AND iEnabled),
    iWins INTEGER NOT NULL CHECK (iWins BETWEEN 0 AND iEnabled - iRetiredEnabled),
    iUnverifiedWins INTEGER NOT NULL CHECK (iUnverifiedWins BETWEEN 0 AND 2147483647 - iEnabled),
    PRIMARY KEY (szLeaderKey, szVictoryKey),
    CHECK (iEnabled + iUnverifiedWins > 0)
) STRICT, WITHOUT ROWID;
