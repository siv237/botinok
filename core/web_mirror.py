"""Веб-зеркало сессии (v1, только чтение).

Консоль остаётся единственным владельцем процесса; зеркало — вид:
крошечный HTTP+SSE сервер на stdlib asyncio, только localhost, одноразовый
токен в ссылке. События подаёт BotinokTextualApp через publish() из своего
event loop (Textual тоже asyncio — отдельного процесса и потоков нет).
Поздние клиенты получают кольцевой буфер событий, дальше — живой поток.
"""

import asyncio
import json
import os
import re
import secrets
import time
from collections import deque
from urllib.parse import urlsplit, parse_qs, unquote

MAX_EVENTS = 20_000
MAX_BYTES = 16_000_000
HEARTBEAT_S = 20.0
_COOKIE_NAME = "btok"
_IMG_ID_RE = re.compile(r"[A-Za-z0-9_.\-]{1,64}")

_PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ботинок — зеркало</title>
<style>
body{--bg:#0e1116;--panel:#161b22;--text:#d8dee4;--muted:#8b949e;--accent:#58a6ff;
     --ok:#3fb950;--warn:#d29922;--err:#e5534b;--border:#30363d;--code:#0d1117;
     --user:#132133;--think:#14181d;color-scheme:dark;
     margin:0;background:var(--bg);color:var(--text);
     font:14px/1.45 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
body.day{--bg:#ffffff;--panel:#f6f8fa;--text:#1f2328;--muted:#59636e;--accent:#0969da;
     --ok:#177a3d;--warn:#936000;--err:#c02d2d;--border:#d0d7de;--code:#eff1f3;
     --user:#ddf4ff;--think:#f6f8fa;color-scheme:light}
body.evening{--bg:#0a2236;--panel:#0d2b45;--text:#d6ecff;--muted:#7fa8c4;--accent:#7ec8ff;
     --ok:#5fd68f;--warn:#ffd75f;--err:#ff7b7b;--border:#1d4e75;--code:#08192a;
     --user:#0d3355;--think:#0c2a44;color-scheme:dark}
#top{position:sticky;top:0;display:flex;gap:10px;align-items:center;
     padding:8px 14px;background:var(--panel);border-bottom:1px solid var(--border);z-index:5}
#dot{width:9px;height:9px;border-radius:50%;background:var(--err);flex:none}
#dot.ok{background:var(--ok)}
#who{font-weight:bold}
#sub{color:var(--muted);font-size:12px}
#out{padding:10px 14px 40vh;max-width:1100px}
#logo{max-width:420px;width:100%;display:block;margin:12px 0 2px;border-radius:8px}
#ver{color:var(--muted);font-size:12px;margin:0 0 12px}
.blk{margin:10px 0;padding:8px 10px;border-radius:6px;background:var(--panel);
     border-left:3px solid var(--border);word-break:break-word}
.blk p{white-space:pre-wrap;margin:6px 0}
.blk h1,.blk h2,.blk h3,.blk h4{margin:8px 0 4px;color:var(--accent)}
.blk h1{font-size:1.3em}.blk h2{font-size:1.2em}.blk h3{font-size:1.1em}.blk h4{font-size:1em}
.user{border-left-color:var(--accent);background:var(--user);white-space:pre-wrap}
.user .h{color:var(--accent);font-weight:bold}
.thought{border-left-color:#bc8cff;white-space:pre-wrap}
.thought .h{color:#bc8cff}
.log{color:var(--muted);font-size:12px;border:none;background:none;padding:2px 10px;margin:0}
.tm{float:right;color:var(--muted);font-size:11px;font-weight:normal}
.datesep{color:var(--muted);font-size:12px;margin:14px 0 4px;text-align:center}
.turnblk{margin:10px 0}
details.think{background:var(--think);border-left:3px solid var(--border);border-radius:6px;
              padding:4px 10px;margin:6px 0}
details.think summary{color:var(--muted);cursor:pointer}
details.think pre{white-space:pre-wrap;word-break:break-word;color:var(--muted);margin:6px 0;font:inherit}
.ans{border-left-color:var(--ok)}
.ans img{max-width:100%;height:auto;border-radius:6px;margin:6px 0;display:block;background:var(--code)}
.tool{font-size:12px;color:var(--warn);white-space:pre-wrap;word-break:break-word}
.tool.done{color:var(--ok)}
.tool .q{color:var(--muted)}
pre.code{background:var(--code);border:1px solid var(--border);border-radius:6px;
         padding:8px;overflow-x:auto;white-space:pre}
code.inl{background:var(--code);border:1px solid var(--border);border-radius:3px;padding:0 3px}
a{color:var(--accent)}
table{border-collapse:collapse;margin:6px 0}
th,td{border:1px solid var(--border);padding:3px 8px;text-align:left}
th{background:var(--code)}
blockquote{margin:6px 0;padding:2px 10px;border-left:3px solid var(--muted);color:var(--muted)}
hr{border:none;border-top:1px solid var(--border);margin:10px 0}
ul,ol{margin:6px 0;padding-left:22px}
#pbtn{margin-left:auto;cursor:pointer;border:1px solid var(--border);border-radius:6px;
      padding:2px 10px;color:var(--muted);background:transparent;font:inherit;user-select:none}
#pbtn.on{color:var(--accent);border-color:var(--accent)}
#panel{position:fixed;top:0;right:-580px;width:min(580px,96vw);height:100%;
       background:var(--panel);border-left:1px solid var(--border);z-index:20;
       transition:right .18s;display:flex;flex-direction:column;box-shadow:-6px 0 24px rgba(0,0,0,.18)}
#panel.open{right:0}
#ptabs{display:flex;gap:6px;padding:8px 10px;border-bottom:1px solid var(--border);align-items:center}
#ptabs b{cursor:pointer;padding:3px 12px;border-radius:6px;color:var(--muted);font-weight:normal}
#ptabs b.on{color:var(--accent);background:var(--code);font-weight:bold}
#pclose{margin-left:6px;cursor:pointer;color:var(--muted);padding:0 8px;font-size:16px}
#panel.full{left:0;right:0;width:auto;border-left:none}
#panel.full #pmenu{display:none}
#panel:not(.full) #ptabs{display:none}
#pmenu{padding:8px}
.pitem{display:flex;align-items:center;gap:10px;padding:11px 14px;margin:8px 0;
       border:1px solid var(--border);border-radius:8px;cursor:pointer;background:var(--code)}
.pitem:hover{border-color:var(--accent)}
.pitem .pi{font-size:16px}
.pitem .pn{flex:1;font-weight:bold}
.pitem .po{color:var(--muted);font-size:15px}
.pitem:hover .po{color:var(--accent)}
body.view #out,body.view #logo{display:none}
#pbody{flex:1;overflow:auto;position:relative}
#trWrap{display:none}#trWrap.on{display:block}
#trCv{width:100%;display:block;cursor:grab}
 #trTip{position:absolute;display:none;background:var(--panel);border:1px solid var(--border);
        border-radius:8px;padding:8px 12px;font-size:12px;max-width:min(640px,92%);z-index:3;
        max-height:80vh;overflow:auto;box-shadow:0 10px 28px rgba(0,0,0,.35)}
 #trTip .cl{position:absolute;top:4px;right:9px;cursor:pointer;color:var(--muted);font-size:14px;line-height:1}
 #trTip .cl:hover{color:var(--text)}
 #trTip .th{display:flex;justify-content:space-between;gap:14px;font-weight:bold;font-size:13px}
 #trTip .pr{color:var(--muted);font-size:11px;border-bottom:1px solid var(--border);margin:3px 0 6px;padding-bottom:5px}
 #trTip .lab{font-size:10px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);margin:6px 0 2px}
 #trTip .arg{font-family:ui-monospace,monospace;font-size:11.5px;color:var(--accent);
   white-space:pre-wrap;word-break:break-word;max-height:240px;overflow:auto}
 #trTip .tx{color:var(--muted);line-height:1.45;max-height:300px;overflow:auto;white-space:pre-wrap;word-break:break-word;
   font-family:ui-monospace,monospace;font-size:11.5px}
