"""Measure synthetic frozen seeds, never a live archive. Python 3.11+.

    python3 benchmark.py --quick
    python3 benchmark.py --csv measurements.csv
    python3 benchmark.py --sizes 1000 200000 800000

One sealed game contributes 100 distinct directed scores. All games are
eligible. Every game contains Aqasha, Nerath, Rusa and 15 other leaders.
The two fixed probes deliberately recur in every game. Their lookup times
describe hot pairs, not a uniformly random pair or an entire UWAI evaluation.
"""
import argparse
import csv
import platform
import random
import sqlite3
from collections import Counter
from contextlib import closing
from itertools import permutations
from statistics import median
from time import perf_counter_ns

import scope_lab
from seed_lab import A, N, R, DEFAULT_CONTEXT, MODES, open_loop

MIB = 1024 * 1024
SIZES = (1000, 10000, 50000, 100000, 200000, 400000, 800000)
SEED = 20261218
OTHERS = tuple((f"LEADER_LAB_{i:03d}", f"LEADERPERSONALITY_LAB_{i:03d}")
               for i in range(141))
STARTERS = (A,) + OTHERS[:17]
SUMMONABLE = (N, R) + OTHERS[17:45]
AN, NR = (A[1], N[1]), (N[1], R[1])


def extend(db, rng, frequencies, previous, games):
    """Append in one transaction. Each parent seals its previously inserted scores."""
    with scope_lab.writer(db):
        for i in range(previous + 1, games + 1):
            gid = f"{i:016x}"
            if gid == DEFAULT_CONTEXT.game_id:
                raise ValueError("fixture collided with the current Loop ID")
            ctx = DEFAULT_CONTEXT._replace(game_id=gid)
            people = [A, N, R] + rng.sample(OTHERS, 15)
            choices = [pair for pair in permutations([p for _, p in people], 2)
                       if pair != AN and pair != NR]
            scores = {AN: 40, NR: -40}
            for pair in rng.sample(choices, 98):
                scores[pair] = rng.randint(-50, 50)
            frequencies.update(scores.keys())
            scope_lab.insert_details(db, gid, [(*k, v) for k, v in scores.items()], [])
            db.execute("INSERT INTO rc_games VALUES(?,?,?,?,?,?,?,?,?,?)", (*ctx, "lab"))


def expected(frequencies):
    """Independent row-count oracle. Each key is a distinct ordered pair."""
    start = {p for _, p in STARTERS}
    possible = start | {p for _, p in SUMMONABLE}
    founder = either = both = extra = 0
    for (a, b), n in frequencies.items():
        if a in start or b in start:
            founder += n
        else:
            extra += 1
        if a in possible or b in possible:
            either += n
        if a in possible and b in possible:
            both += n
    return {"start": (founder, 0), "all": (sum(frequencies.values()), 0),
            "either": (either, 0), "both": (both, 0),
            "hybrid": (founder, extra), "compact": (0, len(frequencies))}


def lookup_us(loop, pair, wanted):
    got = loop.evidence(*pair)  # Prime prepared statements and page cache.
    if got != wanted:
        raise RuntimeError(f"{pair}: expected {wanted}, found {got}")
    batches = []
    for _ in range(7):
        begin = perf_counter_ns()
        for _ in range(100):
            loop.evidence(*pair)
        batches.append((perf_counter_ns() - begin) / 100000)
    return round(median(batches), 3)


def measure(db, games, mode, counts):
    # Uncapped only to observe the sizes that a real save must refuse.
    begin = perf_counter_ns()
    loop = open_loop(db, STARTERS, SUMMONABLE, mode, ceiling=None)
    ready = perf_counter_ns()
    with closing(loop.db) as dest:
        image = loop.image()
        end = perf_counter_ns()
        size = len(image)
        del image
        page = dest.execute("PRAGMA page_size").fetchone()[0]
        pages = dest.execute("PRAGMA page_count").fetchone()[0]
        if page != 1024 or size != page * pages:
            raise RuntimeError("expected a complete 1 KiB-page SQLite image")
        rows = dest.execute("SELECT count(*) FROM SeedScore").fetchone()[0]
        pairs = dest.execute("SELECT count(*) FROM SeedPair").fetchone()[0]
        if (rows, pairs) != counts:
            raise RuntimeError(f"{mode}: expected {counts}, found {(rows, pairs)}")
        an = lookup_us(loop, AN, (40 * games, games))
        nr = lookup_us(loop, NR, (0, 0) if mode == "start" else (-40 * games, games))
        return dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                    rng_seed=SEED, games=games, scores=100 * games, mode=mode,
                    detail_rows=rows, aggregate_rows=pairs, page_bytes=page,
                    image_bytes=size, image_mib=round(size / MIB, 5),
                    fits_12mib=int(size <= 12 * MIB), fits_16mib=int(size <= 16 * MIB),
                    headroom_bytes=16 * MIB - size, seed_ms=round((ready - begin) / 1e6, 3),
                    serialize_ms=round((end - ready) / 1e6, 3), an_us=an, nr_us=nr)


def benchmark(sizes):
    rng = random.Random(SEED)
    frequencies = Counter()
    previous = 0
    with closing(scope_lab.database()) as db:
        for scores in sizes:
            games = scores // 100
            extend(db, rng, frequencies, previous, games)
            counts = expected(frequencies)
            for mode in MODES:
                yield measure(db, games, mode, counts[mode])
            previous = games


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--quick", action="store_true", help="only 1k and 10k scores")
    group.add_argument("--sizes", nargs="+", type=int, help="positive multiples of 100")
    parser.add_argument("--csv", help="write measurements to this CSV file")
    args = parser.parse_args()
    sizes = SIZES[:2] if args.quick else sorted(set(args.sizes or SIZES))
    if any(x <= 0 or x % 100 for x in sizes):
        parser.error("each size must be a positive multiple of 100")
    print(f"Python {platform.python_version()} | SQLite {sqlite3.sqlite_version} | "
          f"synthetic scores, seed {SEED} | 18 starting + 30 possible arrivals / 144")
    print("1 KiB pages, uncapped staging only. 12/16 = fits proposed budget / hard limit.")
    print("AN, NR = Aqasha to Nerath, Nerath to Rusa. Median of 7 x 100 warm lookups.")
    print(" Scores  Mode         Rows   Pairs      MiB 12/16   Seed ms  Save ms    AN us    NR us")
    results = []
    for r in benchmark(sizes):
        print("{scores:7}  {mode:8}  {detail_rows:7} {aggregate_rows:7} "
              "{image_mib:8.3f}  {fits_12mib}/{fits_16mib} {seed_ms:9.2f} "
              "{serialize_ms:8.2f} {an_us:8.2f} {nr_us:8.2f}".format(**r), flush=True)
        results.append(r)
    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(results[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(results)


if __name__ == "__main__":
    main()
