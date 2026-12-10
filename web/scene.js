/* Exports use the same path commands as the canvas renderer. */
window.CaliPlusScene=(function(){
  "use strict";
  const n=value=>Number(value.toFixed(5));
  const xml=text=>text.replace(/[<>&]/g,c=>({"<":"&lt;",">":"&gt;","&":"&amp;"}[c]));

  function model(list){
    const keys=["t","c","w","p","pen","hl","closed","f","ps","s","fs","a"];
    return list.map(stroke=>{
      const entry={};
      for(const key of keys)if(key in stroke)entry[key]=stroke[key];
      return entry;
    });
  }

  class SvgPaths {
    constructor(){this.elements=[]}
    drawStroke(D,stroke,dark){
      this.parts=[];
      D.drawEl(this,stroke,dark);
      if(!this.parts.length)return;
      const color=this.parts.length&&this.parts[0].stroke;
      const grouped=this.parts.length>1&&color&&this.parts.every(part=>part.stroke===color);
      const paths=this.parts.map(part=>{
        const ink=part.stroke?(grouped?"":` stroke="${part.stroke}"`):` fill="${part.fill}"`;
        const width=part.stroke?` stroke-width="${part.width}"`:"";
        const opacity=part.opacity===1?"":` opacity="${part.opacity}"`;
        return `<path d="${part.d}"${ink}${width}${opacity}/>`;
      }).join("");
      this.elements.push(grouped?`<g stroke="${color}">${paths}</g>`:paths);
    }
    drawText(e,color){
      const [x,y]=e.p[0],step=e.fs*CaliPlusCore.TEXT_LINE_HEIGHT;
      const rotation=e.a?` transform="rotate(${n(e.a*180/Math.PI)} ${n(x)} ${n(y)})"`:"";
      e.s.split("\n").forEach((line,i)=>this.elements.push(
        `<text x="${n(x)}" y="${n(y+(i+.5)*step)}" font-family="${CaliPlusCore.TEXT_FONT}" font-size="${e.fs}" dominant-baseline="central" xml:space="preserve" fill="${color}"${rotation}>${xml(line)}</text>`
      ));
    }
    beginPath(){this.path=[]}
    moveTo(x,y){this.path.push(`M${n(x)} ${n(y)}`)}
    lineTo(x,y){this.path.push(`L${n(x)} ${n(y)}`)}
    quadraticCurveTo(x,y,ex,ey){this.path.push(`Q${n(x)} ${n(y)} ${n(ex)} ${n(ey)}`)}
    closePath(){this.path.push("Z")}
    rect(x,y,w,h){
      this.moveTo(x,y);this.lineTo(x+w,y);this.lineTo(x+w,y+h);this.lineTo(x,y+h);this.closePath();
    }
    arc(x,y,r){this.ellipse(x,y,r,r)}
    ellipse(x,y,rx,ry){
      if(rx===0||ry===0){this.moveTo(x-rx,y-ry);this.lineTo(x+rx,y+ry);return}
      this.moveTo(x+rx,y);
      this.path.push(`A${n(rx)} ${n(ry)} 0 1 0 ${n(x-rx)} ${n(y)}`,
                     `A${n(rx)} ${n(ry)} 0 1 0 ${n(x+rx)} ${n(y)} Z`);
    }
    stroke(){
      this.parts.push({d:this.path.join(""),stroke:this.strokeStyle,width:this.lineWidth,opacity:this.globalAlpha});
    }
    fill(){this.parts.push({d:this.path.join(""),fill:this.fillStyle,opacity:this.globalAlpha})}
  }

  function exportBounds(D,list){
    const pad=24;
    const [x0,y0,x1,y1]=list.length?D.bounds(list):[0,0,0,0];
    return {x:x0-pad,y:y0-pad,w:x1-x0+2*pad,h:y1-y0+2*pad};
  }

  function exportSvg(D,list,settings){
    const {x,y,w,h}=exportBounds(D,list);
    const scale=Math.min(settings.scale,16384/Math.max(w,h));
    const width=Math.max(1,Math.round(w*scale)),height=Math.max(1,Math.round(h*scale));
    const ctx=new SvgPaths();
    for(const stroke of list)ctx.drawStroke(D,stroke,settings.exportDark);
    const scene=xml(JSON.stringify({version:1,strokes:model(list)}));
    const bg=settings.exportBackground?`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${settings.exportDark?"#121212":"#fff"}"/>`:"";
    return {width,svg:`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="${x} ${y} ${w} ${h}"><metadata id="cali-draw-plus">${scene}</metadata>${bg}<g fill="none" stroke-linecap="round" stroke-linejoin="round">${ctx.elements.join("")}</g></svg>`};
  }

  function raster(D,list,settings,{x,y,w,h},scale){
    const canvas=document.createElement("canvas");
    canvas.width=Math.max(1,Math.floor(w*scale));canvas.height=Math.max(1,Math.floor(h*scale));
    const ctx=canvas.getContext("2d");
    if(settings.exportBackground){
      ctx.fillStyle=settings.exportDark?"#121212":"#fff";
      ctx.fillRect(0,0,canvas.width,canvas.height);
    }
    ctx.setTransform(scale,0,0,scale,-x*scale,-y*scale);
    for(const stroke of list)D.drawEl(ctx,stroke,settings.exportDark);
    return canvas.toDataURL("image/png").split(",")[1]||"";
  }

  function exportPng(D,list,settings){
    const bounds=exportBounds(D,list),{w,h}=bounds;
    const displayScale=Math.min(settings.scale,16384/Math.max(w,h));
    const rasterScale=Math.min(Math.max(2,settings.scale),8192/Math.max(w,h),Math.sqrt(50_000_000/(w*h)));
    return {width:Math.max(1,Math.round(w*displayScale)),png:raster(D,list,settings,bounds,rasterScale),strokes:model(list)};
  }

  function copyPayload(D,list,settings){
    const bounds=exportBounds(D,list);
    const png=raster(D,list,settings,bounds,Math.min(settings.scale,4096/Math.max(bounds.w,bounds.h)));
    return JSON.stringify({svg:exportSvg(D,list,settings).svg,png});
  }
  return {exportSvg,exportPng,copyPayload};
})();