#trTip img{max-height:150px;max-width:100%;border-radius:6px;border:1px solid var(--border);display:block;margin:4px 0}
#flList{display:none;padding:6px}#flList.on{display:block}
#fQ{width:100%;box-sizing:border-box;margin:2px 4px 8px;padding:5px 10px;border-radius:6px;
    border:1px solid var(--border);background:var(--code);color:var(--text);font:inherit;outline:none}
.fsec{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;
      margin:10px 8px 2px;border-bottom:1px solid var(--border);padding-bottom:3px}
.frow{display:flex;gap:10px;padding:4px 8px;border-radius:6px;cursor:pointer;font-size:12px}
.frow:hover{background:var(--code)}
.frow .fi{width:18px;text-align:center;flex:none}
.frow .fn{flex:1;word-break:break-all}
.frow .fn small{color:var(--muted);display:block;font-size:10.5px}
.frow .fs{color:var(--muted);white-space:nowrap}
#fview{display:none;position:absolute;inset:0;background:var(--panel);z-index:2;padding:10px;overflow:auto}
#fview pre{white-space:pre-wrap;word-break:break-word;font-size:12px;margin:8px 0}
#fview img{max-width:100%;border-radius:6px}
#fview .fh{display:flex;justify-content:space-between;align-items:center;gap:10px;font-weight:bold}
#fview .fh span{cursor:pointer;color:var(--muted);font-size:16px}
</style></head><body class="__THEME__">
<div id="top"><div id="dot"></div><span id="who">&#129302; Ботинок — зеркало</span><span id="sub"></span><button id="pbtn" title="Панель: трасса сессии и файлы">&#9638; панель</button></div>
<div id="out"><img id="logo" alt=""><div id="ver"></div><div id="histAnchor"></div></div>
<div id="panel"><div id="ptabs"><b id="tabTr" class="on">Трасса</b><b id="tabFl">Файлы</b><span id="pclose" title="закрыть">&#10005;</span></div>
<div id="pbody"><div id="pmenu">
<div class="pitem" data-v="tr"><span class="pi">&#128200;</span><span class="pn">Трасса сессии</span><span class="po">&#8599;</span></div>
<div class="pitem" data-v="fl"><span class="pi">&#128450;</span><span class="pn">Файлы сессии</span><span class="po">&#8599;</span></div>
</div><div id="trWrap"><canvas id="trCv"></canvas><div id="trTip"></div></div>
<div id="flList"></div><div id="fview"></div></div></div>
<script>
"use strict";
var out=document.getElementById('out'),dot=document.getElementById('dot'),sub=document.getElementById('sub');
var cur=null,stick=true,replaying=false;
var TOK=(new URLSearchParams(location.search)).get('tok')||'';
var logo=document.getElementById('logo');
logo.src='/logo?tok='+encodeURIComponent(TOK);
logo.onerror=function(){logo.remove()};
var TOK_RE=/\\[\\[image:([^\\|\\]]+)(?:\\|([^\\]]*))?\\]\\]/g;
addEventListener('scroll',function(){stick=(innerHeight+scrollY)>=document.body.offsetHeight-140});
function esc(s){return String(s).replace(/[&<>]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;'}[c]})}
function inline(s){
  return s.replace(/`([^`\\n]+)`/g,function(m,c){return '<code class="inl">'+c+'</code>'})
    .replace(/\\*\\*([^*\\n]+)\\*\\*/g,'<b>$1</b>')
    .replace(/(^|[^*\\w])\\*([^*\\n]+)\\*/g,'$1<i>$2</i>')
    .replace(/\\[([^\\]]+)\\]\\((https?:[^)\\s]+)\\)/g,'<a href="$2">$1</a>')
    .replace(/(^|[^"'>=(])(https?:\\/\\/[^\\s<)]+)/g,'$1<a href="$2">$2</a>');
}
function isSep(cells){return cells.length>0&&cells.every(function(c){return /^:?-{2,}:?$/.test(c)})}
function blocks(b){
  var lines=b.split('\\n'),out2=[],para=[],list=null,table=null;
  function flushP(){if(para.length){out2.push('<p>'+inline(para.join('\\n'))+'</p>');para=[]}}
  function flushL(){if(list){out2.push('<'+list.t+'>'+list.items.map(function(x){return '<li>'+inline(x)+'</li>'}).join('')+'</'+list.t+'>');list=null}}
  function flushT(){if(table){
    if(table.length>1&&isSep(table[1])){
      out2.push('<table><tr>'+table[0].map(function(c){return '<th>'+inline(c)+'</th>'}).join('')+'</tr>'+
        table.slice(2).map(function(r){return '<tr>'+r.map(function(c){return '<td>'+inline(c)+'</td>'}).join('')+'</tr>'}).join('')+'</table>');
    }else{table.forEach(function(r){para.push(r.join(' | '))});flushP();}
    table=null;}}
  function flushAll(){flushP();flushL();flushT()}
  for(var i=0;i<lines.length;i++){
    var ln=lines[i],m;
    if(m=ln.match(/^(#{1,6}) +(.*)$/)){flushAll();var lv=Math.min(4,m[1].length);out2.push('<h'+lv+'>'+inline(m[2])+'</h'+lv+'>');}
    else if(/^\\s*(-{3,}|\\*{3,})\\s*$/.test(ln)){flushAll();out2.push('<hr>')}
    else if((m=ln.match(/^\\s*\\|(.+)\\|\\s*$/))&&(table!==null||/\\|\\s*:?-/.test(lines[i+1]||''))){flushP();flushL();if(!table)table=[];table.push(m[1].split('|').map(function(c){return c.trim()}));}
    else if(m=ln.match(/^\\s*[-*\\u2022] +(.*)$/)){flushP();flushT();if(!list||list.t!=='ul'){flushL();list={t:'ul',items:[]}}list.items.push(m[1]);}
    else if(m=ln.match(/^\\s*\\d+[.)] +(.*)$/)){flushP();flushT();if(!list||list.t!=='ol'){flushL();list={t:'ol',items:[]}}list.items.push(m[1]);}
    else if(m=ln.match(/^&gt; ?(.*)$/)){flushAll();out2.push('<blockquote>'+inline(m[1])+'</blockquote>')}
    else if(!ln.trim()){flushAll()}
    else{flushL();flushT();para.push(ln)}
  }
  flushAll();
  return out2.join('');
}
function md(s){
  var parts=esc(s).split('```'),h='';
  parts.forEach(function(b,i){
    if(i%2===1){h+='<pre class="code">'+b.replace(/^\\w*\\n/,'')+'</pre>';}
    else{h+=blocks(b);}
  });
  return h;
}
function rich(s){return md(s).replace(TOK_RE,function(m,id,alt){
  return '<img src="/img/'+encodeURIComponent(id)+'?tok='+encodeURIComponent(TOK)+'" alt="'+esc(alt||'image')+'" loading="lazy">';});}
function el(tag,cls,parent){var e=document.createElement(tag);if(cls)e.className=cls;(parent||out).appendChild(e);return e}
function fmtT(ts){var d=new Date(ts*1000);return d.toLocaleDateString('ru-RU')+' '+d.toTimeString().slice(0,5)}
var lastDate=null;
function dateSep(ts){var d=new Date(ts*1000).toDateString();
  if(d!==lastDate){lastDate=d;var s=el('div','datesep');s.textContent=new Date(ts*1000).toLocaleDateString('ru-RU',{day:'numeric',month:'long',year:'numeric'})}}
function turn(){if(!cur){cur={box:el('div','turnblk'),det:null,think:null,ans:null,raw:'',last:0,tools:{}};}return cur}
function render(ev){
  if(ev.t==='hello'){sub.textContent=(ev.model?('модель: '+ev.model+' \\u00b7 '):'')+'сессия: '+(ev.session||'');
    if(ev.version)document.getElementById('ver').textContent='Ботинок — версия '+ev.version;}  else if(ev.t==='user'||ev.t==='thought'){cur=null;if(ev.ts)dateSep(ev.ts);
    var u=el('div','blk '+(ev.t==='user'?'user':'thought'));
    u.innerHTML='<span class="h">'+(ev.t==='user'?'\\ud83d\\udc64 User':'\\ud83d\\udcad мысль')+'</span>'+
      (ev.ts?' <span class="tm">'+fmtT(ev.ts)+'</span>':'')+'\\n'+rich(ev.text);}
  else if(ev.t==='thinking'){var c=turn();if(!c.det){c.det=el('details','think',c.box);c.det.open=true;var sm=document.createElement('summary');sm.textContent='\\ud83d\\udcad Размышление\\u2026';c.det.appendChild(sm);c.think=el('pre','',c.det);}c.think.textContent+=ev.text;}
  else if(ev.t==='content'){var c2=turn();if(!c2.ans){c2.ans=el('div','blk ans',c2.box);}
    c2.raw+=ev.text;var now=Date.now();
    if(now-c2.last>100){c2.last=now;c2.ans.innerHTML=rich(c2.raw);if(stick)scrollTo(0,document.body.scrollHeight);}}
  else if(ev.t==='tool'){var c3=turn();var l=c3.tools[ev.name];if(!l){l=el('div','tool',c3.box);c3.tools[ev.name]=l;}
    l.innerHTML='\\ud83d\\udd27 '+esc(ev.name)+(ev.status&&ev.status!=='running'?' \\u2713':'')+(ev.query?' <span class="q">'+esc(String(ev.query).slice(0,140)).replace(/\\n/g,' ')+'</span>':'');
    if(ev.status&&ev.status!=='running')l.classList.add('done');}
  else if(ev.t==='log'){var lg=el('div','log');lg.textContent=ev.text;}
  else if(ev.t==='theme'){document.body.className=ev.name||'night';}
  else if(ev.t==='turn_end'){var c5=turn();
    if(c5.ans&&c5.raw){c5.ans.innerHTML=rich(c5.raw);c5.raw+='\\n\\n';}
    if(c5.det)c5.det.remove();
    if(!c5.ans&&!Object.keys(c5.tools).length&&!(c5.det&&c5.det.parentNode)){c5.box.remove();cur=null;}}
  if(!replaying&&stick)scrollTo(0,document.body.scrollHeight);
}
function connect(){
  var es=new EventSource('events'+(TOK?'?tok='+encodeURIComponent(TOK):''));
  es.onopen=function(){dot.classList.add('ok')};
  var seen={};
  es.onmessage=function(e){try{var ev=JSON.parse(e.data);
    if(ev.id!=null){if(seen[ev.id])return;seen[ev.id]=1;}
    stick=(innerHeight+scrollY)>=document.body.offsetHeight-140;
    render(ev);}catch(_){}};
  es.onerror=function(){dot.classList.remove('ok')};
}
// Ленивая история: страницы до histAnchor, живые события — после него.
// Кнопки нет: подход к верху сам догружает следующую порцию.
// Старые страницы вставляются ВЫШЕ уже вставленных (histTop), иначе порядок
// ходов переворачивается между страницами.
var anchor=document.getElementById('histAnchor');
var histCursor=-1,histLoading=false,histTop=null,HIST_PAGE=300;
function anchorImg(im){
  // Картинки в истории приезжают без размеров и догружаются ПОЗЖЕ. Если
  // картинка оказалась ВЫШЕ вьюпорта, её рост сдвигает экран вниз — до
  // конца ленты. Компенсируем рост, пока картинка над видимой областью.
  im._h=im.height||0;
  im.addEventListener('load',function(){
    var r=im.getBoundingClientRect();
    if(r.bottom<0){var h=im.height||0,g=h-im._h;im._h=h;if(g)scrollBy(0,g);}
  });
}
function loadOlder(){
  if(histLoading||histCursor===0)return;
  histLoading=true;
  fetch('/history?before='+histCursor+'&limit='+HIST_PAGE+'&tok='+encodeURIComponent(TOK))
   .then(function(r){return r.json()})
   .then(function(d){
     histLoading=false;histCursor=d.cursor;
     var frag=document.createElement('div'),pv=out;out=frag;cur=null;replaying=true;
     d.events.forEach(function(e){try{render(e)}catch(_){}});
     cur=null;out=pv;replaying=false;
     // Компенсация по ЯКОРЮ (первый уже вставленный блок/anchor), а не по
     // высоте документа: высота в момент вставки не учитывает картинки,
     // которые дорастут позже и утаскивают вьюпорт к концу ленты.
     var ref=histTop||anchor,refTop=ref.getBoundingClientRect().top;
     out.insertBefore(frag,histTop||anchor);histTop=frag;
     var dh=ref.getBoundingClientRect().top-refTop;
     if(dh)scrollBy(0,dh);
     Array.prototype.forEach.call(frag.querySelectorAll('img'),anchorImg);
     if(d.cursor>0&&dh<1000)loadOlder();
   })
   .catch(function(){histLoading=false});
}
addEventListener('scroll',function(){if(scrollY<800)loadOlder()});
loadOlder();
// ── Панель: трасса сессии + файлы (кнопка «панель» в шапке) ───────────────
var panel=document.getElementById('panel'),pbtn=document.getElementById('pbtn'),
    trWrap=document.getElementById('trWrap'),flList=document.getElementById('flList'),
    fview=document.getElementById('fview'),trCv=document.getElementById('trCv'),
    trTip=document.getElementById('trTip'),tabTr=document.getElementById('tabTr'),
    tabFl=document.getElementById('tabFl'),tctx=trCv.getContext('2d');
var TD=null,tv0=0,tv1=1,tnodes=[],trPend={},tdrag=null,tdragMoved=false;
var TCOL={shell_exec:'#bc4c00',web:'#0969da',vision:'#8250df',file_system:'#1a7f37',
  code_editor:'#0598bc',image:'#cf222e',tools:'#656d76',session_memory:'#9a6700',
  sign_step:'#57606a',skills:'#116329',experience:'#bc4c00'};
function panelOpen(){return panel.classList.contains('open')}
function cssv(n){return getComputedStyle(document.body).getPropertyValue(n).trim()||'#888'}
function fmtTs(ms){var d=new Date(ms),p=function(n){return (n<10?'0':'')+n};
 return p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds())+'.'+String(1000+d.getMilliseconds()).slice(1)}
