/* Preview the bitmap through CSS. The editor still serializes the original image tag. */
(() => {
  if (window.caliPlusEditorPreviews) {
    window.caliPlusEditorPreviews.refresh();
    return;
  }
  if (typeof CSSStyleSheet !== "function" || !("adoptedStyleSheets" in document)) return;

  const previews = new CSSStyleSheet();
  const observed = new WeakSet();
  const requested = new Set();
  const pending = new Set();
  const shown = new Set();
  const svgName = /^\/(cali-plus-[a-f0-9]{32}\.svg)$/;
  let frame = 0, mountTimer = 0;

  const observer = new MutationObserver(changes => {
    const imagesChanged = changes.some(change => change.type === "attributes" ||
      Array.from(change.addedNodes).some(node => node.nodeType === 1 &&
        (node.matches("img") || node.shadowRoot || node.querySelector("img"))));
    if (imagesChanged && !frame) frame = requestAnimationFrame(scan);
  });

  function scan() {
    frame = 0;
    const names = [];
    function visit(root) {
      if (!observed.has(root)) {
        observed.add(root);
        observer.observe(root, {childList: true, subtree: true, attributes: true, attributeFilter: ["src"]});
      }
      let hasDrawing = false;
      for (const img of root.querySelectorAll("img[src]")) {
        let url;
        try { url = new URL(img.getAttribute("src"), document.baseURI); }
        catch (_) { continue; }
        const name = url.origin === location.origin && svgName.exec(url.pathname)?.[1];
        if (!name) continue;
        hasDrawing = true;
        if (!requested.has(name) && typeof pycmd === "function") {
          requested.add(name);
          pending.add(name);
          names.push(name);
        }
      }
      if (hasDrawing && !root.adoptedStyleSheets.includes(previews)) {
        root.adoptedStyleSheets = [...root.adoptedStyleSheets, previews];
      }
      for (const node of root.querySelectorAll("*")) if (node.shadowRoot) visit(node.shadowRoot);
    }
    visit(document);
    for (let i = 0; i < names.length; i += 32) {
      pycmd("caliplus:editor-previews:" + JSON.stringify(names.slice(i, i + 32)));
    }
  }

  window.caliPlusEditorPreviews = {
    refresh() {
      for (const name of requested) if (!shown.has(name) && !pending.has(name)) requested.delete(name);
      if (!frame) frame = requestAnimationFrame(scan);
      // Anki can attach a field's open shadow root after the note load callback.
      clearTimeout(mountTimer);
      mountTimer = setTimeout(() => { if (!frame) frame = requestAnimationFrame(scan); }, 250);
    },
    show(urls, completed = []) {
      for (const name of completed) pending.delete(name);
      for (const [name, url] of Object.entries(urls)) {
        if (shown.has(name)) continue;
        shown.add(name);
        previews.insertRule(`img[src="${name}"],img[src$="/${name}"]{content:url("${url}")!important}`, previews.cssRules.length);
        if (shown.size > 128) {
          const oldest = shown.values().next().value;
          shown.delete(oldest);
          requested.delete(oldest);
          previews.deleteRule(0);
        }
      }
    },
  };
  window.caliPlusEditorPreviews.refresh();
})();
