/* Anki-Cali Draw core: the drawing engine and UI helpers shared by the blackboard page and the
   on-card annotation overlay. Written for old Chromium (no ?. / ?? / CSS inset). */
window.AnkiDrawCore=window.AnkiDrawCore||(function(){
"use strict";

/* ------------------------------------------------------------------ icons / css / dom helpers */
const P={
 select:'<path d="M5 3l14 8-6 2-2 6z"/>',
 pen:'<path d="M17 3a2.8 2.8 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/>',
 hl:'<path d="M9 11l-6 6v3h9l3-3"/><path d="M22 12l-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4"/>',
 line:'<path d="M5 19L19 5"/>',arrow:'<path d="M5 19L19 5M9 5h10v10"/>',
 rect:'<rect x="4" y="5" width="16" height="14" rx="2"/>',ellipse:'<ellipse cx="12" cy="12" rx="9" ry="7"/>',
 eraser:'<path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21"/><path d="M22 21H7"/><path d="m5 11 9 9"/>',
 hand:'<path d="M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20"/>',
 move:'<path d="M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20"/>',
 pointer:'<path d="M5 3l14 8-6 2-2 6z"/>',
 undo:'<path d="M9 14L4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
 redo:'<path d="M15 14l5-5-5-5"/><path d="M20 9H9.5a5.5 5.5 0 0 0 0 11H13"/>',
 trash:'<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6"/>',
 copy:'<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
 save:'<path d="M12 3v12M7 10l5 5 5-5M4 21h16"/>',
 minus:'<path d="M5 12h14"/>',plus:'<path d="M12 5v14M5 12h14"/>',
 fit:'<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
 gear:'<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9L17 7M7 17l-2.1 2.1"/>',
 pin:'<path d="M12 17v5M9 3h6l-1 6 3 3v2H7v-2l3-3z"/>',
 layout:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
 eye:'<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
 close:'<path d="M6 6l12 12M18 6L6 18"/>',
 text:'<path d="M4 7V5h16v2M9 19h6M12 5v14"/>',
 box:'<rect x="4" y="5" width="16" height="14" rx="2" fill="currentColor"/>',
 crop:'<path d="M6 2v14a2 2 0 0 0 2 2h14"/><path d="M18 22V8a2 2 0 0 0-2-2H2"/>',
 rotl:'<path d="M3 3v6h6"/><path d="M3.5 13A9 9 0 1 0 6 6.3L3 9"/>',
 rotr:'<path d="M21 3v6h-6"/><path d="M20.5 13A9 9 0 1 1 18 6.3L21 9"/>',
 dup:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
 grid:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18M15 3v18"/>',
 pdf:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
 lock:'<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
 front:'<rect x="8" y="8" width="13" height="13" rx="2" fill="currentColor"/><path d="M4 16V5a1 1 0 0 1 1-1h11"/>',
 image:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="M21 15l-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
 paste:'<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>'
};
const svg=(p,w)=>'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="'+(w||2)+'" stroke-linecap="round" stroke-linejoin="round">'+p+'</svg>';
const el=(tag,cls,html)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(html!=null)e.innerHTML=html;return e};
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));

const CSS=`
.ad-root{--fg:#1e1e1e;--isl:#fff;--bd:#e1e1ea;--ac:#6965db;--acl:#e3e2fe;--on:#fff;--mut:#7a7a8c;color:var(--fg);font:13px system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-user-select:none;user-select:none}
.ad-root.dark{--fg:#e6e6e6;--isl:#2a2a31;--bd:#454552;--ac:#a8a5ff;--acl:#3e3c66;--on:#121212;--mut:#9a9aab}
.ad-root *{box-sizing:border-box}
.ad-ui{transition:opacity .15s}
.ad-isl{display:flex;gap:2px;align-items:center;background:var(--isl);border:1px solid var(--bd);border-radius:12px;padding:4px;box-shadow:0 2px 12px rgba(0,0,0,.18);cursor:default}
.ad-root button{display:inline-flex;align-items:center;justify-content:center;gap:6px;background:none;border:0;color:var(--fg);border-radius:8px;min-width:32px;height:32px;padding:0 7px;cursor:pointer;font:inherit}
.ad-root button:hover{background:rgba(127,127,127,.2)}
.ad-root button.on{background:var(--acl);color:var(--ac)}
.ad-root button.pri{background:var(--ac);color:var(--on);font-weight:600;padding:0 12px}
.ad-root button.txt{padding:0 12px}
.ad-root .ad-sw{min-width:22px;width:22px;height:22px;padding:0;border-radius:50%;border:2px solid var(--isl);box-shadow:0 0 0 1px var(--bd)}
.ad-root .ad-sw.on{box-shadow:0 0 0 2px var(--ac)}
.ad-root .ad-spec{background:conic-gradient(#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00)}
.ad-sep{background:var(--bd);width:1px;height:20px;margin:0 4px;flex:none}
.ad-vert .ad-sep{width:20px;height:1px;margin:3px 0}
.ad-root svg{display:block}
.ad-wrap{display:flex;align-items:center;gap:6px;padding:0 4px}
.ad-slider{position:relative;background:var(--bd);border-radius:4px;cursor:pointer;touch-action:none;flex:none}
.ad-slider::after{content:"";position:absolute;left:-9px;right:-9px;top:-7px;bottom:-7px}
.ad-slider.v{width:6px;height:84px}
.ad-slider.h{height:6px;width:84px}
.ad-sfill{position:absolute;left:0;bottom:0;background:var(--ac);border-radius:4px;pointer-events:none}
.ad-slider.v .ad-sfill{width:100%}.ad-slider.h .ad-sfill{height:100%}
.ad-stepper{display:flex;align-items:center;gap:6px}
.ad-stepper.v{flex-direction:column}
.ad-root .ad-sbtn{min-width:22px;width:22px;height:22px;padding:0;border-radius:50%;background:rgba(127,127,127,.16);touch-action:none}
.ad-sbtn svg{width:12px;height:12px}
.ad-sthumb{position:absolute;width:14px;height:14px;border-radius:50%;background:var(--isl);border:2px solid var(--ac);pointer-events:none;box-shadow:0 1px 3px rgba(0,0,0,.3)}
.ad-slider.v .ad-sthumb{left:-4px}.ad-slider.h .ad-sthumb{top:-4px}
.ad-wl{min-width:26px;text-align:center;color:var(--mut);font-variant-numeric:tabular-nums}
.ad-wdot{display:flex;align-items:center;justify-content:center;width:22px;height:22px}
.ad-wdot i{display:block;border-radius:50%;background:var(--fg);max-width:20px;max-height:20px;min-width:2px;min-height:2px}
.ad-vert .ad-wrap{flex-direction:column;padding:2px 0;gap:8px}
.ad-tip{position:fixed;left:0;top:0;z-index:2147483647;background:var(--fg);color:var(--isl);padding:5px 9px;border-radius:7px;font-size:12px;pointer-events:none;opacity:0;transition:opacity .12s;white-space:nowrap}
.ad-tip.show{opacity:1}
.ad-ring{position:fixed;left:0;top:0;border:2px solid var(--fg);background:rgba(127,127,127,.18);border-radius:50%;pointer-events:none;display:none;z-index:6}
.ad-pop{position:fixed;z-index:900;width:204px;padding:10px;background:var(--isl);border:1px solid var(--bd);border-radius:12px;box-shadow:0 6px 22px rgba(0,0,0,.3);cursor:default}
.ad-pop canvas{display:block;width:180px;height:120px;border-radius:6px;cursor:crosshair;touch-action:none}
.ad-pop input[type=range]{display:block;width:180px;margin:8px 0;height:12px;border-radius:6px;-webkit-appearance:none;appearance:none;background:linear-gradient(90deg,#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00)}
.ad-pop input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;background:#fff;border:2px solid #444}
.ad-row{display:flex;align-items:center;gap:8px}
.ad-prev{width:26px;height:26px;border-radius:6px;border:1px solid var(--bd);flex:none}
.ad-hex{flex:1;min-width:0;border:1px solid var(--bd);background:transparent;color:var(--fg);border-radius:6px;padding:4px 6px;font:12px ui-monospace,Consolas,monospace;-webkit-user-select:text;user-select:text}
.ad-fl{margin:8px 0 6px;color:var(--mut);font-size:11px;line-height:1.3}
.ad-favs{display:flex;gap:6px}
.ad-root .ad-panel{position:fixed;z-index:5}
.ad-root .ad-panel.pinned{z-index:800}
.ad-pill{position:absolute;left:0;bottom:100%;display:flex;align-items:center;gap:2px;height:26px;padding:0 3px;background:var(--isl);border:1px solid var(--bd);border-bottom:0;
  border-radius:8px 8px 0 0;font-size:11px;color:var(--mut);opacity:0;visibility:hidden;pointer-events:none;transition:opacity .12s,visibility 0s .12s;white-space:nowrap;cursor:default}
.ad-panel.pill-below>.ad-pill{bottom:auto;top:100%;border-bottom:1px solid var(--bd);border-top:0;border-radius:0 0 8px 8px}
/* the handle appears after a short hover (not when the pointer just passes over a bar) and stays while you use it */
.ad-panel:hover>.ad-pill{opacity:1;visibility:visible;pointer-events:auto;transition:opacity .12s .3s,visibility 0s .3s}
.ad-panel.dragging>.ad-pill{opacity:1;visibility:visible;pointer-events:auto;transition-delay:0s}
.ad-pgrip{display:flex;align-items:center;gap:4px;height:100%;padding:0 6px;cursor:move;touch-action:none}
.ad-root .ad-pill button{min-width:20px;height:20px;padding:0 3px;border-radius:5px}
.ad-root .ad-pill .ad-ppct{min-width:42px;padding:0 4px;font-size:11px;font-variant-numeric:tabular-nums;color:var(--fg)}
.ad-pill .ad-psep{width:1px;height:14px;background:var(--bd);margin:0 3px}
.ad-pill svg{width:13px;height:13px}
.ad-root .ad-barsbtn{position:fixed;left:10px;top:10px;z-index:850;width:30px;height:30px;min-width:30px;padding:0;border-radius:50%;background:var(--isl);border:1px solid var(--bd);opacity:.4;transition:opacity .15s}
.ad-root .ad-barsbtn:hover{opacity:1}
.ad-barsmenu{position:fixed;left:10px;top:46px;z-index:950;min-width:210px;padding:8px;background:var(--isl);border:1px solid var(--bd);border-radius:12px;box-shadow:0 6px 22px rgba(0,0,0,.3)}
.ad-barsmenu label{display:flex;align-items:center;gap:8px;padding:5px 6px;border-radius:6px;cursor:pointer}
.ad-barsmenu label:hover{background:rgba(127,127,127,.15)}
.ad-barsmenu input{margin:0;accent-color:var(--ac)}
.ad-barsmenu hr{border:0;border-top:1px solid var(--bd);margin:6px 0}
.ad-root.zen .ad-ui,.ad-root.writing .ad-ui,.ad-root.zen .ad-pop,.ad-root.writing .ad-pop{opacity:0!important;pointer-events:none!important}
.ad-root.writing.lifted .ad-ui,.ad-root.writing.lifted .ad-pop{pointer-events:auto!important}
/* while zen mode hides the tools, one faint eye stays so you can always bring them back (also on touch screens) */
.ad-root .ad-ghost{display:none;position:fixed;top:10px;right:10px;z-index:960;width:32px;height:32px;min-width:32px;padding:0;border-radius:50%;
  color:#e03131;background:var(--isl);border:1px solid #e03131;box-shadow:0 1px 6px rgba(0,0,0,.2);opacity:.4;transition:opacity .15s;pointer-events:auto}
.ad-root.zen .ad-ghost{display:inline-flex}
.ad-root .ad-ghost:hover{opacity:1;background:var(--isl);color:#e03131}
.ad-root.shot .ad-ui,.ad-root.shot .ad-ring,.ad-root.shot .ad-pop,.ad-root.shot .ad-ghost,.ad-root.shot .ad-text{visibility:hidden}
/* text tool: the box you type into (drawn on the canvas once you finish) */
.ad-root .ad-text{position:fixed;left:0;top:0;z-index:4;margin:0;padding:0;border:0;outline:1px dashed var(--ac);outline-offset:3px;background:transparent;
  resize:none;overflow:hidden;white-space:pre;transform-origin:0 0;min-width:4px;-webkit-user-select:text;user-select:text;caret-color:var(--ac)}
`;

