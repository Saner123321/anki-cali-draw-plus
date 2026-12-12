/* Retain rasterized ink tiles across pans, with WebGL and Canvas2D output. */
window.CaliPlusGpuTiles = (function () {
  "use strict";
  const TILE = 512;
  const GUTTER = 2;
  const SIZE = TILE + 2 * GUTTER;
  const CACHE_TILES = 36;
  const RASTER_BUDGET_MS = 4;
  const SHARPEN_BUDGET_MS = 7;
  const performanceProbe = window.CaliPlusPerformance;

  function makeProgram(gl) {
    const program = gl.createProgram();
    const sources = [
      [gl.VERTEX_SHADER, `
        attribute vec2 a_position;
        uniform vec4 u_box;
        varying vec2 v_uv;
        void main() {
          gl_Position = vec4(u_box.xy + a_position * u_box.zw, 0.0, 1.0);
          v_uv = (a_position * ${TILE}.0 + ${GUTTER}.0) / ${SIZE}.0;
        }`],
      [gl.FRAGMENT_SHADER, `
        precision mediump float;
        uniform sampler2D u_ink;
        varying vec2 v_uv;
        void main() {
          gl_FragColor = texture2D(u_ink, v_uv);
        }`],
    ];
    for (const [type, source] of sources) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        gl.deleteShader(shader);
        gl.deleteProgram(program);
        return null;
      }
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    gl.bindAttribLocation(program, 0, "a_position");
    gl.linkProgram(program);
    if (gl.getProgramParameter(program, gl.LINK_STATUS)) return program;
    gl.deleteProgram(program);
    return null;
  }

  function webGLBackend(canvas, onLost) {
    const gl = canvas.getContext("webgl", {
      alpha: true, premultipliedAlpha: true, antialias: false,
      depth: false, stencil: false, failIfMajorPerformanceCaveat: true,
    });
    if (!gl) return null;
    const debug = gl.getExtension("WEBGL_debug_renderer_info");
    if (debug && /swiftshader|llvmpipe|warp|software|microsoft basic render/i.test(
      gl.getParameter(debug.UNMASKED_RENDERER_WEBGL))) return null;
    const program = makeProgram(gl);
    if (!program) return null;
    canvas.addEventListener("webglcontextlost", onLost);

    const quad = gl.createBuffer();
    if (!quad) return null;
    gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    gl.useProgram(program);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    const box = gl.getUniformLocation(program, "u_box");

    return {
      begin(w, h) {
        gl.viewport(0, 0, w, h);
        gl.clear(gl.COLOR_BUFFER_BIT);
      },
      upload(tile) {
        if (!tile.image) {
          const texture = gl.createTexture();
          if (!texture) throw new Error("Could not allocate an ink texture");
          tile.image = texture;
          gl.bindTexture(gl.TEXTURE_2D, texture);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, tile.ctx.canvas);
          if (gl.getError() !== gl.NO_ERROR) throw new Error("Could not upload an ink texture");
        } else {
          gl.bindTexture(gl.TEXTURE_2D, tile.image);
          gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, tile.ctx.canvas);
        }
      },
      draw(image, x, y, step, w, h) {
        gl.bindTexture(gl.TEXTURE_2D, image);
        gl.uniform4f(box, 2 * x / w - 1, 1 - 2 * y / h, 2 * step / w, -2 * step / h);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      },
      release: image => gl.deleteTexture(image),
    };
  }

  function canvasBackend(canvas) {
    const ctx = canvas.getContext("2d");
    return {
      begin(w, h) { ctx.clearRect(0, 0, w, h); },
      upload(tile) { tile.image = tile.ctx.canvas; },
      draw(image, x, y, step) {
        const left = Math.round(x), top = Math.round(y);
        ctx.drawImage(image, GUTTER, GUTTER, TILE, TILE, left, top,
          Math.round(x + step) - left, Math.round(y + step) - top);
      },
      release() {},
    };
  }

  function create(canvas, drawStroke, intersects, intersecting, onLost, hardware = true) {
    const backend = hardware ? webGLBackend(canvas, onLost) : canvasBackend(canvas);
    if (!backend) return null;
    const tiles = new Map();
    let scene = null, dark = false, skipped = null, rasterScale = 0, pendingFrame = 0;
    let quick = false, composite = null;

    function cancelRasterFrame() {
      if (pendingFrame) cancelAnimationFrame(pendingFrame);
      pendingFrame = 0;
      delete canvas.dataset.rasterPending;
    }
    function clear() {
      cancelRasterFrame();
      composite = null;
      for (const tile of tiles.values()) {
        if (tile.image) backend.release(tile.image);
      }
      tiles.clear();
    }
    function paint(tile, stroke) {
      if (!tile.ctx) {
        const surface = document.createElement("canvas");
        surface.width = surface.height = SIZE;
        tile.ctx = surface.getContext("2d");
        tile.ctx.setTransform(rasterScale, 0, 0, rasterScale, GUTTER - tile.x, GUTTER - tile.y);
      }
      drawStroke(tile.ctx, stroke, dark, quick, tile.clip);
      tile.dirty = true;
    }
    function touches(tile, stroke) {
      return intersects(stroke, ...tile.clip);
    }
    function lookup(column, row) {
      const key = column + "," + row;
      let tile = tiles.get(key);
      if (tile) tiles.delete(key);
      else {
        const x = column * TILE, y = row * TILE;
        const clip = [(x - GUTTER) / rasterScale, (y - GUTTER) / rasterScale,
          (x + TILE + GUTTER) / rasterScale, (y + TILE + GUTTER) / rasterScale];
        tile = {x, y, clip, ctx: null, image: null, dirty: false, pending: null, next: 0, complete: false};
      }
      tiles.set(key, tile);
      return tile;
    }
    function append(strokes, stroke) {
      if (scene !== null && !skipped && rasterScale) {
        for (const tile of tiles.values()) {
          if (!touches(tile, stroke)) continue;
          if (tile.complete) paint(tile, stroke);
          else if (tile.pending) tile.pending.push(stroke);
        }
        scene = strokes;
      }
    }
    function remove(strokes, erased) {
      if (scene === null || skipped || !rasterScale) return false;
      cancelRasterFrame();
      for (const tile of tiles.values()) {
        if (erased.some(stroke => touches(tile, stroke))) {
          // Keep displaying the complete prior image until its replacement is ready.
          tile.ctx = null;
          tile.dirty = false;
          tile.next = 0;
          tile.pending = null;
          tile.complete = false;
        }
      }
      scene = strokes;
      return true;
    }
    function render(strokes, nextDark, skip, view, dpr, {exact=false, fast=false, present} = {}) {
      const diagnostic = performanceProbe?.active;
      const started = diagnostic?.mark();
      let painted = 0, uploads = 0;
      const scale = view.z * dpr;
      const ratio = scale / rasterScale;
      // Reuse tiles as long as the preview scale won't make the viewport span
      // too many source tiles. Paint at the exact scale when zooming stops.
      const replaceScale = !rasterScale || (exact && rasterScale !== scale) || ratio < .6 || ratio > 2.5;
      if (scene !== strokes || dark !== nextDark || skipped !== skip || replaceScale || quick !== fast) clear();
      cancelRasterFrame();
      if (replaceScale) rasterScale = scale;
      scene = strokes;
      dark = nextDark;
      skipped = skip;
      quick = fast;
      const factor = scale / rasterScale;
      const step = TILE * factor;
      const x = view.x * dpr, y = view.y * dpr;
      const w = canvas.width, h = canvas.height;
      const left = Math.floor(-x / step), right = Math.ceil((w - x) / step);
      const top = Math.floor(-y / step), bottom = Math.ceil((h - y) / step);
      const position = [x, y, w, h, step].join(",");
      const visible = [];
      let changed = (exact && !present) || composite !== position;
      // Refinement happens after input stops and leaves the visible preview in
      // place, so it can spend more of the frame on raster work.
      const deadline = performance.now() + (present ? SHARPEN_BUDGET_MS : RASTER_BUDGET_MS);
      let pending = false;
      for (let row = top; row < bottom; row++) {
        for (let column = left; column < right; column++) {
          const tile = lookup(column, row);
          if (!tile.complete && performance.now() < deadline) {
            if (!tile.pending) tile.pending = intersecting(...tile.clip);
            while (tile.next < tile.pending.length && performance.now() < deadline) {
              const stroke = tile.pending[tile.next++];
              if (skipped && skipped.has(stroke.id)) continue;
              paint(tile, stroke);
              if (diagnostic) painted++;
            }
            if (tile.next === tile.pending.length) {
              tile.complete = true;
              tile.pending = null;
            }
          }
          if (!tile.complete) {
            pending = true;
          } else if (tile.dirty) {
            backend.upload(tile);
            tile.dirty = false;
            changed = true;
            if (diagnostic) uploads++;
          } else if (!tile.ctx && tile.image) {
            backend.release(tile.image);
            tile.image = null;
            changed = true;
          }
          if (tile.image) visible.push(tile);
        }
      }
      if (changed && (!present || !pending)) {
        backend.begin(w, h);
        for (const tile of visible) backend.draw(tile.image, x + tile.x * factor, y + tile.y * factor, step, w, h);
        composite = position;
      } else if (changed) {
        // Deferred sharpening may upload tiles over several passes. Keep the
        // old viewport presented until the replacement is complete.
        composite = null;
      }
      const limit = Math.max(CACHE_TILES, (right - left) * (bottom - top));
      for (const [key, tile] of tiles) {
        if (tiles.size <= limit) break;
        if (tile.image) backend.release(tile.image);
        tiles.delete(key);
      }
      if (pending) {
        canvas.dataset.rasterPending = "true";
        pendingFrame = requestAnimationFrame(() => {
          pendingFrame = 0;
          try { render(strokes, nextDark, skip, view, dpr, {fast, present}); }
          catch (_) { onLost(); }
        });
      } else {
        present?.();
      }
      diagnostic?.tilePass(started, painted, uploads, pending);
      return !quick && scale === rasterScale;
    }
    return {render, append, remove, clear, cancel: cancelRasterFrame};
  }
  return {create};
})();