function gridLab(ms,st){var d=new Date(ms),p=function(n){return (n<10?'0':'')+n};
 if(st>=60000)return p(d.getHours())+':'+p(d.getMinutes());
 if(st>=1000)return p(d.getMinutes())+':'+p(d.getSeconds());
 return p(d.getSeconds())+'.'+String(1000+d.getMilliseconds()).slice(1)}
function dateLab(ms){var d=new Date(ms),p=function(n){return (n<10?'0':'')+n};
 return p(d.getDate())+'.'+p(d.getMonth()+1)}
function fmtD(ms){var s=ms/1000;return s<1?'<1с':s<60?Math.round(s)+'с':(s/60).toFixed(1)+'м'}
function cleanTr(s){s=String(s||'');
 s=s.replace(/<(script|style)[^>]*>[\\s\\S]*?<\\/\\1>/gi,' ').replace(/<!--[\\s\\S]*?-->/g,' ').replace(/<[^>]+>/g,' ');
 s=s.replace(/&nbsp;/g,' ').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&amp;/g,'&');
 return s.replace(/[ \\t]{2,}/g,' ').replace(/\\n{3,}/g,'\\n\\n').trim().replace(/[A-Za-z0-9+\\/=]{300,}/g,'[base64…]');}
function fmtArgs(s){try{var o=JSON.parse(s);var ks=Object.keys(o);
 if(!ks.length)return '';
 return ks.map(function(k){var v=o[k];
  if(v===null||v===undefined)return null;
  if(typeof v!='string')v=JSON.stringify(v);
  if(v.length>160)v=v.slice(0,160)+'…';
   return k+': '+v}).filter(Boolean).join('\\n');}
 catch(_){return cleanTr(s)}}
