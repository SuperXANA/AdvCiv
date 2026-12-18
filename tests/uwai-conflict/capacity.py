"""Exercise real 16 MiB stage rejection and distinguish pair growth from game growth.

Optional. Uses memory only. Dense synthetic cases deliberately exceed the game
limit in measurement mode. No oversize image is installed as game state.
"""
import random
from collections import Counter
from contextlib import closing

import benchmark as bench
import scope_lab as scope
import seed_lab as lab


def inspect(db, mode, ceiling, expected):
    g = lab.open_loop(db, bench.STARTERS, bench.SUMMONABLE, mode, ceiling=ceiling)
    with closing(g.db):
        size = len(g.image())
        label = "measure" if ceiling is None else f"{ceiling // bench.MIB} MiB"
        print(f"{mode:8} {label:8} -> {g.mode:8} {g.status:12} {size:9} bytes")
        if (g.mode, g.status) != expected or (ceiling is not None and size > lab.CAP):
            raise RuntimeError("unexpected admission or fallback")
        if g.mode == "neutral":
            if any(g.db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                   for table in ("SeedPair", "SeedScore")):
                raise RuntimeError("partial import")
            if not g.active(0) or g.db.execute("SELECT count(*) FROM Participant").fetchone() != (18,):
                raise RuntimeError("lost registration")
        elif g.evidence(*bench.NR) != (-80000, 2000):
            raise RuntimeError("fallback changed the evidence")
        return size


def main():
    print("2,000 eligible games, 200,000 scores, 144 personalities")
    with closing(scope.database()) as db:
        bench.extend(db, random.Random(bench.SEED), Counter(), 0, 2000)
        if inspect(db, "all", None, ("all", "ok")) <= lab.CAP:
            raise RuntimeError("raw fixture no longer stresses the cap")
        for cap in (lab.BUDGET, lab.CAP):
            inspect(db, "all", cap, ("compact", "fallback"))
        print("Add every directed non-self pair among 600 new synthetic keys")
        # Adversarial key cardinality fixture, not a 600-player game. Split the
        # grid over small synthetic receipts. Key ordering is deterministic.
        keys = [f"LEADERPERSONALITY_EXTRA_{i:03}" for i in range(600)]
        with scope.writer(db):
            for i, a in enumerate(keys):
                ctx = lab.DEFAULT_CONTEXT._replace(game_id=f"{i+2001:016x}")
                scope.append_or_compare(db, ctx, "dense", [(a, b, -1) for b in keys if a != b], [])
        if inspect(db, "compact", None, ("compact", "ok")) <= lab.CAP:
            raise RuntimeError("dense fixture no longer stresses the cap")
        for cap in (lab.BUDGET, lab.CAP):
            inspect(db, "compact", cap, ("neutral", "over-budget"))
    print("PASS: no partial seed, no oversized admission")


if __name__ == "__main__":
    main()
