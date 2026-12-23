"""Build A archive v1 fixtures and exact record checks for the mastery lab.

The SQL tuples below are the frozen version-1 aSteps and aRecordHash1 from
SuperXANA/AdvCiv, CvGameCoreDLL/CvArchiveDatabaseSchema.h. The stream follows
CvDatabaseManager.cpp, hashRecord and isRecordIntact. The two reference
digests in tests/test_sqlite_archive.py match this implementation.

Use create() only on a fresh lab database. Reads expect the archive as main
on a dedicated sqlite3 connection. The caller owns the transaction and must
keep one snapshot across candidate selection, verification and aggregation.
A matching checksum never substitutes for domain or schema validation.
"""

import sqlite3
import struct

APPLICATION_ID = 1131824961
USER_VERSION = 1
HASH_VERSION = 1
MAX_ROWS = 100000
MAX_TEXT_BYTES = 255

DDL = (
    "CREATE TABLE main.Game ("
    "iArchiveID INTEGER PRIMARY KEY, "
    "szGameID TEXT NOT NULL UNIQUE, "
    "szRulesetKey TEXT NOT NULL, "
    "iStartTurn INTEGER NOT NULL, "
    "iEndTurn INTEGER NOT NULL, "
    "szEndKey TEXT NOT NULL, "
    "szVictoryKey TEXT, "
    "iWinnerParticipantID INTEGER, "
    "bExtended INTEGER NOT NULL, "
    "iSessions INTEGER NOT NULL, "
    "iModID INTEGER, "
    "szModName TEXT, "
    "szSeries TEXT, "
    "szSeason TEXT, "
    "szHandicapKey TEXT, "
    "szAIHandicapKey TEXT, "
    "szWorldSizeKey TEXT, "
    "szClimateKey TEXT, "
    "szSeaLevelKey TEXT, "
    "szStartEraKey TEXT, "
    "szGameSpeedKey TEXT, "
    "szCalendarKey TEXT, "
    "iStartYear INTEGER, "
    "szMapScriptName TEXT, "
    "iMapWidth INTEGER, "
    "iMapHeight INTEGER, "
    "iMaxTurns INTEGER, "
    "bScenario INTEGER, "
    "bUWAI INTEGER, "
    "iMajorCivsAtStart INTEGER, "
    "iGameSchemaVersion INTEGER NOT NULL, "
    "szArchivedUTC TEXT NOT NULL, "
    "szRecordHash TEXT, "
    "iRecordHashVersion INTEGER, "
    "FOREIGN KEY (iArchiveID, iWinnerParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID)"
    ");",

    "CREATE TABLE main.GameOption ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iOptionID INTEGER NOT NULL, "
    "szOptionKey TEXT NOT NULL, "
    "PRIMARY KEY (iArchiveID, iOptionID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.GameVictory ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iVictoryID INTEGER NOT NULL, "
    "szVictoryKey TEXT NOT NULL, "
    "PRIMARY KEY (iArchiveID, iVictoryID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.SchemaUpgrade ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iToVersion INTEGER NOT NULL, "
    "iFromVersion INTEGER NOT NULL, "
    "iTurn INTEGER NOT NULL, "
    "PRIMARY KEY (iArchiveID, iToVersion)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.Participant ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iParticipantID INTEGER NOT NULL, "
    "iPlayerID INTEGER NOT NULL, "
    "szLeaderKey TEXT NOT NULL, "
    "szCivKey TEXT NOT NULL, "
    "bHumanAtJoin INTEGER NOT NULL, "
    "iParentParticipantID INTEGER, "
    "iGeneration INTEGER NOT NULL, "
    "iTurnJoined INTEGER NOT NULL, "
    "szLeaderName TEXT, "
    "szCivName TEXT, "
    "iScore INTEGER, "
    "bAlive INTEGER, "
    "iTeamLeaderParticipantID INTEGER, "
    "bAutoPlay INTEGER, "
    "PRIMARY KEY (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iParentParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iTeamLeaderParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.ParticipantPersonality ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iPersonalityID INTEGER NOT NULL, "
    "iParticipantID INTEGER NOT NULL, "
    "iTurn INTEGER NOT NULL, "
    "iWarsBefore INTEGER NOT NULL, "
    "szLeaderKey TEXT, "
    "szPersonalityKey TEXT, "
    "PRIMARY KEY (iArchiveID, iPersonalityID), "
    "FOREIGN KEY (iArchiveID, iParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.ParticipantControl ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iControlID INTEGER NOT NULL, "
    "iParticipantID INTEGER NOT NULL, "
    "iTurn INTEGER NOT NULL, "
    "iWarsBefore INTEGER NOT NULL, "
    "szControlKey TEXT NOT NULL, "
    "PRIMARY KEY (iArchiveID, iControlID), "
    "FOREIGN KEY (iArchiveID, iParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.Contact ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iParticipantID INTEGER NOT NULL, "
    "iOtherParticipantID INTEGER NOT NULL, "
    "iTurn INTEGER NOT NULL, "
    "bInheritedWar INTEGER NOT NULL, "
    "PRIMARY KEY (iArchiveID, iParticipantID, iOtherParticipantID), "
    "FOREIGN KEY (iArchiveID, iParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iOtherParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.War ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iWarID INTEGER NOT NULL, "
    "iStartTurn INTEGER NOT NULL, "
    "iDeclarerParticipantID INTEGER NOT NULL, "
    "iTargetParticipantID INTEGER NOT NULL, "
    "szCauseKey TEXT NOT NULL, "
    "szWarPlanKey TEXT NOT NULL, "
    "iSponsorParticipantID INTEGER, "
    "iDeclarerUtility INTEGER, "
    "iTargetUtility INTEGER, "
    "iAgainstParticipantID INTEGER, "
    "iDeclarerBaseUtility INTEGER, "
    "iTargetBaseUtility INTEGER, "
    "iDeclarerPersonalityID INTEGER, "
    "iAgainstPersonalityID INTEGER, "
    "iEndTurn INTEGER, "
    "szEndKey TEXT, "
    "iLoserParticipantID INTEGER, "
    "PRIMARY KEY (iArchiveID, iWarID), "
    "FOREIGN KEY (iArchiveID, iDeclarerParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iTargetParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iSponsorParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iAgainstParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iLoserParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iDeclarerPersonalityID) "
    "REFERENCES ParticipantPersonality (iArchiveID, iPersonalityID), "
    "FOREIGN KEY (iArchiveID, iAgainstPersonalityID) "
    "REFERENCES ParticipantPersonality (iArchiveID, iPersonalityID)"
    ") WITHOUT ROWID;",

    "CREATE TABLE main.Elimination ("
    "iArchiveID INTEGER NOT NULL REFERENCES Game (iArchiveID), "
    "iEliminationID INTEGER NOT NULL, "
    "iTurn INTEGER NOT NULL, "
    "iParticipantID INTEGER NOT NULL, "
    "szCauseKey TEXT NOT NULL, "
    "iTakerParticipantID INTEGER, "
    "iScore INTEGER, "
    "bConfirmed INTEGER NOT NULL, "
    "PRIMARY KEY (iArchiveID, iEliminationID), "
    "FOREIGN KEY (iArchiveID, iParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID), "
    "FOREIGN KEY (iArchiveID, iTakerParticipantID) "
    "REFERENCES Participant (iArchiveID, iParticipantID)"
    ") WITHOUT ROWID;",
)