function hsv2hex(h,s,v){
  const f=n=>{const k=(n+h/60)%6;return v-v*s*Math.max(0,Math.min(k,4-k,1))};
  const x=n=>("0"+Math.round(f(n)*255).toString(16)).slice(-2);return"#"+x(5)+x(3)+x(1)}
function hex2hsv(hex){
  const m=/^#?([0-9a-f]{6})$/i.exec(hex||"");if(!m)return null;
  const n=parseInt(m[1],16),r=(n>>16&255)/255,g=(n>>8&255)/255,b=(n&255)/255,mx=Math.max(r,g,b),mn=Math.min(r,g,b),d=mx-mn;
  let h=0;if(d){h=mx===r?((g-b)/d)%6:mx===g?(b-r)/d+2:(r-g)/d+4;h=(h*60+360)%360}
  return[h,mx?d/mx:0,mx]}

/* ------------------------------------------------------------------ text elements
   {t:"text", s:"the text", fs:font size, a:rotation (radians), p:[[x,y]] = top-left corner}.
   Rotation and scaling are stored, not baked into points (letters cannot be turned into points). */
const FONT='"Segoe UI",system-ui,-apple-system,Roboto,"Helvetica Neue",Arial,sans-serif',LH=1.25;
const mctx=document.createElement("canvas").getContext("2d");
function textSize(e){
  mctx.font=e.fs+"px "+FONT;const ls=String(e.s).split("\n");let w=0;
  for(const l of ls)w=Math.max(w,mctx.measureText(l).width);
  return[Math.max(w,e.fs*.3),ls.length*e.fs*LH]}
/* picture elements (Grimoire): {t:"img", src, iw, ih (shown size), a, p:[[x,y]] = top-left, sx,sy,sw,sh = the part of
   the picture file shown (crop; whole file when absent)}. src: a data: URL or a Grimoire picture on Anki's own server.
   Pictures sit under all ink and the eraser leaves them alone. */
