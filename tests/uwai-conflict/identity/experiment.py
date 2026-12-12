"""Compare policies on a private copy of a closed RememberedConflict v1 archive."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile

from identity_map import DIGEST, live_catalog
from policy import Archive, Identity, summary, token, weighted

SIDECARS = ("-wal", "-shm", "-journal")
COLUMNS = {
    "rc_games": "game_id",
    "rc_scores": "game_id agent_type target_type score",
    "rc_wars": ("game_id event_index agent_type target_type declaration_turn "
                "evaluation_turn war_plan utility primary_war sponsored random_event"),
}
# Same query as RememberedConflictStore::loadSnapshot. No scores from rc_wars.
AGGREGATE = ("SELECT agent_type,target_type,SUM(score),COUNT(*) FROM rc_scores"
             " WHERE game_id <> ? GROUP BY agent_type,target_type")


def read_archive(db):
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        raise ValueError("expected a RememberedConflict version 1 archive")
    objects = db.execute("SELECT type,name FROM sqlite_master WHERE sql IS NOT NULL")
    if {(kind, name) for kind, name in objects if not name.startswith("sqlite_")} != {
            ("table", name) for name in COLUMNS}:
        raise ValueError("unexpected tables, custom indexes, views or triggers")
    for name, columns in COLUMNS.items():
        info = list(db.execute(f"PRAGMA table_info({name})"))
        # 3.7.5 exposes membership, not the modern primary-key ordinal.
        keys = {"rc_games": 1, "rc_scores": 3, "rc_wars": 2}[name]
        text = {"game_id", "agent_type", "target_type"}
        nullable = {"evaluation_turn", "war_plan", "utility"}
        expected = [(col, "TEXT" if col in text else "INTEGER", col not in nullable, i < keys)
                    for i, col in enumerate(columns.split())]
        if [(r[1], r[2].upper(), bool(r[3]), bool(r[5])) for r in info] != expected:
            raise ValueError(f"unexpected columns or primary key in {name}")
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("integrity_check failed")
    games = frozenset(token(g) for g, in db.execute("SELECT game_id FROM rc_games"))
    scores = {}
    for game, a, b, score in db.execute("SELECT * FROM rc_scores"):
        k = game, token(a), token(b)
        if (game not in games or k in scores or type(score) is not int
                or not -50 <= score <= 50):
            raise ValueError(f"invalid score row {k!r}")
        scores[k] = score
    wars = {}
    for row in db.execute("SELECT * FROM rc_wars"):
        game, index, a, b = row[:4]
        token(a)
        token(b)
        if game not in games or type(index) is not int or index < 0 or row[:2] in wars:
            raise ValueError(f"invalid war row {row[:2]!r}")
        wars[row[:2]] = row[2:]
    return Archive(games, scores, wars)


def rewrite(db, old, new):
    # Only change affected keys. Delete obsolete spellings before inserts.
    db.executemany("DELETE FROM rc_scores WHERE game_id=? AND agent_type=? AND target_type=?",
                   sorted(old.scores.keys() - new.scores.keys()))
    db.executemany("INSERT INTO rc_scores(game_id,agent_type,target_type,score) VALUES(?,?,?,?)",
                   (k + (new.scores[k],) for k in sorted(new.scores.keys() - old.scores.keys())))
    db.executemany("UPDATE rc_wars SET agent_type=?,target_type=? WHERE game_id=? AND event_index=?",
                   (v[:2] + k for k, v in new.wars.items() if old.wars[k] != v))


def compare(db, ids, pair=None, current="", weight=20, seed=None):
    """Private working DB only. Caller owns the transaction and publication."""
    if pair is not None:
        ids.require_live(pair)
    if seed is not None:
        if pair is None:
            raise ValueError("a seed requires a destination pair")
        ids.check_seed(pair, seed[0])
    old = read_archive(db)
    new = old.resolve(ids)
    report = dict(games=len(old.games), scores_before=len(old.scores),
                  scores_after=len(new.scores), equal_collisions=len(old.scores)-len(new.scores),
                  rekeyed_scores=len(old.scores.keys() - new.scores.keys()),
                  war_events=len(new.wars), rekeyed_events=sum(old.wars[k] != v
                                                              for k, v in new.wars.items()),
                  dormant_ids=new.dormant(ids), split_sha256=DIGEST,
                  sqlite=sqlite3.sqlite_version)
    if pair is not None:
        report.update(pair=pair, weight=max(0, min(100, weight)), excluded_game=current,
                      separate=summary(old.evidence(pair, current), weight),
                      aliases=summary(new.evidence(pair, current), weight))
        if seed is not None:
            report["with_seed"] = summary(new.evidence(pair, current, seed), weight)
    rewrite(db, old, new)
    if read_archive(db) != new:
        raise ValueError("round trip changed game IDs, scores or event details")
    # Cross-check the alias projection against the prototype SQL for every direction.
    expected = {}
    for (g, a, b), score in new.scores.items():
        if g != current:
            s, n = expected.get((a, b), (0, 0))
            expected[a, b] = s + score, n + 1
    actual = {(a, b): (s, n) for a, b, s, n in db.execute(AGGREGATE, (current,))}
    if actual != expected:
        raise ValueError("aggregate mismatch")
    if pair is not None:
        total, n = actual.get(pair, (0, 0))
        report["migrated"] = dict(games=n, total=total, utility=weighted(total, n, weight))
    return report


def transaction(db, ids, **options):
    db.execute("BEGIN IMMEDIATE")
    try:
        report = compare(db, ids, **options)
        db.execute("COMMIT")
        return report
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise


def cold(path):
    for suffix in SIDECARS:
        if os.path.lexists(str(path) + suffix):
            raise ValueError(f"database sidecar present at {path}{suffix}, use a clean offline copy")


def offline(source, ids, output=None, **options):
    """Never open the input with SQLite. Publish only a verified, new file."""
    source = Path(source).resolve(strict=True)
    if not source.is_file():
        raise ValueError("expected a closed database file")
    if output is not None:
        output = Path(output).absolute()
        if output.name.lower().endswith(SIDECARS):
            raise ValueError("output cannot be a database sidecar")
        if os.path.lexists(output):
            raise FileExistsError(f"will not overwrite {output}")
        cold(output)
    cold(source)
    before = source.stat()
    with tempfile.TemporaryDirectory(dir=None if output is None else output.parent) as tmp:
        work = Path(tmp) / "working.db"
        shutil.copyfile(source, work)
        cold(source)
        after = source.stat()
        if ((before.st_ino, before.st_size, before.st_mtime_ns) !=
                (after.st_ino, after.st_size, after.st_mtime_ns)):
            raise ValueError("archive changed during copy")
        with closing(sqlite3.connect(str(work), isolation_level=None)) as db:
            report = transaction(db, ids, **options)
        cold(work)
        if output is not None:
            cold(output)
            os.link(work, output)  # same filesystem, atomic create, never replace
        report["output"] = str(output) if output is not None else None
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="closed input copy, never edited")
    parser.add_argument("--output", type=Path, help="new file only, omitted for dry run")
    parser.add_argument("--xml", type=Path, help="current MLPCiv Assets/XML/Civilizations")
    parser.add_argument("--rename", nargs=2, action="append", default=[], metavar=("OLD", "NEW"))
    parser.add_argument("--pair", nargs=2, metavar=("AGENT", "TARGET"), help="canonical IDs")
    parser.add_argument("--current", default="", help="game ID to exclude from the comparison")
    parser.add_argument("--weight", type=int, default=20)
    parser.add_argument("--from-pair", nargs=2, metavar=("AGENT", "TARGET"))
    parser.add_argument("--cohort", type=Path, help="fixed list of completed IDs, one per line")
    args = parser.parse_args()
    try:
        live, parents = live_catalog(args.xml) if args.xml else (None, None)
        ids = Identity(live, args.rename, parents)
        seed = None
        if args.from_pair or args.cohort:
            if not (args.from_pair and args.cohort and args.pair and args.xml):
                parser.error("use --from-pair, --cohort, --pair and --xml together")
            lines = args.cohort.read_text(encoding="utf-8").splitlines()
            seed = tuple(args.from_pair), frozenset(token(line) for line in lines)
        result = offline(args.archive, ids, args.output, pair=tuple(args.pair) if args.pair else None,
                         current=args.current, weight=args.weight, seed=seed)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
