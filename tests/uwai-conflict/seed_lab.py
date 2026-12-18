"""Frozen Loop seed experiment. Python 3.11+, SQLite 3.37+ with serialize support.

This extends scope_lab.py by importing its sealed synthetic archive, policies
and integer utility oracle. Never open a Civ4 save or a user archive here.
The model uses a separate scratch image with *proposed* extra tables.
"""
import hashlib
import json
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

import scope_lab as scope

if (sys.version_info < (3, 11) or sqlite3.sqlite_version_info < (3, 37) or
        not hasattr(sqlite3.Connection, "serialize") or
        not hasattr(sqlite3.Connection, "deserialize")):
    raise RuntimeError("use Python 3.11+ with SQLite 3.37+ and serialize/deserialize")

ROOT = Path(__file__).resolve().parents[2]
DLL = ROOT / "CvGameCoreDLL"
PAGE = 1024
CAP = 16 * 1024 * 1024
BUDGET = 12 * 1024 * 1024  # experiment only, reserve room for ongoing records
MODES = ("start", "all", "either", "both", "hybrid", "compact")
A = ("LEADER_AQASHA", "LEADERPERSONALITY_AQASHA")
N = ("LEADER_NERATH", "LEADERPERSONALITY_NERATH")
R = ("LEADER_RUSA", "LEADERPERSONALITY_RUSA")
DEFAULT_CONTEXT = scope.Context("f000000000000001", rules_key="types1-variant-rc1")
# Fixture from CONFLICT_FIRE_AND_ICE. Authored separately from any receipt.
LORE = {(A[0], N[0]): 8, (N[0], A[0]): 8}
V1_HASH = "596e849e61ad3957aa995fd0d3b9f7628dcb5084de41a1a10c9c85600d8310f9"


def founding_schema():
    text = (DLL / "CvGameDatabaseSchema.h").read_text(encoding="utf8")
    text = re.sub(r"#ifdef SQL_EXAMPLE_COMMANDS.*?#endif // SQL_EXAMPLE_COMMANDS",
                  "", text, flags=re.S)
    steps = ["".join(re.findall(r'"([^"]*)"', pieces))
             for pieces in re.findall(r'\{\s*1\s*,((?:\s*"[^"]*")+)\s*\}', text)]
    sql = "\n".join(steps)
    if len(steps) != 3 or hashlib.sha256(sql.encode("ascii")).hexdigest() != V1_HASH:
        raise RuntimeError("unexpected version-1 schema")
    return sql


def native_queries():
    header = (DLL / "BuildSQLite/ArchiveSeed.h").read_text(encoding="ascii")
    return {name: "".join(re.findall(r'"([^"]*)"', pieces))
            for name, pieces in re.findall(r'const char (\w+)\[\] =((?:\s*"[^"]*")+);', header)}


with closing(scope.database()) as reference:
    ARCHIVE_SIGNATURE = scope.signature(reference)

BASE_SQL = founding_schema()
SQL = native_queries()
# No seed steps are installed in the game's schema. This lab intentionally
# uses an incompatible user_version so its images cannot pass as v1 saves.
LAB_SQL = BASE_SQL + "\n" + SQL["pairDDL"] + """
CREATE TABLE SeedScore(agent TEXT NOT NULL,target TEXT NOT NULL,
 game_id TEXT NOT NULL,score INTEGER NOT NULL CHECK(score BETWEEN -50 AND 50),
 PRIMARY KEY(agent,target,game_id)) STRICT, WITHOUT ROWID;
CREATE TABLE SeedRoster(leader TEXT NOT NULL,personality TEXT NOT NULL,
 founder INTEGER NOT NULL CHECK(founder IN (0,1)),PRIMARY KEY(leader,personality))
 STRICT, WITHOUT ROWID;
CREATE TABLE SeedMeta(id INTEGER PRIMARY KEY CHECK(id=1),context TEXT NOT NULL,
 policy TEXT NOT NULL,requested TEXT NOT NULL,actual TEXT NOT NULL,
 status TEXT NOT NULL,lore_revision INTEGER NOT NULL CHECK(lore_revision=1)) STRICT;
CREATE TABLE IdentityAtJoin(pid INTEGER PRIMARY KEY REFERENCES Participant(iParticipantID),
 personality TEXT NOT NULL) STRICT;
PRAGMA user_version=902;
"""
RAW = ("SELECT s.agent_type,s.target_type,s.game_id,s.score" + SQL["scopeSQL"] +
       " ORDER BY s.agent_type,s.target_type,s.game_id")
