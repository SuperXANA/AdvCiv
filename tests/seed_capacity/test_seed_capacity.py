#!/usr/bin/env python3
"""End-to-end synthetic capacity check on a Build B or SeedCapacity checkout.
Usage: python3 test_seed_capacity.py /path/to/AdvCiv
SQLite is built by the upstream driver unless SQLITE_TEST_LIBRARY is supplied.
"""
from pathlib import Path
import hashlib, tempfile, sys, csv, subprocess
import capacity as c

def harness(s,patched,snapshot):
    # Extend the existing C++03 test executable, never the production translation units.
    a=s.TEST
    a=a.replace('WHERE szStateKey = \'SEEDED\' AND iSeedVersion = 1;',
                "WHERE (szStateKey = 'SEEDED' AND iSeedVersion = 1) OR (szStateKey = 'WINS_ONLY' AND iSeedVersion = 2);")
    a=a.replace('const char* const wrong=SQLSeedData::validate(stage);',
                'std::printf("BYTES %d\\n",SQLSeedData::rowBytes(stage)); const char* const wrong=SQLSeedData::validate(stage);')
    marker='SQLSeedData seed;bool const written=seed.publish(stage);assert(written&&seed.queryState()=="SEEDED");'
    pre=r'''
  SQLSeedData seed;
  if(compact) {
    assert(!seed.setInfo("WINS_ONLY",stage.kCounts));
    if(!stage.victories.empty()) {
      Seed::Victory& v=stage.victories[0];const Seed::Victory save=v;
      v.iGamesEnabled=0;assert(!seed.publish(stage));v=save;
      v.iWins=0;v.iWinsUnverified=0;assert(!seed.publish(stage));v=save;
    }
    assert(sqlite3_exec(DB.m_sqlite->m_database,"CREATE TEMP TRIGGER stopseed BEFORE INSERT ON SeedInfo BEGIN SELECT RAISE(ABORT,'forced'); END;",NULL,NULL,NULL)==SQLITE_OK);
    assert(!seed.publish(stage)&&!seed.isRecorded());
    assert(text("SELECT (SELECT count(*) FROM SeedVictory)+(SELECT count(*) FROM SeedLeader)+(SELECT count(*) FROM SeedPair)+(SELECT count(*) FROM SeedLabel)+(SELECT count(*) FROM SeedEnding);")=="0");
    assert(sqlite3_exec(DB.m_sqlite->m_database,"DROP TRIGGER stopseed;",NULL,NULL,NULL)==SQLITE_OK);
  }
  assert(seed.publish(stage)&&seed.queryState()==(compact?"WINS_ONLY":"SEEDED"));
  assert(!seed.publish(stage));'''
    if snapshot:
        a='#include "CvSeedSnapshot.h"\n'+a
        # Same ordered rows on both paths. Compare the section lengths including
        # each outer size field. Use an empty current game for both.
        pre=r"""
  std::vector<unsigned char> history;
  std::string const key=compact ? "WINS_ONLY" : "SEEDED";
  FDataStreamBase current; DB.saveImage(&current);
  assert(Seed::encodeSnapshot(stage,key,history));
  Seed::Stage roundtrip; std::string restoredKey;
  assert(Seed::decodeSnapshot(&history[0],static_cast<int>(history.size()),roundtrip,restoredKey));
  assert(SQLSeedData::validate(roundtrip)==NULL && restoredKey==key && seedText(roundtrip)==seedText(stage));
  for(size_t j=0;j<stage.leaders.size();j++) {
    Seed::Leader const& r=stage.leaders[j];
    assert(roundtrip.findLeader(r.szLeaderKey,r.szPersonalityKey,r.iPlayed)==static_cast<int>(j));
  }
  for(size_t j=0;j<stage.labels.size();j++) {
    Seed::Label const& r=stage.labels[j];
    assert(roundtrip.findLabel(r.szSeries,r.szSeason)==static_cast<int>(j));
  }
  for(size_t j=0;j<stage.pairs.size();j++) {
    Seed::Pair const& r=stage.pairs[j];assert(roundtrip.findPair(r.iLeader,r.iOther)==&roundtrip.pairs[j]);
  }
  for(size_t j=0;j<stage.victories.size();j++) {
    Seed::Victory const& r=stage.victories[j];
    assert(roundtrip.findVictory(r.iLeader,r.iLabel,r.szCivKey,r.szVictoryKey)==&roundtrip.victories[j]);
  }
  std::printf("SECTIONS %d %d\n",static_cast<int>(current.bytes().size()),static_cast<int>(history.size()+4));
""" + pre
    assert marker in a
    a=a.replace(marker,'bool const compact='+('stage.bWinsOnly' if patched else 'false')+';'+pre)
    end=r'''
  FDataStreamBase first; DB.saveImage(&first);
  assert(first.bytes().size()>16); const int lookups=g_iPathLookups;
  testDatabasePath=""; FDataStreamBase in(first.bytes());
  assert(DB.reset()&&DB.loadImage(&in)&&in.left()==0&&seed.isRecorded()&&tablesText()==seedText(stage));
  FDataStreamBase again; DB.saveImage(&again);
  assert(g_iPathLookups==lookups&&again.bytes()==first.bytes());
  std::printf("SAVED %d %s\n",static_cast<int>(first.bytes().size()),compact?"WINS_ONLY":"SEEDED");
'''
    assert a.count('  return 0; }')==1
    s.TEST=a.replace('  return 0; }',end+'  return 0; }')

