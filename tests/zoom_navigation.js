// Exercise sustained zoom and the redraw at rest in Qt WebEngine.
(async () => {
  const base = document.getElementById("base");
  const gpu = document.getElementById("gpu");
  const top = document.getElementById("top");
  const paper = document.getElementById("paper-rules");
  const original = ankiBridge.dump();
  const originalPaper = document.body.classList.contains("ruled") ? "ruled" : "plain";
  const originalAcceleration = base.dataset.renderer !== "canvas2d";
  const fields = {clientX:innerWidth/2, clientY:innerHeight/2};
  const frame = () => new Promise(requestAnimationFrame);
  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  const output = () => base.dataset.renderer === "webgl" ? gpu : base;
  const matrix = node => new DOMMatrix(getComputedStyle(node).transform);
  const pattern = () => getComputedStyle(paper).backgroundSize;
  const check = (valid, message) => { if (!valid) throw new Error(message); };
  const wheel = deltaY => top.dispatchEvent(new WheelEvent("wheel", {...fields, deltaY, ctrlKey:true, cancelable:true}));
  const touch = (type, pointerId, dx) => top.dispatchEvent(new PointerEvent(type, {
    ...fields, clientX:fields.clientX+dx, pointerType:"touch", pointerId, buttons:type==="pointerup"?0:1,
  }));
  const scene = Array.from({length:120}, (_, i) => ({t:"pen", c:"auto", w:2, pen:true, ps:.7,
    p:Array.from({length:40}, (_, j) => [fields.clientX-60+i%8*11+j, fields.clientY-36+(i%28)*2+j%4, .5, .5]),
  }));
  const originalStroke = CanvasRenderingContext2D.prototype.stroke;
  let calls = 0;
  CanvasRenderingContext2D.prototype.stroke = function (...args) {
    calls++;
    return originalStroke.apply(this, args);
  };

  async function settled() {
    await frame();
    for (let i = 0; output().dataset.rasterPending && i < 240; i++) await frame();
    check(!output().dataset.rasterPending, "zoom repaint did not finish");
  }
  function reset(strokes) {
    ankiBridge.load("");
    dispatchEvent(new KeyboardEvent("keydown", {key:"f"}));
    ankiBridge.load(JSON.stringify(strokes));
  }

  const tested = [];
  try {
    ankiBridge.configure({paper:"ruled", touchMode:"pan"});
    for (const hardwareAcceleration of [false, true]) {
      ankiBridge.configure({hardwareAcceleration});
      reset(scene);
      await settled();
      const dumped = ankiBridge.dump();
      const spacing = pattern();
      calls = 0;
      for (let i = 0; i < 12; i++) { wheel(-24); await frame(); }
      check(calls === 0 && matrix(output()).a > 2, "sustained wheel zoom repainted existing ink");
      check(pattern() === spacing && matrix(paper).d > 2, "wheel zoom repainted the ruling");
      await delay(250);
      await settled();
      check(calls > 0 && matrix(output()).a === 1, "wheel zoom did not sharpen the ink");
      const zoomedSpacing = pattern();
      check(matrix(paper).d === 1 && zoomedSpacing !== spacing, "wheel zoom did not sharpen the ruling");

      const half = Math.min(100, innerWidth*.3);
      touch("pointerdown", 301, -half);
      touch("pointerdown", 302, half);
      calls = 0;
      for (let i = 1; i <= 12; i++) {
        const distance = half*(1-i*.35/12);
        touch("pointermove", 301, -distance);
        touch("pointermove", 302, distance);
        await frame();
      }
      await delay(220);
      check(calls === 0 && matrix(output()).a < .7, "pinch repainted ink with blank margins");
      check(pattern() === zoomedSpacing && matrix(paper).d < .7, "pinch repainted the ruling");
      touch("pointerup", 301, -half*.65);
      touch("pointerup", 302, half*.65);
      await delay(250);
      await settled();
      check(calls > 0 && matrix(output()).a === 1 && matrix(paper).d === 1, "pinch release did not sharpen the view");
      check(ankiBridge.dump() === dumped, "zoom changed the saved strokes");

      // The viewport still recalculates when a zoom out reveals previously
      // offscreen ink beyond the edge of the cached surface.
      reset([...scene, {t:"pen",c:"auto",w:4,p:[[1.38*innerWidth,fields.clientY],[1.4*innerWidth,fields.clientY]]}]);
      await settled();
      wheel(Math.log(2)/.0025);
      await frame();
      check(matrix(output()).a > 1.3, "zooming out did not cover newly visible ink with a wider preview");
      await delay(250);
      await settled();
      check(matrix(output()).a === 1, "the wider preview did not sharpen when zoom stopped");
      tested.push(base.dataset.renderer);
    }
    window.zoomNavigationCheck = {tested};
  } catch (error) {
    window.zoomNavigationCheck = {error:error.message};
  } finally {
    CanvasRenderingContext2D.prototype.stroke = originalStroke;
    ankiBridge.configure({hardwareAcceleration:originalAcceleration,paper:originalPaper});
    ankiBridge.load("");
    dispatchEvent(new KeyboardEvent("keydown", {key:"f"}));
    ankiBridge.load(original);
  }
})();
