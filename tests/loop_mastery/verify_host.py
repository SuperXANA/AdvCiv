"""Cross-check C++03, SQL and independent randomized outcomes."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from contextlib import closing
from fixtures import make, game, AQ, NR, RU
from seed import archive, stage, HOME, Q, S, C
from run_lab import SCENARIOS

def checked(ok):
    if not ok:
        raise ValueError("host comparison failed")

def compare(db,exe,**kw):
    records=[]
    def send(g):
        aid,end,route,win,players,enabled=g
        records.append([aid,end,route or ".",win,len(players),len(enabled)])
        records.extend(players)
        records.append(enabled)
    with closing(stage(db,observer=send,**kw)) as seed:
        expected=seed.execute("SELECT * FROM MasteryLeader").fetchall()
        expected+=seed.execute("SELECT * FROM MasteryRoute").fetchall()
    def line(row):
        return " ".join("-1" if x is None else str(x) for x in row)
    report=subprocess.run([exe],input="".join(line(r)+"\n" for r in records),text=True,
                          check=True,capture_output=True)
    checked(sorted(report.stdout.splitlines())==sorted(line(x) for x in expected))

def main():
    if not __debug__:
        raise RuntimeError("run without -O")
    source=HOME.parent.parent/"CvGameCoreDLL"
    with TemporaryDirectory() as name:
        tmp=Path(name)
        # Isolate the production sources from the real game headers.
        for fn in ("CvLoopMastery.cpp","CvLoopMastery.h"):
            (tmp/fn).write_bytes((source/fn).read_bytes())
        (tmp/"CvGameCoreDLL.h").touch()
        for unit in ("verify","progress"):
            subprocess.run([os.environ.get("CXX","c++"),"-O2","-std=c++03","-pedantic-errors",
                            "-Wall","-Wextra","-Werror","-I",str(tmp),str(tmp/"CvLoopMastery.cpp"),
                            str(HOME/(unit+".cpp")),"-o",str(tmp/unit)],check=True)
        subprocess.run([tmp/"progress"],check=True)
        exe=tmp/"verify"
        subprocess.run([sys.executable,HOME/"randomcheck.py",exe],check=True)
        make(tmp/"main.db")
        with archive(tmp/"main.db") as db:
            for _,scope,n in SCENARIOS:
                compare(db,exe,scope=scope,horizon=n)
        def edge(db):
            game(db,1,Q,0,people=((AQ,0,0,1),(AQ,1,0,1),(NR,2,0,None),(RU,3,0,1)))
            game(db,2,C,2,enabled=())
            game(db,3,"OLD",0,enabled=("OLD",S,S))
            game(db,4,S,None)
            game(db,5,end="TIME",enabled=())
        make(tmp/"edge.db",edge)
        with archive(tmp/"edge.db") as db:
            compare(db,exe)
            compare(db,exe,aliases={"OLD":S},policy=2)
        print("PASS C++03 and SQLite agree in all seven projections.")
if __name__=="__main__":
    main()
