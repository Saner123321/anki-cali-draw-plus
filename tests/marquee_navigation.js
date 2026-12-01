// Run in the blackboard's Qt WebEngine with synthetic mouse and pen events.
(async () => {
  const top = document.getElementById("top");
  const ctx = top.getContext("2d");
  const original = ankiBridge.dump();
  const accelerated = document.getElementById("base").dataset.renderer !== "canvas2d";
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
  const key = key => dispatchEvent(new KeyboardEvent("keydown", {key}));
  const check = (ok, message) => { if (!ok) throw new Error(message); };
  const dot = (c, p) => ({t: "pen", c, w: 2, p: [p]});
  const offset = () => {
    const transform = ctx.getTransform();
    return [transform.e / devicePixelRatio, transform.f / devicePixelRatio];
  };
  const pointer = (type, [clientX, clientY], pointerType) => top.dispatchEvent(new PointerEvent(`pointer${type}`, {
    clientX, clientY, pointerType, pointerId: 203, button: 0, isPrimary: true,
    buttons: type === "down" || type === "move" ? 1 : 0, pressure: .5,
  }));
  const reset = () => { ankiBridge.load(""); key("f"); key("v"); };
  const load = (inside, offscreen, outside) => ankiBridge.load(JSON.stringify([
    dot("#118822", inside), dot("#2277dd", offscreen), dot("#ee1122", outside),
  ]));
  const checkSelection = message => {
    key("Delete");
    const left = JSON.parse(ankiBridge.dump() || "[]");
    check(left.length === 1 && left[0].c === "#ee1122", message);
  };

  try {
    for (const [axis, direction] of [[0, 1], [0, -1], [1, 1], [1, -1]]) {
      reset();
      const size = [innerWidth, innerHeight];
      const start = size.map(value => value / 2);
      const end = start.map(value => value + 80);
      end[axis] = direction > 0 ? size[axis] - 2 : 2;
      const updated = distance => start.map((point, i) => point + (i === axis ? direction * distance : 35));
      const hidden = updated(0);
      hidden[axis] = direction > 0 ? size[axis] + 45 : -45;
      load(updated(20), hidden, updated(-30));
      const type = axis === 0 ? "mouse" : "pen";
      pointer("down", start, type);
      pointer("move", end, type);
      for (let i = 0; i < 120 && -offset()[axis] * direction < 80; i++) await frame();
      check(-offset()[axis] * direction >= 80, `edge ${axis}/${direction} did not auto-pan`);
      if (axis === 0 && direction === 1) {
        pointer("move", [start[0], end[1]], type);
        const paused = offset()[0];
        await frame();
        await frame();
        check(offset()[0] === paused, "edge scrolling continued after moving back onto the canvas");
        pointer("move", end, type);
      }
      pointer(direction > 0 ? "up" : "cancel", end, type);
      const stopped = offset()[axis];
      await frame();
      await frame();
      check(offset()[axis] === stopped, "edge scrolling continued after release or cancellation");
      checkSelection("edge scrolling lost the anchored selection or the offscreen stroke");
    }

    for (const enabled of [true, false]) {
      ankiBridge.configure({hardwareAcceleration: enabled});
      reset();
      const start = [innerWidth * .25, innerHeight * .25];
      const end = [innerWidth * .65, innerHeight * .65];
      const scroll = innerHeight * .5 + 75;
      load([start[0] + 30, start[1] + 30], [end[0] - 25, innerHeight + 25], [start[0] - 25, start[1] + 30]);
      pointer("down", start, "mouse");
      pointer("move", end, "mouse");
      // Wheel events can target controls under the cursor independently of pointer capture.
      const wheel = new WheelEvent("wheel", {deltaY: scroll, cancelable: true});
      document.getElementById("acts").dispatchEvent(wheel);
      if (enabled) {
        await frame();
        check(Math.abs(offset()[1] + scroll) < .01, "wheel did not pan with acceleration enabled");
        top.dispatchEvent(new WheelEvent("wheel", {deltaY: -120, ctrlKey: true, clientX: end[0], clientY: end[1], cancelable: true}));
      }
      pointer("up", end, "mouse");
      const moved = enabled ? ctx.getTransform().a > devicePixelRatio : Math.abs(offset()[1] + scroll) < .01;
      check(wheel.defaultPrevented && moved, "wheel pan or Ctrl-wheel zoom did not apply during selection");
      checkSelection(`wheel scrolling lost selected ink with acceleration ${enabled}`);
    }

    reset();
    key("p");
    const at = [innerWidth / 2, innerHeight / 2];
    pointer("down", at, "pen");
    top.dispatchEvent(new WheelEvent("wheel", {deltaY: -120, ctrlKey: true, clientX: 20, clientY: 20, cancelable: true}));
    await frame();
    const scale = ctx.getTransform().a / devicePixelRatio;
    check(scale > 1, "the active pen blocked zoom");
    pointer("move", [at[0] + 30, at[1]], "pen");
    pointer("up", [at[0] + 30, at[1]], "pen");
    const [stroke] = JSON.parse(ankiBridge.dump());
    const dx = stroke.p[1][0] - stroke.p[0][0];
    check(stroke.p.length === 2 && Math.abs(dx - 30 / scale) < .01 && Math.abs(stroke.p[1][1] - stroke.p[0][1]) < .01,
      "zoom changed the active pen's anchor or recorded extra ink");
    window.marqueeNavigationCheck = "ok";
  } catch (error) {
    window.marqueeNavigationCheck = error.message;
  } finally {
    ankiBridge.configure({hardwareAcceleration: accelerated});
    reset();
    ankiBridge.load(original);
    key("p");
  }
})();
