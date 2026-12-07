/* Anki-Cali Draw annotation overlay: injected into Anki's reviewer page by annotation.py (after core.js).
   Transparent canvas over the card; the bars live in a shadow root (card CSS can't touch them).
   Every bar is its own panel: move, keep on top, close, resize. Default: stacked at the bottom right. */
(function(){
"use strict";
if(window.__ankidraw)return;
const C=window.AnkiDrawCore,P=C.P,svg=C.svg;

const host=document.createElement("div");
host.style.cssText="position:fixed;left:0;top:0;width:0;height:0;z-index:2147483000";
const root=host.attachShadow({mode:"open"});
root.innerHTML='<style>'+C.CSS+`
#wrap{position:fixed;left:0;top:0;width:0;height:0}
#base,#top{position:fixed;left:0;top:0;width:100vw;height:100vh;pointer-events:none;touch-action:none}
#top.live{pointer-events:auto}
#pt,#pc,#pa{position:fixed;right:12px;max-width:94vw;flex-wrap:wrap;justify-content:flex-end;pointer-events:auto;touch-action:none}
#pa{bottom:12px}#pc{bottom:70px}#pt{bottom:128px}
</style><div id="wrap" class="ad-root"><canvas id="base"></canvas><canvas id="top"></canvas><div id="ring" class="ad-ring"></div>
<div id="pt" class="ad-isl ad-ui"></div><div id="pc" class="ad-isl ad-ui"></div><div id="pa" class="ad-isl ad-ui"></div></div>`;
document.body.appendChild(host);
const $=id=>root.getElementById(id),wrap=$("wrap"),top=$("top");

const S={pressure:.7,zen:"writing",zenKey:"",layout:{},finger:"auto",cursor:"cross",cursorSize:24,favs:["#e03131","#1971c2","#2f9e44","#f08c00","#9c36b5"]};
let live=true,zenHidden=false,busyTimer=null,shown=false;
C.installTips(wrap);

const D=C.engine({base:$("base"),top:top,ring:$("ring"),view:{x:0,y:0,z:1},docMode:true,S:S,inkDark:"#f2f2f2",textHost:wrap,
  isDark:()=>wrap.classList.contains("dark"),
  accent:()=>getComputedStyle(wrap).getPropertyValue("--ac").trim(),
  hooks:{sel:onSel,busy:onBusy}});

/* ---- bar 1: tools ---- */
function btn(parent,html,tip,fn,cls){const b=C.el("button",cls||"",html);if(tip)b.setAttribute("data-tip",tip);if(fn)b.onclick=fn;parent.appendChild(b);return b}
const sep=parent=>parent.appendChild(C.el("div","ad-sep"));
const pt=$("pt"),pc=$("pc"),pa=$("pa");
const modeBtn=btn(pt,svg(P.pointer),"Interact with the card (click a tool to draw again)",()=>setLive(!live));
function setLive(v){D.finish();live=v;top.classList.toggle("live",v);modeBtn.classList.toggle("on",!v);
  modeBtn.setAttribute("data-tip",v?"Drawing. Click to interact with the card":"Interacting. Click to draw again");
  if(!v)$("ring").style.display="none"}
sep(pt);
const tb={};
function setTool(t){D.setTool(t);for(const k in tb)tb[k].classList.toggle("on",k===t);if(!live)setLive(true)}
[["select","Select / move / resize / rotate (double-click a text to edit it)"],["pen","Pen"],["hl","Highlighter"],["line","Line"],["arrow","Arrow"],["rect","Rectangle"],["ellipse","Ellipse"],
 ["text","Text - click where you want to type, click outside to finish (size follows the thickness)"],["eraser","Eraser"]]
 .forEach(([t,h])=>tb[t]=btn(pt,svg(t==="select"?P.move:P[t]),h,()=>setTool(t)));
sep(pt);
btn(pt,svg(P.undo),"Undo",D.undo);btn(pt,svg(P.redo),"Redo",D.redo);
const trashBtn=btn(pt,svg(P.trash),"Clear annotations",()=>D.hasSel?D.delSel():D.clear());
const eyeBtn=btn(pt,svg(P.eye),"",()=>api.toggleZen());

/* ---- bar 2: colours + thickness ---- */
const swHost=C.el("div");swHost.style.cssText="display:flex;align-items:center;gap:5px;padding:0 3px";pc.appendChild(swHost);
const same=(a,b)=>String(a).toLowerCase()===String(b).toLowerCase();
function markSwatch(){[...swHost.querySelectorAll(".ad-sw[data-c]")].forEach(b=>b.classList.toggle("on",same(b.getAttribute("data-c"),D.color)))}
function pick(c){D.setColor(c,true);markSwatch()}
function setFavs(f){S.favs=f;renderSwatches();picker.renderFavs();pycmd("ankidraw:favs:"+JSON.stringify(f))}
function sbtn(tip,fn,cls){const b=C.el("button",cls);b.setAttribute("data-tip",tip);b.onclick=fn;swHost.appendChild(b);return b}
function renderSwatches(){
  swHost.innerHTML="";
  const ink=sbtn("Default (yellow for highlighter)",()=>pick("auto"),"ad-sw");ink.setAttribute("data-c","auto");ink.style.background="linear-gradient(135deg,#1e1e1e 50%,#ffd43b 50%)";
  S.favs.forEach((c,i)=>{const b=sbtn("Favourite "+(i+1)+" (right-click: replace with the current colour)",()=>pick(c),"ad-sw");
    b.setAttribute("data-c",c);b.style.background=c;
    b.oncontextmenu=ev=>{ev.preventDefault();if(D.color!=="auto"&&!same(D.color,c)){const f=S.favs.slice();f[i]=D.color;setFavs(f)}}});
  const sp=sbtn("Colour spectrum - pick any colour, save 5 favourites",()=>picker.toggle(),"ad-sw ad-spec");sp.setAttribute("data-spec","1");
  markSwatch();
}
const picker=C.makePicker({parent:wrap,getColor:()=>D.color,getFavs:()=>S.favs,setFavs:setFavs,
  onPick:(c,final)=>{D.setColor(c,final);markSwatch()},
  place:pop=>{const r=pc.getBoundingClientRect();                      // above (or below) the colours bar, wherever it is
    pop.style.left=Math.max(8,Math.min(innerWidth-pop.offsetWidth-8,r.right-pop.offsetWidth))+"px";
    let y=r.top-pop.offsetHeight-10;if(y<8)y=Math.min(innerHeight-pop.offsetHeight-8,r.bottom+10);pop.style.top=y+"px"}});
renderSwatches();
sep(pc);
const wbox=C.el("div","ad-wrap"),wdot=C.el("div","ad-wdot","<i></i>"),wl=C.el("div","ad-wl","3");
function showWidth(w){wl.textContent=w;wdot.firstChild.style.width=wdot.firstChild.style.height=Math.min(20,Math.max(2,w))+"px"}
const ws=C.makeSlider({min:1,max:40,step:.5,value:3,vertical:false,tip:"Pen thickness (slide right = thicker)",buttons:true,btnStep:1,
  onInput:v=>{D.setWidth(v);showWidth(v)},onChange:()=>D.applyWidthToSelection()});
wbox.appendChild(wdot);wbox.appendChild(ws.el);wbox.appendChild(wl);pc.appendChild(wbox);showWidth(3);

/* ---- bar 3: actions ---- */
btn(pa,svg(P.copy)+"Copy","Copy the card with your annotations to the clipboard",()=>pycmd("ankidraw:copy"),"pri");
btn(pa,svg(P.gear),"Anki-Cali Draw settings",()=>pycmd("ankidraw:settings"));
btn(pa,svg(P.close),"Close annotation mode",()=>{api.hide();pycmd("ankidraw:closed")});
function onSel(n){trashBtn.setAttribute("data-tip",n?"Delete selection":"Clear annotations")}

/* ---- zen mode ---- */
const ghost=C.el("button","ad-ghost",svg(P.eye));ghost.setAttribute("data-tip","Show the tools again");ghost.onclick=()=>api.toggleZen();wrap.appendChild(ghost);
function updateZenTip(){eyeBtn.setAttribute("data-tip","Zen mode: hide all tools. Bring them back with the faint eye in the corner")}
function applyZen(){wrap.classList.toggle("zen",zenHidden);if(zenHidden)picker.close()}
function onBusy(b){
  if(S.zen!=="writing")return;
  clearTimeout(busyTimer);
  if(b){wrap.classList.add("writing");picker.close()}else busyTimer=setTimeout(()=>wrap.classList.remove("writing"),250);
}

/* ---- every bar is its own panel: move, keep on top, close, resize ---- */
const panels=C.makePanels({root:wrap,layout:{},
  panels:[{el:pt,id:"tools",title:"Tools"},{el:pc,id:"colours",title:"Colours & thickness"},{el:pa,id:"actions",title:"Actions"}],
  onSave:l=>pycmd("ankidraw:layout:"+JSON.stringify(l))});

/* ---- API for Python ---- */
function configure(o){
  const zen=S.zen;Object.assign(S,o);
  if("dark" in o){wrap.classList.toggle("dark",!!o.dark);D.redraw()}
  if("favs" in o){renderSwatches();picker.renderFavs()}
  D.updateCursor();
  if("zen" in o&&o.zen!==zen){zenHidden=S.zen==="toggle";wrap.classList.remove("writing");applyZen()}
}
const api=window.__ankidraw={
  show(o){configure(o||{});
    if(!shown){zenHidden=S.zen==="toggle";shown=true;if(o&&o.layout)panels.load(o.layout)}   // re-shows (new card) keep zen state + layout
    applyZen();host.style.display="";setLive(true);D.resize()},
  hide(){D.finish();picker.close();host.style.display="none"},
  configure:configure,
  setTheme(d){configure({dark:!!d})},
  toggleZen(){zenHidden=!zenHidden;applyZen()},
  resetLayout(){panels.reset()},
  clear:D.clear,dump:D.dump,load:D.load,
  prep(){wrap.classList.add("shot");D.hideSel(true);return 1},          // hide the bars + selection box for a screenshot
  unprep(){wrap.classList.remove("shot");D.hideSel(false);return 1}
};
setTool("pen");setLive(true);D.resize();updateZenTip();
})();
