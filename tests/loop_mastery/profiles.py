"""Independent, synthetic, already-enrolled receipts. Never guess these from Game."""
from dataclasses import dataclass, field
from seed import valid, key, integer, RULES, MOD, REQUIRED, C, D, Q, S, HOME

@dataclass(frozen=True)
class Receipt:
    ordinal: int
    route: str | None = None
    winner_team: int | None = None
    profile_team: tuple = (("AI-A",0),("AI-B",0),("HUMAN",1))
    kind: str = "VICTORY"
    forfeiter: str | None = None
    series: str = "SERIES-1"
    season: str = "SEASON-1"
    rules: str = RULES
    mod: int = MOD
    enabled: frozenset = REQUIRED | {S}
    official: bool = True
    enrolled: bool = True
    match_id: str = ""

@dataclass
class Progress:
    run: list = field(default_factory=list)
    collected: set = field(default_factory=set)
    first_strict: int | None = None
    first_collection: int | None = None

def replay(receipts, required=REQUIRED, series="SERIES-1", season="SEASON-1"):
    """One frozen season. Validate, deduplicate and replay immutable official facts."""
    valid(key(series) and key(season) and 0 < len(required) <= 128)
    valid("VICTORY_LOOP_MASTERY" not in required)
    history, matches, progress = {}, {}, {}
    for r in receipts:
        if (not r.official or not r.enrolled or r.series != series or r.season != season
                or (r.mod,r.rules) != (MOD,RULES) or not required <= r.enabled):
            continue
        integer(r.ordinal,1)
        match = r.match_id or ("MATCH-%d" % r.ordinal)
        valid(matches.setdefault(match,r)==r and history.setdefault(r.ordinal,r)==r)
    for i,r in sorted(history.items()):
        roster = dict(r.profile_team)
        valid(roster and len(roster)==len(r.profile_team))
        valid(all(key(p) and integer(t)>=0 for p,t in r.profile_team))
        if r.kind=="VICTORY":
            valid(r.route in r.enabled and r.winner_team in roster.values() and r.forfeiter is None)
        else:
            valid(r.kind in ("FORFEIT","RETIRED","ABANDON","PAUSED","LOSS"))
            valid(r.route is None and r.winner_team is None)
            valid((r.forfeiter in roster) if r.kind=="FORFEIT" else r.forfeiter is None)
        for p,team in roster.items():
            st=progress.setdefault(p,Progress())
            if r.kind in ("RETIRED","ABANDON","PAUSED") or (r.kind=="FORFEIT" and r.forfeiter!=p):
                continue
            if r.kind!="VICTORY" or r.winner_team!=team or r.route not in required:
                st.run.clear()
                continue
            if r.route in st.run:
                del st.run[:st.run.index(r.route)+1]
            st.run.append(r.route)
            st.collected.add(r.route)
            if len(st.run)==len(required) and st.first_strict is None:
                st.first_strict=i
            if st.collected==required and st.first_collection is None:
                st.first_collection=i
    return progress

def demo():
    return [Receipt(1,C,0),Receipt(2,D,0),Receipt(3,C,0),
            Receipt(4,kind="RETIRED"),Receipt(5,kind="FORFEIT",forfeiter="AI-B"),
            Receipt(6,Q,0),Receipt(7,C,1)]

def freeze_demo(db):
    """Add the optional tables to a lab copy with the matching requirements."""
    state=replay(demo())
    valid({k for k, in db.execute("SELECT szVictoryKey FROM MasteryCatalog WHERE bRequired=1")}==REQUIRED)
    db.executescript((HOME/"profile.sql").read_text())
    with db:
        db.execute("INSERT INTO MasteryEnrollment VALUES(1,'SERIES-1','SEASON-1',1,8)")
        for pid,s in sorted(state.items()):
            db.execute("INSERT INTO MasteryProfile VALUES(?,?,?)",(pid,s.first_strict,s.first_collection))
            for k in sorted(s.collected):
                pos = s.run.index(k)+1 if k in s.run else None
                db.execute("INSERT INTO MasteryProgress VALUES(?,?,?)",(pid,k,pos))
