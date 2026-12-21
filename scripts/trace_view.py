#!/usr/bin/env python3
"""Трассировщик сессии botinok: генерирует self-contained HTML-канвас.

По сессии строит интерактивную ленту времени: занятость контекста, дорожки
инструментов, user-ходы, полосы переполнений. Данные — только из папки
сессии (context.json, tools.log, performance.log, artifacts/*overflow*).

Использование:
    python scripts/trace_view.py <папка_сессии> [-o out.html]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.session_trace import load_session  # noqa: E402


HTML = r"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>trace · __ID__</title><style>
:root{--bg:#ffffff;--panel:#f6f8fa;--fg:#1f2328;--dim:#656d76;--grid:#d0d7de;--acc:#0969da}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:13px/1.45 "DejaVu Sans",system-ui,sans-serif}
header{padding:10px 16px;background:var(--panel);border-bottom:1px solid var(--grid);
display:flex;gap:18px;flex-wrap:wrap;align-items:baseline}
header b{color:var(--acc);font-size:15px}header span{color:var(--dim)}
header em{color:#1f2328;font-style:normal}
#wrap{position:relative}canvas{display:block;width:100%;cursor:grab}
#tip{position:absolute;display:none;background:#ffffff;border:1px solid #d0d7de;
border-radius:10px;padding:0;max-width:640px;font-size:12.5px;z-index:5;
pointer-events:none;box-shadow:0 12px 32px rgba(31,35,40,.25);overflow:hidden}
#tip .card{border-left:4px solid #0969da;padding:10px 14px 12px}
#tip .th{display:flex;justify-content:space-between;align-items:baseline;gap:16px;
font-size:14px;font-weight:700;color:#1f2328}
#tip .th span{font-weight:400;color:#656d76;font-size:11.5px;white-space:nowrap}
#tip .props{color:#57606a;font-size:11.5px;margin:3px 0 8px;border-bottom:1px solid #eaeef2;padding-bottom:7px}
#tip .props b{color:#1f2328;font-weight:600}
#tip .lab{font-size:10.5px;text-transform:uppercase;letter-spacing:.05em;color:#8b949e;margin:6px 0 2px}
#tip .arg{font-family:ui-monospace,monospace;font-size:11.5px;color:#0a3069;
white-space:pre-wrap;word-break:break-all;max-height:66px;overflow:hidden}
#tip .txt{color:#424a53;line-height:1.5;max-height:200px;overflow:hidden}
#det{position:fixed;top:0;right:-560px;width:560px;height:100%;background:#ffffff;
border-left:1px solid #d0d7de;padding:14px;overflow:auto;transition:right .18s;z-index:9;
box-shadow:-8px 0 24px rgba(31,35,40,.12)}
#det.open{right:0}#det pre{white-space:pre-wrap;word-break:break-all;color:#0a3069;
background:#f6f8fa;padding:8px;border-radius:6px;max-height:40vh;overflow:auto}
#det .x{float:right;cursor:pointer;color:var(--dim);font-size:16px}
.hint{color:var(--dim);font-size:11px}</style></head><body>
<header><b>__ID__</b><span>модель <em>__MODEL__</em></span><span>окно <em>__LIMIT__</em></span>
<span>инструментов <em id="hC"></em></span><span>user-ходов <em id="hU"></em></span>
<span>пик контекста <em id="hP"></em></span><span>триммов <em id="hT" style="color:#d29922"></em></span><span>переполнений <em id="hR" style="color:#f85149"></em></span>
<span class="hint">колесо — зум · мышь — сдвиг · dblclick — сброс · клик по узлу — детали</span></header>
<div id="wrap"><canvas id="cv"></canvas><div id="tip"></div></div>
<div id="det"><span class="x" onclick="det.classList.remove('open')">✕</span><div id="db"></div></div>
<script>
const D=__DATA__;
const COL={shell_exec:"#bc4c00",web:"#0969da",vision:"#8250df",file_system:"#1a7f37",
code_editor:"#0598bc",image:"#cf222e",tools:"#656d76",session_memory:"#9a6700",
sign_step:"#57606a",skills:"#116329",experience:"#bc4c00"};
const cv=document.getElementById("cv"),cx=cv.getContext("2d"),tip=document.getElementById("tip"),
det=document.getElementById("det"),db=document.getElementById("db");
const LANES=[...new Set(D.calls.map(c=>c.tool))].filter(t=>t!="sign_step").sort((a,b)=>
 D.calls.filter(x=>x.tool==b).length-D.calls.filter(x=>x.tool==a).length);
const CNT={};D.calls.forEach(c=>CNT[c.tool]=(CNT[c.tool]||0)+1);
const LH=34,CH=150,UH=22,PADL=170,PADR=20,RBY=CH+UH+26,TOP=RBY+26;
let W,H=Math.max(400,LANES.length*LH+TOP+40),t0=D.calls[0].t,t1=D.calls[D.calls.length-1].t,v0=t0,v1=t1;
function fit(){W=innerWidth;cv.width=W*devicePixelRatio;cv.height=H*devicePixelRatio;
cv.style.height=H+"px";cx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0);draw();}
addEventListener("resize",fit);
const X=t=>PADL+(t-v0)/(v1-v0)*(W-PADL-PADR);
const Ti=x=>v0+(x-PADL)/(W-PADL-PADR)*(v1-v0);
function fmtT(t){const d=new Date(t),p=n=>(n<10?"0":"")+n;
 return p(d.getHours())+":"+p(d.getMinutes())+":"+p(d.getSeconds())+"."+String(1000+d.getMilliseconds()).slice(1)}
function gridLab(t,st){const d=new Date(t),p=n=>(n<10?"0":"")+n;
 if(st>=60000)return p(d.getHours())+":"+p(d.getMinutes());
 if(st>=1000)return p(d.getMinutes())+":"+p(d.getSeconds());
 return p(d.getSeconds())+"."+String(1000+d.getMilliseconds()).slice(1)}
function dateLab(t){const d=new Date(t),p=n=>(n<10?"0":"")+n;
 return p(d.getDate())+"."+p(d.getMonth()+1)}
function tname(t){const TN={code_editor:"✎ правка кода",file_system:"🗂 файлы",shell_exec:"⌨ терминал",tools:"⚙ инструменты",sign_step:"◆ этапы",skills:"★ скиллы",experience:"📚 опыт",vision:"👁 зрение",session_memory:"📝 память сессии",session_memo:"📝 память сессии",web:"🌐 веб",web_search:"🔍 поиск",web_extract:"🌐 извлечение",image:"🖼 картинка",audio:"♪ аудио",github:"🐙 github",journal:"📋 журнал",curl:"🌐 curl",open_url:"🔗 ссылка"};
 return TN[t]||("🔧 "+t)}
function fmtDur(ms){const s=ms/1000;return s<1?(ms|0)+"мс":s<60?s.toFixed(1)+"с":(s/60).toFixed(1)+"м"}
function clean(s){s=String(s||"");
 s=s.replace(/<(script|style)[^>]*>[\s\S]*?<\/\1>/gi," ");
 s=s.replace(/<!--[\s\S]*?-->/g," ").replace(/<[^>]+>/g," ");
 s=s.replace(/&nbsp;/g," ").replace(/&lt;/g,"<").replace(/&gt;/g,">")
    .replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&amp;/g,"&");
 return s.replace(/[ \t]{2,}/g," ").replace(/\n{3,}/g,"\n\n").trim()
   .replace(/[A-Za-z0-9+\/=]{300,}/g,"[base64…]");}
function esc(s){return s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");}
function fmtArgs(s){try{const o=JSON.parse(s),ks=Object.keys(o);
 if(!ks.length)return "";
 return ks.map(k=>{let v=o[k];if(v===null||v===undefined)return null;
  if(typeof v!="string")v=JSON.stringify(v);
  if(v.length>160)v=v.slice(0,160)+"…";
   return k+": "+v}).filter(Boolean).join("\n");}catch(_){return clean(s)}}
function ss(k,v){let s=typeof v==="string"?v:JSON.stringify(v);
 if(/sha256|hash|_id$/i.test(k||""))return s.slice(0,12)+"…";
 if(s.length>500)s=s.slice(0,500)+"…";
 return s}
function hlines(v,ind,out){out=out||[];ind=ind||"";
 if(v===null||v===undefined)return out;
 if(typeof v==="object"){
  if(Array.isArray(v)){v.forEach(x=>{
   if(x&&typeof x==="object")hlines(x,ind,out);else out.push(ind+"— "+ss("",x))});return out}
  Object.keys(v).forEach(k=>{const x=v[k];
   if(x&&typeof x==="object"){out.push(ind+k+":");hlines(x,ind+"  ",out)}
   else if(typeof x==="string"&&x.includes("\n")){out.push(ind+k+":");
    x.split("\n").forEach(l=>out.push(ind+"  "+(l.length>300?l.slice(0,300)+"…":l)))}
   else out.push(ind+k+": "+ss(k,x))});
  return out}
 out.push(ind+ss("",v));return out}
function human(s){s=String(s||"");const t=s.trim();
 if(t[0]==="{"||t[0]==="["){try{return hlines(JSON.parse(t),"").join("\n")}catch(_){}}
 return clean(s)}
function niceStep(){for(const s of [50,100,200,500,1e3,2e3,5e3,15e3,3e4,6e4,12e4,3e5,6e5,9e5])if((v1-v0)/s<12)return s;return 18e5}
 let nodes=[];
 function miniCard(x,y,w,h,col,txt){
  cx.fillStyle="#ffffff";cx.strokeStyle=col;cx.lineWidth=1;
  if(cx.roundRect){cx.beginPath();cx.roundRect(x,y,w,h,4);cx.fill();cx.stroke();}
  else{cx.fillRect(x,y,w,h);cx.strokeRect(x,y,w,h);}
  cx.fillStyle="#1f2328";cx.font="9px sans-serif";cx.fillText(txt,x+5,y+h-5,w-10);}
 function brief(a,r){let s=human(a)||clean(r);
  const L=s.split("\n").filter(l=>l.trim()&&!/:$/.test(l.trim()));
  let p=(L[0]||"")+(L[1]?" · "+L[1]:"");
  if(p.length>40)p=p.slice(0,40)+"…";return p;}
 function draw(){cx.clearRect(0,0,W,H);nodes=[];
 const cardsOn=(W-PADL-PADR)*1000/((v1-v0)||1)>=1.2;
 // сетка времени
 const st=niceStep();cx.strokeStyle="#d8dee4";cx.fillStyle="#656d76";cx.font="10px sans-serif";
 cx.fillText(dateLab(v0),PADL+2,14);
 cx.textAlign="right";cx.fillText(dateLab(v1),W-PADR-2,14);cx.textAlign="left";
 let prevD=dateLab(v0);
 for(let t=Math.ceil(v0/st)*st;t<v1;t+=st){const x=X(t);
  cx.beginPath();cx.moveTo(x,20);cx.lineTo(x,H-20);cx.stroke();
  const dl=dateLab(t);
  if(dl!==prevD){cx.save();cx.fillStyle="#57606a";cx.font="bold 10px sans-serif";
   cx.fillText(dl,x+3,14);cx.restore();prevD=dl;}
  else cx.fillText(gridLab(t,st),x+3,14);}
 // полосы сжатий памяти: жёлтые триммы, красные переполнения
 for(const r of D.trims){const x=X(r);if(x<PADL||x>W-PADR)continue;
  cx.fillStyle="rgba(154,103,0,.12)";cx.fillRect(x-1,20,3,H-40);}
 for(const r of D.resets){const x=X(r);if(x<PADL||x>W-PADR)continue;
  cx.fillStyle="rgba(207,34,46,.12)";cx.fillRect(x-2,20,4,H-40);
  cx.strokeStyle="rgba(207,34,46,.6)";cx.beginPath();cx.moveTo(x,20);cx.lineTo(x,H-20);cx.stroke();}
 // панель контекста
 cx.fillStyle="#1f2328";cx.font="11px sans-serif";cx.fillText("занятость контекста (prompt_eval, ток.)",PADL+4,32);
 const lim=D.limit||Math.max(...D.samples.map(s=>s.n));
 cx.strokeStyle="#afb8c1";cx.setLineDash([4,4]);cx.beginPath();
 cx.moveTo(PADL,CH-10);cx.lineTo(W-PADR,CH-10);cx.stroke();cx.setLineDash([]);
 cx.fillStyle="#656d76";cx.fillText(String(lim),W-PADR-40,CH-14);
 cx.beginPath();cx.moveTo(X(D.samples[0].t),CH-10);
 for(const s of D.samples)cx.lineTo(X(s.t),CH-10-(CH-40)*Math.min(1,s.n/lim));
 cx.lineTo(X(D.samples[D.samples.length-1].t),CH-10);cx.closePath();
 cx.fillStyle="rgba(9,105,218,.18)";cx.fill();cx.strokeStyle="#0969da";cx.stroke();
  // user-ходы
  const uxs=[];
  for(const u of D.users){const x=X(u.t);if(x>=PADL&&x<=W-PADR)uxs.push([x,u]);}
  let uLast=-1e9;
  uxs.forEach((e,ui)=>{const x=e[0],u=e[1];
   let txt=clean(u.s).split("\n")[0];if(txt.length>36)txt=txt.slice(0,36)+"…";
   const w=Math.min(200,12+txt.length*5.1);
   const nxt=ui+1<uxs.length?uxs[ui+1][0]-8:W-PADR;
   const isC=cardsOn&&x>=uLast&&x+w<=nxt;
   if(isC){miniCard(x,CH+2,w,15,"#1a7f37",txt);uLast=x+w+6;}
   else{cx.fillStyle="#1a7f37";
    cx.beginPath();cx.moveTo(x,UH+CH+2);cx.lineTo(x-5,UH+CH-6);cx.lineTo(x+5,UH+CH-6);cx.closePath();cx.fill();}
   nodes.push({x,y:UH+CH,w:isC?w:0,k:"u",o:u});});
  // лента этапов агента
  const STG=D.stages||[];
  if(STG.length){
   cx.strokeStyle="rgba(130,80,223,.35)";cx.setLineDash([3,3]);
   cx.beginPath();cx.moveTo(PADL,RBY);cx.lineTo(W-PADR,RBY);cx.stroke();cx.setLineDash([]);
   cx.fillStyle="#8250df";cx.font="11px sans-serif";
   cx.fillText("◆ этапы агента",PADL+2,RBY-12);
   const sxs=[];
   for(const s of STG){const x=X(s.t);if(x>=PADL&&x<=W-PADR)sxs.push([x,s]);}
   cx.font="10px sans-serif";
   sxs.forEach((e,i)=>{const x=e[0],s=e[1];
    cx.fillStyle="#8250df";
    cx.beginPath();cx.moveTo(x,RBY-7);cx.lineTo(x+7,RBY);cx.lineTo(x,RBY+7);cx.lineTo(x-7,RBY);cx.closePath();cx.fill();
    const nxtX=i+1<sxs.length?sxs[i+1][0]-16:W-PADR-2;
    let gtxt=s.goal||s.done||"";
    const avail=nxtX-x-14;
    if(avail>30&&gtxt){
     const maxn=Math.floor(avail/5.4);if(gtxt.length>maxn)gtxt=gtxt.slice(0,maxn)+"…";
     cx.fillStyle="#8250df";cx.fillText(gtxt,x+10,RBY+4);
     nodes.push({x,y:RBY-7,w:gtxt.length*5.4,k:"s",o:s});}
    else nodes.push({x,y:RBY-7,w:0,k:"s",o:s});});}
  // дорожки
  LANES.forEach((tool,i)=>{const y=TOP+i*LH+LH/2;
   const col=COL[tool]||"#8b949e";
   cx.font="11px sans-serif";cx.textAlign="right";
   cx.fillStyle=col;cx.fillText(tname(tool),PADL-42,y+4);
   cx.fillStyle="#656d76";cx.fillText(String(CNT[tool]),PADL-8,y+4);
   cx.textAlign="left";
   cx.strokeStyle="#eaeef2";cx.beginPath();cx.moveTo(PADL,y);cx.lineTo(W-PADR,y);cx.stroke();
   const arr=[];
   for(const c of D.calls){if(c.tool!=tool)continue;const x=X(c.t);
    if(x>=PADL-6&&x<=W-PADR+6)arr.push([x,c]);}
   let lastR=-1e9;
   arr.forEach((e,j)=>{const x=e[0],c=e[1];
    const r=Math.min(11,3+Math.sqrt(c.sz)*.55);
    const txt=brief(c.args,c.res);
    const w=Math.min(190,12+txt.length*5.1);
    const nxt=j+1<arr.length?arr[j+1][0]-8:W-PADR;
    nodes.push({x,y:y-4,k:"c",o:c});
    if(cardsOn&&txt&&x>=lastR&&x+w<=nxt){
     miniCard(x,y-8,w,16,c.st==="aborted"?"#8b949e":col,txt);lastR=x+w+6;}
    else{
     cx.globalAlpha=c.st==="aborted"?.35:.9;cx.fillStyle=col;
     cx.beginPath();cx.arc(x,y,r,0,7);cx.fill();cx.globalAlpha=1;
     if(c.d>3000){cx.strokeStyle=col;cx.globalAlpha=.4;
      cx.beginPath();cx.moveTo(x,y);cx.lineTo(X(c.t+c.d),y);cx.stroke();cx.globalAlpha=1;}}});});
}
// взаимодействие
let drag=null,dragMoved=false;
cv.onwheel=e=>{e.preventDefault();const f=e.deltaY>0?1.18:.85,m=Ti(e.offsetX);
 v0=m-(m-v0)*f;v1=m+(v1-m)*f;draw();};
cv.onmousedown=e=>{drag=[e.offsetX,v0,v1];dragMoved=false;cv.style.cursor="grabbing"};
onmouseup=()=>{drag=null;cv.style.cursor="grab"};
function hit(mx,my){let best=null,bd=1e9;
 for(const n of nodes){const dx=n.w?Math.max(n.x-mx,0,mx-n.x-n.w):n.x-mx;
  const dy=n.y-my,d=dx*dx+dy*dy;
  if(d<bd){bd=d;best=n}}
 return bd<250?best:null}
cv.onmousemove=e=>{if(drag){const dv=(e.offsetX-drag[0])/(W-PADL-PADR)*(drag[2]-drag[1]);
 if(Math.abs(e.offsetX-drag[0])>3)dragMoved=true;
 v0=drag[1]-dv;v1=drag[2]-dv;draw();return;}
 cv.style.cursor=hit(e.offsetX,e.offsetY)?"pointer":"grab";};
cv.ondblclick=()=>{v0=t0;v1=t1;draw()};
cv.onclick=e=>{if(dragMoved){dragMoved=false;return;}
 const best=hit(e.offsetX,e.offsetY);
 if(!best){tip.style.display="none";return;}
 const o=best.o;
 db.innerHTML=best.k=="s"?`<h3 style="color:#8250df">◆ этап сессии</h3><p>${fmtT(o.t)}</p>
   <pre><b>цель:</b> ${esc(o.goal||"")}
<b>сделано:</b> ${esc(o.done||"")}
<b>статус:</b> ${esc(o.status||"")}${o.entities&&o.entities.length?`
<b>сущности:</b> ${esc(o.entities.join(", "))}`:""}</pre>`
  :best.k=="c"?`<h3>${o.tool}</h3><p>${fmtT(o.t)} · длительность ${fmtDur(o.d)} · результат ${o.sz.toFixed(1)} KB${o.st=="aborted"?" · ПРЕРВАН":""}</p>
   ${o.img?`<img src="${o.img}" style="max-width:100%;border-radius:6px;border:1px solid #d0d7de"><p>${esc(human(o.res))}</p>`:
    `<b>аргументы</b><pre>${esc(human(o.args))}</pre><b>результат</b><pre${/^\s*(Ошибка|ОТКАЗАНО)/.test(o.res)?' style="color:#cf222e"':""}>${esc(human(o.res))}</pre>`}`
   :`<h3>ход пользователя</h3><p>${fmtT(o.t)}</p><pre>${esc(clean(o.s))}</pre>`;
 det.classList.add("open");};
document.getElementById("hC").textContent=D.calls.length;
document.getElementById("hU").textContent=D.users.length;
document.getElementById("hP").textContent=Math.max(...D.samples.map(s=>s.n));
document.getElementById("hT").textContent=D.trims.length;
document.getElementById("hR").textContent=D.resets.length;
fit();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session_dir")
    ap.add_argument("-o", "--out", default=None)
    a = ap.parse_args()
    out = a.out or os.path.join(a.session_dir, "trace.html")
    assets = os.path.join(os.path.dirname(os.path.abspath(out)), "trace_assets")
    data = load_session(a.session_dir, assets)
    if not data["calls"]:
        sys.exit("нет событий инструментов в tools.log")
    html = (HTML.replace("__ID__", data["id"]).replace("__MODEL__", data["model"])
            .replace("__LIMIT__", str(data["limit"]))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")))
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(out)


if __name__ == "__main__":
    main()
