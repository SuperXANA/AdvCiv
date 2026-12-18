"""Offline RememberedConflict eligibility lab. Python 3.8+ standard library only.

    python3 tests/uwai-conflict/scope_lab.py        # demo and regression suite
    python3 tests/uwai-conflict/scope_lab.py --sql  # print DDL and SELECTs
    python3 tests/uwai-conflict/scope_lab.py --smoke-sql  # SQL-only test for :memory:

Reference: AdvCiv 88aa131b4c817e7c5e98d4a7ae799a80f53f58b8, RememberedConflictStore.cpp
and RememberedConflictGame.cpp. No files, compiler, game, network or live DB needed.
SQL targets SQLite 3.7.5. The banner identifies the actual linked engine.

Only the set of eligible games changes. One optional write pool per game, one
optional read pool per query. Universal sharing is a common pool chosen by
all participating games. A NULL write pool means local only. Domain separates
play collections / experiments. Rules identify comparable measurements, while
build is provenance. Season is optional. Short readable fixture IDs stand in
for opaque durable IDs. Bind values, never interpolate names from a save.

Integration sketch: freeze Context, Policy and the weighted map at SP start.
Restore the saved map even without archive access. Check the official timeline,
local enrollment and compatible rules BEFORE normal finish or closed-save retry.
Use one transaction to compare or append the entire receipt. A new reader must
use a separately versioned file. This is a model, not a Civ4 save decoder,
identity authority, activation script, or production migration utility.
"""
import hashlib
import json
import sqlite3
import sys
import unittest
from contextlib import contextmanager
from typing import NamedTuple, Optional

PAIR = ("LEADER_AQASHA", "LEADER_NERATH")
REVERSE = PAIR[::-1]
MAX64 = (1 << 63) - 1


class Context(NamedTuple):
    game_id: str
    origin_id: str = "home"
    timeline_id: str = "main"
    domain_id: str = "play"
    series_id: str = "A"
    season_id: Optional[str] = "A1"
    rules_key: str = "rc-1"
    build_tag: str = "build-1"
    pool_id: Optional[str] = None  # write consent, independent of read policy


class Policy(NamedTuple):
    mode: str = "local"  # season if present, otherwise series
    read_pool: Optional[str] = None
    weight: int = 20


def legacy(game_id):
    return Context(game_id, "unknown", "unknown", "legacy", "unscoped",
                   None, "unknown", "unknown", None)


# v1 fixture mirrors the three prototype tables, including the nullable war utility.
DETAILS = """
CREATE TABLE rc_scores(
  game_id TEXT NOT NULL, agent_type TEXT NOT NULL, target_type TEXT NOT NULL,
  score INTEGER NOT NULL CHECK(typeof(score)='integer' AND score BETWEEN -50 AND 50),
  PRIMARY KEY(game_id,agent_type,target_type){fk});
CREATE TABLE rc_wars(
  game_id TEXT NOT NULL, event_index INTEGER NOT NULL,
  agent_type TEXT NOT NULL, target_type TEXT NOT NULL,
  declaration_turn INTEGER NOT NULL, evaluation_turn INTEGER, war_plan INTEGER,
  utility INTEGER, primary_war INTEGER NOT NULL, sponsored INTEGER NOT NULL,
  random_event INTEGER NOT NULL, PRIMARY KEY(game_id,event_index){fk});
"""
V1 = ("CREATE TABLE rc_games(game_id TEXT NOT NULL PRIMARY KEY);\n"
      + DETAILS.format(fk="") + "PRAGMA user_version=1;")

# In this v2 alternative the expanded rc_games row is also the completion seal.
# Insert children first. Deferred FKs reject a COMMIT without its parent.
# Once sealed, even a new pair/event cannot be appended. On every connection
# enable/verify recursive triggers (including REPLACE deletes) and foreign keys.
PRAGMAS = "PRAGMA foreign_keys=ON;\nPRAGMA recursive_triggers=ON;\n"
V2 = """
CREATE TABLE rc_games(
  game_id TEXT NOT NULL PRIMARY KEY CHECK(length(game_id)>0),
  origin_id TEXT NOT NULL CHECK(length(origin_id)>0),
  timeline_id TEXT NOT NULL CHECK(length(timeline_id)>0),
  domain_id TEXT NOT NULL CHECK(length(domain_id)>0),
  series_id TEXT NOT NULL CHECK(length(series_id)>0),
  season_id TEXT CHECK(season_id IS NULL OR length(season_id)>0),
  rules_key TEXT NOT NULL CHECK(length(rules_key)>0),
  build_tag TEXT NOT NULL CHECK(length(build_tag)>0),
  pool_id TEXT CHECK(pool_id IS NULL OR length(pool_id)>0),
  opening_digest TEXT NOT NULL CHECK(length(opening_digest)>0));
CREATE INDEX rc_local ON rc_games(domain_id,rules_key,series_id,season_id,game_id);
CREATE INDEX rc_pool ON rc_games(domain_id,rules_key,pool_id,game_id);
""" + DETAILS.format(fk=""",
  FOREIGN KEY(game_id) REFERENCES rc_games(game_id) DEFERRABLE INITIALLY DEFERRED""")
