#!/usr/bin/env python3
"""Compile and run the agreement recorder against the production SQLite code.

Reuses the savegame driver's engine stand-ins. Only the state change prefix
of each team setter runs here. The EXE, actual deals and UI need in-game QA.
"""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

import test_sqlite_seed as seed

ROOT = Path(__file__).resolve().parents[1]
DLL = ROOT / 'CvGameCoreDLL'

TEAM = r"""
 struct Flags {
  bool value[MAX_TEAMS];
  Flags() { for(int i=0;i<MAX_TEAMS;i++) value[i]=false; }
  void set(TeamTypes e, bool b) { value[e]=b; }
 } m_abOpenBorders, m_abDefensivePact;
 TeamTypes getID() const;
 bool isOpenBorders(TeamTypes e) const { return m_abOpenBorders.value[e]; }
 bool isDefensivePact(TeamTypes e) const { return m_abDefensivePact.value[e]; }
 bool isFreeTrade(TeamTypes e) const { return isOpenBorders(e); }
 void setOpenBorders(TeamTypes eIndex, bool bNewValue);
 void setDefensivePact(TeamTypes eIndex, bool bNewValue);
"""

CPP = r"""
#include "CvAgreementScope.h"
TeamTypes CvTeam::getID() const { return T(static_cast<int>(this-g_testTeams)); }
static void both(int a, int b, bool pact, bool on)
{
 if(pact) {
  g_testTeams[a].setDefensivePact(T(b),on);
  g_testTeams[b].setDefensivePact(T(a),on);
 } else {
  g_testTeams[a].setOpenBorders(T(b),on);
  g_testTeams[b].setOpenBorders(T(a),on);
 }
}
static void resetGame()
{
 teams(); oldPlayers();
 g_testPlayers[0].m_bHumanDisabled=false;
 g_testPlayers[0].m_bHuman=true;
 g_testPlayers[4].m_bAlive=true;
 g_testPlayers[4].m_bEverAlive=true;
 g_testPlayers[4].m_iCities=1;
 settingsGame();
}
static void transform(int slot, int personality)
{
 g_testPlayers[slot].m_ePersonality=static_cast<LeaderHeadTypes>(personality);
 g_game.recordPersonality(g_testPlayers[slot]);
}
int main()
{
 gameType(GAME_SP_NEW); defaultSettings(); testDatabasePath=ARCHIVE;
 defineInt("SQL_ARCHIVE_WRITE",1); resetGame();
 assert(text("SELECT szSourceKey || ':' || iFromTurn FROM AgreementCoverage")=="NEW_GAME:5");
 meet(0,1); meet(0,3);
 // A meeting, an unreciprocated offer and non-major teams are not treaties.
 g_testTeams[0].setOpenBorders(T(3),true);
 both(0,11,true,true); both(0,10,false,true);
 assert(text("SELECT count(*) FROM Agreement")=="0");
 // Two two-member teams and repeated callbacks from both directions.
 g_testPlayers[3].m_iTeam=0; g_testPlayers[4].m_iTeam=1;
 g_testTeams[3].m_bAlive=g_testTeams[4].m_bAlive=false;
 g_game.m_iTurn=10; g_testTeams[1].setOpenBorders(T(0),true);
 assert(text("SELECT count(*) FROM Agreement")=="0");
 g_testTeams[0].setOpenBorders(T(1),true);
 assert(text("SELECT iTeamA || ':' || iTeamB FROM Agreement")=="0:1");
 int const count=DB.getNumCommandsExecuted();
 g_game.m_iTurn=20;
 for(int i=0;i<4;i++) both(i%2,1-i%2,false,true);
 assert(DB.getNumCommandsExecuted()==count);
 transform(3,2); // non-representative
 assert(text("SELECT count(*) FROM AgreementIdentity")=="1");
 g_game.m_iTurn=25; transform(1,2); transform(1,3);
 assert(text("SELECT iTurn FROM AgreementIdentity ORDER BY iIdentityID")=="10;25;25");
 g_game.m_iTurn=30; both(1,0,true,true);
 Bytes const saved=savegame();
 assert(readSavegame(saved));
 assert(text("SELECT count(*) FROM Agreement")=="2");
 assert(text("SELECT count(*) FROM AgreementIdentity")=="4");
 g_game.m_iTurn=40; g_testTeams[1].m_eLeader=P(4);
 g_game.refreshAgreementIdentities(T(1));
 g_game.refreshAgreementIdentities(T(1));
 assert(text("SELECT count(*) FROM AgreementIdentity")=="6");
 g_game.m_iTurn=60; both(0,1,false,false); both(1,0,false,false);
 assert(text("SELECT iEndTurn-iStartTurn FROM Agreement JOIN AgreementEnd USING(iAgreementID)")=="50");
 assert(text("SELECT szEndKey FROM AgreementEnd")=="UNKNOWN");
 g_game.m_iTurn=80;
 Facts const retired={true,"",-1,1,false,true,false,""};
 finishGame(retired);
 assert(archived("SELECT count(*) FROM AgreementEnd")=="1");
 assert(archived("SELECT count(*) FROM AgreementIdentity")=="6");
 assert(archived("SELECT iEndTurn FROM Game")=="80");
 assert(archived("PRAGMA foreign_key_check").empty());
 Untouched frozen; both(0,1,true,false); assert(frozen.still());
 assert(readSavegame(savegame())); assert(archived("SELECT count(*) FROM Game")=="1");
 // Genuine end/reopening in the same turn, both types, and known causes.
 defineInt("SQL_ARCHIVE_WRITE",0); resetGame();
 { CvAgreementScope vote(CvAgreementScope::VOTE); both(0,1,false,true); }
 both(0,1,false,false); both(1,0,false,true); both(0,1,true,true);
 g_game.endAgreements(T(1),T(0),"WAR"); both(0,1,true,false); both(0,1,false,false);
 atWar(0,1); both(0,1,true,true); both(0,1,true,false); atWar(0,1,false);
 assert(text("SELECT szOriginKey FROM Agreement ORDER BY iAgreementID")=="VOTE;TRANSITION;TRANSITION");
 assert(text("SELECT szEndKey FROM AgreementEnd ORDER BY iAgreementID")=="UNKNOWN;WAR;WAR");
 both(0,1,true,true);
 { CvAgreementScope cascade(CvAgreementScope::WAR_CASCADE);
   { CvAgreementScope nested(CvAgreementScope::VOTE); }
   both(0,1,true,false); }
 both(0,1,true,true);
 { CvAgreementScope v(CvAgreementScope::VASSALAGE); both(1,0,true,false); }
 both(0,1,false,true);
 { CvAgreementScope vote(CvAgreementScope::VOTE); both(1,0,false,false); }
 assert(text("SELECT szEndKey FROM AgreementEnd WHERE iAgreementID>=3 ORDER BY iAgreementID")
        =="WAR_CASCADE;VASSALAGE;VOTE");
 // Absorption: existing survivor pact, treaty inherited from the absorbed
 // team and copied flags on the disappearing team. No phantom starts.
 resetGame(); both(0,1,true,true); both(3,1,false,true);
 { CvAgreementScope copies(CvAgreementScope::COPY);
   both(0,1,false,true); both(3,1,true,true); }
 g_game.endAgreements(T(3),NO_TEAM,"MERGER"); g_testTeams[3].m_bAlive=false;
 g_game.observeAgreements(T(0),"MERGER");
 assert(text("SELECT szOriginKey FROM Agreement ORDER BY iAgreementID")=="TRANSITION;TRANSITION;MERGER");
 g_testTeams[1].m_bAlive=false;
 g_game.endAgreements(T(1),NO_TEAM,"ELIMINATION");
 assert(text("SELECT szEndKey FROM AgreementEnd ORDER BY iAgreementID")=="ELIMINATION;MERGER;ELIMINATION");
 // An initial scenario state is distinct from a later activation.
 teams(); g_testTeams[0].m_abOpenBorders.set(T(1),true);
 g_testTeams[1].m_abOpenBorders.set(T(0),true); settingsGame();
 assert(text("SELECT szOriginKey FROM Agreement")=="SETUP");
 // Load an actual old image. No invented earlier turns or second start.
 oldTeams(); atWar(0,1,false);
 g_testTeams[0].m_abDefensivePact.set(T(1),true);
 g_testTeams[1].m_abDefensivePact.set(T(0),true);
 assert(load(section(imageOfVersion(7),0,0))); g_game.completeDatabase();
 g_game.completeDatabase();
 assert(text("SELECT iFromTurn FROM AgreementCoverage")=="150");
 assert(text("SELECT szOriginKey || ':' || iStartTurn FROM Agreement")=="UPGRADE:150");
 assert(readSavegame(savegame())); g_game.m_iTurn=160; both(1,0,true,false);
 assert(text("SELECT iEndTurn-iStartTurn FROM Agreement JOIN AgreementEnd USING(iAgreementID)")=="10");
 g_game.m_eGameState=GAMESTATE_OVER;
 assert(load(section(endedImageOfVersion(2),0,0))); g_game.completeDatabase();
 assert(text("SELECT count(*) FROM AgreementCoverage")=="0");
 assert(g_iFailedAsserts==0);
 // Force the second write of a start to fail. No orphan may survive.
 resetGame();
 assert(sqlite3_exec(raw(),"CREATE TRIGGER refuse BEFORE INSERT ON AgreementIdentity "
  "BEGIN SELECT RAISE(ABORT,'test'); END;",NULL,NULL,NULL)==SQLITE_OK);
 assert(!SQLAgreementData().start(0,1,"OPEN_BORDERS",6,"TRANSITION",0,1));
 assert(text("SELECT count(*) FROM Agreement")=="0");
 assert(DB.uninit());
 std::cout<<"C++03 agreement transitions, identities, load, ending, rollback and archive passed\n";
}
"""


