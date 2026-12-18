"""Generate a self-contained HTML view of measured data and SQLite replays."""
import csv
import json
from contextlib import closing
from pathlib import Path

import seed_lab as lab
from seed_lab import A, N, R, DEFAULT_CONTEXT as CTX

HERE = Path(__file__).resolve().parent


def row(g):
    an, nr = g.evaluate(0, 1), g.evaluate(1, 2)
    return [*an, *nr, *g.evidence(g.active(1)[2], R[1])]


def cases():
    data = {}
    alt = (N[0], "LEADERPERSONALITY_NERATH_LAB_VARIANT")
    for leader in (N, alt):
        for index, roster in enumerate([(leader, R), (leader,), (R,), ()]):
            for mode in lab.MODES:
                key = f"{int(leader == alt)}-{index}-{mode}"
                with closing(lab.example_archive()) as archive:
                    if leader == alt:
                        lab.record(archive, CTX._replace(game_id="0000000000000010"),
                                   [(alt[1], R[1], 30)])
                    g = lab.open_loop(archive, summonable=roster, mode=mode)
                    with closing(g.db):
                        g.join(1, leader, 30)
                        saved = g.image()
                        lab.record(archive, CTX._replace(game_id="0000000000000002"),
                                   [(leader[1], R[1], 40)])
                        g.join(2, R, 65)
                        original = row(g)
                    future = lab.open_loop(archive, summonable=roster, mode=mode,
                                           ctx=CTX._replace(game_id="f000000000000002"))
                    with closing(future.db):
                        future.join(1, leader, 30)
                        future.join(2, R, 65)
                        new = row(future)
                replay = lab.Loop.restore(saved)
                with closing(replay.db):
                    replay.join(2, R, 65)
                    if row(replay) != original:
                        raise RuntimeError(key)
                    data[key] = [original, row(replay), new]
    return data