for table in ("rc_games", "rc_scores", "rc_wars"):
    V2 += """
CREATE TRIGGER {0}_sealed BEFORE INSERT ON {0}
WHEN EXISTS (SELECT 1 FROM rc_games WHERE game_id=NEW.game_id)
BEGIN SELECT RAISE(ABORT,'sealed receipt'); END;
CREATE TRIGGER {0}_fixed BEFORE UPDATE ON {0}
BEGIN SELECT RAISE(ABORT,'immutable receipt'); END;
CREATE TRIGGER {0}_kept BEFORE DELETE ON {0}
BEGIN SELECT RAISE(ABORT,'immutable receipt'); END;
""".format(table)
V2 += "PRAGMA user_version=2;"

# Diagnostic v1 control only. Never use it as a fallback for a failed scoped read.
CONTROL = """SELECT agent_type,target_type,SUM(score),COUNT(*) FROM rc_scores
WHERE game_id <> :current GROUP BY agent_type,target_type"""
SERIES = "g.series_id = :series"
SEASON = "(g.series_id = :series AND g.season_id = :season)"
SHARED = "g.pool_id = :pool"
PREDICATES = {"series": SERIES, "season": SEASON, "shared": SHARED,
              "season+shared": SEASON + " OR " + SHARED,
              "series+shared": SERIES + " OR " + SHARED}
QUERY = """SELECT s.agent_type,s.target_type,SUM(s.score),COUNT(*)
FROM rc_games AS g JOIN rc_scores AS s ON s.game_id = g.game_id
WHERE g.game_id <> :current AND g.domain_id = :domain AND g.rules_key = :rules
  AND ({predicate})
GROUP BY s.agent_type,s.target_type"""
# Equivalent alternative. UNION applies to game IDs, never to score values.
UNION_QUERY = """SELECT s.agent_type,s.target_type,SUM(s.score),COUNT(*)
FROM rc_scores AS s JOIN (
  SELECT game_id FROM rc_games AS g WHERE g.domain_id=:domain AND g.rules_key=:rules
    AND {local}
  UNION
  SELECT game_id FROM rc_games AS g WHERE g.domain_id=:domain AND g.rules_key=:rules
    AND g.pool_id=:pool
) AS eligible ON eligible.game_id=s.game_id
WHERE s.game_id<>:current GROUP BY s.agent_type,s.target_type"""


def database(version=2):
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.executescript(PRAGMAS)
    for setting in ("foreign_keys", "recursive_triggers"):
        if db.execute("PRAGMA " + setting).fetchone() != (1,):
            raise RuntimeError("missing SQLite support for " + setting)
    db.executescript("BEGIN IMMEDIATE;\n" + {1: V1, 2: V2}[version] + "\nCOMMIT;")
    return db


