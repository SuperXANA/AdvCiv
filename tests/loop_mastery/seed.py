"""Read scoped, hash-checked archive-v1 records into a fresh private seed.

Python 3.11+, SQLite 3.37+. Intended for local trusted Build A files and
the supplied fixtures. No arbitrary SQL is accepted from the input.
"""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import archive_v1 as v1

HOME = Path(__file__).resolve().parent
MOD, RULES = 14223, "AdvCiv.types.1"
C, D, Q, S, L, T, P = ("VICTORY_" + t for t in
    "CULTURAL DIPLOMATIC CONQUEST SPACE_RACE DOMINATION TIME SCORE".split())
CATALOG = frozenset((C, D, Q, S, L, T, P))
REQUIRED = frozenset((C, D, Q))
NOW = REQUIRED | {T}
LIMIT = 2147483647
ENDINGS = {"VICTORY", "RETIRED", "TIME", "OTHER", "DEFEAT", "RISE_FALL"}

def valid(ok):
    if not ok:
        raise ValueError("invalid or out-of-bounds seed input")

def key(s):
    valid(type(s) is str and 0 < len(s) <= 127 and s.isascii() and s.isprintable())
    return s

def integer(n, start=0):
    valid(type(n) is int and start <= n <= LIMIT)
    return n

@contextmanager
def archive(path):
    """One short-lived reader. No create, attach, label writes or schema upgrades."""
    url = Path(path).resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(url, uri=True, timeout=0.2)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        if hasattr(db, "setconfig"):
            for flag in (sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER, sqlite3.SQLITE_DBCONFIG_ENABLE_VIEW):
                db.setconfig(flag, False)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 65536)
        db.execute("BEGIN")
        valid(db.execute("PRAGMA application_id").fetchone()[0] == v1.APPLICATION_ID)
        valid(db.execute("PRAGMA user_version").fetchone()[0] == 1)
        # Exact Build A DDL in this lab. Do not interpret arbitrary later schemas.
        with closing(sqlite3.connect(":memory:")) as ref:
            v1.create(ref)
            tables = "SELECT name,sql FROM sqlite_schema WHERE type='table' ORDER BY name"
            valid(db.execute(tables).fetchall() == ref.execute(tables).fetchall())
        valid(not db.execute("SELECT 1 FROM sqlite_schema WHERE type IN ('view','trigger')").fetchone())
        yield db
        db.rollback()

def read_game(db, row, aliases):
    aid, gid, end, route, win = row
    integer(aid, 1)
    valid(v1.intact(db, aid))
    valid(type(gid) is str and len(key(gid)) == 16 and end in ENDINGS)
    if win is not None:
        integer(win)
    if end == "VICTORY":
        route = aliases.get(key(route), route)
    else:
        valid(route is None and win is None)
    players, ids = [], set()
    for leader, pid, team, alive in db.execute(
            "SELECT szLeaderKey,iParticipantID,iTeamLeaderParticipantID,bAlive "
            "FROM Participant WHERE iArchiveID=? ORDER BY iParticipantID LIMIT 4097", (aid,)):
        valid(len(players) < 4096)
        ids.add(integer(pid))
        valid(alive is None or integer(alive) <= 1)
        if team is not None:
            integer(team)
        players.append((key(leader), pid, team, alive))
    valid(players and (win is None or win in ids))
    valid(all(t is None or t in ids for _, _, t, _ in players))
    enabled = set()
    for idx, (vid, raw) in enumerate(db.execute(
            "SELECT iVictoryID,szVictoryKey FROM GameVictory "
            "WHERE iArchiveID=? ORDER BY iVictoryID LIMIT 129", (aid,))):
        valid(idx < 128)
        integer(vid)
        enabled.add(aliases.get(key(raw), raw))
    return aid, end, route, win, players, sorted(enabled)

def status_query(seed):
    return seed.execute((HOME/"inspect.sql").read_text()).fetchall()

