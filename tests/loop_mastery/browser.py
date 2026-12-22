"""Synthetic-only SQLite browser workbook. Its Lab objects never go into a save."""
from contextlib import closing
from pathlib import Path
import sqlite3
from seed import HOME, write_new, Q, S, stage
from fixtures import game, AQ
import archive_v1 as v1

def paired_examples():
    for label,route in (("Conquest + Conquest",Q),("Conquest + Space",S)):
        with closing(sqlite3.connect(":memory:")) as src:
            v1.create(src)
            with src:
                game(src,1,Q,0)
                game(src,2,route,0)
            src.execute("PRAGMA query_only=ON")
            src.execute("BEGIN")
            endings=src.execute((HOME/"baseline-endings.sql").read_text()).fetchone()
            leaders=src.execute((HOME/"baseline-leaders.sql").read_text()).fetchall()
            wins=next(r[4] for r in leaders if r[0]==AQ)
            with closing(stage(src)) as book:
                types=book.execute("SELECT count(*) FROM MasteryRoute WHERE szLeaderKey=? AND iWins>0",(AQ,)).fetchone()[0]
            yield label, str(endings[1])+" "+endings[0], wins, types

def browse(out, comparisons):
    # These three inputs were just created by run_lab.py using only demo data.
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize((out/"same_season_all.sqlite").read_bytes())
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""
          CREATE TABLE LabWindows (
              iOrder INTEGER PRIMARY KEY, Scenario TEXT, Considered INTEGER, Rejected INTEGER,
              AqashaWins INTEGER, AqashaTypes INTEGER, AqashaRoutes TEXT, Bytes INTEGER);
          CREATE TABLE LabExamples (
              Scenario TEXT PRIMARY KEY, Endings TEXT, AqashaWins INTEGER, AqashaTypes INTEGER);
          CREATE TABLE LabEvents (
              Game INTEGER PRIMARY KEY, Series TEXT, Season TEXT, ModID INTEGER,
              Ruleset TEXT, Ending TEXT, WinningRoute TEXT, NamedWinner TEXT);
          CREATE TABLE LabProfiles (
              Profile TEXT PRIMARY KEY, FirstStrict INTEGER, FirstCollection INTEGER);
          CREATE TABLE LabReadMe (Topic TEXT PRIMARY KEY, Explanation TEXT);
        """)
        db.execute("CREATE VIEW LabCoverage AS\n"+(HOME/"inspect.sql").read_text())
        db.execute("""CREATE VIEW LabDistinct AS
          SELECT szLeaderKey, sum(iWins) AS Wins, sum(iWins>0) AS DistinctWins,
                 sum(iWins>0 AND bRequired=1) AS RequiredTypesWon,
                 sum(bRequired) AS RequiredTypes
          FROM LabCoverage GROUP BY szLeaderKey ORDER BY szLeaderKey""")
        db.executemany("INSERT INTO LabWindows VALUES(?,?,?,?,?,?,?,?)",
                       [(i,*r) for i,r in enumerate(comparisons,1)])
        db.executemany("INSERT INTO LabExamples VALUES(?,?,?,?)",paired_examples())
        db.executemany("INSERT INTO LabReadMe VALUES(?,?)",[
            ("1. Scope","All data is synthetic. Mastery tables cover EQUUS / S1, 13 games. This is a browser workbook only."),
            ("2. LabWindows","Compare Aqasha's histories. The first row applies the ordinary Build B window. Bytes measure the separate seed file."),
            ("3. LabCoverage","History and EnabledNow are independent. A retired game adds an enabled observation. NO_RECORDED_ENABLE cannot establish why a key is missing."),
            ("4. LabDistinct","DistinctWins counts today's recognized types. RequiredTypesWon uses three sample objectives. Neither metric is a profile award."),
            ("5. LabEvents","The winner is the named participant. In game 3 Nerath also receives living teammate credit. Rusa is dead."),
            ("6. LabProfiles","A second, independent seven-receipt example. AI-B explicitly forfeits receipt 5. Both AI profiles collect three types on 6. Only AI-A earns the strict award."),
            ("7. LabExamples","Two tiny counterexamples, independent of EQUUS. Both archived ending totals and both win totals match.")])
        with closing(sqlite3.connect(":memory:")) as src:
            src.deserialize((out/"synthetic-archive.sqlite").read_bytes())
            db.executemany("INSERT INTO LabEvents VALUES(?,?,?,?,?,?,?,?)",src.execute("""
                SELECT g.iArchiveID,g.szSeries,g.szSeason,g.iModID,g.szRulesetKey,g.szEndKey,
                       g.szVictoryKey,p.szLeaderKey
                FROM Game g LEFT JOIN Participant p ON g.iArchiveID=p.iArchiveID
                 AND g.iWinnerParticipantID=p.iParticipantID ORDER BY g.iArchiveID"""))
            src.deserialize((out/"enrollment-example.sqlite").read_bytes())
            db.executemany("INSERT INTO LabProfiles VALUES(?,?,?)",
                           src.execute("SELECT * FROM MasteryProfile ORDER BY szProfileID"))
        db.commit()
        if db.execute("PRAGMA integrity_check").fetchone()!=("ok",) or db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("invalid browser workbook")
        write_new(out/"Loop-Mastery-Lab.sqlite",db.serialize())