function ss(k,v){var s=typeof v=='string'?v:JSON.stringify(v);
 if(/sha256|hash|_id$/i.test(k||''))return s.slice(0,12)+'…';
 if(s.length>500)s=s.slice(0,500)+'…';
 return s}
function hlines(v,ind,out){out=out||[];ind=ind||'';
 if(v===null||v===undefined)return out;
 if(typeof v=='object'){
  if(Array.isArray(v)){v.forEach(function(x){
    if(x&&typeof x=='object')hlines(x,ind,out);else out.push(ind+'— '+ss('',x))});return out}
  Object.keys(v).forEach(function(k){var x=v[k];
   if(x&&typeof x=='object'){out.push(ind+k+':');hlines(x,ind+'  ',out)}
   else if(typeof x=='string'&&x.indexOf('\\n')>=0){out.push(ind+k+':');
    x.split('\\n').forEach(function(l){out.push(ind+'  '+(l.length>300?l.slice(0,300)+'…':l))})}
   else out.push(ind+k+': '+ss(k,x))});
  return out}
 out.push(ind+ss('',v));return out}
function human(s){s=String(s||'');var t=s.trim();
 if(t[0]=='{'||t[0]=='['){try{return hlines(JSON.parse(t),'').join('\\n')}catch(_){}}
 return cleanTr(s)}
function tname(t){var TN={code_editor:'✎ правка кода',file_system:'🗂 файлы',shell_exec:'⌨ терминал',tools:'⚙ инструменты',sign_step:'◆ этапы',skills:'★ скиллы',experience:'📚 опыт',vision:'👁 зрение',session_memory:'📝 память сессии',session_memo:'📝 память сессии',web:'🌐 веб',web_search:'🔍 поиск',web_extract:'🌐 извлечение',image:'🖼 картинка',audio:'♪ аудио',github:'🐙 github',journal:'📋 журнал',curl:'🌐 curl',open_url:'🔗 ссылка'};
 return TN[t]||('🔧 '+t)}
