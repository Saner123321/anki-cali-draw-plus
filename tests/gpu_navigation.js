// The isolated Anki window runs this with real Canvas2D and Qt WebEngine.
(async () => {
  const base = document.getElementById("base");
  const top = document.getElementById("top");
  const slider = document.getElementById("zslider");
  const ctx = base.getContext("2d");
  const original = ankiBridge.dump();
  const originalZoom = slider.value;
  const initialAcceleration = base.style.willChange === "transform";
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const originalStroke = ctx.stroke;
  let calls = 0;
  ctx.stroke = function (...args) {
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
    check(base.style.willChange === "transform" && accelerated.calls === 0, "cache reuse while panning");
    check(ankiBridge.dump() === model, "panning changed the model");

    calls = 0;
    ankiBridge.nudge(20000);
    check(calls === 0, "offscreen strokes were rasterized");
    ankiBridge.nudge(-20000);
    check(calls > 0, "new backing surface lost visible strokes");

    function setZoom(value) {
      slider.value = value;
      slider.dispatchEvent(new Event("input"));
    }
    calls = 0;
    setZoom(+originalZoom + Math.log(1.2));
    check(calls === 0 && new DOMMatrix(getComputedStyle(base).transform).a > 1.1, "zoom did not reuse the layer");
    await new Promise(resolve => setTimeout(resolve, 220));
    check(calls > 0 && new DOMMatrix(getComputedStyle(base).transform).a === 1, "zoom did not sharpen at rest");
    setZoom(originalZoom);

    ankiBridge.load("");
    ankiBridge.nudge(12);
    dispatchEvent(new KeyboardEvent("keydown", {key: "p"}));
    const point = {pointerId: 223, pointerType: "pen", clientX: innerWidth * .6, clientY: innerHeight * .5};
    top.dispatchEvent(new PointerEvent("pointerdown", {...point, pressure: .6, buttons: 1}));
    top.dispatchEvent(new PointerEvent("pointerup", point));
    const transform = new DOMMatrix(getComputedStyle(base).transform);
    const px = Math.floor((point.clientX - transform.e) / transform.a * base.width / parseFloat(base.style.width));
    const py = Math.floor((point.clientY - transform.f) / transform.d * base.height / parseFloat(base.style.height));
    check(ctx.getImageData(px, py, 1, 1).data[3] > 0, "new pen stroke missed its position on the cached layer");
    ankiBridge.nudge(-12);
    window.gpuNavigationCheck = {software, accelerated};
  } catch (error) {
    window.gpuNavigationCheck = {error: error.message};
  } finally {
    ctx.stroke = originalStroke;
    ankiBridge.configure({hardwareAcceleration: initialAcceleration});
    ankiBridge.load(original);
  }
})();