def build(d):
    flags, names, lib = seed.build(d, prepare_only=True)
    flags = [f for f in flags if f != '-O1'] + ['-Wno-unused-function']
    header = (DLL / 'CvGame.h').read_text()
    start = header.index('void beginAgreementHistory(')
    declarations = header[start:header.index(';', header.index('void endAgreements(', start)) + 1]
    game = (d / 'CvGame.h').read_text()
    game = game.replace('class CvPlayer { public:', 'class CvPlayer { public: bool isMajorCiv() const { return m_bMajor; }')
    game = game.replace('class CvTeam { public:', 'class CvTeam { public:' + TEAM)
    game = game.replace('void beginAgreementHistory(bool) {}', declarations)
    game = game.replace('void refreshAgreementIdentities(TeamTypes) {}', '')
    (d / 'CvGame.h').write_text(game)
    shutil.copy(DLL / 'CvAgreementScope.h', d)
    cpp = (DLL / 'CvGame.cpp').read_text()
    start = cpp.index('void CvGame::registerInDatabase()')
    end = cpp.index('bool CvGame::getPbemTurnSent()', start)
    glue = '''#include "CvGameCoreDLL.h"
#include "CvGame.h"
#include "CvDatabaseManager.h"
#include "CvSeedSnapshot.h"
#include "CvAgreementScope.h"
''' + cpp[start:end]
    team = (DLL / 'CvTeam.cpp').read_text()
    for name in ('OpenBorders', 'DefensivePact'):
        start = team.index('void CvTeam::set' + name + '(')
        end = team.index('\n', team.index('GC.getGame().agreementChanged(', start))
        glue += team[start:end] + ('\n (void)bOldFreeTrade;' if name == 'OpenBorders' else '') + '\n}\n'
    assert team.index('endAgreements(getID(), eTarget, "WAR")') < team.index('pLoopDeal->kill(true, /* advc.130j:')
    assert team.count('CvAgreementScope kCopy(') == 2
    assert 'bLastMemberLives ? "MERGER" : "ELIMINATION"' in team
    assert cpp.count('CvAgreementScope kVoteScope(') == 3
    (d / 'glue.cpp').write_text(glue)
    fixture = (ROOT / 'tests/test_sqlite_savegame.py').read_text()
    standins = fixture.split("TEST=r'''", 1)[1].split('int main(int argc', 1)[0]
    (d / 'test_reads.h').write_text('"SELECT count(*) FROM Game;",\n')
    (d / 'test.cpp').write_text(standins + CPP)
    sources = [str(d / (n + '.cpp')) for n in names + ['glue', 'test']]
    subprocess.run(flags + sources + [lib, '-ldl', '-lpthread', '-o', str(d / 'agreements')], check=True)
    subprocess.run([str(d / 'agreements')], cwd=d, check=True)