HTML = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width, initial-scale=1">
<title>Who remembers the late arrivals?</title>
<style>
*{box-sizing:border-box}body{background:#f4f3ec;color:#142e33;font:16px/1.5 system-ui,sans-serif;margin:0}
main{max-width:1040px;margin:auto;padding:36px 24px 60px}
header{border-top:5px solid #146759;padding:20px 0 6px}
small,label,th{font-size:.79rem;font-weight:680;letter-spacing:.025em}
small{color:#146759}h1,h2{font-family:Georgia,serif;font-weight:normal;line-height:1.12;letter-spacing:-.025em}
h1{font-size:clamp(2.2rem,5vw,3.5rem);margin:14px 0}h2{font-size:2rem;margin:0 0 14px}
p{max-width:80ch;margin:.6em 0 1.1em}section{background:#fffefa;border:1px solid #d8ded8;padding:24px;margin-top:18px}
.controls{display:flex;gap:12px;flex-wrap:wrap;margin:20px 0 12px}
label{display:grid;gap:4px;flex:1 1 180px}select{font:inherit;font-size:.95rem;background:white;color:#142e33;padding:.55rem;border:1px solid #87a4a0;border-radius:4px;width:100%}
table{width:100%;border-collapse:collapse;margin:12px 0;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid #d8ded8;text-align:right;padding:10px 5px}th{color:#42595e}
td:first-child,th:first-child{text-align:left}tr.hl{background:#e4f2ec}strong{color:#126253}
.note{font-size:.89rem;color:#43575c}#summary{border-left:4px solid #157463;background:#eef5ef;padding:12px 15px}
.bar{height:14px;background:#edf0ed;position:relative}.bar i{display:block;height:100%;background:#187567}
.bar b{height:22px;top:-4px;position:absolute;width:2px;background:#1f3440}.bar i.over{background:#bb4c2d}
.track{width:33%}.warn{color:#a0391e;font-weight:bold}footer{font-size:.86rem;color:#415556;margin:16px 0}
input[type=range]{accent-color:#146759;width:100%}#size{font-size:1.05rem}output{font-weight:bold}
@media(max-width:620px){main{padding:12px 10px}section{padding:12px 9px}th,td{font-size:.76rem;padding:9px 2px}
td:first-child{max-width:85px}th{letter-spacing:0}.track{width:23%}h2{font-size:1.6rem}}
</style>
<main><header><small>CIVILIZATION IS MAGIC &nbsp; / &nbsp; ROUND 2 RESEARCH</small>
<h1>Who remembers the late arrivals?</h1>
<p>Aqasha starts the Loop. Nerath joins on turn 30. Rusa Imperio joins on turn 65.
A record added to the archive between their arrivals lets us test which world can see it.</p></header>
<section><h2>Replay the same Loop</h2>
<div class=controls>
<label>Seed policy<select id=mode></select></label>
<label>Expected arrivals at creation<select id=roster><option>Both</option><option>Nerath only</option><option>Rusa only</option><option>Neither</option></select></label>
<label>Nerath’s personality<select id=variant><option>Original</option><option>Alternate (synthetic)</option></select></label>
</div>
<p class=note id=story></p>
<div id=summary aria-live=polite></div>
<table><thead><tr><th>Nerath → Rusa</th><th>Sum</th><th>Games</th><th>Memory</th><th>Lore</th><th>Total</th></tr></thead><tbody id=out></tbody></table>
<p class=note>Each row shows war utility relative to peace. Memory uses 20% of the signed mean, rounded once.
The XML adds +8 each way between Aqasha and Nerath and zero for Rusa. A zero with two games means cancellation.
A zero with no games means missing evidence.</p></section>
<section><h2>What fits inside 16 MiB?</h2>
<p>Compare complete experimental images for a fixed pool of 144 personalities.
The benchmark starts with 18 leaders and allows 30 more. It uses the original personalities and a complete roster for the two named pairs.</p>
<label id=size><span><output id=amount></output> eligible scores</span>
<input type=range min=0 max=6 value=4 step=1 id=level></label>
<table><thead><tr><th>Policy</th><th class=track>Image size</th><th>MiB</th><th>Seed ms</th><th>N→R µs</th></tr></thead><tbody id=cost></tbody></table>
<p class=note id=legend></p>
<p class=note>Brown bars exceed the hard limit. The highlighted row follows the policy above.
Uncapped staging exposes rejected sizes. Seed time includes staging. Lookup time is a median of seven batches of 100 warm pair queries.
Founders only returns a miss for N→R. Times describe this host run.</p></section>
<footer>Offline snapshot · Python 3.12.16 · SQLite 3.55.0 · December 18, 2026<br>
The controls select precomputed SQLite runs. The accompanying Python laboratory regenerates the data.
The game’s version-1 schema remains unchanged.</footer></main>
<script>
const data=CASES, measurements=MEASURED;
const names={start:'Founders only',all:'All scores',either:'Either possible',both:'Both possible',hybrid:'Founder detail + sums',compact:'All pair sums'};
const el=id=>document.getElementById(id), modes=Object.keys(names), signed=n=>n>0?'+'+n:n;
modes.forEach(m=>el('mode').add(new Option(names[m],m)));el('mode').value='compact';
const sizes=[...new Set(measurements.map(r=>+r.scores))];el('level').max=sizes.length-1;
function render(){
const m=el('mode').value,v=el('variant').selectedIndex,i=el('roster').selectedIndex;
const rows=data[v+'-'+i+'-'+m], [a,l,n]=rows[0];
el('story').textContent=(v?'The alternate personality has +30 toward Rusa. Aqasha has no memory of this variant.':'The archive starts with Aqasha → Nerath +40 and Nerath → Rusa −40.')+' After the turn-30 save, another game adds +40 toward Rusa for the selected personality.';
el('summary').innerHTML='Aqasha → Nerath totals <strong>'+signed(a+l)+'</strong> ('+signed(a)+' memory, '+signed(l)+' lore). Nerath → Rusa stays at <strong>'+signed(n)+'</strong> after reload. A new Loop gets <strong>'+signed(rows[2][2])+'</strong>.';
el('out').innerHTML=rows.map((r,j)=>'<tr><td>'+['Uninterrupted','Reload turn 30','New Loop'][j]+'</td><td>'+signed(r[4])+'</td><td>'+r[5]+'</td><td>'+signed(r[2])+'</td><td>'+signed(r[3])+'</td><td><b>'+signed(r[2]+r[3])+'</b></td></tr>').join('');
const size=sizes[+el('level').value],stats=measurements.filter(r=>+r.scores===size),max=Math.max(18,...stats.map(r=>+r.image_mib))*1.035;
el('amount').value=size.toLocaleString('en-US');el('level').setAttribute('aria-valuetext',el('amount').value+' scores');
el('cost').innerHTML=stats.map(r=>{let over=+r.fits_16mib===0;
return '<tr class="'+(m===r.mode?'hl':'')+'"><td>'+names[r.mode]+'</td><td><div class=bar><i class="'+(over?'over':'')+'" style="width:'+100*r.image_mib/max+'%"></i><b style="left:'+1600/max+'%"></b></div></td><td class="'+(over?'warn':'')+'">'+(+r.image_mib).toFixed(2)+'</td><td>'+Math.round(r.seed_ms)+'</td><td>'+(+r.nr_us).toFixed(2)+'</td></tr>'}).join('');
el('legend').textContent='The vertical mark is 16 MiB. The scale runs from 0 to '+max.toFixed(1)+' MiB. '+stats.filter(r=>+r.fits_16mib).length+' of six fit the hard limit, and '+stats.filter(r=>+r.fits_12mib).length+' fit the proposed 12 MiB opening budget.';
}
document.querySelectorAll('select,input').forEach(x=>x.addEventListener('input',render));render();
</script></html>"""


def main():
    with (HERE / "measurements.csv").open(encoding="ascii", newline="") as f:
        data = list(csv.DictReader(f))
    out = HTML.replace("CASES", json.dumps(cases())).replace("MEASURED", json.dumps(data))
    (Path.cwd() / "Loop-Seed-Explorer.html").write_text(out, encoding="utf8")


if __name__ == "__main__":
    main()
