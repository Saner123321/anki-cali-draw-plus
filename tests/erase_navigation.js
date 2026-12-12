// Exercise the eraser in a real WebEngine viewport with a dense drawing.
(async () => {
  const base = document.getElementById("base");
  const gpu = document.getElementById("gpu");
  const top = document.getElementById("top");
  const original = ankiBridge.dump();
  const accelerated = base.dataset.renderer !== "canvas2d";
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const key = (key, ctrlKey = false) => dispatchEvent(new KeyboardEvent("keydown", {key, ctrlKey}));
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const pointer = type => top.dispatchEvent(new PointerEvent(type, {
    pointerType: "mouse", pointerId: 87, buttons: type === "pointerup" ? 0 : 1,
    button: 0, clientX: 40, clientY: 60,
  }));
  const dot = (c, x, y) => ({t:"pen", c, w:12, p:[[x,y]]});
  const scene = [
    dot("#ff0000", 40, 60), dot("#0000ff", 100, 60),
    ...Array.from({length: 700}, (_, i) => ({
      t:"pen", c:"auto", w:2, pen:true, ps:.7,
      p:Array.from({length: 60}, (_, j) => [100+i%6*28+j, 135+Math.floor(i/6)%28*5+j%4, .5, .5]),
    })),
  ];
  let gl, deleteTexture;
  let gpuChecked = false;
  try {
    ankiBridge.load("");
    key("f");
    for (const enabled of [true, false]) {
      ankiBridge.configure({hardwareAcceleration:enabled});
      if (enabled && base.dataset.renderer !== "webgl") continue;
      ankiBridge.load(JSON.stringify(scene));
      const output = enabled ? gpu : base;
      const settled = async () => {
        for (let i = 0; i < 240 && output.dataset.rasterPending; i++) await frame();
        check(!output.dataset.rasterPending, "erase tiles did not finish");
      };
      await settled();
      let deleted = 0;
      if (enabled) {
        gl = gpu.getContext("webgl");
        deleteTexture = gl.deleteTexture;
        gl.deleteTexture = function (texture) { deleted++; return deleteTexture.call(this, texture); };
      }
      function alpha(x, y) {
        if (enabled) ankiBridge.setTheme(document.body.classList.contains("dark") ? "dark" : "light");
        const transform = new DOMMatrix(getComputedStyle(output).transform);
        const px = Math.floor((x - transform.e) * output.width / parseFloat(output.style.width));
        const py = Math.floor((y - transform.f) * output.height / parseFloat(output.style.height));
        if (!enabled) return base.getContext("2d").getImageData(px, py, 1, 1).data[3];
        const pixel = new Uint8Array(4);
        gl.readPixels(px, gpu.height - 1 - py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
        return pixel[3];
      }
      check(alpha(40, 60) > 0 && alpha(100, 60) > 0, "eraser fixtures not visible");
      key("e");
      pointer("pointerdown");
      pointer("pointerup");
      check(JSON.parse(ankiBridge.dump()).length === scene.length-1, "eraser removed the wrong stroke");
      await frame();
      for (let i=0; i<240; i++) {
        check(alpha(100,60) > 0, "a surviving stroke flashed when a neighbor was erased");
        if (!output.dataset.rasterPending) break;
        await frame();
      }
      check(!output.dataset.rasterPending && alpha(40,60) === 0, "the erased stroke stayed on screen");
      check(!deleted, "eraser discarded a complete texture instead of replacing it in place");
      if (enabled) {
        gl.deleteTexture = deleteTexture;
        deleteTexture = null;
        gpuChecked = true;
      }
      key("z", true);
      check(JSON.parse(ankiBridge.dump()).length === scene.length, "erase Undo did not restore the stroke");
      // A very wide stroke spans more cells than the index stores. It must
      // remain selectable above the red dot and below later appended ink.
      const wide = {t:"line", c:"#229922", w:1, p:[[-50000,60],[50000,60]]};
      ankiBridge.load(JSON.stringify([...scene,wide]));
      key("p");
      pointer("pointerdown");
      pointer("pointerup");
      key("v");
      pointer("pointerdown");
      pointer("pointerup");
      key("Delete");
      let strokes = JSON.parse(ankiBridge.dump());
      check(strokes.length === scene.length+1 && strokes.at(-1).t === "line", "overlapping ink changed order");
      pointer("pointerdown");
      pointer("pointerup");
      key("Delete");
      strokes = JSON.parse(ankiBridge.dump());
      check(strokes.length === scene.length && strokes[0].c === "#ff0000", "large stroke escaped selection");
      key("z",true);
      key("z",true);
      key("z",true);
      check(JSON.parse(ankiBridge.dump()).length === scene.length+1, "mixed append and deletion history broke");
    }
    window.eraseNavigationCheck = {gpu:gpuChecked, canvas:true};
  } catch (error) {
    window.eraseNavigationCheck = {error:error.message};
  } finally {
    if (deleteTexture) gl.deleteTexture = deleteTexture;
    key("p");
    ankiBridge.configure({hardwareAcceleration:accelerated});
    ankiBridge.load(original);
  }
})();