AGG = SQL["pairSQL"] + SQL["scopeSQL"] + SQL["groupBySQL"]
DETAIL = "SELECT SUM(score),COUNT(*) FROM SeedScore WHERE agent=? AND target=?"
ACTIVE = """SELECT p.iParticipantID,p.szLeaderKey,j.personality
 FROM Participant p JOIN IdentityAtJoin j ON j.pid=p.iParticipantID
 WHERE p.iPlayerID=? ORDER BY p.iParticipantID DESC LIMIT 1"""


def identity(person):
    leader, personality = person
    if not (re.fullmatch(r"LEADER_[A-Z0-9_]+", leader) and
            re.fullmatch(r"LEADERPERSONALITY_[A-Z0-9_]+", personality) and
            max(len(leader), len(personality)) <= 127):
        raise ValueError("use explicit XML leader and variant keys")
    return leader, personality


def parameters(ctx, policy):
    mode = scope.validate_scope(ctx, policy)
    if ctx.domain_id == "legacy" or not re.fullmatch("[0-9a-f]{16}", ctx.game_id):
        raise ValueError("unscoped or invalid game identity")
    local = {"series": 1, "season": 2, "shared": 0}[mode.split("+")[0]]
    return dict(current=ctx.game_id, domain=ctx.domain_id, rules=ctx.rules_key,
                localScope=local, series=ctx.series_id, season=ctx.season_id,
                pool=policy.read_pool)


def record(db, ctx, scores):
    """Record one synthetic first ending. Never forward any imported rows."""
    with scope.writer(db):
        return scope.append_or_compare(db, ctx, "fixture", list(scores), [])


def example_archive():
    db = scope.database()
    record(db, DEFAULT_CONTEXT._replace(game_id="0000000000000001"),
           [(A[1], N[1], 40), (N[1], R[1], -40)])
    return db


def roster_sql(archive, starters, summonable):
    # TEMP only. Neither table nor writes survive the read transaction.
    archive.execute("CREATE TEMP TABLE SeedKeys(p TEXT PRIMARY KEY,founder INTEGER) WITHOUT ROWID")
    initial = {p for _, p in starters}
    keys = initial | {p for _, p in summonable}
    archive.executemany("INSERT INTO temp.SeedKeys VALUES(?,?)",
                        ((p, int(p in initial)) for p in sorted(keys)))


def strategy_sql(mode, force_compact=False):
    # The first four policies retain eligible per-game scores. Hybrid partitions
    # disjoint pairs by founder involvement. The compact option never needs keys.
    def member(side, founder):
        return ("s." + side + "_type IN (SELECT p FROM temp.SeedKeys" +
                (" WHERE founder=1)" if founder else ")"))

    def restrict(query, clause):
        return query.replace(SQL["scopeSQL"], SQL["scopeSQL"] + " AND (" + clause + ")")

    starter = member("agent", True) + " OR " + member("target", True)
    if mode in ("all", "hybrid", "compact"):
        if force_compact or mode == "compact":
            return None, AGG
        if mode == "hybrid":
            return restrict(RAW, starter), restrict(AGG, "NOT (" + starter + ")")
        return RAW, None
    if mode == "start":
        clause = starter
    elif mode in ("either", "both"):
        op = " OR " if mode == "either" else " AND "
        clause = member("agent", False) + op + member("target", False)
    else:
        raise ValueError("unknown mode")
    # Under pressure change storage only. Never widen an eligibility filter.
    if force_compact:
        return None, restrict(AGG, clause)
    return restrict(RAW, clause), None


