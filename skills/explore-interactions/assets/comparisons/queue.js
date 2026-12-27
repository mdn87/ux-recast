// One applied interval drives all three views. Pointer and keyboard drafts stay local.
register("linked-queue-range", ({root, enhanced, emit, report, signal}) => {
  const jobs = [0, 5, 10, 10, 15, 20].map((wait, i) => ({id:"ABCDEF"[i], wait}));
  const bounds = [0, 5, 10, 15, 20, 21];
  const domain = [0, 21];
  const pct = m => (100 * m / 21) + "%";
  const within = ([a,b], job) => Number.isInteger(job.wait) && a <= job.wait && job.wait < b;
  const valid = ([a,b]) => Number.isInteger(a) && Number.isInteger(b) && 0 <= a && a < b && b <= 21;
  let applied = domain, descending = false, drag = null, endpoint = null;
  const q = id => root.querySelector("#"+id);
  root.innerHTML = `<style>
    #example {font-variant-numeric:tabular-nums}
    .bounds,.taps {display:flex;flex-wrap:wrap;gap:8px;align-items:end}
    .bounds label {flex:1 1 9rem;font-size:.91rem;font-weight:600}
    .bounds input {display:block;width:100%;margin-top:4px;font-size:1rem}
    #apply {background:#115c51;color:white}
    #error {color:#912c11;font-weight:600}
    .chart {margin:14px 0;padding:14px 16px 12px;border-radius:12px;background:#f1f4ef}
    .legend {font-size:.88rem;margin:0 0 10px}
    #distribution {height:98px;position:relative;margin:0 8px;border-bottom:1px solid #57756e;
      background:repeating-linear-gradient(to top,#c8d7d3 0 1px,transparent 1px 36px)}
    .brush {cursor:crosshair;touch-action:pan-y;user-select:none}
    .bar {position:absolute;bottom:0;border-inline:1px solid #f1f4ef;background:#c4d6cf}
    .bar span {display:block;position:absolute;inset:auto 0 0;background:#16695c}
    .bar b {position:absolute;left:50%;transform:translateX(-50%);bottom:100%;font-size:.83rem;white-space:nowrap}
    #band {position:absolute;top:0;bottom:0;background:#0f6d5912;border-inline:2px dashed #0d554d}
    .handle {position:absolute;top:0;height:100%;width:24px;transform:translateX(-50%);cursor:ew-resize;touch-action:none}
    .handle:after {content:"";position:absolute;bottom:-8px;left:4px;width:16px;height:16px;border:2px solid white;
      box-sizing:border-box;border-radius:50%;background:#093d33;box-shadow:0 0 0 1px #093d33}
    .handle:focus {z-index:1}
    #distribution.tight .handle {height:50%}
    #distribution.tight #upper {top:50%}
    .ticks {position:relative;height:33px;margin:0 8px;font-size:.82rem}
    .ticks span {position:absolute;top:10px;transform:translateX(-50%);white-space:nowrap}
    @media(max-width:550px){.ticks span:last-child {transform:translateX(0)}}
    .taps button {font-size:.86rem;padding:6px 10px}
    .taps small {flex:1 1 13rem}
    #draft {font-size:.9rem;color:#754818;margin:8px 0 0}
    table {width:100%;border-collapse:collapse;text-align:left}
    th,td {border-bottom:1px solid #d5dfdb;padding:6px 10px}
    td:last-child,th:last-child {text-align:right}
    #sort {padding:5px 10px;font-size:.9rem}
    #summary {display:block;margin-bottom:6px}
    #status {margin:10px 0 0;font-size:.92rem}
  </style>
  <div class="bounds">
    <label>From, inclusive<input id="lo" type="number" min="0" max="20" step="1" inputmode="numeric"></label>
    <label>Until, exclusive<input id="hi" type="number" min="1" max="21" step="1" inputmode="numeric"></label>
    <button id="apply">Apply</button><button id="clear">Clear</button>
  </div>
  <div role="alert" id="error" hidden></div>
  <figure class="chart">
    <figcaption class="legend"><strong>Wait in minutes</strong> · selected / total in each interval</figcaption>
    <div id="distribution" class="${enhanced ? "brush" : ""}">
      <div id="bars"></div>
      ${enhanced ? `<div id="band"></div>
        <div class="handle" role="slider" tabindex="0" id="lower" aria-label="Lower bound" aria-describedby="help"></div>
        <div class="handle" role="slider" tabindex="0" id="upper" aria-label="Upper bound" aria-describedby="help"></div>` : ""}
    </div>
    <div class="ticks" aria-hidden="true">${bounds.map(m => `<span style="left:${pct(m)}">${m}</span>`).join("")}</div>
    ${enhanced ? `<div class="taps"><button id="start">Set start</button><button id="end">Set end</button>
      <small id="help">Drag a range or pick an end and tap the chart. On a handle, use arrows then Enter. Escape cancels.</small></div>` : ""}
    <p id="draft" hidden></p>
  </figure>
  <strong id="summary"></strong>
  <table aria-label="Matching jobs"><thead><tr><th scope="col">Job</th>
    <th scope="col" id="order"><button id="sort">Sort by wait</button></th></tr></thead><tbody></tbody></table>`;
  const track = q("distribution"), fields = [q("lo"), q("hi")];
  const inputs = () => fields.map(field => field.valueAsNumber);
  const handles = enhanced ? [q("lower"), q("upper")] : [];
  const describe = ([a,b]) => `${a} to under ${b} min`;
  const selected = () => jobs.filter(j => within(applied, j)).sort((a,b) =>
    (descending ? b.wait-a.wait : a.wait-b.wait) || a.id.localeCompare(b.id));

  function separateHandles([a,b]) {
    track.classList.toggle("tight", (b-a)*track.clientWidth/21 < handles[0].offsetWidth);
  }
  function preview(range, write = true) {
    q("error").hidden = true;
    if (write) fields.forEach((field,i) => field.value = range[i]);
    const changed = range.some((n,i) => n !== applied[i]);
    q("draft").hidden = !changed;
    q("draft").textContent = valid(range) ? `Preview · ${describe(range)}. Apply to update results.` : "Enter two whole-minute limits.";
    if (!enhanced) return;
    const [a,b] = valid(range) ? range : applied;
    separateHandles([a,b]);
    q("band").style.left = pct(a);
    q("band").style.width = pct(b-a);
    handles.forEach((handle,i) => {
      handle.style.left = pct(i ? b : a);
      handle.setAttribute("aria-valuemin", i ? a+1 : 0);
      handle.setAttribute("aria-valuemax", i ? 21 : b-1);
      handle.setAttribute("aria-valuenow", i ? b : a);
      handle.setAttribute("aria-valuetext", i ? `under ${b} minutes` : `at least ${a} minutes`);
      q(i ? "end" : "start").setAttribute("aria-pressed", endpoint === i);
    });
  }
  function render() {
    const rows = selected();
    q("summary").textContent = `${rows.length} of ${jobs.length} jobs · ${describe(applied)}`;
    q("order").setAttribute("aria-sort", descending ? "descending" : "ascending");
    q("sort").textContent = "Sort by wait " + (descending ? "↓" : "↑");
    root.querySelector("tbody").innerHTML = rows.map(j =>
      `<tr data-job="${j.id}"><th scope="row">${j.id}</th><td>${j.wait} min</td></tr>`
    ).join("") || '<tr><td colspan="2">No jobs in this range.</td></tr>';
    q("bars").innerHTML = bounds.slice(1).map((b,i) => {
      const a = bounds[i], inBin = j => within([a,b], j);
      const total = jobs.filter(inBin).length, count = rows.filter(inBin).length;
      return `<div class="bar" data-bin="${count}/${total}" role="img"
        aria-label="${describe([a,b])}, ${count} of ${total} jobs"
        style="height:${36*total}px;left:${pct(a)};width:${pct(b-a)}">
        <span style="height:${36*count}px"></span><b>${count}/${total}</b></div>`;
    }).join("");
  }
  function commit(range) {
    if (valid(range)) emit("filter", range);
    else {
      q("error").hidden = false;
      q("error").textContent = "Use whole minutes from 0 to 21. The start must be earlier than the end.";
    }
  }
  function cancel() {
    drag = endpoint = null;
    preview(applied);
  }
  q("apply").onclick = () => commit(inputs());
  q("clear").onclick = () => emit("clear");
  q("sort").onclick = () => emit("sort");
  fields.forEach(field => field.oninput = () => preview(inputs(), false));
  root.onkeydown = e => {
    if (e.key === "Escape") return cancel();
    const i = handles.indexOf(e.target);
    if (e.key === "Enter" && (i >= 0 || fields.includes(e.target))) return commit(inputs());
    if (i < 0) return;
    const min = +e.target.getAttribute("aria-valuemin"), max = +e.target.getAttribute("aria-valuemax");
    const range = valid(inputs()) ? inputs() : [...applied];
    const value = {ArrowLeft:range[i]-1, ArrowDown:range[i]-1, ArrowRight:range[i]+1,
      ArrowUp:range[i]+1, Home:min, End:max}[e.key];
    if (value === undefined) return;
    e.preventDefault();
    range[i] = Math.min(max, Math.max(min, value));
    preview(range);
  };
  if (enhanced) {
    ["start","end"].forEach((id,i) => q(id).onclick = () => {
      endpoint = endpoint === i ? null : i;
      preview(applied);
    });
    const minute = e => {
      const rect = track.getBoundingClientRect();
      return Math.max(0, Math.min(21, Math.round(21*(e.clientX-rect.left)/rect.width)));
    };
    function dragRange(e) {
      const m = minute(e);
      if (drag.handle < 0) return [Math.min(m,drag.start), Math.max(m,drag.start)];
      const [a,b] = drag.base;
      return drag.handle ? [a,Math.max(a+1,m)] : [Math.min(b-1,m),b];
    }
    track.onpointerdown = e => {
      if (drag || e.button !== 0 || !e.isPrimary) return;
      drag = {id:e.pointerId, width:track.clientWidth, start:minute(e), base:valid(inputs()) ? inputs() : applied,
        handle:endpoint ?? handles.indexOf(e.target)};
      track.setPointerCapture(drag.id);
    };
    track.onpointermove = e => {
      if (drag?.id !== e.pointerId) return;
      const range = dragRange(e);
      preview(valid(range) ? range : applied);
    };
    track.onpointerup = e => {
      if (drag?.id !== e.pointerId) return;
      const range = dragRange(e);
      drag = null;
      if (valid(range)) commit(range);
      else cancel();
    };
    track.onpointercancel = track.onlostpointercapture = e => {
      if (drag?.id === e.pointerId) cancel();
    };
    // The gallery resizes its frame vertically as the draft message appears.
    window.addEventListener("resize", () => {
      if (drag && track.clientWidth !== drag.width) cancel();
      else separateHandles(valid(inputs()) ? inputs() : applied);
    }, {signal});
  }
  preview(applied);
  render();
  return {
    steps:[
      {label:"Include 5 and exclude 15", action:"filter", value:[5,15]},
      {label:"Longest wait first", action:"sort"},
      {label:"Keep both ten-minute jobs", action:"filter", value:[10,15]},
      {label:"Find an empty range", action:"filter", value:[6,10]},
      {label:"Clear and keep the sort", action:"clear"}
    ],
    act(action, value) {
      if (action === "sort") descending = !descending;
      else {
        if (action === "clear") applied = domain;
        else if (action === "filter" && Array.isArray(value) && valid(value)) applied = value;
        else return;
        cancel();
      }
      render();
      const ids = selected().map(j => j.id);
      report(`${action === "sort" ? (descending ? "Longest first. " : "Shortest first. ") : ""}${ids.length} of ${jobs.length} jobs${ids.length ? " · "+ids.join(", ") : ""}.`);
    },
    snapshot:() => ({range:applied, descending, jobs:selected().map(j => j.id)})
  };
});
