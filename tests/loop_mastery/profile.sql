-- Optional extra per-game tables for an enrolled season, populated ONLY from
-- trusted pre-enrollment and official result receipts. Not inferred from v1.
-- Series and Season here are immutable IDs, independent of the file's labels.
CREATE TABLE MasteryEnrollment (
 iOne INTEGER PRIMARY KEY CHECK (iOne=1),
 szSeriesID TEXT NOT NULL, szSeasonID TEXT NOT NULL,
 iPolicyVersion INTEGER NOT NULL, iNextOrdinal INTEGER NOT NULL CHECK(iNextOrdinal>0)
) STRICT;
CREATE TABLE MasteryProfile (
 szProfileID TEXT PRIMARY KEY,
 iFirstStrict INTEGER CHECK(iFirstStrict>0),
 iFirstCollection INTEGER CHECK(iFirstCollection>0)
) STRICT, WITHOUT ROWID;
-- Every collected required type appears once. NULL means outside active run.
CREATE TABLE MasteryProgress (
 szProfileID TEXT NOT NULL REFERENCES MasteryProfile(szProfileID),
 szVictoryKey TEXT NOT NULL REFERENCES MasteryCatalog(szVictoryKey),
 iRunPosition INTEGER CHECK(iRunPosition BETWEEN 1 AND 128),
 PRIMARY KEY (szProfileID,szVictoryKey),
 UNIQUE (szProfileID,iRunPosition)
) STRICT, WITHOUT ROWID;