def inspect(d):
    sql = (ROOT / 'docs/SQLiteAgreements.sql').read_text()
    queries = [s for s in sql.split(';') if s.strip()]
    assert len(queries) == 3
    with closing(sqlite3.connect(d / 'endings.sqlite')) as db:
        db.row_factory = sqlite3.Row
        assert db.execute('SELECT szRecordHash FROM Game').fetchone()[0] == seed.record_hash(db, 1, 3)
        # Add four small inspection cases besides the recorded game.
        for game, version, source in [(2, 2, None), (3, 3, 'NEW_GAME'), (4, 3, 'UPGRADE'), (5, 3, None)]:
            db.execute("""INSERT INTO Game (iArchiveID, szGameID, szRulesetKey, iStartTurn,
                       iEndTurn, szEndKey, bExtended, iSessions, iGameSchemaVersion, szArchivedUTC)
                       VALUES (?, ?, 'rules', 5, 80, 'RETIRED', 0, 1, 8, 'fixture')""",
                       (game, str(game).zfill(16)))
            if source:
                db.execute('INSERT INTO AgreementCoverage VALUES (?,?,?)',
                           (game, 5 if game == 3 else 55, source))
            seed.seal(db, game, version)
        db.execute('PRAGMA query_only=ON')
        coverage, treaties, slices = (list(db.execute(query)) for query in queries)
        assert [(r['coverage'], r['intervals']) for r in coverage] == [
            ('FROM_SETUP', 2), ('UNAVAILABLE', None), ('FROM_SETUP', 0),
            ('PARTIAL', 0), ('UNAVAILABLE', None)]
        assert [(r['szKindKey'], r['outcome'], r['observedTurns']) for r in treaties] == [
            ('OPEN_BORDERS', 'UNKNOWN', 50), ('DEFENSIVE_PACT', 'ACTIVE_AT_END', 50)]
        assert [(r['leaderB'], r['personalityB'], r['observedTurns']) for r in slices] == [
            ('LEADER_B', 'LEADER_E', 15), ('LEADER_B', 'LEADER_C', 0),
            ('LEADER_B', 'LEADER_D', 15), ('LEADER_E', 'LEADER_E', 20),
            ('LEADER_B', 'LEADER_D', 10), ('LEADER_E', 'LEADER_E', 40)]
        for treaty in treaties:
            assert sum(r['observedTurns'] for r in slices if r['iAgreementID'] == treaty['iAgreementID']) == treaty['observedTurns']
    print('Archive queries passed for full, partial, unavailable and observed-empty histories')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='advciv-agreements-') as td:
        build(Path(td))
        inspect(Path(td))