function trX(t){var W=trCv.clientWidth||600;return 150+(t-tv0)/((tv1-tv0)||1)*(W-162)}
function trInv(x){var W=trCv.clientWidth||600;return tv0+(x-150)/((W-162)||1)*(tv1-tv0)}
function drawTr(){var W=trCv.parentElement.clientWidth||560;
 if(!TD){trCv.width=W;trCv.height=64;tctx.fillStyle=cssv('--muted');tctx.font='12px sans-serif';
  tctx.fillText('нет данных трассы',12,36);return;}
  var cnt={};TD.calls.forEach(function(c){cnt[c.tool]=(cnt[c.tool]||0)+1});
  var lanes=Object.keys(cnt).filter(function(t){return t!='sign_step'}).sort(function(a,b){return cnt[b]-cnt[a]});
  var LH=26,CH=90,URY=CH+26,RBY=CH+58,TOPC=CH+76,PADL=150,H=TOPC+lanes.length*LH+26;
 trCv.width=W;trCv.height=H;trCv.style.height=H+'px';
 var dim=cssv('--muted'),grid=cssv('--border'),acc=cssv('--accent');
 tctx.clearRect(0,0,W,H);tnodes=[];
  var steps=[50,100,200,500,1000,2000,5000,15000,30000,60000,120000,300000,600000,900000,1800000],st=steps[steps.length-1];
  for(var si=0;si<steps.length;si++){if((tv1-tv0)/steps[si]<=10){st=steps[si];break}}
  tctx.strokeStyle=grid;tctx.fillStyle=dim;tctx.font='10px sans-serif';
  tctx.fillText(dateLab(tv0),PADL+2,12);
  tctx.textAlign='right';tctx.fillText(dateLab(tv1),W-4,12);tctx.textAlign='left';
  var prevD=dateLab(tv0);
  for(var t=Math.ceil(tv0/st)*st;t<tv1;t+=st){var gx=trX(t);
   tctx.beginPath();tctx.moveTo(gx,16);tctx.lineTo(gx,H-10);tctx.stroke();
   var dl=dateLab(t);
   if(dl!==prevD){tctx.save();tctx.fillStyle='#57606a';tctx.font='bold 10px sans-serif';
    tctx.fillText(dl,gx+3,12);tctx.restore();prevD=dl;}
   else tctx.fillText(gridLab(t,st),gx+3,12);}
 TD.trims.forEach(function(r){var x=trX(r);if(x<PADL||x>W-10)return;
  tctx.fillStyle='rgba(154,103,0,.16)';tctx.fillRect(x-1,14,3,H-26)});
 TD.resets.forEach(function(r){var x=trX(r);if(x<PADL||x>W-10)return;
  tctx.fillStyle='rgba(207,34,46,.16)';tctx.fillRect(x-2,14,4,H-26)});
 var lim=TD.limit||1;TD.samples.forEach(function(s){if(s.n>lim)lim=s.n});
 tctx.fillStyle=dim;tctx.font='10px sans-serif';tctx.fillText('занятость контекста',PADL+4,26);
 if(TD.samples.length){tctx.beginPath();tctx.moveTo(trX(TD.samples[0].t),CH);
  TD.samples.forEach(function(s){tctx.lineTo(trX(s.t),CH-(CH-32)*Math.min(1,s.n/lim))});
  tctx.lineTo(trX(TD.samples[TD.samples.length-1].t),CH);tctx.closePath();
  tctx.fillStyle=acc+'33';tctx.fill();tctx.strokeStyle=acc;tctx.stroke();}
 tctx.fillStyle='#1a7f37';
   var ppm=(W-162)/((tv1-tv0)||1);
   var cardsOn=ppm*1000>=1.2;
   var codeBg=cssv('--code'),cardTx=cssv('--text');
   var uLast=-1e9;
   function brief(a,r){var s=human(a)||cleanTr(r);
    var L=s.split('\\n').filter(function(l){return l.trim()&&!/:$/.test(l.trim())});
    var p=(L[0]||'')+(L[1]?' · '+L[1]:'');
    if(p.length>40)p=p.slice(0,40)+'…';return p;}
   function miniCard(x,y,w,h,col,txt){
    tctx.fillStyle=codeBg;tctx.strokeStyle=col;tctx.lineWidth=1;
    if(tctx.roundRect){tctx.beginPath();tctx.roundRect(x,y,w,h,4);tctx.fill();tctx.stroke();}
    else{tctx.fillRect(x,y,w,h);tctx.strokeRect(x,y,w,h);}
    tctx.fillStyle=cardTx;tctx.font='9px sans-serif';
    tctx.fillText(txt,x+5,y+h-5,w-10);}
   var uxs=[],ucs=[];
   TD.users.forEach(function(u){var x=trX(u.t);if(x>=PADL&&x<=W-10)uxs.push([x,u])});
   for(var ui=0;ui<uxs.length;ui++){var ux=uxs[ui][0],u=uxs[ui][1];
    var txt=cleanTr(u.s).split('\\n')[0];if(txt.length>36)txt=txt.slice(0,36)+'…';
    var w=Math.min(200,12+txt.length*5.1);
    var nxt=ui+1<uxs.length?uxs[ui+1][0]-8:W-6;
    var isC=cardsOn&&ux>=uLast&&ux+w<=nxt;
    if(isC){miniCard(ux,URY-15,w,15,'#1a7f37',txt);uLast=ux+w+6;}
    else{tctx.fillStyle='#1a7f37';
     tctx.beginPath();tctx.moveTo(ux,URY);tctx.lineTo(ux-4,URY-8);tctx.lineTo(ux+4,URY-8);tctx.fill();}
    tnodes.push({x:ux,y:URY-8,w:isC?w:0,k:'u',o:u})}
   var STG=TD.stages||[];
   if(STG.length){
    tctx.strokeStyle='rgba(130,80,223,.35)';tctx.setLineDash([3,3]);
    tctx.beginPath();tctx.moveTo(PADL,RBY);tctx.lineTo(W-10,RBY);tctx.stroke();tctx.setLineDash([]);
    tctx.fillStyle='#8250df';tctx.font='10px sans-serif';
    tctx.fillText('◆ этапы агента',PADL+2,RBY-10);
    var sxs=[];STG.forEach(function(s){var x=trX(s.t);if(x>=PADL&&x<=W-10)sxs.push([x,s])});
    tctx.font='10px sans-serif';
    sxs.forEach(function(e,i){var x=e[0],s=e[1];
     tctx.fillStyle='#8250df';
     tctx.beginPath();tctx.moveTo(x,RBY-6);tctx.lineTo(x+6,RBY);tctx.lineTo(x,RBY+6);tctx.lineTo(x-6,RBY);tctx.closePath();tctx.fill();
     var nxtX=i+1<sxs.length?sxs[i+1][0]-14:W-12;
     var gtxt=s.goal||s.done||'';
     var avail=nxtX-x-12;
     if(avail>30&&gtxt){
      var maxn=Math.floor(avail/5.4);if(gtxt.length>maxn)gtxt=gtxt.slice(0,maxn)+'…';
      tctx.fillStyle='#8250df';tctx.fillText(gtxt,x+9,RBY+3);
      tnodes.push({x:x,y:RBY-6,w:gtxt.length*5.4,k:'s',o:s});}
     else tnodes.push({x:x,y:RBY-6,w:0,k:'s',o:s});});}
   lanes.forEach(function(tool,i){var y=TOPC+i*LH+LH/2;
    var col=TCOL[tool]||dim;
    tctx.font='10px sans-serif';tctx.textAlign='right';
    tctx.fillStyle=col;tctx.fillText(tname(tool),PADL-34,y+3);
    tctx.fillStyle=dim;tctx.fillText(String(cnt[tool]),PADL-6,y+3);
    tctx.textAlign='left';
    var lastR=-1e9,arr=[];
   TD.calls.forEach(function(c){if(c.tool!=tool)return;var x=trX(c.t);
    if(x>=PADL-5&&x<=W-5)arr.push([x,c])});
   for(var j=0;j<arr.length;j++){var x=arr[j][0],c=arr[j][1];
    var txt=brief(c.args,c.res);
    var w=Math.min(190,12+txt.length*5.1);
    var nxt=j+1<arr.length?arr[j+1][0]-8:W-6;
    if(cardsOn&&txt&&x>=lastR&&x+w<=nxt){
     miniCard(x,y-8,w,16,c.st=='aborted'?dim:col,txt);
     lastR=x+w+6;
     tnodes.push({x:x,y:y-4,w:w,k:'c',o:c});}
    else{
     tnodes.push({x:x,y:y-4,w:0,k:'c',o:c});
     var r=Math.min(8,2.5+Math.sqrt(c.sz||0)*.5);
     tctx.globalAlpha=c.st=='aborted'?.35:.9;tctx.fillStyle=col;
     tctx.beginPath();tctx.arc(x,y,r,0,7);tctx.fill();tctx.globalAlpha=1;}}});}
function trLive(ev){if(!TD)return;var ms=(ev.ts||0)*1000;if(!ms)return;
 if(ev.t=='tool'){if(ev.status=='running'){trPend[ev.name]=ms}
  else{var t0=trPend[ev.name]||ms;delete trPend[ev.name];
   TD.calls.push({t:t0,d:Math.max(0,ms-t0),tool:ev.name||'?',sz:0,st:ev.status||'completed',
     args:String(ev.query||''),res:'',img:null,ikb:0});
   tv1=Math.max(tv1,ms);}}
 else if(ev.t=='user'){TD.users.push({t:ms,s:String(ev.text||'').slice(0,400)})}
 else if(ev.t=='log'){var tx=ev.text||'';
  if(/Память подожата/.test(tx))TD.trims.push(ms);
  else if(/Память очищена/.test(tx))TD.resets.push(ms);}
 if(panelOpen()&&trWrap.classList.contains('on'))drawTr();}
function tabSet(t){curTab=t;tabTr.classList.toggle('on',t=='tr');tabFl.classList.toggle('on',t=='fl');
 trWrap.classList.toggle('on',t=='tr');flList.classList.toggle('on',t=='fl');
 if(t=='fl'&&!flList.dataset.l)loadFiles();
 if(t=='tr')drawTr();}
var curTab='tr';
tabTr.onclick=function(){tabSet('tr')};
tabFl.onclick=function(){tabSet('fl')};
document.getElementById('pclose').onclick=function(){
 if(panel.classList.contains('full')){window.close();return}
 panel.classList.remove('open');pbtn.classList.remove('on')};
Array.prototype.forEach.call(document.querySelectorAll('.pitem'),function(it){
 it.onclick=function(){window.open(location.pathname+'?tok='+encodeURIComponent(TOK)
  +'#view='+it.dataset.v,'_blank')}});
function loadTrace(){if(TD){drawTr();return}
 fetch('/trace?tok='+encodeURIComponent(TOK)).then(function(r){return r.json()})
  .then(function(d){TD=d;if(d.calls&&d.calls.length){tv0=d.calls[0].t;
   tv1=d.calls[d.calls.length-1].t;}drawTr()}).catch(function(){});}