class Utility(NamedTuple):
    remembered: int
    multiversal: int

    @property
    def total(self):
        return sum(self)


def add_participant(db, slot, person, turn):
    leader, personality = identity(person)
    pid = db.execute("SELECT COALESCE(MAX(iParticipantID),-1)+1 FROM Participant").fetchone()[0]
    db.execute("INSERT INTO Participant VALUES(?,?,?,?,0,NULL,0,?)",
               (pid, slot, leader, "CIVILIZATION_LAB_" + str(pid), turn))
    db.execute("INSERT INTO IdentityAtJoin VALUES(?,?)", (pid, personality))
    return pid


class Loop:
    """No archive handle or loader callback. Slots represent successful joins."""
    def __init__(self, db):
        self.db = db
        ctx, policy, self.requested, self.mode, self.status = db.execute(
            "SELECT context,policy,requested,actual,status FROM SeedMeta WHERE id=1").fetchone()
        self.ctx = scope.Context(*json.loads(ctx))
        self.policy = scope.Policy(*json.loads(policy))
        parameters(self.ctx, self.policy)

    def join(self, slot, person, turn):
        # In the fixture, reusing a slot retires its previous participant.
        with scope.writer(self.db):
            return add_participant(self.db, slot, person, turn)

    def active(self, slot):
        return self.db.execute(ACTIVE, (slot,)).fetchone()

    def evidence(self, a, b):
        """Diagnostic, even for dormant keys. Gameplay calls evaluate()."""
        if self.mode in ("compact", "hybrid"):
            row = self.db.execute(SQL["readPairSQL"], (a, b)).fetchone()
            if row or self.mode == "compact":
                return row or (0, 0)
        total, n = self.db.execute(DETAIL, (a, b)).fetchone()
        return total or 0, n

    def evaluate(self, agent_slot, target_slot, war=True):
        # Singleton teams. Inactive endpoint => no evaluation, distinct from 0.
        a, b = self.active(agent_slot), self.active(target_slot)
        if not a or not b or a[0] == b[0]:
            return None
        if not war:
            return Utility(0, 0)
        total, n = self.evidence(a[2], b[2])
        return Utility(scope.weighted(total, n, self.policy.weight) if n else 0,
                       LORE.get((a[1], b[1]), 0))

    def image(self):
        if self.db.in_transaction:
            raise ValueError("cannot serialize an uncommitted seed")
        return self.db.serialize()

    @classmethod
    def restore(cls, data):
        # Only accepts trusted lab images. No emulation of Civ4 save framing.
        if not data or len(data) > CAP or len(data) % PAGE or data[16:18] != b"\x04\x00":
            raise ValueError("invalid lab image extent")
        db = sqlite3.connect(":memory:", isolation_level=None)
        try:
            db.deserialize(data)
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA max_page_count=16384")
            if (db.execute("PRAGMA user_version").fetchone() != (902,) or
                    db.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or
                    db.execute("PRAGMA foreign_key_check").fetchone()):
                raise ValueError("invalid lab image")
            return cls(db)
        except Exception:
            db.close()
            raise


class TooLarge(Exception):
    pass


