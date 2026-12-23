#!/usr/bin/env python3
"""Build a reproducible lab directory or summarize an existing read-only copy."""
import argparse
import csv
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from seed import archive, stage, status_query, write_new, MOD, RULES
from profiles import freeze_demo
from fixtures import make, AQ

SCENARIOS = [
    ("strategic_10","ALL",10),
    ("same_season_10","SEASON",10),
    ("same_season_all","SEASON",-1),
    ("same_series_all","SERIES",-1),
    ("compatible_all","ALL",-1),
]

def summarize(seed,name):
    count,bad=seed.execute("SELECT iConsidered,iRejected FROM MasterySeed").fetchone()
    rows=seed.execute("""SELECT szVictoryKey,iWins FROM MasteryRoute
        WHERE szLeaderKey=? AND iWins>0 ORDER BY szVictoryKey""",(AQ,)).fetchall()
    return [name,count,bad,sum(n for k,n in rows),len(rows),
            ", ".join(k+" x"+str(n) for k,n in rows),len(seed.serialize())]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path,help="NEW output directory. Never overwritten.")
    p.add_argument("--archive",type=Path,help="optional trusted archive-v1 COPY (opened read-only)")
    p.add_argument("--series",default="EQUUS",help="exact label, empty string selects NULL")
    p.add_argument("--season",default="S1",help="exact label, empty string selects NULL")
    p.add_argument("--mod",type=int,default=MOD)
    p.add_argument("--rules",default=RULES)
    args=p.parse_args()
    out=args.directory
    out.mkdir(parents=True, exist_ok=False)
    src=args.archive or out/"synthetic-archive.sqlite"
    if args.archive is None:
        make(src)
    comparisons=[]
    with archive(src) as db, (out/"comparison.csv").open("x",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream)
        writer.writerow(["Horizon","Considered","Rejected","AqashaWins","AqashaTypes","AqashaRoutes","SeedBytes"])
        for name,scope,horizon in SCENARIOS:
            with closing(stage(db,scope=scope,horizon=horizon,mod=args.mod,rules=args.rules,
                               series=args.series or None,season=args.season or None)) as seed:
                row=summarize(seed,name)
                comparisons.append(row)
                writer.writerow(row)
                print(*row)
                write_new(out/(name+".sqlite"),seed.serialize())
                if name=="same_season_all":
                    with (out/"coverage.csv").open("x",newline="",encoding="utf-8") as f:
                        w=csv.writer(f)
                        w.writerow("Leader Victory Required EnabledNow Appearances Enabled RetiredEnabled Wins Unverified History".split())
                        for record in status_query(seed):
                            # Keep text from edited archives inert in spreadsheet applications.
                            w.writerow([("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v) for v in record])
        if args.archive is None:
            # Separate demo: real profile bindings do not exist in Build A.
            with closing(stage(db,horizon=0)) as empty, closing(sqlite3.connect(":memory:")) as profile:
                profile.deserialize(empty.serialize())
                profile.execute("PRAGMA foreign_keys=ON")
                freeze_demo(profile)
                write_new(out/"enrollment-example.sqlite",profile.serialize())
    if args.archive is None and (args.series,args.season,args.mod,args.rules)==("EQUUS","S1",MOD,RULES):
        from browser import browse
        browse(out, comparisons)
    print("SQLite",sqlite3.sqlite_version,"| Synthetic profiles and example catalog never determine real awards.")

if __name__=="__main__":
    if sys.version_info < (3,11):
        raise SystemExit("Use Python 3.11+ with SQLite serialization.")
    main()