// data: URL, a picture in the add-on's user_files/grimoire, or one saved with a drawing in the media folder
const IMG_SRC=/^(data:image\/(png|jpe?g|gif|webp|bmp);base64,|\/_addons\/[^?#]+\/user_files\/grimoire\/[^\/?#]+\.(png|jpe?g|gif|webp|bmp)$|\/_cali-draw-pic-[0-9a-f]+\.(png|jpe?g|gif|webp|bmp)$)/i;
const IMGS=new Map(),imgWaiters=[],imgFailed=[];
function imgOf(src){
  let im=IMGS.get(src);
  if(!im){im=new Image();im.onload=()=>imgWaiters.forEach(f=>f());im.onerror=()=>imgFailed.forEach(f=>f(src));IMGS.set(src,im);im.src=src}
  return im}
const isBox=e=>e.t==="text"||e.t==="img";
const boxSize=e=>e.t==="img"?[e.iw,e.ih]:textSize(e);
function textCorners(e){
  const z=boxSize(e),a=e.a||0,c=Math.cos(a),s=Math.sin(a),x=e.p[0][0],y=e.p[0][1];
  return[[0,0],[z[0],0],[z[0],z[1]],[0,z[1]]].map(q=>[x+q[0]*c-q[1]*s,y+q[0]*s+q[1]*c])}

/* ------------------------------------------------------------------ hotkeys
   Keys come from the Hotkeys window as Qt "portable text" ("Ctrl+Shift+Z", "F13", "Del", "+").
   A key matches by its position (e.code, layout-proof for letters / digits) or by the character it types.
   On macOS Qt's "Ctrl" is the Command key and "Meta" the Control key. */
const KEYN={" ":"SPACE",SPACEBAR:"SPACE",DELETE:"DEL",ESCAPE:"ESC",ENTER:"RETURN",ARROWLEFT:"LEFT",ARROWRIGHT:"RIGHT",ARROWUP:"UP",ARROWDOWN:"DOWN",
  PAGEUP:"PGUP",PAGEDOWN:"PGDOWN",INSERT:"INS"};
const IS_MAC=/Mac/i.test(navigator.platform||"");
function parseKey(str){
  const s=String(str).trim();let key,mods;
  if(s==="+"||/\+\+$/.test(s)){key="+";mods=s.slice(0,-2)}
  else{const i=s.lastIndexOf("+");key=i<0?s:s.slice(i+1);mods=i<0?"":s.slice(0,i)}
  const m=mods?mods.toLowerCase().split("+"):[];key=key.toUpperCase();key=KEYN[key]||key;
  return{k:key,c:m.indexOf("ctrl")>=0,a:m.indexOf("alt")>=0,s:m.indexOf("shift")>=0,m:m.indexOf("meta")>=0,sym:key.length===1&&!/[A-Z0-9]/.test(key)}}
function eventKeys(e){
  const out=[],c=e.code||"";let m;
  if((m=/^Key([A-Z])$/.exec(c)))out.push(m[1]);
  else if((m=/^(?:Digit|Numpad)(\d)$/.exec(c)))out.push(m[1]);
  else if(/^F\d{1,2}$/.test(c))out.push(c);
  let k=String(e.key||"").toUpperCase();k=KEYN[k]||k;
  if(k&&out.indexOf(k)<0)out.push(k);
  if(k==="RETURN")out.push("ENTER");
  return out}
function matchKey(e,map){                                 // -> action id or null
  if(!map)return null;
  const names=eventKeys(e),ctrl=IS_MAC?e.metaKey:e.ctrlKey,meta=IS_MAC?e.ctrlKey:e.metaKey;
  for(const action in map){
    const keys=map[action];if(!Array.isArray(keys))continue;
    for(const str of keys){
      const p=parseKey(str);
      if(names.indexOf(p.k)<0||p.c!==!!ctrl||p.a!==!!e.altKey||p.m!==!!meta)continue;
      if(!p.sym&&p.s!==!!e.shiftKey)continue;           // "+", "!", ... may need Shift to be typed: Shift is not compared
      return action}}
  return null}

/* ------------------------------------------------------------------ tooltips (HTML, not native)
   Native title="" tooltips are OS windows: on a see-through window they render as black bars. */
function installTips(root){
  const tip=el("div","ad-tip");root.appendChild(tip);let t=null;
  const hide=()=>{clearTimeout(t);tip.classList.remove("show")};
  root.addEventListener("pointerover",e=>{
    const b=e.target.closest?e.target.closest("[data-tip]"):null;if(!b)return;
    clearTimeout(t);
    t=setTimeout(()=>{tip.textContent=b.getAttribute("data-tip");tip.classList.add("show");
      const r=b.getBoundingClientRect(),tw=tip.offsetWidth,th=tip.offsetHeight;
      let x=r.left+r.width/2-tw/2,y=r.bottom+8;if(y+th>innerHeight-4)y=r.top-th-8;
      x=clamp(x,4,innerWidth-tw-4);tip.style.transform="translate("+x+"px,"+y+"px)"},350)});
  root.addEventListener("pointerout",e=>{if(e.target.closest&&e.target.closest("[data-tip]"))hide()});
  root.addEventListener("pointerdown",hide,true);
}

/* ------------------------------------------------------------------ custom slider (vertical or horizontal)
   Native vertical <input type=range> is inconsistent between Chromium versions, so draw our own. */
function makeSlider(o){
  const box=el("div","ad-slider "+(o.vertical?"v":"h")),fill=el("i","ad-sfill"),thumb=el("b","ad-sthumb");
  box.appendChild(fill);box.appendChild(thumb);if(o.tip)box.setAttribute("data-tip",o.tip);
  let v=o.value,dragging=false;
  function paint(){const f=clamp((v-o.min)/(o.max-o.min),0,1)*100;
    if(o.vertical){fill.style.height=f+"%";thumb.style.bottom="calc("+f+"% - 7px)"}
    else{fill.style.width=f+"%";thumb.style.left="calc("+f+"% - 7px)"}}
  function fromEvent(e){
    const r=box.getBoundingClientRect(),f=clamp(o.vertical?1-(e.clientY-r.top)/r.height:(e.clientX-r.left)/r.width,0,1);
    const nv=clamp(Math.round((o.min+f*(o.max-o.min))/o.step)*o.step,o.min,o.max);
    if(nv!==v){v=nv;paint();o.onInput(v)}}
  box.addEventListener("pointerdown",e=>{dragging=true;try{box.setPointerCapture(e.pointerId)}catch(_){}fromEvent(e)});
  box.addEventListener("pointermove",e=>{if(dragging)fromEvent(e)});
  ["pointerup","pointercancel"].forEach(n=>box.addEventListener(n,()=>{if(dragging){dragging=false;if(o.onChange)o.onChange(v)}}));
  paint();
  if(!o.buttons)return{el:box,get value(){return v},set(nv){v=nv;paint()}};
  // + / - buttons: one click = one step, hold = keep stepping
  const wrap=el("div","ad-stepper "+(o.vertical?"v":"h")),stepBy=o.btnStep||o.step;
  function mk(sign){
    const b=el("button","ad-sbtn",svg(sign>0?P.plus:P.minus));b.setAttribute("data-tip",sign>0?(o.plusTip||"Thicker"):(o.minusTip||"Thinner"));
    let t1=null,t2=null,held=false;
    const step=()=>{const nv=clamp(Math.round((v+sign*stepBy)/o.step)*o.step,o.min,o.max);if(nv!==v){v=nv;paint();o.onInput(v)}};
    const stop=()=>{clearTimeout(t1);clearInterval(t2);if(held){held=false;if(o.onChange)o.onChange(v)}};
    b.addEventListener("pointerdown",e=>{
      if(e.button>0&&e.pointerType==="mouse")return;
      held=true;try{b.setPointerCapture(e.pointerId)}catch(_){}step();
      t1=setTimeout(()=>{t2=setInterval(step,70)},400);e.preventDefault()});
    ["pointerup","pointercancel"].forEach(n=>b.addEventListener(n,stop));
    b.addEventListener("click",e=>{if(e.detail===0){step();if(o.onChange)o.onChange(v)}});   // keyboard activation
    return b}
  const minus=mk(-1),plus=mk(1);
  if(o.vertical){wrap.appendChild(plus);wrap.appendChild(box);wrap.appendChild(minus)}     // up = thicker
  else{wrap.appendChild(minus);wrap.appendChild(box);wrap.appendChild(plus)}
  return{el:wrap,get value(){return v},set(nv){v=nv;paint()}};
}

/* ------------------------------------------------------------------ colour picker + 5 favourites */
function makePicker(h){
  const pop=el("div","ad-pop ad-ui",
    '<canvas class="ad-sv" width="180" height="120"></canvas><input class="ad-hue" type="range" min="0" max="360" step="1">'+
    '<div class="ad-row"><span class="ad-prev"></span><input class="ad-hex" maxlength="7" spellcheck="false"></div>'+
    '<div class="ad-fl">Favourites: click a slot to save this colour there</div><div class="ad-favs"></div>');
  pop.style.display="none";h.parent.appendChild(pop);
  const sv=pop.querySelector(".ad-sv"),hue=pop.querySelector(".ad-hue"),hex=pop.querySelector(".ad-hex"),
        prev=pop.querySelector(".ad-prev"),slots=pop.querySelector(".ad-favs"),g=sv.getContext("2d");
  let H=0,S=1,V=1,dragging=false;
  const cur=()=>hsv2hex(H,S,V);
  function paint(){
    g.clearRect(0,0,180,120);g.fillStyle="hsl("+H+",100%,50%)";g.fillRect(0,0,180,120);
    let a=g.createLinearGradient(0,0,180,0);a.addColorStop(0,"#fff");a.addColorStop(1,"rgba(255,255,255,0)");g.fillStyle=a;g.fillRect(0,0,180,120);
    a=g.createLinearGradient(0,0,0,120);a.addColorStop(0,"rgba(0,0,0,0)");a.addColorStop(1,"#000");g.fillStyle=a;g.fillRect(0,0,180,120);
    g.lineWidth=2;g.strokeStyle="#fff";g.beginPath();g.arc(S*180,(1-V)*120,6,0,7);g.stroke();
    g.lineWidth=1;g.strokeStyle="#000";g.beginPath();g.arc(S*180,(1-V)*120,7.5,0,7);g.stroke();
  }
  function changed(final){const c=cur();prev.style.background=c;hex.value=c;paint();h.onPick(c,!!final)}
  function setHex(c){const a=hex2hsv(c);if(!a)return false;H=a[0];S=a[1];V=a[2];hue.value=H;prev.style.background=c;hex.value=c;paint();return true}
  const at=e=>{const r=sv.getBoundingClientRect();S=clamp((e.clientX-r.left)/r.width,0,1);V=1-clamp((e.clientY-r.top)/r.height,0,1);changed(false)};
  sv.addEventListener("pointerdown",e=>{dragging=true;try{sv.setPointerCapture(e.pointerId)}catch(_){}at(e)});
  sv.addEventListener("pointermove",e=>{if(dragging)at(e)});
  ["pointerup","pointercancel"].forEach(n=>sv.addEventListener(n,()=>{if(dragging){dragging=false;changed(true)}}));
  hue.addEventListener("input",()=>{H=+hue.value;changed(false)});
  hue.addEventListener("change",()=>changed(true));
  hex.addEventListener("change",()=>{let v=hex.value.trim();if(v[0]!=="#")v="#"+v;if(setHex(v))h.onPick(cur(),true);else hex.value=cur()});
  hex.addEventListener("keydown",e=>e.stopPropagation());
  function renderFavs(){
    slots.innerHTML="";
    h.getFavs().forEach((c,i)=>{const b=el("button","ad-sw");b.style.background=c;b.setAttribute("data-tip","Save this colour in slot "+(i+1));
      b.onclick=()=>{const f=h.getFavs().slice();f[i]=cur();h.setFavs(f);renderFavs()};slots.appendChild(b)});
  }
  const api={
    el:pop,renderFavs,
    isOpen:()=>pop.style.display!=="none",
    open(){const c=h.getColor();setHex(c==="auto"?"#e03131":c);renderFavs();pop.style.display="block";h.place(pop)},
    close(){pop.style.display="none"},
    toggle(){api.isOpen()?api.close():api.open()}
  };
  h.parent.addEventListener("pointerdown",e=>{
    if(!api.isOpen()||pop.contains(e.target))return;
    if(e.target.closest&&e.target.closest("[data-spec]"))return;
    api.close()},true);
  return api;
}

/* ------------------------------------------------------------------ floating bars
   Every toolbar is its own panel: drag it, keep it on top, close it, resize it. The layout is
   saved through o.onSave. A small "bars" button re-opens closed ones and resets the layout. */
function makePanels(o){
  const root=o.root,list=[],KEEP=48;let zTop=20,timer=null;
  const layout=o.layout||{};
  const fromLayout=l=>l?{x:typeof l.x==="number"?l.x:null,y:typeof l.y==="number"?l.y:null,
    s:typeof l.x==="number"&&typeof l.s==="number"?clamp(l.s,.5,2.5):1,pin:!!l.pin,closed:!!l.closed}
    :{x:null,y:null,s:1,pin:false,closed:false};
  const snapshot=()=>{const out={};list.forEach(p=>{const s=p.st,c={};
    if(s.x!=null){c.x=Math.round(s.x);c.y=Math.round(s.y)}
    if(s.s&&s.s!==1)c.s=+s.s.toFixed(2);if(s.pin)c.pin=1;if(s.closed)c.closed=1;
    if(Object.keys(c).length)out[p.id]=c});return out};
  const save=()=>{clearTimeout(timer);timer=setTimeout(()=>{if(o.onSave)o.onSave(snapshot())},400)};
  function apply(p){
    const s=p.st,e=p.el;
    e.style.display=s.closed?"none":"";
    e.classList.toggle("pinned",!!s.pin);if(s.pin)e.style.zIndex="";
    if(s.x!=null){e.style.left=s.x+"px";e.style.top=s.y+"px";e.style.right="auto";e.style.bottom="auto";
      e.style.transformOrigin="0 0";e.style.transform=s.s&&s.s!==1?"scale("+s.s+")":"none"}
    else{e.style.left=e.style.top=e.style.right=e.style.bottom=e.style.transform=e.style.transformOrigin=""}
    p.pinBtn.classList.toggle("on",!!s.pin);if(p.row)p.row.checked=!s.closed;
    if(p.pct)p.pct.textContent=Math.round((s.s||1)*100)+"%";
  }
  function absolutize(p){if(p.st.x==null&&!p.st.closed){const r=p.el.getBoundingClientRect();p.st.x=r.left;p.st.y=r.top}}
  function keepOnScreen(p){
    if(p.st.x==null||p.st.closed)return;apply(p);
    const r=p.el.getBoundingClientRect(),dx=clamp(r.left,KEEP-r.width,innerWidth-KEEP)-r.left,dy=clamp(r.top,0,innerHeight-KEEP/2)-r.top;
    if(dx||dy){p.st.x+=dx;p.st.y+=dy;apply(p)}}
  const raise=p=>{if(!p.st.pin){zTop=zTop>700?20:zTop+1;p.el.style.zIndex=String(zTop)}};
  const all=f=>list.forEach(f);

  (o.panels||[]).forEach(def=>{
    const e=def.el,p={id:def.id,title:def.title,el:e,st:fromLayout(layout[def.id])};
    e.classList.add("ad-panel");
    const pill=el("div","ad-pill",'<span class="ad-pgrip" data-tip="Drag to move this bar">\u22EE\u22EE <b>'+def.title+'</b></span>');
    const mk=(html,tip,cls)=>{const b=el("button",cls||"",html);b.setAttribute("data-tip",tip);pill.appendChild(b);return b};
    pill.appendChild(el("div","ad-psep"));
    const smaller=mk(svg(P.minus),"Make this bar smaller","ad-psz");
    const pct=mk("100%","Size of this bar - click to reset it to 100%","ad-ppct");
    const bigger=mk(svg(P.plus),"Make this bar bigger","ad-psz");
    pill.appendChild(el("div","ad-psep"));
    const pin=mk(svg(P.pin),"Keep this bar on top");
    const cls=mk(svg(P.close),"Close this bar (bring it back with the bars button)");
    e.appendChild(pill);p.pinBtn=pin;p.pct=pct;list.push(p);
    e.addEventListener("pointerenter",()=>e.classList.toggle("pill-below",e.getBoundingClientRect().top<34));
    e.addEventListener("pointerdown",()=>raise(p),true);
    pin.onclick=()=>{p.st.pin=!p.st.pin;if(!p.st.pin)raise(p);apply(p);save()};
    cls.onclick=()=>{p.st.closed=true;apply(p);save()};
    // ---- move: drag the handle. Stops on release / cancel / lost capture; a mouse that was released
    //      elsewhere stops it too (a stylus is not checked that way: many pens report no pressed button).
    const grip=pill.querySelector(".ad-pgrip");let d=null;
    const endMove=()=>{if(!d)return;d=null;e.classList.remove("dragging");keepOnScreen(p);save()};
    grip.addEventListener("pointerdown",ev=>{
      if(ev.button>0&&ev.pointerType==="mouse")return;
      absolutize(p);apply(p);d={ox:ev.clientX-p.st.x,oy:ev.clientY-p.st.y};
      try{grip.setPointerCapture(ev.pointerId)}catch(_){}e.classList.add("dragging");raise(p);ev.preventDefault()});
    grip.addEventListener("pointermove",ev=>{
      if(!d)return;
      if(ev.pointerType==="mouse"&&ev.buttons===0){endMove();return}
      p.st.x=ev.clientX-d.ox;p.st.y=ev.clientY-d.oy;apply(p)});
    ["pointerup","pointercancel"].forEach(n=>grip.addEventListener(n,endMove));
    grip.addEventListener("lostpointercapture",ev=>{if(ev.pointerType==="mouse")endMove()});
    addEventListener("blur",endMove);
    // ---- resize: the - / + buttons change the size in 10 % steps (hold to keep going, click the % to reset).
    //      Nothing is dragged, so a bar can never "follow" the pointer by accident.
    function setScale(ns){
      ns=clamp(Math.round(ns*100)/100,.5,2.5);const old=p.st.s||1;if(ns===old)return;
      absolutize(p);apply(p);
      const r=e.getBoundingClientRect(),cx=r.left+r.width/2,cy=r.top+r.height/2,bw=r.width/old,bh=r.height/old;
      p.st.s=ns;p.st.x=cx-bw*ns/2;p.st.y=cy-bh*ns/2;                      // the bar grows / shrinks around its centre
      apply(p);keepOnScreen(p)}
    function holdButton(b,dir){
      let t1=null,t2=null,t3=null,held=false;
      const step=()=>setScale((p.st.s||1)+dir*.1);
      const stop=()=>{clearTimeout(t1);clearTimeout(t3);clearInterval(t2);if(held){held=false;save()}};
      b.addEventListener("pointerdown",ev=>{
        if(ev.button>0&&ev.pointerType==="mouse")return;
        held=true;try{b.setPointerCapture(ev.pointerId)}catch(_){}step();
        t1=setTimeout(()=>{t2=setInterval(step,110)},450);t3=setTimeout(stop,6000);ev.preventDefault();ev.stopPropagation()});
      ["pointerup","pointercancel","pointerleave","lostpointercapture"].forEach(n=>b.addEventListener(n,stop));
      addEventListener("blur",stop);
      b.addEventListener("click",ev=>{if(ev.detail===0){step();save()}});   // keyboard activation
    }
    holdButton(smaller,-1);holdButton(bigger,1);
    pct.onclick=()=>{setScale(1);save()};
  });

  // the "bars" button: show / hide each bar, reset the layout
  const bb=el("button","ad-barsbtn ad-ui",svg(P.layout));bb.setAttribute("data-tip","Bars: show, hide or reset them");
  const menu=el("div","ad-barsmenu ad-ui");menu.style.display="none";
  list.forEach(p=>{const lab=el("label"),cb=el("input");cb.type="checkbox";lab.appendChild(cb);lab.appendChild(document.createTextNode(p.title));
    cb.onchange=()=>{p.st.closed=!cb.checked;apply(p);if(!p.st.closed){keepOnScreen(p);raise(p)}save()};p.row=cb;menu.appendChild(lab)});
  menu.appendChild(el("hr"));
  const rb=el("button","txt","Reset bar positions and sizes");menu.appendChild(rb);
  const reset=()=>{all(p=>{p.st=fromLayout(null);p.el.style.zIndex="";apply(p)});save()};
  rb.onclick=reset;
  bb.onclick=()=>{menu.style.display=menu.style.display==="none"?"block":"none"};
  root.appendChild(bb);root.appendChild(menu);
  root.addEventListener("pointerdown",e=>{if(menu.style.display!=="none"&&!menu.contains(e.target)&&!bb.contains(e.target))menu.style.display="none"},true);
  addEventListener("resize",()=>all(keepOnScreen));
  all(apply);requestAnimationFrame(()=>all(keepOnScreen));
  return{state:snapshot,reset:reset,load(l){all(p=>{p.st=fromLayout(l&&l[p.id]);apply(p)});requestAnimationFrame(()=>all(keepOnScreen))},list:list,menu:menu,button:bb};
}

/* ------------------------------------------------------------------ the drawing engine */
/* Pen cursor (Settings > Drawing): cross, dot (ink colour), circle, circle the size of the pen, normal arrow or hidden.
   Size = width of the cursor in px. Chromium ignores cursor images over 128 px. */
const CURSOR_STYLES=["cross","dot","circle","size","arrow","none"];
function cursorCss(style,n,col,penPx){
  if(style==="none")return"none";
  if(style==="arrow")return"default";
  let sz=clamp(Math.round(+n||24),8,96),body;
  if(style==="size"){
    const d=clamp(penPx,2,118);sz=Math.ceil(d+6);const c=sz/2;
    body="<circle cx='"+c+"' cy='"+c+"' r='"+(d/2)+"' fill='none' stroke='#fff' stroke-width='3'/><circle cx='"+c+"' cy='"+c+"' r='"+(d/2)+"' fill='none' stroke='#111' stroke-width='1.2'/>"+
         "<circle cx='"+c+"' cy='"+c+"' r='1' fill='#111'/>";
  }else if(style==="dot"){
    const c=sz/2;body="<circle cx='"+c+"' cy='"+c+"' r='"+(c-1.5)+"' fill='"+col+"' stroke='#fff' stroke-width='1.5'/>";
  }else if(style==="circle"){
    const c=sz/2;body="<circle cx='"+c+"' cy='"+c+"' r='"+(c-2)+"' fill='none' stroke='#fff' stroke-width='3'/><circle cx='"+c+"' cy='"+c+"' r='"+(c-2)+"' fill='none' stroke='#111' stroke-width='1.3'/>";
  }else{                                                        // cross (the classic one, scaled)
    body="<g transform='scale("+(sz/24)+")' fill='none' stroke-linecap='round'><path d='M12 3v6M12 15v6M3 12h6M15 12h6' stroke='#fff' stroke-width='3.4'/>"+
         "<path d='M12 3v6M12 15v6M3 12h6M15 12h6' stroke='#111' stroke-width='1.4'/></g>";
  }
  const h=Math.round(sz/2);
  return'url("data:image/svg+xml;utf8,'+encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' width='"+sz+"' height='"+sz+"'>"+body+"</svg>")+'") '+h+' '+h+', crosshair'}
const CROSS=cursorCss("cross",24);
const RESIZE_CURSOR={nw:"nwse-resize",se:"nwse-resize",ne:"nesw-resize",sw:"nesw-resize",n:"ns-resize",s:"ns-resize",e:"ew-resize",w:"ew-resize",rot:"grab"};

function engine(o){
  const base=o.base,top=o.top,view=o.view,docMode=!!o.docMode,S=o.S,hooks=o.hooks||{},ring=o.ring;
  const bctx=base.getContext("2d"),tctx=top.getContext("2d");
  const ZMIN=.25,ZMAX=100,ER=10;
  let els=[],undo=[],redo=[],drag=null,sel=new Set(),selBox=null,nextId=1;
  let tool="pen",color="auto",width=3,dpr=1,sawPen=false,space=false,showSel=true;
  let edit=null,uiDown=false,gesture=null;const touches=new Map();     // text being typed; fingers on the screen
  const textHost=o.textHost||document.body;
  const fsOf=w=>8+4*w;                                                 // thickness slider -> font size (3 -> 20 px)
  const newId=()=>nextId++;
  const isDark=()=>o.isDark();
  const accent=()=>o.accent()||"#6965db";
  const inkOf=d=>d?(o.inkDark||"#e6e6e6"):(o.inkLight||"#1e1e1e");
  const sync=()=>{if(docMode){view.x=-scrollX;view.y=-scrollY;view.z=1}};

  /* ---- drawing ---- */
  function applyView(c){c.setTransform(dpr*view.z,0,0,dpr*view.z,dpr*view.x,dpr*view.y)}
  function drawEl(ctx,e,dark){
    const col=e.c==="auto"?(e.hl?"#ffd43b":inkOf(dark)):e.c;
    if(e.t==="img"){
      const im=imgOf(e.src);ctx.save();ctx.globalAlpha=1;ctx.translate(e.p[0][0],e.p[0][1]);if(e.a)ctx.rotate(e.a);
      if(im.complete&&im.naturalWidth){
        if(e.sw>0&&e.sh>0)ctx.drawImage(im,e.sx||0,e.sy||0,e.sw,e.sh,0,0,e.iw,e.ih);else ctx.drawImage(im,0,0,e.iw,e.ih)}
      else{ctx.fillStyle="rgba(127,127,127,.15)";ctx.fillRect(0,0,e.iw,e.ih)}
      ctx.restore();return}
    if(e.t==="text"){
      ctx.save();ctx.globalAlpha=1;ctx.fillStyle=col;ctx.translate(e.p[0][0],e.p[0][1]);if(e.a)ctx.rotate(e.a);
      ctx.font=e.fs+"px "+FONT;ctx.textBaseline="middle";const ls=String(e.s).split("\n");
      for(let i=0;i<ls.length;i++)ctx.fillText(ls[i],0,(i+.5)*e.fs*LH);
      ctx.restore();return}
    ctx.strokeStyle=ctx.fillStyle=col;ctx.lineWidth=e.w;ctx.lineCap=ctx.lineJoin="round";ctx.globalAlpha=e.hl?.38:1;ctx.beginPath();
    const p=e.p;
    if(e.t==="pen"){
      if(p.length===1){ctx.arc(p[0][0],p[0][1],e.w/2,0,7);ctx.fill();ctx.globalAlpha=1;return}
      const ps=e.ps===undefined?.6:e.ps;
      if(e.pen&&ps>0){                                  // pressure: width follows the stylus along the stroke
        let prev=p[0];
        for(let i=1;i<p.length;i++){
          const nx=i<p.length-1?[(p[i][0]+p[i+1][0])/2,(p[i][1]+p[i+1][1])/2]:p[i];
          ctx.beginPath();ctx.moveTo(prev[0],prev[1]);ctx.quadraticCurveTo(p[i][0],p[i][1],nx[0],nx[1]);
          const pr=p[i][2]===undefined?.5:p[i][2];
          ctx.lineWidth=Math.max(.15*e.w,e.w*(1+ps*1.6*(pr-.5)));ctx.stroke();prev=nx}
        return}
      ctx.moveTo(p[0][0],p[0][1]);
      for(let i=1;i<p.length-1;i++)ctx.quadraticCurveTo(p[i][0],p[i][1],(p[i][0]+p[i+1][0])/2,(p[i][1]+p[i+1][1])/2);
      ctx.lineTo(p[p.length-1][0],p[p.length-1][1]);
    }else if(e.t==="poly"){
      ctx.moveTo(p[0][0],p[0][1]);for(let i=1;i<p.length;i++)ctx.lineTo(p[i][0],p[i][1]);if(e.closed)ctx.closePath();
    }else{
      const x1=p[0][0],y1=p[0][1],x2=p[1][0],y2=p[1][1];
      if(e.t==="rect")ctx.rect(x1,y1,x2-x1,y2-y1);
      else if(e.t==="ellipse")ctx.ellipse((x1+x2)/2,(y1+y2)/2,Math.abs(x2-x1)/2,Math.abs(y2-y1)/2,0,0,7);
      else{ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);
        if(e.t==="arrow"){const a=Math.atan2(y2-y1,x2-x1),h=10+e.w*2;for(const s of[-.5,.5]){ctx.moveTo(x2,y2);ctx.lineTo(x2-h*Math.cos(a+s),y2-h*Math.sin(a+s))}}}
    }
    if(e.f&&e.t!=="pen"&&e.t!=="line"&&e.t!=="arrow"){ctx.globalAlpha=1;ctx.fill()}   // filled shape (Grimoire's filled rectangle)
    ctx.stroke();ctx.globalAlpha=1;
  }
  function redraw(skip){
    sync();bctx.setTransform(1,0,0,1,0,0);bctx.clearRect(0,0,base.width,base.height);applyView(bctx);
    if(!docMode)drawGrid(bctx,[-view.x/view.z,-view.y/view.z,(innerWidth-view.x)/view.z,(innerHeight-view.y)/view.z],view.z,false);
    for(const e of els)if(!(skip&&skip.has(e.id))&&!(edit&&edit.el.id===e.id))drawEl(bctx,e,isDark());
    if(hooks.zoom)hooks.zoom(view.z);renderTop();layoutEdit();
  }
  /* ---- grid paper (S.grid: none | graph | hlines | vlines | dots), fixed to the page so it pans and zooms with the ink.
     r = the world rectangle to cover, k = screen pixels per world unit (keeps lines 1 px thin at any zoom) ---- */
  const GRID=24;
  function drawGrid(ctx,r,k,forExport){
    const g=S.grid;if(!g||g==="none")return;
    let step=GRID;while(step*k<7)step*=2;                // zoomed far out: fewer lines instead of a grey wash
    const dark=forExport?!!S.exportDark:isDark(),minor=dark?"rgba(255,255,255,.12)":"rgba(0,40,120,.13)",major=dark?"rgba(255,255,255,.22)":"rgba(0,40,120,.25)";
    const x0=Math.floor(r[0]/step)*step,y0=Math.floor(r[1]/step)*step;
    ctx.save();ctx.globalAlpha=1;
    if(g==="dots"){ctx.fillStyle=major;const d=1.6/k;for(let x=x0;x<=r[2];x+=step)for(let y=y0;y<=r[3];y+=step){ctx.fillRect(x-d/2,y-d/2,d,d)}ctx.restore();return}
    const line=(x1,y1,x2,y2,c,w)=>{ctx.strokeStyle=c;ctx.lineWidth=w/k;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke()};
    const big=v=>g==="graph"&&Math.round(v/step)%5===0;   // graph paper: a stronger line every 5 squares
    if(g==="graph"||g==="vlines")for(let x=x0;x<=r[2];x+=step)line(x,r[1],x,r[3],big(x)?major:minor,big(x)?1.2:1);
    if(g==="graph"||g==="hlines")for(let y=y0;y<=r[3];y+=step)line(r[0],y,r[2],y,big(y)?major:minor,big(y)?1.2:1);
    ctx.restore()}
  function resize(){dpr=devicePixelRatio||1;for(const c of[base,top]){c.width=innerWidth*dpr;c.height=innerHeight*dpr}redraw()}

  /* ---- history ---- */
  const commit=n=>{undo.push(els);redo=[];els=n};
  const pruneSel=()=>{const ids=new Set(els.map(e=>e.id));sel=new Set([...sel].filter(i=>ids.has(i)))};
  function doUndo(){finish();if(undo.length){redo.push(els);els=undo.pop();pruneSel();redraw();updateSel()}}
  function doRedo(){finish();if(redo.length){undo.push(els);els=redo.pop();pruneSel();redraw();updateSel()}}
  // locked pictures stay; clearing again when only locked ones are left removes them too
  function doClear(){commitText();if(els.length){const keep=els.filter(e=>e.lk);commit(keep.length<els.length?keep:[]);sel=new Set();redraw();updateSel()}}
  function delSel(){commitText();if(sel.size){commit(els.filter(e=>!sel.has(e.id)));sel=new Set();redraw();updateSel()}}

  /* ---- geometry ---- */
  function bounds(list){let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(const e of list){
      if(isBox(e)){const m=e.t==="img"?0:2;   // a picture's box is exact: no strip of background around a saved picture
        for(const q of textCorners(e)){x0=Math.min(x0,q[0]-m);y0=Math.min(y0,q[1]-m);x1=Math.max(x1,q[0]+m);y1=Math.max(y1,q[1]+m)}continue}
      const m=e.w+(e.t==="arrow"?10+2*e.w:0);
      for(const q of e.p){x0=Math.min(x0,q[0]-m);y0=Math.min(y0,q[1]-m);x1=Math.max(x1,q[0]+m);y1=Math.max(y1,q[1]+m)}}
    return[x0,y0,x1,y1]}
  function segD(px,py,ax,ay,bx,by){const dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy;let t=l?((px-ax)*dx+(py-ay)*dy)/l:0;t=Math.max(0,Math.min(1,t));return Math.hypot(px-ax-t*dx,py-ay-t*dy)}
  function hit(e,x,y,px){
    if(isBox(e)){                                       // anywhere inside the (rotated) text box / picture
      const r=(px||8)/view.z,a=-(e.a||0),dx=x-e.p[0][0],dy=y-e.p[0][1],lx=dx*Math.cos(a)-dy*Math.sin(a),ly=dx*Math.sin(a)+dy*Math.cos(a),z=boxSize(e);
      return lx>=-r&&lx<=z[0]+r&&ly>=-r&&ly<=z[1]+r}
    const r=Math.max((px||8)/view.z+e.w/2,e.hl?e.w/2:0),p=e.p;
    if(e.t==="pen"||e.t==="poly"){
      if(p.length===1)return Math.hypot(x-p[0][0],y-p[0][1])<r;
      for(let i=1;i<p.length;i++)if(segD(x,y,p[i-1][0],p[i-1][1],p[i][0],p[i][1])<r)return true;
      return !!e.closed&&segD(x,y,p[p.length-1][0],p[p.length-1][1],p[0][0],p[0][1])<r}
    const x1=p[0][0],y1=p[0][1],x2=p[1][0],y2=p[1][1];
    if(e.t==="line"||e.t==="arrow")return segD(x,y,x1,y1,x2,y2)<r;
    if(e.t==="rect")return segD(x,y,x1,y1,x2,y1)<r||segD(x,y,x2,y1,x2,y2)<r||segD(x,y,x2,y2,x1,y2)<r||segD(x,y,x1,y2,x1,y1)<r;
    const rx=Math.abs(x2-x1)/2||1,ry=Math.abs(y2-y1)/2||1;
    return Math.abs(Math.hypot((x-(x1+x2)/2)/rx,(y-(y1+y2)/2)/ry)-1)*Math.min(rx,ry)<r;
  }
  function inPoly(p,x,y){let c=false;for(let i=0,j=p.length-1;i<p.length;j=i++){
    if((p[i][1]>y)!==(p[j][1]>y)&&x<(p[j][0]-p[i][0])*(y-p[i][1])/(p[j][1]-p[i][1])+p[i][0])c=!c}return c}
  function hitSelect(e,x,y){                         // outline (generous) or the inside of a shape
    if(e.lk)return false;                              // locked: cannot be picked, moved or changed
    if(hit(e,x,y,14))return true;
    if(e.t==="rect"){const x1=e.p[0][0],y1=e.p[0][1],x2=e.p[1][0],y2=e.p[1][1];return x>=Math.min(x1,x2)&&x<=Math.max(x1,x2)&&y>=Math.min(y1,y2)&&y<=Math.max(y1,y2)}
    if(e.t==="ellipse"){const x1=e.p[0][0],y1=e.p[0][1],x2=e.p[1][0],y2=e.p[1][1];return Math.hypot((x-(x1+x2)/2)/(Math.abs(x2-x1)/2||1),(y-(y1+y2)/2)/(Math.abs(y2-y1)/2||1))<=1}
    if(e.t==="poly"&&e.closed)return inPoly(e.p,x,y);
    return false}
  function samplePts(e){const p=e.p;if(e.t==="pen"||e.t==="poly")return p;if(isBox(e))return textCorners(e);
    const x1=p[0][0],y1=p[0][1],x2=p[1][0],y2=p[1][1],cx=(x1+x2)/2,cy=(y1+y2)/2;
    if(e.t==="rect")return[[x1,y1],[x2,y1],[x2,y2],[x1,y2],[cx,y1],[x2,cy],[cx,y2],[x1,cy]];
    if(e.t==="ellipse"){const a=[];for(let i=0;i<12;i++){const t=i*Math.PI/6;a.push([cx+Math.cos(t)*(x2-x1)/2,cy+Math.sin(t)*(y2-y1)/2])}return a}
    return[[x1,y1],[cx,cy],[x2,y2]]}
  function erase(x,y){const k=els.filter(e=>e.t==="img"||e.lk||!(hit(e,x,y,ER)||(e.f&&hitSelect(e,x,y))));if(k.length!==els.length){els=k;redraw()}}

  /* ---- transforms (move / resize / rotate). Everything is baked into the points. ---- */
  function toPoly(e){
    const x1=e.p[0][0],y1=e.p[0][1],x2=e.p[1][0],y2=e.p[1][1];let pts;
    if(e.t==="rect")pts=[[x1,y1],[x2,y1],[x2,y2],[x1,y2]];
    else{pts=[];const cx=(x1+x2)/2,cy=(y1+y2)/2,rx=(x2-x1)/2,ry=(y2-y1)/2;for(let i=0;i<180;i++){const t=i*Math.PI/90;pts.push([cx+Math.cos(t)*rx,cy+Math.sin(t)*ry])}}
    return Object.assign({},e,{t:"poly",closed:true,p:pts})}
  const shift=(e,dx,dy)=>Object.assign({},e,{p:e.p.map(q=>[q[0]+dx,q[1]+dy].concat(q.slice(2)))});
  function xf(e,T){
    if(isBox(e)){                                       // move the corner, scale the font / picture, add the angle
      const q=e.p[0];
      if(T.k==="s"){const np=[[T.ax+(q[0]-T.ax)*T.sx,T.ay+(q[1]-T.ay)*T.sy]];
        if(e.t==="text")return Object.assign({},e,{p:np,fs:Math.max(2,e.fs*Math.sqrt(T.sx*T.sy))});
        const u=Math.sqrt(T.sx*T.sy),rot=Math.abs(Math.sin(e.a||0))>.01;  // a turned picture keeps its proportions
        return Object.assign({},e,{p:np,iw:Math.max(4,e.iw*(rot?u:T.sx)),ih:Math.max(4,e.ih*(rot?u:T.sy))})}
      const c=Math.cos(T.th),s=Math.sin(T.th),dx=q[0]-T.cx,dy=q[1]-T.cy;
      return Object.assign({},e,{p:[[T.cx+dx*c-dy*s,T.cy+dx*s+dy*c]],a:(e.a||0)+T.th})}
    if(T.k==="s")return Object.assign({},e,{p:e.p.map(q=>[T.ax+(q[0]-T.ax)*T.sx,T.ay+(q[1]-T.ay)*T.sy].concat(q.slice(2)))});
    const ee=(e.t==="rect"||e.t==="ellipse")?toPoly(e):e,c=Math.cos(T.th),s=Math.sin(T.th);
    return Object.assign({},ee,{p:ee.p.map(q=>{const dx=q[0]-T.cx,dy=q[1]-T.cy;return[T.cx+dx*c-dy*s,T.cy+dx*s+dy*c].concat(q.slice(2))})})}
  const selected=()=>els.filter(e=>sel.has(e.id));
  function cropped(e,d){                               // the picture cut down to the dragged box (in the picture's own turned frame)
    const a=-(e.a||0),c=Math.cos(a),s=Math.sin(a),loc=q=>{const dx=q[0]-e.p[0][0],dy=q[1]-e.p[0][1];return[dx*c-dy*s,dx*s+dy*c]};
    const L=[[d.x0,d.y0],[d.x1,d.y0],[d.x1,d.y1],[d.x0,d.y1]].map(loc);
    const lx0=clamp(Math.min.apply(null,L.map(q=>q[0])),0,e.iw),lx1=clamp(Math.max.apply(null,L.map(q=>q[0])),0,e.iw);
    const ly0=clamp(Math.min.apply(null,L.map(q=>q[1])),0,e.ih),ly1=clamp(Math.max.apply(null,L.map(q=>q[1])),0,e.ih);
    if((lx1-lx0)*view.z<4||(ly1-ly0)*view.z<4)return null;
    const im=imgOf(e.src),sw0=e.sw>0?e.sw:im.naturalWidth||e.iw,sh0=e.sh>0?e.sh:im.naturalHeight||e.ih,kx=sw0/e.iw,ky=sh0/e.ih;
    const ca=Math.cos(e.a||0),sa=Math.sin(e.a||0);
    return Object.assign({},e,{id:newId(),p:[[e.p[0][0]+lx0*ca-ly0*sa,e.p[0][1]+lx0*sa+ly0*ca]],iw:lx1-lx0,ih:ly1-ly0,
      sx:(e.sx||0)+lx0*kx,sy:(e.sy||0)+ly0*ky,sw:(lx1-lx0)*kx,sh:(ly1-ly0)*ky})}
  function handles(){
    if(!selBox)return[];const x0=selBox[0],y0=selBox[1],x1=selBox[2],y1=selBox[3],cx=(x0+x1)/2,cy=(y0+y1)/2;
    return[["nw",x0,y0],["n",cx,y0],["ne",x1,y0],["e",x1,cy],["se",x1,y1],["s",cx,y1],["sw",x0,y1],["w",x0,cy],["rot",cx,y0-28/view.z]]}
  const handleAt=(x,y)=>handles().find(h=>Math.hypot(x-h[1],y-h[2])<=11/view.z);
  function anchorOf(name){const x0=selBox[0],y0=selBox[1],x1=selBox[2],y1=selBox[3],cx=(x0+x1)/2,cy=(y0+y1)/2;
    return{nw:[x1,y1],n:[cx,y1],ne:[x0,y1],e:[x0,cy],se:[x0,y0],s:[cx,y0],sw:[x1,y0],w:[x1,cy]}[name]}

  /* ---- overlay canvas: live stroke, selection box + handles, marquee ---- */
  function renderTop(){
    sync();tctx.setTransform(1,0,0,1,0,0);tctx.clearRect(0,0,top.width,top.height);applyView(tctx);
    const d=drag,z=view.z;let box=selBox,ox=0,oy=0,list=null;
    if(d&&d.k==="draw")drawEl(tctx,d.el,isDark());
    if(d&&d.k==="move"){ox=d.dx;oy=d.dy;tctx.save();tctx.translate(ox,oy);for(const e of selected())drawEl(tctx,e,isDark());tctx.restore()}
    if(d&&d.k==="xform"&&d.T){list=selected().map(e=>xf(e,d.T));for(const e of list)drawEl(tctx,e,isDark());box=bounds(list)}
    if(box&&showSel&&tool==="select"){
      const x0=box[0]+ox,y0=box[1]+oy,w=box[2]-box[0],h=box[3]-box[1];
      tctx.save();tctx.strokeStyle=accent();tctx.lineWidth=1.5/z;tctx.setLineDash([6/z,4/z]);tctx.strokeRect(x0,y0,w,h);tctx.setLineDash([]);
      if(!(d&&d.k==="xform")){
        const hs=8/z;tctx.fillStyle="#fff";tctx.lineWidth=1.5/z;
        for(const h2 of handles()){
          if(h2[0]==="rot"){tctx.beginPath();tctx.moveTo((box[0]+box[2])/2+ox,y0);tctx.lineTo(h2[1]+ox,h2[2]+oy);tctx.stroke();tctx.beginPath();tctx.arc(h2[1]+ox,h2[2]+oy,5.5/z,0,7);tctx.fill();tctx.stroke()}
          else{tctx.fillRect(h2[1]+ox-hs/2,h2[2]+oy-hs/2,hs,hs);tctx.strokeRect(h2[1]+ox-hs/2,h2[2]+oy-hs/2,hs,hs)}}}
      tctx.restore()}
    if(d&&d.k==="crop"){tctx.save();tctx.fillStyle="rgba(0,0,0,.35)";const cx0=Math.min(d.x0,d.x1),cy0=Math.min(d.y0,d.y1),cw=Math.abs(d.x1-d.x0),ch=Math.abs(d.y1-d.y0);
      const im=els.find(q=>q.id===d.id);if(im){const b=bounds([im]);tctx.beginPath();tctx.rect(b[0],b[1],b[2]-b[0],b[3]-b[1]);tctx.rect(cx0+cw,cy0,-cw,ch);tctx.fill()}
      tctx.strokeStyle=accent();tctx.lineWidth=1.5/z;tctx.setLineDash([5/z,3/z]);tctx.strokeRect(cx0,cy0,cw,ch);tctx.restore()}
    if(d&&d.k==="marquee"){tctx.save();tctx.strokeStyle=accent();tctx.fillStyle=accent();tctx.lineWidth=1/z;tctx.setLineDash([5/z,3/z]);
      tctx.globalAlpha=.12;tctx.fillRect(d.x0,d.y0,d.x1-d.x0,d.y1-d.y0);tctx.globalAlpha=1;tctx.strokeRect(d.x0,d.y0,d.x1-d.x0,d.y1-d.y0);tctx.restore()}
  }
  function updateSel(){
    selBox=sel.size?bounds(selected()):null;
    if(hooks.sel)hooks.sel(sel.size);renderTop();
  }

  /* ---- cursors: one consistent set everywhere ---- */
  const setCursor=c=>{top.style.cursor=c};
  function updateCursor(x,y){
    if(tool==="eraser")return setCursor("none");
    if(tool==="hand")return setCursor(drag&&drag.k==="pan"?"grabbing":"grab");
    if(tool==="text")return setCursor("text");
    if(tool==="crop")return setCursor("crosshair");
    if(tool==="select"){
      if(drag&&drag.k==="move")return setCursor("move");
      if(drag&&drag.k==="xform")return setCursor(drag.m==="rot"?"grabbing":RESIZE_CURSOR[drag.name]);
      if(x===undefined)return setCursor("default");
      const h=sel.size?handleAt(x,y):null;
      if(h)return setCursor(RESIZE_CURSOR[h[0]]);
      const over=(selBox&&x>=selBox[0]&&x<=selBox[2]&&y>=selBox[1]&&y<=selBox[3])||els.some(e=>hitSelect(e,x,y));
      return setCursor(over?"move":"default")}
    setCursor(penCursor());
  }
  let curKey="",curCss=CROSS;
  function penCursor(){
    const st=CURSOR_STYLES.indexOf(S.cursor)>=0?S.cursor:"cross",col=color==="auto"?(tool==="hl"?"#ffd43b":inkOf(isDark())):color;
    const px=tool==="hl"?Math.min(80,width*5):width,k=st+"|"+S.cursorSize+"|"+col+"|"+px;
    if(k!==curKey){curKey=k;curCss=cursorCss(st,S.cursorSize,col,px)}
    return curCss}
  function moveRing(e){
    if(!ring)return;
    if(tool!=="eraser"||(e&&e.pointerType==="touch")){ring.style.display="none";return}
    ring.style.display="block";ring.style.width=ring.style.height=(2*ER)+"px";
    ring.style.transform="translate("+(e.clientX-ER)+"px,"+(e.clientY-ER)+"px)";
  }

  /* ---- pointer input (mouse, touch, stylus) ---- */
  const world=e=>{sync();return[(e.clientX-view.x)/view.z,(e.clientY-view.y)/view.z]};
  const pressureOf=e=>e.pressure>0?e.pressure:.5;
  const busy=b=>{if(hooks.busy)hooks.busy(b)};

  /* ---- fingers: pan with one finger, pinch with two (blackboard: zoom; annotation mode: scroll the card).
     S.finger: "auto" = fingers pan once a stylus has been used (they draw before that), "pan" = always,
     "draw" = one finger draws, two fingers pan / zoom. While the stylus touches the screen every finger
     is ignored (palm rejection), and a gesture that was running freezes until those fingers lift. */
  /* ---- stylus and mouse buttons (Hotkeys window): S.penButtons = {barrel|barrel2|eraser|back|forward: action}.
     "tool:<drawing tool>" = this stroke uses that tool; any other action runs once (o.hooks.action). */
  const HOLD=["pen","hl","line","arrow","rect","box","ellipse","eraser","hand"];
  function buttonInput(e){
    if(e.pointerType==="pen"){if(e.button===5||(e.buttons&32))return"eraser";if(e.button===2)return"barrel";if(e.button===1)return"barrel2";return null}
    if(e.pointerType==="mouse"){if(e.button===3)return"back";if(e.button===4)return"forward"}
    return null}
  const fingerPans=()=>S.finger==="pan"||(S.finger!=="draw"&&sawPen);
  const isTouch=e=>e.pointerType==="touch";
  function startGesture(){
    const pts=[...touches.values()];
    if(!pts.length){gesture=null;return}
    if(gesture&&gesture.k==="frozen")return;
    if(pts.length===1)gesture={k:"pan",m:pts[0],d:0};
    else{const a=pts[0],b=pts[1];gesture={k:"pinch",m:[(a[0]+b[0])/2,(a[1]+b[1])/2],d:Math.hypot(a[0]-b[0],a[1]-b[1])||1}}
  }
  function moveGesture(){
    const g=gesture;if(!g||g.k==="frozen")return;
    const pts=[...touches.values()];let m,d=0;
    if(g.k==="pan")m=pts[0];
    else{if(pts.length<2)return;const a=pts[0],b=pts[1];m=[(a[0]+b[0])/2,(a[1]+b[1])/2];d=Math.hypot(a[0]-b[0],a[1]-b[1])||1}
    const dx=m[0]-g.m[0],dy=m[1]-g.m[1];
    if(docMode){if(dx||dy)scrollBy(-dx,-dy)}
    else{
      if(g.k==="pinch"){const nz=clamp(view.z*d/g.d,ZMIN,ZMAX),f=nz/view.z;view.x=g.m[0]-(g.m[0]-view.x)*f;view.y=g.m[1]-(g.m[1]-view.y)*f;view.z=nz}
      view.x+=dx;view.y+=dy;redraw()}
    g.m=m;g.d=d||g.d;
  }
  function cancelDrag(){                                 // a second finger came: the first one was not drawing after all
    const d=drag;if(!d)return;drag=null;busy(false);
    if(d.k==="erase")els=d.snap;
    redraw();updateSel();updateCursor();
  }
  function touchDown(e){                                 // true = handled here (no drawing)
    if(drag&&!drag.touch)return true;                    // stylus / mouse is drawing: palm or stray finger
    touches.set(e.pointerId,[e.clientX,e.clientY]);
    try{top.setPointerCapture(e.pointerId)}catch(_){}
    if(touches.size===1){
      if(gesture&&gesture.k==="frozen")return true;
      if(!fingerPans())return false;
      commitText();startGesture();return true}
    if(touches.size===2&&!(gesture&&gesture.k==="frozen")){if(drag&&drag.touch)cancelDrag();commitText();startGesture()}
    return true;
  }
  function touchUp(e){                                   // true = handled here
    if(!touches.has(e.pointerId))return!drag||drag.pid!==e.pointerId;
    touches.delete(e.pointerId);
    if(drag&&drag.pid===e.pointerId)return false;
    if(!touches.size)gesture=null;else startGesture();   // one finger left after a pinch: keep panning with it
    return true;
  }

  top.addEventListener("pointerdown",e=>{
    if(isTouch(e)){if(touchDown(e))return}
    else if(e.pointerType==="pen"){sawPen=true;if(touches.size)gesture={k:"frozen"}}
    if(edit){commitText();e.preventDefault();return}    // a click outside the text box finishes typing
    if(drag)finish();                                    // a release was missed earlier: close that stroke first
    let tl=tool,wait=false;
    const inp=buttonInput(e),act=inp&&S.penButtons?S.penButtons[inp]:null;
    if(act&&act!=="none"){
      const t=act.slice(0,5)==="tool:"?act.slice(5):"";
      if(HOLD.indexOf(t)>=0&&!(t==="hand"&&docMode)){tl=t;wait=e.pointerType==="pen"&&!(e.pressure>0)}   // side button pressed while hovering: start on contact
      else{e.preventDefault();if(hooks.action)hooks.action(act);return}
    }
    if(e.button>0&&e.pointerType==="mouse"&&e.button!==1&&tl===tool)return;
    const xy=world(e),x=xy[0],y=xy[1],tag=d=>{if(d){d.pid=e.pointerId;d.touch=isTouch(e);if(wait)d.wait=true}};
    if(tl==="text"&&e.button===0&&!space){             // no pointer capture here: releasing it would take the focus away
      e.preventDefault();                                // keep the focus in the new text box
      const t=els.slice().reverse().find(q=>q.t==="text"&&!q.lk&&hit(q,x,y,4));
      if(t)startEdit(t,false);
      else{const fs=fsOf(width)/view.z;startEdit({id:newId(),t:"text",c:color,fs:fs,s:"",p:[[x,y-fs*LH/2]]},true)}
      return}
    try{top.setPointerCapture(e.pointerId)}catch(_){}
    if(!docMode&&((e.button===1&&tl===tool)||tl==="hand"||space)){busy(true);drag={k:"pan",sx:e.clientX-view.x,sy:e.clientY-view.y};tag(drag);updateCursor();return}
    if(tl!=="select")busy(true);                         // selecting is not writing: the tools stay usable
    if(tl==="eraser"){drag={k:"erase",snap:els};tag(drag);if(!wait)erase(x,y);return}
    if(tl==="select"){startSelect(e,x,y);tag(drag);return}
    if(tl==="crop"){                                     // drag a box over a picture: keep only that part of it
      const cand=els.filter(q=>q.t==="img"&&!q.lk),pref=cand.filter(q=>sel.has(q.id)&&hit(q,x,y,0));
      const target=pref.length?pref[0]:cand.slice().reverse().find(q=>hit(q,x,y,0));
      drag={k:"crop",id:target?target.id:null,x0:x,y0:y,x1:x,y1:y};tag(drag);return}
    const w=(tl==="hl"?Math.min(80,width*5):width)/view.z;   // on-screen thickness stays what you picked, at any zoom
    const usePressure=e.pointerType==="pen"&&S.pressure>0&&tl==="pen";
    const id=newId();
    drag={k:"draw",el:(tl==="pen"||tl==="hl")
      ?{id:id,t:"pen",hl:tl==="hl",c:color,w:w,pen:usePressure,ps:usePressure?S.pressure:0,p:[[x,y,pressureOf(e)]]}
      :tl==="box"?{id:id,t:"rect",f:true,c:color,w:width/view.z,p:[[x,y],[x,y]]}      // filled rectangle: covers part of a picture
      :{id:id,t:tl,c:color,w:width/view.z,p:[[x,y],[x,y]]}};
    tag(drag);
  });
  function startSelect(e,x,y){
    const h=sel.size?handleAt(x,y):null;
    if(h){
      if(h[0]==="rot"){const cx=(selBox[0]+selBox[2])/2,cy=(selBox[1]+selBox[3])/2;drag={k:"xform",m:"rot",cx:cx,cy:cy,a0:Math.atan2(h[2]-cy,h[1]-cx),T:null}}
      else{const an=anchorOf(h[0]);drag={k:"xform",m:"scale",name:h[0],ax:an[0],ay:an[1],hx:h[1],hy:h[2],T:null}}
      redraw(sel);updateCursor();return}
    const found=els.slice().reverse().find(el=>hitSelect(el,x,y));
    const inBox=selBox&&sel.size&&x>=selBox[0]&&x<=selBox[2]&&y>=selBox[1]&&y<=selBox[3];
    if(found){
      if(e.shiftKey&&sel.has(found.id)){sel.delete(found.id);updateSel();return}
      if(e.shiftKey)sel.add(found.id);else if(!sel.has(found.id))sel=new Set([found.id]);
    }else if(!inBox){
      drag={k:"marquee",x0:x,y0:y,x1:x,y1:y,add:e.shiftKey,base:e.shiftKey?new Set(sel):new Set()};
      if(!e.shiftKey)sel=new Set();updateSel();return}
    updateSel();drag={k:"move",x0:x,y0:y,dx:0,dy:0};redraw(sel);updateCursor();
  }
  top.addEventListener("pointermove",e=>{
    if(isTouch(e)){
      if(touches.has(e.pointerId))touches.set(e.pointerId,[e.clientX,e.clientY]);
      if(gesture){moveGesture();return}
      if(!drag||drag.pid!==e.pointerId)return;           // a finger that is ignored (palm) never touches the stroke
    }
    moveRing(e);
    if(!drag){const xy=world(e);updateCursor(xy[0],xy[1]);return}
    if(drag.touch&&!isTouch(e))return;                   // finger is drawing: the pen hovering must not add to it
    if(e.pointerType==="mouse"&&e.buttons===0){finish();return}   // mouse only: stylus drivers often report buttons=0 while touching
    const d=drag;
    if(d.wait){                                          // side button held while hovering: wait for the pen to touch
      if(!(e.pressure>0))return;
      d.wait=false;const w0=world(e);
      if(d.k==="pan"){d.sx=e.clientX-view.x;d.sy=e.clientY-view.y}
      else if(d.k==="draw")d.el.p=d.el.t==="pen"?[[w0[0],w0[1],pressureOf(e)]]:[[w0[0],w0[1]],[w0[0],w0[1]]];
    }
    if(d.k==="pan"){view.x=e.clientX-d.sx;view.y=e.clientY-d.sy;redraw();return}
    const xy=world(e),x=xy[0],y=xy[1];
    if(d.k==="erase"){erase(x,y);return}
    if(d.k==="draw"){
      const evs=e.getCoalescedEvents?e.getCoalescedEvents():[e];
      for(const q of evs){const w=world(q);
        if(d.el.t==="pen"){const last=d.el.p[d.el.p.length-1],pr=pressureOf(q),sm=last[2]===undefined?pr:last[2]*.55+pr*.45;d.el.p.push([w[0],w[1],sm])}
        else d.el.p[1]=[w[0],w[1]]}
    }else if(d.k==="move"){d.dx=x-d.x0;d.dy=y-d.y0}
    else if(d.k==="marquee"||d.k==="crop"){d.x1=x;d.y1=y}
    else if(d.k==="xform"){
      if(d.m==="rot"){let th=Math.atan2(y-d.cy,x-d.cx)-d.a0;if(e.shiftKey)th=Math.round(th/(Math.PI/12))*(Math.PI/12);d.T={k:"r",cx:d.cx,cy:d.cy,th:th}}
      else{
        const dx=d.hx-d.ax,dy=d.hy-d.ay,rx=dx?(x-d.ax)/dx:1,ry=dy?(y-d.ay)/dy:1;let sx=1,sy=1;
        if(d.name.length===2){if(e.shiftKey){sx=rx;sy=ry}else sx=sy=Math.max(rx,ry)}
        else if(d.name==="n"||d.name==="s")sy=ry;else sx=rx;
        d.T={k:"s",ax:d.ax,ay:d.ay,sx:Math.max(.03,sx),sy:Math.max(.03,sy)}}
    }
    renderTop();
  });
  function finish(){
    commitText();
    if(!drag)return;
    const d=drag;drag=null;busy(false);
    if(d.k==="erase"){if(els!==d.snap){undo.push(d.snap);redo=[]}}
    else if(d.k==="draw"&&!d.wait){
      const el=d.el;
      if(el.t==="pen"||Math.hypot(el.p[1][0]-el.p[0][0],el.p[1][1]-el.p[0][1])*view.z>=3){commit(els.concat([el]));applyView(bctx);drawEl(bctx,el,isDark())}
    }else if(d.k==="move"){
      if(Math.hypot(d.dx,d.dy)*view.z>=1)commit(els.map(e=>sel.has(e.id)?shift(e,d.dx,d.dy):e));
      redraw();
    }else if(d.k==="xform"){
      if(d.T)commit(els.map(e=>sel.has(e.id)?xf(e,d.T):e));
      redraw();
    }else if(d.k==="crop"){
      const im=els.find(q=>q.id===d.id),c=im&&cropped(im,d);
      if(c){commit(els.map(q=>q.id===im.id?c:q));sel=new Set();redraw()}
      else if(hooks.toast)hooks.toast(im?"Drag a box inside the picture to keep that part":"Start the crop box on a picture")
    }else if(d.k==="marquee"&&Math.hypot(d.x1-d.x0,d.y1-d.y0)*view.z>3){
      const x0=Math.min(d.x0,d.x1),x1=Math.max(d.x0,d.x1),y0=Math.min(d.y0,d.y1),y1=Math.max(d.y0,d.y1),s=new Set(d.base);
      for(const e of els)if(!e.lk&&samplePts(e).some(q=>q[0]>=x0&&q[0]<=x1&&q[1]>=y0&&q[1]<=y1))s.add(e.id);
      sel=s}
    updateSel();updateCursor();
  }
  ["pointerup","pointercancel"].forEach(n=>top.addEventListener(n,e=>{
    if(isTouch(e)&&touchUp(e))return;
    if(drag&&drag.touch&&!isTouch(e))return;            // the pen lifting must not end a finger stroke
    if(!drag)return;
    finish()}));
  top.addEventListener("lostpointercapture",e=>{if(e.pointerType==="mouse")finish()});
  top.addEventListener("pointerleave",()=>{if(ring)ring.style.display="none"});
  top.addEventListener("contextmenu",e=>e.preventDefault());
  top.addEventListener("mouseup",e=>{if(e.button===3||e.button===4)e.preventDefault()});   // never "go back" a page
  top.addEventListener("dblclick",e=>{                   // select tool: double-click a text to edit it
    if(tool!=="select")return;const xy=world(e),t=els.slice().reverse().find(q=>q.t==="text"&&!q.lk&&hit(q,xy[0],xy[1],4));
    if(t){sel=new Set();updateSel();startEdit(t,false)}});
  addEventListener("blur",()=>{space=false;touches.clear();gesture=null;finish()});
  imgWaiters.push(()=>redraw());                         // a picture finished loading
  imgFailed.push(src=>{if(hooks.imgError&&els.some(e=>e.src===src))hooks.imgError(src)});
  if(docMode)addEventListener("scroll",()=>redraw(),{passive:true});
  addEventListener("resize",resize);

  /* ---- text tool: a textarea on top of the canvas while you type; the text is drawn on the canvas afterwards.
     Enter = new line; Esc, Ctrl+Enter or a click outside finishes. Colour / thickness clicks keep typing. */
  const rootNode=textHost.getRootNode?textHost.getRootNode():document;
  const UI_SEL=".ad-ui,.ad-pop,.ad-barsmenu,.ad-ghost,.ad-pill";
  rootNode.addEventListener("pointerdown",e=>{
    if(edit&&e.target!==edit.ta&&e.target.closest&&e.target.closest(UI_SEL)){uiDown=true}},true);
  rootNode.addEventListener("pointerup",()=>{if(uiDown)setTimeout(()=>{uiDown=false},300)},true);
  function layoutEdit(){
    if(!edit)return;sync();
    const e=edit.el,ta=edit.ta,z=view.z,fpx=e.fs*z;
    ta.style.font=fpx+"px "+FONT;ta.style.lineHeight=String(LH);
    ta.style.color=e.c==="auto"?inkOf(isDark()):e.c;
    ta.style.transform="translate("+(e.p[0][0]*z+view.x)+"px,"+(e.p[0][1]*z+view.y)+"px)"+(e.a?" rotate("+e.a+"rad)":"");
    ta.style.width="4px";ta.style.height="4px";
    ta.style.width=(ta.scrollWidth+Math.ceil(fpx*.6))+"px";ta.style.height=ta.scrollHeight+"px";
  }
  function startEdit(t,isNew){
    commitText();
    const ta=document.createElement("textarea");
    ta.className="ad-text";ta.setAttribute("wrap","off");ta.spellcheck=false;ta.value=t.s||"";
    textHost.appendChild(ta);
    edit={el:Object.assign({},t),orig:t,isNew:isNew,ta:ta};
    ta.addEventListener("input",layoutEdit);
    const stop=ev=>ev.stopPropagation();               // typing never triggers tool shortcuts
    ta.addEventListener("keyup",stop);ta.addEventListener("keypress",stop);
    ta.addEventListener("keydown",ev=>{ev.stopPropagation();
      if(ev.key==="Escape"||(ev.key==="Enter"&&(ev.ctrlKey||ev.metaKey))){ev.preventDefault();commitText()}});
    ta.addEventListener("blur",()=>{
      if(!edit||edit.ta!==ta)return;
      if(uiDown){                                        // a colour / thickness / bar click: keep typing
        setTimeout(()=>{if(!edit||edit.ta!==ta)return;const a=rootNode.activeElement;
          if(!a||(a.tagName!=="INPUT"&&a.tagName!=="TEXTAREA"))ta.focus()},0);
        return}
      commitText()});
    redraw();
    try{ta.focus();ta.setSelectionRange(ta.value.length,ta.value.length)}catch(_){}
  }
  function commitText(){
    if(!edit)return;
    const ed=edit;edit=null;
    const s=ed.ta.value.replace(/\s+$/,"");
    if(ed.ta.parentNode)ed.ta.parentNode.removeChild(ed.ta);
    const e=Object.assign({},ed.el,{s:s});
    if(!s.trim()){if(!ed.isNew)commit(els.filter(q=>q.id!==e.id))}
    else if(ed.isNew)commit(els.concat([e]));
    else if(s!==ed.orig.s||e.c!==ed.orig.c||e.fs!==ed.orig.fs)commit(els.map(q=>q.id===e.id?e:q));
    redraw();updateSel();
  }
  function cancelEdit(){if(edit){const ta=edit.ta;edit=null;if(ta.parentNode)ta.parentNode.removeChild(ta)}}

  /* ---- zoom / fit (blackboard) ---- */
  function zoomAt(cx,cy,nz){nz=clamp(nz,ZMIN,ZMAX);view.x=cx-(cx-view.x)*nz/view.z;view.y=cy-(cy-view.y)*nz/view.z;view.z=nz;redraw()}
  function fit(){
    const list=sel.size?selected():els,xb=!sel.size&&o.extraBounds?o.extraBounds():null;   // extraBounds: Grimoire's picture
    if(!list.length&&!xb){view.x=0;view.y=0;view.z=1;redraw();return}
    let b=list.length?bounds(list):xb;if(xb)b=[Math.min(b[0],xb[0]),Math.min(b[1],xb[1]),Math.max(b[2],xb[2]),Math.max(b[3],xb[3])];
    const w=Math.max(1,b[2]-b[0]),h=Math.max(1,b[3]-b[1]),z=clamp(Math.min(innerWidth/w,innerHeight/h)*.85,ZMIN,ZMAX);
    view.z=z;view.x=innerWidth/2-(b[0]+w/2)*z;view.y=innerHeight/2-(b[1]+h/2)*z;redraw()}
  if(!docMode)top.addEventListener("wheel",e=>{
    e.preventDefault();
    if(e.ctrlKey||e.metaKey)zoomAt(e.clientX,e.clientY,view.z*Math.exp(-e.deltaY*(e.deltaMode?.05:.0025)));
    else{view.x-=e.deltaX;view.y-=e.deltaY;redraw()}
  },{passive:false});

  /* ---- public API ---- */
  const recolor=f=>{if(sel.size){commit(els.map(e=>sel.has(e.id)?Object.assign({},e,f(e)):e));redraw();updateSel()}};
  function centerOn(list){                              // show a loaded drawing: centred, at 1x unless it is too big
    if(docMode||!list.length)return;
    const b=bounds(list),w=Math.max(1,b[2]-b[0]),h=Math.max(1,b[3]-b[1]);
    const z=clamp(Math.min(1,Math.min(innerWidth/w,innerHeight/h)*.85),ZMIN,ZMAX);
    view.z=z;view.x=innerWidth/2-(b[0]+w/2)*z;view.y=innerHeight/2-(b[1]+h/2)*z}
  const validEl=e=>e&&typeof e==="object"&&typeof e.t==="string"&&Array.isArray(e.p)&&e.p.length>0&&e.p.every(q=>Array.isArray(q)&&q.length>=2)&&
    (e.t!=="text"||(typeof e.s==="string"&&+e.fs>0))&&
    (e.t!=="img"||(typeof e.src==="string"&&IMG_SRC.test(e.src)&&+e.iw>0&&+e.ih>0));
  const round=(k,v)=>typeof v==="number"?Math.round(v*1000)/1000:v;
  return{
    ZMIN:ZMIN,ZMAX:ZMAX,view:view,drawEl:drawEl,drawGrid:drawGrid,bounds:bounds,redraw:redraw,resize:resize,finish:finish,
    undo:doUndo,redo:doRedo,clear:doClear,delSel:delSel,zoomAt:zoomAt,fit:fit,
    get tool(){return tool},get color(){return color},get width(){return width},get hasSel(){return sel.size>0},
    setTool(t){commitText();if(tool==="select"&&t!=="select"){sel=new Set();updateSel()}tool=t;if(ring&&t!=="eraser")ring.style.display="none";updateCursor();renderTop()},
    setColor(c,final){color=c;if(edit){edit.el.c=c;layoutEdit()}if(final&&selected().some(e=>e.t!=="img"))recolor(e=>e.t==="img"?{}:{c:c});updateCursor()},
    setWidth(w){width=w;if(edit){edit.el.fs=fsOf(w)/view.z;layoutEdit()}updateCursor()},
    applyWidthToSelection(){recolor(e=>e.t==="img"?{}:e.t==="text"?{fs:fsOf(width)/view.z}:{w:(e.hl?Math.min(80,width*5):width)/view.z})},
    setSpace(b){space=b},
    selectAll(){tool="select";sel=new Set(els.filter(e=>!e.lk).map(e=>e.id));updateSel();updateCursor()},
    deselect(){sel=new Set();updateSel()},
    hideSel(b){showSel=!b;renderTop()},
    list(){return sel.size?selected():els},
    all(){return els},
    dump(){return els.length?JSON.stringify(els):""},
    // the drawing stored inside a saved picture, so it can be opened again later
    scene(list){return JSON.stringify({app:"anki-cali-draw",v:1,els:(list||els).map(e=>{const c=Object.assign({},e);delete c.id;return c})},round)},
    // j: a dump() string, a scene() string or an element array. opt.undoable: Undo brings back what was there; opt.center: show it
    load(j,opt){
      opt=opt||{};cancelEdit();drag=null;touches.clear();gesture=null;sel=new Set();
      let n;try{n=typeof j==="string"?(j?JSON.parse(j):[]):(j||[])}catch(_){n=[]}
      if(n&&!Array.isArray(n))n=Array.isArray(n.els)?n.els:[];
      n=n.filter(validEl);for(const e of n)e.id=newId();
      if(opt.undoable){if(els.length)undo.push(els);redo=[]}else{undo=[];redo=[]}
      els=n;if(opt.center)centerOn(n);redraw();updateSel()},
    zoomBy(f,x,y){zoomAt(x,y,view.z*f)},
    // Grimoire: a picture as a new element above the other pictures, under all ink. opt.box = [x,y,w,h] on screen to fit it into
    // (default: the middle 70 % of the view). cb(element) or cb(null) if it cannot be loaded.
    addImage(src,opt,cb){
      opt=opt||{};if(!IMG_SRC.test(String(src))){if(cb)cb(null);return}
      const im=new Image();
      im.onload=()=>{
        IMGS.set(src,im);sync();
        const bx=opt.box||[innerWidth*.15,innerHeight*.15,innerWidth*.7,innerHeight*.7];
        const f=Math.min((opt.maxScale||1)/view.z,bx[2]/view.z/im.naturalWidth,bx[3]/view.z/im.naturalHeight);   // never blown up past maxScale
        const iw=im.naturalWidth*f,ih=im.naturalHeight*f,wx=(bx[0]-view.x)/view.z,wy=(bx[1]-view.y)/view.z;
        const mid=!opt.box||opt.center,left=mid?wx+(bx[2]/view.z-iw)/2:wx,top=mid?wy+(bx[3]/view.z-ih)/2:wy;
        const e={id:newId(),t:"img",src:src,iw:iw,ih:ih,p:[[left,top]]};
        let i=0;while(i<els.length&&els[i].t==="img")i++;
        commitText();commit(els.slice(0,i).concat([e],els.slice(i)));redraw();updateSel();if(cb)cb(e)};   // not selected: Save keeps saving everything
      im.onerror=()=>{if(cb)cb(null)};
      im.src=src},
    // turn the selection by th (radians) around its middle
    rotateSel(th){if(!sel.size)return;const b=bounds(selected());const T={k:"r",cx:(b[0]+b[2])/2,cy:(b[1]+b[3])/2,th:th};
      commit(els.map(e=>sel.has(e.id)?xf(e,T):e));redraw();updateSel()},
    // selected pictures on top of the other pictures (still under the ink)
    pictureToFront(){const im=els.filter(e=>e.t==="img"),pick=im.filter(e=>sel.has(e.id));if(!pick.length)return;
      commit(im.filter(e=>!sel.has(e.id)).concat(pick,els.filter(e=>e.t!=="img")));redraw()},
    hasPictures(){return els.some(e=>e.t==="img")},
    // lock the selection (it can no longer be selected, moved, erased or cropped); returns how many
    lockSel(){const n=sel.size;if(n){commit(els.map(e=>sel.has(e.id)?Object.assign({},e,{lk:true}):e));sel=new Set();redraw();updateSel()}return n},
    unlockAll(){const n=els.filter(e=>e.lk).length;if(n){commit(els.map(e=>{if(!e.lk)return e;const c=Object.assign({},e);delete c.lk;return c}));redraw()}return n},
    lockedCount(){return els.filter(e=>e.lk).length},
    duplicateSel(){if(!sel.size)return 0;const d=16/view.z,copies=selected().map(e=>Object.assign(shift(e,d,d),{id:newId()}));
      const pics=copies.filter(e=>e.t==="img"),ink=copies.filter(e=>e.t!=="img");let i=0;while(i<els.length&&els[i].t==="img")i++;
      commit(els.slice(0,i).concat(pics,els.slice(i),ink));sel=new Set(copies.map(e=>e.id));redraw();updateSel();return copies.length},
    // a picture's address could not be loaded: use another one (a data URL from Python) everywhere, history included
    swapSrc(a,b){if(!IMG_SRC.test(String(b)))return;const f=list=>list.map(e=>e.t==="img"&&e.src===a?Object.assign({},e,{src:b}):e);
      els=f(els);undo=undo.map(f);redo=redo.map(f);redraw()},
    pictureScale(){let k=1;for(const e of els)if(e.t==="img"){const im=imgOf(e.src),sw=e.sw>0?e.sw:im.naturalWidth;if(sw&&e.iw)k=Math.max(k,sw/e.iw)}return k},
    get editingText(){return!!edit},
    nudge(dx,dy){view.x+=dx;view.y+=dy;redraw()},
    updateCursor:updateCursor
  };
}

return{P:P,svg:svg,el:el,clamp:clamp,CSS:CSS,matchKey:matchKey,parseKey:parseKey,installTips:installTips,makePicker:makePicker,makeSlider:makeSlider,makePanels:makePanels,engine:engine,hsv2hex:hsv2hex,hex2hsv:hex2hsv};
})();
