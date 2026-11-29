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
      await frame();
      calls = 0;
      const started = performance.now();
      for (let i = 0; i < 12; i++) {
        top.dispatchEvent(new WheelEvent("wheel", {deltaX: i % 2 ? -5 : 5, cancelable: true}));
        await frame();
      }
      return {calls, elapsedMs: Math.round(performance.now() - started)};
    }

    const software = await pan(false);
    check(base.style.transform === "" && software.calls === 240 * 54 * 12, "ordinary rendering path");
    const accelerated = await pan(true);
    renderer = base.dataset.renderer;
    hardware = renderer === "webgl";
    check((hardware || base.style.willChange === "transform") && accelerated.calls === 0, "cache reuse while panning");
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
    await moveFar(-580);
    calls = 0;
    await moveFar(580);
    await moveFar(-580);
    const revisitCalls = calls;
    if (hardware) check(revisitCalls === 0 && gpuDraws > 0, "WebGL reused tiles across viewport-sized pans");

    calls = 0;
    ankiBridge.nudge(20000);
    check(calls === 0, "offscreen strokes were rasterized");
    ankiBridge.nudge(-20000);
    if (!hardware) check(calls > 0, "new backing surface lost visible strokes");

    function setZoom(value) {
      slider.value = value;
      slider.dispatchEvent(new Event("input"));
    }
    calls = 0;
    setZoom(+originalZoom + Math.log(1.2));
    check(calls === 0 && (hardware || new DOMMatrix(getComputedStyle(base).transform).a > 1.1), "zoom did not reuse the layer");
    await new Promise(resolve => setTimeout(resolve, 220));
    check(calls > 0 && new DOMMatrix(getComputedStyle(base).transform).a === 1, "zoom did not sharpen at rest");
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
    top.dispatchEvent(new PointerEvent("pointerup", point));
    check(JSON.parse(ankiBridge.dump())[0].p.length === 181, "pen samples changed");

    function inkAt(x, y) {
      if (hardware && base.dataset.renderer === "webgl") {
        ankiBridge.nudge(0);
        const sample = document.createElement("canvas");
        sample.width = sample.height = 1;
        const ctx = sample.getContext("2d");
        ctx.drawImage(gpu, Math.floor(x * gpu.width / innerWidth), Math.floor(y * gpu.height / innerHeight), 1, 1, 0, 0, 1, 1);
        return ctx.getImageData(0, 0, 1, 1).data[3];
      }
      const transform = new DOMMatrix(getComputedStyle(base).transform);
      const px = Math.floor((x - transform.e) / transform.a * base.width / parseFloat(base.style.width));
      const py = Math.floor((y - transform.f) / transform.d * base.height / parseFloat(base.style.height));
      return base.getContext("2d").getImageData(px, py, 1, 1).data[3];
    }
    check(inkAt(innerWidth * .5, point.clientY) > 0, "new pen stroke missed its position on the cached layer");
    if (hardware) {
      const pixel = innerWidth / gpu.width, seam = 512 * pixel;
      if (seam > innerWidth * .32 && seam < innerWidth * .68) {
        check(inkAt(seam - pixel, point.clientY) > 0 && inkAt(seam, point.clientY) > 0,
          "stroke was interrupted at the tile boundary");
      }
      const loss = gl.getExtension("WEBGL_lose_context");
      if (loss) {
        await new Promise(resolve => {
          gpu.addEventListener("webglcontextlost", resolve, {once: true});
          loss.loseContext();
        });
        check(base.dataset.renderer === "cached-canvas2d", "GPU context loss did not fall back");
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