def make(s,path,profile,count,special=False):
    db=s.new_archive(path)
    db.execute('BEGIN')
    for i,g in reversed(list(enumerate(c.games(profile,count)))):
        h=s.Game('%016x'%(1+i),end=331,series=g.label[0] or None,season=g.label[1] or None,
                 ending=g.end,winner=g.credited[0],victory=g.won,enabled=g.enabled)
        for j,((head,face,played),civ) in enumerate(g.roster):
            h.join(j,head,civ,personality=face)
            h.control(j,0,'AI' if played=='AI' else 'HUMAN')
            if played=='MIXED': h.control(j,150,'AI')
        for a,b in g.contacts: h.meet(a,b)
        if special:
            # A shared team, an unlisted win, a retired game and a victory
            # repeated on two sides of the row-limit transition.
            if i in (0,607):
                h.series='Alt';h.season='Repeat'
                h.winner=0;h.victory=c.V[0]
                if i==607:
                    h.participants[0].update(leader=c.LEAD[0],civ=c.D['civilizations'][c.LEAD[0]][0])
                    h.personalities[0].update(leader=c.LEAD[0],personality=c.LEAD[0])
                h.participants[1]['team']=0
            if i==608: h.victory=c.SCORE
            if i==609: h.ending='RETIRED';h.winner=None;h.victory=None
        h.write(db)
    db.commit();db.close()

def projection(s,txt):
    lines=txt.splitlines()
    rows=[r[:4]+['-1','-1']+r[6:] for r in s.rows_of(txt,'victories') if int(r[6]) or int(r[7])]
    lines[3]='victories '+';'.join(':'.join(r) for r in rows)
    return '\n'.join(lines)

def run(s,d,patched,profile,count,special=False):
    path=d/'fixture.sqlite'
    if path.exists(): path.unlink()
    make(s,path,profile,count,special)
    before=hashlib.sha256(path.read_bytes()).digest()
    args=dict(games=profile.window,scope=profile.scope,series=profile.label(0)[0],season=profile.label(0)[1])
    t,r=c.run(profile,count)
    cmd=[str(d/'test'),str(path),str(s.MOD),s.RULES,'ffffffffffffffff',
         str(profile.window),'10','0','2000','1','0','0','0',
         str(s.SCOPES.index(profile.scope)),args['series'],args['season']]
    raw=subprocess.run(cmd,cwd=d,check=True,stdout=subprocess.PIPE).stdout.decode('utf8')
    assert before==hashlib.sha256(path.read_bytes()).digest()
    prefix='patched' if patched else 'baseline'
    extra=['','','','']
    if raw.startswith('REFUSED '):
        assert (not patched and r['victories']>65536 or not r['compact_fit']) and raw.startswith('REFUSED too large ')
        return [prefix,profile.name,count,'REFUSED','','','','','','']+extra
    first,rest=raw.split('\n',1)
    size=int(first.split()[1])
    if rest.startswith('INVALID'):
        assert not patched and size==r['bytes'] and size>c.CAP and 'too large' in rest
        return [prefix,profile.name,count,'INVALID',size,'','','','','']+extra
    data,last=rest.rstrip().rsplit('\n',1)
    if '\nSECTIONS ' in data:
        data,sections=data.rsplit('\nSECTIONS ',1)
        current,history=map(int,sections.split())
        extra=[current,history,current+history,int(last.split()[1])-current-history]
    _,data=data.split('\n',1)
    _,saved,state=last.split()
    assert state==('WINS_ONLY' if special else r['projected_state'])
    if not special: assert size==r['compact_B' if state=='WINS_ONLY' else 'bytes']
    expected=s.reference(path,**args)
    if state=='WINS_ONLY': expected=projection(s,expected)
    assert data==expected, 'published rows differ from the independent reading'
    vs=s.rows_of(data,'victories')
    good=sum(int(v[6]) for v in vs)
    unverified=sum(int(v[7]) for v in vs)
    if special: assert (good,unverified)==(count,1) and max(int(v[6]) for v in vs)>=2
    return [prefix,profile.name+('_special' if special else ''),count,state,size,saved,len(s.rows_of(data,'pairs')),len(vs),good,unverified]+extra

def main():
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root/'tests'))
    import test_sqlite_seed as s
    patched='bWinsOnly' in (root/'CvGameCoreDLL/CvSeedData.h').read_text()
    harness(s,patched,(root/'CvGameCoreDLL/CvSeedSnapshot.h').exists())
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow('version profile games state estimated_B old_db_B pairs victories wins unverified current_db_B history_B combined_B saved_B'.split())
    with tempfile.TemporaryDirectory(prefix='seed-capacity-') as td:
        d=Path(td)
        s.build(d)
        for count in (489,490,606,607,608):
            writer.writerow(run(s,d,patched,c.CASES[0],count))
        if patched:
            for scope in ['SEASON','SERIES','ALL']:
                p=c.Setup('scope_'+scope,scope=scope)
                writer.writerow(run(s,d,patched,p,610,True))
            writer.writerow(run(s,d,patched,c.Setup('duel_labels',draw='duel',span=1),1025))
            writer.writerow(run(s,d,patched,c.Setup('dense',draw='sample',span=0,control='stress',window=-1),220))
if __name__=='__main__': main()
