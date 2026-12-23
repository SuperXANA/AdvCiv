#!/usr/bin/env python3
"""Deterministic Build B capacity sweeps. Newest game first, grow the older tail.
Only synthetic records. No archive path accepted. See README.md for the model limits.
"""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from itertools import combinations
import csv, json, random, argparse

ROOT=Path(__file__).resolve().parent
D=json.loads((ROOT/'data/ids.json').read_text())
LEAD=[k for k in D['leaders'] if k not in D['excluded']]
MAP=[k for k in LEAD if D['civilizations'][k]]
V=D['victories']
SCORE='VICTORY_SCORE'
CAP=4*1024*1024
LIMITS=dict(labels=1024,leaders=4096,pairs=65536,victories=65536,endings=64,
            work=20000000,intermediate_pairs=131072,bytes=CAP)
def n(s): return len(s.encode('utf-8'))
def label_bytes(k): return 16+n(k[0])+n(k[1])
def leader_bytes(k): return 24+4*24+2*(n(k[0])+n(k[1])+6)
def victory_bytes(k): return 12+8+16+n(k[2])+n(k[3])
def pair_bytes(count): return count*(12+8+4*17)
def ending_bytes(k): return 16+n(k)
def in_scope(label, target, scope):
    return (scope=='ALL' or (label[0]==target[0] and (scope=='SERIES' or label[1]==target[1])))

