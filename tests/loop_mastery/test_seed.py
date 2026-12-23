"""Regression suite for the frozen mastery projection. Run with python3 test_seed.py."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest

import archive_v1 as v1
from seed import (stage, archive, HOME, C, D, Q, S, L, T, P, status_query, REQUIRED,
                  NOW, CATALOG, write_new)
from fixtures import AQ, NR, RU, make, game, seal, example
from profiles import replay, demo, Receipt, freeze_demo

def rows(db, leader=AQ):
    return {k:tuple(counts) for k,*counts in db.execute(
        "SELECT szVictoryKey,iEnabled,iRetiredEnabled,iWins,iUnverifiedWins FROM MasteryRoute "
        "WHERE szLeaderKey=? ORDER BY szVictoryKey",(leader,))}

def score(db):
    values=rows(db).values()
    return sum(v[2] for v in values),sum(v[2]>0 for v in values)

class Seed(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.folder=Path(t.name)
        self.src=self.folder/"archive.sqlite"

    def build(self,setup=example,**opts):
        if not self.src.exists():
            make(self.src,setup)
        before=self.src.read_bytes()
        with archive(self.src) as db:
            out=stage(db,**opts)
        self.addCleanup(out.close)
        self.assertEqual(before,self.src.read_bytes())
        return out

    def test_reference_hashes(self):
        with closing(sqlite3.connect(":memory:")) as db:
            v1.create(db)
            db.executescript((HOME/"reference.sql").read_text())
            self.assertEqual([v1.digest(db,i) for i in (1,2)],
                             ["c923c2e4fca59342","1562c61b86b76980"])

    def test_same_win_total(self):
        baseline=[]
        for k,types in [(Q,1),(S,2)]:
            self.src=self.folder/(k+".db")
            out=self.build(lambda db:(game(db,1,Q,0),game(db,2,k,0)))
            self.assertEqual(score(out),(2,types))
            with archive(self.src) as db:
                games = db.execute((HOME/"baseline-endings.sql").read_text()).fetchall()
                leaders = db.execute((HOME/"baseline-leaders.sql").read_text())
                win = next(r for r in leaders if r[0]==AQ)[4]
                self.assertEqual((games,win),([("VICTORY",2)],2))
                baseline.append((games,win))
        self.assertEqual(*baseline)

    def test_windows(self):
        for scope,n,expected in (("ALL",10,(6,4)),("SEASON",10,(3,1)),
                                 ("SEASON",-1,(6,2)),("SERIES",-1,(7,3)),
                                 ("ALL",-1,(9,5)),("ALL",0,(0,0))):
            self.assertEqual(score(self.build(scope=scope,horizon=n)),expected)

    def test_settings_and_absent(self):
        out=self.build()
        tab={v[1]:v for v in status_query(out) if v[0]==AQ}
        self.assertEqual((tab[S][3],tab[S][-1]),(0,"WON"))
        self.assertEqual((tab[C][3],tab[C][-1]),(1,"ENABLED_UNWON"))
        self.assertEqual((tab[P][3],tab[P][-1]),(0,"NO_RECORDED_ENABLE"))
        self.assertEqual(rows(out,Q),{})
        self.assertNotIn(P,rows(out))
        self.assertEqual(rows(out)[Q],(13,2,5,0))

    def test_disabled_required_key(self):
        out=self.build(lambda db:game(db,1,C,0,enabled=(C,D)),now=frozenset((C,D)))
        self.assertFalse(Q in rows(out))
        self.assertEqual(out.execute("SELECT bRequired,bEnabledNow FROM MasteryCatalog WHERE szVictoryKey=?",(Q,)).fetchone(),(1,0))

    def test_scope_labels(self):
        self.assertEqual(score(self.build(series=None,season=None)),(1,1))
        self.assertEqual(score(self.build(series="equus")),(0,0))
        self.assertEqual(score(self.build(series="OTHER")),(1,1))
        self.assertEqual(score(self.build(season="S2")),(1,1))
        self.assertEqual(score(self.build(rules="AdvCiv.types.2")),(1,1))
        self.assertEqual(score(self.build(mod=42)),(1,1))
        self.assertEqual(score(self.build(current="%016x"%2)),(5,1))

    def test_retirement_and_ending_keys(self):
        def setup(db):
            for i,k in enumerate(("RETIRED","TIME","OTHER","DEFEAT","RISE_FALL"),1):
                game(db,i,end=k,enabled=(T,))
        self.assertEqual(rows(self.build(setup)),{T:(5,1,0,0)})

    def test_team_alive_unknown_and_duplicates(self):
        people=((AQ,0,0,1),(NR,1,0,1),(RU,2,0,0),(AQ,3,0,1),("L4",4,0,None),("L5",5,None,1))
        out=self.build(lambda db:game(db,1,Q,0,people=people,enabled=(Q,Q,S)))
        for who in [AQ,NR,RU,"L4","L5"]:
            self.assertEqual(rows(out,who)[Q],(1,0,int(who in [AQ,NR]),0))

    def test_missing_winner_and_winning_key_not_enabled(self):
        out=self.build(lambda db:(game(db,1,S,None),game(db,2,S,0,enabled=(Q,))))
        self.assertEqual(rows(out)[S],(1,0,0,1))
        self.assertEqual(score(out),(0,0))

    def test_direct_winner_with_missing_end_data(self):
        out=self.build(lambda db:game(db,1,Q,0,people=((AQ,0,None,None),(RU,1,None,1))))
        self.assertEqual(score(out),(1,1))
        self.assertEqual(rows(out,RU)[Q][2],0)

    def test_reordered_xml_alias_and_removed_type(self):
        old="VICTORY_STARSHIP"
        def setup(db):
            game(db,1,old,0,enabled=(old,S,Q))
            game(db,2,S,0,enabled=(Q,D,S))
        raw=self.build(setup)
        self.assertEqual(score(raw),(2,2))
        self.assertNotIn(old,{r[1] for r in status_query(raw)})
        mapped=self.build(aliases={old:S},policy=2)
        self.assertEqual(rows(mapped)[S],(2,0,2,0))
        self.assertNotIn(old,rows(mapped))
        self.assertIn(old,rows(raw))
        for bad in ({S:Q},{old:"UNKNOWN"},{old:old}):
            with self.assertRaises(ValueError):
                self.build(aliases=bad,policy=2)
        with self.assertRaises(ValueError):
            self.build(aliases={old:S})

    def test_no_relabel_of_frozen_seed(self):
        original=self.build()
        image=original.serialize()
        with closing(sqlite3.connect(self.src)) as edit:
            edit.execute("UPDATE Game SET szSeason='S2' WHERE iArchiveID=2")
            edit.commit()
            self.assertTrue(v1.intact(edit,2))
        self.assertEqual(score(self.build()),(5,1))
        with closing(sqlite3.connect(":memory:")) as loaded:
            loaded.deserialize(image)
            self.assertEqual(score(loaded),(6,2))
            self.assertEqual(status_query(loaded),status_query(original))
        self.assertEqual(original.serialize(),image)

    def test_no_reseed_after_new_game(self):
        out=self.build()
        image=out.serialize()
        with closing(sqlite3.connect(self.src)) as db:
            game(db,19,D,0)
            db.commit()
        self.assertEqual(score(self.build()),(7,3))
        self.assertEqual(out.serialize(),image)
        self.assertEqual(score(out),(6,2))

    def test_single_snapshot_even_across_label_edit(self):
        make(self.src)
        with closing(sqlite3.connect(self.src)) as writer:
            writer.execute("PRAGMA journal_mode=WAL")
            with archive(self.src) as db:
                writer.execute("UPDATE Game SET szSeries='OTHER' WHERE iArchiveID=2")
                writer.commit()
                with closing(stage(db)) as old:
                    self.assertEqual(score(old),(6,2))
            self.assertEqual(score(self.build()),(5,1))

    def test_readonly_and_wrong_file(self):
        out=self.build()
        with archive(self.src) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM Game")
        with self.assertRaises(sqlite3.OperationalError):
            out.execute("DELETE FROM MasteryRoute")
        wrong=self.folder/"wrong.sqlite"
        write_new(wrong,out.serialize())
        with self.assertRaises(ValueError),archive(wrong):
            self.fail()
        missing=self.folder/"missing"
        with self.assertRaises(FileNotFoundError),archive(missing):
            self.fail()
        self.assertFalse(missing.exists())

    def test_hash_failure_keeps_slot_and_type_checks(self):
        def setup(db):
            game(db,1,S,0)
            game(db,2,Q,0)
            game(db,3,Q,0)
            db.execute("UPDATE Game SET iSessions=42 WHERE iArchiveID=2")
            db.execute("UPDATE Participant SET bAlive='bad' WHERE iArchiveID=3")
            seal(db,3)
        out=self.build(setup,horizon=2)
        self.assertEqual(score(out),(0,0))
        self.assertEqual(out.execute("SELECT iConsidered,iRejected FROM MasterySeed").fetchone(),(2,2))
        self.assertEqual(score(self.build()),(1,1))

    def test_invalid_end_and_key(self):
        def setup(db):
            game(db,1,Q,0,end="RETIRED")
            game(db,2,"VICTORY_"+"x"*128,0)
            game(db,3,S,0,enabled=("A\0B",))
        self.assertEqual(self.build(setup).execute("SELECT iRejected FROM MasterySeed").fetchone()[0],3)

    def test_duplicate_and_determinism(self):
        make(self.src)
        with closing(sqlite3.connect(self.src)) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                game(db,99,S,0,gid="%016x"%1)
        self.assertEqual(self.build().serialize(),self.build().serialize())

    def test_bounds_and_query_plan(self):
        out=self.build()
        for n in (-2,1001,1.5):
            with self.assertRaises(ValueError):
                self.build(horizon=n)
        for sql in ("SELECT * FROM MasteryLeader ORDER BY szLeaderKey",
                    "SELECT * FROM MasteryRoute ORDER BY szLeaderKey,szVictoryKey",
                    "SELECT * FROM MasteryRoute WHERE szLeaderKey='X' AND szVictoryKey='Y'"):
            ops={r[1] for r in out.execute("EXPLAIN "+sql)}
            self.assertTrue(ops.isdisjoint({"OpenEphemeral","SorterOpen","OpenAutoindex"}))

class Profiles(unittest.TestCase):
    def test_reset_suffix_and_repeat(self):
        state=replay(demo()[:3])["AI-A"]
        self.assertEqual((state.run,state.collected),([D,C],{C,D}))
        self.assertEqual(replay([Receipt(1,C,0),Receipt(2,C,0)])["AI-A"].run,[C])

    def test_prior_award_survives_loss(self):
        a=replay(demo())
        self.assertEqual((a["AI-A"].run,a["AI-A"].first_strict,a["AI-A"].first_collection),([],6,6))
        self.assertEqual((a["AI-B"].first_strict,a["AI-B"].first_collection),(None,6))
        self.assertEqual(a["HUMAN"].run,[C])

    def test_exclusions_and_profile_absence(self):
        start=Receipt(1,C,0)
        for alt in (dict(enrolled=False),dict(official=False),dict(series="OTHER"),dict(season="OTHER"),
                    dict(rules="other"),dict(mod=1),dict(enabled={Q,S}),dict(profile_team=(("X",1),))):
            events=[start,replace(Receipt(2,Q,1),**alt)]
            self.assertEqual(replay(events)["AI-A"].run,[C])

    def test_forfeit_is_specific(self):
        for kind in ("RETIRED","PAUSED","ABANDON"):
            self.assertEqual(replay([Receipt(1,C,0),Receipt(2,kind=kind)])["AI-B"].run,[C])
        a=replay(demo()[:5])
        self.assertEqual((a["AI-A"].run,a["AI-B"].run),([D,C],[]))

    def test_nonrequired_and_wrong_result(self):
        self.assertEqual(replay([Receipt(1,C,0),Receipt(2,S,0)])["AI-A"].run,[])
        with self.assertRaises(ValueError):
            replay([Receipt(1,P,0)])

    def test_reload_and_conflicts(self):
        self.assertEqual(replay(demo()),replay(list(reversed(demo()))+demo()))
        for extra in [Receipt(1,Q,0),Receipt(2,Q,0,match_id="MATCH-1"),
                      Receipt(2,Q,0,profile_team=(("X",0),("X",1)))]:
            with self.assertRaises(ValueError):
                replay([Receipt(1,C,0),extra])

    def test_official_tables(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript((HOME/"schema.sql").read_text())
            db.executemany("INSERT INTO MasteryCatalog VALUES(?,?,?)",[(r,int(r in NOW),int(r in REQUIRED)) for r in CATALOG])
            freeze_demo(db)
            self.assertEqual(db.execute("SELECT * FROM MasteryProfile ORDER BY szProfileID").fetchall(),
                             [("AI-A",6,6),("AI-B",None,6),("HUMAN",None,None)])
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])

if __name__=="__main__":
    unittest.main(verbosity=2)