HASH_QUERIES = (
    "SELECT szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, "
    "szVictoryKey, iWinnerParticipantID, bExtended, iSessions, iModID, "
    "szModName, szHandicapKey, szAIHandicapKey, szWorldSizeKey, "
    "szClimateKey, szSeaLevelKey, szStartEraKey, szGameSpeedKey, "
    "szCalendarKey, iStartYear, szMapScriptName, iMapWidth, iMapHeight, "
    "iMaxTurns, bScenario, bUWAI, iMajorCivsAtStart, iGameSchemaVersion "
    "FROM main.Game WHERE iArchiveID = ?1 LIMIT ?2;",

    "SELECT iOptionID, szOptionKey FROM main.GameOption "
    "WHERE iArchiveID = ?1 ORDER BY iOptionID LIMIT ?2;",

    "SELECT iVictoryID, szVictoryKey FROM main.GameVictory "
    "WHERE iArchiveID = ?1 ORDER BY iVictoryID LIMIT ?2;",

    "SELECT iToVersion, iFromVersion, iTurn "
    "FROM main.SchemaUpgrade "
    "WHERE iArchiveID = ?1 ORDER BY iToVersion LIMIT ?2;",

    "SELECT iParticipantID, iPlayerID, szLeaderKey, szCivKey, "
    "bHumanAtJoin, iParentParticipantID, iGeneration, iTurnJoined, "
    "szLeaderName, szCivName, iScore, bAlive, iTeamLeaderParticipantID, "
    "bAutoPlay FROM main.Participant "
    "WHERE iArchiveID = ?1 ORDER BY iParticipantID LIMIT ?2;",

    "SELECT iPersonalityID, iParticipantID, iTurn, iWarsBefore, "
    "szLeaderKey, szPersonalityKey FROM main.ParticipantPersonality "
    "WHERE iArchiveID = ?1 ORDER BY iPersonalityID LIMIT ?2;",

    "SELECT iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey "
    "FROM main.ParticipantControl "
    "WHERE iArchiveID = ?1 ORDER BY iControlID LIMIT ?2;",

    "SELECT iParticipantID, iOtherParticipantID, iTurn, bInheritedWar "
    "FROM main.Contact "
    "WHERE iArchiveID = ?1 ORDER BY iParticipantID, iOtherParticipantID "
    "LIMIT ?2;",

    "SELECT iWarID, iStartTurn, iDeclarerParticipantID, "
    "iTargetParticipantID, szCauseKey, szWarPlanKey, iSponsorParticipantID, "
    "iDeclarerUtility, iTargetUtility, iAgainstParticipantID, "
    "iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, "
    "iAgainstPersonalityID, iEndTurn, szEndKey, "
    "iLoserParticipantID FROM main.War "
    "WHERE iArchiveID = ?1 ORDER BY iWarID LIMIT ?2;",

    "SELECT iEliminationID, iTurn, iParticipantID, szCauseKey, "
    "iTakerParticipantID, iScore, bConfirmed FROM main.Elimination "
    "WHERE iArchiveID = ?1 ORDER BY iEliminationID LIMIT ?2;",
)


