import subprocess, random, collections, sys
exe=sys.argv[1]
R=random.Random(20261222)
rows=[]
totals=collections.Counter()
routes=collections.defaultdict(collections.Counter)
for i in range(10000,0,-1):
    end=R.choice(['RETIRED','VICTORY','VICTORY','TIME','RISE_FALL','OTHER','DEFEAT'])
    ids=R.sample(range(20),R.randint(1,20))
    winner=R.choice(ids+[-1]) if end=='VICTORY' else -1
    route="V%d"%R.randrange(12) if end=='VICTORY' else '.'
    players=[("L%d"%R.randrange(64),k,R.choice(ids+[-1]),R.randrange(-1,2)) for k in ids]
    enabled=["V%d"%R.randrange(12) for _ in range(R.randrange(15))]
    rows.append(f"{i} {end} {route} {winner} {len(ids)} {len(enabled)}")
    for p in players:rows.append("%s %d %d %d"%p)
    rows.append(" ".join(enabled))
    wins={p for p,k,team,alive in players if winner!=-1 and (k==winner or (team==winner and alive==1))}
    for leader in {x[0] for x in players}:
        totals[leader]+=1
        for key in set(enabled):
            r=routes[leader,key]
            r['enabled']+=1
            if end=='RETIRED':r['retired']+=1
        if leader in wins:
            routes[leader,route]['wins' if route in enabled else 'unknown']+=1
expect=[f'{k} {v}' for k,v in totals.items()]
for (leader,route),v in routes.items():
    expect.append(' '.join([leader,route]+[str(v[x]) for x in ['enabled','retired','wins','unknown']]))
p=subprocess.run([exe],input='\n'.join(rows)+'\n',text=True,capture_output=True)
assert p.returncode==0,p.stderr
assert sorted(expect)==sorted(p.stdout.splitlines())
print('PASS totals + per-route counters, 10,000 descending games,',sum(totals.values()),'deduplicated appearances and',len(routes),'leader-route keys')
bad=['4 VICTORY X 2 1 2 A 1 1 1 X T','4 TIME X 2 1 2 A 1 1 1 X T','6 TIME . -1 1 0 A 1 1 1','4 OTHER . -1 1 0 A 1 4 1','4 RETIRED . -1 1 0 A 1 1 2','4 VICTORY X 0 2 0 A 0 0 0 B 0 0 0','4 BAD . -1 1 0 A 0 0 1','4 TIME . -1 1 0 '+'A'*128+' 0 0 1','0 TIME . -1 1 0 A 1 1 1']
for line in bad:
    proc=subprocess.run([exe],input='6 VICTORY A 0 1 1 A 0 0 1 A\n'+line+'\n',text=True,capture_output=True)
    assert proc.returncode==2 and proc.stdout=='',(line,proc)
print('PASS nine invalid games poison summary; no outputs')
for n,m,code in [(512,16,0),(513,1,2),(512,17,2),(1,128,0),(4096,1,0)]:
    s=f'1 TIME . -1 {n} {m}\n'+'\n'.join(f'L{i%512 if n==4096 else i} {i} {i} 1' for i in range(n))+'\n'+' '.join(f'V{i}' for i in range(m))+'\n'
    proc=subprocess.run([exe],input=s,text=True,capture_output=True)
    assert proc.returncode==code and (code==0 or not proc.stdout), (n,m,proc.returncode)
print('PASS caps at 512 leaders, 8192 pairs, 128 routes, 4096 participant rows')
for line in ["3 VICTORY", "1 TIME . -1 -2 0", "1 TIME . -1 1 -1"]:
    proc=subprocess.run([exe],input='6 VICTORY A 0 1 1 A 0 0 1 A\n'+line+'\n',text=True,capture_output=True)
    assert proc.returncode==4 and not proc.stdout
print('PASS truncated and negative-size inputs refused')
