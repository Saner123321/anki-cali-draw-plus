/* Opt-in blackboard timing. All samples stay in this page until requested. */
window.CaliPlusPerformance = (() => {
  "use strict";
  const api = {active: null, start, stop};
  const base = document.getElementById("base");
  const gpu = document.getElementById("gpu");
  const top = document.getElementById("top");
  let finish;

  function summary(values) {
    const count = values.length;
    if (!count) return {count};
    values.sort((a,b) => a-b);
    const round = value => Math.round(value * 10) / 10;
    const percentile = n => round(values[Math.ceil(count*n)-1]);
    return {count, p50: percentile(.5), p95: percentile(.95), max: round(values[count-1]),
      over33: values.filter(value => value > 33.4).length, over50: values.filter(value => value > 50).length};
  }

  function environment() {
    const renderer = base.dataset.renderer;
    const output = renderer === "webgl" ? gpu : base;
    const gl = renderer === "webgl" ? gpu.getContext("webgl") : null;
    const debug = gl?.getExtension("WEBGL_debug_renderer_info");
    return {
      renderer, graphicsAdapter: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : null,
      cssViewport: [innerWidth, innerHeight], backingPixels: [output.width, output.height],
      devicePixelRatio, visible: !document.hidden,
      ruledPaper: document.body.classList.contains("ruled"),
      zoom: Math.round(Math.exp(+document.getElementById("zslider").value) * 1000) / 1000,
    };
  }

  function start(maxMs) {
    stop();
    const initial = environment(), started = performance.now(), touches = new Set();
    const groups = {};
    let frame, previousFrame, wheelUntil = 0, longTasks;
    const previousInput = {};
    let contextLosses = 0;
    const controller = new AbortController();
    const options = {passive:true, capture:true, signal:controller.signal};
    function group(name) {
      return groups[name] ||= {sampleCount:0, inputGap:[], delivery:[], frame:[],
        view:[], backing:[], tiles:[], painted:0, uploads:0, pendingPasses:0};
    }
    function activeGroup(now) {
      return group(touches.size ? "touch" : now < wheelUntil ? "wheel" : "idle");
    }
    function sample(name, event) {
      const now = performance.now(), stats = group(name);
      const previous = previousInput[name];
      if (previous !== undefined && now - previous < 250) stats.inputGap.push(now - previous);
      previousInput[name] = now;
      stats.sampleCount++;
      const delivery = now - event.timeStamp;
      if (delivery >= 0 && delivery < 60000) stats.delivery.push(delivery);
    }
    function tick(now) {
      if (previousFrame !== undefined) activeGroup(now).frame.push(now - previousFrame);
      previousFrame = now;
      frame = requestAnimationFrame(tick);
    }
    top.addEventListener("pointerdown", event => {
      if (event.pointerType === "touch") touches.add(event.pointerId);
    }, options);
    top.addEventListener("pointermove", event => {
      if (touches.has(event.pointerId)) sample("touch", event);
    }, options);
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
      window.addEventListener(type, event => touches.delete(event.pointerId), options);
    }
    window.addEventListener("blur", () => touches.clear(), options);
    window.addEventListener("wheel", event => {
      if (event.target !== top) return;
      sample("wheel", event);
      wheelUntil = performance.now() + 250;
    }, options);
    gpu.addEventListener("webglcontextlost", () => contextLosses++, options);

    const jsLongTasks = [];
    if (typeof PerformanceObserver !== "undefined" && PerformanceObserver.supportedEntryTypes.includes("longtask")) {
      longTasks = new PerformanceObserver(list => {
        for (const entry of list.getEntries()) jsLongTasks.push(entry.duration);
      });
      longTasks.observe({type:"longtask"});
    }
    api.active = {
      mark: () => performance.now(),
      measure(name, since) {
        const now = performance.now();
        activeGroup(now)[name].push(now - since);
      },
      tilePass(since, strokes, uploads, pending) {
        const now = performance.now(), stats = activeGroup(now);
        stats.tiles.push(now - since);
        stats.painted += strokes;
        stats.uploads += uploads;
        if (pending) stats.pendingPasses++;
      },
    };
    frame = requestAnimationFrame(tick);
    // Bail out locally even if the native save request is interrupted.
    const cancel = setTimeout(stop, maxMs + 5000);
    finish = () => {
      controller.abort();
      cancelAnimationFrame(frame);
      clearTimeout(cancel);
      longTasks?.disconnect();
      api.active = null;
      const metrics = {};
      for (const [name, stats] of Object.entries(groups)) {
        metrics[name] = {
          inputSamples:stats.sampleCount, inputGapMs:summary(stats.inputGap), inputDeliveryMs:summary(stats.delivery),
          frameMs:summary(stats.frame), viewWorkMs:summary(stats.view), fullBackingPaintMs:summary(stats.backing),
          tilePassMs:summary(stats.tiles), tileStrokes:stats.painted, tileUploads:stats.uploads,
          pendingTilePasses:stats.pendingPasses,
        };
      }
      return {initial, final:environment(), durationMs:Math.round(performance.now()-started),
        contextLosses, jsLongTasksMs:summary(jsLongTasks), metrics};
    };
    return true;
  }
  function stop() {
    const collect = finish;
    finish = null;
    return collect ? collect() : null;
  }
  return api;
})();