def create(db):
    """Create an empty, marked synthetic archive. Refuse a populated main."""
    if db.in_transaction or db.execute(
            "SELECT 1 FROM main.sqlite_master LIMIT 1").fetchone() is not None:
        raise ValueError("create() needs a fresh, empty lab database")
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN")
    try:
        for step in DDL:
            db.execute(step)
        db.execute("PRAGMA main.application_id = %d" % APPLICATION_ID)
        db.execute("PRAGMA main.user_version = %d" % USER_VERSION)
        db.commit()
    except BaseException:
        db.rollback()
        raise


class _Text(bytes):
    """Keep the original SQLite text bytes distinguishable from BLOBs."""


def _stream(cursor, archive_id):
    yield b"V" + struct.pack(">I", HASH_VERSION)
    for index, query in enumerate(HASH_QUERIES):
        yield bytes((ord("T"), index))
        count = 0
        for row in cursor.execute(query, (archive_id, MAX_ROWS + 1)):
            count += 1
            if count > MAX_ROWS:
                raise ValueError("too many rows in one game's table")
            yield b"R"
            for cell in row:
                if cell is None:
                    yield b"N" + struct.pack(">I", 0)
                elif type(cell) is int:
                    yield b"I" + struct.pack(">Iq", 8, cell)
                elif type(cell) is _Text and len(cell) <= MAX_TEXT_BYTES:
                    yield b"S" + struct.pack(">I", len(cell)) + cell
                else:
                    raise ValueError("non-record value or text over 255 bytes")
        if index == 0 and count != 1:
            raise ValueError("missing or ambiguous game")


def digest(db, archive_id):
    """Compute a version-1 record hash without updating any rows."""
    cursor = db.cursor()
    cursor.row_factory = None
    old_factory = db.text_factory
    try:
        db.text_factory = _Text
        value = 0xCBF29CE484222325
        for block in _stream(cursor, archive_id):
            for byte in block:
                value = ((value ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
        return "%016x" % value
    finally:
        db.text_factory = old_factory
        cursor.close()


def intact(db, archive_id):
    """True only for a stored version-1 TEXT checksum matching its record."""
    cursor = db.cursor()
    cursor.row_factory = None
    old_factory = db.text_factory
    try:
        db.text_factory = _Text
        row = cursor.execute(
            "SELECT szRecordHash, iRecordHashVersion FROM main.Game "
            "WHERE iArchiveID = ?1;", (archive_id,)).fetchone()
        return bool(row and type(row[0]) is _Text and len(row[0]) == 16
                    and type(row[1]) is int and row[1] == HASH_VERSION
                    and row[0] == digest(db, archive_id).encode("ascii"))
    except (sqlite3.Error, ValueError, OverflowError):
        return False
    finally:
        db.text_factory = old_factory
        cursor.close()