def stage(db, archive, starters, summonable, ctx, policy, requested, mode, status, limit):
    db.executescript("PRAGMA page_size=1024; PRAGMA foreign_keys=ON;" + LAB_SQL)
    # Match Round 1 rule 3. Fresh :memory: and deserialized databases stamp
    # different header bytes on the next write. Normalize before registration.
    db.deserialize(db.serialize())
    if limit is not None:
        count = db.execute("PRAGMA max_page_count=" + str(limit // PAGE)).fetchone()[0]
        if count * PAGE > limit:
            raise TooLarge("metadata exceeds budget")
    with scope.writer(db):
        db.execute("INSERT INTO Game VALUES(1,?,'AdvCiv.types.1',0)", (ctx.game_id,))
        db.execute("INSERT INTO SeedMeta VALUES(1,?,?,?,?,?,1)",
                   (scope.encode(ctx), scope.encode(policy), requested, mode, status))
        for slot, person in enumerate(starters):
            add_participant(db, slot, person, 0)
        db.executemany("INSERT INTO SeedRoster VALUES(?,?,?)",
                       ((*person, int(person in starters))
                        for person in sorted(set(starters) | set(summonable))))
        if mode != "neutral":
            args = parameters(ctx, policy)
            queries = strategy_sql(requested, force_compact=(mode == "compact"))
            for table, sql in zip(("SeedScore", "SeedPair"), queries):
                if sql:
                    with closing(archive.execute(sql, args)) as rows:
                        db.executemany("INSERT INTO " + table + " VALUES(?,?,?,?)", rows)
    if limit is not None:
        if db.execute("PRAGMA page_count").fetchone()[0] * PAGE > limit:
            raise TooLarge("staged image exceeds budget")
        db.execute("PRAGMA max_page_count=16384")


def open_loop(archive, starters=(A,), summonable=(N, R), mode="compact",
              ctx=DEFAULT_CONTEXT, policy=scope.Policy(), ceiling=BUDGET):
    """One read snapshot. A failed stage is discarded, never partly published.

    ceiling=None is *only* for measuring oversize images in this laboratory.
    A neutral image retains the base participants, with zero imported scores.
    """
    starters = tuple(map(identity, starters))
    summonable = tuple(map(identity, summonable))
    if (not starters or mode not in MODES or
            (ceiling is not None and not PAGE <= ceiling <= CAP)):
        raise ValueError("invalid seed configuration")
    parameters(ctx, policy)

    def attempt(actual, status, limit):
        scratch = sqlite3.connect(":memory:", isolation_level=None)
        try:
            stage(scratch, archive, starters, summonable, ctx, policy,
                  mode, actual, status, limit)
            return Loop(scratch)
        except Exception:
            scratch.close()
            raise

    if archive is None:
        return attempt("neutral", "unavailable", CAP)
    status = "over-budget"
    try:
        if archive.in_transaction:
            raise ValueError("use a dedicated, idle archive connection")
        archive.execute("BEGIN")
        try:
            if scope.signature(archive) != ARCHIVE_SIGNATURE:
                raise sqlite3.DatabaseError("incompatible scope fixture")
            roster_sql(archive, starters, summonable)
            for candidate in dict.fromkeys((mode, "compact")):
                try:
                    return attempt(candidate, "ok" if mode == candidate else "fallback", ceiling)
                except TooLarge:
                    pass
                except sqlite3.Error as e:
                    if getattr(e, "sqlite_errorcode", None) != sqlite3.SQLITE_FULL:
                        raise
        finally:
            archive.execute("ROLLBACK")  # also removes temp.SeedKeys
    except sqlite3.Error:
        status = "archive-error"
    return attempt("neutral", status, CAP)


def demo():
    print(f"SQLite {sqlite3.sqlite_version} | A starts, N joins t30, R joins t65")
    print("Mode       A->N RC/MC   N->R RC/MC   N->R restored   next Loop")
    for mode in MODES:
        with closing(example_archive()) as archive:
            game = open_loop(archive, mode=mode)
            with closing(game.db):
                game.join(1, N, 30)
                before_rusa = game.image()
                record(archive, DEFAULT_CONTEXT._replace(game_id="0000000000000002"),
                       [(N[1], R[1], 40)])
                game.join(2, R, 65)
                an, nr = game.evaluate(0, 1), game.evaluate(1, 2)
                nxt = open_loop(archive, mode=mode,
                                ctx=DEFAULT_CONTEXT._replace(game_id="f000000000000002"))
                with closing(nxt.db):
                    nxt.join(1, N, 30)
                    nxt.join(2, R, 65)
                    after = nxt.evaluate(1, 2)
        replay = Loop.restore(before_rusa)
        with closing(replay.db):
            replay.join(2, R, 65)
            print(f"{mode:9} {an[0]:+4}/{an[1]:+2}      {nr[0]:+4}/{nr[1]:+2}"
                  f"          {replay.evaluate(1, 2).total:+4}         {after.total:+4}")


if __name__ == "__main__":
    demo()
