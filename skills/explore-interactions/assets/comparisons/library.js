(() => {
  "use strict";
  const q = id => document.getElementById(id);
  const {catalog, frame, surface, variant} = JSON.parse(q("data").textContent);
  const entries = catalog.entries;
  const titles = {comparison:"Comparison", guide:"Guide", caution:"Caution"};
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  let current, side, buttons = [], player, run, timer, playing = false;
  let past = [], future = [], steps = [], ready = false, waiting = false;

  const text = value => value && typeof value === "object" ? JSON.stringify(value, null, 2) : String(value ?? "");
  function node(tag, contents) {
    const el = document.createElement(tag);
    if (contents !== undefined) el.textContent = text(contents);
    return el;
  }
  const pretty = key => key.replaceAll("_"," ").replace(/^[a-z]/, c => c.toUpperCase());
  function fact(key, value) {
    const line = node("div"), head = node("div", key);
    head.className = "family";
    line.append(head, node("p", Array.isArray(value) ? value.join(" · ") : value));
    return line;
  }
  function describe(row) {
    if (!row || typeof row !== "object") return node("p", row);
    const dl = node("dl");
    for (const [key, value] of Object.entries(row)) dl.append(node("dt", pretty(key)+" "), node("dd", value));
    return dl;
  }
  function send(type, detail = {}) {
    player?.contentWindow?.postMessage({type, run, ...detail}, "*");
  }
  let deadline, failure = "", guided = true, selectedSurface;
  function monitor() {
    clearTimeout(deadline);
    deadline = setTimeout(() => {
      if (!player || (ready && !waiting)) return;
      failure = "Example stopped responding. Reset to start again.";
      waiting = false;
      ready = false;
      run = null;
      player.remove();
      player = null;
      pause();
    },5000);
  }
  function nextEvent() {
    return future[0] || (guided && steps[past.length]);
  }
  function availability(id, disabled) {
    const button = q(id);
    // Native disabling drops focus. Keep the keyboard anchor through the last event.
    button.setAttribute("aria-disabled", String(disabled));
    button.disabled = disabled && document.activeElement !== button;
  }
  function labels() {
    const next = nextEvent();
    q("play").textContent = playing ? "Pause" : "Play";
    availability("play", !ready || (!next && !playing));
    availability("step", !ready || !next);
    q("step").setAttribute("aria-busy", String(waiting));
    q("replay").disabled = !past.length && !future.length;
    q("stepCount").textContent = past.length+" / "+(guided ? steps.length : past.length+future.length);
    q("next").textContent = failure || (!ready ? "Loading example…" : next
        ? "Next · " + (next.label || pretty(next.action)) : guided
        ? "Sequence complete. Try another action or reset." : "Manual path. Continue in the example or reset.");
  }
  function pause() {
    clearTimeout(timer);
    playing = false;
    labels();
  }
  function schedule() {
    clearTimeout(timer);
    labels();
    if (playing && ready && !waiting) {
      if (nextEvent()) timer = setTimeout(advance, 1200);
      else pause();
    }
  }
  function advance() {
    const event = nextEvent();
    if (!ready || waiting || !event) return;
    waiting = true;
    monitor();
    labels();
    send("step", {event});
  }
  function validEvent(e) {
    return e && typeof e.action === "string" && e.action.length > 0 && e.action.length <= 120;
  }
  window.addEventListener("message", ({source, data}) => {
    if (!player || source !== player.contentWindow || !data || data.run !== run) return;
    if (data.type === "height" && ready && Number.isFinite(data.pixels)) {
      player.style.height = Math.min(900, Math.max(180, data.pixels + 3))+"px";
      return;
    }
    if (data.type === "ready" && !ready && Array.isArray(data.steps) && data.steps.every(validEvent)) {
      steps = data.steps;
      ready = true;
    } else if (data.type === "state" && ready && validEvent(data.event)) {
      const expected = nextEvent();
      const matches = expected && expected.action === data.event.action &&
          JSON.stringify(expected.value ?? null) === JSON.stringify(data.event.value ?? null);
      if (matches && waiting && future.length) {
        future.shift();
        if (!future.length) playing = false;
      } else if (!matches || !waiting) {
        future = [];
        if (!matches) guided = false;
        pause();
      }
      waiting = false;
      const event = {...data.event, label:matches ? expected.label : pretty(data.event.action)};
      past.push(event);
      const detail = typeof data.status === "string" && data.status ? " · "+data.status : "";
      q("events").append(node("li", (event.label || event.action)+detail));
    } else return;
    clearTimeout(deadline);
    q("snapshot").textContent = text(data.snapshot);
    schedule();
  });
  function unmount() {
    clearTimeout(deadline);
    pause();
    ready = false;
    waiting = false;
    steps = [];
    failure = "";
    player = null;
    q("host").replaceChildren();
  }
  function mount(name, auto = false) {
    unmount();
    side = name;
    run = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-");
    playing = auto;
    for (const id of ["plain","enhanced"]) q(id).setAttribute("aria-pressed", String(id === name));
    q("side").hidden = !variant;
    q("side").textContent = pretty(side);
    player = node("iframe");
    player.id = "preview";
    player.setAttribute("sandbox", "allow-scripts");
    player.title = current.title+" · "+pretty(side);
    const token = run;
    player.addEventListener("load", () => {
      if (run === token) send("start", {id:current.exerciseKey, history:past, variant:side, reduced:q("reduce").checked});
    });
    player.srcdoc = frame;
    q("host").append(player);
    monitor();
    labels();
  }
  function reset(replay) {
    if (!replay) guided = true;
    future = replay ? [...past, ...future] : [];
    past = [];
    q("events").replaceChildren();
    q("snapshot").textContent = "";
    mount(side, replay);
  }
  function link() {
    if (!current) return;
    const fragment = variant ? current.exercise :
      current.id+"/"+side+(current.exercise ? "/"+current.exercise : "");
    const hash = fragment ? "#"+fragment : "";
    if (location.hash !== hash) history.replaceState(null, "", location.href.split("#")[0]+hash);
  }
  for (const name of ["plain", "enhanced"]) q(name).onclick = () => {
    if (name !== side) {mount(name); link();}
  };
  q("play").onclick = () => {
    if (playing) pause();
    else if (ready && nextEvent()) {playing = true; advance(); labels();}
  };
  q("step").onclick = () => {if (ready && !waiting && nextEvent()) {pause(); advance();}};
  q("reset").onclick = () => reset(false);
  q("replay").onclick = () => reset(true);
  function reduce() {
    q("reduce").disabled = motion.matches;
    if (motion.matches) q("reduce").checked = true;
    send("reduce",{reduced:q("reduce").checked});
  }
  q("reduce").onchange = reduce;
  motion.addEventListener("change", reduce);
  reduce();
  document.addEventListener("visibilitychange", () => {if (document.hidden) pause();});
  function open(base, chosen = "plain", focus = false, exerciseId) {
    const options = base.exercises || [];
    const extra = options.find(e => exerciseId === undefined ? e.title === base.intent : e.id === exerciseId);
    const exercise = extra?.id || "";
    const exerciseKey = base.id + (exercise ? "/"+exercise : "");
    const entry = {...base,...extra,id:base.id,exercise,exerciseKey};
    const keep = current?.exerciseKey === exerciseKey && selectedSurface === q("surface").value;
    selectedSurface = q("surface").value;
    current = entry;
    q("empty").hidden = true;
    q("exerciseLabel").hidden = !options.length;
    const picker = q("exercise");
    picker.replaceChildren(new Option(base.title,""),...options.map(e=>new Option(e.title,e.id)));
    picker.value = exercise;
    picker.onchange = () => {open(base,side,false,picker.value);link();};
    for (const button of buttons) {
      if (button.dataset.id === entry.id) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    }
    document.title = entry.title+" · UX Recast";
    q("detail").hidden = false;
    q("familyName").textContent = entry.families.join(" / ")+" · "+titles[entry.kind];
    q("title").textContent = entry.title;
    q("task").textContent = entry.task;
    q("reason").textContent = entry.reason || "";
    if (keep) {
      if (focus) {link(); q("title").focus();}
      return;
    }
    side = chosen;
    const web = entry.kind === "comparison" && q("surface").value === "web";
    const supported = entry.surfaces.includes(q("surface").value);
    q("stage").hidden = !web;
    q("notice").textContent = (!supported ? "Surface fit is unverified. " : "") +
      (!web && entry.kind === "comparison" ? "Web preview skipped. Check the native controls and focus order. " : "") +
      (entry.kind === "caution" ? "Caution · Review the safer alternative before using this treatment. " : "") +
      "Example guidance · User benefit is unmeasured.";
    if (web) reset(false); else unmount();
    q("notes").replaceChildren(...[
      ...(entry.advice ? [["Why compare these",entry.advice.why],["When to keep it simple",entry.advice.skip_when]] : []),
      ["Plain approach",entry.baseline],["Variation",entry.variation],
      ["Trade-offs",entry.costs],["Recovery",entry.recovery],
      [web ? "Other surfaces" : "Alternative controls",
        entry.alternatives[q("surface").value] || entry.alternatives.desktop],
      ["Limitations",entry.limitations]
    ].map(([key,value]) => fact(key,value)));
    q("states").replaceChildren(...entry.states.map(describe));
    q("checks").replaceChildren(...entry.checks.map(s => node("li",s)));
    const sources = catalog.sources.filter(s => entry.sources.includes(s.key));
    q("sources").replaceChildren(node("p",entry.evidence.reason),
      ...sources.map(s => fact(s.key+" · "+s.license, s.attribution+" · "+s.url)),
      node("p","Original examples by UX Recast. Source references are provided for inspection."));
    if (focus) {
      link();
      q("title").focus({preventScroll:true});
      q("main").scrollIntoView({block:"start"});
    }
  }

  function browse(preferred, chosen, bookmark = false, exerciseId) {
    const family = q("family").value, query = q("query").value.trim();
    const surface = q("surface").value;
    const result = query ? window.scenarioSearch(catalog,query,{surface,family:family || null}) : null;
    const rows = result ? result.matches.map(m => ({...entries.find(e => e.id === m.id),...m}))
      : entries.filter(e => !family || e.families.includes(family));
    q("count").textContent = rows.length+" of "+entries.length;
    buttons = rows.map(entry => {
      const btn = node("button"), body = node("span",entry.title);
      btn.dataset.id = entry.id;
      const num = entries.findIndex(e => e.id === entry.id)+1;
      body.append(node("em",entry.reason || (entry.families[0]+" · "+titles[entry.kind])));
      btn.append(node("small",String(num).padStart(2,"0")),body);
      btn.title = [entry.task,entry.baseline,entry.limitations].join(" · ");
      btn.onclick = () => open(entry,"plain",true);
      return btn;
    });
    q("results").replaceChildren(...buttons);
    const missing = bookmark && !rows.some(e => e.id === preferred &&
      (!exerciseId || e.exercises?.some(extra=>extra.id===exerciseId)));
    q("empty").hidden = !!rows.length && !missing;
    if (!rows.length || missing) {
      unmount();
      current = null;
      q("detail").hidden = true;
      q("emptyReason").textContent = missing ? "This bookmark does not match an example. Choose one from the list."
        : result?.reason || "Try naming a control and what went wrong.";
      q("suggestions").textContent = (result?.families?.length ? "Try "+result.families.slice(0,2).join(" or ")+". " : "")
       + "Keep the action visible, describe its result and offer a way to recover.";
      return;
    }
    const selected = rows.find(e => e.id === preferred);
    open(selected || rows[0], selected && chosen === "enhanced" ? "enhanced" : "plain",false,exerciseId);
  }
  for (const v of ["web","desktop","mobile","cli","tui","custom"]) q("surface").add(new Option(
    ["cli","tui"].includes(v) ? v.toUpperCase() : pretty(v), v));
  q("surface").value = surface;
  for (const family of [...new Set(entries.flatMap(e => e.families))].sort())
    q("family").add(new Option(family, family));
  q("back").onclick = () => {
    const chosen = buttons.find(b => b.hasAttribute("aria-current"));
    if (chosen) {chosen.focus(); chosen.scrollIntoView({block:"nearest"});}
  };
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && document.activeElement?.closest("article") && !variant) q("back").click();
  });
  q("clear").onclick = () => {
    q("family").value = q("query").value = "";
    browse(); link(); q("query").focus();
  };
  q("save").onclick = () => {
    const gap = {schema:"ux-recast/gap@1", surface:q("surface").value, topic:"other",
      catalog_revision:catalog.revision, notes:q("query").value};
    const a = node("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(gap,null,2)], {type:"application/json"}));
    a.download = "local-gap.json"; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href),1000);
  };
  q("family").onchange = q("surface").onchange = q("query").oninput = () => {
    browse(current?.id); link();
  };
  function followLink() {
    if (variant) {
      document.body.className = "single";
      open(entries[0],variant,false,location.hash.slice(1));
      return;
    }
    q("family").value = q("query").value = "";
    const [id,name,exerciseId] = location.hash.slice(1).split("/");
    let key = id || "return-to-record";
    while (Object.hasOwn(catalog.redirects, key)) key = catalog.redirects[key];
    browse(key,name,Boolean(id),exerciseId);
    if (current && (name === "plain" || name === "enhanced") && name !== side &&
        current.kind === "comparison" && q("surface").value === "web") mount(name);
  }
  window.addEventListener("hashchange", followLink);
  followLink();
})();
