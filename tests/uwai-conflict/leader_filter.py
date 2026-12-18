"""Compare a literal historical character filter with personality projection.

The scoped archive keys votes by personality. Only a separate attribution
record can answer who led the teams at the time. This experiment keeps the
extra attribution in a TEMP table and never splits or multiplies game votes.
"""
from contextlib import closing

import scope_lab as scope
from seed_lab import A, N, R, DEFAULT_CONTEXT, RAW, identity, parameters, record


def historical_selection(db, attributions, starters, summonable, mode,
                         ctx=DEFAULT_CONTEXT, policy=scope.Policy()):
    """Return the votes with historical leader attribution matching the roster.

    Attribution rows contain game, agent personality, target personality,
    agent leader and target leader. Many historical team pairs may map to a
    single vote. No head is inferred for an unattributed score.
    """
    if mode not in ("start", "either", "both"):
        raise ValueError("expected a leader filter")
    people = tuple(starters) + (() if mode == "start" else tuple(summonable))
    leaders = {identity(x)[0] for x in people}
    args = parameters(ctx, policy)
    if db.in_transaction:
        raise ValueError("dedicated idle fixture required")
    db.execute("BEGIN")
    try:
        db.execute("CREATE TEMP TABLE Heads(leader TEXT PRIMARY KEY) WITHOUT ROWID")
        db.execute("""CREATE TEMP TABLE Origins(game_id TEXT,ap TEXT,bp TEXT,
                     ah TEXT,bh TEXT,PRIMARY KEY(game_id,ap,bp,ah,bh)) WITHOUT ROWID""")
        db.executemany("INSERT INTO temp.Heads VALUES(?)", [(x,) for x in sorted(leaders)])
        db.executemany("INSERT INTO temp.Origins VALUES(?,?,?,?,?)", attributions)
        joiner = " AND " if mode == "both" else " OR "
        extra = (" AND EXISTS (SELECT 1 FROM temp.Origins o WHERE o.game_id=s.game_id"
                 " AND o.ap=s.agent_type AND o.bp=s.target_type AND ("
                 "o.ah IN (SELECT leader FROM temp.Heads)" + joiner +
                 "o.bh IN (SELECT leader FROM temp.Heads)))")
        query = RAW.replace(" ORDER BY ", extra + " ORDER BY ")
        return list(db.execute(query, args))
    finally:
        db.execute("ROLLBACK")


def demo():
    gid = "0000000000000001"
    votes = [(A[1], N[1], 40), (N[1], R[1], -40)]
    with closing(scope.database()) as db:
        record(db, DEFAULT_CONTEXT._replace(game_id=gid), votes)
        origins = [(gid, a[1], b[1], a[0], b[0]) for a, b in ((A, N), (N, R))]
        for mode in ("start", "either", "both"):
            print(mode, historical_selection(db, origins, (A,), (N, R), mode))


if __name__ == "__main__":
    demo()
