#!/usr/bin/env python3
"""XANA: 12-23-2026 The reader of the seed (Claude)

CvDatabaseManager::readSeed sums a new game's history from the cross-save
archive. SQLSeedData::publish constructs fixtures in the old Build B format
so SQLSeedData::readLegacy can recover history from a flag-29 save.

Compiles the production CvDatabaseManager, CvSQLCommand, CvSQLStructs and the
SQLite wrappers as the DLL has them, with the stand-ins of
tests/test_sqlite_net_command.py. Only the Windows path discovery is
replaced, as in the other drivers.

Four answers for the same file have to agree:

- the rows that the DLL's reader stages (a small program prints them),
- the rows in the old tables after SQLSeedData::publish,
- all rows and counts recovered from the old tables by readLegacy, and
- the rows by this file's own reading of the rules, written in Python
  against the archive's tables (reference): another program, another
  language, another shape (one pass over dictionaries, where the DLL keeps
  numbered identities and sorts at the end).

The files are made here, by Python's SQLite, with the tables that
CvArchiveDatabaseSchema.h spells out and with record hashes by the recipe
of the docs, so that the reader's check of each record is part of what is
tested. They are random games (several hundred, with colonies, changed
civilizations, personalities that change, people and AI Auto Play,
contacts, wars of every cause with and without an evaluation, deaths, every
kind of ending, labels), games built by hand for the rules that XANA
settled on December 23, 2026 (who played, short and old games, the vote
with the worked examples of the specification of December 18, 2026, the
victory history beyond the window), and files that a reader must not
trust: a changed cell under an old hash and under a new one, a wrong type,
a reference that leads nowhere, a text of a megabyte, a view and a trigger,
another application's file, WAL, UTF-16, an empty file, no file, a file
that another process holds, and a journal that a dead write has left.

Run from the repository root: python3 tests/test_sqlite_seed.py
SQLITE_TEST_LIBRARY names a prebuilt libsqlite3 of the DLL's version;
SQLITE_TEST_SANITIZE=1 builds with AddressSanitizer and UBSan.
"""
import os, pathlib, random, re, shutil, sqlite3, subprocess, sys, tempfile, time

ROOT=pathlib.Path(__file__).resolve().parents[1]
DLL=ROOT/'CvGameCoreDLL'
MOD=14223
RULES='AdvCiv.types.1'
APPLICATION_ID=1131824961

# ---- the archive's tables, out of the header ----------------------------------------------------
def archive_steps(version):
 text=(DLL/'CvArchiveDatabaseSchema.h').read_text()
 body=re.sub(r'/\*.*?\*/','',text,flags=re.S);body=re.sub(r'//[^\n]*','',body)
 part=body.split('aSteps[] =',1)[1].split('\n\t};',1)[0]
 entries=re.findall(r'\{\s*(\d+),\s*((?:"(?:[^"\\]|\\.)*"\s*)+)\}',part)
 return [''.join(re.findall(r'"((?:[^"\\]|\\.)*)"',m)) for v,m in entries if int(v)==version]
STEPS=archive_steps(1)
assert len(STEPS)==10 and all(s.startswith('CREATE TABLE main.') for s in STEPS)
TABLES=[re.match(r'CREATE TABLE main\.(\w+)',s).group(1) for s in STEPS]
# XANA: 01-01-2027 (Claude) szMatch: the third label, a column of archive version 3. Outside the record hash like the
# other two (the tables of version 1, which the hash lists are of, do not have it).
UNCOVERED=('iArchiveID','szArchivedUTC','szSeries','szSeason','szRecordHash','iRecordHashVersion','szMatch')
# The version of the archive's tables that this DLL makes: the version of the header's last step
ARCHIVE_VERSION=int(re.search(r'^#define SQL_ARCHIVE_SCHEMA_VERSION \((\d+)\)$',(DLL/'CvDatabaseSchema.h').read_text(),re.M).group(1))
assert ARCHIVE_VERSION==3 and [len(archive_steps(v)) for v in range(1,ARCHIVE_VERSION+2)]==[10,2,1,0]

def new_archive(path):
 db=sqlite3.connect(str(path),isolation_level=None)
 db.execute('PRAGMA foreign_keys = ON')
 for s in STEPS: db.execute(s)
 db.execute('PRAGMA application_id = %d'%APPLICATION_ID);db.execute('PRAGMA user_version = 1')
 return db

def upgrade_archive(db,version=None):
 """What the DLL does to a file of archive version 1 in the write of a game: the steps of the later versions, and the
 file's new version. XANA: 01-01-2027 (Claude) version: up to which one (2: the file as the DLL before the Match left
 it); without it, up to this DLL's own, which has the column of the Match."""
 last=ARCHIVE_VERSION if version is None else version
 assert 2<=last<=ARCHIVE_VERSION
 for v in range(2,last+1):
  steps=archive_steps(v)
  assert steps and all(s.startswith('ALTER TABLE main.') for s in steps)
  for s in steps: db.execute(s)
 db.execute('PRAGMA user_version = %d'%last)

def hashed_columns():
 """For each table of archive version 1: the columns that record hash version 1 covers, and the key that orders its rows.
 (Of version 1, whatever a later version of the file has added: the recipe of a hash version does not change.)"""
 db=sqlite3.connect(':memory:');out={}
 for s in STEPS: db.execute(s)
 for table in TABLES:
  info=db.execute('PRAGMA table_info(%s)'%table).fetchall()
  out[table]=([r[1] for r in info if r[1] not in UNCOVERED],[r[1] for r in sorted(info,key=lambda r:r[5]) if r[5]>0 and r[1]!='iArchiveID'])
 db.close();return out
HASHED=hashed_columns()

def record_hash(db,game,version=1):
 """The record hash of a game by the recipe of the docs: 64-bit FNV-1a over the marks V, T, R and one of N, I, S per cell."""
 assert version in (1,2)
 out=bytearray(b'V'+version.to_bytes(4,'big'))
 projections=[(table,*HASHED[table]) for table in TABLES]
 if version==2:
  for table,pk in (('War','iWarID'),('Elimination','iEliminationID')):
   projections.append((table,[pk,'iPersonalitiesBefore'],[pk]))
 for place,(table,covered,key) in enumerate(projections):
  out+=b'T'+bytes([place])
  # (each cell with its type, and a text as the bytes that the file has: a text that is not UTF-8 can be hashed too)
  factory=db.text_factory;db.text_factory=bytes
  try: rows=db.execute('SELECT %s FROM %s WHERE iArchiveID = ?%s'%(', '.join('typeof(%s), %s'%(c,c) for c in covered),table,' ORDER BY '+', '.join(key) if key else ''),(game,)).fetchall()
  finally: db.text_factory=factory
  for row in rows:
   out+=b'R'
   for kind,v in zip(row[0::2],row[1::2]):
    if kind==b'null': out+=b'N'+bytes(4)
    elif kind==b'integer': out+=b'I'+(8).to_bytes(4,'big')+v.to_bytes(8,'big',signed=True)
    elif kind==b'text': out+=b'S'+len(v).to_bytes(4,'big')+v
    else: raise ValueError('a cell that no game writes')
 h=0xcbf29ce484222325
 for b in out: h=((h^b)*0x100000001b3)&0xffffffffffffffff
 return '%016x'%h

def seal(db,game,version=1):
 db.execute('UPDATE Game SET szRecordHash = ?, iRecordHashVersion = ? WHERE iArchiveID = ?',(record_hash(db,game,version),version,game))

# ---- games --------------------------------------------------------------------------------------
LEADERS=['LEADER_A','LEADER_B','LEADER_C','LEADER_D','LEADER_E','LEADER_F','LEADER_\u00c9']
CIVS=['CIVILIZATION_A','CIVILIZATION_B','CIVILIZATION_C','CIVILIZATION_D']
VICTORIES=['VICTORY_CONQUEST','VICTORY_CULTURAL','VICTORY_DIPLOMATIC','VICTORY_DOMINATION','VICTORY_SCORE','VICTORY_SPACE_RACE','VICTORY_TIME']
LABELS=[(None,None),(None,None),('League',None),('League','Season 1'),('League','Season 2'),('Cup','Season 1')]

class Game:
 """One game as rows for the archive's tables. A test fills the lists; write() puts them into a file."""
 def __init__(self,game_id,start=0,end=200,ending='RETIRED',victory=None,winner=None,mod=MOD,rules=RULES,series=None,season=None,enabled=('VICTORY_CONQUEST','VICTORY_SPACE_RACE')):
  self.game_id=game_id;self.start=start;self.end=end;self.ending=ending;self.victory=victory;self.winner=winner
  self.mod=mod;self.rules=rules;self.series=series;self.season=season;self.enabled=list(enabled)
  self.participants=[];self.personalities=[];self.controls=[];self.contacts=[];self.wars=[];self.eliminations=[];self.upgrades=[]
 def join(self,slot,leader,civ='CIVILIZATION_A',turn=None,alive=1,score=100,team=-2,human=0,personality=-1,auto=0):
  """A participant; returns its ID. personality: -1 its leader's key, None no row; team: -2 itself, None no leader on record."""
  pid=len(self.participants);turn=self.start if turn is None else turn
  self.participants.append(dict(id=pid,slot=slot,leader=leader,civ=civ,turn=turn,alive=alive,score=score,team=pid if team==-2 else team,human=human,auto=auto))
  if personality is not None: self.face(pid,leader,leader if personality==-1 else personality,turn)
  return pid
 def face(self,pid,leader,personality,turn):
  self.personalities.append(dict(pid=pid,leader=leader,personality=personality,turn=turn));return len(self.personalities)-1
 def control(self,pid,turn,key): self.controls.append(dict(pid=pid,turn=turn,key=key))
 def meet(self,a,b,turn=10,inherited=0): self.contacts.append(dict(a=min(a,b),b=max(a,b),turn=turn,inherited=inherited))
 def war(self,declarer,target,turn=50,cause='DIRECT',plan='TOTAL',utility=None,target_utility=None,against=-2,base=-2,target_base=-2,faces=-2,end=None,loser=None):
  """A war. against: -2 the target if the war has a value, None no evaluation. base: -2 as the total. faces: -2 the newest rows of the two at that moment."""
  has=utility is not None or target_utility is not None
  if against==-2: against=target if has else None
  if base==-2: base=utility
  if target_base==-2: target_base=target_utility
  newest=lambda pid: max([i for i,r in enumerate(self.personalities) if r['pid']==pid],default=None)
  if faces==-2: faces=(newest(declarer),newest(against)) if against is not None else (None,None)
  self.wars.append(dict(declarer=declarer,target=target,turn=turn,cause=cause,plan=plan,utility=utility,target_utility=target_utility,against=against,
   base=base,target_base=target_base,dface=faces[0],aface=faces[1],end=end,loser=loser))
 def die(self,pid,turn,cause='CONQUERED',taker=None,score=0): self.eliminations.append(dict(pid=pid,turn=turn,cause=cause,taker=taker,score=score))
 def write(self,db,sealed=True):
  cur=db.execute('INSERT INTO Game (szGameID, szRulesetKey, iStartTurn, iEndTurn, szEndKey, szVictoryKey, bExtended, iSessions, iModID, szModName, szSeries, szSeason, '
   'iMajorCivsAtStart, iGameSchemaVersion, szArchivedUTC) VALUES (?, ?, ?, ?, ?, ?, 0, 1, ?, ?, ?, ?, ?, 5, ?)',
   (self.game_id,self.rules,self.start,self.end,self.ending,self.victory,self.mod,'Test Mod' if self.mod is not None else None,self.series,self.season,len(self.participants),'2026-12-23 12:00:00'))
  g=cur.lastrowid
  for i,k in enumerate(self.enabled): db.execute('INSERT INTO GameVictory (iArchiveID, iVictoryID, szVictoryKey) VALUES (?, ?, ?)',(g,i,k))
  for u in self.upgrades: db.execute('INSERT INTO SchemaUpgrade (iArchiveID, iToVersion, iFromVersion, iTurn) VALUES (?, ?, ?, ?)',(g,u[1],u[0],u[2]))
  db.execute('PRAGMA defer_foreign_keys = ON') if False else None
  for p in self.participants:
   db.execute('INSERT INTO Participant (iArchiveID, iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iGeneration, iTurnJoined, szLeaderName, szCivName, iScore, bAlive, iTeamLeaderParticipantID, bAutoPlay) '
    'VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, NULL, ?)',(g,p['id'],p['slot'],p['leader'],p['civ'],p['human'],p['turn'],'Name of '+p['leader'],'Name of '+p['civ'],p['score'],p['alive'],p['auto']))
  for p in self.participants:
   if p['team'] is not None: db.execute('UPDATE Participant SET iTeamLeaderParticipantID = ? WHERE iArchiveID = ? AND iParticipantID = ?',(p['team'],g,p['id']))
  if self.winner is not None: db.execute('UPDATE Game SET iWinnerParticipantID = ? WHERE iArchiveID = ?',(self.winner,g))
  for i,r in enumerate(self.personalities):
   db.execute('INSERT INTO ParticipantPersonality (iArchiveID, iPersonalityID, iParticipantID, iTurn, iWarsBefore, szLeaderKey, szPersonalityKey) VALUES (?, ?, ?, ?, 0, ?, ?)',(g,i,r['pid'],r['turn'],r['leader'],r['personality']))
  for i,r in enumerate(self.controls):
   db.execute('INSERT INTO ParticipantControl (iArchiveID, iControlID, iParticipantID, iTurn, iWarsBefore, szControlKey) VALUES (?, ?, ?, ?, 0, ?)',(g,i,r['pid'],r['turn'],r['key']))
  for r in self.contacts:
   db.execute('INSERT INTO Contact (iArchiveID, iParticipantID, iOtherParticipantID, iTurn, bInheritedWar) VALUES (?, ?, ?, ?, ?)',(g,r['a'],r['b'],r['turn'],r['inherited']))
  for i,w in enumerate(self.wars):
   db.execute('INSERT INTO War (iArchiveID, iWarID, iDeclarerParticipantID, iTargetParticipantID, iStartTurn, szCauseKey, szWarPlanKey, iDeclarerUtility, iTargetUtility, iEndTurn, szEndKey, iLoserParticipantID, '
    'iAgainstParticipantID, iDeclarerBaseUtility, iTargetBaseUtility, iDeclarerPersonalityID, iAgainstPersonalityID) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
    (g,i,w['declarer'],w['target'],w['turn'],w['cause'],w['plan'],w['utility'],w['target_utility'],None if w['end'] is None else w['turn']+5,w['end'],w['loser'],
     w['against'],w['base'],w['target_base'],w['dface'],w['aface']))
  for i,x in enumerate(self.eliminations):
   db.execute('INSERT INTO Elimination (iArchiveID, iEliminationID, iParticipantID, iTurn, szCauseKey, iTakerParticipantID, iScore, bConfirmed) VALUES (?, ?, ?, ?, ?, ?, ?, 1)',(g,i,x['pid'],x['turn'],x['cause'],x['taker'],x['score']))
  if sealed: seal(db,g)
  return g

