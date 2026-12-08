// The isolated Anki window runs this with real Canvas2D and Qt WebEngine.
(async () => {
  const base = document.getElementById("base");
  const gpu = document.getElementById("gpu");
  const top = document.getElementById("top");
  const slider = document.getElementById("zslider");
  const original = ankiBridge.dump();
  const originalZoom = slider.value;
  const initialAcceleration = base.dataset.renderer !== "canvas2d";
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const output = () => base.dataset.renderer === "webgl" ? gpu : base;
  async function settled() {
    await frame();
    for (let i = 0; output().dataset.rasterPending && i < 240; i++) await frame();
    check(!output().dataset.rasterPending, "visible ink tiles never finished rasterizing");
  }
  const prototype = CanvasRenderingContext2D.prototype;
  const originalStroke = prototype.stroke;
  let renderer, hardware, gl, originalDraw, gpuDraws = 0;
  let calls = 0;
  prototype.stroke = function (...args) {
    calls++;
    return originalStroke.apply(this, args);
  };

  try {
    const scene = Array.from({length: 240}, (_, i) => ({
      t: "pen", c: "auto", w: 2, pen: true, ps: .7,
      p: Array.from({length: 55}, (_, j) => [110 + (i % 8) * 30 + j, 90 + Math.floor(i / 8) * 5 + j % 4, .5, .5]),
    }));
    ankiBridge.load(JSON.stringify(scene));
    const model = ankiBridge.dump();

    async function pan(accelerated) {
      ankiBridge.configure({hardwareAcceleration: accelerated});
      await settled();
      calls = 0;
      const raster = output();
      const ctx = raster === gpu ? gpu.getContext("webgl") : base.getContext("2d");
      const method = raster === gpu ? "clear" : "clearRect";
      const clear = ctx[method];
      let repaints = 0;
      ctx[method] = function (...args) { repaints++; return clear.apply(this, args); };
      const scroll = deltaY => top.dispatchEvent(new WheelEvent("wheel", {deltaY, cancelable: true}));
      const before = raster.style.transform;
      const started = performance.now();
      try {
        for (let i = 0; i < 12; i++) {
          for (let j = 0; j < 4; j++) scroll(i % 2 ? -2 : 2);
          await frame();
          check((i % 2 === 0) === (raster.style.transform !== before), "wheel did not move the cached ink");
        }
        const touch = (type, clientY) => top.dispatchEvent(new PointerEvent(type, {
          pointerType: "touch", pointerId: 222, clientX: 200, clientY, buttons: 1,
        }));
        touch("pointerdown", 220);
        touch("pointermove", 235);
        await frame();
        check(raster.style.transform !== before, "touch did not move the cached ink");
        touch("pointermove", 220);
        touch("pointerup", 220);
        await frame();
        check(raster.style.transform === before, "touch did not return to the original view");
      } finally {
        ctx[method] = clear;
      }
      return {calls, repaints, elapsedMs: Math.round(performance.now() - started)};
    }

    ankiBridge.configure({touchMode: "pan"});
    const software = await pan(false);
    check(software.calls === 0 && software.repaints === 0, "Canvas2D redrew the cached view");
    const accelerated = await pan(true);
    renderer = base.dataset.renderer;
    hardware = renderer === "webgl";
    check(accelerated.calls === 0 && accelerated.repaints === 0, "accelerated renderer redrew the cached view");
    check(ankiBridge.dump() === model, "panning changed the model");

    if (hardware) {
      gl = gpu.getContext("webgl");
      originalDraw = gl.drawArrays;
      gl.drawArrays = function (...args) { gpuDraws++; return originalDraw.apply(this, args); };
    }
    function moveFar(deltaX) {
      top.dispatchEvent(new WheelEvent("wheel", {deltaX, cancelable: true}));
      return frame();
    }
    await moveFar(580);
    await settled();
    await moveFar(-580);
    await settled();
    calls = 0;
    await moveFar(580);
    await moveFar(-580);
    const revisitCalls = calls;
    if (hardware) check(revisitCalls === 0 && gpuDraws > 0, "WebGL reused tiles across viewport-sized pans");

    calls = 0;
    ankiBridge.nudge(20000);
    check(calls === 0, "offscreen strokes were rasterized");
    ankiBridge.nudge(-20000);
    check(calls === 0, "returning from outside the viewport did not reuse tiles");
    await settled();

    function setZoom(value) {
      slider.value = value;
      slider.dispatchEvent(new Event("input"));
    }
    calls = 0;
    setZoom(+originalZoom + Math.log(1.2));
    check(calls === 0 && new DOMMatrix(getComputedStyle(output()).transform).a > 1.1, "zoom did not reuse the layer");
    await new Promise(resolve => setTimeout(resolve, 220));
    await settled();
    check(calls > 0 && new DOMMatrix(getComputedStyle(output()).transform).a === 1, "zoom did not sharpen at rest");
    setZoom(originalZoom);

    ankiBridge.load("");
    ankiBridge.nudge(12);
    dispatchEvent(new KeyboardEvent("keydown", {key: "p"}));
    const point = {pointerId: 223, pointerType: "pen", clientX: innerWidth * .3, clientY: innerHeight * .5};
    top.dispatchEvent(new PointerEvent("pointerdown", {...point, pressure: .6, buttons: 1}));
    calls = 0;
    for (let i = 1; i <= 180; i++) {
      point.clientX += innerWidth * .4 / 180;
      top.dispatchEvent(new PointerEvent("pointermove", {...point, pressure: .4 + .2 * Math.sin(i / 10), buttons: 1}));
      if (i % 6 === 0) await frame();
    }
    const liveCalls = calls;
    check(liveCalls >= 180 && liveCalls <= 210, "long pen previews redrew finalized segments");
    check(document.body.classList.contains("writing"), "writing did not hide the tools");
    // A hover event reaches the canvas even when the pen's release was missed.
    top.dispatchEvent(new PointerEvent("pointermove", {...point, buttons: 0, pressure: 0}));
    const endScene = JSON.parse(ankiBridge.dump());
    check(endScene[0].p.length === 181, "pen samples changed after recovering a missed release");
    await new Promise(resolve => setTimeout(resolve, 280));
    check(!document.body.classList.contains("writing"), "toolbar stayed hidden after a missed pen release");

    function inkAt(x, y) {
      const raster = output();
      if (raster === gpu) ankiBridge.setTheme(document.body.classList.contains("dark") ? "dark" : "light");
      const transform = new DOMMatrix(getComputedStyle(raster).transform);
      const px = Math.floor((x - transform.e) / transform.a * raster.width / parseFloat(raster.style.width));
      const py = Math.floor((y - transform.f) / transform.d * raster.height / parseFloat(raster.style.height));
      if (raster === gpu) {
        const sample = document.createElement("canvas");
        sample.width = sample.height = 1;
        const ctx = sample.getContext("2d");
        ctx.drawImage(gpu, px, py, 1, 1, 0, 0, 1, 1);
        return ctx.getImageData(0, 0, 1, 1).data[3];
      }
      return base.getContext("2d").getImageData(px, py, 1, 1).data[3];
    }
    check(inkAt(innerWidth * .5, point.clientY) > 0, "new pen stroke missed its position on the cached layer");
    if (hardware) {
      const pixel = parseFloat(gpu.style.width) / gpu.width, seam = 512 * pixel;
      if (seam > innerWidth * .32 && seam < innerWidth * .68) {
        check(inkAt(seam - pixel, point.clientY) > 0 && inkAt(seam, point.clientY) > 0,
          "stroke was interrupted at the tile boundary");
      }
      const large = Array.from({length: 1126}, (_, i) => ({...scene[i % scene.length],
        p: scene[i % scene.length].p.map(([x, y, ...pressure]) => [x, y + Math.floor(i / 240) * 44, ...pressure])}));
      ankiBridge.load(JSON.stringify(large));
      if (gpu.dataset.rasterPending) {
        top.dispatchEvent(new WheelEvent("wheel", {deltaX: 8, cancelable: true}));
        await frame();
        top.dispatchEvent(new WheelEvent("wheel", {deltaX: -8, cancelable: true}));
      }
      await settled();
      check(JSON.parse(ankiBridge.dump()).length === large.length, "partial rasterization changed the underlying scene");
      ankiBridge.load(JSON.stringify(endScene));
      await settled();
      const loss = gl.getExtension("WEBGL_lose_context");
      if (loss) {
        await new Promise(resolve => {
          gpu.addEventListener("webglcontextlost", resolve, {once: true});
          loss.loseContext();
        });
        check(base.dataset.renderer === "cached-canvas2d", "GPU context loss did not fall back");
        await settled();
        check(inkAt(innerWidth * .5, point.clientY) > 0, "ink disappeared after losing the GPU context");
      }
    }
    ankiBridge.nudge(-12);
    window.gpuNavigationCheck = {renderer, software, accelerated, revisitCalls, liveCalls, gpuDraws};
  } catch (error) {
    window.gpuNavigationCheck = {error: error.message};
  } finally {
    prototype.stroke = originalStroke;
    if (gl && originalDraw) gl.drawArrays = originalDraw;
    ankiBridge.configure({hardwareAcceleration: initialAcceleration});
    ankiBridge.load(original);
  }
})();
