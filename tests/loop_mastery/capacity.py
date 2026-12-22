"""Measure absolute SQLite image sizes. Timings are single host runs only."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import csv
import sys
from fixtures import game, make
from seed import archive, stage, HOME, CATALOG, Q, C, D, S, L

def main():
    with (HOME/"mlpciv_weights.csv").open(encoding="ascii") as f:
        names=[r["Leader"] for r in csv.DictReader(f)]
    def setup(db):
        # 18 leaders per game, groups rotate every game. Every type is enabled.
        for i in range(1,1001):
            offset=(i-1)%8*18
            players=tuple((names[offset+j],j,j,1) for j in range(18))
            game(db,i,(C,D,Q,S,L)[i%5],i%18,people=players,enabled=sorted(CATALOG))
    writer=csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(["Games","Leaders","Pairs","SeedBytes","SeedPages","HostMilliseconds"])
    with TemporaryDirectory() as d:
        path=Path(d)/"capacity.sqlite"
        make(path,setup)
        with archive(path) as db:
            for n in (0,1,10,100,1000,-1):
                start=perf_counter()
                with closing(stage(db,horizon=n)) as out:
                    elapsed=perf_counter()-start
                    leaders=out.execute("SELECT count(*) FROM MasteryLeader").fetchone()[0]
                    pairs=out.execute("SELECT count(*) FROM MasteryRoute").fetchone()[0]
                    seen,bad=out.execute("SELECT iConsidered,iRejected FROM MasterySeed").fetchone()
                    if bad or seen!=(n if n>=0 else 1000) or leaders!=min(144,18*seen) or pairs!=leaders*7:
                        raise ValueError("unexpected scope or cardinality")
                    image=out.serialize()
                    writer.writerow([n,leaders,pairs,len(image),len(image)//1024,round(1000*elapsed,2)])
if __name__=="__main__":
    main()