@contextmanager
def writer(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except Exception:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def rounded(n, d):
    q, r = divmod(abs(n), d)
    magnitude = q + (r >= d - r)
    return -magnitude if n < 0 else magnitude


def game_score(utilities):
    # Inputs are already attributed base utilities, never the two custom bonuses.
    if not utilities:
        return 0
    return max(-50, min(50, rounded(sum(utilities), len(utilities))))


def weighted(total, n, weight):
    w = max(0, min(100, weight))
    if (type(total) is not int or n <= 0 or n > MAX64 // 100 or
            abs(total) > n * 50 or (w and abs(total) > MAX64 // w)):
        raise ValueError("invalid or overflowing aggregate")
    return max(-10, min(10, rounded(w * total, 100 * n)))


def validate_scope(ctx, policy):
    def key(value):
        return isinstance(value, str) and value and "\0" not in value

    local = "season" if ctx.season_id is not None else "series"
    mode = {"local": local, "hybrid": local + "+shared"}.get(policy.mode, policy.mode)
    required = (ctx.game_id, ctx.timeline_id, ctx.origin_id, ctx.domain_id,
                ctx.series_id, ctx.rules_key, ctx.build_tag)
    optional = (ctx.season_id, ctx.pool_id, policy.read_pool)
    if (mode not in PREDICATES or ("season" in mode and not ctx.season_id) or
            ("shared" in mode) != (policy.read_pool is not None) or
            not all(map(key, required)) or type(policy.weight) is not int or
            any(v is not None and not key(v) for v in optional)):
        raise ValueError("invalid scope")
    return mode


def aggregates(db, ctx, policy, use_union=False):
    mode = validate_scope(ctx, policy)
    if use_union:
        if not mode.endswith("+shared"):
            raise ValueError("UNION alternative requires hybrid mode")
        sql = UNION_QUERY.format(local=PREDICATES[mode.split("+")[0]])
    else:
        sql = QUERY.format(predicate=PREDICATES[mode])
    args = dict(current=ctx.game_id, domain=ctx.domain_id, rules=ctx.rules_key,
                series=ctx.series_id, season=ctx.season_id, pool=policy.read_pool)
    return {(a, b): (total, n) for a, b, total, n in db.execute(sql, args)}


def snapshot(db, ctx, policy):
    # Do not retain a partial map on failure. A failed opening stays neutral.
    try:
        values = {}
        for pair, (total, n) in aggregates(db, ctx, policy).items():
            value = weighted(total, n, policy.weight)
            if value:
                values[pair] = value
        return values
    except (sqlite3.Error, ValueError):
        return {}


def observation(utilities=(), peaceful=False, pair=PAIR):
    """One contact fixture. None is a war with no attributable AI judgment.
    No utilities and no peace means no contact. One war affects both directions,
    but only an attributable direction gets a score. War rows omit game_id.
    """
    if peaceful and utilities:
        raise ValueError("peace and war are mutually exclusive")
    if peaceful:
        return sorted({(*pair, 0), (*pair[::-1], 0)}), []
    known = [u for u in utilities if u is not None]
    scores = [(*pair, game_score(known))] if known else []
    wars = [(i, *pair, 10+i, 7+i if u is not None else None, 4, u, 1, 0, 0)
            for i, u in enumerate(utilities)]
    return scores, wars


def details(db, game_id):
    scores = db.execute("SELECT agent_type,target_type,score FROM rc_scores "
                        "WHERE game_id=? ORDER BY agent_type,target_type", (game_id,))
    wars = db.execute("SELECT * FROM rc_wars WHERE game_id=? ORDER BY event_index", (game_id,))
    return scores.fetchall(), [row[1:] for row in wars]


def insert_details(db, game_id, scores, wars):
    db.executemany("INSERT INTO rc_scores VALUES(?,?,?,?)", [(game_id, *s) for s in scores])
    db.executemany("INSERT INTO rc_wars VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   [(game_id, *w) for w in wars])


def append_or_compare(db, ctx, digest, scores, wars):
    # Caller owns BEGIN IMMEDIATE. Always compare the complete ordered payload.
    meta = (*ctx, digest)
    prior = db.execute("SELECT * FROM rc_games WHERE game_id=?", (ctx.game_id,)).fetchone()
    if prior:
        same = prior == meta and details(db, ctx.game_id) == (sorted(scores), sorted(wars))
        return "duplicate" if same else "conflict"
    insert_details(db, ctx.game_id, scores, wars)
    db.execute("INSERT INTO rc_games VALUES(?,?,?,?,?,?,?,?,?,?)", meta)
    return "recorded"


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def terminal(save, obs, published=False):
    state = json.loads(save)
    state.update(pending=obs, published=published)
    return encode(state)


def unpack(save):
    return {(a, b): value for a, b, value in json.loads(save)["opening"]["history"]}


def unscoped_load(flag, history, single_player=True):
    # Only the pre-scope cases on the reference branch. Do not retroactively
    # enroll an old save or retry a closed legacy write under the active profile.
    if flag > 29:
        raise ValueError("requires scoped reader")
    return dict(history) if single_player and flag == 29 else {}


class Journal:
    """Simulated SP adapter. Local enrollment is external to the save.
    The in-memory registry models durable enrollment, not a trust mechanism.
    A trusted handoff supplies the original opening independently of the save.
    """
    def __init__(self, db, origin="home"):
        self.db = db
        self.origin = origin
        self.registry = {}

    def start(self, ctx, policy=Policy()):
        validate_scope(ctx, policy)
        if (ctx.origin_id != self.origin or ctx.game_id in self.registry or
                ctx.domain_id == "legacy"):
            raise ValueError("invalid or reused local enrollment")
        try:
            if self.completed(ctx.game_id):
                raise ValueError("game already completed")
            values = snapshot(self.db, ctx, policy)
        except sqlite3.Error:
            values = {}  # a later finish must still compare any existing receipt
        opening = dict(context=ctx, policy=policy,
                       history=[(*pair, v) for pair, v in sorted(values.items())])
        self.registry[ctx.game_id] = encode(opening)
        return encode(dict(opening=opening, timeline=ctx.timeline_id,
                           pending=None, published=False))

    def completed(self, game_id):
        return self.db.execute("SELECT 1 FROM rc_games WHERE game_id=?",
                               (game_id,)).fetchone() is not None

    def transfer_from(self, source, game_id, domain, rules):
        # Simulate a single trusted authority moving an unfinished enrollment.
        # Disconnected machines cannot enforce revocation using SQLite alone.
        trusted = source.registry.get(game_id)
        if (not trusted or game_id in self.registry or source.completed(game_id)
                or self.completed(game_id)):
            raise ValueError("missing, occupied or completed enrollment")
        ctx = Context(*json.loads(trusted)["context"])
        if ctx.domain_id != domain or ctx.rules_key != rules or domain == "legacy":
            raise ValueError("incompatible enrollment")
        source.registry[game_id] = None
        self.registry[game_id] = trusted

    def resume(self, save, running_rules="rc-1", single_player=True):
        if not single_player:
            return {}, "disabled"
        state = json.loads(save)
        opening = encode(state["opening"])
        ctx = Context(*state["opening"]["context"])
        values = unpack(save)  # NEVER call snapshot() on a load.
        if state["published"]:
            return values, "already published"
        if state["timeline"] != ctx.timeline_id:
            return values, "alternate"
        if ctx.rules_key != running_rules or self.registry.get(ctx.game_id) != opening:
            return values, "read only"
        if state["pending"] is None:
            return values, "resumed"
        scores, wars = ([tuple(row) for row in rows] for rows in state["pending"])
        digest = hashlib.sha256(opening.encode("utf-8")).hexdigest()
        try:
            with writer(self.db):
                result = append_or_compare(self.db, ctx, digest, scores, wars)
        except sqlite3.Error:
            return values, "pending"
        return values, result


def facts(db):
    return [db.execute("SELECT game_id FROM rc_games ORDER BY game_id").fetchall(),
            db.execute("SELECT * FROM rc_scores ORDER BY 1,2,3").fetchall(),
            db.execute("SELECT * FROM rc_wars ORDER BY 1,2").fetchall()]


def signature(db):
    rows = db.execute("SELECT type,name,sql FROM sqlite_master "
                      "WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name")
    return db.execute("PRAGMA user_version").fetchone(), [
        (t, name, "".join(ddl.split())) for t, name, ddl in rows]


def copy_v1(source, dest):
    """Rehearsal on two synthetic memory DBs. Never infer scope from names.
    Source is quiescent. Compare to the exact lab DDL, reject orphans, copy
    every receipt (including empty ones) and compare all facts before commit.
    A rerun against identical receipts is a no-op. A collision aborts the batch.
    """
    expected1, expected2 = database(1), database()
    try:
        if signature(source) != signature(expected1) or signature(dest) != signature(expected2):
            raise ValueError("unknown schema")
    finally:
        expected1.close()
        expected2.close()
    ids, scores, wars = facts(source)
    known = {row[0] for row in ids}
    if any(row[0] not in known for rows in (scores, wars) for row in rows):
        raise ValueError("orphaned detail")
    added = 0
    with writer(dest):
        for (game_id,) in ids:
            old = details(source, game_id)
            status = append_or_compare(dest, legacy(game_id), "unknown", *old)
            if status == "conflict" or old != details(dest, game_id):
                raise ValueError("conflicting legacy receipt")
            added += status == "recorded"
    return added


def example_v1():
    db = database(1)
    for name, obs in [("old1", observation([40, None])),
                      ("old2", observation(peaceful=True)), ("old3", observation())]:
        db.execute("INSERT INTO rc_games VALUES(?)", (name,))
        insert_details(db, name, *obs)
    return db


POOL = "common"
SHARE = Policy("shared", POOL)
HYBRID = Policy("hybrid", POOL)
A = Context("next")
B = A._replace(series_id="B", season_id="B1")
A2 = A._replace(season_id="A2")


def put(journal, ctx, obs):
    result = journal.resume(terminal(journal.start(ctx), obs), ctx.rules_key)[1]
    if result != "recorded":
        raise RuntimeError(result)


def pair_fixture(journal):
    put(journal, A._replace(game_id="a", pool_id=POOL), observation([40]))
    put(journal, B._replace(game_id="b", pool_id=POOL), observation([-40]))


def mixed_fixture(journal):
    put(journal, A._replace(game_id="c"), observation([20]))
    put(journal, A2._replace(game_id="d"), observation([-20]))


def metrics(db, ctx, policy=Policy()):
    total, n = aggregates(db, ctx, policy).get(PAIR, (0, 0))
    return total, n, snapshot(db, ctx, policy).get(PAIR, 0)


def demo():
    print("SQLite", sqlite3.sqlite_version, " / synthetic :memory: only")
    print("Aqasha -> Nerath at 20%            sum   N  utility")
    db = database()
    j = Journal(db)
    pair_fixture(j)
    frozen = j.start(A)
    def show(label, ctx, policy=Policy()):
        print("%-33s %4d %3d  %+3d" % ((label,) + metrics(db, ctx, policy)))
    show("A1 alone", A)
    show("B1 alone", B)
    show("Common pool (+40, -40)", A, SHARE)
    mixed_fixture(j)
    show("A1 after local +20", A)
    show("A2 alone", A2)
    show("Series A across both seasons", A, Policy("series"))
    show("Common pool after private games", A, SHARE)
    show("A1 plus common pool", A, HYBRID)
    pending = terminal(frozen, observation([10]))
    other = Journal(database(), "away")
    print("Frozen value on reload / foreign load:", j.resume(frozen)[0][PAIR],
          other.resume(pending)[0][PAIR], other.resume(pending)[1])
    print("Finish, retry, diverge:", j.resume(pending)[1], j.resume(pending)[1],
          j.resume(terminal(frozen, observation([-10])))[1])
    old = example_v1()
    print("Legacy games copied on first / second pass:", copy_v1(old, db), copy_v1(old, db))
    show("Legacy only (+40, 0, absent)", legacy("future"))
    for conn in (old, other.db, db):
        conn.close()
    sys.stdout.flush()


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.db = database()
        self.addCleanup(self.db.close)
        self.j = Journal(self.db)

    def old(self):
        db = example_v1()
        self.addCleanup(db.close)
        return db

    def test_formula_caps_ties_and_weight(self):
        self.assertEqual([game_score(v) for v in ([0, 1], [0, -1], [500], [-500],
                                                 [120, -40], [1, 1, -1])],
                         [1, -1, 50, -50, 40, 0])
        for sign in (-1, 1):
            for total, n, w, expected in [(5, 2, 20, 1), (2, 1, 20, 0), (40, 4, 20, 2),
                                          (50, 1, 100, 10), (7, 1, 120, 7),
                                          (40, 1, -1, 0), (40, 1, 0, 0),
                                          (40*2147483647, 2147483647, 20, 8)]:
                self.assertEqual(weighted(total*sign, n, w), expected*sign)
        for total, n in [(0, 0), (51, 1), (0, MAX64//100+1), (MAX64//100+1, MAX64//100)]:
            with self.assertRaises(ValueError):
                weighted(total, n, 100)

    def test_global_control_and_isolated(self):
        pair_fixture(self.j)
        self.assertEqual(self.db.execute(CONTROL, {"current": "next"}).fetchall(),
                         [(*PAIR, 0, 2)])
        self.assertEqual(metrics(self.db, A), (40, 1, 8))
        self.assertEqual(metrics(self.db, B), (-40, 1, -8))
        self.assertEqual(metrics(self.db, A, SHARE), (0, 2, 0))
        self.assertEqual(snapshot(self.db, A, SHARE), {})

    def test_series_season_overlap_and_private(self):
        pair_fixture(self.j)
        mixed_fixture(self.j)
        self.assertEqual(metrics(self.db, A), (60, 2, 6))
        self.assertEqual(metrics(self.db, A2), (-20, 1, -4))
        self.assertEqual(metrics(self.db, A, Policy("series")), (40, 3, 3))
        self.assertEqual(metrics(self.db, A, SHARE), (0, 2, 0))
        self.assertEqual(metrics(self.db, A, HYBRID), (20, 3, 1))
        self.assertEqual(metrics(self.db, A._replace(season_id=None), HYBRID), (0, 4, 0))
        for ctx in (A, B, A2, A._replace(season_id=None)):
            self.assertEqual(aggregates(self.db, ctx, HYBRID),
                             aggregates(self.db, ctx, HYBRID, use_union=True))

    def test_equal_scores_are_separate_votes(self):
        for g in ("one", "two"):
            put(self.j, A._replace(game_id=g, pool_id=POOL), observation([40]))
        self.assertEqual(metrics(self.db, A, HYBRID), (80, 2, 8))
        self.assertEqual(aggregates(self.db, A, HYBRID, True)[PAIR], (80, 2))

    def test_current_exclusion_for_both_paths(self):
        pair_fixture(self.j)
        ctx = A._replace(game_id="a")
        self.assertEqual(metrics(self.db, ctx), (0, 0, 0))
        self.assertEqual(metrics(self.db, ctx, HYBRID), (-40, 1, -8))
        self.assertEqual(aggregates(self.db, ctx, HYBRID, True)[PAIR], (-40, 1))

    def test_build_compatibility_experiments_and_pool_consent(self):
        for g, overrides, score in [
            ("ok", dict(build_tag="build-2"), 40),
            ("balance", dict(domain_id="lab"), -50),
            ("unrelated", dict(domain_id="another-profile"), -50),
            ("other-rules", dict(rules_key="rc-2"), -50),
            ("other-pool", dict(pool_id="separate", series_id="C", season_id="C1"), -50)]:
            put(self.j, A._replace(game_id=g, pool_id=POOL)._replace(**overrides),
                observation([score]))
        for policy in (Policy(), SHARE, HYBRID):
            self.assertEqual(metrics(self.db, A, policy), (40, 1, 8))
        self.assertEqual(metrics(self.db, A._replace(domain_id="lab")), (-50, 1, -10))
        self.assertEqual(metrics(self.db, A._replace(rules_key="rc-2")), (-50, 1, -10))
        self.assertEqual(metrics(self.db, A, Policy("shared", "separate")), (-50, 1, -10))

    def test_peace_unknown_unmet_and_order(self):
        for g, obs in [("many", observation([120, None, -40])),
                       ("quiet", observation(peaceful=True)), ("unmet", observation()),
                       ("unknown", observation([None])), ("reverse", observation([-30], pair=REVERSE))]:
            put(self.j, A._replace(game_id=g), obs)
        self.assertEqual(aggregates(self.db, A, Policy()), {PAIR: (40, 2), REVERSE: (-30, 2)})
        self.assertEqual(snapshot(self.db, A, Policy()), {PAIR: 4, REVERSE: -3})
        self.assertEqual(details(self.db, "unknown")[1][0][6], None)

    def test_exact_personality_keys(self):
        variant = ("LEADERPERSONALITY_AQASHA", "LEADERPERSONALITY_NERATH")
        put(self.j, Context("original"), observation([40]))
        self.assertNotIn(variant, snapshot(self.db, A, Policy()))
        put(self.j, Context("variant"), observation([-40], pair=variant))
        self.assertEqual(snapshot(self.db, A, Policy()), {PAIR: 8, variant: -8})

    def test_snapshot_survives_changed_archive_and_weight(self):
        pair_fixture(self.j)
        save = self.j.start(A)
        mixed_fixture(self.j)
        self.assertEqual(metrics(self.db, A, Policy(weight=5)), (60, 2, 2))
        self.assertEqual(self.j.resume(save), ({PAIR: 8}, "resumed"))
        self.assertEqual(self.j.resume(save, single_player=False), ({}, "disabled"))
        self.assertEqual(self.j.resume(save, running_rules="rc-2"), ({PAIR: 8}, "read only"))

    def test_replay_divergence_and_relabel(self):
        save = self.j.start(A)
        pending = terminal(save, observation([40]))
        self.assertEqual(self.j.resume(pending)[1], "recorded")
        before = facts(self.db)
        self.assertEqual(self.j.resume(pending)[1], "duplicate")
        self.assertEqual(self.j.resume(terminal(save, observation([-40])))[1], "conflict")
        # Even if the resulting scores are identical, changed war details conflict.
        self.assertEqual(self.j.resume(terminal(save, observation([30, 50])))[1], "conflict")
        state = json.loads(pending)
        state["opening"]["context"] = B
        self.assertEqual(self.j.resume(encode(state))[1], "read only")
        with self.assertRaises(ValueError):
            self.j.start(B)
        self.assertEqual(facts(self.db), before)
        self.assertEqual(metrics(self.db, B._replace(game_id="next-b")), (0, 0, 0))

    def test_fork_cannot_claim_first_completion(self):
        save = self.j.start(A)
        child = json.loads(terminal(save, observation([-50])))
        child["timeline"] = "fork"
        self.assertEqual(self.j.resume(encode(child))[1], "alternate")
        self.assertEqual(facts(self.db), [[], [], []])
        self.assertEqual(self.j.resume(terminal(save, observation([40])))[1], "recorded")

    def test_import_and_pending_retry(self):
        pair_fixture(self.j)
        save = self.j.start(A)
        foreign = Journal(database(), "away")
        self.addCleanup(foreign.db.close)
        put(foreign, A._replace(origin_id="away", game_id="local"), observation([-40]))
        self.assertEqual(metrics(foreign.db, A), (-40, 1, -8))
        obs = observation([15])
        pending = terminal(save, obs)
        before = facts(foreign.db)
        for state in (save, pending):
            self.assertEqual(foreign.resume(state), ({PAIR: 8}, "read only"))
        self.assertEqual(foreign.resume(terminal(save, obs, True))[1], "already published")
        self.assertEqual(facts(foreign.db), before)
        with self.assertRaises(ValueError):
            foreign.transfer_from(self.j, A.game_id, "play", "rc-2")
        foreign.transfer_from(self.j, A.game_id, "play", "rc-1")
        self.assertEqual(self.j.resume(pending)[1], "read only")
        self.assertEqual(foreign.resume(pending), ({PAIR: 8}, "recorded"))
        self.assertEqual(foreign.resume(pending)[1], "duplicate")
        self.assertEqual(metrics(foreign.db, A._replace(game_id="later")), (-25, 2, -3))

    def test_migration_quarantine_repeat_and_facts(self):
        source = self.old()
        before = facts(source)
        self.assertEqual(copy_v1(source, self.db), 3)
        self.assertEqual(copy_v1(source, self.db), 0)
        self.assertEqual(facts(source), before)
        self.assertEqual(facts(self.db), before)
        self.assertEqual(metrics(self.db, legacy("fresh")), (40, 2, 4))
        self.assertEqual(metrics(self.db, A, HYBRID), (0, 0, 0))
        self.assertEqual(source.execute("PRAGMA user_version").fetchone(), (1,))
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone(), (2,))

    def test_legacy_save_keeps_its_own_snapshot(self):
        copy_v1(self.old(), self.db)
        frozen = {PAIR: -8}
        self.assertEqual(unscoped_load(29, frozen), {PAIR: -8})
        self.assertEqual(unscoped_load(28, frozen), {})
        self.assertEqual(unscoped_load(29, frozen, False), {})
        self.assertFalse(self.j.registry)
        self.assertEqual(metrics(self.db, legacy("later")), (40, 2, 4))

    def test_collision_aborts_whole_copy(self):
        source = self.old()
        put(self.j, Context("old2"), observation(peaceful=True))
        original = facts(self.db)
        with self.assertRaises(ValueError):
            copy_v1(source, self.db)
        self.assertEqual(facts(self.db), original)

    def test_orphans_and_wrong_versions_rejected(self):
        source = self.old()
        insert_details(source, "orphan", *observation([20]))
        with self.assertRaises(ValueError):
            copy_v1(source, self.db)
        source.execute("PRAGMA user_version=99")
        with self.assertRaises(ValueError):
            copy_v1(source, self.db)
        self.assertEqual(facts(self.db), [[], [], []])

    def test_seal_blocks_dml_and_hidden_replacement(self):
        put(self.j, Context("a"), observation([40]))
        before = facts(self.db)
        for sql in ["UPDATE rc_games SET series_id='B'", "DELETE FROM rc_games",
                    "UPDATE rc_scores SET score=0", "DELETE FROM rc_wars",
                    "INSERT INTO rc_scores VALUES('a','new','pair',20)",
                    "INSERT INTO rc_wars VALUES('a',2,'x','y',3,NULL,1,NULL,1,0,0)",
                    "INSERT OR REPLACE INTO rc_games SELECT * FROM rc_games",
                    "INSERT OR REPLACE INTO rc_games(rowid,game_id,origin_id,timeline_id,"
                    "domain_id,series_id,season_id,rules_key,build_tag,pool_id,opening_digest) "
                    "SELECT rowid,'new',origin_id,timeline_id,"
                    "domain_id,series_id,season_id,rules_key,build_tag,pool_id,opening_digest "
                    "FROM rc_games"]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(sql)
        self.assertEqual(facts(self.db), before)

    def test_failed_receipt_and_retry(self):
        save = self.j.start(A)
        scores, wars = observation([20])
        broken = (scores, wars + wars)
        self.assertEqual(self.j.resume(terminal(save, broken))[1], "pending")
        self.assertEqual(facts(self.db), [[], [], []])
        with self.assertRaises(sqlite3.IntegrityError):
            with writer(self.db):
                insert_details(self.db, "no-parent", scores, wars)
        self.assertEqual(facts(self.db), [[], [], []])
        self.assertEqual(self.j.resume(terminal(save, (scores, wars)))[1], "recorded")

    def test_missing_scope_or_read_error_is_neutral(self):
        pair_fixture(self.j)
        for ctx, policy in [(A, Policy("hybrid")), (A, Policy("typo")),
                            (A._replace(season_id=None), Policy("season")),
                            (A._replace(domain_id=""), Policy())]:
            self.assertEqual(snapshot(self.db, ctx, policy), {})
            with self.assertRaises(ValueError):
                self.j.start(ctx, policy)
        self.db.close()
        self.assertEqual(snapshot(self.db, A, HYBRID), {})

    def test_unavailable_archive_does_not_refresh_the_save(self):
        pair_fixture(self.j)
        missing = database()
        missing.close()
        self.j.db = missing
        save = self.j.start(A)
        pending = terminal(save, observation([20]))
        self.assertEqual(self.j.resume(pending), ({}, "pending"))
        self.j.db = self.db
        self.assertEqual(self.j.resume(save), ({}, "resumed"))
        self.assertEqual(self.j.resume(pending), ({}, "recorded"))
        self.assertEqual(metrics(self.db, A._replace(game_id="later")), (60, 2, 6))

    def test_standalone_sql_fixture(self):
        db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(db.close)
        db.executescript(smoke_sql())
        self.assertEqual(db.execute("SELECT COUNT(*) FROM checks").fetchone(), (6,))
        self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))


def smoke_sql():
    """Emit a standalone SELECT/DDL smoke test for a prebuilt SQLite shell.
    Use only a fresh :memory: connection. Checks precede a real deferred COMMIT.
    The weighting step lives in the adapter and is covered by the Python suite.
    """
    sql = ["-- Synthetic test for a fresh :memory: database only.",
           PRAGMAS, "PRAGMA foreign_keys;", "PRAGMA recursive_triggers;",
           "BEGIN IMMEDIATE;", V2]
    # Fixed literals only. Production queries always use bound parameters.
    for game, series, season, score, pool, domain, rules in [
            ("a", "A", "A1", 40, "'common'", "play", "rc-1"),
            ("b", "B", "B1", -40, "'common'", "play", "rc-1"),
            ("c", "A", "A1", 20, "NULL", "play", "rc-1"),
            ("d", "A", "A2", -20, "NULL", "play", "rc-1"),
            ("x", "A", "A1", 50, "'common'", "lab", "rc-1"),
            ("y", "A", "A1", 50, "'common'", "play", "rc-2")]:
        sql.append("INSERT INTO rc_scores VALUES('%s','%s','%s',%d);" %
                   (game, *PAIR, score))
        sql.append("INSERT INTO rc_games VALUES('%s','home','main','%s','%s',"
                   "'%s','%s','build-1',%s,'fixture');" % (game, domain, series,
                                                         season, rules, pool))
    sql.append("CREATE TEMP TABLE checks(label TEXT, ok INTEGER NOT NULL CHECK(ok=1));")
    for name, total, count in [("series", 40, 3), ("season", 60, 2), ("shared", 0, 2),
                               ("season+shared", 20, 3), ("series+shared", 0, 4),
                               ("union", 20, 3)]:
        query = (UNION_QUERY.format(local=SEASON) if name == "union"
                 else QUERY.format(predicate=PREDICATES[name]))
        for param, value in [("current", "next"), ("domain", "play"), ("rules", "rc-1"),
                             ("series", "A"), ("season", "A1"), ("pool", "common")]:
            query = query.replace(":" + param, "'" + value + "'")
        query = query.replace("SUM(s.score),COUNT(*)", "SUM(s.score) AS t,COUNT(*) AS n")
        sql.append("INSERT INTO checks SELECT '%s', COUNT(*)=1 AND MIN(t)=%d AND MIN(n)=%d "
                   "FROM (\n%s\n) AS sample;" % (name, total, count, query))
    sql += ["COMMIT;", "SELECT sqlite_version(),label,ok FROM checks;", "PRAGMA integrity_check;"]
    return "\n".join(sql)


def print_sql():
    print("-- Review only. Fresh in-memory v2 schema. Never run on a game archive.")
    print(PRAGMAS + "BEGIN IMMEDIATE;" + V2 + "\nCOMMIT;")
    print("-- Bind :current, :domain, :rules, :series, :season and :pool as applicable.")
    for name, predicate in PREDICATES.items():
        print("\n-- " + name + "\n" + QUERY.format(predicate=predicate) + ";")
    print("\n-- Alternative for hybrid with season\n" + UNION_QUERY.format(local=SEASON) + ";")


if __name__ == "__main__":
    if sys.argv[1:] == ["--sql"]:
        print_sql()
    elif sys.argv[1:] == ["--smoke-sql"]:
        print(smoke_sql())
    else:
        demo()
        unittest.main(verbosity=2)
