"""Standalone, network-free reader for the deduplicated roster comparison."""

import json


def write_dashboard(path, data):
    # Never interpolate XML strings into markup or executable JavaScript.
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    path.write_text(_PAGE.replace("__ROSTER_JSON__", payload.replace("<", r"\u003c")),
                    encoding="utf-8")


_PAGE = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>UWAI roster impact · MLPCiv</title>
<style>
*{box-sizing:border-box}
:root{--ink:#142d3b;--sub:#495e68;--accent:#00655d;--line:#d9e2e1;--paper:#fff}
body{background:#f1f5f4;color:var(--ink);font:15px/1.45 system-ui,sans-serif;margin:0}
main{max-width:1220px;margin:0 auto;padding:26px 30px}
header,.row,.filters,.shortcuts{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.row{justify-content:space-between}
h1,h2,p{margin:0}
h1{font:normal clamp(32px,4vw,48px)/1.2 Georgia,serif;letter-spacing:-.04em}
h2{font-size:18px;letter-spacing:-.02em}
small,.note,details,.desc{color:var(--sub);font-size:13px}
.kicker,label,legend{color:var(--sub);font-weight:700;font-size:12px;letter-spacing:.03em}
.kicker{letter-spacing:.13em;text-transform:uppercase;color:var(--accent);margin-bottom:4px}
section{background:var(--paper);border:1px solid var(--line);border-radius:12px;margin:16px 0;overflow:hidden}
.pad{padding:16px 20px}
label{display:block;min-width:0}
select,input,button{font:normal 14px system-ui,sans-serif;color:var(--ink);min-width:0;max-width:100%;background:#fff;border:1px solid #b9c9cb;border-radius:6px;padding:8px}
button,select,summary{cursor:pointer}
button:hover,select:hover{border-color:var(--accent)}
button[aria-pressed=true]{color:#fff;background:var(--accent);border-color:var(--accent)}
:focus-visible{outline:3px solid #bb6814;outline-offset:2px}
.grid{display:grid;grid-template-columns:1fr 1.65fr auto;gap:15px;align-items:end}
.grid select{display:block;width:100%;margin-top:4px}
fieldset{min-width:0;border:0;margin:0;padding:0}
legend{padding:0;margin-bottom:4px}
#blends{display:flex;gap:3px}
#blends button{flex:1;min-width:47px;padding:9px 5px;font-size:13px}
#description{margin-top:12px}
.shortcuts{gap:6px;margin-top:14px}
.shortcuts button{border-radius:18px;font-size:12px;padding:4px 11px}
.summary{background:#e6f2ef;border-bottom:1px solid #c8dcda}
.filters{gap:8px}
.filters select,.filters input{font-size:13px;width:158px}
#metric{overflow-wrap:anywhere;font:600 15px/1.35 ui-monospace,monospace}
#hint{margin-top:3px;max-width:550px}
.scroll{overflow:auto;max-height:610px}
table{border-spacing:0;width:100%;text-align:right;font-size:14px;font-variant-numeric:tabular-nums}
td,th{padding:10px 14px;white-space:nowrap;border-bottom:1px solid #e5ebea}
td:last-child,th:last-child{padding-right:20px}
th:first-child,td:first-child{text-align:left;padding-left:20px;position:sticky;left:0;z-index:1;background:white}
th{font-weight:600}
thead th{position:sticky;top:0;background:#fff;z-index:2;font-size:13px;color:var(--sub)}
thead th:first-child{z-index:3}
#values th:first-child{min-width:190px;max-width:265px;overflow-wrap:anywhere;white-space:normal}
#values tbody th small{display:block;font-weight:400;font-size:11px}
#values td{min-width:108px}
#baseline th,#baseline td{background:#f7f9f9}
#baseline tr:first-child{font-weight:700}
#baseline tr:last-child{color:var(--sub);font-size:13px}
#values tbody tr:hover>*{background:#faf8ef}
.diff{color:#005f57;font-weight:700}
.marker{color:var(--sub);font-weight:400}
.added{color:#705216}
#match{padding:10px 20px;font-size:13px;color:var(--sub)}
#stats tr:last-child>*{border-bottom:0}
#stats .active{background:#dfefeb;color:var(--accent);font-weight:700}
#stats td,#stats th{padding-block:8px}
details{margin-top:14px}
summary{font-weight:650;color:var(--accent)}
details p{margin:6px 0}
@media(max-width:1000px){.grid{grid-template-columns:1fr 1.6fr}fieldset{grid-column:1/-1}
#blends{max-width:420px}.filters{width:100%}}
@media(max-width:640px){main{padding:16px 10px}header{gap:6px}.grid{grid-template-columns:100%;gap:9px}
.pad{padding:14px}td,th,th:first-child,td:first-child{padding:9px 10px}
#values th:first-child{min-width:114px;max-width:126px}
.filters select,.filters input{flex:1;width:44%}.scroll{max-height:65vh}
#stats th:first-child{white-space:normal;min-width:112px;max-width:120px}
#stats td{min-width:50px}.shortcuts{gap:4px}.shortcuts button{padding:5px 8px}
#match{padding:10px 14px}}
</style>
<main>
<header>
 <div><div class="kicker">MLPCiv &nbsp; / &nbsp; Personality analysis</div><h1>UWAI roster impact</h1></div>
 <p class="note" id="size"></p>
</header>
<section class="pad">
 <div class="grid">
  <label>Scenario<select id="scenario"></select></label>
  <label>Field or derived value<select id="field"></select></label>
  <fieldset><legend>Personality blend</legend><div id="blends"></div></fieldset>
 </div>
 <p id="description" class="desc"></p>
 <div class="shortcuts" id="shortcuts"></div>
</section>
<section>
 <div class="pad row summary">
  <div><h2 id="metric"></h2><p class="note" id="hint"></p></div>
  <div class="filters">
   <select id="subset" aria-label="Profile set">
    <option value="sample">Featured originals</option><option value="original">All originals</option>
    <option value="added">Added profiles</option><option value="different">Changed originals</option>
    <option value="all">All profiles</option>
   </select>
   <input id="query" type="search" placeholder="Find leader or profile" aria-label="Find a leader or profile across the roster">
  </div>
 </div>
 <div class="scroll" tabindex="0" role="region" aria-label="Profile comparison by policy">
  <table id="values" aria-labelledby="metric">
   <thead><tr id="head"><th scope="col">Profile</th></tr></thead>
   <tbody id="baseline"></tbody>
   <tbody id="rows"></tbody>
  </table>
 </div>
 <p id="match" role="status"></p>
</section>
<section>
 <div class="row pad">
  <div><h2>Across the roster</h2><p class="note">All stock fields, regardless of the filters above. The highlight follows the selected blend.</p></div>
  <label>Policy &nbsp;<select id="policy"></select></label>
 </div>
 <div class="scroll" tabindex="0" role="region" aria-label="All stock fields by blend">
  <table id="stats" aria-label="Roster impact at each blend"></table>
 </div>
</section>
<details open>
 <summary>Reading the comparison</summary>
 <p>Each column compares the same policy before and after the scenario. Arrows mark changes. New profiles have only an after value. The roster median guides blending for stock fields. Derived values use the resulting inputs.</p>
 <p>At 0%, ordinary blended values use the rounded median. The game also clears favorite civics and religions for non-barbarian leaders. At 100%, blending is bypassed. Median comparisons remain visible for reference.</p>
 <p>The five additional wonder fields and derived UWAI controls project a future combined DLL. Utility ticks are in units of 1/2048. Values describe AI inputs. Actual play also depends on game state and team decisions.</p>
 <div id="methods"></div>
</details>
</main>
<script type="application/json" id="data">__ROSTER_JSON__</script>
<script>
"use strict";
const $=id=>document.getElementById(id), d=JSON.parse($("data").textContent);
const policies=Object.keys(d.policies), labels={registered:"Registered",leader:"Equal shares",
 probability:"Selection",fixed:"Fixed",pooled:"Pooled"};
const featured=["AQASHA","NERATH","RUSA","CELESTIA","LUNA","PIMEDASUS","SWEETDREAMS","SOMBRA"]
 .map(k=>"LEADERPERSONALITY_"+k);
const titles={RUSA:"Rusa Imperio",SWEETDREAMS:"Sweet Dreams",SOMBRA:"King Sombra"};
const quick=[
 ["Limited war","iLimitedWarRand"],["Domination","iDominationVictoryWeight"],
 ["Annoyed","NoWarAttitudeProbs.ATTITUDE_ANNOYED"],["Cautious","NoWarAttitudeProbs.ATTITUDE_CAUTIOUS"],
 ["Peace weight","iBasePeaceWeight"],["Make peace","iMakePeaceRand"],
 ["Vengefulness","iUWAINemesisVengefulness"],["War pride","iUWAIWarPridePercent"]];
function pretty(key){return key.toLowerCase().replaceAll("_"," ").replace(/\b[a-z]/g,c=>c.toUpperCase())}
function add(parent,tag,text,cls){
 const node=document.createElement(tag);
 if(cls)node.className=cls;
 if(text!=null)node.textContent=text;
 parent.append(node);
 return node;
}
function opt(parent,value,title){add(parent,"option",title).value=value}
function header(row,title,scope){const el=add(row,"th",title);el.scope=scope;return el}
function button(parent,label,fn){const b=add(parent,"button",label);b.onclick=fn;return b}
let blend=d.blends.includes(50)?50:d.blends[0];
for(const key of Object.keys(d.scenarios))opt($("scenario"),key,pretty(key));
if(d.scenarios.six_duplicates)$("scenario").value="six_duplicates";
for(const id of policies){
 const name=labels[id]||id;
 header($("head"),name,"col").title=d.policies[id];
 opt($("policy"),id,name);
 const p=add($("methods"),"p");
 add(p,"b",name+" · ");p.append(d.policies[id]);
}
const blendButtons=d.blends.map(n=>button($("blends"),n+"%",()=>{blend=n;render()}));
const shortcuts=quick.filter(([,key])=>d.fields.includes(key)).map(([label,key])=>{
 return [button($("shortcuts"),label,()=>{$("field").value=key;render()}),key];
});
const groups=new Map(), wonder=new Set(["iWonderSmallEmpireBuildTurnLimitRand","iWonderPeacefulBuildTurnLimitRand",
 "iWonderHighProductiveCityAttemptRand","iWonderUnlockTechBonusWeight","iUWAIWonderOpportunityCostWeight"]);
for(const key of d.fields){
 const group=wonder.has(key)?"Projected wonder fields":
 key==="TeamPrideInput"||key.includes("UWAI")?"Projected UWAI inputs and results":
 key.includes(".")?key.split(".")[0]:"Scalar fields";
 if(!groups.has(group))groups.set(group,[]);
 groups.get(group).push(key);
}
for(const [name,fields] of groups){
 const group=add($("field"),"optgroup");group.label=name;
 for(const key of fields.sort())opt(group,key,key);
}
if(d.fields.includes("iLimitedWarRand"))$("field").value="iLimitedWarRand";
function format(value){
 if(value==null)return "—";
 return typeof value==="number" ? String(Math.round(value*10000)/10000) : value;
}
function cell(row,[a,b]){
 const el=add(row,"td");
 if(a===b){el.textContent=format(a);return}
 if(a==null||b==null){add(el,"span",a==null?"New · "+format(b):format(a)+" · removed","added");return}
 add(el,"span",format(a)+" → ","marker");add(el,"span",format(b),"diff");
}
function stats(run){
 const table=$("stats");table.replaceChildren();
 const tr=add(add(table,"thead"),"tr");header(tr,"Measure","col");
 for(const n of d.blends)header(tr,n+"%","col").className=n===blend?"active":"";
 const body=add(table,"tbody");
 for(const [label,key] of [["Changed medians","changed_medians"],["Changed profiles","changed_profiles"],
                            ["Changed stock cells","changed_stock_cells"]]){
  const row=add(body,"tr");header(row,label,"row");
  for(const n of d.blends)add(row,"td",run[n][$("policy").value][key],n===blend?"active":"");
 }
}
function render(){
 const id=$("scenario").value, run=d.runs[id], batch=policies.map(p=>run[blend][p]);
 const field=$("field").value, i=d.fields.indexOf(field);
 const get=index=>d.vectors[index]?.[i];
 const medians=batch.map(r=>[get(r.median_before),get(r.median_after)]);
 const before=Object.keys(batch[0].before), after=Object.keys(batch[0].after), originals=new Set(before);
 const names=Array.from(new Set([...before,...after]));
 $("size").textContent=before.length+" → "+after.length+" eligible profiles · "+d.fields.length+" fields and results";
 $("description").textContent=d.scenarios[id];
 $("metric").textContent=field;
 $("hint").textContent=medians[0][0]==null?"Projected UWAI value for the selected profile. No independent median.":
  wonder.has(field)?"Projected wonder field. Omitted values follow the wonder construction input.":
  (blend===100?"Blending is bypassed at 100%. Medians are shown for comparison.":"Values before and after the scenario at "+blend+"% blend.");
 blendButtons.forEach((b,j)=>b.setAttribute("aria-pressed",d.blends[j]===blend));
 for(const [b,key] of shortcuts)b.setAttribute("aria-pressed",key===field);
 const base=$("baseline");base.replaceChildren();
 if(medians.some(([a,b])=>a!=null||b!=null)){
  const row=add(base,"tr");header(row,"Roster median","row");
  medians.forEach(pair=>cell(row,pair));
 }
 const count=add(base,"tr");header(count,"Changed originals","row");
 const changed=batch.map(()=>0), rows=$("rows"), query=$("query").value.trim().toLowerCase();
 rows.replaceChildren();
 const starred=featured.filter(k=>originals.has(k));
 if(!starred.length)starred.push(...before.slice(0,8));
 const scope=$("subset").value, keys=scope==="sample"?starred:names.sort();
 const pairs=new Map();
 for(const key of names){
  const vals=batch.map(r=>[get(r.before[key]),get(r.after[key])]);
  vals.forEach(([a,b],j)=>{if(a!=null&&b!=null&&a!==b)changed[j]++});
  pairs.set(key,vals);
 }
 for(const n of changed)add(count,"td",n);
 for(const key of keys){
  const vals=pairs.get(key), isNew=!originals.has(key), owners=d.profiles[key]||[];
  if(scope==="original"&&isNew||scope==="added"&&!isNew||
     scope==="different"&&!vals.some(([a,b])=>a!=null&&b!=null&&a!==b))continue;
  const code=key.replace(/^LEADERPERSONALITY_/,"");
  const name=titles[code]||pretty(code);
  if(query&&![key,name,...owners].join(" ").toLowerCase().includes(query))continue;
  const row=add(rows,"tr"), h=header(row,name,"row");h.title=key;
  if(!owners.length)add(h,"small","Unlisted profile");
  else if(owners.length>1||owners[0]!=="LEADER_"+code)add(h,"small",owners.map(k=>k.replace(/^LEADER_/,"")).join(", "));
  vals.forEach(pair=>cell(row,pair));
 }
 $("rows").closest(".scroll").scrollTop=0;
 $("match").textContent=(rows.children.length?"Showing "+rows.children.length+" of "+names.length+" profiles. ":"No matching profiles. ")+
  "Counts cover all originals present in both rosters. On small screens, scroll the table sideways.";
 stats(run);
}
for(const key of ["scenario","field","subset","policy"])$(key).onchange=render;
$("query").oninput=()=>{if($("query").value&&$("subset").value==="sample")$("subset").value="all";render()};
render();
</script>
</html>"""
