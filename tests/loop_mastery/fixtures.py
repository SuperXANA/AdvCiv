"""Synthetic games only. The fixture writer is never used on external input."""
import sqlite3
from contextlib import closing
import archive_v1 as v1
from seed import MOD, RULES, C,D,Q,S,L,T, write_new

AQ, NR, RU = "LEADER_AQASHA", "LEADER_NERATH", "LEADER_RUSA"
PEOPLE = ((AQ,0,0,1),(NR,1,1,1),(RU,2,2,1))
NORMAL = (Q,S,C,D,L)
def game(db, aid, route=None, win=None, *, end=None, enabled=NORMAL, people=PEOPLE,
         mod=MOD, rules=RULES, series="EQUUS", season="S1", gid=None):
    end = end or ("VICTORY" if route else "RETIRED")
    gid = gid or ("%016x" % aid)
    db.execute("""INSERT INTO Game(iArchiveID,szGameID,szRulesetKey,iStartTurn,iEndTurn,
      szEndKey,szVictoryKey,bExtended,iSessions,iModID,szSeries,szSeason,
      iGameSchemaVersion,szArchivedUTC,iRecordHashVersion)
      VALUES(?,?,?,0,?,?,?,0,1,?,?,?,3,'2026-12-22 00:00:00',1)""",
      (aid,gid,rules,1 if end=="RETIRED" else 331,end,route,mod,series,season))
    for name,pid,team,alive in people:
        db.execute("""INSERT INTO Participant(iArchiveID,iParticipantID,iPlayerID,
             szLeaderKey,szCivKey,bHumanAtJoin,iGeneration,iTurnJoined,bAlive,
             iTeamLeaderParticipantID,bAutoPlay) VALUES(?,?,?,?,?,0,0,0,?,?,0)""",
             (aid,pid,pid,name,'CIVILIZATION_FIXTURE',alive,team))
    db.executemany("INSERT INTO GameVictory VALUES(?,?,?)",
                   [(aid,i,k) for i,k in enumerate(enabled)])
    db.execute("UPDATE Game SET iWinnerParticipantID=? WHERE iArchiveID=?", (win,aid))
    seal(db,aid)

def seal(db,aid):
    db.execute("UPDATE Game SET szRecordHash=? WHERE iArchiveID=?", (v1.digest(db,aid),aid))

def example(db):
    game(db,1,Q,0)
    game(db,2,S,0)
    game(db,3,Q,0,people=((AQ,0,0,1),(NR,1,0,1),(RU,2,0,0)))
    game(db,4,C,1)
    game(db,5,enabled=(Q,D))
    game(db,6,end="TIME",enabled=(Q,D,T))
    game(db,7,C,2)
    game(db,8)
    game(db,9,Q,1)
    game(db,10,Q,0)
    game(db,11,end="DEFEAT")
    game(db,12,Q,0)
    game(db,13,Q,0)
    game(db,14,D,0,series="OTHER")
    game(db,15,L,0,season="S2")
    game(db,16,T,0,enabled=(T,),series=None,season=None)
    game(db,17,C,0,mod=42)
    game(db,18,C,0,rules="AdvCiv.types.2")

def make(path, setup=example):
    with closing(sqlite3.connect(":memory:")) as db:
        v1.create(db)
        with db:
            setup(db)
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("bad fixture linkage")
        write_new(path,db.serialize())