def stage(db, *, mod=MOD, rules=RULES, scope="SEASON", series="EQUUS", season="S1",
          horizon=-1, current=None, catalog=CATALOG, now=NOW, required=REQUIRED,
          aliases=None, observer=None, policy=1):
    """Consume a snapshot. Newest N is cut before validation. Failed slots stay empty."""
    valid(db.in_transaction and db.execute("PRAGMA query_only").fetchone()[0])
    valid(scope in ("ALL","SERIES","SEASON") and type(horizon) is int and -1 <= horizon <= 1000)
    valid(type(mod) is int and 0 <= mod <= LIMIT and key(rules) and integer(policy,1))
    valid(not aliases or policy > 1)
    valid(len(catalog) <= 128 and now <= catalog and required <= catalog)
    valid("VICTORY_LOOP_MASTERY" not in required)
    aliases = aliases or {}
    for old, new in aliases.items():
        valid(key(old) not in catalog and key(new) in catalog)
    if current is not None:
        valid(len(key(current)) == 16)
    where = "iModID=? AND szRulesetKey=? COLLATE BINARY AND szGameID IS NOT ?"
    bind = [mod, rules, current]
    if scope == "ALL":
        series = None
    else:
        where += " AND szSeries IS ? COLLATE BINARY"
        bind.append(series)
    if scope != "SEASON":
        season = None
    else:
        where += " AND szSeason IS ? COLLATE BINARY"
        bind.append(season)
    for label in (series,season):
        valid(label is None or (isinstance(label,str) and 0 < len(label.encode()) <= 127 and "\0" not in label))
    # This SQL and the joins in aggregate.sql are for scratch only.
    query = ("SELECT iArchiveID,szGameID,szEndKey,szVictoryKey,iWinnerParticipantID FROM Game WHERE "
             + where + " ORDER BY iArchiveID DESC LIMIT ?")
    totals, leaders, seen, rejected = {}, {}, 0, 0
    sql = (HOME/"aggregate.sql").read_text()
    with closing(sqlite3.connect(":memory:")) as tmp:
        tmp.executescript("""
          CREATE TABLE SGame(id INTEGER PRIMARY KEY, ending TEXT, victory TEXT, winner INTEGER);
          CREATE TABLE SPlayer(id INTEGER,leader TEXT,pid INTEGER,team INTEGER,alive INTEGER,
                               PRIMARY KEY(id,pid)) WITHOUT ROWID;
          CREATE TABLE SEnabled(id INTEGER,route TEXT,PRIMARY KEY(id,route)) WITHOUT ROWID;
        """)
        for row in db.execute(query, bind+[horizon]):
            seen += 1
            try:
                game = read_game(db, row, aliases)
            except ValueError:
                rejected += 1
                continue
            aid, end, route, win, players, enabled = game
            if observer:
                observer(game)
            tmp.execute("INSERT INTO SGame VALUES(?,?,?,?)", (aid,end,route,win))
            tmp.executemany("INSERT INTO SPlayer VALUES(?,?,?,?,?)", ((aid,*p) for p in players))
            tmp.executemany("INSERT INTO SEnabled VALUES(?,?)", ((aid,k) for k in enabled))
            for name in {p[0] for p in players}:
                leaders[name] = leaders.get(name,0)+1
                valid(len(leaders) <= 512)
            for name,k,*fields in tmp.execute(sql):
                old = totals.get((name,k), (0,0,0,0))
                totals[name,k] = tuple(a+b for a,b in zip(old,fields))
                valid(len(totals) <= 8192)
            for table in ("SPlayer","SEnabled","SGame"):
                tmp.execute("DELETE FROM "+table)
    # All source work has succeeded. Build the seed off to the side.
    out = sqlite3.connect(":memory:")
    try:
        out.execute("PRAGMA page_size=1024")
        out.execute("PRAGMA foreign_keys=ON")
        out.executescript((HOME/"schema.sql").read_text())
        with out:
            out.executemany("INSERT INTO MasteryCatalog VALUES(?,?,?)",
                 ((key(k),int(k in now),int(k in required)) for k in sorted(catalog)))
            out.executemany("INSERT INTO MasteryLeader VALUES(?,?)",sorted(leaders.items()))
            out.executemany("INSERT INTO MasteryRoute VALUES(?,?,?,?,?,?)",
                 ((name,k,*counts) for (name,k),counts in sorted(totals.items())))
            out.execute("INSERT INTO MasterySeed VALUES(1,?,?,?,?,?,?,?,?,?)",
                 (policy,mod,rules,scope,series,season,horizon,seen,rejected))
        valid(not out.execute("PRAGMA foreign_key_check").fetchall())
        valid(out.execute("PRAGMA integrity_check").fetchone()==("ok",))
        valid(len(out.serialize()) <= 16*1024*1024)
        out.execute("PRAGMA query_only=ON")
        return out
    except BaseException:
        out.close()
        raise

def write_new(path,data):
    with Path(path).open("xb") as f:
        f.write(data)