pbtn.onclick=function(){var op=!panel.classList.contains('open');
 panel.classList.toggle('open',op);pbtn.classList.toggle('on',op)};
// Инструмент отдельным окном: ссылка вида #view=tr|fl прячет чат на весь экран.
var _hv=(location.hash.match(/view=(tr|fl)/)||[])[1];
if(_hv){document.body.classList.add('view');panel.classList.add('open','full');
 pbtn.style.display='none';tabSet(_hv);if(_hv=='tr')loadTrace();}
function loadFiles(){flList.dataset.l='1';flList.innerHTML='<div class="frow"><span class="fs">загрузка…</span></div>';
 fetch('/files?tok='+encodeURIComponent(TOK)).then(function(r){return r.json()}).then(function(fs){
  FL=fs;renderFl('');})
  .catch(function(){flList.innerHTML='<div class="frow"><span class="fs">ошибка списка</span></div>'});}
var FL=[];
function ficon(p){if(/\\.(png|jpe?g|webp|gif)$/i.test(p)||/^media_image/.test(p))return'🖼';
 if(/\\.log$/.test(p)||/^performance/.test(p))return'📊';
 if(/\\.(md|txt)$/i.test(p))return'📝';
 if(/\\.(json|jsonl)$/i.test(p))return'🗂';
 return'📄';}
function fgroup(p){var d=p.split('/')[0];
 if(p.startsWith('artifacts/tool_'))return'Результаты инструментов';
 if(p.startsWith('artifacts/'))return'Артефакты памяти';
 if(/\\.(png|jpe?g|webp|gif)$/i.test(p)||p.indexOf('media_image')>=0)return'Изображения';
 if(d==='shell')return'Shell';
 if(d==='project')return'Проект';
 if(d==='downloads')return'Загрузки';
 if(/\\.log$/.test(p))return'Журналы';
 return'Файлы сессии';}
