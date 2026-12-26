/* Layout and manipulation comparisons. Original UX Recast examples, no dependencies.
   Every change goes through act(), so both variants replay the same event log. */
(() => {
  "use strict";
  let serial = 0;
  const uid = name => `tl-${name}-${++serial}`;
  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
  const finite = (...values) => values.every(value => typeof value === "number" && Number.isFinite(value));
  const round = value => Math.round(value * 10) / 10;

  const CSS = `
.tl{--ink:#1f2f2d;--soft:#4d5f5a;--paper:#fbf6ea;--card:#fffdf8;--line:#d8cfb9;--edge:#75817a;--teal:#0b6963;--wash:#dcebe5;
  box-sizing:border-box;min-width:0;padding:14px;background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,"Segoe UI",sans-serif;overflow-wrap:anywhere}
.tl *,.tl *::before{box-sizing:border-box}
.tl [hidden]{display:none!important}
.tl h3,.tl h4,.tl p,.tl ul,.tl fieldset{margin:0;padding:0;border:0;min-width:0}
.tl h3{font:600 1.25em/1.25 Georgia,serif}.tl h4{font-size:1em}
.tl ul{list-style:none}
.tl .soft{color:var(--soft);font-size:.875em}
.tl .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.tl .stack{display:grid;gap:10px;min-width:0;align-content:start}
.tl legend{padding:0}
.tl .stack>*{min-width:0}
.tl button,.tl input,.tl textarea,.tl select{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--edge);border-radius:6px;max-width:100%}
.tl button{min-height:40px;padding:6px 12px;cursor:pointer;margin:0;box-shadow:none;text-align:left}
.tl button:hover{border-color:var(--teal)}
.tl button.main{background:var(--teal);border-color:var(--teal);color:#fff;font-weight:600}
.tl button[aria-pressed=true],.tl button[aria-current=true]{background:var(--wash);border-color:var(--teal);box-shadow:inset 4px 0 var(--teal)}
.tl button[aria-disabled=true],.tl button:disabled,.tl input:disabled{background:transparent;border-color:var(--edge);border-style:dashed;color:var(--soft);cursor:default;font-weight:400}
.tl input:not([type=checkbox],[type=radio],[type=range]),.tl select{min-height:40px;padding:6px 9px}
.tl input[type=checkbox],.tl input[type=radio]{width:18px;height:18px;margin:0 8px 0 0;accent-color:var(--teal);vertical-align:-3px;flex:none}
.tl input[type=range]{width:100%;min-height:32px;padding:0;border:0;background:transparent;accent-color:var(--teal)}
.tl textarea{display:block;width:100%;padding:9px;resize:vertical}
.tl :focus-visible{outline:3px solid var(--teal);outline-offset:2px}
.tl .facts{border-left:3px solid var(--teal);padding:2px 0 2px 10px;font-variant-numeric:tabular-nums}
.tl .conditions{border-top:1px solid var(--line);padding-top:10px}

.tl .fit-frame{width:100%;height:26rem;overflow:auto;border:1px solid var(--edge);border-radius:8px;background:var(--card);container:fit/inline-size;font-size:16px;scroll-padding-block:8px;overscroll-behavior:auto}
.tl .fit-frame[data-width=narrow]{width:min(100%,320px)}
.tl .fit-frame[data-text="200"]{font-size:32px;line-height:1.35}
.tl .fit-frame[data-viewport=short]{height:200px}
.tl .fit-body{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr auto;min-height:100%}
.tl .fit-read,.tl .fit-decide,.tl .fit-bar{padding:14px;min-width:0}
.tl .fit-decide{border-top:1px solid var(--line)}
.tl .fit-decide label{display:block;padding:5px 0}
.tl .fit-bar{border-top:1px solid var(--line);background:var(--card);display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
.tl .fit-bar p{flex:1 1 9em}
.tl .fit-error{color:#93281b;font-weight:600}
.tl[data-variant=enhanced] .fit-bar[data-stick=true]{position:sticky;bottom:0;box-shadow:0 -5px 12px #1f2f2d14}
@container fit (min-width:36em){
  .tl[data-variant=enhanced] .fit-body{grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);grid-template-rows:1fr auto}
  .tl[data-variant=enhanced] .fit-decide{border-top:0;border-left:1px solid var(--line)}
  .tl[data-variant=enhanced] .fit-bar{grid-column:1/-1}
}

.tl .split-box{display:grid;gap:10px;max-width:100%;grid-template-columns:minmax(0,1fr)}
.tl .split-box[data-split=true]{gap:0;grid-template-columns:var(--list) 12px minmax(0,1fr)}
.tl .split-list,.tl .split-note{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px;min-width:0}
.tl .split-list{max-width:100%}
.tl .split-list button{width:100%}
.tl .split-sep{cursor:col-resize;touch-action:none;display:grid;place-items:center;border-radius:4px}
.tl .split-sep::before{content:"";width:4px;height:44px;border-radius:2px;background:var(--teal)}

.tl .tilt-stage{border:1px solid var(--line);border-radius:8px;background:#efe7d4;padding:16px 12px;text-align:center;overflow:hidden}
.tl[data-variant=enhanced] .tilt-stage{touch-action:pan-y pinch-zoom;cursor:grab;user-select:none}
.tl .tilt-print{display:inline-block;width:min(100%,300px);padding:9px 9px 12px;background:#fffefb;border:1px solid var(--line);box-shadow:0 5px 14px #1f2f2d24}
.tl .tilt-print svg{display:block;width:100%;height:auto;margin-bottom:8px}
.tl .tilt-print[data-moving]{transform:translateX(var(--travel,0)) rotate(var(--tilt,0deg))}

.tl .draft-tools{padding:8px;border:1px solid var(--line);border-radius:8px;background:var(--card)}
.tl .draft-tools[data-open=true]{border-color:var(--teal)}
.tl .draft-tools button[data-match=true]{border-color:var(--teal);box-shadow:inset 0 -3px var(--teal)}
.tl .draft-menu{padding:10px;border:1px solid var(--teal);border-radius:8px;background:var(--card)}
.tl .draft-menu input{width:100%}
.tl .draft-menu li{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 12px;padding:8px 10px;border-radius:5px;cursor:pointer;border:1px solid transparent}
.tl .draft-menu li[aria-selected=true]{background:var(--wash);border-color:var(--teal)}

.tl .canvas-grid,.tl .align-grid{display:grid;gap:14px;grid-template-columns:minmax(0,1fr)}
.tl .canvas-grid>*,.tl .align-grid>*{min-width:0}
.tl .canvas-list li{display:grid;grid-template-columns:minmax(0,1fr) 4.4em;gap:8px;align-items:center;padding:3px 0}
.tl .canvas-list button{width:100%}
.tl .canvas-view{border:1px solid var(--edge);border-radius:8px;overflow:hidden;background:#f0ecda}
.tl[data-variant=enhanced] .canvas-view{cursor:grab;touch-action:none;user-select:none}
.tl .canvas-map{display:block;width:100%;aspect-ratio:3/2}
.tl .canvas-map .shore{fill:#c9dfdc;stroke:#5f8f8b}
.tl .canvas-map .path{fill:none;stroke:#cdbf9b}
.tl .canvas-map .thing{fill:#fffdf8;stroke:#4d5f5a}
.tl .canvas-map [data-on=true] .thing{fill:#bfe0d6;stroke:#0b6963}
.tl .canvas-map text{fill:#1f2f2d;text-anchor:middle;font-weight:600}
.tl .canvas-map .frame{fill:#0b696314;stroke:#0b6963}

.tl .align-board{position:relative;width:min(100%,482px);height:300px;overflow:auto;border:1px solid var(--edge);border-radius:4px;background:var(--card)}
.tl .align-doc{position:relative;width:480px;height:420px;background:linear-gradient(#ebe4d3 1px,transparent 1px) 0 0/100% 30px}
.tl[data-variant=enhanced] .align-doc{cursor:crosshair;user-select:none}
.tl .align-card{position:absolute;display:grid;place-items:center;border:1px solid var(--edge);border-radius:3px;background:#f5efdf;font-size:14px}
.tl .align-card[data-on=true]{outline:3px solid var(--teal);outline-offset:-1px;background:var(--wash);font-weight:600}
.tl[data-variant=enhanced] .align-card{cursor:move}
.tl[data-variant=enhanced] .align-card[data-on=true]{touch-action:none}
.tl .align-marquee{position:absolute;border:2px dashed var(--teal);background:#0b69631a;pointer-events:none}
.tl .align-guide{position:absolute;background:#a43c1e;pointer-events:none}
.tl .align-list li{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 10px;padding:4px 0;border-bottom:1px solid var(--line)}
.tl .align-list label{padding:3px 0}
.tl .align-xy input{width:5.5em;margin-left:6px}

@media (min-width:760px){
  .tl .canvas-grid{grid-template-columns:minmax(230px,.8fr) minmax(0,1.4fr)}
  .tl .align-grid{grid-template-columns:minmax(200px,1fr) minmax(0,482px)}
}
@media (prefers-reduced-motion:no-preference){
  html:not([data-reduced=true]) .tl .tilt-print:not([data-moving]){transition:transform .18s ease-out}
}
@media (prefers-reduced-motion:reduce){.tl *{transition:none!important;animation:none!important}.tl .tilt-print{transform:none!important}}
html[data-reduced=true] .tl *{transition:none!important;animation:none!important}
html[data-reduced=true] .tl .tilt-print{transform:none!important}
@media (prefers-contrast:more){.tl{--soft:#1f2f2d;--line:#4d5f5a;--edge:#1f2f2d;--teal:#064a46;--card:#fff}}
@media (forced-colors:active){
  .tl :focus-visible{outline-color:Highlight}
  .tl button[aria-pressed=true],.tl button[aria-current=true],.tl .draft-menu li[aria-selected=true]{border:3px solid Highlight}
  .tl .split-sep::before,.tl .align-guide{background:Highlight;forced-color-adjust:none}
  .tl .align-card[data-on=true]{outline-color:Highlight}
  .tl .canvas-map .thing,.tl .canvas-map .shore,.tl .canvas-map .frame{fill:Canvas;stroke:CanvasText}
  .tl .canvas-map .frame{fill:none}
  .tl .canvas-map [data-on=true] .thing{fill:Canvas;stroke:Highlight}
  .tl .canvas-map .path{stroke:GrayText}.tl .canvas-map text{fill:CanvasText}
}`;

  function put(node, props) {
    for (const [key, value] of Object.entries(props)) {
      if (key === "text") { if (node.textContent !== String(value)) node.textContent = value; }
      else if (value === null || value === undefined || value === false) node.removeAttribute(key);
      else if (node.getAttribute(key) !== String(value)) node.setAttribute(key, value === true ? "" : value);
    }
    return node;
  }
  function h(tag, props = {}, ...children) {
    const { on = {}, ...rest } = props;
    const node = put(document.createElement(tag), rest);
    for (const [name, handler] of Object.entries(on)) node.addEventListener(name, handler);
    node.append(...children);
    return node;
  }
  function s(tag, props = {}, ...children) {
    const node = put(document.createElementNS("http://www.w3.org/2000/svg", tag), props);
    node.append(...children);
    return node;
  }
  const btn = (text, click, props = {}) => h("button", { type: "button", text, on: { click }, ...props });

  /* user() is true only while a control inside the example is being used. A step pressed in the
     outer page, or a replay, must never pull focus into the example. */
  function start(ctx, name) {
    const box = h("div", { class: `tl tl-${name}`, "data-variant": ctx.enhanced ? "enhanced" : "plain" });
    ctx.root.append(h("style", { text: CSS }), box);
    let direct = false, busy = false;
    return {
      box,
      user: () => direct && !ctx.replaying(),
      say: text => { if (!ctx.replaying()) ctx.report(text); },
      go(action, value = null) {
        if (busy || ctx.signal.aborted || !box.isConnected) return;
        direct = true;
        try { ctx.emit(action, value); } finally { direct = false; }
      },
      acts: handler => (action, value) => {
        busy = true;
        try { handler(action, value); } finally { busy = false; }
      },
    };
  }

  /* One primary pointer at a time. Escape, blur, pointercancel and lost capture all cancel. */
  function gesture(node, signal, { begin, move, end, cancel }) {
    let live = null, last = null;
    const stop = () => {
      const done = live;
      live = null;
      if (done && node.hasPointerCapture(done.id)) node.releasePointerCapture(done.id);
      return done;
    };
    const abort = () => { if (live) cancel(stop()); };
    node.addEventListener("pointerdown", event => {
      if (live || !event.isPrimary || event.button !== 0) return;
      const data = begin(event);
      if (!data) return;
      live = { id: event.pointerId, x: event.clientX, y: event.clientY, ...data };
      last = event;
      node.setPointerCapture(event.pointerId);
    });
    node.addEventListener("pointermove", event => {
      if (live?.id !== event.pointerId) return;
      last = event;
      if (move(live, event) === false) stop();
    });
    node.addEventListener("pointerup", event => { if (live?.id === event.pointerId) end(stop(), event); });
    for (const name of ["pointercancel", "lostpointercapture"])
      node.addEventListener(name, event => { if (live?.id === event.pointerId) abort(); });
    window.addEventListener("blur", abort, { signal });
    window.addEventListener("keydown", event => {
      if (event.key !== "Escape" || !live) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      abort();
    }, { signal, capture: true });
    signal.addEventListener("abort", () => { live = null; });
    return { refresh: () => { if (live && last) move(live, last); } };
  }
  function watch(node, signal, callback) {
    const observer = new ResizeObserver(callback);
    observer.observe(node);
    signal.addEventListener("abort", () => observer.disconnect());
  }

  // ---------------------------------------------------------------- request-fit
  register("request-fit", ctx => {
    const ui = start(ctx, "request");
    const CHOICES = { approve: "Approve the move", changes: "Ask for changes", decline: "Decline the move" };
    const ROOMY = { width: "full", text: "100", label: "short", viewport: "tall" };
    const VALUES = { width: ["full", "narrow"], text: ["100", "200"], label: ["short", "long"], viewport: ["tall", "short"] };
    const LONG = "READINGROOM_EASTWING_LEVEL02_DOORWAY_RELOCATION_REVISION_000118_FINAL";
    const state = { ...ROOMY, choice: null, note: "", recorded: null, submissions: 0, error: false };
    const group = uid("choice"), errorId = uid("error"), noteId = uid("note");

    const reference = h("strong");
    const radios = Object.entries(CHOICES).map(([value, text]) => {
      const input = h("input", { type: "radio", name: group, value, on: { change: () => ui.go("choose", value) } });
      return [value, input, h("label", {}, input, text)];
    });
    const note = h("textarea", { id: noteId, rows: 3, on: {
      input: event => { if (!event.isComposing) ui.go("draft", note.value); },
      compositionend: () => ui.go("draft", note.value),
    } });
    const error = h("p", { id: errorId, class: "fit-error", text: "Choose a response before sending.", hidden: true });
    const chosen = h("p");
    const send = btn("Send response", () => ui.go("submit"), { class: "main" });
    const reopen = btn("Reopen response", () => ui.go("reopen"), { hidden: true });
    const bar = h("div", { class: "fit-bar" }, chosen, h("div", { class: "row" }, send, reopen));
    const frame = h("div", { class: "fit-frame", role: "region", tabindex: 0, "aria-label": "Change request" },
      h("div", { class: "fit-body" },
        h("div", { class: "fit-read stack" },
          h("h3", { text: "Move the reading-room door" }),
          h("p", {}, "Reference ", reference),
          h("p", { text: "Facilities want to move the east door 1.4 metres towards the lift. This gives wheelchair users a straight approach and clears the fire-hose cabinet." }),
          h("p", { text: "Work takes two days and starts on Monday 11 January. The west door stays open. Readers will not be able to use desks 4 to 9 while the wall is patched." }),
          h("p", { text: "The approved width stays at 950 millimetres. A different width needs a new fire check." })),
        h("div", { class: "fit-decide stack" },
          h("fieldset", { "aria-describedby": errorId }, h("legend", { text: "Your response" }), ...radios.map(r => r[2])),
          error,
          h("div", {}, h("label", { for: noteId, text: "Note to the requester" }), note)),
        bar));
    const toggles = [
      ["width", "narrow", "full", "Narrow width"], ["text", "200", "100", "Double text size"],
      ["label", "long", "short", "Long reference"], ["viewport", "short", "tall", "Short viewport"],
    ].map(([key, on, off, text]) => [key, on, btn(text, () => ui.go(key, state[key] === on ? off : on))]);
    ui.box.append(h("div", { class: "stack" }, frame,
      h("div", { class: "conditions stack", role: "group", "aria-label": "Viewing conditions" },
        h("div", { class: "row" }, ...toggles.map(t => t[2]), btn("Restore layout", () => ui.go("restore"))),
        h("p", { class: "soft", text: "Short viewport resizes this frame. It is not a physical keyboard test." }))));

    function fitBar() {
      // Pin the action only while it leaves most of the request readable.
      const stick = ctx.enhanced && state.viewport === "tall" && bar.offsetHeight < frame.clientHeight * .3;
      put(bar, { "data-stick": String(stick) });
      frame.style.scrollPaddingBottom = stick ? `${bar.offsetHeight + 8}px` : "8px";
    }
    function render(reflow) {
      put(frame, { "data-width": state.width, "data-text": state.text, "data-viewport": state.viewport });
      put(reference, { text: state.label === "long" ? LONG : "RR-118" });
      for (const [key, on, control] of toggles) put(control, { "aria-pressed": String(state[key] === on) });
      for (const [value, input] of radios) { input.checked = state.choice === value; input.disabled = !!state.recorded; }
      if (note.value !== state.note) note.value = state.note;
      note.readOnly = !!state.recorded;
      error.hidden = !state.error;
      put(chosen, { text: state.recorded ? `Recorded: ${CHOICES[state.recorded.choice]}`
        : state.choice ? `Chosen: ${CHOICES[state.choice]}` : "No response chosen" });
      put(send, { "aria-disabled": state.recorded ? "true" : null });
      reopen.hidden = !state.recorded;
      fitBar();
      const focused = document.activeElement;
      if (reflow && frame !== focused && frame.contains(focused)) focused.scrollIntoView({ block: "nearest" });
    }
    watch(frame, ctx.signal, fitBar);
    // Chromium can skip its own focus scroll when a text field already holds a selected range.
    frame.addEventListener("focusin", ({ target }) => {
      const item = target.getBoundingClientRect(), view = frame.getBoundingClientRect();
      if (target !== frame && (item.top > view.bottom - 24 || item.bottom < view.top + 24)) target.scrollIntoView({ block: "nearest" });
    });
    render();

    return {
      steps: [
        { label: "Write a note", action: "draft", value: "Keep desk 9 open if the patch is small." },
        { label: "Choose a response", action: "choose", value: "changes" },
        { label: "Narrow the request", action: "width", value: "narrow" },
        { label: "Double the text", action: "text", value: "200" },
        { label: "Use a long reference", action: "label", value: "long" },
        { label: "Shorten the viewport", action: "viewport", value: "short" },
        { label: "Send the response", action: "submit" },
        { label: "Reopen it", action: "reopen" },
        { label: "Restore the layout", action: "restore" },
        { label: "Send again", action: "submit" },
      ],
      act: ui.acts((action, value) => {
        let message, reflow = false;
        if (Object.hasOwn(VALUES, action)) {
          if (!VALUES[action].includes(value)) return;
          state[action] = value;
          reflow = true;
          message = "Layout changed. The note, response and focus are unchanged.";
        } else if (action === "restore") {
          Object.assign(state, ROOMY);
          reflow = true;
          message = "Full layout restored. The note and response are unchanged.";
        } else if (action === "draft" || action === "choose") {
          if (state.recorded) message = "Reopen the response before changing it.";
          else if (action === "draft" && typeof value === "string") { state.note = value; message = "Note updated. Not sent."; }
          else if (action === "choose" && typeof value === "string" && Object.hasOwn(CHOICES, value)) {
            Object.assign(state, { choice: value, error: false });
            message = `${CHOICES[value]} chosen. Not sent.`;
          } else return;
        } else if (action === "submit") {
          if (state.recorded) message = "Already recorded. Nothing was sent twice.";
          else if (!state.choice) { state.error = true; message = "Choose a response before sending."; }
          else {
            state.recorded = { choice: state.choice, note: state.note };
            state.submissions++;
            message = `Response recorded: ${CHOICES[state.choice]}.`;
          }
        } else if (action === "reopen") {
          if (!state.recorded) return;
          state.recorded = null;
          message = "Response reopened. The note is ready to edit.";
        } else return;
        render(reflow);
        if (action === "submit" && state.error && ui.user()) radios[0][1].focus();
        if (action === "reopen" && ui.user()) send.focus();
        ui.say(message);
      }),
      snapshot: () => ({ ...state, recorded: state.recorded && { ...state.recorded } }),
    };
  });

  // ---------------------------------------------------------------- split-view
  register("split-view", ctx => {
    const ui = start(ctx, "split");
    const LIST = 180, NOTE = 220, BAR = 12, HOME = 240, ROOM = [640, 480, 300];
    const DOCS = {
      brief: ["Brief", "Fit twelve maps into the west case. Visitors read them standing, from about 60 centimetres."],
      measurements: ["Measurements", "The case is 2,410 millimetres wide and 640 deep. The lock takes 38 millimetres on the right side."],
      loans: ["Loan conditions", "Keep light below 50 lux. The county map returns on 3 March and travels in its own crate."],
    };
    const state = { open: "brief", container: 640, preferred: HOME, pending: null, changes: 0, cancelled: 0 };
    const fits = room => room >= LIST + NOTE + BAR;
    const limit = (width, room) => clamp(width, LIST, room - NOTE - BAR);
    const listId = uid("list"), slideId = uid("slide"), roomId = uid("room");

    const items = Object.entries(DOCS).map(([id, [title]]) => [id, btn(title, () => ui.go("open", id))]);
    const list = h("section", { class: "split-list stack", id: listId, "aria-label": "Documents" },
      h("h4", { text: "Case notes" }), h("ul", { class: "stack" }, ...items.map(i => h("li", {}, i[1]))));
    const title = h("h3"), text = h("p");
    const note = h("section", { class: "split-note stack", "aria-label": "Open document" }, title, text);
    const sep = h("div", { class: "split-sep", role: "separator", tabindex: 0, "aria-orientation": "vertical",
      "aria-label": "Document list width", "aria-controls": listId, on: { keydown: keys, dblclick: () => ui.go("reset") } });
    const slider = h("input", { type: "range", id: slideId, min: LIST, step: 4, on: {
      keydown: keys,
      input: () => { if (Math.abs(+slider.value - state.preferred) >= 8) ui.go("resize", +slider.value); },
      change: () => { if (+slider.value !== state.preferred) ui.go("resize", +slider.value); },
    } });
    const box = h("div", { class: "split-box" }, list, ...(ctx.enhanced ? [sep] : []), note);
    const holder = h("div", {}, box);
    const facts = h("p", { class: "facts", tabindex: -1 });
    const room = h("select", { id: roomId, on: { change: () => ui.go("container", +room.value) } },
      ...ROOM.map(width => h("option", { value: width, text: `${width} pixels` })));
    const cancel = btn("Cancel preview", () => ui.go("cancel"), { hidden: true });
    ui.box.append(h("div", { class: "stack" }, holder,
      ...(ctx.enhanced ? [] : [h("div", {}, h("label", { for: slideId, text: "List width" }), slider)]),
      facts, h("div", { class: "row" }, btn("Reset width", () => ui.go("reset")), cancel),
      h("div", { class: "conditions row" }, h("label", { for: roomId, text: "Available width" }), room)));
    ui.box.addEventListener("keydown", event => {
      if (event.key === "Escape" && state.pending !== null) { event.preventDefault(); ui.go("cancel"); }
    });

    const space = () => Math.min(state.container, Math.floor(holder.clientWidth) || state.container);
    const shown = () => limit(state.pending ?? state.preferred, space());
    function keys(event) {
      const now = shown(), to = { ArrowLeft: now - 16, ArrowDown: now - 16, ArrowRight: now + 16, ArrowUp: now + 16,
        Home: LIST, End: space() - NOTE - BAR }[event.key];
      if (to === undefined || event.ctrlKey || event.altKey || event.metaKey) return;
      event.preventDefault();
      const next = limit(to, space());
      if (next !== now) ui.go("resize", next);
    }
    function paint(width) {
      const available = space(), split = fits(available), control = ctx.enhanced ? sep : slider;
      box.style.width = `${available}px`;
      if (split) {
        const now = width ?? shown();
        put(facts, { text: `List ${now} px. ${ctx.enhanced ? `Document ${available - now - BAR} px.` : "Documents and text are stacked."}` });
        box.style.setProperty("--list", `${now}px`);
        list.style.width = ctx.enhanced ? "" : `${now}px`;
        put(sep, { "aria-valuemin": LIST, "aria-valuemax": available - NOTE - BAR, "aria-valuenow": now,
          "aria-valuetext": `List ${now} pixels, document ${available - now - BAR} pixels` });
        slider.max = available - NOTE - BAR;
        slider.value = now;
      } else {
        put(facts, { text: `Panels are stacked. Side by side needs ${LIST + NOTE + BAR} px. Your ${state.preferred} px setting is kept.` });
        list.style.width = "";
        if (document.activeElement === control) facts.focus();
      }
      put(box, { "data-split": String(ctx.enhanced && split) });
      sep.hidden = !split;
      slider.disabled = !split;
    }
    function render() {
      for (const [id, control] of items) put(control, { "aria-current": state.open === id ? "true" : null });
      put(title, { text: DOCS[state.open][0] });
      put(text, { text: DOCS[state.open][1] });
      room.value = state.container;
      cancel.hidden = state.pending === null;
      paint();
    }
    if (ctx.enhanced) {
      const at = (drag, event) => limit(Math.round((drag.from + event.clientX - drag.x) / 8) * 8, space());
      gesture(sep, ctx.signal, {
        begin: () => ({ from: shown(), value: null }),
        move(drag, event) {
          if (drag.value === null && Math.abs(event.clientX - drag.x) < 4) return;
          const value = at(drag, event);
          if (value !== drag.value) { drag.value = value; ui.go("preview", value); }
        },
        end: drag => { if (drag.value !== null) ui.go("resize", drag.value); },
        cancel: drag => { if (drag.value !== null) ui.go("cancel"); },
      });
    }
    render();
    watch(holder, ctx.signal, () => paint());

    return {
      steps: [
        { label: "Open Measurements", action: "open", value: "measurements" },
        { label: "Widen the list", action: "resize", value: 320 },
        { label: "Preview a wider list", action: "preview", value: 400 },
        { label: "Cancel the preview", action: "cancel" },
        { label: "Narrow below both minimums", action: "container", value: 300 },
        { label: "Allow 480 pixels", action: "container", value: 480 },
        { label: "Return to full width", action: "container", value: 640 },
        { label: "Reset the list width", action: "reset" },
        { label: "Adjust it again", action: "resize", value: 208 },
      ],
      act: ui.acts((action, value) => {
        let message;
        if (action === "open" && typeof value === "string" && Object.hasOwn(DOCS, value)) {
          state.open = value;
          message = `${DOCS[value][0]} opened. List width unchanged.`;
        } else if (action === "container" && ROOM.includes(value)) {
          Object.assign(state, { container: value, pending: null });
          message = !fits(value) ? "Too narrow for both minimums. Panels are stacked and the saved width is kept."
            : limit(state.preferred, value) === state.preferred ? `List restored to ${state.preferred} pixels.`
            : `List limited to ${limit(state.preferred, value)} pixels. Saved width is still ${state.preferred}.`;
        } else if ((action === "resize" || action === "preview") && finite(value)) {
          if (!fits(state.container)) message = "There is no room to adjust the list. Both panels are stacked.";
          else {
            const width = limit(value, state.container);
            if (action === "preview") state.pending = width;
            else { state.changes += width !== state.preferred; state.preferred = width; state.pending = null; }
            message = action === "preview" ? `Previewing ${width} pixels. Escape cancels.` : `List set to ${width} pixels.`;
          }
        } else if (action === "cancel") {
          if (state.pending === null) return;
          state.pending = null;
          state.cancelled++;
          message = `Preview cancelled. List is still ${state.preferred} pixels.`;
        } else if (action === "reset") {
          state.changes += state.preferred !== HOME;
          Object.assign(state, { preferred: HOME, pending: null });
          message = `List width reset to ${HOME} pixels.`;
        } else return;
        if (action === "cancel" && document.activeElement === cancel) facts.focus();
        render();
        ui.say(message);
      }),
      snapshot: () => ({ ...state, stacked: !fits(state.container),
        width: fits(state.container) ? limit(state.pending ?? state.preferred, state.container) : null }),
    };
  });

  // ---------------------------------------------------------------- velocity-tilt
  register("velocity-tilt", ctx => {
    const ui = start(ctx, "tilt");
    const THRESHOLD = 40;
    const PRINTS = [
      { id: "dawn", name: "First light", sky: "#f4c89a", sun: [205, 70], far: "#a7756b", near: "#4d4a5c" },
      { id: "tide", name: "Tide line", sky: "#bcdcdc", sun: [82, 48], far: "#5f9a9c", near: "#245a62" },
      { id: "field", name: "High field", sky: "#e9e0ad", sun: [226, 42], far: "#99a964", near: "#53703f" },
      { id: "night", name: "Late ferry", sky: "#33415e", sun: [190, 52], far: "#25304a", near: "#141d30" },
    ];
    const state = { index: 0, kept: [], drag: null, moves: 0, cancelled: 0 };
    const at = delta => (state.index + delta + PRINTS.length) % PRINTS.length;
    const intent = dx => dx <= -THRESHOLD ? "next" : dx >= THRESHOLD ? "previous" : "stay";

    const sky = s("rect", { width: 280, height: 170 }), sun = s("circle", { r: 17, fill: "#fff4d2" });
    const far = s("path", { d: "M0 112 48 82 92 104 148 66 204 108 244 88 280 106V170H0Z" });
    const near = s("path", { d: "M0 134Q70 112 140 136T280 128V170H0Z" });
    const name = h("h3"), hint = h("p", { class: "facts" });
    const print = h("div", { class: "tilt-print" },
      s("svg", { viewBox: "0 0 280 170", "aria-hidden": "true" }, sky, sun, far, near), name);
    const stage = h("div", { class: "tilt-stage", role: "group", "aria-label": "Print viewer" }, print);
    const keep = h("input", { type: "checkbox", on: { change: () => ui.go("keep", { id: PRINTS[state.index].id, on: keep.checked }) } });
    const controls = h("div", { class: "row", on: { keydown(event) {
      const action = { ArrowLeft: "previous", ArrowRight: "next" }[event.key];
      if (action && !event.altKey && !event.ctrlKey && !event.metaKey) { event.preventDefault(); ui.go(action); }
    } } }, btn("Previous print", () => ui.go("previous")), btn("Next print", () => ui.go("next")));
    const cancel = btn("Cancel drag", () => ui.go("drag-cancel"), { hidden: true });
    ui.box.append(h("div", { class: "stack" }, stage, h("div", { class: "row" }, controls, cancel),
      h("label", {}, keep, "Keep for the exhibition"), hint,
      h("p", { class: "soft", text: ctx.enhanced
        ? `Drag sideways at least ${THRESHOLD} pixels, or use the buttons. Escape cancels a drag.`
        : "Use the buttons, or the left and right arrow keys while a button is focused." })));

    function render() {
      const item = PRINTS[state.index];
      put(sky, { fill: item.sky }); put(far, { fill: item.far }); put(near, { fill: item.near });
      put(sun, { cx: item.sun[0], cy: item.sun[1] });
      put(name, { text: item.name });
      keep.checked = state.kept.includes(item.id);
      cancel.hidden = !state.drag;
      const next = state.drag?.intent;
      put(hint, { text: next === "next" || next === "previous" ? `Release to show ${PRINTS[at(next === "next" ? 1 : -1)].name}.`
        : next ? `Release to stay on ${item.name}.` : `Print ${state.index + 1} of ${PRINTS.length}. ${state.kept.length} kept.` });
    }
    function turn(delta) {
      state.index = at(delta);
      state.moves++;
      return `${PRINTS[state.index].name}, print ${state.index + 1} of ${PRINTS.length}.`;
    }

    if (ctx.enhanced) {
      let frame = 0, tilt = 0;
      const rest = () => {
        cancelAnimationFrame(frame);
        frame = tilt = 0;
        put(print, { "data-moving": null });
        print.style.removeProperty("--tilt");
        print.style.removeProperty("--travel");
      };
      // Decoration only. Release always depends on distance, never on this value.
      const settle = () => {
        tilt *= .86;
        print.style.setProperty("--tilt", `${tilt.toFixed(2)}deg`);
        frame = Math.abs(tilt) > .1 ? requestAnimationFrame(settle) : 0;
      };
      gesture(stage, ctx.signal, {
        begin: event => ({ axis: null, intent: "stay", px: event.clientX, pt: event.timeStamp }),
        move(drag, event) {
          const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
          if (!drag.axis) {
            if (Math.hypot(dx, dy) < 8) return;
            if (Math.abs(dy) > Math.abs(dx)) return false;
            drag.axis = "x";
            ui.go("drag-start");
          }
          const now = intent(dx);
          if (now !== drag.intent) { drag.intent = now; ui.go("drag-move", { dx: Math.round(dx), dy: Math.round(dy) }); }
          if (ctx.reduced()) return rest();
          tilt = clamp((event.clientX - drag.px) / Math.max(6, event.timeStamp - drag.pt) * 9, -9, 9);
          drag.px = event.clientX;
          drag.pt = event.timeStamp;
          put(print, { "data-moving": true });
          print.style.setProperty("--travel", `${clamp(dx * .5, -36, 36)}px`);
          print.style.setProperty("--tilt", `${tilt.toFixed(2)}deg`);
          if (!frame) frame = requestAnimationFrame(settle);
        },
        end(drag, event) {
          rest();
          if (drag.axis) ui.go("drag-end", { dx: Math.round(event.clientX - drag.x), dy: Math.round(event.clientY - drag.y) });
        },
        cancel(drag) { rest(); if (drag.axis) ui.go("drag-cancel"); },
      });
      ctx.signal.addEventListener("abort", rest);
    }
    render();

    return {
      steps: [
        { label: "Show the next print", action: "next" },
        { label: "Keep this print", action: "keep", value: { id: "tide", on: true } },
        { label: "Start a sideways drag", action: "drag-start" },
        { label: "Drag past the threshold", action: "drag-move", value: { dx: -72, dy: 18 } },
        { label: "Reverse before release", action: "drag-move", value: { dx: -12, dy: 20 } },
        { label: "Release near the start", action: "drag-end", value: { dx: -12, dy: 20 } },
        { label: "Start another drag", action: "drag-start" },
        { label: "Pass the threshold again", action: "drag-move", value: { dx: -84, dy: 6 } },
        { label: "Lose the pointer", action: "drag-cancel" },
        { label: "Use Next instead", action: "next" },
      ],
      act: ui.acts((action, value) => {
        let message;
        if (action === "next" || action === "previous") {
          state.drag = null;
          message = turn(action === "next" ? 1 : -1);
        } else if (action === "keep") {
          if (!value || typeof value.on !== "boolean" || !PRINTS.some(p => p.id === value.id)) return;
          state.kept = PRINTS.map(p => p.id).filter(id => id === value.id ? value.on : state.kept.includes(id));
          message = value.on ? "Kept for the exhibition." : "Removed from the exhibition.";
        } else if (action === "drag-start") {
          state.drag = { dx: 0, dy: 0, intent: "stay" };
          message = "Drag started. Nothing changes until release.";
        } else if (action === "drag-move" || action === "drag-end") {
          if (!state.drag || !value || !finite(value.dx, value.dy)) return;
          const to = intent(value.dx);
          if (action === "drag-move") {
            state.drag = { dx: value.dx, dy: value.dy, intent: to };
            message = to === "stay" ? "Release here to stay on this print." : `Release here to show the ${to} print.`;
          } else {
            state.drag = null;
            message = to === "stay" ? "Released near the start. Same print." : turn(to === "next" ? 1 : -1);
          }
        } else if (action === "drag-cancel") {
          if (!state.drag) return;
          state.drag = null;
          state.cancelled++;
          message = "Drag cancelled. The print and its kept mark are unchanged.";
        } else return;
        if (cancel === document.activeElement) controls.lastElementChild.focus();
        render();
        ui.say(message);
      }),
      snapshot: () => ({ ...state, print: PRINTS[state.index].id, kept: [...state.kept], drag: state.drag && { ...state.drag } }),
    };
  });

  // ---------------------------------------------------------------- draft-commands
  register("draft-commands", ctx => {
    const ui = start(ctx, "draft");
    const DRAFT = "The archive opens on Monday.\nBring the east room key.";
    const COMMANDS = [
      { id: "bold", name: "Bold", hint: "Strong emphasis", words: "strong heavy" },
      { id: "emphasis", name: "Emphasis", hint: "Light emphasis", words: "italic" },
      { id: "quote", name: "Quote", hint: "Quote these lines", words: "cite block" },
      { id: "list", name: "Bulleted list", hint: "One bullet per line", words: "points items" },
      { id: "follow-up", name: "Add follow-up date", hint: "14 January 2027", words: "insert reminder" },
    ];
    const state = { text: DRAFT, selection: { start: DRAFT.length, end: DRAFT.length }, saved: { start: DRAFT.length, end: DRAFT.length },
      menu: false, query: "", active: 0, composing: false };
    let undo = [], redo = [], typing = false;
    const areaId = uid("area"), menuId = uid("menu"), searchId = uid("search");
    const within = range => {
      const start = clamp(Math.trunc(range.start), 0, state.text.length), end = clamp(Math.trunc(range.end), 0, state.text.length);
      return { start: Math.min(start, end), end: Math.max(start, end) };
    };
    const isRange = value => !!value && finite(value.start, value.end);
    const matches = () => {
      const query = state.query.trim().toLowerCase();
      return COMMANDS.filter(c => `${c.name} ${c.hint} ${c.words}`.toLowerCase().includes(query));
    };

    const area = h("textarea", { id: areaId, rows: 5, on: {
      compositionstart: () => ui.go("compose-start", live()),
      compositionend: () => ui.go("compose-end", { text: area.value, ...live() }),
      input: event => { if (!event.isComposing && !state.composing && area.value !== state.text) ui.go("edit", { text: area.value, ...live() }); },
      blur: () => {
        const now = live();
        if (!state.composing && (now.start !== state.selection?.start || now.end !== state.selection?.end)) ui.go("select", now);
      },
      keydown(event) {
        if (event.isComposing || state.composing || event.keyCode === 229 || event.altKey || !(event.ctrlKey || event.metaKey)) return;
        const key = event.key.toLowerCase();
        const action = key === "k" && ctx.enhanced ? "open" : key === "y" || key === "z" && event.shiftKey ? "redo" : key === "z" ? "undo" : null;
        if (!action) return;
        event.preventDefault();
        ui.go(action, action === "open" ? live() : null);
      },
    } });
    area.value = DRAFT;
    const live = () => ({ start: area.selectionStart, end: area.selectionEnd });
    // A lost selection sends no range, so the command falls back to the last valid one.
    const range = () => state.selection || document.activeElement === area ? live() : null;
    const run = id => ui.go("command", { id, ...range() });

    let open, panel, search, empty, tools, options = [];
    if (ctx.enhanced) {
      open = btn("Commands", () => state.menu ? ui.go("close") : ui.go("open", range()), { "aria-controls": menuId, "aria-keyshortcuts": "Control+K" });
      search = h("input", { id: searchId, type: "text", role: "combobox", autocomplete: "off", spellcheck: "false", "aria-label": "Search commands",
        "aria-expanded": "true", "aria-autocomplete": "list", "aria-controls": menuId, on: {
          input: () => ui.go("query", search.value),
          keydown(event) {
            if (event.isComposing || event.keyCode === 229) return;
            const found = matches();
            if (event.key === "Enter") { event.preventDefault(); if (found.length) ui.go("command", { id: found[state.active].id }); }
            else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              if (found.length) ui.go("highlight", (state.active + (event.key === "ArrowDown" ? 1 : -1) + found.length) % found.length);
            }
          },
        } });
      options = COMMANDS.map(c => [c, h("li", { id: uid("option"), role: "option", on: {
        mousedown: event => event.preventDefault(), click: () => ui.go("command", { id: c.id }) } },
        h("span", { text: c.name }), h("span", { class: "soft", text: c.hint }))]);
      empty = h("p", { text: "No command matches. Change the search or press Escape." });
      panel = h("div", { class: "draft-menu stack", role: "group", "aria-label": "Command menu" }, search,
        h("ul", { id: menuId, role: "listbox", "aria-label": "Commands" }, ...options.map(o => o[1])), empty);
    } else {
      options = COMMANDS.map(c => [c, btn(c.name, () => run(c.id), { title: c.hint })]);
      tools = h("div", { class: "draft-tools row", role: "group", "aria-label": "Draft commands", on: {
        mousedown: event => event.preventDefault(),
        focusin: () => { if (!state.menu) ui.go("open", range()); },
      } }, ...options.map(o => o[1]));
    }
    const surface = panel || tools;
    surface.addEventListener("keydown", event => {
      if (event.key !== "Escape" || event.isComposing || !state.menu) return;
      event.preventDefault();
      ui.go("close");
    });
    surface.addEventListener("focusout", event => {
      if (state.menu && event.relatedTarget && !surface.contains(event.relatedTarget) && event.relatedTarget !== open) ui.go("close", "left");
    });
    const undoButton = btn("Undo", () => ui.go("undo")), redoButton = btn("Redo", () => ui.go("redo"));
    const facts = h("p", { class: "facts" });
    ui.box.append(h("div", { class: "stack" },
      h("div", { class: "row" }, ...(open ? [open] : []), undoButton, redoButton), surface,
      h("div", {}, h("label", { for: areaId, text: "Visitor notice" }), area), facts,
      h("div", { class: "conditions stack" }, h("div", { class: "row" }, btn("Simulate a lost selection", () => ui.go("lose-selection"))),
        h("p", { class: "soft", text: "The composition step is simulated. Each real input method still needs its own check." }))));

    function place() {
      if (state.composing) return;
      if (area.value !== state.text) area.value = state.text;
      const spot = state.selection || { start: 0, end: 0 };
      area.setSelectionRange(spot.start, spot.end);
    }
    function render() {
      const found = matches();
      if (ctx.enhanced) {
        put(open, { "aria-expanded": String(state.menu) });
        panel.hidden = !state.menu;
        if (search.value !== state.query) search.value = state.query;
        for (const [command, item] of options) {
          item.hidden = !found.includes(command);
          put(item, { "aria-selected": String(found[state.active] === command) });
        }
        empty.hidden = !!found.length;
        put(search, { "aria-activedescendant": options.find(o => o[0] === found[state.active])?.[1].id });
      } else {
        put(tools, { "data-open": String(state.menu) });
        for (const [command, control] of options) put(control, { "data-match": String(!!state.query && found.includes(command)) });
      }
      put(undoButton, { "aria-disabled": undo.length ? null : "true" });
      put(redoButton, { "aria-disabled": redo.length ? null : "true" });
      const spot = state.selection || state.saved, words = state.text.slice(spot.start, spot.end).replace(/\s+/g, " ");
      put(facts, { text: state.composing ? "Composing text. Commands wait until it is finished."
        : `${state.selection ? "Selection" : "Selection lost. Next command uses"}: ${words ? `“${words.length > 36 ? `${words.slice(0, 35)}…` : words}”` : `cursor at ${spot.start}`}` });
    }
    function remember() {
      undo.push({ text: state.text, range: { ...(state.selection || state.saved) } });
      redo = [];
    }
    function hold(value) { state.selection = within(value); state.saved = { ...state.selection }; }
    function transform(id, spot) {
      let { start, end } = spot;
      const text = state.text;
      if (id === "bold" || id === "emphasis") {
        const mark = id === "bold" ? "**" : "_", size = mark.length;
        if (start === end) {
          while (start > 0 && /[\p{L}\p{N}]/u.test(text[start - 1])) start--;
          while (end < text.length && /[\p{L}\p{N}]/u.test(text[end])) end++;
        }
        if (start >= size && text.slice(start - size, start) === mark && text.slice(end, end + size) === mark)
          return [text.slice(0, start - size) + text.slice(start, end) + text.slice(end + size), start - size, end - size];
        return [text.slice(0, start) + mark + text.slice(start, end) + mark + text.slice(end), start + size, end + size];
      }
      if (id === "follow-up") {
        const added = `${end && !/\s/.test(text[end - 1]) ? " " : ""}Follow up by 14 January 2027.`;
        return [text.slice(0, end) + added + text.slice(end), end, end + added.length];
      }
      const mark = id === "quote" ? "> " : "- ";
      start = start ? text.lastIndexOf("\n", start - 1) + 1 : 0;
      end = text.indexOf("\n", end) < 0 ? text.length : text.indexOf("\n", end);
      const lines = text.slice(start, end).split("\n"), marked = lines.every(line => line.startsWith(mark));
      const next = lines.map(line => marked ? line.slice(mark.length) : mark + line).join("\n");
      return [text.slice(0, start) + next + text.slice(end), start, start + next.length];
    }
    render();

    const archive = { start: 4, end: 11 };
    return {
      steps: [
        { label: "Select “archive”", action: "select", value: archive },
        { label: "Open commands", action: "open" },
        { label: "Look for quote", action: "query", value: "quote" },
        { label: "Cancel and keep the range", action: "close" },
        { label: "Make it bold", action: "command", value: { id: "bold" } },
        { label: "Undo bold", action: "undo" },
        { label: "Begin composing", action: "compose-start", value: archive },
        { label: "Finish composing", action: "compose-end", value: { text: DRAFT.replace("archive", "資料室"), start: 7, end: 7 } },
        { label: "Undo the composed text", action: "undo" },
        { label: "Lose the selection", action: "lose-selection" },
        { label: "Quote from the saved range", action: "command", value: { id: "quote" } },
        { label: "Undo the quote", action: "undo" },
      ],
      act: ui.acts((action, value) => {
        let message, focus = false, move = true;
        if (state.composing && !["compose-end", "compose-start"].includes(action)) {
          ui.say("Finish composing first. The draft was not changed.");
          return;
        }
        if (action === "select") {
          if (!isRange(value)) return;
          hold(value);
          typing = false;
          message = "Selection saved with the draft.";
        } else if (action === "edit") {
          if (!isRange(value) || typeof value.text !== "string") return;
          if (!typing) remember();
          typing = true;
          redo = [];
          state.text = value.text;
          hold(value);
          message = "Draft updated.";
        } else if (action === "compose-start") {
          if (!isRange(value)) return;
          hold(value);
          Object.assign(state, { composing: true, menu: false, query: "", active: 0 });
          typing = false;
          message = "Composition started. Shortcuts are off.";
        } else if (action === "compose-end") {
          if (!state.composing || !isRange(value) || typeof value.text !== "string") return;
          state.composing = false;
          if (value.text !== state.text) remember();
          state.text = value.text;
          hold(value);
          message = "Composition finished. Shortcuts are available.";
        } else if (action === "open") {
          if (value !== null && value !== undefined && !isRange(value)) return;
          if (value) hold(value);
          Object.assign(state, { menu: true, query: "", active: 0 });
          typing = false;
          message = "Choose a command. Escape returns to the draft.";
        } else if (action === "query") {
          if (!state.menu || typeof value !== "string") return;
          Object.assign(state, { query: value, active: 0 });
          message = `${matches().length} matching commands.`;
        } else if (action === "highlight") {
          if (!state.menu || !Number.isInteger(value) || !matches()[value]) return;
          state.active = value;
          message = matches()[value].name;
        } else if (action === "close") {
          if (!state.menu || value !== null && value !== undefined && value !== "left") return;
          Object.assign(state, { menu: false, query: "", active: 0 });
          focus = value !== "left";
          move = focus;
          message = "Commands closed. The draft is unchanged.";
        } else if (action === "command") {
          const command = COMMANDS.find(c => c.id === value?.id);
          if (!command || value.start !== undefined && !isRange(value)) return;
          const spot = within(isRange(value) ? value : state.selection || state.saved);
          state.selection = spot;
          remember();
          const [text, from, to] = transform(command.id, spot);
          state.text = text;
          hold({ start: from, end: to });
          Object.assign(state, { menu: false, query: "", active: 0 });
          typing = false;
          focus = true;
          message = `${command.name} applied. Undo is available.`;
        } else if (action === "undo" || action === "redo") {
          const from = action === "undo" ? undo : redo, to = action === "undo" ? redo : undo;
          const entry = from.pop();
          typing = false;
          if (entry) {
            to.push({ text: state.text, range: { ...(state.selection || state.saved) } });
            state.text = entry.text;
            hold(entry.range);
            focus = true;
          }
          message = entry ? `${action === "undo" ? "Undone" : "Restored"}. Text and selection match that point.` : `Nothing to ${action}.`;
        } else if (action === "lose-selection") {
          if (!state.selection) return;
          state.selection = null;
          typing = false;
          message = "Selection lost. The draft and last valid range are kept.";
        } else return;
        if (move) place();
        if (focus && (ui.user() || panel?.contains(document.activeElement))) area.focus();
        render();
        if (action === "open" && ctx.enhanced && ui.user()) search.focus();
        ui.say(message);
      }),
      snapshot: () => ({ ...state, selection: state.selection && { ...state.selection }, saved: { ...state.saved },
        undo: undo.length, redo: redo.length }),
    };
  });

  // ---------------------------------------------------------------- canvas-navigation
  register("canvas-navigation", ctx => {
    const ui = start(ctx, "canvas");
    const W = 1200, H = 800, VW = 600, VH = 400, ZOOMS = [.5, .75, 1, 1.5, 2, 3];
    const HOME = { x: 300, y: 200, zoom: 1 }, ALL = { x: 600, y: 400, zoom: .5 };
    const THINGS = [
      { id: "gate", name: "Main gate", x: 90, y: 250, w: 70, h: 90 },
      { id: "office", name: "Site office", x: 330, y: 150, w: 150, h: 90 },
      { id: "seeds", name: "Seed store", x: 520, y: 330, w: 120, h: 80 },
      { id: "mast", name: "Weather mast", x: 980, y: 140, w: 70, h: 70, round: true },
      { id: "glass", name: "Glasshouse", x: 750, y: 260, w: 170, h: 90 },
      { id: "pond", name: "Test pond", x: 300, y: 610, w: 210, h: 120, round: true },
      { id: "boat", name: "Boathouse", x: 1000, y: 610, w: 130, h: 100 },
      { id: "pump", name: "Pump room", x: 700, y: 560, w: 90, h: 80 },
    ];
    const find = id => THINGS.find(t => t.id === id);
    const state = { selected: null, camera: { ...HOME }, filter: "" };
    let trail = [];
    const findId = uid("find");
    const shown = thing => {
      const { x, y, zoom } = state.camera, hw = VW / zoom / 2, hh = VH / zoom / 2;
      return Math.abs(thing.x - x) < hw + thing.w / 2 && Math.abs(thing.y - y) < hh + thing.h / 2;
    };

    const search = h("input", { id: findId, type: "text", autocomplete: "off", on: { input: () => ui.go("filter", search.value) } });
    const clear = btn("Clear search", () => ui.go("filter", ""), { hidden: true });
    const rows = THINGS.map((thing, i) => {
      const control = btn(`${i + 1}. ${thing.name}`, () => ui.go("jump", thing.id));
      const tag = h("span", { class: "soft" });
      return [thing, h("li", {}, control, tag), control, tag];
    });
    const none = h("p", { text: "No object matches. Clear the search to see all eight.", hidden: true });
    const drawn = THINGS.map((thing, i) => {
      const { x, y, w, h: tall } = thing;
      const shape = thing.round ? s("ellipse", { class: "thing", cx: x, cy: y, rx: w / 2, ry: tall / 2 })
        : s("rect", { class: "thing", x: x - w / 2, y: y - tall / 2, width: w, height: tall, rx: 4 });
      const label = s("text", { x });
      return [thing, i, shape, label, s("g", { "data-object": thing.id }, shape, label)];
    });
    const lines = [s("path", { class: "shore", d: "M860 800Q900 690 1010 690T1200 610V800Z" }),
      s("path", { class: "path", d: "M90 250Q250 250 330 210T520 390 700 480 940 610M520 330H750L980 175M520 390Q430 480 380 560" })];
    const frame = s("rect", { class: "frame" });
    const map = s("svg", { class: "canvas-map", viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, ...lines, ...drawn.map(d => d[4]),
      ...(ctx.enhanced ? [] : [frame]));
    const work = h("div", ctx.enhanced
      ? { class: "canvas-view", role: "group", tabindex: 0, "aria-label": "Site workspace", "aria-description": "Arrow keys pan. Plus and minus zoom. Every object is also in the list." }
      : { class: "canvas-view" }, map);
    const facts = h("p", { class: "facts" });
    const back = btn("Revisit previous", () => ui.go("revisit"));
    const pan = (dx, dy) => () => ui.go("pan", { dx: dx / state.camera.zoom, dy: dy / state.camera.zoom });
    ui.box.append(h("div", { class: "canvas-grid" },
      h("div", { class: "stack" },
        h("div", { class: "stack" }, h("div", { class: "row" }, h("label", { for: findId, text: "Find an object" }), clear), search),
        h("ul", { class: "canvas-list" }, ...rows.map(r => r[1])), none),
      h("div", { class: "stack" }, work, facts,
        h("div", { class: "row", role: "group", "aria-label": "View" },
          btn("Zoom in", () => ui.go("zoom", { to: "in" })), btn("Zoom out", () => ui.go("zoom", { to: "out" })),
          btn("Fit all", () => ui.go("fit")), btn("Reset view", () => ui.go("reset")), back),
        h("div", { class: "row", role: "group", "aria-label": "Pan" },
          ...[["←", "left", -90, 0], ["↑", "up", 0, -90], ["↓", "down", 0, 90], ["→", "right", 90, 0]]
            .map(([text, name, dx, dy]) => btn(text, pan(dx, dy), { "aria-label": `Pan ${name}` }))),
        h("p", { class: "soft", text: ctx.enhanced ? "Drag the map, or use Ctrl and the wheel to zoom. Fit and reset change only the view."
          : "The map always shows the whole site. The outlined area is the current view." }))));

    function look(camera = state.camera) {
      const w = VW / camera.zoom, tall = VH / camera.zoom, x = camera.x - w / 2, y = camera.y - tall / 2;
      if (ctx.enhanced) put(map, { viewBox: [x, y, w, tall].map(round).join(" ") });
      else put(frame, { x, y, width: w, height: tall });
      const unit = (ctx.enhanced ? w : W) / (map.clientWidth || 600), named = ctx.enhanced && camera.zoom >= 1;
      for (const [thing, i, shape, label] of drawn) {
        put(label, { y: thing.y + 5 * unit, "font-size": round(14 * unit), text: named && thing.w > 80 * unit ? thing.name : i + 1 });
        shape.style.strokeWidth = `${(state.selected === thing.id ? 4 : 1.5) * unit}px`;
      }
      lines[1].style.strokeWidth = "9px";
      frame.style.strokeWidth = `${2.5 * unit}px`;
    }
    function render() {
      const query = state.filter.trim().toLowerCase();
      let count = 0;
      for (const [thing, row, control, tag] of rows) {
        const match = thing.name.toLowerCase().includes(query);
        count += match;
        row.hidden = !match;
        put(control, { "aria-pressed": String(state.selected === thing.id) });
        put(tag, { text: shown(thing) ? "In view" : "Off view" });
      }
      for (const item of drawn) put(item[4], { "data-on": String(state.selected === item[0].id) });
      if (search.value !== state.filter) search.value = state.filter;
      none.hidden = !!count;
      clear.hidden = !state.filter;
      put(back, { "aria-disabled": trail.length ? null : "true" });
      const thing = find(state.selected);
      put(facts, { text: `${thing ? `${thing.name} at x ${thing.x}, y ${thing.y}` : "Nothing selected"}. View ${Math.round(state.camera.zoom * 100)}%.` });
      look();
    }
    const settle = camera => ({ x: round(clamp(camera.x, 0, W)), y: round(clamp(camera.y, 0, H)), zoom: camera.zoom });
    function choose(id) {
      if (state.selected && state.selected !== id) trail.push({ id: state.selected, camera: { ...state.camera } });
      state.selected = id;
    }

    if (ctx.enhanced) {
      const moved = (drag, event) => {
        const scale = VW / state.camera.zoom / map.clientWidth;
        return { dx: round((drag.x - event.clientX) * scale), dy: round((drag.y - event.clientY) * scale) };
      };
      gesture(work, ctx.signal, {
        begin: event => ({ id0: event.target.closest("[data-object]")?.getAttribute("data-object"), moved: false }),
        move(drag, event) {
          if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
          drag.moved = true;
          const { dx, dy } = moved(drag, event);
          look(settle({ ...state.camera, x: state.camera.x + dx, y: state.camera.y + dy }));
        },
        end(drag, event) {
          if (drag.moved) ui.go("pan", moved(drag, event));
          else if (drag.id0) ui.go("select", drag.id0);
        },
        cancel: () => look(),
      });
      work.addEventListener("keydown", event => {
        if (event.ctrlKey || event.altKey || event.metaKey) return;
        const step = 60 / state.camera.zoom;
        const to = { ArrowLeft: ["pan", { dx: -step, dy: 0 }], ArrowRight: ["pan", { dx: step, dy: 0 }], ArrowUp: ["pan", { dx: 0, dy: -step }],
          ArrowDown: ["pan", { dx: 0, dy: step }], "+": ["zoom", { to: "in" }], "=": ["zoom", { to: "in" }], "-": ["zoom", { to: "out" }] }[event.key];
        if (to) { event.preventDefault(); ui.go(...to); }
      });
      work.addEventListener("wheel", event => {
        if (!event.ctrlKey) return;
        event.preventDefault();
        const box = map.getBoundingClientRect(), { x, y, zoom } = state.camera;
        ui.go("zoom", { to: event.deltaY < 0 ? "in" : "out",
          x: round(x + ((event.clientX - box.left) / box.width - .5) * VW / zoom), y: round(y + ((event.clientY - box.top) / box.height - .5) * VH / zoom) });
      }, { passive: false });
    }
    render();
    watch(work, ctx.signal, () => look());

    return {
      steps: [
        { label: "Jump to Weather mast", action: "jump", value: "mast" },
        { label: "Zoom in", action: "zoom", value: { to: "in" } },
        { label: "Pan left", action: "pan", value: { dx: -120, dy: 0 } },
        { label: "Fit the whole site", action: "fit" },
        { label: "Jump to Boathouse", action: "jump", value: "boat" },
        { label: "Reset the view", action: "reset" },
        { label: "Revisit Weather mast", action: "revisit" },
        { label: "Jump to Seed store", action: "jump", value: "seeds" },
      ],
      act: ui.acts((action, value) => {
        const camera = state.camera;
        let message;
        if (action === "filter") {
          if (typeof value !== "string") return;
          state.filter = value;
          message = `${THINGS.filter(t => t.name.toLowerCase().includes(value.trim().toLowerCase())).length} objects listed. Selection unchanged.`;
        } else if (action === "jump" || action === "select") {
          if (typeof value !== "string") return;
          const thing = find(value);
          if (!thing) message = "That object is no longer on the plan. Your selection and view are unchanged.";
          else {
            choose(value);
            if (action === "jump") state.camera = { x: thing.x, y: thing.y, zoom: Math.max(camera.zoom, 1.5) };
            message = `${thing.name} selected${action === "jump" ? " and centred" : ""}.`;
          }
        } else if (action === "zoom") {
          if (value?.to !== "in" && value?.to !== "out") return;
          const next = ZOOMS[clamp(ZOOMS.indexOf(camera.zoom) + (value.to === "in" ? 1 : -1), 0, ZOOMS.length - 1)];
          if (next === camera.zoom) message = `Already at the ${value.to === "in" ? "closest" : "widest"} view.`;
          else {
            const px = finite(value.x, value.y) ? value.x : camera.x, py = finite(value.x, value.y) ? value.y : camera.y, k = camera.zoom / next;
            state.camera = settle({ x: px + (camera.x - px) * k, y: py + (camera.y - py) * k, zoom: next });
            message = `View ${next * 100}%.`;
          }
        } else if (action === "pan") {
          if (!value || !finite(value.dx, value.dy)) return;
          state.camera = settle({ ...camera, x: camera.x + value.dx, y: camera.y + value.dy });
          message = "View moved. Objects stayed in place.";
        } else if (action === "fit" || action === "reset") {
          state.camera = { ...(action === "fit" ? ALL : HOME) };
          message = action === "fit" ? "All eight objects are in view. Selection unchanged." : "Starting view restored. Selection unchanged.";
        } else if (action === "revisit") {
          const last = trail.pop();
          if (!last) message = "No earlier object to revisit.";
          else {
            state.selected = last.id;
            state.camera = last.camera;
            message = `Back at ${find(last.id).name}, in the view you left.`;
          }
        } else return;
        render();
        if (action === "filter" && !value && ui.user()) search.focus();
        ui.say(message);
      }),
      snapshot: () => ({ ...state, camera: { ...state.camera }, trail: trail.map(t => t.id),
        objects: Object.fromEntries(THINGS.map(t => [t.id, [t.x, t.y]])) }),
    };
  });

  // ---------------------------------------------------------------- selection-align
  register("selection-align", ctx => {
    const ui = start(ctx, "align");
    const W = 480, H = 420, TOLERANCE = 8;
    const ITEMS = [
      { id: "invoice", name: "Invoice", x: 40, y: 40, w: 96, h: 56 }, { id: "photo", name: "Photo", x: 200, y: 36, w: 96, h: 72 },
      { id: "map", name: "Map", x: 340, y: 60, w: 96, h: 56 }, { id: "quote", name: "Quote", x: 60, y: 180, w: 120, h: 56 },
      { id: "sketch", name: "Sketch", x: 208, y: 190, w: 80, h: 80 }, { id: "caption", name: "Caption", x: 350, y: 330, w: 96, h: 48 },
    ];
    const IDS = ITEMS.map(i => i.id), item = id => ITEMS.find(i => i.id === id);
    const EDGES = { x: ["left", "centre", "right"], y: ["top", "middle", "bottom"] };
    const state = { selected: [], anchor: null, snap: true, moves: 0, cancelled: 0,
      objects: Object.fromEntries(ITEMS.map(i => [i.id, [i.x, i.y]])) };
    let pending = null, history = [], dragging = false;
    const order = ids => IDS.filter(id => ids.includes(id));
    const copy = objects => Object.fromEntries(Object.entries(objects).map(([id, at]) => [id, [...at]]));
    const hits = r => {
      const left = Math.min(r.x0, r.x1), right = Math.max(r.x0, r.x1), top = Math.min(r.y0, r.y1), bottom = Math.max(r.y0, r.y1);
      return ITEMS.filter(({ id, w, h: tall }) => {
        const [x, y] = state.objects[id];
        return Math.min(right, x + w) > Math.max(left, x) && Math.min(bottom, y + tall) > Math.max(top, y);
      }).map(i => i.id);
    };
    const picked = r => order([...(r.additive ? pending?.prior || state.selected : []), ...hits(r)]);
    function bounds(ids, objects) {
      const all = ids.map(id => [...objects[id], item(id).w, item(id).h]);
      const x = Math.min(...all.map(b => b[0])), y = Math.min(...all.map(b => b[1]));
      return { x, y, w: Math.max(...all.map(b => b[0] + b[2])) - x, h: Math.max(...all.map(b => b[1] + b[3])) - y };
    }
    // Closest edge wins. Equal distances fall back to object ID, then moving edge, then target edge.
    function nearest(axis, at, size, limit, ids, objects) {
      const found = [];
      for (const target of ITEMS) {
        if (ids.includes(target.id)) continue;
        const start = objects[target.id][axis === "x" ? 0 : 1], length = axis === "x" ? target.w : target.h;
        for (let m = 0; m < 3; m++) for (let t = 0; t < 3; t++) {
          const line = start + length * t / 2, shift = line - (at + size * m / 2);
          if (Math.abs(shift) <= TOLERANCE && at + shift >= 0 && at + shift <= limit - size) found.push({ id: target.id, m, t, line, shift });
        }
      }
      found.sort((a, b) => Math.abs(a.shift) - Math.abs(b.shift) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0) || a.m - b.m || a.t - b.t);
      return found[0] || null;
    }
    function plan(ids, origin, dx, dy, snapping) {
      const box = bounds(ids, origin), snap = { x: null, y: null };
      let x = clamp(box.x + dx, 0, W - box.w), y = clamp(box.y + dy, 0, H - box.h);
      if (snapping) {
        const sx = nearest("x", x, box.w, W, ids, origin), sy = nearest("y", y, box.h, H, ids, origin);
        const tell = (axis, hit) => hit && { id: hit.id, edge: EDGES[axis][hit.m], with: EDGES[axis][hit.t], at: hit.line, distance: Math.abs(hit.shift) };
        snap.x = tell("x", sx);
        snap.y = tell("y", sy);
        x += sx?.shift || 0;
        y += sy?.shift || 0;
      }
      const objects = copy(origin);
      for (const id of ids) objects[id] = [origin[id][0] + x - box.x, origin[id][1] + y - box.y];
      return { objects, snap };
    }
    const told = snap => ["x", "y"].filter(axis => snap[axis])
      .map(axis => `${snap[axis].edge} edge to ${item(snap[axis].id).name} ${snap[axis].with} edge at ${axis} ${snap[axis].at}`).join("; ");
    const additive = event => event.shiftKey || event.ctrlKey || event.metaKey;

    const checks = ITEMS.map(({ id, name }, index) => {
      const input = h("input", { type: "checkbox", on: {
        // A click event also covers Space. Rendering inside it sets the final checked state.
        click: event => event.shiftKey ? ui.go("extend", { from: state.anchor || id, to: id }) : ui.go("toggle", id),
        keydown(event) {
          const step = { ArrowDown: 1, ArrowUp: -1 }[event.key], next = checks[index + step];
          if (!step || event.ctrlKey || event.altKey || event.metaKey) return;
          event.preventDefault();
          if (!next) return;
          next.input.focus();
          if (event.shiftKey) ui.go("extend", { from: state.anchor || id, to: next.id });
        },
      } });
      return { id, input, at: h("span", { class: "soft" }), label: h("label", {}, input, name) };
    });
    const cards = ITEMS.map(({ id, name, w, h: tall }) => {
      const card = h("div", { class: "align-card", "data-card": id, text: name });
      card.style.width = `${w}px`;
      card.style.height = `${tall}px`;
      return [id, card];
    });
    const marquee = h("div", { class: "align-marquee", hidden: true });
    const guides = { x: h("div", { class: "align-guide", hidden: true }), y: h("div", { class: "align-guide", hidden: true }) };
    const sheet = h("div", { class: "align-doc", "aria-hidden": "true" }, ...cards.map(c => c[1]), ...(ctx.enhanced ? [marquee, guides.x, guides.y] : []));
    const board = h("div", { class: "align-board", role: "group", tabindex: 0, "aria-label": "Layout board",
      "aria-description": ctx.enhanced ? "Arrow keys nudge the selection. Use the object list to select." : "Scrollable picture of the layout." }, sheet);
    const xy = { x: h("input", { type: "number", step: 1 }), y: h("input", { type: "number", step: 1 }) };
    const snapBox = h("input", { type: "checkbox", on: { click: () => ui.go("snap", snapBox.checked) } });
    const apply = btn("Apply", () => ui.go("commit")), cancel = btn("Cancel", () => ui.go("cancel"));
    const undoButton = btn("Undo move", () => ui.go("undo"));
    const facts = h("p", { class: "facts" });
    const origin = () => bounds(state.selected, pending?.origin || state.objects);
    const preview = event => {
      event.preventDefault();
      if (!state.selected.length) return ui.go("move-to", { dx: 0, dy: 0 });
      const from = origin(), x = xy.x.valueAsNumber, y = xy.y.valueAsNumber;
      ui.go("move-to", { dx: finite(x) ? x - from.x : 0, dy: finite(y) ? y - from.y : 0 });
    };
    ui.box.append(h("div", { class: "align-grid" },
      h("div", { class: "stack" },
        h("fieldset", {}, h("legend", { text: "Objects" }), h("ul", { class: "align-list" }, ...checks.map(c => h("li", {}, c.label, c.at)))),
        h("p", { class: "soft", text: "Shift with the up or down arrow selects a range. Reverse to shrink it. Escape restores the previous selection." }),
        h("div", { class: "row" }, btn("Clear selection", () => ui.go("clear")))),
      h("div", { class: "stack" }, board, facts,
        h("form", { class: "row align-xy", novalidate: true, on: { submit: preview } },
          h("label", {}, "X", xy.x), h("label", {}, "Y", xy.y), h("button", { type: "submit", text: "Preview position" })),
        h("div", { class: "row" }, apply, cancel, undoButton),
        h("div", { class: "row", role: "group", "aria-label": "Nudge by one pixel" },
          ...[["←", "left", -1, 0], ["↑", "up", 0, -1], ["↓", "down", 0, 1], ["→", "right", 1, 0]]
            .map(([text, name, dx, dy]) => btn(text, () => ui.go("nudge", { dx, dy }), { "aria-label": `Nudge ${name}` }))),
        h("label", {}, snapBox, "Snap to nearby edges"),
        h("p", { class: "soft", text: ctx.enhanced ? "Drag across empty space to select, or drag an object to move it. Hold Shift to add. A rectangle must overlap an object, not just touch its edge."
          : "Preview a position, then apply or cancel it. Nudges use exact coordinates." }))));
    ui.box.addEventListener("keydown", event => {
      if (event.key === "Escape" && pending) { event.preventDefault(); ui.go("cancel"); }
    });

    function draw(objects, snap) {
      for (const [id, card] of cards) { card.style.left = `${objects[id][0]}px`; card.style.top = `${objects[id][1]}px`; }
      for (const axis of ["x", "y"]) {
        const line = guides[axis], hit = snap?.[axis];
        line.hidden = !hit;
        if (hit) Object.assign(line.style, axis === "x" ? { left: `${hit.at - 1}px`, top: "0", width: "2px", height: "100%" }
          : { top: `${hit.at - 1}px`, left: "0", height: "2px", width: "100%" });
      }
    }
    function drawRegion(r) {
      marquee.hidden = !r;
      if (r) Object.assign(marquee.style, { left: `${Math.min(r.x0, r.x1)}px`, top: `${Math.min(r.y0, r.y1)}px`,
        width: `${Math.abs(r.x1 - r.x0)}px`, height: `${Math.abs(r.y1 - r.y0)}px` });
    }
    function render() {
      for (const { id, input, at } of checks) {
        input.checked = state.selected.includes(id);
        put(at, { text: `x ${round(state.objects[id][0])}, y ${round(state.objects[id][1])}` });
      }
      for (const [id, card] of cards) put(card, { "data-on": String(state.selected.includes(id)) });
      const box = state.selected.length ? bounds(state.selected, state.objects) : null;
      for (const axis of ["x", "y"]) xy[axis].value = box ? round(box[axis]) : "";
      snapBox.checked = state.snap;
      put(apply, { "aria-disabled": pending ? null : "true" });
      put(cancel, { "aria-disabled": pending ? null : "true" });
      put(undoButton, { "aria-disabled": history.length ? null : "true" });
      const snapped = pending?.snap && told(pending.snap);
      put(facts, { text: !box ? "Nothing selected."
        : `${state.selected.length} selected at x ${round(box.x)}, y ${round(box.y)}.${pending?.mode === "move" ? ` Not applied. ${snapped ? `Snapped ${snapped}.` : "No snap."}` : ""}` });
      draw(state.objects, pending?.snap);
      drawRegion(pending?.region);
    }
    function reveal() {
      // Typed positions and nudges can leave the visible part of the board. A drag scrolls itself.
      if (dragging || !state.selected.length) return;
      const b = bounds(state.selected, state.objects);
      if (b.x < board.scrollLeft || b.x + b.w > board.scrollLeft + board.clientWidth) board.scrollLeft = b.x - 20;
      if (b.y < board.scrollTop || b.y + b.h > board.scrollTop + board.clientHeight) board.scrollTop = b.y - 20;
    }
    function restore() {
      state.selected = pending.prior;
      if (pending.origin) state.objects = pending.origin;
      pending = null;
    }

    if (ctx.enhanced) {
      const point = event => {
        const box = sheet.getBoundingClientRect();
        return { x: clamp(Math.round(event.clientX - box.left), 0, W), y: clamp(Math.round(event.clientY - box.top), 0, H) };
      };
      const region = (drag, event) => { const p = point(event); return { x0: drag.from.x, y0: drag.from.y, x1: p.x, y1: p.y, additive: drag.additive }; };
      const shift = (drag, event) => { const p = point(event); return { dx: p.x - drag.from.x, dy: p.y - drag.from.y, grab: drag.card, additive: drag.additive }; };
      const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
      const send = (drag, action, value) => { drag.sent = value; ui.go(action, value); };
      const drags = gesture(sheet, ctx.signal, {
        begin(event) {
          const card = event.target.closest("[data-card]")?.getAttribute("data-card") || null;
          // Touch scrolls the board. A selected object can still be dragged.
          if (event.pointerType === "touch" && !(card && state.selected.includes(card))) return null;
          return { card, from: point(event), additive: additive(event), moved: false, sent: null };
        },
        move(drag, event) {
          if (!drag.moved && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
          drag.moved = dragging = true;
          const view = board.getBoundingClientRect();
          const push = (at, low, high) => at < low + 18 ? -10 : at > high - 18 ? 10 : 0;
          board.scrollBy(push(event.clientX, view.left, view.right), push(event.clientY, view.top, view.bottom));
          // Repaint every move, but log only when the result a person would see changes.
          if (drag.card) {
            const value = shift(drag, event);
            if (!drag.sent) return send(drag, "move-to", value);
            if (!pending?.origin) return;
            const next = plan(state.selected, pending.origin, value.dx, value.dy, state.snap);
            if (same(next.snap, pending.snap)) draw(next.objects, next.snap);
            else send(drag, "move-to", value);
          } else {
            const value = region(drag, event);
            if (!drag.sent || !same(picked(value), state.selected)) send(drag, "region", value);
            else drawRegion(value);
          }
        },
        end(drag, event) {
          dragging = false;
          if (!drag.moved) { if (drag.card) ui.go("pick", { id: drag.card, additive: drag.additive }); return; }
          const value = drag.card ? shift(drag, event) : region(drag, event);
          if (!pending) return;
          if (!same(value, drag.sent)) ui.go(drag.card ? "move-to" : "region", value);
          ui.go("commit");
        },
        cancel: drag => { dragging = false; if (drag.sent) ui.go("cancel"); },
      });
      board.addEventListener("scroll", () => drags.refresh());
      board.addEventListener("keydown", event => {
        const size = event.shiftKey ? 10 : 1, by = { ArrowLeft: [-size, 0], ArrowRight: [size, 0], ArrowUp: [0, -size], ArrowDown: [0, size] }[event.key];
        if (!by || !state.selected.length || event.ctrlKey || event.altKey || event.metaKey) return;
        event.preventDefault();
        ui.go("nudge", { dx: by[0], dy: by[1] });
      });
    }
    render();

    const names = () => state.selected.length ? state.selected.map(id => item(id).name).join(", ") : "nothing";
    const where = () => { const b = bounds(state.selected, state.objects); return `x ${round(b.x)}, y ${round(b.y)}`; };
    return {
      steps: [
        { label: "Select the top left pair", action: "region", value: { x0: 10, y0: 10, x1: 210, y1: 110, additive: false } },
        { label: "Keep that selection", action: "commit" },
        { label: "Add another region", action: "region", value: { x0: 200, y0: 180, x1: 300, y1: 280, additive: true } },
        { label: "Cancel the addition", action: "cancel" },
        { label: "Select only Caption", action: "pick", value: { id: "caption", additive: false } },
        { label: "Move near competing edges", action: "move-to", value: { dx: -146, dy: 0 } },
        { label: "Cancel the move", action: "cancel" },
        { label: "Turn snapping off", action: "snap", value: false },
        { label: "Try the same position", action: "move-to", value: { dx: -146, dy: 0 } },
        { label: "Apply exact coordinates", action: "commit" },
        { label: "Undo the move", action: "undo" },
        { label: "Turn snapping on", action: "snap", value: true },
      ],
      act: ui.acts((action, value) => {
        const known = id => typeof id === "string" && IDS.includes(id);
        // A new action keeps a pending selection and discards an unapplied move.
        const leave = () => { if (pending?.origin) restore(); pending = null; };
        let message;
        if (action === "toggle" || action === "pick") {
          const id = action === "pick" ? value?.id : value;
          if (!known(id)) return;
          leave();
          const on = state.selected.includes(id);
          state.selected = action === "pick" && !value.additive ? [id] : order(on ? state.selected.filter(i => i !== id) : [...state.selected, id]);
          state.anchor = id;
          message = `Selected ${names()}.`;
        } else if (action === "extend") {
          if (!known(value?.from) || !known(value.to)) return;
          if (pending?.mode !== "range" || state.anchor !== value.from) { leave(); pending = { mode: "range", prior: state.selected }; }
          state.anchor = value.from;
          const [a, b] = [IDS.indexOf(value.from), IDS.indexOf(value.to)].sort((m, n) => m - n);
          state.selected = order([...pending.prior, ...IDS.slice(a, b + 1)]);
          message = `Selected ${names()}. Escape restores the previous selection.`;
        } else if (action === "region") {
          if (!value || !finite(value.x0, value.y0, value.x1, value.y1)) return;
          if (pending?.mode !== "region") { leave(); pending = { mode: "region", prior: state.selected }; }
          state.selected = picked(value);
          pending.region = { x0: value.x0, y0: value.y0, x1: value.x1, y1: value.y1 };
          message = `Rectangle covers ${hits(value).map(id => item(id).name).join(", ") || "nothing"}. Escape restores the previous selection.`;
        } else if (action === "clear") {
          leave();
          state.selected = [];
          message = "Selection cleared.";
        } else if (action === "snap") {
          if (typeof value !== "boolean") return;
          leave();
          state.snap = value;
          message = value ? `Snapping on, within ${TOLERANCE} pixels.` : "Snapping off. Positions are exact.";
        } else if (action === "move-to") {
          if (!value || !finite(value.dx, value.dy)) return;
          if (pending?.mode !== "move") {
            leave();
            const prior = state.selected;
            if (known(value.grab) && !prior.includes(value.grab)) state.selected = order([...(value.additive ? prior : []), value.grab]);
            if (state.selected.length) pending = { mode: "move", prior, origin: copy(state.objects) };
          }
          if (!state.selected.length) message = "Select an object before moving it.";
          else {
            const next = plan(state.selected, pending.origin, value.dx, value.dy, state.snap);
            state.objects = next.objects;
            pending.snap = next.snap;
            message = `${told(next.snap) ? `Snapped ${told(next.snap)}` : "No snap"}. Position ${where()}. Not applied.`;
          }
        } else if (action === "commit") {
          if (!pending) return;
          if (pending.origin) {
            if (JSON.stringify(pending.origin) !== JSON.stringify(state.objects)) { history.push(pending.origin); state.moves++; }
            message = `Applied at ${where()}.${told(pending.snap) ? ` Snapped ${told(pending.snap)}.` : ""}`;
          } else message = `Selected ${names()}.`;
          pending = null;
        } else if (action === "cancel") {
          if (!pending) return;
          message = pending.origin ? "Move cancelled. Every object is back in its original position." : "Selection cancelled. The previous selection is restored.";
          restore();
          state.cancelled++;
        } else if (action === "nudge") {
          if (!value || !finite(value.dx, value.dy)) return;
          leave();
          if (!state.selected.length) message = "Select an object before moving it.";
          else {
            const next = plan(state.selected, state.objects, value.dx, value.dy, false);
            if (JSON.stringify(next.objects) !== JSON.stringify(state.objects)) { history.push(state.objects); state.moves++; }
            state.objects = next.objects;
            message = `Moved to ${where()}. Snapping was not used.`;
          }
        } else if (action === "undo") {
          leave();
          const last = history.pop();
          if (last) state.objects = last;
          message = last ? "Last move undone. Selection unchanged." : "No move to undo.";
        } else return;
        render();
        if (action === "move-to" || action === "nudge" || action === "undo") reveal();
        ui.say(message);
      }),
      snapshot: () => ({ ...state, selected: [...state.selected], objects: copy(state.objects), history: history.length,
        pending: pending && { mode: pending.mode, prior: [...pending.prior], snap: pending.snap || null } }),
    };
  });
})();