def random_game(rng,number,plain=False):
 """A game such as the DLL records, with whatever the rules have a case for. plain: every participant is the AI's from
 the first turn to the last and has the personality of its own leader head, and the game is of the mod and the ruleset:
 a game in which a leader key says all that a row of the seed is about."""
 start=rng.choice([0,0,0,40]);length=rng.choice([1,5,10,11,12,60,150,300,301,420])
 series,season=rng.choice(LABELS)
 enabled=rng.sample(VICTORIES,rng.randint(1,5))
 g=Game('%016x'%(0xabc0000000000000+number),start=start,end=start+length,ending='RETIRED',series=series,season=season,enabled=enabled,
  mod=MOD if plain else rng.choice([MOD]*8+[MOD+1,None]),rules=RULES if plain else rng.choice([RULES]*9+['Other.types.9']))
 n=rng.randint(2,7);end=g.end
 human=None if plain else rng.choice([None,0,0,1])
 for slot in range(n):
  leader=rng.choice(LEADERS);how=0.0 if plain else rng.random()
  personality=-1 if how<0.7 else (rng.choice(LEADERS) if how<0.9 else None)
  pid=g.join(slot,leader,rng.choice(CIVS),alive=1,score=rng.randint(0,5000),human=1 if slot==human else 0,personality=personality)
  if slot==human:
   # Who plays the human's slot: a person throughout, AI Auto Play throughout, or changes at random turns
   style=rng.choice(['person','auto','mixed','late'])
   if style=='person': g.control(pid,start,'HUMAN')
   elif style=='auto': g.control(pid,start,'HUMAN');g.control(pid,min(end,start+rng.choice([0,1])),'AUTOPLAY');g.control(pid,end,'HUMAN')
   elif style=='late': g.control(pid,start,'AUTOPLAY');g.control(pid,start+length//2,'HUMAN')
   else:
    turn=start;key='HUMAN'
    for _ in range(rng.randint(1,5)):
     g.control(pid,turn,key);turn=min(end,turn+rng.randint(0,max(1,length//3)));key='AUTOPLAY' if key=='HUMAN' else 'HUMAN'
 # A personality that changes, a leader head that changes with it
 for _ in range(0 if plain else rng.randint(0,2)):
  pid=rng.randrange(n);g.face(pid,rng.choice([g.participants[pid]['leader'],rng.choice(LEADERS)]),rng.choice(LEADERS+[None]),rng.randint(start,end))
 dead=set()
 # Deaths; a colony or another holder in a dead one's slot; a civilization changed in place (no death, a new row in the slot)
 for _ in range(rng.randint(0,3)):
  living=[p for p in g.participants if p['alive'] and not p.get('superseded')]
  if len(living)<3: break
  victim=rng.choice(living);turn=rng.randint(start,end);what=rng.random()
  if what<0.55:
   taker=rng.choice([p['id'] for p in living if p is not victim]+[None]);cause=rng.choice(['CONQUERED','CONQUERED','CEDED','OTHER'])
   g.die(victim['id'],turn,cause,taker if cause!='OTHER' else None,rng.randint(0,900));victim['alive']=0;victim['score']=0;victim['team']=None;dead.add(victim['id'])
   if rng.random()<0.3:   # brought back, and dead again or alive at the end
    if rng.random()<0.5: g.die(victim['id'],min(end,turn+rng.randint(0,20)),'OTHER',None,5)
    else: victim['alive']=1;victim['score']=rng.randint(1,500);victim['team']=victim['id']
   elif rng.random()<0.5:   # its slot gets a new holder
    g.join(victim['slot'],rng.choice(LEADERS),rng.choice(CIVS),turn=min(end,turn+rng.randint(0,30)),score=rng.randint(0,3000))
  else:   # a changed civilization: superseded, never eliminated
   victim['alive']=0;victim['score']=0;victim['team']=None;victim['superseded']=True
   g.join(victim['slot'],victim['leader'],rng.choice(CIVS),turn=turn,score=rng.randint(0,3000),human=victim['human'])
 ids=[p['id'] for p in g.participants]
 pairs=[(a,b) for a in ids for b in ids if a<b]
 for a,b in rng.sample(pairs,rng.randint(0,len(pairs))): g.meet(a,b,rng.randint(start,end),1 if rng.random()<0.08 else 0)
 for _ in range(rng.randint(0,8)):
  a,b=rng.sample(ids,2);cause=rng.choice(['DIRECT','DIRECT','DIRECT','HIRED','EVENT','QUEUED','FOLLOWER']);plan=rng.choice(['LIMITED','TOTAL','TOTAL','DOGPILE','ATTACKED'])
  weighed=cause in ('DIRECT','HIRED','EVENT') and rng.random()<0.8
  utility=rng.choice([None,rng.randint(-200,200)]) if weighed else None
  target_utility=rng.randint(-500,100) if weighed else None
  against=-2
  if weighed and rng.random()<0.25: against=rng.choice([i for i in ids if i!=a])   # the target's master
  faces=-2
  if weighed and rng.random()<0.15: faces=(None,None)
  ending=rng.choice([None,'PEACE','PEACE','CAPITULATION','ELIMINATION','MERGED'])
  loser=rng.choice([a,b]) if ending in ('CAPITULATION','ELIMINATION') else None
  g.war(a,b,rng.randint(start,end),cause,plan,utility,target_utility,against=against,faces=faces,end=ending,loser=loser,
   base=-2 if rng.random()<0.8 else (None if utility is None else utility-7))
 # A personality that changes after the wars: their evaluations then name rows that are no longer the newest
 for _ in range(0 if plain else rng.randint(0,2)):
  pid=rng.choice(ids);g.face(pid,rng.choice([g.participants[pid]['leader'],rng.choice(LEADERS)]),rng.choice(LEADERS+[None]),rng.randint(start,end))
 alive=[p for p in g.participants if p['alive']]
 # Teams: now and then a living participant follows another one's lead
 if len(alive)>=3 and rng.random()<0.3:
  lead,member=rng.sample(alive,2);member['team']=lead['id']
 how=rng.random()
 if how<0.55 and alive:
  winner=rng.choice(alive);leader=winner['team'] if winner['team'] is not None else winner['id']
  g.ending='VICTORY';g.winner=leader;g.victory=rng.choice(enabled+enabled+[rng.choice(VICTORIES)])
 elif how<0.7: g.ending=rng.choice(['TIME','DEFEAT'])
 if rng.random()<0.12: g.upgrades.append((rng.choice([3,3,4] if plain else [1,2,3,3,4]),5,rng.randint(start,end)))
 return g

# ---- this file's own reading of the rules -------------------------------------------------------
KINDS=['AI','PLAYER','MIXED']
LEADER_COLUMNS=['iAppearances','iWins','iEliminations','iConquests','iScoreSum','iScoreCount','iTurnsPlayer','iTurnsAI','iDeclaredDirect','iDeclaredHired','iDeclaredOther',
 'iReceivedDirect','iReceivedHired','iReceivedOther','iWarsWon','iWarsLost','iDeclarerUtilitySum','iDeclarerUtilityCount','iDeclarerBaseSum','iDeclarerBaseCount',
 'iTargetUtilitySum','iTargetUtilityCount','iTargetBaseSum','iTargetBaseCount']
PAIR_COLUMNS=['iGamesTogether','iGamesMet','iWarsDirect','iWarsHired','iWarsOther','iCapitulations','iConquests','iVoteSum','iVoteCount',
 'iDeclarerUtilitySum','iDeclarerUtilityCount','iDeclarerBaseSum','iDeclarerBaseCount','iTargetUtilitySum','iTargetUtilityCount','iTargetBaseSum','iTargetBaseCount']
def key_bytes(text): return text.encode('utf-8')

SCOPES=['SEASON','SERIES','ALL']
def reference(path,mod=MOD,rules=RULES,own='ffffffffffffffff',games=10,min_turns=10,accept=None,cap=5000,series='',season='',scope='ALL'):
 """The seed of a file as the rules of December 23, 2026 give it; None for a file without any table of a game.
 accept: the games that pass the checks, if the caller knows better than the record hash does (a changed file).
 cap: no more games than this are looked at, the newest first.
 series, season, scope: the new game's own labels ('': none) and how far the window goes by them. The tests of the rules
 that were there before the scope ask for every game (ALL); the DLL's own default is SEASON."""
 db=sqlite3.connect('file:%s?mode=ro'%path,uri=True)
 db.row_factory=sqlite3.Row
 if scope not in SCOPES: scope='SEASON'   # (a number that is no scope: the narrowest)
 counts=dict(asked=games,min=min_turns,seen=0,history=0,used=0,changed=0,short=0,old=0,scope=SCOPES.index(scope),outside=0)
 leaders={};pairs={};linked=set();victories={};endings={}
 L=lambda who: leaders.setdefault(who,dict.fromkeys(LEADER_COLUMNS,0))
 P=lambda a,b: pairs.setdefault((a,b),dict.fromkeys(PAIR_COLUMNS,0))
 def link(a,b): linked.add((a,b));linked.add((b,a))
 candidates=[r[0] for r in db.execute("SELECT iArchiveID FROM Game WHERE iModID = ? AND szRulesetKey = ? AND szGameID <> ? ORDER BY iArchiveID DESC",(mod,rules,own))]
 counts['beyond']=max(0,len(candidates)-cap)
 for g in candidates[:cap]:
  counts['seen']+=1
  game=db.execute('SELECT * FROM Game WHERE iArchiveID = ?',(g,)).fetchone()
  if min_turns>0 and game['iEndTurn']-game['iStartTurn']<=min_turns: counts['short']+=1;continue
  if db.execute('SELECT count(*) FROM SchemaUpgrade WHERE iArchiveID = ? AND iFromVersion < 3',(g,)).fetchone()[0]: counts['old']+=1;continue
  intact=(record_hash(db,g,game['iRecordHashVersion'])==game['szRecordHash']) if accept is None else (g in accept)
  if not intact: counts['changed']+=1;continue
  # The window is of the games with the new game's labels, as far as the scope says; no label is equal only to no label
  labels=(game['szSeries'] or '',game['szSeason'] or '')
  inside=scope=='ALL' or (labels[0]==series and (scope=='SERIES' or labels[1]==season))
  counts['outside']+=0 if inside else 1
  window=inside and (games<0 or counts['used']<games)
  counts['history']+=1;counts['used']+=1 if window else 0
  people=[dict(r) for r in db.execute('SELECT * FROM Participant WHERE iArchiveID = ? ORDER BY iParticipantID',(g,))]
  faces=[dict(r) for r in db.execute('SELECT * FROM ParticipantPersonality WHERE iArchiveID = ? ORDER BY iPersonalityID',(g,))]
  controls=[dict(r) for r in db.execute('SELECT * FROM ParticipantControl WHERE iArchiveID = ? ORDER BY iControlID',(g,))]
  deaths=[dict(r) for r in db.execute('SELECT * FROM Elimination WHERE iArchiveID = ? ORDER BY iEliminationID',(g,))]
  end=game['iEndTurn']
  for p in people:
   pid=p['iParticipantID']
   stop=end
   mine=[x['iTurn'] for x in deaths if x['iParticipantID']==pid]
   if not p['bAlive'] and mine: stop=min(stop,mine[-1])
   later=[q['iTurnJoined'] for q in people if q['iPlayerID']==p['iPlayerID'] and q['iParticipantID']>pid]
   if later: stop=min(stop,later[0])
   stop=max(stop,p['iTurnJoined']);turns=stop-p['iTurnJoined']
   rows=[c for c in controls if c['iParticipantID']==pid]
   clamp=lambda t: min(max(t,p['iTurnJoined']),stop)
   by_person=sum(max(0,(clamp(rows[i+1]['iTurn']) if i+1<len(rows) else stop)-clamp(c['iTurn'])) for i,c in enumerate(rows) if c['szControlKey']=='HUMAN')
   by_person=min(by_person,turns)
   if turns<=0: kind=1 if rows and rows[-1]['szControlKey']=='HUMAN' else 0
   else: kind=1 if 10*by_person>=9*turns else (0 if 10*by_person<=turns else 2)
   own_faces=[f for f in faces if f['iParticipantID']==pid]
   p['kind']=kind;p['turns']=turns;p['by_person']=by_person
   p['who']=((own_faces[-1]['szLeaderKey'] or p['szLeaderKey']),(own_faces[-1]['szPersonalityKey'] or ''),kind) if own_faces else (p['szLeaderKey'],'',kind)
   p['won']=game['iWinnerParticipantID'] is not None and (pid==game['iWinnerParticipantID'] or (p['iTeamLeaderParticipantID']==game['iWinnerParticipantID'] and p['bAlive']==1))
  def at_war(pid,face):
   p=people[pid]
   if face is None or faces[face]['iParticipantID']!=pid: return p['who']
   return ((faces[face]['szLeaderKey'] or p['szLeaderKey']),(faces[face]['szPersonalityKey'] or ''),p['kind'])
  def at_defeat(event,winner,victim,legacy):
   if game['iRecordHashVersion']==1 or event['iPersonalitiesBefore'] is None: return legacy
   # Scan only the prefix recorded at the event. New rows can belong to
   # either side or to unrelated participants, even on that same turn.
   before=event['iPersonalitiesBefore']
   then={f['iParticipantID']:f for f in faces[:before]}
   for pid in (winner,victim):
    if pid not in then or not then[pid]['szLeaderKey'] or not then[pid]['szPersonalityKey']: return None
   pair=tuple((then[pid]['szLeaderKey'],then[pid]['szPersonalityKey'],people[pid]['kind']) for pid in (winner,victim))
   for person in pair: L(person)
   return pair
  # The victory history
  label=(game['szSeries'] or '',game['szSeason'] or '')
  enabled=[];[enabled.append(r[0]) for r in db.execute('SELECT szVictoryKey FROM GameVictory WHERE iArchiveID = ? ORDER BY iVictoryID',(g,)) if r[0] not in enabled]
  listed=game['szVictoryKey'] is not None and game['szVictoryKey'] in enabled
  for who,civ in sorted(set((p['who'],p['szCivKey']) for p in people)):
   won=any(p['won'] for p in people if (p['who'],p['szCivKey'])==(who,civ))
   L(who)
   for k in enabled:
    row=victories.setdefault((who,label,civ,k),[0,0,0,0]);row[0]+=1;row[1]+=1 if game['szEndKey']=='RETIRED' else 0;row[2]+=1 if won and listed and k==game['szVictoryKey'] else 0
   if won and not listed and game['szVictoryKey'] is not None: victories.setdefault((who,label,civ,game['szVictoryKey']),[0,0,0,0])[3]+=1
  if not window: continue
  endings[game['szEndKey']]=endings.get(game['szEndKey'],0)+1
  for p in people:
   row=L(p['who']);row['iAppearances']+=1;row['iWins']+=1 if p['won'] else 0
   if p['bAlive']==1: row['iScoreSum']+=p['iScore'];row['iScoreCount']+=1
   row['iTurnsPlayer']+=p['by_person'];row['iTurnsAI']+=p['turns']-p['by_person']
  for a in people:
   for b in people:
    if a is not b: P(a['who'],b['who'])
  together=set((a['who'],b['who']) for a in people for b in people if a is not b)
  for pair in together: P(*pair)['iGamesTogether']+=1
  met=set();fought=set();met_who=set()
  for c in db.execute('SELECT * FROM Contact WHERE iArchiveID = ?',(g,)):
   a,b=c['iParticipantID'],c['iOtherParticipantID'];met.add((a,b))
   if c['bInheritedWar']: fought.add((a,b))
   met_who.add((people[a]['who'],people[b]['who']));met_who.add((people[b]['who'],people[a]['who']))
  for pair in met_who: P(*pair)['iGamesMet']+=1;link(*pair)
  for x in deaths:
   who=people[x['iParticipantID']]['who'];L(who)['iEliminations']+=1
   if x['szCauseKey']=='CONQUERED' and x['iTakerParticipantID'] is not None:
    taker=x['iTakerParticipantID']
    pair=at_defeat(x,taker,x['iParticipantID'],(people[taker]['who'],who))
    if pair: L(pair[0])['iConquests']+=1;P(*pair)['iConquests']+=1;link(*pair)
  scored={}
  for w in db.execute('SELECT * FROM War WHERE iArchiveID = ? ORDER BY iWarID',(g,)):
   a,b=w['iDeclarerParticipantID'],w['iTargetParticipantID']
   declarer=at_war(a,w['iDeclarerPersonalityID']);target=at_war(b,w['iAgainstPersonalityID']) if w['iAgainstParticipantID']==b else people[b]['who']
   cause={'DIRECT':'Direct','HIRED':'Hired'}.get(w['szCauseKey'],'Other')
   fought.add((min(a,b),max(a,b)))
   L(declarer)['iDeclared'+cause]+=1;L(target)['iReceived'+cause]+=1;P(declarer,target)['iWars'+cause]+=1;link(declarer,target)
   for column,name in (('iDeclarerUtility','iDeclarerUtility'),('iDeclarerBaseUtility','iDeclarerBase')):
    if w[column] is not None: L(declarer)[name+'Sum']+=w[column];L(declarer)[name+'Count']+=1
   if w['iAgainstParticipantID'] is not None:
    c=w['iAgainstParticipantID'];against=at_war(c,w['iAgainstPersonalityID']);fought.add((min(a,c),max(a,c)))
    for column,name in (('iDeclarerUtility','iDeclarerUtility'),('iDeclarerBaseUtility','iDeclarerBase')):
     if w[column] is not None: P(declarer,against)[name+'Sum']+=w[column];P(declarer,against)[name+'Count']+=1;link(declarer,against)
    for column,name in (('iTargetUtility','iTargetUtility'),('iTargetBaseUtility','iTargetBase')):
     if w[column] is not None:
      L(against)[name+'Sum']+=w[column];L(against)[name+'Count']+=1;P(declarer,against)[name+'Sum']+=w[column];P(declarer,against)[name+'Count']+=1;link(declarer,against)
    if w['szCauseKey']=='DIRECT' and w['szWarPlanKey'] in ('LIMITED','TOTAL') and w['iDeclarerBaseUtility'] is not None and people[a]['kind']==0:
     scored.setdefault((declarer,against),[]).append(w['iDeclarerBaseUtility'])
   if w['iLoserParticipantID'] is not None:
    declarer_lost=w['iLoserParticipantID']==a
    loser=declarer if declarer_lost else (target if w['iLoserParticipantID']==b else people[w['iLoserParticipantID']]['who']);winner=target if declarer_lost else declarer
    L(loser)['iWarsLost']+=1;L(winner)['iWarsWon']+=1
    if w['szEndKey']=='CAPITULATION':
     pair=at_defeat(w,b if declarer_lost else a,w['iLoserParticipantID'],(winner,loser))
     if pair: P(*pair)['iCapitulations']+=1;link(*pair)
  peaceful=set()
  for a,b in met:
   if (a,b) in fought: continue
   if people[a]['kind']==0: peaceful.add((people[a]['who'],people[b]['who']))
   if people[b]['kind']==0: peaceful.add((people[b]['who'],people[a]['who']))
  for pair,values in scored.items():
   total=sum(values);mean=min(50,(2*abs(total)+len(values))//(2*len(values)))
   P(*pair)['iVoteSum']+=-mean if total<0 else mean;P(*pair)['iVoteCount']+=1;link(*pair);peaceful.discard(pair)
  for pair in peaceful: P(*pair)['iVoteCount']+=1;link(*pair)
 db.close()
 order=sorted(leaders,key=lambda w:(key_bytes(w[0]),key_bytes(w[1]),w[2]))
 place={w:i for i,w in enumerate(order)}
 labels=sorted(set(k[1] for k in victories),key=lambda l:(key_bytes(l[0]),key_bytes(l[1])))
 label_place={l:i for i,l in enumerate(labels)}
 text='labels '+';'.join('%d:%s:%s'%(i,l[0] or '-',l[1] or '-') for i,l in enumerate(labels))
 text+='\nleaders '+';'.join(':'.join([str(i),w[0],w[1] or '-',KINDS[w[2]]]+[str(leaders[w][c]) for c in LEADER_COLUMNS]) for i,w in enumerate(order))
 rows=sorted((place[a],place[b],P(a,b)) for (a,b) in linked)   # (both orders, the one that nothing is known of with nothing but 0)
 text+='\npairs '+';'.join(':'.join([str(a),str(b)]+[str(v[c]) for c in PAIR_COLUMNS]) for a,b,v in rows)
 rows=sorted(((place[w],label_place[l],key_bytes(civ),key_bytes(k)),civ,k,v) for (w,l,civ,k),v in victories.items())
 text+='\nvictories '+';'.join(':'.join([str(key[0]),str(key[1]),civ,k]+[str(n) for n in v]) for key,civ,k,v in rows)
 text+='\nendings '+';'.join('%s:%d'%(k,endings[k]) for k in sorted(endings,key=key_bytes))
 text+='\ncounts asked=%(asked)d min=%(min)d seen=%(seen)d history=%(history)d used=%(used)d changed=%(changed)d short=%(short)d old=%(old)d beyond=%(beyond)d scope=%(scope)d outside=%(outside)d'%counts
 return text

# ---- the program that asks the DLL's code -------------------------------------------------------
TEST=r'''
#include "CvGameCoreDLL.h"
#include "CvGame.h"
#define private public
#include "CvDatabaseManager.h"
#include "SQLiteConnection.h"
#undef private
#include "CvDatabaseFwd.h"
#include "CvSQLStructs.h"
#include "CvSeedData.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <iostream>
#include <sstream>
CvDatabaseManager g_database; TestGlobals GC; CvString testDatabasePath(":memory:"); unsigned long g_ulTestThread=1;
void GetSystemTimeAsFileTime(FILETIME* pTime) { pTime->dwLowDateTime=0; pTime->dwHighDateTime=0; }
int g_iPathLookups=0,g_iPathFolders=0;
static CvGame g_game; CvGame& TestGlobals::getGame()const { return g_game; }
FakeDLL g_fakeDLL; FakeDLL* gDLL=&g_fakeDLL;
int g_iFailedAsserts=0;
std::vector<CvPlayer> g_testPlayers;
// The reader's limits, for the build whose limits are variables (see build() in the test driver)
int g_iSeedCandidates=0,g_iSeedProgressCalls=0;sqlite3_int64 g_iSeedWork=0;
static std::string num(int n) { std::ostringstream o;o<<n;return o.str(); }
// The rows of a seed as text: the lists of CvSeedData.h, in their order
static std::string seedText(Seed::Stage const& s)
{ static const char* const played[]={"AI","PLAYER","MIXED"};
  std::string t="labels ";
  for(size_t i=0;i<s.labels.size();i++) t+=(i?";":"")+num(static_cast<int>(i))+":"+(s.labels[i].szSeries.empty()?"-":s.labels[i].szSeries)+":"+(s.labels[i].szSeason.empty()?"-":s.labels[i].szSeason);
  t+="\nleaders ";
  for(size_t i=0;i<s.leaders.size();i++)
  { assert(s.leaders[i].iPlayed>=0&&s.leaders[i].iPlayed<3);
    t+=(i?";":"")+num(static_cast<int>(i))+":"+s.leaders[i].szLeaderKey+":"+(s.leaders[i].szPersonalityKey.empty()?"-":s.leaders[i].szPersonalityKey)+":"+played[s.leaders[i].iPlayed];
    for(int j=0;j<Seed::NUM_LEADER_VALUES;j++) t+=":"+num(s.leaders[i].aiValue[j]); }
  t+="\npairs ";
  for(size_t i=0;i<s.pairs.size();i++) { t+=(i?";":"")+num(s.pairs[i].iLeader)+":"+num(s.pairs[i].iOther); for(int j=0;j<Seed::NUM_PAIR_VALUES;j++) t+=":"+num(s.pairs[i].aiValue[j]); }
  t+="\nvictories ";
  for(size_t i=0;i<s.victories.size();i++) { Seed::Victory const& v=s.victories[i];
    t+=(i?";":"")+num(v.iLeader)+":"+num(v.iLabel)+":"+v.szCivKey+":"+v.szVictoryKey+":"+num(v.iGamesEnabled)+":"+num(v.iGamesRetired)+":"+num(v.iWins)+":"+num(v.iWinsUnverified); }
  t+="\nendings ";
  for(size_t i=0;i<s.endings.size();i++) t+=(i?";":"")+s.endings[i].szEndKey+":"+num(s.endings[i].iGames);
  Seed::Counts const& c=s.kCounts;
  return t+"\ncounts asked="+num(c.iGamesAsked)+" min="+num(c.iMinTurns)+" seen="+num(c.iGamesSeen)+" history="+num(c.iGamesInHistory)+" used="+num(c.iGamesUsed)+" changed="+num(c.iGamesChanged)
    +" short="+num(c.iGamesShort)+" old="+num(c.iGamesOld)+" beyond="+num(c.iGamesBeyond)+" scope="+num(c.iScope)+" outside="+num(c.iGamesOutside); }
static bool textOf(const char* sql,std::string& out)
{ sqlite3_stmt* s=NULL;out.clear();if(sqlite3_prepare_v2(DB.m_sqlite->m_database,sql,-1,&s,NULL)!=SQLITE_OK) { sqlite3_finalize(s);return false; }
  bool first=true;int rc;
  while((rc=sqlite3_step(s))==SQLITE_ROW) { const unsigned char* t=sqlite3_column_text(s,0);if(!first) out+=";";first=false;out+=(t==NULL?"":reinterpret_cast<const char*>(t)); }
  sqlite3_finalize(s);return rc==SQLITE_DONE; }
static std::string text(const std::string& sql) { std::string s;bool ok=textOf(sql.c_str(),s);assert(ok);return s; }
// The same out of the game's tables, once the rows have been written
static std::string tablesText()
{ static const char* const leaderColumns[]={@LEADER_COLUMNS@};static const char* const pairColumns[]={@PAIR_COLUMNS@};
  std::string leaders="SELECT iSeedLeaderID || ':' || szLeaderKey || ':' || ifnull(szPersonalityKey, '-') || ':' || szPlayedKey",pairs="SELECT iSeedLeaderID || ':' || iOtherSeedLeaderID";
  for(int i=0;i<Seed::NUM_LEADER_VALUES;i++) leaders+=std::string(" || ':' || ")+leaderColumns[i];
  for(int i=0;i<Seed::NUM_PAIR_VALUES;i++) pairs+=std::string(" || ':' || ")+pairColumns[i];
  return "labels "+text("SELECT iSeedLabelID || ':' || ifnull(szSeries, '-') || ':' || ifnull(szSeason, '-') FROM SeedLabel ORDER BY iSeedLabelID;")
    +"\nleaders "+text(leaders+" FROM SeedLeader ORDER BY iSeedLeaderID;")+"\npairs "+text(pairs+" FROM SeedPair ORDER BY iSeedLeaderID, iOtherSeedLeaderID;")
    +"\nvictories "+text("SELECT iSeedLeaderID || ':' || iSeedLabelID || ':' || szCivKey || ':' || szVictoryKey || ':' || iGamesEnabled || ':' || iGamesRetired || ':' || iWins || ':' || iWinsUnverified "
      "FROM SeedVictory ORDER BY iSeedLeaderID, iSeedLabelID, szCivKey, szVictoryKey;")
    +"\nendings "+text("SELECT szEndKey || ':' || iGames FROM SeedEnding ORDER BY szEndKey;")
    +"\ncounts "+text("SELECT 'asked=' || iGamesAsked || ' min=' || iMinTurns || ' seen=' || iGamesSeen || ' history=' || iGamesInHistory || ' used=' || iGamesUsed || ' changed=' || iGamesChanged "
      "|| ' short=' || iGamesShort || ' old=' || iGamesOld || ' beyond=' || iGamesBeyond || ' scope=' || CASE szScopeKey WHEN 'SEASON' THEN 0 WHEN 'SERIES' THEN 1 WHEN 'ALL' THEN 2 END "
      "|| ' outside=' || iGamesOutside FROM SeedInfo WHERE szStateKey = 'SEEDED' AND iSeedVersion = 1;"); }
// Exercise the legacy reader even when there is no external archive.
static void legacyStates()
{ SQLSeedData seed;Seed::Stage loaded;std::string state("STALE");
  assert(DB.reset()&&seed.readLegacy(loaded,state)&&state.empty()&&seedText(loaded)==seedText(Seed::Stage()));
  // The same defaults as a schema-5 SeedInfo after the schema-6 upgrade.
  assert(DB.exec("INSERT INTO SeedInfo(iSingleton,szStateKey,iSeedVersion,iGamesAsked,iMinTurns) VALUES(1,'SEEDED',1,-1,10);"));
  assert(seed.readLegacy(loaded,state)&&state=="SEEDED"&&!loaded.bWinsOnly&&loaded.kCounts.iGamesAsked==-1);
  assert(loaded.kCounts.iScope==Seed::SCOPE_ALL&&loaded.kCounts.iGamesOutside==0);
  const char* states[]={"OFF","REFUSED","FAILED","NO_FILE","EMPTY"};
  Seed::Counts counts;counts.iScope=Seed::SCOPE_SERIES;counts.iGamesOutside=123;counts.iGamesAsked=11;
  for(size_t i=0;i<sizeof(states)/sizeof(states[0]);i++)
  { assert(DB.reset()&&seed.setInfo(states[i],counts));
    assert(seed.readLegacy(loaded,state)&&state==states[i]&&loaded.kCounts.iGamesOutside==123&&
      loaded.kCounts.iScope==Seed::SCOPE_SERIES&&loaded.kCounts.iGamesAsked==11); }
  Seed::Stage compact;compact.bWinsOnly=true;compact.kCounts=counts;compact.labels.push_back(Seed::Label());
  Seed::Leader person;person.szLeaderKey="LEADER_ONE";person.iPlayed=Seed::PLAYED_MIXED;
  compact.leaders.push_back(person);
  Seed::Victory victory;victory.iLeader=0;victory.iLabel=0;victory.szCivKey="CIVILIZATION_ONE";victory.szVictoryKey="VICTORY_TIME";
  victory.iGamesEnabled=-1;victory.iGamesRetired=-1;victory.iWins=7;victory.iWinsUnverified=6;
  compact.victories.push_back(victory);
  assert(DB.reset()&&seed.publish(compact));
  FDataStreamBase out;DB.saveImage(&out);FDataStreamBase in(out.bytes());
  assert(DB.reset()&&DB.loadImage(&in)&&in.left()==0);
  assert(seed.readLegacy(loaded,state)&&state=="WINS_ONLY"&&loaded.bWinsOnly&&seedText(loaded)==seedText(compact));
  // Failed reads must leave the caller's complete previous summary intact.
  const char* bad[]={
    "UPDATE SeedInfo SET iSeedVersion=1;",
    "UPDATE SeedInfo SET szStateKey='UNKNOWN', iSeedVersion=1;",
    "UPDATE SeedInfo SET szScopeKey='UNKNOWN';",
    "UPDATE SeedInfo SET iGamesUsed=2147483648;",
    "UPDATE SeedLeader SET szPlayedKey='UNKNOWN';",
    "INSERT INTO SeedLabel(iSeedLabelID,szSeason) VALUES (2,'gap');",
    "UPDATE SeedVictory SET iGamesEnabled=7;",
    "UPDATE SeedVictory SET szVictoryKey=CAST(X'410042' AS TEXT);",
    "UPDATE SeedVictory SET szVictoryKey=CAST(X'80' AS TEXT);",
    "UPDATE SeedVictory SET szVictoryKey=printf('%0128d',1);",
    "UPDATE SeedInfo SET szStateKey='OFF', iSeedVersion=1;",
    "DELETE FROM SeedInfo;"
  };
  for(size_t i=0;i<sizeof(bad)/sizeof(bad[0]);i++)
  { assert(DB.exec("BEGIN;")&&DB.exec(bad[i]));
    std::string sentinel("unchanged");Seed::Stage previous=compact;previous.victories[0].iWins=99;
    std::string const before=seedText(previous);
    assert(!seed.readLegacy(previous,sentinel)&&sentinel=="unchanged"&&previous.bWinsOnly&&seedText(previous)==before);
    assert(DB.exec("ROLLBACK;")); }
  assert(DB.reset()&&seed.readLegacy(loaded,state)&&state.empty()&&!loaded.bWinsOnly&&seedText(loaded)==seedText(Seed::Stage()));
  assert(g_iPathLookups==0&&g_iPathFolders==0);
}
// read FILE MOD RULES OWN GAMES MINTURNS WRITABLE BUSY TIMES CANDIDATES WORK CALLS SCOPE SERIES SEASON: what the reader makes
// of a file, and what the game's tables hold of it. (CANDIDATES, WORK and CALLS are read by the build whose limits are variables.)
int main(int argc,char** argv)
{ if(argc==2&&std::string(argv[1])=="--legacy") { legacyStates();return 0; }
  if(argc!=16) return 2;
  testDatabasePath=argv[1];
  Seed::Request request;request.iModID=std::atoi(argv[2]);request.szRulesetKey=argv[3];request.szGameID=argv[4];request.iGames=std::atoi(argv[5]);
  request.iMinTurns=std::atoi(argv[6]);request.bWritable=(std::atoi(argv[7])!=0);request.iBusyMilliseconds=std::atoi(argv[8]);
  int const times=std::atoi(argv[9]);
  g_iSeedCandidates=std::atoi(argv[10]);g_iSeedWork=std::atoi(argv[11]);g_iSeedProgressCalls=std::atoi(argv[12]);
  request.iScope=std::atoi(argv[13]);request.szSeries=argv[14];request.szSeason=argv[15];
  bool ok=DB.reset()&&DB.isValid();assert(ok);
  std::string const image(text("SELECT count(*) FROM sqlite_schema;"));
  Seed::Stage stage;const char* reason=NULL;CvDatabaseManager::SeedRead read=CvDatabaseManager::SEED_REFUSED;
  std::clock_t const start=std::clock();
  for(int i=0;i<times;i++) read=DB.readSeed(request,stage,reason);
  double const took=static_cast<double>(std::clock()-start)/CLOCKS_PER_SEC/times;
  assert(g_iPathLookups==times&&g_iPathFolders==0);                                    // the path is asked for once a call, and never with its folders
  assert((read==CvDatabaseManager::SEED_REFUSED)==(reason!=NULL));
  assert(stage.kCounts.iGamesAsked==request.iGames&&stage.kCounts.iMinTurns==request.iMinTurns);
  assert(stage.kCounts.iScope==((request.iScope==Seed::SCOPE_SERIES||request.iScope==Seed::SCOPE_ALL)?request.iScope:Seed::SCOPE_SEASON));   // XANA: 12-23-2026 (Claude) what was asked, whatever came of it
  // The reader has written nothing on the game's connection
  assert(DB.getNumCommandsExecuted()==0&&text("SELECT count(*) FROM SeedInfo;")=="0"&&text("SELECT count(*) FROM sqlite_schema;")==image);
  if(read==CvDatabaseManager::SEED_NO_FILE) { assert(seedText(stage)==seedText(Seed::Stage()).replace(seedText(Seed::Stage()).find("counts"),std::string::npos,seedText(stage).substr(seedText(stage).find("counts"))));std::printf("NO_FILE\n");return 0; }
  if(read==CvDatabaseManager::SEED_REFUSED)
  { // Never a part of a seed, and the numbers of a refusal are those that were asked
    assert(stage.labels.empty()&&stage.leaders.empty()&&stage.pairs.empty()&&stage.victories.empty()&&stage.endings.empty()&&stage.kCounts.iGamesSeen==0&&std::strlen(reason)<=12);
    std::printf("REFUSED %s %d\n",reason,DB.m_iNotedError);return 0; }
  assert(DB.m_iNotedError==0);
  const char* const wrong=SQLSeedData::validate(stage);
  if(wrong!=NULL) { std::printf("INVALID %s\n",wrong);return 0; }
  std::printf("READ %.6f\n%s\n",took,seedText(stage).c_str());
  // And written: the tables hold the same
  SQLSeedData seed;bool const written=seed.publish(stage);assert(written&&seed.queryState()=="SEEDED");
  if(tablesText()!=seedText(stage)) { std::printf("TABLES DIFFER\n%s\n",tablesText().c_str());return 1; }
  Seed::Stage restored;std::string state;
  int const commands=DB.getNumCommandsExecuted(),changes=sqlite3_total_changes(DB.m_sqlite->m_database);
  assert(seed.readLegacy(restored,state)&&state==seed.queryState()&&restored.bWinsOnly==stage.bWinsOnly&&seedText(restored)==seedText(stage));
  assert(DB.getNumCommandsExecuted()==commands&&sqlite3_total_changes(DB.m_sqlite->m_database)==changes&&g_iPathLookups==times&&g_iPathFolders==0);
  assert(text("PRAGMA integrity_check;")=="ok"&&text("PRAGMA foreign_key_check;").empty());
  return 0; }
'''

def need(ok,message):
 if not ok: raise AssertionError(message)

def build(d):
 net=(ROOT/'tests/test_sqlite_net_command.py').read_text()
 part=lambda name: re.search(r"^%s=r'''(.*?)^'''"%name,net,re.S|re.M).group(1)
 names=['SQLiteConnection','SQLiteStatement','SQLiteTransaction','CvDatabaseManager','CvSQLCommand','CvSQLStructs']
 for n in names:
  for ext in ['h','cpp']: shutil.copy(DLL/(n+'.'+ext),d)
 for n in ['CvDatabaseFwd.h','CvDatabaseSchema.h','CvGameDatabaseSchema.h','CvArchiveDatabaseSchema.h','SQLiteValue.h','CvDatabaseQuery.h','CvSeedData.h','CvSeedSnapshot.h']: shutil.copy(DLL/n,d)
 (d/'sqlite').mkdir();shutil.copy(DLL/'sqlite/sqlite3.h',d/'sqlite')
 manager=d/'CvDatabaseManager.cpp';s=manager.read_text()
 s=s[:s.index('static CvString toUTF8(CvWString const& szWide)')]+'''extern CvString testDatabasePath; extern int g_iPathLookups, g_iPathFolders; CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool bMakeFolder) { g_iPathLookups++; if (bMakeFolder) g_iPathFolders++; szFailure = (testDatabasePath.empty() ? "folder 2, error 5" : ""); return testDatabasePath; }\n'''
 manager.write_text(s)
 (d/'CvGameCoreDLL.h').write_text(part('STUB'));(d/'CvGame.h').write_text(part('GAME_H'));(d/'CvMessageControl.h').write_text(part('CONTROL_H'))
 quote=lambda names: ','.join('"%s"'%n for n in names)
 (d/'test.cpp').write_text(TEST.replace('@LEADER_COLUMNS@',quote(LEADER_COLUMNS)).replace('@PAIR_COLUMNS@',quote(PAIR_COLUMNS)))
 # A second manager whose three limits on the reader's work are variables, so that a test can reach them with a small
 # file. Nothing else differs; every other test runs the manager as the DLL has it.
 limits=s;LIMITS={'const int MAX_SEED_CANDIDATES = 5000;':'#define MAX_SEED_CANDIDATES g_iSeedCandidates','const sqlite3_int64 MAX_SEED_WORK = 20000000;':'#define MAX_SEED_WORK g_iSeedWork',
  'const int MAX_SEED_PROGRESS_CALLS = 100000;':'#define MAX_SEED_PROGRESS_CALLS g_iSeedProgressCalls'}
 for const,define in LIMITS.items():
  need(limits.count(const)==1,'the limit "%s" is not in CvDatabaseManager.cpp'%const);limits=limits.replace(const,define)
 (d/'ManagerLimits.cpp').write_text('#include "sqlite/sqlite3.h"\nextern int g_iSeedCandidates, g_iSeedProgressCalls; extern sqlite3_int64 g_iSeedWork;\n#line 1 "CvDatabaseManager.cpp (limits)"\n'+limits)
 lib=os.environ.get('SQLITE_TEST_LIBRARY')
 if not lib:
  manifest=(DLL/'BuildSQLite/Makefile.sqlite').read_text()
  sources=re.findall(r'\$\(SQLITE_OBJ_DIR\)\\([a-zA-Z0-9_]+)\.obj',manifest.split('sqlite_dll:',1)[0])
  sources=list(dict.fromkeys(sources));assert len(sources)==87
  objects=[]
  for name in sources:
   obj=d/(name+'.o');objects.append(str(obj))
   subprocess.run(['gcc','-std=c89','-w','-DSQLITE_CORE','-DSQLITE_THREADSAFE=0','-DSQLITE_ENABLE_DESERIALIZE','-DSQLITE_OMIT_LOAD_EXTENSION',
                   '-DSQLITE_DISABLE_INTRINSIC=1','-DSQLITE_HAVE_C99_MATH_FUNCS=0','-I',str(DLL/'sqlite'),'-c',str(DLL/'sqlite'/(name+'.c')),'-o',str(obj)],check=True)
  lib=str(d/'libsqlite3_3550.a');subprocess.run(['ar','rcs',lib]+objects,check=True)
 flags=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra','-Wno-unknown-pragmas','-Wno-long-long','-g','-I',str(d)]
 if os.environ.get('SQLITE_TEST_SANITIZE'): flags[1:1]=['-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer']
 else: flags[1:1]=['-O1']
 units=names+['ManagerLimits','test']
 running=[subprocess.Popen(flags+['-c',str(d/(n+'.cpp')),'-o',str(d/(n+'.o'))]) for n in units]
 need(all(p.wait()==0 for p in running),'a file of the DLL does not compile')
 for manager,out in (('CvDatabaseManager','test'),('ManagerLimits','test_limits')):
  subprocess.run(flags+[str(d/(n+'.o')) for n in names if n!='CvDatabaseManager']+[str(d/(manager+'.o')),str(d/'test.o'),lib,'-ldl','-lpthread','-o',str(d/out)],check=True)
 # The limits as the DLL has them, for the tests that leave one or two of them alone
 return tuple(int(re.search(r' = (\d+);',const).group(1)) for const in LIMITS)

def ask(d,path,mod=MOD,rules=RULES,own='ffffffffffffffff',games=10,min_turns=10,writable=1,busy=2000,times=1,limits=None,series='',season='',scope='ALL'):
 """What the DLL's reader says of a file: ('READ', rows, seconds), ('NO_FILE',), ('REFUSED', reason, code) or ('INVALID', word).
 limits: (candidates, work, calls of the progress handler) for the build whose limits are variables.
 scope: a word of SCOPES, or a number for one that is none."""
 run=subprocess.run([str(d/('test' if limits is None else 'test_limits')),str(path),str(mod),rules,own,str(games),str(min_turns),str(writable),str(busy),str(times)]+[str(n) for n in (limits or (0,0,0))]
  +[str(SCOPES.index(scope) if scope in SCOPES else scope),series,season],cwd=d,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 out=run.stdout.decode('utf-8','replace')
 need(run.returncode==0,'the reader\'s program ended with %d for %s:\n%s\n%s'%(run.returncode,path,out[-3000:],run.stderr.decode('utf-8','replace')[-3000:]))
 first,_,rest=out.partition('\n')
 words=first.split(' ')
 if words[0]=='READ': return ('READ',rest.rstrip('\n'),float(words[1]))
 if words[0]=='REFUSED': return ('REFUSED',' '.join(words[1:-1]),int(words[-1]))
 return tuple(words)

def same(d,path,what,accept=None,**request):
 """The reader's rows for a file are this file's own; returns them."""
 got=ask(d,path,**request)
 want=reference(path,accept=accept,**{k:v for k,v in request.items() if k in ('mod','rules','own','games','min_turns','series','season','scope')})
 if got[0]!='READ' or got[1]!=want:
  lines=got[1].split('\n') if got[0]=='READ' else [repr(got)]
  for a,b in zip(lines,want.split('\n')):
   if a!=b:
    xa,xb=a.split(';'),b.split(';')
    for i,(ra,rb) in enumerate(zip(xa,xb)):
     if ra!=rb: raise AssertionError('%s (%s): row %d of "%s"\n the reader: %s\n the rules:  %s'%(what,path,i,a.split(' ')[0],ra,rb))
    raise AssertionError('%s (%s): "%s" has %d rows for the reader and %d by the rules\n%s\n%s'%(what,path,a.split(' ')[0],len(xa),len(xb),a[:600],b[:600]))
  raise AssertionError('%s (%s): %r'%(what,path,got[:1]))
 return got[1]

def rows_of(text,name):
 line=[l for l in text.split('\n') if l.startswith(name+' ')][0][len(name)+1:]
 return [r.split(':') for r in line.split(';')] if line else []
def counts_of(text): return dict((k,int(v)) for k,v in (w.split('=') for w in text.split('\n')[-1].split(' ')[1:]))

# ---- the cases ----------------------------------------------------------------------------------
def by_hand(d):
 """Games built for one rule each, with the numbers worked out here."""
 # Who played: the turns of a person against the turns of the participant. 200 turns each; the tenths are 20 and 180.
 path=d/'kinds.sqlite';db=new_archive(path)
 spans=[('all by a person',[(0,'HUMAN')],'PLAYER',200),('all on Auto Play',[(0,'HUMAN'),(0,'AUTOPLAY'),(200,'HUMAN')],'AI',0),('180 of 200',[(0,'HUMAN'),(180,'AUTOPLAY')],'PLAYER',180),
  ('179 of 200',[(0,'HUMAN'),(179,'AUTOPLAY')],'MIXED',179),('21 of 200',[(0,'HUMAN'),(21,'AUTOPLAY')],'MIXED',21),('20 of 200',[(0,'HUMAN'),(20,'AUTOPLAY')],'AI',20),
  ('2 of 200, off at the end',[(0,'HUMAN'),(1,'AUTOPLAY'),(100,'HUMAN'),(100,'AUTOPLAY'),(199,'HUMAN')],'AI',2),('no row at all',[],'AI',0),
  ('rows before its time and after it',[(0,'AUTOPLAY'),(5,'HUMAN'),(900,'AUTOPLAY')],'PLAYER',195)]
 for i,(what,rows,kind,turns) in enumerate(spans):
  g=Game('%016x'%i,end=200);a=g.join(0,'LEADER_%s'%'ABCDEFGHI'[i],human=1);g.join(1,'LEADER_Z')
  for turn,key in rows: g.control(a,turn,key)
  g.write(db)
 db.close()
 text=same(d,path,'who played',games=-1)
 for i,(what,rows,kind,turns) in enumerate(spans):
  row=[r for r in rows_of(text,'leaders') if r[1]=='LEADER_%s'%'ABCDEFGHI'[i]]
  need(len(row)==1 and row[0][3]==kind and row[0][4+6]==str(turns) and row[0][4+7]==str(200-turns),'who played, %s: %r'%(what,row))
 # A participant that dies, one that is superseded by a changed civilization, one that joins late, one without a turn
 path=d/'times.sqlite';db=new_archive(path)
 g=Game('00000000000000aa',end=100)
 a=g.join(0,'LEADER_A',human=1);g.control(a,0,'HUMAN');g.die(a,40,'CONQUERED',None);g.participants[a]['alive']=0   # a person, dead on turn 40: 40 of 40
 b=g.join(1,'LEADER_B',human=0);g.participants[b]['alive']=0                                                      # its civilization changed on turn 30: 30 turns, then
 c=g.join(1,'LEADER_B','CIVILIZATION_B',turn=30)                                                                  # 70 turns under the new one
 e=g.join(2,'LEADER_C',turn=100,human=1);g.control(e,100,'HUMAN')                                                 # joined on the last turn, a person's: no turn, PLAYER
 f=g.join(3,'LEADER_D',turn=100)                                                                                  # the same, the AI's
 g.write(db);db.close()
 text=same(d,path,'the turns of a participant',games=-1)
 want={'LEADER_A':('PLAYER','40','0'),'LEADER_B':('AI','0','100'),'LEADER_C':('PLAYER','0','0'),'LEADER_D':('AI','0','0')}
 for r in rows_of(text,'leaders'): need((r[3],r[10],r[11])==want[r[1]],'the turns of %s: %r'%(r[1],r))
 # Two thousand million turns, and control rows that change hands at a thousand million and again later: the sums are
 # those of whole numbers that do not overflow (the sanitized run would say).
 path=d/'long.sqlite';db=new_archive(path)
 g=Game('00000000000000ab',end=2000000000);a=g.join(0,'LEADER_A',human=1);g.join(1,'LEADER_B')
 for turn,key in ((0,'HUMAN'),(1000000000,'AUTOPLAY'),(1000000000,'HUMAN'),(1000000000,'AUTOPLAY'),(1500000000,'HUMAN'),(2000000000,'AUTOPLAY')): g.control(a,turn,key)
 g.write(db);db.close()
 text=same(d,path,'a game of two thousand million turns',games=-1)
 need([r[3:4]+r[10:12] for r in rows_of(text,'leaders')]==[['MIXED','1500000000','500000000'],['AI','0','2000000000']],'the turns of a very long game: %s'%text)
 # Short and old games, other mods, the game's own record, and the window
 path=d/'window.sqlite';db=new_archive(path)
 def plain(number,**how):
  g=Game('%016x'%number,**how);g.join(0,'LEADER_A');g.join(1,'LEADER_B');return g
 plain(1,end=300,ending='VICTORY',victory='VICTORY_SPACE_RACE',winner=0).write(db)      # 1: old enough to drop out of a window of 3, with a win
 plain(2,end=10).write(db)                                                              # 2: ten turns
 plain(3,end=11).write(db)                                                              # 3: eleven
 plain(4,start=40,end=50).write(db)                                                     # 4: ten turns from a later start
 g=plain(5);g.upgrades.append((2,5,90));g.write(db)                                     # 5: began under version 2
 g=plain(6);g.upgrades.append((3,5,90));g.write(db)                                     # 6: began under version 3: counts
 plain(7,mod=MOD+1).write(db);plain(8,rules='Other.types.9').write(db);plain(9,mod=None).write(db)   # 7 to 9: not this mod's
 plain(10).write(db)                                                                    # 10
 own=plain(11);own.write(db)                                                            # 11: the game that asks
 db.close()
 text=same(d,path,'the window',games=3,own=own.game_id)
 need(counts_of(text)==dict(asked=3,min=10,seen=7,history=4,used=3,changed=0,short=2,old=1,beyond=0,scope=2,outside=0),'the window: %r'%counts_of(text))
 need(rows_of(text,'endings')==[['RETIRED','3']] and [r[4] for r in rows_of(text,'leaders')]==['3','3'],'the window of three: %s'%text)
 need([r[2:] for r in rows_of(text,'victories')]==[['CIVILIZATION_A','VICTORY_CONQUEST','4','3','0','0'],['CIVILIZATION_A','VICTORY_SPACE_RACE','4','3','1','0'],
  ['CIVILIZATION_A','VICTORY_CONQUEST','4','3','0','0'],['CIVILIZATION_A','VICTORY_SPACE_RACE','4','3','0','0']],'the victory history beyond the window: %s'%text)
 for games,min_turns,want in ((-1,10,(7,4,4,2,1)),(1,10,(7,4,1,2,1)),(1000,0,(7,6,6,0,1)),(-1,11,(7,3,3,3,1)),(-1,300,(7,0,0,7,0)),(2,9,(7,6,2,0,1))):
  c=counts_of(same(d,path,'the window with %d and %d'%(games,min_turns),games=games,min_turns=min_turns,own=own.game_id))
  need((c['seen'],c['history'],c['used'],c['short'],c['old'])==want,'games=%d min=%d: %r'%(games,min_turns,c))
 need(counts_of(same(d,path,'without the game\'s own ID',games=-1))['seen']==8,'the game that asks is among the others unless it is named')
 need(counts_of(same(d,path,'another mod',mod=MOD+1,games=-1))['history']==1 and counts_of(same(d,path,'another ruleset',rules='Other.types.9',games=-1))['history']==1,'the other mod and ruleset')
 need(counts_of(same(d,path,'a mod without games',mod=5,games=-1))['seen']==0,'a mod that the file does not have')
 # The vote: the examples of the specification of December 18, 2026, and each case of the rule
 def duel(db,number,utilities,**how):
  """A game of LEADER_A (the AI's) and LEADER_B that met; A declares a scored war on B for each value."""
  g=Game('%016x'%number);a=g.join(0,'LEADER_A');b=g.join(1,'LEADER_B');g.meet(a,b)
  for u in utilities: g.war(a,b,utility=u,target_utility=-10,plan=how.get('plan','TOTAL'),cause=how.get('cause','DIRECT'))
  return g,a,b
 def vote(path,games=-1):
  row=[r for r in rows_of(same(d,path,'the vote',games=games),'pairs') if (r[0],r[1])==('0','1')]
  return (int(row[0][2+7]),int(row[0][2+8])) if row else None
 cases=[('four games of +40',[[40],[40],[40],[40]],(160,4)),('one +40 and three at peace',[[40],[],[],[]],(40,4)),('two +40 and two -40',[[40],[40],[-40],[-40]],(0,4)),
  ('the mean of 10 and 15, a half away from zero',[[10,15]],(13,1)),('of -10 and -15',[[-10,-15]],(-13,1)),('of 1, 1 and 2',[[1,1,2]],(1,1)),
  ('limited to 50',[[120,90]],(50,1)),('and to -50',[[-500]],(-50,1)),('a mean of 0 is a vote',[[5,-5]],(0,1))]
 for i,(what,games,want) in enumerate(cases):
  path=d/('vote%d.sqlite'%i);db=new_archive(path)
  for j,utilities in enumerate(games): duel(db,j,utilities)[0].write(db)
  db.close();need(vote(path)==want,'the vote, %s: %r'%(what,vote(path)))
 # What gives no vote, and what gives none of its own
 path=d/'novote.sqlite';db=new_archive(path)
 g,a,b=duel(db,1,[]);g.wars=[];g.war(a,b,cause='HIRED',utility=30,target_utility=-5);g.write(db)                    # 1: at war, hired: no vote of A
 g,a,b=duel(db,2,[]);g.war(a,b,cause='DIRECT',plan='DOGPILE',utility=30,target_utility=-5);g.write(db)              # 2: a declaration of its own, but joining a war
 g,a,b=duel(db,3,[]);g.war(b,a,cause='DIRECT',utility=None,target_utility=None);g.write(db)                         # 3: B declared; A fought without a declaration
 g,a,b=duel(db,4,[]);g.contacts=[];g.write(db)                                                                      # 4: never met
 g,a,b=duel(db,5,[]);g.contacts[0]['inherited']=1;g.write(db)                                                       # 5: an inherited war is not peace
 g,a,b=duel(db,6,[]);g.war(a,b,cause='DIRECT',plan='TOTAL',utility=None,target_utility=-5);g.write(db)              # 6: a person's kind of row: no value of its own
 db.close();need(vote(path)==(0,0),'no vote of A in six games: %r'%(vote(path),))
 path=d/'voters.sqlite';db=new_archive(path)
 g,a,b=duel(db,1,[40]);g.participants[a]['human']=1;g.control(a,0,'HUMAN');g.write(db)                              # a person declares: no vote, whatever the row says
 g,a,b=duel(db,2,[]);g.participants[a]['human']=1;g.control(a,0,'HUMAN');g.write(db)                                # a person at peace: none either
 db.close()
 text=same(d,path,'a person does not vote',games=-1)
 need(all(r[9]==r[10]=='0' for r in rows_of(text,'pairs') if rows_of(text,'leaders')[int(r[0])][1:4]==['LEADER_A','LEADER_A','PLAYER']) and
  [r[2+8] for r in rows_of(text,'pairs') if rows_of(text,'leaders')[int(r[0])][1]=='LEADER_B']==['1'],'a person does not vote, the AI beside it does: %s'%text)
 # A declaration on a vassal is scored against its master: A on C, weighed against B
 path=d/'master.sqlite';db=new_archive(path)
 g=Game('0000000000000001');a=g.join(0,'LEADER_A');b=g.join(1,'LEADER_B');c=g.join(2,'LEADER_C');g.meet(a,b);g.meet(a,c);g.meet(b,c)
 g.war(a,c,utility=29,target_utility=-29,against=b);g.war(a,b,cause='FOLLOWER',plan='DOGPILE');g.write(db);db.close()
 text=same(d,path,'a vassal as the target',games=-1);pairs={(r[0],r[1]):r for r in rows_of(text,'pairs')}
 need(pairs[('0','1')][2+7:2+9]==['29','1'] and pairs[('0','2')][2+7:2+9]==['0','0'] and pairs[('0','2')][2+2]=='1' and pairs[('0','1')][2+4]=='1'
  and pairs[('0','1')][2+9:2+13]==['29','1','29','1'] and pairs[('0','1')][2+13:]==['-29','1','-29','1'] and pairs[('1','2')][2+8]=='1' and pairs[('2','0')][2+8]=='0','a vassal as the target: %s'%text)
 # A personality that changes: the war counts under the row that its evaluation names, the rest under the newest
 path=d/'faces.sqlite';db=new_archive(path)
 g=Game('0000000000000002');a=g.join(0,'LEADER_A');b=g.join(1,'LEADER_B');g.meet(a,b);g.war(a,b,utility=20,target_utility=-20)
 g.face(a,'LEADER_A','LEADER_C',80);g.war(a,b,turn=90,utility=6,target_utility=-6);g.write(db);db.close()
 text=same(d,path,'a personality that changes',games=-1);who=[r[1:4] for r in rows_of(text,'leaders')]
 need(who==[['LEADER_A','LEADER_A','AI'],['LEADER_A','LEADER_C','AI'],['LEADER_B','LEADER_B','AI']],'the two faces of A: %r'%who)
 rows=rows_of(text,'leaders');pairs={(r[0],r[1]):r for r in rows_of(text,'pairs')}
 need(rows[0][4]=='0' and rows[0][4+8]=='1' and rows[1][4]=='1' and rows[1][4+8]=='1' and pairs[('0','2')][2+7:2+9]==['20','1'] and pairs[('1','2')][2+7:2+9]==['6','1']
  and pairs[('0','2')][2]=='0' and pairs[('1','2')][2]=='1' and pairs[('2','0')][2:]==['0']*17,'the war of the earlier face: %s'%text)
 # The target of a war too counts under the row that the evaluation names
 path=d/'faces2.sqlite';db=new_archive(path)
 g=Game('0000000000000004');a=g.join(0,'LEADER_A');b=g.join(1,'LEADER_B');g.meet(a,b);g.war(a,b,utility=20,target_utility=-7);g.face(b,'LEADER_B','LEADER_D',80);g.write(db);db.close()
 text=same(d,path,'the target changes its personality',games=-1);rows=rows_of(text,'leaders');pairs={(r[0],r[1]):r for r in rows_of(text,'pairs')}
 need([r[1:5] for r in rows]==[['LEADER_A','LEADER_A','AI','1'],['LEADER_B','LEADER_B','AI','0'],['LEADER_B','LEADER_D','AI','1']] and rows[1][4+11]=='1' and rows[1][4+20:]==['-7','1','-7','1'] and rows[2][4+11]=='0'
  and pairs[('0','1')][2:]==['0','0','1','0','0','0','0','20','1','20','1','20','1','-7','1','-7','1'] and pairs[('0','2')][2:4]==['1','1'] and pairs[('0','2')][2+8]=='0' and pairs[('2','0')][2+8]=='0'
  and ('1','0') in pairs and pairs[('1','0')][2:]==['0']*17,'the target\'s earlier face: %s'%text)
 # How wars end, and deaths: who won, who lost, who capitulated to whom, who took whose last city
 path=d/'ends.sqlite';db=new_archive(path)
 g=Game('0000000000000005');a=g.join(0,'LEADER_A');b=g.join(1,'LEADER_B');c=g.join(2,'LEADER_C',alive=0,score=0,team=None);e=g.join(3,'LEADER_D',alive=0,score=0,team=None)
 g.war(a,b,end='CAPITULATION',loser=b)                 # B capitulates to A, who declared
 g.war(b,a,turn=80,end='CAPITULATION',loser=b)         # B declares and capitulates
 g.war(a,c,end='ELIMINATION',loser=c);g.die(c,70,'CONQUERED',a)    # C is conquered by A
 g.war(a,e,cause='HIRED',end='PEACE')                  # peace: nobody lost
 g.die(e,90,'CEDED',b)                                 # E cedes its last city to B: a death, no conquest
 g.die(e,95,'CONQUERED',None)                          # (and once more after a return, by barbarians: nobody is named)
 g.write(db);db.close()
 text=same(d,path,'the endings of wars',games=-1);rows={r[1]:r[4:] for r in rows_of(text,'leaders')};pairs={(r[0],r[1]):r[2:] for r in rows_of(text,'pairs')}
 # (columns of a leader row: 2 eliminations, 3 conquests, 8 to 10 declared, 11 to 13 received, 14 won, 15 lost)
 need(rows['LEADER_A'][2:4]==['0','1'] and rows['LEADER_A'][8:16]==['2','1','0','1','0','0','3','0'] and rows['LEADER_B'][2:4]==['0','0'] and rows['LEADER_B'][8:16]==['1','0','0','1','0','0','0','2']
  and rows['LEADER_C'][2:4]==['1','0'] and rows['LEADER_C'][14:16]==['0','1'] and rows['LEADER_D'][2:4]==['2','0'] and rows['LEADER_D'][11:16]==['0','1','0','0','0'],'who won and who lost: %s'%text)
 need(pairs[('0','1')][:7]==['1','0','1','0','0','2','0'] and pairs[('1','0')][:7]==['1','0','1','0','0','0','0'] and pairs[('0','2')][:7]==['1','0','1','0','0','0','1'] and pairs[('0','3')][:7]==['1','0','0','1','0','0','0']
  and ('1','3') not in pairs and ('2','3') not in pairs and pairs[('2','0')]==['1']+['0']*16,'who capitulated to whom, who conquered whom: %s'%text)
 # Victories: enabled, retired, won; a team; a victory that the game did not list; apart by labels and civilization
 path=d/'victories.sqlite';db=new_archive(path)
 def league(number,ending,victory=None,winner=None,series='League',season='Season 1',enabled=('VICTORY_CONQUEST','VICTORY_SPACE_RACE'),civ='CIVILIZATION_A'):
  g=Game('%016x'%number,ending=ending,victory=victory,winner=winner,series=series,season=season,enabled=enabled)
  g.join(0,'LEADER_A',civ);g.join(1,'LEADER_B','CIVILIZATION_B',team=0);g.join(2,'LEADER_C','CIVILIZATION_C',team=0,alive=0);g.join(3,'LEADER_D','CIVILIZATION_D');return g
 league(1,'VICTORY','VICTORY_SPACE_RACE',0).write(db)                                 # A wins, with B in its team; C, dead, has no share
 league(2,'VICTORY','VICTORY_SPACE_RACE',0).write(db)                                 # again
 league(3,'RETIRED').write(db)
 league(4,'VICTORY','VICTORY_TIME',3).write(db)                                       # D wins by a victory that was not listed
 league(5,'VICTORY','VICTORY_CONQUEST',0,season='Season 2').write(db)                 # another season
 league(6,'VICTORY','VICTORY_CONQUEST',0,series=None,season=None,civ='CIVILIZATION_D',enabled=('VICTORY_CONQUEST',)).write(db)   # no labels, another civilization
 db.close()
 text=same(d,path,'the victories',games=2)
 need(rows_of(text,'labels')==[['0','-','-'],['1','League','Season 1'],['2','League','Season 2']],'the labels: %s'%text)
 v={(rows_of(text,'leaders')[int(r[0])][1],r[1],r[2],r[3]):r[4:] for r in rows_of(text,'victories')}
 need(v[('LEADER_A','1','CIVILIZATION_A','VICTORY_SPACE_RACE')]==['4','1','2','0'] and v[('LEADER_A','1','CIVILIZATION_A','VICTORY_CONQUEST')]==['4','1','0','0']
  and v[('LEADER_B','1','CIVILIZATION_B','VICTORY_SPACE_RACE')]==['4','1','2','0'] and v[('LEADER_C','1','CIVILIZATION_C','VICTORY_SPACE_RACE')]==['4','1','0','0']
  and v[('LEADER_D','1','CIVILIZATION_D','VICTORY_TIME')]==['0','0','0','1'] and v[('LEADER_A','2','CIVILIZATION_A','VICTORY_CONQUEST')]==['1','0','1','0']
  and v[('LEADER_A','0','CIVILIZATION_D','VICTORY_CONQUEST')]==['1','0','1','0'] and ('LEADER_A','0','CIVILIZATION_D','VICTORY_SPACE_RACE') not in v,'the victory rows: %s'%text)
 need(counts_of(text)['used']==2 and rows_of(text,'leaders')[0][4:6]==['2','2'],'the leader rows of that file are of the window of two: %s'%text)
 # The same leader twice in a game, as two civilizations and as one: once per game for each leader of a civilization
 path=d/'twice.sqlite';db=new_archive(path)
 g=Game('0000000000000003',ending='VICTORY',victory='VICTORY_CONQUEST',winner=0);g.join(0,'LEADER_A','CIVILIZATION_A');g.join(1,'LEADER_A','CIVILIZATION_A');g.join(2,'LEADER_A','CIVILIZATION_B');g.write(db);db.close()
 text=same(d,path,'a leader three times',games=-1)
 need([r[2:] for r in rows_of(text,'victories')]==[['CIVILIZATION_A','VICTORY_CONQUEST','1','0','1','0'],['CIVILIZATION_A','VICTORY_SPACE_RACE','1','0','0','0'],
  ['CIVILIZATION_B','VICTORY_CONQUEST','1','0','0','0'],['CIVILIZATION_B','VICTORY_SPACE_RACE','1','0','0','0']] and rows_of(text,'leaders')[0][4]=='3'
  and [r[:3] for r in rows_of(text,'pairs')]==[],'a leader three times: %s'%text)
 print('by hand: who played (nine cases of the tenths), the turns of a participant, the window with short and old games, the vote (the examples of December 18 and what gives none), '
  'a vassal as the target, a personality that changes on either side, how wars end and who dies by whose hand, the victory history')

def at_random(d,files,seed):
 rng=random.Random(seed);games=0;rows=[0,0,0];kinds=set();slowest=0.0
 for number in range(files):
  path=d/('random%d.sqlite'%number);db=new_archive(path);db.execute('BEGIN')
  count=rng.choice([1,2,5,12,12,30]);own=None
  for i in range(count):
   g=random_game(rng,number*1000+i);g.write(db);games+=1
   if own is None and rng.random()<0.1: own=g.game_id
  db.execute('COMMIT');db.close()
  # XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
  # (two more ways: as a game with one of the pairs of labels that the games have, by its season and by its series)
  series,season=rng.choice(LABELS)
  scoped=[dict(games=rng.choice([-1,1,3]),min_turns=0,series=series or '',season=season or '',scope='SEASON'),dict(games=-1,series=series or '',season=rng.choice(['','Season 1','Season 9']),scope='SERIES')]
  for request in [{},dict(games=-1),dict(games=rng.choice([1,2,3,7]),min_turns=rng.choice([0,5,11,150])),dict(games=1000,min_turns=0,own=own or 'ffffffffffffffff'),dict(mod=MOD+1,games=-1),dict(rules='Other.types.9')]+scoped:
   text=same(d,path,'random file %d with %r'%(number,request),**request)
   for i,name in enumerate(('leaders','pairs','victories')): rows[i]=max(rows[i],len(rows_of(text,name)))
   kinds.update(r[3] for r in rows_of(text,'leaders'))
 need(kinds=={'AI','PLAYER','MIXED'} and rows[1]>20 and rows[2]>20,'the random games are too tame: %r %r'%(kinds,rows))
 print('at random: %d files with %d games, each asked in eight ways: the reader\'s rows, the rows in the game\'s tables and the rows by this file\'s reading of the rules are the same '
  '(up to %d leader rows, %d pairs, %d victory rows in a seed)'%(files,games,rows[0],rows[1],rows[2]))

def scopes(d):
 """XANA: 12-23-2026 The seed is of the game's own series and season (Claude)
 The window of a seed is of the new game's own labels: the leader rows, the pairs and the endings come from the games
 that have them, the victory rows from every game."""
 path=d/'scopes.sqlite';db=new_archive(path)
 labels=[(None,None),('League','Season 1'),('League','Season 2'),('Cup','Season 1'),('League',None),(None,'Season 1'),(None,None),('League','Season 1'),('Cup','Season 2')]
 for n,(series,season) in enumerate(labels):
  # Each game has LEADER_A, and a leader of its own that tells which games a row is from. The AI of LEADER_A declares on it.
  g=Game('%016x'%(0x5c0+n),series=series,season=season,ending='VICTORY',victory='VICTORY_CONQUEST',winner=0);a=g.join(0,'LEADER_A');b=g.join(1,'LEADER_%d'%n);g.meet(a,b);g.war(a,b,utility=10+n,target_utility=-5);g.write(db)
 db.close()
 def of(series,season,scope,games=-1):
  text=same(d,path,'the scope %s of (%r, %r)'%(scope,series,season),series=series,season=season,scope=scope,games=games,min_turns=0)
  rows={r[1]:r for r in rows_of(text,'leaders')}
  need(len(rows)==10 and counts_of(text)['history']==9 and counts_of(text)['scope']==(SCOPES.index(scope) if scope in SCOPES else 0),'every leader of the victory history has a row: %s'%text)
  # (the games that the rows are from, by the leaders that appear; and that the pairs and the endings are of the same games)
  inside=sorted(int(k[7:]) for k,r in rows.items() if k!='LEADER_A' and r[4]=='1')
  need(int(rows['LEADER_A'][4])==len(inside)==counts_of(text)['used'] and counts_of(text)['outside']==(9-len([n for n in range(9) if n in inside]) if games<0 else counts_of(text)['outside']),'the counts of the scope: %s'%text)
  need(len(rows_of(text,'pairs'))==2*len(inside) and rows_of(text,'endings')==([['VICTORY',str(len(inside))]] if inside else []),'the pairs and the endings of the scope: %s'%text)
  return inside,text.split('\n')[3]
 everything,victories=of('','','ALL');need(everything==list(range(9)),'every game: %r'%everything)
 for series,season,scope,want in (('','','SEASON',[0,6]),('League','Season 1','SEASON',[1,7]),('League','Season 2','SEASON',[2]),('Cup','Season 1','SEASON',[3]),('League','','SEASON',[4]),('','Season 1','SEASON',[5]),
   ('Cup','Season 9','SEASON',[]),('league','Season 1','SEASON',[]),('League','Season 1 ','SEASON',[]),('League','Season 1','SERIES',[1,2,4,7]),('League','Season 9','SERIES',[1,2,4,7]),('','','SERIES',[0,5,6]),
   ('','Season 1','SERIES',[0,5,6]),('Cup','','SERIES',[3,8]),('Guild','','SERIES',[]),('League','Season 1','ALL',list(range(9))),('League','Season 1',7,[1,7]),('League','Season 1',-1,[1,7])):
  inside,v=of(series,season,scope)
  need(inside==want and v==victories,'the games of (%r, %r) by %s are %r, or the victory rows are not those of every game'%(series,season,scope,inside))
 # The newest N are counted among the games of the scope: a newer game with other labels takes no place
 need(of('League','Season 1','SEASON',1)[0]==[7] and of('League','','SERIES',2)[0]==[4,7] and of('','','SEASON',1)[0]==[6] and of('Cup','Season 1','ALL',3)[0]==[6,7,8],'the newest N of a scope')
 # The victory rows keep the labels apart, whatever the scope: LEADER_A's wins by conquest, label by label
 text=same(d,path,'the victory rows',series='League',season='Season 1',scope='SEASON',games=-1,min_turns=0);names={r[0]:(r[1],r[2]) for r in rows_of(text,'labels')}
 wins=sorted((names[r[1]],int(r[6])) for r in rows_of(text,'victories') if rows_of(text,'leaders')[int(r[0])][1]=='LEADER_A' and r[3]=='VICTORY_CONQUEST')
 need(wins==[(('-','-'),2),(('-','Season 1'),1),(('Cup','Season 1'),1),(('Cup','Season 2'),1),(('League','-'),1),(('League','Season 1'),2),(('League','Season 2'),1)],'the wins by label: %r'%wins)
 print('the scope: a game takes the leader rows, the pairs and the endings from the games with its own series and season (no label only with no label, letter for letter), '
  'from its series, or from every game; the newest N are counted inside the scope; the victory rows are of every game, apart by label, in each of %d cases'%(18+5))

def docs_queries():
 """The three statements that docs/SQLiteGameDatabase.md gives for a database browser, by their names, for every game of the file."""
 docs=(ROOT/'docs/SQLiteGameDatabase.md').read_text(encoding='utf-8')
 queries=dict((name,text) for text,name in re.findall(r'^```sql\n(-- archive query: ([^\n]*)\n.*?)^```\n',docs,re.S|re.M))
 need(sorted(queries)==['endings','leaders','pairs'],'the queries of the docs: %r'%sorted(queries))
 for name in queries:
  need(queries[name].count('  LIMIT 10 ')==1 and queries[name].count('iModID = %d '%MOD)==1 and queries[name].count("szRulesetKey = '%s' "%RULES)==1,'the window of the query "%s" of the docs'%name)
  queries[name]=queries[name].replace('  LIMIT 10 ','  LIMIT -1 ')
 return queries

def as_the_docs_say(d,files,seed):
 """A third answer. The docs have statements for a database browser, written with Build A and tested there against values
 worked out by hand: sums by leader key over the games of a window, in SQL. In a file of plain games (random_game) a
 leader key is all that a row of the seed is about, and no game is left out, so the seed has to have those very sums."""
 rng=random.Random(seed);queries=docs_queries();compared=[0,0,0]
 for number in range(files):
  path=d/('plain%d.sqlite'%number);db=new_archive(path);db.execute('BEGIN')
  for i in range(rng.choice([1,4,12,25])): random_game(rng,900000+number*1000+i,plain=True).write(db)
  db.execute('COMMIT');db.close()
  text=same(d,path,'a file of plain games',games=-1,min_turns=0)
  need(counts_of(text)['seen']==counts_of(text)['used'],'a plain game was left out')
  leaders=rows_of(text,'leaders');need(all(r[2]==r[1] and r[3]=='AI' for r in leaders),'a plain game with a row that is not plain')
  db=sqlite3.connect('file:%s?mode=ro'%path,uri=True);db.row_factory=sqlite3.Row
  rows=db.execute(queries['leaders']).fetchall();need([r['szLeaderKey'] for r in rows]==[r[1] for r in leaders] and all(r['bHumanPlayed']==0 for r in rows),'the leaders of the docs\' query and of the seed')
  for theirs,ours in zip(rows,leaders):
   for i,column in enumerate(LEADER_COLUMNS):
    if column in ('iTurnsPlayer','iTurnsAI'): continue   # (the docs' query has no turns)
    need((theirs[column] or 0)==int(ours[4+i]),'file %d, %s of %s: %r by the docs\' query, %s in the seed'%(number,column,ours[1],theirs[column],ours[4+i]));compared[0]+=1
  ours={(leaders[int(r[0])][1],leaders[int(r[1])][1]):r[2:] for r in rows_of(text,'pairs')};seen=set()
  for theirs in db.execute(queries['pairs']):
   pair=(theirs['szLeaderKeyA'],theirs['szLeaderKeyB']);seen.add(pair)
   for i,column in enumerate(PAIR_COLUMNS):
    if column in ('iVoteSum','iVoteCount'): continue
    # A pair that only took part in the same games has no row in the seed, in either order
    if pair in ours: need((theirs[column] or 0)==int(ours[pair][i]),'file %d, %s of %r: %r by the docs\' query, %s in the seed'%(number,column,pair,theirs[column],ours[pair][i]));compared[1]+=1
    else: need(column=='iGamesTogether' or not theirs[column],'file %d: the pair %r has %s %r and no row in the seed'%(number,pair,column,theirs[column]))
  need(set(ours)<=seen,'a pair of the seed that the docs\' query does not have')
  need([[r[0],str(r[1])] for r in db.execute(queries['endings'])]==rows_of(text,'endings'),'the endings of file %d'%number);compared[2]+=1
  db.close()
 print('as the docs say: %d files of plain games; the statements that the docs give for a database browser, run by Python\'s SQLite, give the numbers of the seed '
  '(%d of leader rows, %d of pairs, the endings of every file)'%(files,compared[0],compared[1]))

def rich_game(number):
 """A game that has a row of every kind, so that every change of the tests below changes something."""
 g=Game('%016x'%number,end=120,series='League',season='Season 1')
 a=g.join(0,'LEADER_A',human=1);b=g.join(1,'LEADER_B');c=g.join(2,'LEADER_C');e=g.join(3,'LEADER_D',alive=0,score=0,team=None)
 g.control(a,0,'HUMAN');g.control(a,5,'AUTOPLAY');g.control(a,120,'HUMAN')
 g.meet(a,b);g.meet(a,c);g.meet(b,c);g.meet(b,e)
 g.war(b,c,turn=30,utility=25,target_utility=-40,end='CAPITULATION',loser=c);g.war(c,e,turn=50,cause='HIRED',utility=5,target_utility=-5)
 g.die(e,60,'CONQUERED',c,score=44)
 return g

def not_to_be_trusted(d,production):
 """Files that a hand or another program has been at."""
 rng=random.Random(7)
 def three(path):
  db=new_archive(path)
  for i in range(3): random_game_that_counts(rng,i).write(db)
  return db
 def random_game_that_counts(rng,i):
  while True:
   g=random_game(rng,5000+i)
   if g.mod==MOD and g.rules==RULES and g.end-g.start>10 and not any(u[0]<3 for u in g.upgrades) and g.wars and g.contacts and g.controls: return g
 # Three games; the second is the one that is changed
 base=d/'trusted.sqlite';db=new_archive(base);random_game_that_counts(rng,0).write(db);rich_game(0x51).write(db);random_game_that_counts(rng,2).write(db);db.close()
 whole=same(d,base,'three games',games=-1);need(counts_of(whole)['history']==3,'three games that count')
 def changed(what,statements,expect_changed=1):
  path=d/'changed.sqlite';shutil.copyfile(base,path)
  db=sqlite3.connect(str(path),isolation_level=None)
  for s in statements: need(db.execute(s).rowcount>=1,'%s: the statement changes nothing'%what)
  db.close()
  text=same(d,path,what,games=-1,accept=set((1,3)) if expect_changed else None)
  need(counts_of(text)['changed']==expect_changed and counts_of(text)['history']==3-expect_changed,'%s: %r'%(what,counts_of(text)))
  return text
 # A cell that is not what was archived: the record hash tells, and the game is left out; the others count
 under_hash=(('a score',"UPDATE Participant SET iScore = iScore + 1 WHERE iArchiveID = 2 AND iParticipantID = 0"),('a leader key',"UPDATE Participant SET szLeaderKey = 'LEADER_B' || szLeaderKey WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('a utility',"UPDATE War SET iDeclarerUtility = 999 WHERE iArchiveID = 2 AND iWarID = 0"),('a war that is gone',"DELETE FROM War WHERE iArchiveID = 2 AND iWarID = 0"),
   ('a contact too many',"INSERT INTO Contact (iArchiveID, iParticipantID, iOtherParticipantID, iTurn, bInheritedWar) VALUES (2, 0, 3, 1, 0)"),
   ('the ending',"UPDATE Game SET szEndKey = 'TIME' WHERE iArchiveID = 2"),('who played',"UPDATE ParticipantControl SET szControlKey = 'HUMAN' WHERE iArchiveID = 2"),
   ('a death that is gone',"DELETE FROM Elimination WHERE iArchiveID = 2"),('the game\'s ID',"UPDATE Game SET szGameID = 'ffffffffffffff51' WHERE iArchiveID = 2"),
   ('the hash itself',"UPDATE Game SET szRecordHash = '0123456789abcdef' WHERE iArchiveID = 2"),('no hash',"UPDATE Game SET szRecordHash = NULL WHERE iArchiveID = 2"),
   ('a hash version with columns absent from v1',"UPDATE Game SET iRecordHashVersion = 2 WHERE iArchiveID = 2"),
   ('a hash version that nobody knows',"UPDATE Game SET iRecordHashVersion = 3 WHERE iArchiveID = 2"))
 for what,statement in under_hash: changed(what,[statement])
 # The labels are not part of the record: a game with new labels counts, under them
 text=changed('labels',["UPDATE Game SET szSeries = 'Renamed', szSeason = 'Late' WHERE iArchiveID = 2"],expect_changed=0)
 need(['Renamed','Late'] in [r[1:] for r in rows_of(text,'labels')],'the new labels: %s'%rows_of(text,'labels'))
 # A label that a database browser has cleared is an empty text, not NULL: no label, and the game counts
 text=changed('emptied labels',["UPDATE Game SET szSeries = '', szSeason = '' WHERE iArchiveID = 2"],expect_changed=0)
 need(['-','-'] in [r[1:] for r in rows_of(text,'labels')],'the emptied labels: %s'%rows_of(text,'labels'))   # (and the rows are those of the rules, which changed() has compared)
 # A hand that also computes the hash anew: the reader's own look at every cell is what is left. A wrong type, a value out
 # of its range, a key that no command takes, a reference that leads nowhere: the game is left out, the others count.
 anew=(('a text for a number',"UPDATE Participant SET iScore = 'many' WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('a blob for a key',"UPDATE Participant SET szLeaderKey = x'4c45' WHERE iArchiveID = 2 AND iParticipantID = 0"),('a key of 128 bytes',"UPDATE Participant SET szCivKey = printf('%.128c', 'C') WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('a key that is not UTF-8',"UPDATE Participant SET szLeaderKey = CAST(x'4c45414445525fc3' AS TEXT) WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('an empty key',"UPDATE Game SET szEndKey = '' WHERE iArchiveID = 2"),('a number beyond 32 bits',"UPDATE Participant SET iScore = 4294967296 WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('a flag of 2',"UPDATE Participant SET bAlive = 2 WHERE iArchiveID = 2 AND iParticipantID = 0"),('a turn below 0',"UPDATE Participant SET iTurnJoined = -1 WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('an ending before the start',"UPDATE Game SET iEndTurn = iStartTurn - 1 WHERE iArchiveID = 2"),('a winner who is not there',"UPDATE Game SET iWinnerParticipantID = 77 WHERE iArchiveID = 2"),
   ('a war on nobody',"UPDATE War SET iTargetParticipantID = 77 WHERE iArchiveID = 2 AND iWarID = 0"),('a war weighed against nobody',"UPDATE War SET iAgainstParticipantID = 77 WHERE iArchiveID = 2 AND iWarID = 0"),
   ('a personality row that is not there',"UPDATE War SET iDeclarerPersonalityID = 77 WHERE iArchiveID = 2 AND iWarID = 0"),('a contact with oneself',"UPDATE Contact SET iOtherParticipantID = 1 WHERE iArchiveID = 2 AND iParticipantID = 1 AND iOtherParticipantID = 2"),
   ('a contact told backwards',"UPDATE Contact SET iParticipantID = 2, iOtherParticipantID = 1 WHERE iArchiveID = 2 AND iParticipantID = 1 AND iOtherParticipantID = 2"),
   ('a key with a NUL in it',"UPDATE Participant SET szCivKey = CAST(x'43495600564943' AS TEXT) WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('a personality row of nobody',"UPDATE ParticipantPersonality SET iParticipantID = 77 WHERE iArchiveID = 2 AND iPersonalityID = 0"),('a death of nobody',"UPDATE Elimination SET iParticipantID = 77 WHERE iArchiveID = 2"),
   ('a loser who is not there',"UPDATE War SET iLoserParticipantID = 77 WHERE iArchiveID = 2 AND iWarID = 0"),('an end key that is a number as a blob',"UPDATE War SET szEndKey = x'01' WHERE iArchiveID = 2 AND iWarID = 0"),
   ('no participant at all',"DELETE FROM Participant WHERE iArchiveID = 2"),
   ('a control row from before the one before it',"UPDATE ParticipantControl SET iTurn = 119 WHERE iArchiveID = 2 AND iControlID = 0"),
   ('a score below 0',"UPDATE Participant SET iScore = -1000 WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('65 victories',["INSERT INTO GameVictory (iArchiveID, iVictoryID, szVictoryKey) VALUES (2, %d, 'VICTORY_%d')"%(i,i) for i in range(2,65)]),
   ('nobody and nothing about anybody',["DELETE FROM %s WHERE iArchiveID = 2"%table for table in ('Elimination','War','Contact','ParticipantControl','ParticipantPersonality','Participant')]+["UPDATE Game SET iWinnerParticipantID = NULL WHERE iArchiveID = 2"]),('a victory key that is empty',"UPDATE GameVictory SET szVictoryKey = '' WHERE iArchiveID = 2 AND iVictoryID = 0"),
   ('an upgrade row that says nothing',"INSERT INTO SchemaUpgrade (iArchiveID, iToVersion, iFromVersion, iTurn) VALUES (2, 5, 'x', 3)"),
   ('a control row of nobody',"UPDATE ParticipantControl SET iParticipantID = 77 WHERE iArchiveID = 2"),('a participant with a gap before it',"UPDATE Participant SET iParticipantID = 90 WHERE iArchiveID = 2 AND iParticipantID = (SELECT max(iParticipantID) FROM Participant WHERE iArchiveID = 2)"),
   ('a utility that is a fraction',"UPDATE War SET iTargetUtility = 1.5 WHERE iArchiveID = 2 AND iWarID = 0"),('a blob for a flag',"UPDATE Contact SET bInheritedWar = x'01' WHERE iArchiveID = 2"),
   ('a team leader who is not there',"UPDATE Participant SET iTeamLeaderParticipantID = 77 WHERE iArchiveID = 2 AND iParticipantID = 0"),('a taker who is not there',"UPDATE Elimination SET iTakerParticipantID = 77 WHERE iArchiveID = 2"))
 hashed_anew=0
 for what,statement in anew:
  path=d/'changed.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);db.execute('PRAGMA foreign_keys = OFF')
  for one in ([statement] if isinstance(statement,str) else statement): need(db.execute(one).rowcount>=1 or one.startswith('UPDATE Game SET iWinnerParticipantID = NULL'),'%s: the statement changes nothing'%what)
  # (the hash is computed anew where the recipe takes the cells: then only the reader's own look at each cell is left.
  # A cell that the recipe does not take, a fraction or a blob, leaves the old hash, which fails as well.)
  try: seal(db,2);hashed_anew+=1
  except (ValueError,OverflowError): pass
  db.close()
  got=ask(d,path,games=-1)
  # (an upgrade row that cannot be read makes the game one that began under an older schema: left out all the same)
  left=('old' if what=='an upgrade row that says nothing' else 'changed')
  need(got[0]=='READ' and counts_of(got[1])[left]==1 and counts_of(got[1])['history']==2 and got[1].split('\n')[:5]==reference(path,games=-1,accept=set((1,3))).split('\n')[:5],'%s: %r'%(what,got[:2]))
 # A text of a megabyte and a half: beyond what the reader's connection loads, wherever it is (a cell that only the record
 # hash reads, one that the reader reads, a label, which no hash covers). That game is left out; the others count.
 for what,statement in (('a name',"UPDATE Participant SET szLeaderName = printf('%.1500000c', 'x') WHERE iArchiveID = 2 AND iParticipantID = 0"),
   ('a key',"UPDATE Participant SET szLeaderKey = printf('%.1500000c', 'x') WHERE iArchiveID = 2 AND iParticipantID = 0"),('a label',"UPDATE Game SET szSeries = printf('%.1500000c', 'x') WHERE iArchiveID = 2"),
   ('a blob for a label',"UPDATE Game SET szSeason = zeroblob(1500000) WHERE iArchiveID = 2"),('a hash',"UPDATE Game SET szRecordHash = printf('%.1500000c', 'x') WHERE iArchiveID = 2")):
  path=d/'large.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);db.execute(statement);db.close()
  got=ask(d,path,games=-1)
  need(got[0]=='READ' and counts_of(got[1])['changed']==1 and counts_of(got[1])['history']==2 and got[1].split('\n')[:5]==reference(path,games=-1,accept=set((1,3))).split('\n')[:5],'a megabyte and a half for %s: %r'%(what,got[:2]))
 # The same in a cell that says whether the game is of this mod and ruleset at all: it is not, and the others count.
 # In the game's ID: the game is among the others, and its record hash leaves it out.
 for what,statement,seen,left in (('a ruleset key',"UPDATE Game SET szRulesetKey = printf('%.1500000c', 'x') WHERE iArchiveID = 2",2,0),
   ('a mod ID',"UPDATE Game SET iModID = printf('%.1500000c', 'x') WHERE iArchiveID = 2",2,0),('a blob for a ruleset key',"UPDATE Game SET szRulesetKey = zeroblob(1500000) WHERE iArchiveID = 2",2,0),
   ('a game ID',"UPDATE Game SET szGameID = printf('%.1500000c', 'x') WHERE iArchiveID = 2",3,1)):
  path=d/'large.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);db.execute(statement);db.close()
  got=ask(d,path,games=-1)
  need(got[0]=='READ' and (counts_of(got[1])['seen'],counts_of(got[1])['changed'],counts_of(got[1])['history'])==(seen,left,2) and got[1].split('\n')[:5]==reference(path,games=-1,accept=set((1,3))).split('\n')[:5],
   'a megabyte and a half for %s: %r'%(what,got[:2]))
 # A view under a table's name cannot be (the name is taken); a view and a trigger beside the tables do not run, and the file is the archive's all the same
 path=d/'extras.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None)
 db.execute('CREATE VIEW Spy AS SELECT * FROM Game');db.execute("CREATE TRIGGER Meddle AFTER INSERT ON Game BEGIN UPDATE Game SET szSeries = 'x'; END");db.execute('CREATE TABLE Notes (t TEXT)');db.execute('ANALYZE');db.close()
 need(same(d,path,'a view, a trigger and tables of another program',games=-1)==whole,'what another program has added changes nothing')
 # A table of the archive replaced by a view of the same shape: not the archive's
 path=d/'view.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);db.execute('PRAGMA foreign_keys = OFF')
 db.execute('ALTER TABLE GameVictory RENAME TO Kept');db.execute('CREATE VIEW GameVictory AS SELECT * FROM Kept');db.close()
 need(ask(d,path,games=-1)[:2]==('REFUSED','not ours'),'a view in a table\'s place: %r'%(ask(d,path,games=-1),))
 # Other files: another application's database, a text file, WAL, UTF-16, a newer version with one column more (ours), an older one (not ours)
 path=d/'other.sqlite';db=sqlite3.connect(str(path));db.execute('CREATE TABLE Game (x)');db.commit();db.close()
 need(ask(d,path)[:2]==('REFUSED','not ours'),'another application\'s database')
 (d/'text.sqlite').write_bytes(b'This is not a database. '*20);need(ask(d,d/'text.sqlite')[:2]==('REFUSED','not SQLite'),'a text file')
 (d/'short.sqlite').write_bytes(b'SQLite');need(ask(d,d/'short.sqlite')[:2]==('REFUSED','not SQLite'),'a file of six bytes')
 path=d/'wal.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path));db.execute('PRAGMA journal_mode = WAL');db.execute("UPDATE Game SET szSeries = 'w' WHERE iArchiveID = 1");db.commit();db.close()
 need(ask(d,path)[:2]==('REFUSED','WAL mode'),'a file in WAL mode: %r'%(ask(d,path),))
 path=d/'utf16.sqlite';db=sqlite3.connect(str(path),isolation_level=None);db.execute("PRAGMA encoding = 'UTF-16le'")
 for s in STEPS: db.execute(s)
 db.execute('PRAGMA application_id = %d'%APPLICATION_ID);db.execute('PRAGMA user_version = 1');db.close()
 need(ask(d,path)[:2]==('REFUSED','UTF-16'),'a file in UTF-16')
 # XANA: 01-01-2027 (Claude) The file in each version that a DLL has made it in: as it is (version 1), with the steps of
 # version 2, and with the step of version 3 and a Match for two of its games. The reader gives the same rows for all
 # of them, in every window: what a later version adds is under no hash of these games, and the Match is a label for
 # people only. No window goes by it, and the reader does not ask for it.
 db=sqlite3.connect(str(base));labels=sorted(set(db.execute("SELECT ifnull(szSeries, ''), ifnull(szSeason, '') FROM Game").fetchall())|set([('','')]));db.close()
 windows=[dict(games=-1)]+[dict(games=-1,scope=scope,series=series,season=season) for scope in SCOPES for series,season in labels]
 expected=[same(d,base,'three games, a window',**window) for window in windows]
 need(expected[0]==whole and len(set(expected))>1,'the windows of the three games')
 for version in range(2,ARCHIVE_VERSION+1):
  path=d/('version%d.sqlite'%version);shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);upgrade_archive(db,version)
  need(db.execute('PRAGMA user_version').fetchone()==(version,) and ('szMatch' in [r[1] for r in db.execute('PRAGMA table_info(Game)')])==(version>=3),'the file of archive version %d'%version)
  if version>=3: need(db.execute("UPDATE Game SET szMatch = 'Final' WHERE iArchiveID <> 1").rowcount==2,'the Match of two games')
  db.close()
  for window,rows in zip(windows,expected):
   need(same(d,path,'the file in archive version %d'%version,**window)==rows,'a file of archive version %d, read like the same games in a file of version 1: %r'%(version,window))
 # (this DLL's version plus one: XANA: 01-01-2027 (Claude) 4, it was 3)
 path=d/'newer.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);upgrade_archive(db);db.execute('ALTER TABLE Game ADD COLUMN iLater INTEGER');db.execute('CREATE TABLE Later (i INTEGER)');db.execute('PRAGMA user_version = %d'%(ARCHIVE_VERSION+1));db.close()
 need(same(d,path,'a file of a later version, with a column and a table more',games=-1)==whole,'a later version of the archive is read as far as this DLL knows it')
 path=d/'older.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);db.execute('PRAGMA user_version = 0');db.close()
 need(ask(d,path)[:2]==('REFUSED','not ours'),'a version below this DLL\'s')
 path=d/'id.sqlite';shutil.copyfile(base,path);db=sqlite3.connect(str(path),isolation_level=None);db.execute('PRAGMA application_id = 7');db.close()
 need(ask(d,path)[:2]==('REFUSED','not ours'),'another application ID')
 # No file, an empty file (an archive without a game yet), a folder of the file's name, no path
 need(ask(d,d/'none.sqlite')==('NO_FILE',) and not (d/'none.sqlite').exists(),'no file: none is made')
 # (a file of 0 bytes is no file to SQLite's file layer, on Windows as here: what a first write that never began leaves)
 (d/'empty.sqlite').write_bytes(b'');got=ask(d,d/'empty.sqlite')
 need(got==('NO_FILE',) and (d/'empty.sqlite').stat().st_size==0,'an empty file: %r'%(got,))
 # An archive without a game: a seed without a row
 new_archive(d/'nogame.sqlite').close();got=ask(d,d/'nogame.sqlite')
 need(got[0]=='READ' and got[1]==reference(d/'nogame.sqlite') and counts_of(got[1])==dict(asked=10,min=10,seen=0,history=0,used=0,changed=0,short=0,old=0,beyond=0,scope=2,outside=0),'an archive without a game: %r'%(got,))
 (d/'folder.sqlite').mkdir();need(ask(d,d/'folder.sqlite')[:2]==('REFUSED','open failed') and ask(d,d/'folder.sqlite')[2]==14,'a folder of the file\'s name: %r'%(ask(d,d/'folder.sqlite'),))
 need(ask(d,'')[:2]==('REFUSED','no path'),'no path')
 # Opened for reading only (the player has switched the archive's writes off): the same rows, and the file is not touched
 before=base.read_bytes();need(ask(d,base,games=-1,writable=0)[1]==whole and base.read_bytes()==before and not (d/'trusted.sqlite-journal').exists(),'opened for reading only')
 os.chmod(base,0o444)
 try: need(ask(d,base,games=-1)[1]==whole and ask(d,base,games=-1,writable=0)[1]==whole,'a file that this user may only read')
 finally: os.chmod(base,0o644)
 # Another process holds the file: with a write lock a reader still reads; with the file taken exclusively it waits, then gives no seed
 holder=sqlite3.connect(str(base),isolation_level=None,timeout=0.1)
 try:
  holder.execute('BEGIN IMMEDIATE');need(ask(d,base,games=-1,busy=100)[1]==whole,'a writer that has not written yet does not keep a reader out')
  holder.execute('ROLLBACK');holder.execute('BEGIN EXCLUSIVE');start=time.time();got=ask(d,base,games=-1,busy=300);waited=time.time()-start
  need(got[:2]==('REFUSED','file busy') and (got[2]&0xff)==5 and waited>=0.25,'a file that another process holds exclusively: %r after %.2f seconds'%(got,waited))
  holder.execute('ROLLBACK');need(ask(d,base,games=-1)[1]==whole,'and once it lets go')
 finally: holder.close()
 # A write that died: the file's pages as they were before the write began, and its journal beside it. A reader that may
 # write lets SQLite put the file right and reads the games; one that may only read gets no seed and changes nothing.
 died={}
 for what,writes in (('rows changed','db.execute("UPDATE Participant SET iScore = iScore + 1000000")\ndb.execute("UPDATE War SET iStartTurn = iStartTurn + 1")\n'),
   ('rows added and the file grown','db.executemany("INSERT INTO Participant (iArchiveID, iParticipantID, iPlayerID, szLeaderKey, szCivKey, bHumanAtJoin, iGeneration, iTurnJoined) VALUES (2, ?, 0, ?, ?, 0, 0, 0)",'
    '[(i, "L" * 100, "C" * 100) for i in range(100, 20100)])\n')):
  path=d/'died.sqlite';shutil.copyfile(base,path);journal_path=d/'died.sqlite-journal'
  writer=subprocess.Popen([sys.executable,'-c','import sqlite3,sys,os\ndb=sqlite3.connect(sys.argv[1],isolation_level=None)\ndb.execute("PRAGMA cache_size = 1")\ndb.execute("BEGIN IMMEDIATE")\n'
   +writes+'print("ready",flush=True)\nos.kill(os.getpid(),9)\n',str(path)],stdout=subprocess.PIPE)
  need(writer.stdout.readline().strip()==b'ready','the writer that is to die did not write');writer.wait()
  need(journal_path.exists() and path.read_bytes()!=base.read_bytes(),'the writer that was killed left no journal, or the file as it was')
  kept=path.read_bytes();journal=journal_path.read_bytes()
  got=ask(d,path,games=-1,writable=0);died[what]=got[1:]
  need(got[0]=='REFUSED' and path.read_bytes()==kept and journal_path.read_bytes()==journal,'a journal and a reader that may only read (%s): %r'%(what,got))
  need(ask(d,path,games=-1)[1]==whole and not journal_path.exists() and path.read_bytes()==base.read_bytes(),'a journal and a reader that may write (%s): the file is put right'%what)
 # (SQLite's code 776: a journal that has to be played back, and a connection that may not write)
 # The archive's first write of all died: the file has pages of a database that never was (its first page is not among
 # them) and a journal that says "there was nothing". A reader that may write lets SQLite take the pages away again:
 # an archive without a game, as before that write. One that may only read is told that the file is no database.
 path=d/'first.sqlite';journal_path=d/'first.sqlite-journal'
 writer=subprocess.Popen([sys.executable,'-c','import sqlite3,sys,os\ndb=sqlite3.connect(sys.argv[1],isolation_level=None)\ndb.execute("PRAGMA page_size = 1024")\ndb.execute("PRAGMA cache_size = 1")\ndb.execute("BEGIN IMMEDIATE")\n'
  'db.execute("CREATE TABLE Game (iArchiveID INTEGER PRIMARY KEY, szText TEXT)")\ndb.executemany("INSERT INTO Game (szText) VALUES (?)",[("x" * 900,) for i in range(400)])\nprint("ready",flush=True)\nos.kill(os.getpid(),9)\n',str(path)],stdout=subprocess.PIPE)
 need(writer.stdout.readline().strip()==b'ready','the first writer did not write');writer.wait()
 need(journal_path.exists() and path.stat().st_size>100000 and path.read_bytes()[:16]!=b'SQLite format 3\x00','the first write that died left a file with a header, or none: %d bytes'%path.stat().st_size)
 kept=path.read_bytes();journal=journal_path.read_bytes()
 got=ask(d,path,games=-1,writable=0);need(got==('REFUSED','not SQLite',0) and path.read_bytes()==kept and journal_path.read_bytes()==journal,'a first write that died, and a reader that may only read: %r'%(got,))
 got=ask(d,path,games=-1)
 need(got[0]=='READ' and counts_of(got[1])['seen']==0 and rows_of(got[1],'leaders')==[] and path.stat().st_size==0 and not journal_path.exists(),'a first write that died, and a reader that may write: %r'%(got[:2],))
 need(died=={'rows changed':('unreadable',776),'rows added and the file grown':('unreadable',776)},'what a reader that may only read says of a journal: %r'%died)
 # More than the reader takes of one game: that game is left out
 path=d/'crowd.sqlite';db=new_archive(path);db.execute('BEGIN');g=Game('00000000000000c1')
 for i in range(129): g.join(i,'LEADER_%d'%i)
 g.write(db);plain=Game('00000000000000c2');plain.join(0,'LEADER_A');plain.join(1,'LEADER_B');plain.write(db);db.execute('COMMIT');db.close()
 got=ask(d,path,games=-1);need(got[0]=='READ' and counts_of(got[1])['changed']==1 and counts_of(got[1])['history']==1,'a game of 129 participants is left out: %r'%(got[:1],))
 # A game made to be slow: 30,000 victories "enabled". Its record hash is right; the reader stops at the 65th.
 path=d/'victories2.sqlite';db=new_archive(path);db.execute('BEGIN');g=Game('00000000000000c3',enabled=['VICTORY_%05d'%i for i in range(30000)]);g.join(0,'LEADER_A');g.join(1,'LEADER_B');g.write(db)
 plain=Game('00000000000000c4');plain.join(0,'LEADER_A');plain.join(1,'LEADER_B');plain.write(db);db.execute('COMMIT');db.close()
 got=ask(d,path,games=-1);need(got[0]=='READ' and counts_of(got[1])['changed']==1 and counts_of(got[1])['history']==1 and got[2]<5.0,'a game of 30,000 victories is left out: %r'%(got[:1]+got[2:],));slow=got[2]
 # The reader's three limits on its work, reached with small files in the build whose limits are variables (the DLL's
 # are %d games of a mod and ruleset, %d steps of its own loops, %d calls of the progress handler)
 candidates,work,calls=production
 path=d/'limits.sqlite';db=new_archive(path);db.execute('BEGIN')
 for n in range(8): rich_game(0x900+n).write(db)
 db.execute('COMMIT');db.close()
 everything=reference(path,games=-1)
 need(ask(d,path,games=-1,limits=production)[1]==everything,'the build whose limits are variables, with the DLL\'s limits')
 got=ask(d,path,games=-1,limits=(5,work,calls))
 need(got[0]=='READ' and got[1]==reference(path,games=-1,cap=5) and counts_of(got[1])['seen']==5 and counts_of(got[1])['history']==5 and counts_of(got[1])['beyond']==3,'no more than five games are looked at: %r'%(got[:1],))
 need(counts_of(everything.split('\n')[-1] and everything)['beyond']==0,'nothing is beyond the DLL\'s own limit')
 # (the work of a game of four participants with 2 victories and 4 personality rows: 4 * 3 + 4 = 16 for the victory history;
 # in the window also the 16 pairs of its participants, 2 wars, 4 contacts, 3 control rows and 1 death: 42. Outside the window: 16.)
 need(ask(d,path,games=-1,limits=(candidates,8*42,calls))[1]==everything and ask(d,path,games=-1,limits=(candidates,8*42-1,calls))[:2]==('REFUSED','too large'),'the count of the reader\'s own work')
 got=ask(d,path,games=2,limits=(candidates,2*42+6*16,calls));need(got[0]=='READ' and got[1]==reference(path,games=2) and ask(d,path,games=2,limits=(candidates,2*42+6*16-1,calls))[:2]==('REFUSED','too large'),'the work of a game outside the window')
 # SQLite's steps are counted, not timed: the same file stops at the same count every time. (SQLite calls the handler
 # once in a thousand steps of one statement, so a statement of fewer steps is never counted; a game of 128 participants,
 # as many as a game may have, of whom every two have met, 8,128 contacts, has statements that are.)
 path=d/'steps.sqlite';db=new_archive(path);db.execute('BEGIN');g=Game('00000000000005e9')
 for i in range(128): g.join(i,'LEADER_%d'%(i%5))
 for a in range(128):
  for b in range(a+1,128): g.meet(a,b)
 need(len(g.contacts)==8128,'the contacts of 128 participants')
 g.write(db);rich_game(0x5ea).write(db);db.execute('COMMIT');db.close()
 everything=reference(path,games=-1)
 got=ask(d,path,games=-1,limits=(candidates,work,0));need(got[:2]==('REFUSED','too large') and (got[2]&0xff)==9,'stopped at the first count: %r'%(got[:3],))
 low,high=0,calls
 while high-low>1:
  middle=(low+high)//2
  if ask(d,path,games=-1,limits=(candidates,work,middle))[0]=='READ': high=middle
  else: low=middle
 got=ask(d,path,games=-1,limits=(candidates,work,low));again=ask(d,path,games=-1,limits=(candidates,work,low))
 need(high>=30 and got[:2]==('REFUSED','too large') and (got[2]&0xff)==9 and again==got and ask(d,path,games=-1,limits=(candidates,work,high))[1]==everything,'the count of SQLite\'s steps: %r at %d'%(got,low))
 steps=high
 # As many leader rows as a seed may have, 4,096, and one more: no part of a seed. (Games of two, so that no other
 # limit is in the way.)
 path=d/'leaders.sqlite';db=new_archive(path);db.execute('BEGIN')
 for n in range(2048):
  g=Game('%016x'%(0xf0000+n));g.join(0,'LEADER_%04d'%(2*n));g.join(1,'LEADER_%04d'%(2*n+1));g.write(db)
 db.execute('COMMIT');db.close()
 got=ask(d,path,games=-1);need(got[0]=='READ' and len(rows_of(got[1],'leaders'))==4096 and counts_of(got[1])['history']==2048,'4,096 leader rows: %r'%(got[:1],));most=got[2]
 db=sqlite3.connect(str(path),isolation_level=None);g=Game('00000000000fffff');g.join(0,'LEADER_0000');g.join(1,'LEADER_4096');g.write(db);db.close()
 need(ask(d,path,games=-1)[:2]==('REFUSED','too large'),'4,097 leaders: %r'%(ask(d,path,games=-1)[:2],))
 print('not to be trusted: a cell changed under its hash (%d kinds) and with a hash computed anew (%d kinds of cell that no game writes, %d of them hashed anew): that game is left out and the others count; '
  'new labels count, and emptied ones are none; a text of a megabyte and a half in a game (nine places): left out like them, and not loaded; a view, a trigger, another program\'s tables, a later version: read; '
  'another application\'s file, a text file, WAL, UTF-16, an older version, a view in a table\'s place: refused; no file, an empty file, an archive without a game, a folder; read-only; a file that is held; '
  'a journal of a write that died, and of the first write of all'%(len(under_hash),len(anew),hashed_anew))
 print('limits: no more games looked at than the limit, and the others counted; the reader\'s own work counted to the step; SQLite\'s steps counted and not timed (a game of 128 participants and 8,128 contacts takes %d counts of a thousand steps, and one count fewer stops the read, '
  'the same on a second run; the DLL allows %d counts); a game of 129 participants is left out, and so is one of 30,000 victories (in %.2f seconds); 4,096 leader rows out of 2,048 games (read in %.1f seconds), and with one leader more no part of a seed'%(steps,calls,slow,most))

def timing(d):
 rng=random.Random(11);path=d/'timing.sqlite';db=new_archive(path);db.execute('BEGIN')
 for n in range(100):
  g=Game('%016x'%(0x7000+n),end=300,ending='VICTORY',victory='VICTORY_SPACE_RACE',winner=0,enabled=VICTORIES[:6])
  leaders=rng.sample(['LEADER_%02d'%i for i in range(52)],18)
  for i,l in enumerate(leaders): g.join(i,l,'CIVILIZATION_%02d'%(int(l[-2:])%30),score=rng.randint(500,4000),human=1 if i==0 else 0)
  g.control(0,0,'HUMAN');g.control(0,1,'AUTOPLAY');g.control(0,300,'HUMAN')
  for a in range(18):
   for b in range(a+1,18): g.meet(a,b,rng.randint(1,250))
  for _ in range(60):
   a,b=rng.sample(range(18),2);g.war(a,b,rng.randint(100,300),rng.choice(['DIRECT','DIRECT','FOLLOWER']),'TOTAL',rng.randint(0,90),rng.randint(-400,0),end='PEACE')
  g.write(db)
 db.execute('COMMIT');db.close()
 size=path.stat().st_size
 ten=ask(d,path,games=10,times=5);everything=ask(d,path,games=-1,times=5)
 need(ten[1]==reference(path,games=10) and everything[1]==reference(path,games=-1),'the file of 100 games of 18 civs')
 print('a file of 100 games of 18 civs, 153 contacts and 60 wars each (%d bytes): the reader takes %.3f seconds for the newest ten (all 100 are checked for the victory history) and %.3f for all; '
  '%d leader rows and %d pairs for ten games, %d and %d for all'%(size,ten[2],everything[2],len(rows_of(ten[1],'leaders')),len(rows_of(ten[1],'pairs')),len(rows_of(everything[1],'leaders')),len(rows_of(everything[1],'pairs'))))

def static_checks():
 code=(DLL/'CvDatabaseManager.cpp').read_text()
 block=code[code.index('CvDatabaseManager::SeedRead CvDatabaseManager::readSeed('):code.index('// XANA: 12-23-2026 The reader of the seed (Claude)\n',code.index('CvDatabaseManager::SeedRead CvDatabaseManager::readSeed('))]
 work=code[code.index('const char* readSeedFromArchive('):code.index('CvDatabaseManager::SeedRead CvDatabaseManager::readSeed(')]
 # No folder is made and no file created; the order of the guards before the file is read as a database
 need('getLocationForFile(szFailure, false)' in block and 'SQLITE_OPEN_CREATE' not in block and 'kRequest.bWritable ? SQLITE_OPEN_READWRITE : SQLITE_OPEN_READONLY' in block,'how readSeed opens the file')
 order=['PRAGMA temp_store = MEMORY;','sqlite3_limit(pArchive, SQLITE_LIMIT_LENGTH, MAX_SEED_LENGTH)','lookAtArchiveFile(pArchive, iFileBytes, aHeader, iError)','judgeArchiveHeader(iFileBytes, aHeader);',
  'SQLITE_DBCONFIG_ENABLE_TRIGGER','PRAGMA trusted_schema = OFF; PRAGMA query_only = ON;','sqlite3_progress_handler(pArchive, SEED_PROGRESS_STEPS','"BEGIN;"','identifyArchive(pArchive, szWhich, iError)',
  'ArchiveDatabaseSchema::szSeedCandidates','readSeedGameRow(','ArchiveDatabaseSchema::szSeedOld','isStoredRecordIntact(pArchive, iArchiveID, szFailure, &kGame.iHashVersion)','readSeedGame(pArchive, iArchiveID, kGame, iError)',
  'judgeSeedGame(kGame)','addSeedGame(kSums, kGame, bWindow)','stageSeed(kSums, kStage)']
 places=[work.index(o) for o in order];need(places==sorted(places),'the order of the reader\'s steps')
 # Nothing in the reader writes to the file or to the game's connection
 reader=code[code.index('const int MAX_SEED_CANDIDATES'):code.index('CvDatabaseManager::SeedRead CvDatabaseManager::readSeed(')]+block
 need(not re.search(r'\b(INSERT|UPDATE|DELETE|CREATE|DROP|ATTACH|VACUUM)\b',re.sub(r'/\*.*?\*/|//[^\n]*','',reader,flags=re.S)) and 'm_sqlite' not in reader,'the reader writes, or touches the game\'s connection')
 print('static rules for the reader of the seed: passed')

if __name__=='__main__':
 with tempfile.TemporaryDirectory(prefix='advciv-sqlseed-') as td:
  d=pathlib.Path(td)
  static_checks()
  production=build(d)
  subprocess.run([str(d/'test'),'--legacy'],check=True)
  print('old saves: scope defaults, no history, all five status codes, WINS_ONLY and malformed summaries passed')
  by_hand(d)
  scopes(d)
  at_random(d,60 if not os.environ.get('SQLITE_TEST_SANITIZE') else 25,20261223)
  as_the_docs_say(d,12,20261224)
  not_to_be_trusted(d,production)
  timing(d)
 print('SQLite seed reader tests passed'+(' (sanitized)' if os.environ.get('SQLITE_TEST_SANITIZE') else ''))