function fmtFs(s){return s>1048576?(s/1048576).toFixed(1)+' MB':(s/1024).toFixed(1)+' KB'}
function fmtMm(t){return new Date(t*1000).toLocaleString('ru',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
function renderFl(q){q=(q||'').toLowerCase();flList.innerHTML='';
 var inp=document.createElement('input');inp.id='fQ';inp.placeholder='фильтр по имени…';inp.value=q;
 inp.oninput=function(){renderFl(inp.value)};flList.appendChild(inp);
 var groups={},order=[];
 FL.forEach(function(f){if(q&&f.p.toLowerCase().indexOf(q)<0)return;
  var g=fgroup(f.p);if(!groups[g]){groups[g]=[];order.push(g)}groups[g].push(f)});
 order.sort(function(a,b){return groups[b].length-groups[a].length});
 order.forEach(function(g){var h=document.createElement('div');h.className='fsec';
  h.textContent=g+' · '+groups[g].length;flList.appendChild(h);
  groups[g].slice(0,300).forEach(function(f){var d=document.createElement('div');d.className='frow';
   var base=f.p.split('/').pop(),dir=f.p.indexOf('/')>=0?f.p.slice(0,f.p.lastIndexOf('/')):'';
   d.innerHTML='<span class="fi">'+ficon(f.p)+'</span><span class="fn">'+esc(base)+
    (dir?'<small>'+esc(dir)+'</small>':'')+'</span><span class="fs">'+fmtFs(f.s)+' · '+fmtMm(f.m)+'</span>';
   d.onclick=function(){openFile(f.p)};flList.appendChild(d)})});}
function openFile(p){fview.style.display='block';
 var im=/\\.(png|jpe?g|webp|gif)$/i.test(p);
 fview.innerHTML='<div class="fh"><span style="cursor:default">'+esc(p)+'</span><span id="fx">&#10005;</span></div>'+
  (im?'<img src="/file?p='+encodeURIComponent(p)+'&tok='+encodeURIComponent(TOK)+'">':'<pre>загрузка…</pre>');
 document.getElementById('fx').onclick=function(){fview.style.display='none'};
 if(!im)fetch('/file?p='+encodeURIComponent(p)+'&tok='+encodeURIComponent(TOK))
  .then(function(r){return r.text()}).then(function(t){
   var pre=fview.querySelector('pre');if(pre)pre.textContent=t.slice(0,200000);});}
 trCv.onmousedown=function(e){tdrag=[e.offsetX,tv0,tv1];tdragMoved=false};
 addEventListener('mouseup',function(){tdrag=null});
 function trHit(mx,my){var best=null,bd=1e9;
  tnodes.forEach(function(n){var dx=n.w?Math.max(n.x-mx,0,mx-n.x-n.w):n.x-mx;
   var dy=n.y-my,d=dx*dx+dy*dy;
   if(d<bd){bd=d;best=n}});
  return bd<250?best:null}
 function trShow(best,e){var o=best.o;trTip.style.display='block';
  var head='<span class="cl" id="trTipX">✕</span>';
  if(best.k=='c'){var col=TCOL[o.tool]||'#888';
   trTip.style.borderLeft='4px solid '+col;
   trTip.innerHTML=head+'<div class="th"><span style="color:'+col+'">'+esc(o.tool)+'</span><span style="color:var(--muted);font-weight:normal">'+fmtTs(o.t)+'</span></div>'+
    '<div class="pr">длительность '+fmtD(o.d||0)+(o.sz?' · результат '+o.sz.toFixed(1)+' KB':'')+
    (o.st=='aborted'?' · <b style="color:#cf222e">прерван</b>':'')+'</div>'+
    (o.img?'<img loading="lazy" src="/file?p='+encodeURIComponent(o.img)+'&tok='+encodeURIComponent(TOK)+'">':'')+
    (o.args?'<div class="lab">аргументы</div><div class="arg">'+esc(human(o.args)).slice(0,2000)+'</div>':'')+
    (o.res?'<div class="lab">результат</div><div class="tx"'+(/^\\s*(Ошибка|ОТКАЗАНО)/.test(o.res)?' style="color:#cf222e"':'')+'>'+esc(human(o.res)).slice(0,3000)+'</div>':'');}
  else if(best.k=='s'){trTip.style.borderLeft='4px solid #8250df';
   trTip.innerHTML=head+'<div class="th"><span style="color:#8250df">◆ этап сессии</span><span style="color:var(--muted);font-weight:normal">'+fmtTs(o.t)+'</span></div>'+
    '<div class="tx" style="color:var(--text)"><b>цель:</b> '+esc(o.goal||'')+'\\n<b>сделано:</b> '+esc(o.done||'')+'\\n<b>статус:</b> '+esc(o.status||'')+
    ((o.entities&&o.entities.length)?'\\n<b>сущности:</b> '+esc(o.entities.join(', ')):'')+'</div>';}
  else{trTip.style.borderLeft='4px solid #1a7f37';
   trTip.innerHTML=head+'<div class="th"><span style="color:#1a7f37">ход пользователя</span><span style="color:var(--muted);font-weight:normal">'+fmtTs(o.t)+'</span></div>'+
    '<div class="tx" style="margin-top:6px">'+esc(cleanTr(o.s)).slice(0,3000)+'</div>';}
  document.getElementById('trTipX').onclick=function(){trTip.style.display='none'};
  var pw=trTip.offsetWidth,ph=trTip.offsetHeight,pw2=trCv.parentElement.clientWidth;
  trTip.style.left=Math.max(4,Math.min(e.offsetX+14,pw2-pw-8))+'px';
  trTip.style.top=Math.max(4,Math.min(e.offsetY+14,trCv.parentElement.clientHeight-ph-8))+'px';}
 trCv.onmousemove=function(e){
  if(tdrag&&TD){var W=trCv.clientWidth,dv=(e.offsetX-tdrag[0])/((W-162)||1)*(tdrag[2]-tdrag[1]);
   if(Math.abs(e.offsetX-tdrag[0])>3)tdragMoved=true;
   tv0=tdrag[1]-dv;tv1=tdrag[2]-dv;drawTr();return;}
  if(!TD){trTip.style.display='none';return;}
  trCv.style.cursor=trHit(e.offsetX,e.offsetY)?'pointer':'default';};
 trCv.onclick=function(e){if(tdragMoved){tdragMoved=false;return;}
  var best=trHit(e.offsetX,e.offsetY);
  if(!best){trTip.style.display='none';return;}
  trShow(best,e)};
trCv.ondblclick=function(){if(TD&&TD.calls&&TD.calls.length){tv0=TD.calls[0].t;
 tv1=TD.calls[TD.calls.length-1].t;drawTr()}};
trCv.onwheel=function(e){e.preventDefault();if(!TD)return;
 var f=e.deltaY>0?1.2:.84,m=trInv(e.offsetX);tv0=m-(m-tv0)*f;tv1=m+(tv1-m)*f;drawTr()};
addEventListener('resize',function(){if(panelOpen())drawTr()});
var _renderBase=render;
render=function(ev){_renderBase(ev);try{trLive(ev)}catch(_){}};
connect();
</script></body></html>
"""


class WebMirror:
    """HTTP+SSE сервер зеркала. Запуск/остановка — из event loop приложения."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0, on_change=None,
                 resolve_image=None, logo_path: str = "", theme: str = "night",
                 history_provider=None, session_dir: str = ""):
        self.host = host
        self.port = port
        self.token = secrets.token_urlsafe(6)
        self.url = ""
        # Папка текущей сессии: панель зеркала (трасса, файлы) читает её.
        self.session_dir = session_dir or ""
        # Тема страницы — та же, что выбрана в TUI (night/day/evening);
        # смена темы в TUI доходит до клиентов событием {t:"theme"}.
        self.theme = theme if theme in ("night", "day", "evening") else "night"
        # Вызывается из event loop при подключении/отключении браузера:
        # on_change(len(self._queues)) — для индикатора клиентов в шапке.
        self._on_change = on_change
        # resolve_image(image_id) -> (bytes, mime) | None — раздача картинок
        # сессии по маркерам [[image:<id>]].
        self._resolve_image = resolve_image
        # Приветственный логотип на странице (assets/logo.png).
        self._logo_path = logo_path
        # history_provider(before, limit) -> (events, cursor) — ленивые
        # страницы истории сессии; cursor 0 означает «старше ничего нет».
        self._history_provider = history_provider
        self._server = None
        self._writers = set()
        self._queues = set()
        self._buffer = deque()
        self._buf_bytes = 0
        self._seq = 0

    # ── публикация событий (только из event loop) ─────────────────────────

    def seed(self, events) -> None:
        """Заполнить буфер историей сессии до подключения клиентов."""
        for ev in events:
            self.publish(ev)

    def publish(self, ev: dict) -> None:
        self._seq += 1
        ev = dict(ev)
        ev["id"] = self._seq
        ev.setdefault("ts", round(time.time(), 3))
        s = json.dumps(ev, ensure_ascii=False)
        self._buffer.append(s)
        self._buf_bytes += len(s)
        while self._buffer and (len(self._buffer) > MAX_EVENTS or self._buf_bytes > MAX_BYTES):
            self._buf_bytes -= len(self._buffer.popleft())
        for q in list(self._queues):
            try:
                q.put_nowait(s)
            except asyncio.QueueFull:
                pass

    # ── жизненный цикл ─────────────────────────────────────────────────────

    async def start(self) -> str:
        self._server = await asyncio.start_server(self._handle, self.host, self.port)
        port = self._server.sockets[0].getsockname()[1]
        self.url = f"http://{self.host}:{port}/?tok={self.token}"
        return self.url

    def close_sync(self) -> None:
        srv, self._server = self._server, None
        if srv is not None:
            try:
                srv.close()
            except Exception:
                pass
        for q in list(self._queues):
            try:
                q.put_nowait(None)
            except asyncio.QueueFull:
                pass
        for w in list(self._writers):
            try:
                w.close()
            except Exception:
                pass

    async def stop(self) -> None:
        self.close_sync()
        if self._server is not None:
            try:
                await self._server.wait_closed()
            except Exception:
                pass

    @property
    def clients(self) -> int:
        return len(self._queues)

    def _notify(self) -> None:
        if self._on_change is not None:
            try:
                self._on_change(self.clients)
            except Exception:
                pass

    # ── HTTP ────────────────────────────────────────────────────────────────

    def _authorized(self, path: str, cookie: str) -> bool:
        qs = parse_qs(urlsplit(path).query)
        tok = (qs.get("tok") or [""])[0]
        if not tok and cookie:
            for part in cookie.split(";"):
                k, _, v = part.strip().partition("=")
                if k == _COOKIE_NAME:
                    tok = v
        return secrets.compare_digest(tok or "", self.token)

    async def _send(self, writer, status: str, ctype: str, body: bytes, extra: str = "") -> None:
        head = (f"HTTP/1.1 {status}\r\nContent-Type: {ctype}\r\n"
                f"Content-Length: {len(body)}\r\nConnection: close\r\n{extra}\r\n").encode()
        writer.write(head + body)
        try:
            await writer.drain()
        except (ConnectionError, Exception):
            pass

    async def _handle(self, reader, writer) -> None:
        try:
            raw = await reader.readuntil(b"\r\n\r\n")
        except Exception:
            try:
                writer.close()
            except Exception:
                pass
            return
        text = raw.decode("latin-1", "replace")
        lines = text.split("\r\n")
        parts = lines[0].split(" ")
        method = parts[0] if parts else ""
        path = parts[1] if len(parts) > 1 else "/"
        cookie = ""
        last_event_id = 0
        for ln in lines[1:]:
            low = ln.lower()
            if low.startswith("cookie:"):
                cookie = ln.split(":", 1)[1].strip()
            elif low.startswith("last-event-id:"):
                try:
                    last_event_id = int(ln.split(":", 1)[1].strip())
                except ValueError:
                    last_event_id = 0
        if method != "GET":
            await self._send(writer, "405 Method Not Allowed",
                             "text/plain; charset=utf-8", "только GET".encode())
            return
        if not self._authorized(path, cookie):
            await self._send(writer, "403 Forbidden", "text/html; charset=utf-8",
                             "<h3>Доступ запрещён</h3><p>Откройте ссылку из консоли — "
                             "в ней одноразовый ключ.</p>".encode())
            return
        route = urlsplit(path).path
        if route in ("/", "/index.html"):
            await self._send(writer, "200 OK", "text/html; charset=utf-8",
                             _PAGE.replace("__THEME__", self.theme).encode(),
                             extra=f"Set-Cookie: {_COOKIE_NAME}={self.token}; Path=/; "
                                   f"HttpOnly; SameSite=Lax\r\nCache-Control: no-store\r\n")
            return
        if route == "/events":
            await self._sse(reader, writer, last_event_id)
            return
        if route == "/history":
            await self._history(writer, urlsplit(path).query)
            return
        if route == "/trace":
            await self._trace(writer)
            return
        if route == "/files":
            await self._files(writer)
            return
        if route == "/file":
            await self._file(writer, urlsplit(path).query)
            return
        if route.startswith("/img/"):
            await self._image(writer, unquote(route[len("/img/"):]))
            return
        if route == "/logo":
            data = None
            try:
                if self._logo_path:
                    with open(self._logo_path, "rb") as f:
                        data = f.read()
            except Exception:
                data = None
            if data:
                await self._send(writer, "200 OK", "image/png", data,
                                 extra="Cache-Control: private, max-age=86400\r\n")
            else:
                await self._send(writer, "404 Not Found", "text/plain; charset=utf-8", b"")
            return
        await self._send(writer, "404 Not Found", "text/plain; charset=utf-8", b"")

    async def _history(self, writer, query: str) -> None:
        if self._history_provider is None:
            await self._send(writer, "200 OK", "application/json; charset=utf-8",
                             b'{"events": [], "cursor": 0}',
                             extra="Cache-Control: no-store\r\n")
            return
        qs = parse_qs(query)
        try:
            before = int((qs.get("before") or ["-1"])[0])
            limit = min(max(int((qs.get("limit") or ["30"])[0]), 1), 300)
        except ValueError:
            before, limit = -1, 30
        try:
            events, cursor = self._history_provider(before, limit)
        except Exception:
            events, cursor = [], 0
        body = json.dumps({"events": list(events), "cursor": cursor},
                          ensure_ascii=False).encode()
        await self._send(writer, "200 OK", "application/json; charset=utf-8", body,
                         extra="Cache-Control: no-store\r\n")

    async def _trace(self, writer) -> None:
        if not self.session_dir:
            await self._send(writer, "200 OK", "application/json; charset=utf-8",
                             b'{"calls": [], "users": [], "samples": [], "resets": [], "trims": []}',
                             extra="Cache-Control: no-store\r\n")
            return
        try:
            from core.session_trace import load_session
            assets = os.path.join(self.session_dir, "trace_assets")
            data = await asyncio.to_thread(load_session, self.session_dir, assets)
        except Exception:
            data = {"calls": [], "users": [], "samples": [], "resets": [], "trims": []}
        await self._send(writer, "200 OK", "application/json; charset=utf-8",
                         json.dumps(data, ensure_ascii=False).encode(),
                         extra="Cache-Control: no-store\r\n")

    def _safe_path(self, rel: str):
        if not self.session_dir or not rel or "\x00" in rel:
            return None
        base = os.path.realpath(self.session_dir)
        full = os.path.realpath(os.path.join(base, rel.lstrip("/\\")))
        if full != base and not full.startswith(base + os.sep):
            return None
        return full if os.path.isfile(full) else None

    async def _files(self, writer) -> None:
        entries = []
        try:
            base = self.session_dir
            names = []
            for root, dirs, files in os.walk(base):
                dirs[:] = [d for d in dirs if d not in (".index", ".edit_backups")]
                for fn in files:
                    rel = os.path.relpath(os.path.join(root, fn), base)
                    names.append(rel.replace("\\", "/"))
                if len(names) > 2000:
                    break
            for rel in names:
                try:
                    st = os.stat(os.path.join(base, rel))
                except OSError:
                    continue
                entries.append({"p": rel, "s": st.st_size, "m": int(st.st_mtime)})
        except Exception:
            pass
        entries.sort(key=lambda e: (-e["m"]))
        body = json.dumps(entries[:2000], ensure_ascii=False).encode()
        await self._send(writer, "200 OK", "application/json; charset=utf-8", body,
                         extra="Cache-Control: no-store\r\n")

    async def _file(self, writer, query: str) -> None:
        qs = parse_qs(query)
        rel = (qs.get("p") or [""])[0]
        full = self._safe_path(unquote(rel))
        if not full:
            await self._send(writer, "404 Not Found", "text/plain; charset=utf-8",
                             "нет файла".encode())
            return
        try:
            with open(full, "rb") as f:
                data = f.read(400_000)
        except OSError:
            await self._send(writer, "500", "text/plain; charset=utf-8",
                             "не читается".encode())
            return
        from core.session_manager import SessionManager
        mime = SessionManager._sniff_mime(data)
        if mime == "application/octet-stream" and b"\x00" in data[:4096]:
            await self._send(writer, "200 OK", "application/octet-stream", data,
                             extra="Cache-Control: no-store\r\n")
            return
        if mime.startswith("image/"):
            await self._send(writer, "200 OK", mime, data,
                             extra="Cache-Control: private, max-age=60\r\n")
            return
        await self._send(writer, "200 OK", "text/plain; charset=utf-8",
                         data.decode("utf-8", "replace").encode(),
                         extra="Cache-Control: no-store\r\n")

    async def _image(self, writer, image_id: str) -> None:
        if not _IMG_ID_RE.fullmatch(image_id) or self._resolve_image is None:
            await self._send(writer, "404 Not Found", "text/plain; charset=utf-8", b"")
            return
        try:
            got = self._resolve_image(image_id)
        except Exception:
            got = None
        if not got:
            await self._send(writer, "404 Not Found", "text/plain; charset=utf-8", b"")
            return
        data, mime = got
        await self._send(writer, "200 OK", mime, data,
                         extra="Cache-Control: private, max-age=86400\r\n")

    @staticmethod
    def _event_id(s: str) -> int:
        try:
            return int(json.loads(s).get("id") or 0)
        except Exception:
            return 0

    @staticmethod
    def _frame(eid: int, s: str) -> bytes:
        # Строка id нужна, чтобы браузер при переподключении прислал
        # Last-Event-ID — сервер досылает только новые события, без дублей.
        head = f"id: {eid}\n".encode() if eid else b""
        return head + b"data: " + s.encode() + b"\n\n"

    async def _sse(self, reader, writer, last_id: int = 0) -> None:
        q = asyncio.Queue(maxsize=2000)
        self._queues.add(q)
        self._writers.add(writer)
        self._notify()
        get_task = None
        # Читатель «в пустоту»: read(1) вернёт EOF, как только браузер
        # закроет соединение, — снимаем клиента сразу, не дожидаясь heartbeat.
        eof_task = asyncio.ensure_future(reader.read(1))
        try:
            writer.write(b"HTTP/1.1 200 OK\r\n"
                         b"Content-Type: text/event-stream; charset=utf-8\r\n"
                         b"Cache-Control: no-store\r\n"
                         b"X-Accel-Buffering: no\r\n\r\n")
            await writer.drain()
            for s in list(self._buffer):
                eid = self._event_id(s)
                if eid <= last_id:
                    continue
                writer.write(self._frame(eid, s))
            await writer.drain()
            while True:
                get_task = asyncio.ensure_future(q.get())
                done, _ = await asyncio.wait(
                    {get_task, eof_task}, timeout=HEARTBEAT_S,
                    return_when=asyncio.FIRST_COMPLETED)
                if eof_task in done:
                    break
                if get_task in done:
                    s = get_task.result()
                    get_task = None
                    if s is None:
                        break
                    writer.write(self._frame(self._event_id(s), s))
                    await writer.drain()
                else:
                    writer.write(b": ping\n\n")
                    await writer.drain()
        except Exception:
            pass
        finally:
            if get_task is not None and not get_task.done():
                get_task.cancel()
            if not eof_task.done():
                eof_task.cancel()
            self._queues.discard(q)
            self._writers.discard(writer)
            self._notify()
            try:
                writer.close()
            except Exception:
                pass
