"""Build the offline comparison view and README chart from the recorded CSV."""
from pathlib import Path
import csv
import json

here = Path(__file__).resolve().parent
with (here / "fragmentation.csv").open() as f:
    rows = list(csv.DictReader(f))
if len(rows) != 110:
    raise ValueError("Expected 22 layouts and five widths")
data = {}
for row in rows:
    shape = row["layout"]
    record = [int(row[k]) for k in ["eligible_nodes","placed_claims","stranded_devices"]]
    data.setdefault(shape,{})[row["width"]] = record

svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 350" font-family="Arial,sans-serif" fill="#12283d"><rect width="960" height="350" rx="16" fill="#f1f5f6"/>',
       '<text x="36" y="48" font-size="26" font-weight="bold">Same 5,000 free devices. How many workers fit?</text>',
       '<text x="36" y="80" font-size="17">Each worker needs eight devices on a single node. Each square represents one device.</text>']
for i,(layout,title) in enumerate([("packed","Packed occupancy"),("even","Even occupancy")]):
    y=114+90*i
    svg.append(f'<text x="36" y="{y+32}" font-size="19" font-weight="bold">{title}</text>')
    for j in range(16):
        color = "#087b68" if (j>=8 if i==0 else j%8>=4) else "#c5d0d9"
        x=255+j*27+(j//8)*22
        svg.append(f'<rect x="{x}" y="{y+8}" width="23" height="30" rx="4" fill="{color}"/>')
    count=data[layout]["8"][1]
    svg.append(f'<text x="912" y="{y+32}" text-anchor="end" font-size="24" font-weight="bold">{count} workers</text>')
svg.append('<rect x="36" y="300" width="15" height="15" rx="3" fill="#087b68"/><rect x="124" y="300" width="15" height="15" rx="3" fill="#c5d0d9"/><text x="59" y="313" font-size="16">Free</text><text x="147" y="313" font-size="16">Busy</text><text x="255" y="313" font-size="16">Two example nodes per row, repeated across 625 pairs.</text></svg>')
(here / "placement.svg").write_text("\n".join(svg))
page = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DRA fleet bench · Allocation explorer</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f6;color:#132b3d;font:16px/1.5 system-ui,sans-serif}main{max-width:980px;margin:auto;padding:5vw 24px}header,section,footer,.flex{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:14px}header,footer{font-size:14px}header{border-bottom:1px solid #c5d3da;padding-bottom:16px}a{color:#006958}h1{font-size:clamp(32px,5.6vw,56px);line-height:1.07;letter-spacing:-.04em;margin:42px 0 16px}p{max-width:710px;color:#40596a}button,select{font:inherit;color:inherit;background:white;border:1px solid #afc2cc;padding:9px 16px;border-radius:7px;cursor:pointer}button[aria-pressed=true]{background:#16354a;color:white}label{display:block;font-weight:600;margin-bottom:8px}section{margin:32px 0}article{padding:22px 24px;margin:12px 0;border-radius:13px;background:white}strong{font-size:22px}small{color:#425c70;font-size:14px}.bar{height:15px;background:#e3eaed;border-radius:5px;overflow:hidden;margin:14px 0 9px}.bar div{height:100%;background:#087b68}footer{padding-top:18px}#hint{margin:25px 0 10px;font-size:18px;font-weight:600}#width{display:flex;gap:5px}button:focus-visible,select:focus-visible{outline:3px solid #ea752c}
h2{font-size:clamp(25px,4vw,38px);letter-spacing:-.035em;line-height:1.15;margin:12px 0}
h3{font-size:28px;margin:2px 0 18px}
.second{border-top:1px solid #c5d3da;padding-top:36px;margin-top:46px;margin-bottom:14px}
#pairs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:14px}
.node{font-size:13px;color:#506779;margin-top:12px}
.slots{display:grid;grid-template-columns:repeat(8,1fr);gap:4px;margin-top:4px}
.slot{display:grid;place-items:center;height:36px;background:#e3eaed;border-radius:4px;font:600 14px system-ui;color:#435b6c}
.pod0,.pod1,.pod2{color:white}.pod0{background:#087b68}.pod1{background:#345d9d}.pod2{background:#8a4770}
.timeline{margin:8px 0 18px;display:grid;gap:3px;background:linear-gradient(to right,#e7edef 1px,transparent 1px) 0 0/25% 100%;border-right:1px solid #e7edef}
.tick{display:block;background:#087b68;width:9px;height:4px;border-radius:2px;transform:translateX(-100%)}
</style>
<main><header><b>DRA FLEET BENCH &nbsp; / &nbsp; 01</b><span>1,250 nodes · 10,000 synthetic devices</span></header>
<h1>How far do 5,000 free GPUs go?</h1>
<p>Change the number of devices each worker needs on a single node. Compare three ways to distribute the same 5,000 occupied slots.</p>
<section><div><label id="widthlabel">Devices per worker</label><div id="width" role="group" aria-labelledby="widthlabel"></div></div>
<div><label for="seed">Random layout</label><select id="seed"></select></div></section>
<div id="results" aria-live="polite"></div>
<p>Green shows the share of free devices used by complete claims. Leftover devices may still fit smaller requests. All figures come from recorded allocator trials. This page does not run a cluster.</p>
<section class="second">
<div><small>02 &nbsp; / &nbsp; LIVE SCHEDULER OBSERVATIONS</small>
<h2>Can three Pods share twelve devices?</h2>
<p>Each Pod needs four devices on one node. Choose how the twelve devices are distributed. The two panels show the recorded binding counts after 180 seconds.</p></div>
<div id="shape" role="group" aria-label="Free devices per node"><button id="packed">8 + 4</button> <button id="even">6 + 6</button></div>
</section>
<div id="pairs" aria-live="polite"></div>
<p id="reason"></p>
<p><small>The drawing illustrates one possible assignment. Colors distinguish Pods. The observed binding counts and scheduler explanations come from the live cluster. Gray squares are unused slots.</small></p>
<section class="second"><div><small>03 &nbsp; / &nbsp; CLIENT OBSERVATIONS</small>
<h2>Eight new Pods at each fleet size</h2>
<p>Each mark represents one Pod on a shared 0 to 0.6 second axis. Pods seen in the same poll share a timestamp. Timing includes Pod creation and client polling. These bursts used synthetic devices and carried earlier allocations forward.</p></div></section>
<article id="bursts"></article>
<p><a href="https://github.com/divyanshuprakas-h/dra-fleet-bench/blob/main/LIVE.md">Read the live methodology and limitations</a></p>
<footer><a href="https://github.com/divyanshuprakas-h/dra-fleet-bench/blob/main/RESULTS.md">View experiment log</a><span>Measured 24 December 2026 · 110 recorded cases</span></footer></main>
<script>
const records=DATA;
let width=8;
const byId=id=>document.getElementById(id);
const seed=byId('seed');
for(let n=42;n<=61;n++) seed.add(new Option('Seed '+n,'random-'+n));
for(const n of [1,2,4,5,8]){
 const b=document.createElement('button');b.textContent=n;b.onclick=()=>{width=n;draw()};byId('width').append(b)
}
function draw(){
 for(const b of byId('width').children)b.setAttribute('aria-pressed',Number(b.textContent)===width);
 let html='';
 for(const [k,title] of [['packed','Packed occupancy'],['even','Even occupancy'],[seed.value,'Random occupancy']]){
 const [eligible,placed,left]=records[k][width];
 html+='<article><div class="flex"><b>'+title+'</b><strong>'+placed.toLocaleString('en-US')+' workers</strong></div><div class="bar"><div style="width:'+((5000-left)/50)+'%"></div></div><div class="flex"><small>'+eligible+' eligible nodes at the start</small><small>'+left+' devices left over</small></div></article>'
 }
 const fits=Object.keys(records).filter(k=>k.startsWith('random-')&&records[k][width][1]>=8).length;
 byId('results').innerHTML=html+'<div id="hint">'+fits+' of 20 random layouts fit at least eight workers at this size.</div>';
}
seed.onchange=draw;draw()
const observations=BURSTS;
function changeLayout(even){
 byId('packed').setAttribute('aria-pressed',!even);
 byId('even').setAttribute('aria-pressed',even);
 const sizes=even?[6,6]:[8,4];
 byId('pairs').innerHTML=[false,true].map(group=>{
   const count=even?(group?0:2):3;
   let worker=0;
   const nodes=sizes.map((size,i)=>{
     let cells='';
     for(let n=0;n<size;n++){
       const full=n<4*Math.floor(size/4)&&worker<count;
       cells+='<i class="slot '+(full?'pod'+worker:'')+'">'+(full?'ABC'[worker]:'·')+'</i>';
       if(full&&n%4===3)worker++;
     }
     return '<div class="node">Node '+(i+1)+'<div class="slots" aria-hidden="true">'+cells+'</div></div>'
   }).join('');
   return '<article><small>'+(group?'GROUP MINIMUM 3':'INDEPENDENT')+'</small><h3>'+count+' of 3 bound</h3>'+nodes+'</article>';
 }).join('');
 byId('reason').textContent=even?'Two slots remain on each node after two independent Pods bind. Neither node can fit the third Pod. The group therefore misses its minimum of three.':'Two Pods fit on the eight-device node. The other Pod fits on the four-device node. Both policies allow all three to bind.';
}
byId('packed').onclick=()=>changeLayout(false);
byId('even').onclick=()=>changeLayout(true);
changeLayout(true);
for(const [i,run] of observations.entries()){
 byId('bursts').innerHTML+='<h3>'+(i===0?'First pass':'Repeat')+'</h3>';
 for(const [nodes,times] of Object.entries(run)){
 const last=Math.max(...times);
 const ticks=times.map(t=>'<span class="tick" title="'+t+' seconds" style="margin-left:'+100*t/0.6+'%"></span>').join('');
 byId('bursts').innerHTML+='<div class="flex"><b>'+(Number(nodes)*8).toLocaleString('en-US')+' devices</b><small>'+last.toFixed(3)+' s to observe all eight</small></div><div class="timeline">'+ticks+'</div>';
}}
</script></html>"""
bursts = []
for name in ("bindings.csv", "bindings-repeat.csv"):
    run = {}
    with (here / name).open() as f:
        for row in csv.DictReader(f):
            run.setdefault(row["nodes"], []).append(float(row["observed_seconds"]))
    bursts.append(run)
page = page.replace("=BURSTS;", "="+json.dumps(bursts)+";")
(here / "explorer.html").write_text(page.replace("=DATA;", "="+json.dumps(data,separators=(",",":"))+";"))