@dataclass(frozen=True)
class Setup:
    name:str
    draw:str='blocks'   # blocks, sample, fixed, duel
    span:int=8          # games per label; 0 = unlabelled
    series:int=1
    faces:str='own'     # own, variant, random
    control:str='ai'    # ai, seat, stress
    scope:str='SEASON'
    window:int=10
    contacts:str='all'
    nvic:int=6
    vary_civ:bool=False
    per_year:int=180
    seed:int=20261223
    def label(self,i):
        if not self.span: return ('','')
        j=i//self.span
        return ('League%02d'%(1+j%self.series),'S%04d'%(1+j//self.series))

@dataclass
class Game:
    label:tuple
    roster:list   # list of ((leader, personality, control), civ)
    enabled:tuple
    won:str
    credited:tuple
    age:int        # seconds from frozen UTC start
    contacts:list
    end:str='VICTORY'
    ok:bool=True

def games(s,total):
    rng=random.Random(s.seed)
    # Pair the same roster across comparisons, independent of other dimensions.
    civ_rng=random.Random(s.seed+1)
    face_rng=random.Random(s.seed+2)
    ctl_rng=random.Random(s.seed+3)
    v=tuple(D['all_victories'] if s.nvic==7 else V[:s.nvic])
    for i in range(total):
        if s.draw=='blocks': draw=LEAD[18*(i%8):18*(1+i%8)]
        elif s.draw=='sample': draw=rng.sample(MAP,18)
        elif s.draw=='duel': draw=MAP[:2]
        else: draw=MAP[:18]
        roster=[]
        for j,h in enumerate(draw):
            choices=D['civilizations'][h] or ['CIVILIZATION_EQUESTRIA']
            c=civ_rng.choice(choices) if s.vary_civ else choices[0]
            p=h
            if s.faces=='variant': p=face_rng.choice(D['personalities'][h])
            if s.faces=='random': p=face_rng.choice(MAP)
            mode='AI'
            if s.control=='seat' and j==0: mode=('MIXED' if i%4==0 else 'PLAYER')
            if s.control=='stress': mode=ctl_rng.choice(['AI','PLAYER','MIXED'])
            roster.append(((h,p,mode),c))
        links=list(combinations(range(len(draw)),2))
        if s.contacts=='ring':
            links=[(j,j+1) for j in range(len(draw)-1)]+[(0,len(draw)-1)]
        if s.contacts=='none': links=[]
        yield Game(s.label(i),roster,v,v[(i//len(draw)+i)%len(v)],(i%len(draw),),
                   i*365*86400//s.per_year,links)

class Stage:
    def __init__(self,s,cut='off'):
        self.s=s;self.cut=cut
        self.ids=set(); self.labels=set(); self.active=set(); self.ending=set()
        self.met=set(); self.together=set();self.rows=set();self.wins=Counter();self.unverified=Counter()
        self.winning=set();self.verified_total=self.unverified_total=0
        self.lbl=self.ld=self.strat_ld=self.vb=self.wb=self.eb=self.work=self.basework=0
        self.seen=self.outside=self.history=self.used=0
    def add(self,g):
        if self.s.window==0 or self.seen>=5000: return
        self.seen+=1
        if not g.ok: return
        stale=not (0<=g.age<=365*86400)
        if self.cut=='both' and stale: return
        self.history+=1
        label=g.label
        inside=in_scope(label,self.s.label(0),self.s.scope)
        self.outside+=int(not inside)
        strategy=inside and (self.s.window<0 or self.used<min(1000,self.s.window))
        if self.cut=='strategy' and stale: strategy=False
        if label not in self.labels:
            self.labels.add(label);self.lbl+=label_bytes(label)
        ids=[z[0] for z in g.roster]
        m=len(ids)
        self.work+=m*(1+len(g.enabled))+m
        self.basework+=m*(1+len(g.enabled))+m
        for h in ids:
            if h not in self.ids:
                self.ids.add(h);self.ld+=leader_bytes(h)
        credit={g.roster[j] for j in g.credited}
        for h,c in set(g.roster):
            won=(h,c) in credit and bool(g.won)
            for k in g.enabled+((g.won,) if won and g.won not in g.enabled else ()):
                key=(h,label,c,k)
                if key not in self.rows:
                    self.rows.add(key);self.vb+=victory_bytes(key)
                if won and k==g.won:
                    if key not in self.winning:
                        self.winning.add(key);self.wb+=victory_bytes(key)
                    if k in g.enabled:
                        self.wins[key]+=1;self.verified_total+=1
                    else:
                        self.unverified[key]+=1;self.unverified_total+=1
        if not strategy: return
        self.used+=1
        for h in ids:
            if h not in self.active:
                self.active.add(h);self.strat_ld+=leader_bytes(h)
        self.work+=m*m+len(g.contacts)+m+sum(h[2]=='MIXED' for h in ids)
        for a,b in combinations(ids,2):
            self.together.add((a,b));self.together.add((b,a))
        for j,k in g.contacts:
            a,b=ids[j],ids[k];self.met.add((a,b));self.met.add((b,a))
        if g.end not in self.ending:
            self.ending.add(g.end);self.eb+=ending_bytes(g.end)
    def measure(self,count):
        pb=pair_bytes(len(self.met))
        core=self.ld+self.lbl+pb+self.eb
        vals=dict(labels=len(self.labels),leaders=len(self.ids),pairs=len(self.met),
                  victories=len(self.rows),endings=len(self.ending),work=self.work,
                  intermediate_pairs=len(self.together),bytes=core+self.vb)
        full=[k for k in LIMITS if vals[k]>LIMITS[k]]
        compact=dict(vals,victories=len(self.winning),bytes=core+self.wb)
        strat=dict(vals,labels=0,leaders=len(self.active),victories=0,bytes=self.strat_ld+pb+self.eb)
        hist=dict(vals,pairs=0,endings=0,intermediate_pairs=0,bytes=self.ld+self.lbl+self.vb,
                  work=self.basework)
        def ok(a): return int(all(a[k]<=LIMITS[k] for k in LIMITS))
        return dict(case=self.s.name,cut=self.cut,games=count,seen=self.seen,beyond=max(0,count-self.seen),
            history=self.history,outside=self.outside,used=self.used,**vals,
            label_B=self.lbl,leader_B=self.ld,pair_B=pb,ending_B=self.eb,victory_B=self.vb,
            limits='+'.join(full) or 'fits',strategy_B=strat['bytes'],strategy_fit=ok(strat),
            history_B=hist['bytes'],history_fit=ok(hist),winning_keys=len(self.winning),
            win_credits=self.verified_total,unverified_credits=self.unverified_total,
            compact_B=compact['bytes'],compact_fit=ok(compact),
            projected_state=('OFF' if not self.s.window else 'EMPTY' if not self.history else
                             'SEEDED' if not full else 'WINS_ONLY' if ok(compact) else 'REFUSED'))

def run(s,amount,cut='off'):
    t=Stage(s,cut)
    for g in games(s,min(5000,amount)): t.add(g)
    return t,t.measure(amount)

CASES=[
    Setup('coverage144'),Setup('coverage144_7',nvic=7),
    Setup('repeat18',draw='fixed',span=0), Setup('duel_labels',draw='duel',span=1),
    Setup('mapped142',draw='sample',span=0),
    Setup('season32',draw='sample',span=32,series=4),
    Setup('variant32',draw='sample',span=32,series=4,faces='variant'),
    Setup('seat32',draw='sample',span=32,series=4,faces='variant',control='seat',vary_civ=True),
    Setup('series10',draw='sample',span=32,series=4,faces='variant',control='seat',vary_civ=True,scope='SERIES'),
    Setup('all10',draw='sample',span=32,series=4,faces='variant',control='seat',vary_civ=True,scope='ALL'),
    Setup('seriesMax',draw='sample',span=32,series=4,faces='variant',control='seat',vary_civ=True,scope='SERIES',window=-1),
    Setup('allMax',draw='sample',span=32,series=4,faces='variant',control='seat',vary_civ=True,scope='ALL',window=-1),
    Setup('dense',draw='sample',span=0,control='stress',window=-1),
    Setup('sparse',draw='sample',span=0,control='stress',window=-1,contacts='ring'),
    Setup('randFace',draw='sample',span=0,faces='random'),
    Setup('sevenSingle',draw='sample',span=1,nvic=7),
    Setup('singleLabel',draw='sample',span=0,window=-1),
    Setup('seatOnly32',draw='sample',span=32,series=4,faces='variant',control='seat'),
    Setup('mapped8',draw='sample',span=8),
    Setup('seasonMax',draw='sample',span=32,series=4,faces='variant',control='seat',vary_civ=True,window=-1),
    Setup('mappedSingle',draw='sample',span=1)]
def sweep(s,limit=5000):
    t=Stage(s);events={};rows=[];prev=None
    for count,g in enumerate(games(s,limit),1):
        t.add(g)
        r=t.measure(count);reason=[]
        for k in LIMITS:
            if k not in events and r[k]>LIMITS[k]:
                events[k]=count;reason.append(k)
        if not r['compact_fit'] and 'compact' not in events:
            events['compact']=count;reason.append('compact')
        if reason and prev and (not rows or rows[-1]['games']!=count-1): rows.append(prev)
        if reason or count in (1,10,100,250,400,500,600,607,608,1000,2000,3000,4000,5000):
            rows.append(r)
        prev=r
    return rows,dict(case=s.name,first=min([events.get(k,limit+1) for k in LIMITS]+[limit+1]) if events else '',
                     **{k:events.get(k,'') for k in list(LIMITS)+['compact']})
def write(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def ageing():
    rows=[]
    for s,amount in [(CASES[0],608),(CASES[11],1000),(CASES[2],1000),(CASES[0],1000)]:
        for freq in ([180,730] if s==CASES[0] else [180]):
            opt=Setup(**dict(vars(s),per_year=freq))
            full,_=run(opt,amount)
            for cut in ('off','strategy','both'):
                t,r=run(opt,amount,cut)
                rows.append(dict(per_year=freq,lost_verified_keys=len(set(full.wins)-set(t.wins)),
                    lost_leader_type_pairs=len({(h[0],v) for h,l,c,v in full.wins}-{(h[0],v) for h,l,c,v in t.wins}),**r))
    return rows
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'results')
    p.add_argument('--case',choices=[s.name for s in CASES]);p.add_argument('--games',type=int,default=608)
    p.add_argument('--scope',choices=['SEASON','SERIES','ALL']);p.add_argument('--window',type=int)
    p.add_argument('--per-year',type=int);p.add_argument('--cut',choices=['off','strategy','both'],default='off')
    args=p.parse_args()
    if args.case:
        s=next(s for s in CASES if s.name==args.case)
        changes={key:getattr(args,key) for key in ('scope','window','per_year') if getattr(args,key) is not None}
        print(json.dumps(run(Setup(**dict(vars(s),**changes)),args.games,args.cut)[1],indent=2));return
    args.out.mkdir(exist_ok=True,parents=True)
    results=[];thresholds=[]
    for s in CASES:
        rows,first=sweep(s);results+=rows;thresholds.append(first);print(first,flush=True)
    write(args.out/'sweeps.csv',results);write(args.out/'thresholds.csv',thresholds);write(args.out/'age.csv',ageing())
    write(args.out/'cases.csv',[vars(s) for s in CASES])
if __name__=='__main__': main()
