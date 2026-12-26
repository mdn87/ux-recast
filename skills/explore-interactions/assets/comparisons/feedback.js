// Feedback comparisons. Original UX Recast work, Apache-2.0.
// Each example keeps one state model for both sides. Only the presentation differs.
// Server replies and elapsed time arrive as named events, so every run can be replayed.
(() => {
  "use strict";

  const CSS = `
.fb { --ink: #1d2b2a; --soft: #4a5a57; --paper: #fbf6e8; --card: #fffdf6; --line: #74837f; --teal: #0b625d; --wash: #d5e8e1;
  color: var(--ink); background: var(--paper); font: 1rem/1.45 system-ui, sans-serif; box-sizing: border-box;
  max-width: 34rem; margin-inline: auto; padding: 16px; border-radius: 14px; overflow-wrap: anywhere; }
.fb *, .fb *::before { box-sizing: border-box; }
.fb [hidden] { display: none !important; }
.fb :is(p, ul, h3) { margin: 0; }
.fb ul { list-style: none; padding: 0; }
.fb h3 { font-size: 1rem; }
.fb.fb-stack, .fb .fb-stack { display: grid; gap: 12px; }
.fb .fb-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.fb button, .fb input, .fb select { font: inherit; color: inherit; min-height: 44px; border-radius: 10px; border: 1px solid var(--line); background: var(--card); margin: 0; }
.fb button { padding: 8px 14px; cursor: pointer; touch-action: manipulation; max-width: 100%; }
.fb button.fb-main { background: var(--teal); border-color: var(--teal); color: #fff; font-weight: 600; }
.fb button[aria-disabled=true] { cursor: default; }
.fb button.fb-main[aria-disabled=true] { background: var(--wash); color: var(--ink); border-color: var(--teal); }
.fb input:not([type=checkbox]), .fb select { padding: 8px 12px; width: 100%; }
.fb input[type=checkbox] { width: 24px; height: 24px; min-height: 0; accent-color: var(--teal); flex: none; }
.fb .fb-space { min-height: 44px; }
.fb label { display: grid; gap: 4px; }
.fb label.fb-check { display: inline-flex; gap: 10px; align-items: center; min-height: 44px; cursor: pointer; }
.fb :focus-visible { outline: 3px solid var(--teal); outline-offset: 3px; }
.fb .fb-status { min-height: 2.9em; font-weight: 600; }
.fb .fb-note, .fb .fb-ledger, .fb small { color: var(--soft); font-size: .875rem; }
.fb .fb-note { min-height: 1.45em; }
.fb .fb-ledger { border-top: 1px solid var(--line); padding-top: 8px; font-variant-numeric: tabular-nums; }
.fb fieldset { margin: 0; min-width: 0; padding: 8px 10px 10px; border: 1px dashed var(--line); border-radius: 10px; }
.fb legend { font-size: .875rem; color: var(--soft); padding-inline: 4px; }
.fb fieldset button { font-size: .875rem; padding-inline: 10px; }
.fb .fb-card { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 12px; }

.fb .fb-export { position: relative; width: 100%; min-height: 64px; display: grid; align-content: center; overflow: hidden; }
.fb.enhanced .fb-export[aria-disabled=true] { background: linear-gradient(to right, #9fd0c4 var(--part, 0%), var(--wash) var(--part, 0%)); }
.fb.enhanced .fb-export { transition: border-radius .2s; }
.fb.enhanced .fb-export[data-phase=pending] { border-radius: 32px; }
.fb .fb-export span + span { font-size: .875rem; font-weight: 400; font-variant-numeric: tabular-nums; }

.fb .fb-slot { height: 11.5rem; overflow: auto; }
.fb .fb-slot > p { height: 2.2rem; font-size: .875rem; color: var(--soft); }
.fb .fb-slot li { min-height: 2.6rem; display: flex; gap: 8px; align-items: center; justify-content: space-between; }
.fb .fb-slot li + li { border-top: 1px solid #d8d6c5; }
.fb .fb-bone::before, .fb .fb-bone::after { content: ""; height: .8rem; border-radius: 4px; background: #d6ddd3; width: 45%; }
.fb .fb-bone::after { width: 20%; }
.fb.enhanced .fb-loaded { animation: fb-settle .2s ease-out; }
@keyframes fb-settle { from { opacity: .35; } }

.fb.enhanced input[role=switch] { appearance: none; width: 64px; height: 36px; padding: 3px; border-radius: 18px; border: 2px solid var(--line); background: var(--card); transition: background .15s; cursor: pointer; }
.fb.enhanced input[role=switch]::before { content: ""; display: block; width: 26px; height: 26px; border-radius: 13px; background: var(--soft); transition: transform .24s cubic-bezier(.2,1.3,.4,1); }
.fb.enhanced input[role=switch]:checked { background: var(--teal); border-color: var(--teal); }
.fb.enhanced input[role=switch]:checked::before { transform: translateX(28px); background: #fff; }
.fb.enhanced label:active input[role=switch]::before { transform: translateX(2px) scale(1.16,.86); }
.fb.enhanced label:active input[role=switch]:checked::before { transform: translateX(26px) scale(1.16,.86); }

.fb button.fb-hold { width: 100%; min-height: 60px; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none;
  background: linear-gradient(#074540, #074540) left / 0 100% no-repeat var(--teal); }
.fb button.fb-hold[data-live] { animation: fb-fill 1s linear forwards; }
@keyframes fb-fill { to { background-size: 100% 100%; } }
.fb .fb-cue { visibility: hidden; font-weight: 600; }
.fb .fb-cue[data-live] { animation: fb-ready 1s steps(1) forwards !important; }
@keyframes fb-ready { from { visibility: hidden; } to { visibility: visible; } }

.fb .fb-tabs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); position: relative; border: 1px solid var(--line); border-radius: 12px; background: var(--card); }
.fb .fb-tabs button { border: 1px solid transparent; background: transparent; padding-inline: 4px; position: relative; }
.fb .fb-tabs [aria-selected=true] { font-weight: 700; text-decoration: underline; text-underline-offset: 4px; }
.fb.plain .fb-tabs [aria-selected=true] { background: var(--wash); border-color: var(--teal); }
.fb .fb-pill { position: absolute; inset-block: 0; width: calc(100% / 3); inset-inline-start: calc(var(--at) * 100% / 3); background: var(--wash); border: 2px solid var(--teal); border-radius: 11px; transition: inset-inline-start .26s cubic-bezier(.2,.8,.2,1); }

.fb .fb-find { min-height: 72px; display: flex; gap: 8px; align-items: end; }
.fb .fb-find label { flex: 1; min-width: 0; }
.fb.enhanced .fb-find label { transform-origin: left; animation: fb-open .2s ease-out; }
@keyframes fb-open { from { transform: scaleX(.4); opacity: .4; } }
.fb .fb-results { min-height: 9.5rem; }

.fb .fb-pull { padding: 18px; display: grid; justify-items: center; }
.fb button.fb-magnet { padding: 0; background: transparent; border: 1px dashed var(--line); border-radius: 12px; color: #fff; }
.fb .fb-face { display: block; pointer-events: none; padding: 14px 26px; border-radius: 11px; background: var(--teal); font-weight: 600; }
.fb.enhanced .fb-face { transform: translate(var(--x, 0px), var(--y, 0px)); transition: transform .18s ease-out; }
.fb .fb-magnet[aria-disabled=true] .fb-face { background: var(--wash); color: var(--ink); }

.fb .fb-heart { display: inline-flex; gap: 12px; align-items: center; min-height: 56px; }
.fb .fb-heart[aria-pressed=true] { background: var(--wash); border: 2px solid var(--teal); font-weight: 600; }
.fb .fb-heart svg { width: 34px; height: 32px; }
.fb .fb-liquid { transform: translateY(100%); transition: transform .4s cubic-bezier(.3,.1,.2,1); fill: #b3263e; }
.fb .fb-heart[aria-pressed=true] .fb-liquid { transform: none; }

.fb .fb-log li, .fb .fb-notices li { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between; padding: 8px 0; }
.fb .fb-log li + li { border-top: 1px solid #d8d6c5; }
.fb .fb-notices { display: grid; gap: 8px; }
.fb .fb-notices li { background: #1d2b2a; color: #fff; border: 1px solid transparent; border-radius: 10px; padding: 8px 12px; animation: fb-arrive .2s ease-out; }
.fb .fb-notices button { background: transparent; color: #fff; border-color: #b9cbc6; }
.fb .fb-notices :focus-visible { outline-color: #a8e6d8; outline-offset: 1px; }
@keyframes fb-arrive { from { transform: translateY(8px); opacity: .5; } }

@media (prefers-contrast: more) { .fb { --soft: #1d2b2a; --line: #1d2b2a; } .fb button, .fb input, .fb select { border-width: 2px; } }
@media (prefers-reduced-motion: reduce) {
  .fb *:not(.fb-cue), .fb *:not(.fb-cue)::before { animation: none !important; transition: none !important; }
  .fb .fb-face { transform: none !important; }
}
html[data-reduced=true] .fb *:not(.fb-cue), html[data-reduced=true] .fb *:not(.fb-cue)::before { animation: none !important; transition: none !important; }
html[data-reduced=true] .fb .fb-face { transform: none !important; }
@media (forced-colors: active) {
  .fb button, .fb .fb-tabs button { border: 1px solid ButtonText !important; }
  .fb .fb-tabs [aria-selected=true], .fb .fb-heart[aria-pressed=true] { border: 3px solid Highlight !important; }
  .fb.enhanced input[role=switch] { appearance: auto; } .fb.enhanced input[role=switch]::before { display: none; }
  .fb .fb-bone::before, .fb .fb-bone::after { border: 1px solid GrayText; }
  .fb :focus-visible { outline-color: Highlight; }
}`;

  let serial = 0;
  const uid = name => `fb-${name}-${++serial}`;
  const copy = value => JSON.parse(JSON.stringify(value));
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

  // Text always enters the page as a text node.
  function h(tag, attrs = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else if (value === true) node.setAttribute(key, "");
      else if (value != null && value !== false) node.setAttribute(key, value);
    }
    node.append(...kids);
    return node;
  }
  const button = (text, onclick, cls) => h("button", {type: "button", class: cls, onclick}, text);
  const setText = (node, text) => { if (node.textContent !== text) node.textContent = text; };
  const setFlag = (node, name, on) => on ? node.setAttribute(name, "true") : node.removeAttribute(name);
  const usable = node => Boolean(node && node.isConnected && !node.disabled && !node.closest("[hidden]"));
  const fixture = (legend, ...controls) => h("fieldset", {}, h("legend", {}, legend), h("div", {class: "fb-row"}, ...controls));

  // Update a list in place so a focused control inside it survives.
  function keyed(list, items, create, update) {
    const old = new Map([...list.children].map(node => [node.dataset.key, node]));
    items.forEach((item, index) => {
      const key = String(item.id);
      const node = old.get(key) || create(item);
      node.dataset.key = key;
      old.delete(key);
      update(node, item);
      if (list.children[index] !== node) list.insertBefore(node, list.children[index] || null);
    });
    old.forEach(node => node.remove());
  }

  function example(id, build) {
    register(id, ctx => {
      const box = h("div", {class: `fb ${ctx.enhanced ? "enhanced" : "plain"} fb-stack`});
      const statusLine = h("p", {class: "fb-status"});
      const noteLine = h("p", {class: "fb-note"});
      const ledger = h("p", {class: "fb-ledger"});
      let message = "", note = "", wanted = null;
      const ui = {
        box, statusLine, noteLine, ledger,
        busy: false,
        // One logical change gives one announcement. Replay restores the text silently.
        say(text) {
          message = text;
          if (!ctx.replaying()) ctx.report(text);
        },
        begin(text) { message = text; },
        note(text) { note = text; },
        focus(node) { wanted = node; },
      };
      const demo = build(ctx, ui);
      const style = h("style", {}, CSS);
      ctx.root.append(style, box);

      function render() {
        demo.render();
        setText(statusLine, message);
        setText(noteLine, note);
      }
      // A held key must not reach a control that appears under it.
      box.addEventListener("keydown", event => {
        if (event.repeat && (event.key === "Enter" || event.key === " ") && event.target.closest("button")) {
          event.preventDefault();
          if (demo.repeat) demo.repeat(event);
        }
      }, true);
      render();

      return {
        steps: demo.steps,
        act(action, value) {
          if (!Object.hasOwn(demo.actions, action)) return;
          const before = document.activeElement;
          const inside = box.contains(before) && document.hasFocus();
          ui.busy = true;
          wanted = null;
          note = "";
          try {
            demo.actions[action](value ?? null);
            render();
            // Move focus only for someone already working here, never from an outside control.
            if (inside && !ctx.replaying()) {
              const next = usable(wanted) ? wanted : usable(before) ? null : demo.home();
              if (next) next.focus({preventScroll: true});
            }
          } finally {
            ui.busy = false;
          }
        },
        snapshot: () => copy({...demo.snapshot(), message, lastEvent: note}),
      };
    });
  }

  example("button-to-progress", ({emit, enhanced}, ui) => {
    const s = {
      phase: "idle", attempt: 0, done: 0, total: null, format: "pdf",
      dispatches: 0, writes: [], cancels: 0, lookups: 0, ignored: 0, receipts: [], notice: false,
    };
    const labelId = uid("label"), detailId = uid("detail");
    const detail = h("span", {id: detailId});
    const plainProgress = h("p");
    const start = h("button", {
      type: "button", class: "fb-main fb-export", "aria-labelledby": labelId, "aria-describedby": detailId,
      onclick: event => emit("export", event.detail === 0 ? "keyboard" : "pointer"),
    }, h("span", {id: labelId}, "Export report"), detail);
    const format = h("select", {onchange: () => emit("format", format.value)},
      h("option", {value: "pdf"}, "PDF"), h("option", {value: "csv"}, "CSV"));
    const cancel = button("Cancel export", () => emit("cancel"));
    const check = button("Check export status", () => emit("reconcile"));
    const again = button("Start a new export", () => emit("again"));
    const dismiss = button("Dismiss notice", () => emit("dismiss"));
    const actions = h("div", {class: "fb-row fb-space"}, cancel, check, again, dismiss);
    const receipts = h("ul", {class: "fb-receipts"});
    const reply = (text, action, extra = {}) => button(text, () => emit(action, {attempt: s.attempt, ...extra}));
    ui.box.append(
      h("label", {}, "Format", format), start, ui.statusLine, plainProgress, actions,
      h("section", {class: "fb-card", "aria-label": "Receipts"}, h("h3", {}, "Receipts"), receipts),
      fixture("Simulated server replies",
        button("Report measured progress", () => emit("progress", {attempt: s.attempt, done: Math.min(8, s.done + 2), total: 8})),
        reply("Confirm success", "complete"), reply("Confirm cancellation", "cancelled"), reply("Reject request", "reject"),
        reply("Lose reply after write", "lose", {written: true}), reply("Lose reply before write", "lose", {written: false}),
        button("Late reply from previous attempt", () => emit("complete", {attempt: s.attempt - 1})),
        reply("Confirm delivery", "deliver"), reply("Confirm work resumed", "resume")),
      ui.noteLine, ui.ledger);
    ui.begin("Ready. Nothing has been sent.");

    const op = attempt => `export-${attempt}`;
    const active = () => s.phase === "pending" || s.phase === "cancelling";
    const from = value => value?.attempt ?? s.attempt;
    const current = value => from(value) === s.attempt && s.attempt > 0;
    const ignore = text => { s.ignored++; ui.note(text); };
    const stale = value => ignore(`Reply for ${op(from(value))} ignored. It no longer applies.`);
    const receipt = value => s.receipts.find(r => r.op === op(from(value)));
    function write() { if (!s.writes.includes(op(s.attempt))) s.writes.push(op(s.attempt)); }
    function send() {
      Object.assign(s, {phase: "pending", attempt: s.attempt + 1, done: 0, total: null, notice: false});
      s.dispatches++;
      ui.focus(start);
      ui.say(`Export requested as ${op(s.attempt)}. Waiting for the server.`);
    }
    function finish(text) {
      write();
      s.phase = "done";
      s.notice = true;
      s.receipts.push({op: op(s.attempt), stage: "submitted"});
      ui.say(text);
    }
    return {
      steps: [
        {label: "Press Export", action: "export", value: "keyboard"},
        {label: "Tap Export again at once", action: "export", value: "pointer"},
        {label: "Server measures 2 of 8", action: "progress", value: {attempt: 1, done: 2, total: 8}},
        {label: "Ask to cancel", action: "cancel"},
        {label: "Server confirms the cancellation", action: "cancelled", value: {attempt: 1}},
        {label: "Try again", action: "export", value: "keyboard"},
        {label: "Late success arrives for attempt 1", action: "complete", value: {attempt: 1}},
        {label: "Server rejects attempt 2", action: "reject", value: {attempt: 2}},
        {label: "Try a third time", action: "export", value: "keyboard"},
        {label: "Reply is lost after the write", action: "lose", value: {attempt: 3, written: true}},
        {label: "Check status before retrying", action: "reconcile"},
        {label: "Duplicate success arrives", action: "complete", value: {attempt: 3}},
        {label: "Delivery is confirmed", action: "deliver", value: {attempt: 3}},
        {label: "Work resumes", action: "resume", value: {attempt: 3}},
        {label: "Dismiss the notice", action: "dismiss"},
      ],
      actions: {
        export() {
          if (active()) ignore("Already in progress. No second request was sent.");
          else if (s.phase === "unknown") ignore("Check the first export before sending another.");
          else if (s.phase === "done") ignore("Already exported. Use Start a new export for another copy.");
          else send();
        },
        again() { s.phase === "done" ? send() : ignore("There is no finished export to follow."); },
        format(value) {
          if (active() || s.phase === "unknown") ignore("The format is fixed while a request is open.");
          else if (value === "pdf" || value === "csv") s.format = value;
        },
        progress(value) {
          const {done, total} = value || {};
          if (!current(value) || s.phase !== "pending") return stale(value);
          if (!(total > 0) || !(done > s.done) || done > total) return ignore("Progress ignored. It was older or not a valid measurement.");
          s.done = done;
          s.total = total;
        },
        cancel() {
          if (s.phase !== "pending") return ignore("There is no running export to cancel.");
          s.phase = "cancelling";
          s.cancels++;
          ui.say("Cancellation requested. Waiting for the server to confirm.");
        },
        cancelled(value) {
          if (!current(value) || s.phase !== "cancelling") return stale(value);
          s.phase = "cancelled";
          ui.say("Cancelled before anything was saved. You can export again.");
        },
        complete(value) {
          if (!current(value) || !(active() || s.phase === "unknown")) return stale(value);
          finish(s.phase === "cancelling"
            ? `Export finished before it could be cancelled. ${op(s.attempt)} was submitted.`
            : `Export submitted as ${op(s.attempt)}. Waiting for delivery.`);
        },
        reject(value) {
          if (!current(value) || !active()) return stale(value);
          s.phase = "failed";
          ui.say(`Not exported: storage is full. Your ${s.format.toUpperCase()} choice is kept. Free some space, then export again.`);
        },
        lose(value) {
          if (!current(value) || !active()) return stale(value);
          if (value?.written) write();
          s.phase = "unknown";
          ui.say("Connection lost. The export may have been saved. Check its status before sending again.");
        },
        reconcile() {
          if (s.phase !== "unknown") return ignore("There is no uncertain export to check.");
          s.lookups++;
          if (s.writes.includes(op(s.attempt))) return finish(`Found ${op(s.attempt)}. It was submitted once. Waiting for delivery.`);
          s.phase = "failed";
          ui.say(`${op(s.attempt)} was never saved and is now closed. It is safe to export again.`);
        },
        deliver(value) {
          const item = receipt(value);
          if (item?.stage !== "submitted") return ignore("Delivery message ignored. No submitted export is waiting for it.");
          item.stage = "delivered";
          ui.say(`${item.op} was delivered.`);
        },
        resume(value) {
          const item = receipt(value);
          if (item?.stage !== "delivered") return ignore("Resume message ignored. Delivery has not been newly confirmed.");
          item.stage = "resumed";
          ui.say(`Work resumed after ${item.op}.`);
        },
        dismiss() { s.notice = false; ui.begin("Notice dismissed. The receipt is still listed."); },
      },
      home: () => start,
      repeat: event => { if (event.target.closest("button") === start) emit("export", "key repeat"); },
      render() {
        const percent = s.total ? Math.round(s.done / s.total * 100) : null;
        const measured = percent === null ? "Waiting. Amount of work not known yet." : `${s.done} of ${s.total} sheets, ${percent}%`;
        const text = {
          idle: "", pending: measured, cancelling: "Cancelling, not confirmed", cancelled: "Cancelled",
          failed: "Not exported", unknown: "Result unknown", done: "Submitted",
        }[s.phase];
        // The enhanced side puts progress in the button. The plain side keeps the button steady.
        setText(detail, enhanced ? text : active() ? "Request in progress" : "");
        plainProgress.hidden = enhanced || s.phase !== "pending";
        setText(plainProgress, measured);
        start.dataset.phase = s.phase;
        start.style.setProperty("--part", `${s.phase === "pending" ? percent ?? 0 : 0}%`);
        setFlag(start, "aria-disabled", active() || s.phase === "unknown" || s.phase === "done");
        format.disabled = active() || s.phase === "unknown";
        format.value = s.format;
        cancel.hidden = s.phase !== "pending";
        check.hidden = s.phase !== "unknown";
        again.hidden = s.phase !== "done";
        dismiss.hidden = !s.notice;
        const names = {submitted: "Submitted, delivery not confirmed", delivered: "Delivered", resumed: "Delivered, work resumed"};
        keyed(receipts, s.receipts.length ? s.receipts.map(r => ({...r, id: r.op})) : [{id: "none"}],
          () => h("li"), (node, item) => setText(node, item.op ? `${item.op}: ${names[item.stage]}` : "None yet"));
        setText(ui.ledger, `Requests ${s.dispatches} · Saved exports ${s.writes.length} · Cancel requests ${s.cancels} · Status checks ${s.lookups} · Ignored events ${s.ignored}`);
      },
      snapshot: () => s,
    };
  });

  example("skeleton-handoff", ({emit, enhanced}, ui) => {
    const s = {phase: "idle", request: 0, latest: 0, shown: null, cache: null, online: true, note: "", dispatches: 0, ignored: 0};
    const source = h("p"), rows = h("ul");
    const slot = h("div", {class: "fb-card fb-slot", role: "region", "aria-label": "Today’s deliveries", tabindex: "0"}, source, rows);
    const refresh = button("Refresh deliveries", () => emit("load"), "fb-main");
    const noteField = h("input", {type: "text", autocomplete: "off", oninput: () => emit("note", noteField.value)});
    const offline = h("input", {type: "checkbox", onchange: () => emit("connection", offline.checked ? "offline" : "online")});
    ui.box.append(slot, ui.statusLine, h("div", {class: "fb-row"}, refresh), h("label", {}, "Note for the driver", noteField),
      fixture("Simulated connection",
        button("Answer current request", () => emit("reply", {request: s.latest || s.request})),
        button("Answer previous request", () => emit("reply", {request: s.request - 1})),
        button("Fail current request", () => emit("fail", {request: s.latest || s.request})),
        button("Load with an instant answer", () => emit("load", "instant")),
        button("Delete saved copy", () => emit("clear-cache")),
        h("label", {class: "fb-check"}, offline, "Offline")),
      ui.noteLine, ui.ledger);
    ui.begin("Deliveries have not been loaded.");

    const clock = version => `09:${String(10 + version * 5).padStart(2, "0")}`;
    const data = version => [["Oat loaves", 12], ["Rye rolls", 24 + version], ["Seed crackers", 8]];
    const stale = value => { s.ignored++; ui.note(`Answer to request ${value?.request ?? "?"} ignored. A newer choice replaced it.`); };
    const matches = value => s.phase === "waiting" && s.latest > 0 && (value?.request ?? s.latest) === s.latest;
    function fallBack(reason) {
      s.latest = 0;
      s.shown = s.cache;
      s.phase = s.cache ? "cached" : reason === "offline" ? "empty" : "failed";
      const why = reason === "offline" ? "You are offline." : "Deliveries could not be loaded.";
      ui.say(s.cache ? `${why} Showing the saved copy from ${clock(s.cache)}.`
        : reason === "offline" ? `${why} There is no saved copy. Reconnect, then refresh.` : `${why} Refresh to try again.`);
    }
    function answer() {
      s.shown = s.cache = s.latest;
      s.latest = 0;
      s.phase = "ready";
      ui.say(`Deliveries updated at ${clock(s.shown)}.`);
    }
    return {
      steps: [
        {label: "Load deliveries", action: "load"},
        {label: "Write a note while waiting", action: "note", value: "Ring bell"},
        {label: "Refresh again", action: "load"},
        {label: "Request 2 answers", action: "reply", value: {request: 2}},
        {label: "Late request 1 answers", action: "reply", value: {request: 1}},
        {label: "Go offline", action: "connection", value: "offline"},
        {label: "Refresh with a saved copy", action: "load"},
        {label: "Delete the saved copy", action: "clear-cache"},
        {label: "Refresh with nothing saved", action: "load"},
        {label: "Reconnect", action: "connection", value: "online"},
        {label: "Refresh again", action: "load"},
        {label: "The request fails", action: "fail", value: {request: 3}},
        {label: "Retry with an instant answer", action: "load", value: "instant"},
      ],
      actions: {
        load(value) {
          if (!s.online) return fallBack("offline");
          s.latest = ++s.request;
          s.dispatches++;
          if (value === "instant") return answer();
          s.phase = "waiting";
          ui.say("Loading deliveries. You can keep writing.");
        },
        reply(value) { matches(value) ? answer() : stale(value); },
        fail(value) { matches(value) ? fallBack("failed") : stale(value); },
        connection(value) {
          const online = value !== "offline";
          if (online === s.online) return;
          s.online = online;
          if (!online && s.phase === "waiting") fallBack("offline");
          else ui.say(online ? "Back online. Refresh when you are ready." : "Offline. Nothing on screen has changed.");
        },
        "clear-cache"() {
          s.cache = null;
          s.shown = null;
          if (s.phase !== "waiting") s.phase = "idle";
          ui.say("Saved copy deleted.");
        },
        note(value) { s.note = String(value ?? ""); },
      },
      home: () => refresh,
      render() {
        const waiting = s.phase === "waiting";
        slot.setAttribute("aria-busy", waiting);
        setText(source, s.shown
          ? waiting ? `Loading deliveries. Showing ${clock(s.shown)} meanwhile.`
            : s.phase === "cached" || !s.online ? `Saved copy from ${clock(s.shown)}. It may be out of date.` : `Updated ${clock(s.shown)}`
          : waiting ? "Loading deliveries…"
            : {empty: "Offline, with no saved copy", failed: "Could not load deliveries"}[s.phase] || "Nothing loaded yet");
        const list = s.shown ? data(s.shown).map(([name, count], i) => ({id: `${s.shown}-${i}`, name, count}))
          : waiting && enhanced ? [1, 2, 3].map(i => ({id: `bone-${i}`})) : [];
        keyed(rows, list,
          item => item.name ? h("li", {class: "fb-loaded"}, h("span"), h("strong")) : h("li", {class: "fb-bone", "aria-hidden": "true"}),
          (node, item) => { if (item.name) { setText(node.children[0], item.name); setText(node.children[1], String(item.count)); } });
        if (noteField.value !== s.note) noteField.value = s.note;
        offline.checked = !s.online;
        setText(ui.ledger, `Requests ${s.dispatches} · Ignored answers ${s.ignored} · Saved copy ${s.cache ? clock(s.cache) : "none"}`);
      },
      snapshot: () => s,
    };
  });

  example("toggle-squash", ({emit, enhanced}, ui) => {
    const s = {shown: false, confirmed: false, confirmedBy: 0, latest: 0, pending: false, rejected: null, saves: [], dispatches: 0, writes: 0, ignored: 0};
    const toggle = h("input", {type: "checkbox", role: enhanced ? "switch" : null, onchange: () => emit("set", toggle.checked)});
    const value = h("strong", {class: "fb-value"});
    const saved = h("small");
    const retry = button("", () => emit("retry"));
    ui.box.append(
      h("div", {class: "fb-row"}, h("label", {class: "fb-check"}, toggle, "Live updates"), value, saved),
      ui.statusLine, h("div", {class: "fb-row fb-space"}, retry),
      fixture("Simulated save replies",
        button("Accept latest save", () => emit("ok", s.latest)),
        button("Reject latest save", () => emit("fail", s.latest)),
        button("Accept previous save", () => emit("ok", s.latest - 1))),
      ui.noteLine, ui.ledger);
    ui.begin("Live updates are off.");

    const word = on => on ? "On" : "Off";
    const open = id => s.saves.find(save => save.id === (id ?? s.latest) && save.status === "sent");
    const ignore = text => { s.ignored++; ui.note(text); };
    function set(next) {
      if (next === s.shown) return ignore(`Already ${word(next).toLowerCase()}. Nothing was sent.`);
      s.shown = next;
      s.latest++;
      s.dispatches++;
      s.saves.push({id: s.latest, value: next, status: "sent"});
      s.pending = true;
      s.rejected = null;
      ui.say(`Live updates ${word(next).toLowerCase()}. Saving.`);
    }
    return {
      steps: [
        {label: "Turn on with Space", action: "set", value: true},
        {label: "Turn off with Space", action: "set", value: false},
        {label: "Second save is accepted", action: "ok", value: 2},
        {label: "First save answers late", action: "ok", value: 1},
        {label: "Turn on again", action: "set", value: true},
        {label: "Server rejects it", action: "fail", value: 3},
        {label: "Try On again", action: "retry"},
        {label: "Server accepts the retry", action: "ok", value: 4},
      ],
      actions: {
        set: next => set(next === true),
        retry() { s.rejected === null ? ignore("There is no rejected change to retry.") : (ui.focus(toggle), set(s.rejected)); },
        ok(id) {
          const save = open(id);
          if (!save || save.id < s.confirmedBy) return ignore("Older save reply ignored.");
          save.status = "saved";
          s.writes++;
          s.confirmed = save.value;
          s.confirmedBy = save.id;
          if (save.id === s.latest) {
            s.pending = false;
            ui.say(`Live updates ${word(save.value).toLowerCase()}. Saved.`);
          } else if (!s.pending) {
            s.shown = s.confirmed;
            s.rejected = null;
            ui.say(`Live updates ${word(s.shown).toLowerCase()}. An earlier save was confirmed.`);
          }
        },
        fail(id) {
          const save = open(id);
          if (!save) return ignore("Older save reply ignored.");
          save.status = "rejected";
          if (save.id !== s.latest) return ui.note("An earlier save was rejected. Your newer choice still stands.");
          s.pending = false;
          s.shown = s.confirmed;
          s.rejected = save.value === s.confirmed ? null : save.value;
          ui.say(`Could not save. Live updates are ${word(s.shown).toLowerCase()}, the last confirmed setting.`);
        },
      },
      home: () => toggle,
      render() {
        toggle.checked = s.shown;
        setText(value, word(s.shown));
        setText(saved, s.pending ? "Saving" : "Confirmed");
        retry.hidden = s.rejected === null;
        setText(retry, `Try ${word(s.rejected)} again`);
        setText(ui.ledger, `Requests ${s.dispatches} · Saved changes ${s.writes} · Last confirmed ${word(s.confirmed)} · Ignored events ${s.ignored}`);
      },
      snapshot: () => s,
    };
  });

  example("hold-to-confirm", ({emit, enhanced, signal}, ui) => {
    const HOLD = 1000;
    const s = {phase: "active", via: null, archives: 0, restores: 0, cancels: 0, ignored: 0};
    let press = null;
    const hold = button("Hold to archive", null, "fb-main fb-hold");
    const direct = button(enhanced ? "Archive without holding" : "Archive note", () => emit("begin", "review"), enhanced ? "" : "fb-main");
    const cue = h("p", {class: "fb-cue", "aria-hidden": "true"}, "Release now to archive");
    const hint = h("p", {}, "Hold for one second, then release. Slide away or press Escape to cancel.");
    const confirm = button("Archive now", () => emit("confirm"), "fb-main");
    const keep = button("Keep note", () => emit("cancel", "Keep note"));
    const review = h("div", {class: "fb-card fb-stack", role: "group", "aria-label": "Confirm archive"},
      h("p", {}, "Archive “Trail notes”? You can undo this."), h("div", {class: "fb-row"}, confirm, keep));
    const undo = button("Undo archive", () => emit("undo"), "fb-main");
    const place = h("p");
    const holding = h("div", {class: "fb-stack"}, hint, hold, cue);
    if (!enhanced) holding.hidden = true;
    ui.box.append(h("div", {class: "fb-card"}, h("h3", {}, "Trail notes"), place), holding,
      h("div", {class: "fb-row"}, direct, undo), review, ui.statusLine, ui.noteLine, ui.ledger);
    ui.begin("The note is active.");

    // The hold is judged on release from event timestamps. The fill is only a picture of it.
    function down(event, key) {
      if (press || s.phase === "archived") return;
      press = {at: event.timeStamp, key};
      // A replayed hold may have left a full bar. Restart the picture with the real press.
      for (const node of [hold, cue]) node.removeAttribute("data-live");
      void hold.offsetWidth;
      emit("begin", "hold");
    }
    function up(event) {
      const held = Math.max(0, Math.round(event.timeStamp - press.at));
      press = null;
      emit("release", held);
    }
    function drop(reason) {
      if (!press) return;
      press = null;
      emit("cancel", reason);
    }
    const isKey = event => event.key === " " || event.key === "Enter";
    hold.addEventListener("pointerdown", event => {
      if (!event.isPrimary || event.button !== 0) return;
      hold.setPointerCapture(event.pointerId);
      down(event, null);
    });
    hold.addEventListener("pointermove", event => {
      if (!press || press.key) return;
      const r = hold.getBoundingClientRect();
      if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) drop("Moved away");
    });
    hold.addEventListener("pointerup", event => { if (press && !press.key) up(event); });
    for (const type of ["pointercancel", "lostpointercapture", "blur"]) hold.addEventListener(type, () => drop("Interrupted"));
    hold.addEventListener("contextmenu", event => event.preventDefault());
    hold.addEventListener("keydown", event => {
      if (!isKey(event)) return;
      event.preventDefault();
      if (!event.repeat) down(event, event.key);
    });
    hold.addEventListener("keyup", event => {
      if (!isKey(event)) return;
      event.preventDefault();
      if (press?.key === event.key) up(event);
    });
    window.addEventListener("blur", () => drop("Window lost focus"), {signal});
    document.addEventListener("visibilitychange", () => { if (document.hidden) drop("Page hidden"); }, {signal});
    signal.addEventListener("abort", () => { press = null; });
    ui.box.addEventListener("keydown", event => {
      if (event.key !== "Escape" || s.phase !== "armed") return;
      event.preventDefault();
      press = null;
      emit("cancel", "Escape");
    });

    const ignore = text => { s.ignored++; ui.note(text); };
    const origin = () => enhanced && s.via === "hold" ? hold : direct;
    function cancel(reason) {
      ui.focus(origin());
      s.phase = "active";
      s.cancels++;
      ui.say(`${reason}. Nothing was archived.`);
    }
    function commit() {
      s.phase = "archived";
      s.archives++;
      ui.focus(undo);
      ui.say("Trail notes archived. You can undo this.");
    }
    return {
      steps: [
        {label: "Start holding", action: "begin", value: "hold"},
        {label: "Release early", action: "release", value: 320},
        {label: "Start holding again", action: "begin", value: "hold"},
        {label: "Cancel with Escape", action: "cancel", value: "Escape"},
        {label: "Choose the untimed route", action: "begin", value: "review"},
        {label: "Archive", action: "confirm"},
        {label: "Confirm a second time", action: "confirm"},
        {label: "Undo", action: "undo"},
        {label: "Hold once more", action: "begin", value: "hold"},
        {label: "Release after a full second", action: "release", value: 1100},
      ],
      actions: {
        begin(via) {
          if (s.phase === "archived") return ignore("Already archived.");
          s.phase = "armed";
          s.via = via === "hold" ? "hold" : "review";
          if (s.via === "review") ui.focus(keep);
          ui.say(s.via === "hold" ? "Archive started. Nothing has been archived yet." : "Confirm archiving Trail notes.");
        },
        release(held) {
          if (s.phase !== "armed" || s.via !== "hold") return ignore("There is no hold to release.");
          Number(held) >= HOLD ? commit() : cancel("Released early");
        },
        confirm() { s.phase === "armed" ? commit() : ignore(s.phase === "archived" ? "Already archived. Nothing happened twice." : "Start archiving first."); },
        cancel(reason) { s.phase === "armed" ? cancel(String(reason || "Cancelled")) : ignore("There is nothing to cancel."); },
        undo() {
          if (s.phase !== "archived") return ignore("There is no archive to undo.");
          s.phase = "active";
          s.restores++;
          ui.focus(origin());
          ui.say("Trail notes restored.");
        },
      },
      home: () => s.phase === "archived" ? undo : origin(),
      render() {
        const live = s.phase === "armed" && s.via === "hold";
        setText(place, s.phase === "archived" ? "In the archive" : "In your notes");
        holding.hidden = !enhanced || s.phase === "archived";
        hold.toggleAttribute("data-live", live);
        cue.toggleAttribute("data-live", live && Boolean(press));
        direct.hidden = s.phase === "archived";
        // A stepped or restored hold has nobody pressing, so offer the direct way to finish or cancel.
        review.hidden = s.phase !== "armed" || Boolean(press);
        undo.hidden = s.phase !== "archived";
        setText(ui.ledger, `Archived ${plural(s.archives, "time")} · Restored ${plural(s.restores, "time")} · Cancelled ${plural(s.cancels, "time")}`);
      },
      snapshot: () => s,
    };
  });

  example("tab-pill-glide", ({emit, enhanced}, ui) => {
    const views = [
      {id: "day", name: "Day", text: "2 visits today", rows: ["09:00 Orchard gate", "14:30 North pond"]},
      {id: "week", name: "Week", text: "7 visits this week", rows: ["Monday to Wednesday: 4", "Thursday to Sunday: 3"]},
      {id: "month", name: "Month", text: "26 visits this month", rows: ["First half: 12", "Second half: 14"]},
    ];
    const s = {selected: "day", previous: [], changes: 0, ignored: 0};
    const panelId = uid("panel");
    const tabs = views.map(view => h("button", {
      type: "button", role: "tab", id: uid("tab"), "aria-controls": panelId, onclick: () => emit("select", view.id),
    }, view.name));
    const pill = h("span", {class: "fb-pill", "aria-hidden": "true"});
    const heading = h("h3"), rows = h("ul");
    const panel = h("div", {class: "fb-card fb-stack", role: "tabpanel", id: panelId, tabindex: "0"}, heading, rows);
    const back = button("Previous view", () => emit("back"));
    const list = h("div", {class: "fb-tabs", role: "tablist", "aria-label": "Visit period"}, ...(enhanced ? [pill] : []), ...tabs);
    list.addEventListener("keydown", event => {
      const at = views.findIndex(view => view.id === s.selected);
      const rtl = getComputedStyle(list).direction === "rtl" ? -1 : 1;
      const next = {ArrowRight: at + rtl, ArrowLeft: at - rtl, Home: 0, End: views.length - 1}[event.key];
      if (next === undefined || event.ctrlKey || event.altKey || event.metaKey) return;
      event.preventDefault();
      emit("select", views[(next + views.length) % views.length].id);
    });
    ui.box.append(list, panel, h("div", {class: "fb-row"}, back), ui.statusLine, ui.noteLine, ui.ledger);
    ui.begin("Showing Day.");
    const ignore = text => { s.ignored++; ui.note(text); };
    const find = id => views.findIndex(view => view.id === id);
    function show(id) {
      s.selected = id;
      s.changes++;
      ui.say(`Showing ${views[find(id)].name}.`);
    }
    return {
      steps: [
        {label: "Arrow to Week", action: "select", value: "week"},
        {label: "Arrow to Month at once", action: "select", value: "month"},
        {label: "Return to the previous view", action: "back"},
        {label: "Choose Month directly", action: "select", value: "month"},
        {label: "Jump to Day", action: "select", value: "day"},
      ],
      actions: {
        select(id) {
          if (find(id) < 0) return ignore("That view is not available. The current view is unchanged.");
          if (tabs.includes(document.activeElement)) ui.focus(tabs[find(id)]);
          if (id === s.selected) return ignore("Already showing this view.");
          s.previous.push(s.selected);
          show(id);
        },
        back() { s.previous.length ? show(s.previous.pop()) : ignore("There is no earlier view."); },
      },
      home: () => tabs[find(s.selected)],
      render() {
        const at = find(s.selected);
        tabs.forEach((tab, i) => {
          tab.setAttribute("aria-selected", i === at);
          tab.tabIndex = i === at ? 0 : -1;
        });
        pill.style.setProperty("--at", at);
        panel.setAttribute("aria-labelledby", tabs[at].id);
        setText(heading, views[at].text);
        rows.replaceChildren(...views[at].rows.map(text => h("li", {}, text)));
        setFlag(back, "aria-disabled", !s.previous.length);
        setText(ui.ledger, `View changes ${s.changes} · Earlier views ${s.previous.length}`);
      },
      snapshot: () => s,
    };
  });

  example("search-expand", ({emit, enhanced}, ui) => {
    const notes = ["Tea order", "Team lunch", "Trail map", "Seed list", "Garden plan", "Boat repair"];
    const s = {open: false, query: "", changes: 0};
    let composing = false;
    const input = h("input", {type: "search", autocomplete: "off"});
    const field = h("label", {}, "Search notes", input);
    const open = button("Search", () => emit("open"), "fb-main");
    const close = button("Close", () => emit("close"));
    open.setAttribute("aria-expanded", "false");
    const clear = button("Clear filter", () => emit("clear"));
    const active = h("p"), list = h("ul", {class: "fb-results"});
    const find = h("div", {class: "fb-find"}, open, field, close);
    const push = () => { if (!composing && input.value !== s.query) emit("query", input.value); };
    input.addEventListener("input", push);
    input.addEventListener("compositionstart", () => { composing = true; });
    input.addEventListener("compositionend", () => { composing = false; push(); });
    find.addEventListener("keydown", event => {
      if (event.key !== "Escape" || event.isComposing) return;
      event.preventDefault();
      if (s.open) emit("close");
    });
    ui.box.append(find, h("div", {class: "fb-row fb-space"}, active, clear), list, ui.statusLine, ui.noteLine, ui.ledger);
    const matches = () => {
      const words = s.query.trim().toLocaleLowerCase("en");
      return notes.filter(note => note.toLocaleLowerCase("en").includes(words));
    };
    const live = () => Boolean(s.query.trim());
    const summary = () => {
      const found = matches().length;
      if (!live()) return `All ${notes.length} notes shown.`;
      return found ? `${found} of ${notes.length} notes match “${s.query.trim()}”.` : `No notes match “${s.query.trim()}”. Clear the filter to see all notes.`;
    };
    ui.begin(summary());
    const home = () => !enhanced || s.open ? input : open;
    return {
      steps: [
        {label: "Open search", action: "open"},
        {label: "Search for tea", action: "query", value: "tea"},
        {label: "Close the field, keep the filter", action: "close"},
        {label: "Open search again", action: "open"},
        {label: "Search for something missing", action: "query", value: "zebra"},
        {label: "Clear the filter", action: "clear"},
        {label: "Search for map", action: "query", value: "map"},
      ],
      actions: {
        open() { s.open = true; ui.focus(input); },
        close() {
          s.open = false;
          ui.focus(home());
          if (live()) ui.say(`Search closed. The filter is still on. ${summary()}`);
        },
        query(value) {
          s.query = String(value ?? "");
          s.open = true;
          s.changes++;
          ui.say(summary());
        },
        clear() {
          if (!s.query) return ui.note("There is no filter to clear.");
          s.query = "";
          s.changes++;
          ui.focus(home());
          ui.say(`Filter cleared. ${summary()}`);
        },
      },
      home,
      render() {
        open.hidden = !enhanced || s.open;
        open.setAttribute("aria-expanded", s.open);
        field.hidden = enhanced && !s.open;
        close.hidden = !enhanced || !s.open;
        if (input.value !== s.query) input.value = s.query;
        clear.hidden = !s.query;
        setText(active, live() ? `Filter on: “${s.query.trim()}”` : "No filter");
        const found = matches();
        keyed(list, found.map(name => ({id: name})), item => h("li", {}, item.id), () => {});
        setText(ui.ledger, `Notes shown ${found.length} of ${notes.length} · Filter changes ${s.changes}`);
      },
      snapshot: () => ({...s, matches: matches()}),
    };
  });

  example("magnetic-button", ({emit, enhanced, reduced}, ui) => {
    const LIMIT = 3, REACH = 7;
    const s = {slots: 0, pointer: "away", changes: 0, ignored: 0};
    const face = h("span", {class: "fb-face"}, "Add visit slot");
    const add = h("button", {type: "button", class: "fb-magnet", onclick: () => emit("add")}, face);
    const remove = button("Remove last slot", () => emit("remove"));
    const pull = h("div", {class: "fb-pull"}, add);
    const slots = h("ul", {class: "fb-card"});
    ui.box.append(pull, h("p", {}, enhanced
      ? "The dashed edge is the real target. It stays still while the face leans."
      : "The dashed edge is the real target. Nothing moves."),
      slots, h("div", {class: "fb-row"}, remove), ui.statusLine, ui.noteLine, ui.ledger);
    ui.begin("No slots yet.");

    // Decoration only. Pointer travel is never an action and never enters the history.
    const clamp = n => Math.max(-1, Math.min(1, Number(n) || 0));
    function lean(x, y) {
      if (!enhanced) return;
      const still = reduced();
      face.style.setProperty("--x", `${still ? 0 : clamp(x) * REACH}px`);
      face.style.setProperty("--y", `${still ? 0 : clamp(y) * REACH}px`);
    }
    pull.addEventListener("pointermove", event => {
      if (event.pointerType !== "mouse") return;
      const r = add.getBoundingClientRect();
      lean((event.clientX - r.left - r.width / 2) / (r.width / 2), (event.clientY - r.top - r.height / 2) / (r.height / 2));
    });
    for (const type of ["pointerleave", "pointercancel"]) pull.addEventListener(type, () => lean(0, 0));
    return {
      steps: [
        {label: "Pointer nears the right edge", action: "approach", value: [1, -0.5]},
        {label: "Add a slot", action: "add"},
        {label: "Pointer leaves", action: "leave"},
        {label: "Add with the keyboard", action: "add"},
        {label: "Remove the last slot", action: "remove"},
        {label: "Add it again", action: "add"},
      ],
      actions: {
        approach(value) { s.pointer = "near"; lean(value?.[0], value?.[1]); },
        leave() { s.pointer = "away"; lean(0, 0); },
        add() {
          if (s.slots === LIMIT) { s.ignored++; return ui.note(`All ${LIMIT} slots are used. Remove one to add another.`); }
          s.slots++;
          s.changes++;
          ui.say(`Slot ${s.slots} added.`);
        },
        remove() {
          if (!s.slots) { s.ignored++; return ui.note("There is no slot to remove."); }
          ui.say(`Slot ${s.slots} removed.`);
          s.slots--;
          s.changes++;
        },
      },
      home: () => add,
      render() {
        setFlag(add, "aria-disabled", s.slots === LIMIT);
        setFlag(remove, "aria-disabled", !s.slots);
        const names = ["Saturday 10:00", "Saturday 11:00", "Saturday 12:00"].slice(0, s.slots);
        slots.replaceChildren(...(names.length ? names : ["No visit slots"]).map(text => h("li", {}, text)));
        setText(ui.ledger, `Slots ${s.slots} of ${LIMIT} · Changes ${s.changes}`);
      },
      snapshot: () => s,
    };
  });

  example("liquid-heart", ({emit, enhanced}, ui) => {
    const s = {saved: false, history: [], changes: 0, ignored: 0};
    const NS = "http://www.w3.org/2000/svg";
    const shape = "M17 30C13 27 2 20 2 11C2 2 12 0 17 7C22 0 32 2 32 11C32 20 21 27 17 30Z";
    function draw(tag, attrs, ...kids) {
      const node = document.createElementNS(NS, tag);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      node.append(...kids);
      return node;
    }
    const clipId = uid("heart");
    const icon = () => draw("svg", {viewBox: "0 0 34 32", "aria-hidden": "true", focusable: "false"},
      draw("defs", {}, draw("clipPath", {id: clipId}, draw("path", {d: shape}))),
      draw("g", {"clip-path": `url(#${clipId})`}, draw("path", {class: "fb-liquid", d: "M0 1Q8 -2 17 1T34 1V33H0Z"})),
      draw("path", {d: shape, fill: "none", stroke: "currentColor", "stroke-width": "2.5", "stroke-linejoin": "round"}));
    const heart = h("button", {type: "button", class: "fb-heart", onclick: () => emit("set", !s.saved)},
      ...(enhanced ? [icon()] : []), h("span", {}, "Favorite"));
    const state = h("strong");
    const undo = button("Undo last change", () => emit("undo"));
    const list = h("p", {class: "fb-list"});
    ui.box.append(h("h3", {}, "Fern Trail, 4 km loop"), h("div", {class: "fb-row"}, heart, state),
      h("section", {class: "fb-card", "aria-label": "Your favorites"}, h("h3", {}, "Your favorites"), list),
      h("div", {class: "fb-row"}, undo), ui.statusLine, ui.noteLine, ui.ledger);
    ui.begin("Not a favorite.");
    function set(next) {
      s.saved = next;
      s.changes++;
      ui.say(next ? "Fern Trail added to favorites." : "Fern Trail removed from favorites.");
    }
    const ignore = text => { s.ignored++; ui.note(text); };
    return {
      steps: [
        {label: "Add to favorites", action: "set", value: true},
        {label: "Reverse at once", action: "set", value: false},
        {label: "Reverse again", action: "set", value: true},
        {label: "Repeat the same choice", action: "set", value: true},
        {label: "Undo the last change", action: "undo"},
        {label: "Add it again", action: "set", value: true},
      ],
      actions: {
        set(value) {
          const next = value === true;
          if (next === s.saved) return ignore("Already set. Nothing changed.");
          s.history.push(s.saved);
          set(next);
        },
        undo() { s.history.length ? set(s.history.pop()) : ignore("There is no change to undo."); },
      },
      home: () => heart,
      render() {
        heart.setAttribute("aria-pressed", s.saved);
        setText(state, s.saved ? "In favorites" : "Not in favorites");
        setText(list, s.saved ? "Fern Trail" : "Empty");
        setFlag(undo, "aria-disabled", !s.history.length);
        setText(ui.ledger, `Changes ${s.changes} · Repeats ignored ${s.ignored}`);
      },
      snapshot: () => s,
    };
  });

  example("recover-notice", ({emit, enhanced}, ui) => {
    const names = {notes: "Field notes", sketch: "Pond sketch"};
    const s = {archived: [], log: [], notices: [], paused: false, focused: null, clock: 0, dispatches: 0, writes: 0, ignored: 0};
    const left = {};
    const items = h("ul", {class: "fb-log fb-items"});
    const log = h("ul", {class: "fb-log"});
    const logTitle = h("h3", {tabindex: "-1"}, "Activity log");
    const notices = h("ul", {class: "fb-notices", "aria-label": "Recent notices"});
    const pause = button("Pause notices", () => emit("pause", !(s.paused || s.focused)));
    pause.hidden = !enhanced;
    notices.addEventListener("focusin", event => {
      const id = Number(event.target.closest("li").dataset.key);
      if (!ui.busy && s.focused !== id) emit("focus-notice", id);
    });
    notices.addEventListener("focusout", event => {
      if (!ui.busy && s.focused && !notices.contains(event.relatedTarget)) emit("focus-notice", null);
    });
    const save = button("Save draft", () => emit("save"), "fb-main");
    ui.box.append(h("div", {class: "fb-row"}, save, button("Upload photo", () => emit("fail"))),
      h("section", {class: "fb-card", "aria-label": "Notes"}, items),
      ui.statusLine,
      h("section", {class: "fb-card", "aria-label": "Activity"}, logTitle, log),
      ...(enhanced ? [notices] : []),
      fixture("Simulated clock", button("Pass 5 seconds", () => emit("tick", 5)), pause),
      ui.noteLine, ui.ledger);
    ui.begin("Nothing to recover.");

    const entry = id => s.log.find(item => item.id === id);
    const newest = kind => [...s.log].reverse().find(item => item.kind === kind && item.status === "open");
    const ignore = text => { s.ignored++; ui.note(text); };
    function close(id) {
      s.notices = s.notices.filter(n => n !== id);
      if (s.focused === id) s.focused = null;
    }
    function notify(id, seconds) {
      left[id] = seconds;
      if (!s.notices.includes(id)) s.notices.push(id);
      // Keep three. A failure stays until it is resolved or dismissed.
      if (s.notices.length > 3) {
        const oldest = s.notices.find(n => left[n] !== null && n !== id && n !== s.focused);
        if (oldest) close(oldest);
      }
    }
    function add(kind, extra = {}) {
      const item = {id: s.log.length + 1, kind, count: 1, status: "open", ...extra};
      s.log.push(item);
      return item;
    }
    function send() { s.dispatches++; s.writes++; }
    const title = item => ({
      saved: "Draft saved", failure: item.status === "resolved" ? "Photo uploaded after retry" : "Photo upload failed",
      archive: item.status === "undone" ? `${names[item.item]} restored` : `${names[item.item]} archived`,
    })[item.kind];
    const counted = item => title(item) + (item.count > 1 ? ` (${item.count} times)` : "");
    // The recovery control is the same in the log and in a notice.
    function recovery(id) {
      const item = entry(id);
      if (item.kind === "saved") return null;
      const node = button(item.kind === "failure" ? "Retry" : "Undo", () => emit(item.kind === "failure" ? "retry" : "undo", id));
      node.setAttribute("aria-label", item.kind === "failure" ? "Retry photo upload" : `Undo archive of ${names[item.item]}`);
      return node;
    }
    return {
      steps: [
        {label: "Save the draft", action: "save"},
        {label: "Save it again", action: "save"},
        {label: "Photo upload fails", action: "fail"},
        {label: "Archive Field notes", action: "archive", value: "notes"},
        {label: "Pause notices", action: "pause", value: true},
        {label: "Ten seconds pass", action: "tick", value: 10},
        {label: "Resume notices", action: "pause", value: false},
        {label: "Ten more seconds pass", action: "tick", value: 10},
        {label: "Undo from the log", action: "undo", value: 3},
        {label: "Dismiss the failure notice", action: "dismiss", value: 2},
        {label: "Retry the upload from the log", action: "retry", value: 2},
        {label: "Retry it again", action: "retry", value: 2},
      ],
      actions: {
        save() {
          send();
          const last = s.log.at(-1);
          const same = last?.kind === "saved" ? last : null;
          if (same) same.count++;
          const item = same || add("saved");
          if (!same) ui.say("Draft saved.");
          notify(item.id, 5);
        },
        fail() {
          s.dispatches++;
          const same = newest("failure");
          if (same) same.count++;
          const item = same || add("failure");
          if (!same) ui.say("Photo upload failed. Nothing was sent. Retry from the log at any time.");
          notify(item.id, null);
        },
        retry(id) {
          const item = id === null ? newest("failure") : entry(id);
          if (item?.kind !== "failure" || item.status !== "open") return ignore("That upload is already resolved.");
          send();
          item.status = "resolved";
          close(item.id);
          ui.say("Photo uploaded.");
        },
        archive(key) {
          if (!Object.hasOwn(names, key) || s.archived.includes(key)) return ignore("That note is not available to archive.");
          send();
          s.archived.push(key);
          notify(add("archive", {item: key}).id, 10);
          ui.say(`${names[key]} archived. Undo is in the log.`);
        },
        undo(id) {
          const item = id === null ? newest("archive") : entry(id);
          if (item?.kind !== "archive" || item.status !== "open") return ignore("That archive was already undone.");
          send();
          s.archived = s.archived.filter(key => key !== item.item);
          item.status = "undone";
          close(item.id);
          ui.say(`${names[item.item]} restored.`);
        },
        dismiss(id) {
          if (!s.notices.includes(id)) return ignore("That notice is already closed.");
          close(id);
          ui.note("Notice closed. Its log entry remains.");
        },
        pause(on) {
          s.paused = on === true;
          if (!s.paused) s.focused = null;
        },
        "focus-notice"(id) { s.focused = s.notices.includes(id) ? id : null; },
        tick(seconds) {
          const passed = Math.max(0, Number(seconds) || 0);
          s.clock += passed;
          if (s.paused || s.focused) return ui.note("Time passed. Notices are paused.");
          for (const id of [...s.notices]) {
            if (left[id] === null) continue;
            left[id] -= passed;
            if (left[id] <= 0) close(id);
          }
        },
      },
      home: () => logTitle,
      render() {
        keyed(items, Object.keys(names).map(id => ({id})),
          item => h("li", {}, h("span"), button("Archive", () => emit("archive", item.id))),
          (node, item) => {
            const gone = s.archived.includes(item.id);
            setText(node.children[0], `${names[item.id]}${gone ? ", archived" : ""}`);
            node.children[1].hidden = gone;
            node.children[1].setAttribute("aria-label", `Archive ${names[item.id]}`);
          });
        const create = (item, inNotice) => {
          const act = recovery(item.id);
          const row = h("div", {class: "fb-row"}, ...(act ? [act] : []));
          if (inNotice) row.append(h("button", {
            type: "button", "aria-label": `Dismiss: ${title(item)}`, onclick: () => emit("dismiss", item.id),
          }, "Dismiss"));
          return h("li", {}, h("span"), row);
        };
        keyed(log, s.log.length ? s.log : [{id: "none"}],
          item => item.kind ? create(item, false) : h("li", {}, "Nothing yet"),
          (node, item) => {
            if (!item.kind) return;
            setText(node.children[0], counted(item));
            const act = node.children[1].firstElementChild;
            if (act) act.hidden = item.status !== "open";
          });
        if (enhanced) keyed(notices, s.notices.map(entry), item => create(item, true), (node, item) => setText(node.children[0], counted(item)));
        setText(pause, s.paused || s.focused ? "Resume notices" : "Pause notices");
        setText(ui.ledger, `Requests ${s.dispatches} · Completed changes ${s.writes} · Clock ${s.clock} s · Ignored events ${s.ignored}`);
      },
      snapshot: () => ({...s, left}),
    };
  });
})();
