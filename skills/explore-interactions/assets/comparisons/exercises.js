// Shared presentation for the offline exercises. All changes flow through emit
// so that switching variants reconstructs the same decisions without new input.
function exercise(root, markup) {
  root.innerHTML = `<style>
    .lab {--ink:#15463f;--soft:#ebf2ed;--line:#c7d8d0;--amber:#934715;display:grid;gap:12px;
      grid-template-columns:minmax(0,1fr);font-variant-numeric:tabular-nums}
    .lab :is(h2,h3,p,ul){margin:0}
    .lab h3 {font-size:1rem}
    .lab .row {display:flex;align-items:center;gap:7px;flex-wrap:wrap}
    .lab label {display:flex;align-items:center;gap:6px;flex-wrap:wrap}
    .lab :is(button,select,input){font-size:.93rem;min-height:38px}
    .lab input[type=checkbox] {min-height:20px;width:18px}
    .lab .primary {background:#0d6156;color:#fff}
    .lab .note {padding:11px 14px;border-left:4px solid #187467;background:var(--soft);border-radius:7px}
    .lab .hint {color:#425e57;font-size:.9rem}
    .lab .box {padding:12px;border:1px solid var(--line);border-radius:12px;background:#f5f8f5}
    .lab button:focus-visible {outline-offset:1px}
    .lab button[aria-disabled=true] {color:#657772;background:#eef2f1;border-style:dashed}
    #status {font-size:.92rem;margin:10px 0 0}
    @media(max-width:455px) {.lab {gap:9px}.lab button {padding:6px 8px}.lab .box {padding:9px}}
  </style><section class="lab">${markup}</section>`;
  return id => root.querySelector("#"+id);
}

register("canvas-navigation/dependencies", ({root, enhanced, emit, report}) => {
  const names = {A:"Brief", B:"Assets", C:"Build", D:"Package", E:"Test", F:"Deliver", G:"Notes"};
  const coords = {A:[52,46], B:[52,162], C:[176,104], D:[304,46], E:[304,162], F:[434,46], G:[434,162]};
  const seed = ["AC","BC","CD","CE","DF","AC"];
  const label = id => id+" · "+names[id];
  const q = exercise(root, `<style>
    .relations {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:10px}
    .relations button {text-align:left;margin-top:6px;width:100%}
    #diagram {display:block;width:100%;max-height:270px;border:1px solid #bccfc8;border-radius:10px;
      background:radial-gradient(#cddbd5 .85px,transparent 1px) 0 0/14px 14px,#f5f9f5}
    #diagram [data-pick] {cursor:pointer}
    #diagram text {font-size:13px;font-weight:650;text-anchor:middle;pointer-events:none}
    #mapLegend {display:flex;gap:18px;flex-wrap:wrap;font-size:.88rem}
    #mapLegend span {border-bottom:3px solid #126354}
    #mapLegend span+span {color:var(--amber);border-bottom:3px dashed var(--amber)}
  </style>
  <div class="row"><label>Inspect <select id="item">${Object.keys(names).map(id =>
    `<option value="${id}">${label(id)}</option>`).join("")}</select></label>
    <button id="backToItem">Back to previous</button>
    <label>Show <select id="direction"><option value="both">Both directions</option>
      <option value="in">Blocked by</option><option value="out">Blocks</option></select></label>
  </div>
  ${enhanced ? `<div id="mapLegend"><span>Solid → prerequisite</span><span>Dashed → dependent</span></div>
    <svg id="diagram" aria-hidden="true" viewBox="0 0 490 210"></svg>
    <div class="row">${["Zoom in","Zoom out","Pan left","Pan right","Fit"].map(name=>
      `<button data-camera="${name}">${name}</button>`).join("")}</div>` : ""}
  <div class="relations"><section class="box" id="blockers"></section><section class="box" id="dependents"></section></div>
  <div class="row"><button id="removeWhatIf" class="primary">What if I remove this?</button>
    <label><input id="reciprocal" type="checkbox">Add a return edge E → C</label></div>
  <p class="note" id="impact"></p>
  <details><summary>Recovery cases</summary>
    <label><input type="checkbox" id="missingItem">Package (D) is unavailable</label>
    <label><input type="checkbox" id="invalidEdges">Include a self-loop and a link to unknown X</label>
  </details>
  <p id="edgeWarning" role="status" hidden></p>`);
  let current = "C", direction = "both", reciprocal = false, simulate = false;
  let missing = false, invalid = false;
  let zoom = 1, offset = 0;
  const history = [];
  const available = id => Object.hasOwn(names,id) && !(missing && id==="D");
  function relationships() {
    const valid = [], warnings = new Set();
    for (const edge of new Set([...seed,...(reciprocal?["EC"]:[]),...(invalid?["CC","CX"]:[])])) {
      const [a,b] = edge;
      if (a===b) warnings.add("Ignored self-loop at "+a+".");
      else if (!available(a) || !available(b)) warnings.add("Skipped links to unavailable "+(!available(a)?a:b)+".");
      else valid.push(edge);
    }
    return {valid,warnings:[...warnings]};
  }
  const edges = () => relationships().valid;
  const outgoing = id => edges().filter(e => e[0] === id).map(e=>e[1]);
  const incoming = id => edges().filter(e => e[1] === id).map(e=>e[0]);
  function impact() {
    const immediate = outgoing(current), seen = new Set([current,...immediate]);
    const pending = [...immediate], indirect = [];
    for (const id of pending) {
      for (const next of outgoing(id)) {
        if (!seen.has(next)) { seen.add(next); indirect.push(next); pending.push(next); }
      }
    }
    return `Without ${current} · directly blocked ${immediate.join(", ") || "none"}. Further downstream ${indirect.join(", ") || "none"}. No changes saved.`;
  }
  function draw() {
    if (!enhanced) return;
    const map = q("diagram");
    const w = 490/zoom, h = 210/zoom;
    const center = Math.min(490-w/2, Math.max(w/2, coords[current][0]+offset));
    map.setAttribute("viewBox",`${center-w/2} ${(210-h)/2} ${w} ${h}`);
    const colors = {in:"#126354",out:"#984713"};
    const marks = Object.entries(colors).map(([key,color])=>`<marker id="tip-${key}" markerWidth="7" markerHeight="7"
      refX="6" refY="3.5" orient="auto"><path fill="${color}" d="M0 0 L7 3.5 L0 7Z"/></marker>`);
    const links = edges().map(edge=>{
      const [a,b] = edge, type = b===current ? "in" : a===current ? "out" : null;
      if (!type || (direction !== "both" && direction !== type)) return "";
      const [x,y] = coords[a], [u,v] = coords[b], d = Math.sign(u-x);
      const bend = reciprocal && (edge==="EC" || edge==="CE") ? d*30 : 0;
      return `<path data-edge="${edge}" d="M${x+41*d} ${y} Q${(x+u)/2} ${(y+v)/2+bend} ${u-44*d} ${v}"
        stroke="${colors[type]}" stroke-width="2.4" stroke-dasharray="${type==="in"?"none":"5 4"}"
        marker-end="url(#tip-${type})" fill="none"/>`;
    });
    const nodes = Object.keys(names).filter(available).map(id=>{
      const [x,y] = coords[id], active = id===current;
      return `<g data-pick="${id}" transform="translate(${x} ${y})">
        <rect x="-40" y="-22" width="80" height="44" rx="9" stroke="#42675e" fill="${active?"#125c50":"#fff"}"/>
        <text fill="${active?"#fff":"#193d36"}"><tspan x="0" y="-3">${id}</tspan><tspan x="0" y="13">${names[id]}</tspan></text></g>`;
    });
    map.innerHTML = `<defs>${marks.join("")}</defs>${links.join("")}${nodes.join("")}`;
  }
  function render() {
    q("missingItem").checked = missing;
    q("invalidEdges").checked = invalid;
    const {warnings} = relationships();
    q("edgeWarning").hidden = !warnings.length;
    q("edgeWarning").textContent = warnings.join(" ");
    for (const option of q("item").options) option.disabled = !available(option.value);
    q("item").value = current;
    q("direction").value = direction;
    q("reciprocal").checked = reciprocal;
    q("backToItem").setAttribute("aria-disabled",!history.length);
    for (const [group,title,ids,type] of [["blockers","Blocked by",incoming(current),"in"],["dependents","Blocks",outgoing(current),"out"]]) {
      q(group).hidden = direction !== "both" && direction !== type;
      q(group).innerHTML = `<h3>${title} · ${ids.length}</h3>` + (ids.map(id=>
        `<button data-item="${id}" aria-label="${title} ${label(id)}">${label(id)}</button>`).join("") || "<p>None</p>");
    }
    q("removeWhatIf").setAttribute("aria-pressed",simulate);
    q("removeWhatIf").textContent = simulate ? "Restore view" : "What if I remove this?";
    q("impact").textContent = simulate ? impact() : `${label(current)} · ${incoming(current).length} prerequisites and ${outgoing(current).length} immediate dependents.`;
    draw();
  }
  q("item").onchange = e => emit("inspect",e.target.value);
  q("direction").onchange = e => emit("direction",e.target.value);
  q("reciprocal").onchange = e => emit("cycle",e.target.checked);
  q("removeWhatIf").onclick = () => emit("impact",!simulate);
  q("backToItem").onclick = () => {
    if (history.length) emit("previous"); else report("No earlier task to return to.");
  };
  q("missingItem").onchange = e => emit("missing",e.target.checked);
  q("invalidEdges").onchange = e => emit("invalid",e.target.checked);
  root.onclick = e => {
    const item = e.target.closest("[data-item],[data-pick],[data-camera]");
    if (!item) return;
    if (item.dataset.camera) emit("camera",item.dataset.camera);
    else emit("inspect",item.dataset.item || item.dataset.pick);
  };
  render();
  return {
    steps:[
      {label:"Trace the prerequisites",action:"direction",value:"in"},
      {label:"Show both directions",action:"direction",value:"both"},
      {label:"Simulate removing Build",action:"impact",value:true},
      {label:"Inspect Package",action:"inspect",value:"D"},
      {label:"Return to Build",action:"previous"},
      {label:"Add a reciprocal edge",action:"cycle",value:true},
      {label:"Check isolated Notes",action:"inspect",value:"G"}
    ],
    act(action,value,origin) {
      if (action === "camera") {
        if (value==="Fit") { zoom=1; offset=0; }
        else if (value==="Zoom in") zoom = Math.min(2,zoom+.25);
        else if (value==="Zoom out") zoom = Math.max(1,zoom-.25);
        else if (value==="Pan left" || value==="Pan right") offset = Math.max(-245,Math.min(245,offset+(value==="Pan left"?-35:35)));
        draw();
        report(`View ${zoom*100}%. Still inspecting ${current}.`);
        return;
      }
      if (action==="inspect" && available(value) && value!==current) {
        history.push(current); current=value; simulate=false; offset=0;
      } else if (action==="previous" && history.length) {
        current=history.pop(); simulate=false; offset=0;
      } else if (action==="direction" && ["in","out","both"].includes(value)) direction=value;
      else if (action==="cycle") reciprocal=value===true;
      else if (action==="invalid") invalid=value===true;
      else if (action==="missing") {
        missing=value===true;
        for(let i=history.length-1;i>=0;--i) if(!available(history[i])) history.splice(i,1);
        if(!available(current)) {current=history.pop() || "C";offset=0;simulate=false;}
      }
      else if (action==="impact") simulate=value===true;
      else return;
      render();
      if (origin==="direct" && ["inspect","previous"].includes(action)) q("item").focus({preventScroll:true});
      report(q("impact").textContent);
    },
    snapshot:()=>({current,blockers:incoming(current),dependents:outgoing(current),direction,reciprocal,simulate,zoom,offset,missing,invalid})
  };
});

register("inline-preview/retarget", ({root, enhanced, emit, report, reduced, signal}) => {
  const names = {A:"North pier", B:"South inlet"};
  const q = exercise(root, `<style>
    #sources {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
    #sources button {text-align:left;border-radius:12px;overflow:hidden;padding:6px}
    #sources button[aria-expanded=true]{border:2px solid #0d6156;background:#e9f4ed;padding:5px}
    .coast {display:block;height:68px;border-radius:7px;margin-bottom:5px;background:
      linear-gradient(75deg,transparent 31%,#8d654b 31% 40%,transparent 40%) left bottom/100% 45% no-repeat,
      radial-gradient(ellipse at 76% 63%,#345852 0 14%,transparent 15%),linear-gradient(#c2e4e3 55%,#3c8786 55%)}
    .coast.south {background:radial-gradient(ellipse at 93% 83%,#d9bf87 0 28%,transparent 29%),
      radial-gradient(ellipse at 5% 60%,#35585e 0 23%,transparent 24%),linear-gradient(#fad9ac 53%,#35758a 53%)}
    #detailSlot {position:relative;min-height:235px;background:linear-gradient(90deg,#f2f6f2 49.8%,#e1e9e3 50%,#f2f6f2 50.2%);border-radius:12px}
    #detailCard {width:min(78%,310px);padding:12px;border:1px solid #92b6a9;border-radius:12px;background:white;
      box-shadow:0 6px 15px #17322b12;transform-origin:top left;position:relative;z-index:1}
    #detailCard[data-dock=right]{margin-left:auto}
    #detailCard .coast {height:105px;margin-bottom:9px}
    #detailCard .row {margin-top:9px}
    #hint {position:absolute;inset:40% 12px auto;text-align:center}
  </style>
  <h3 id="coastTitle" tabindex="-1">Shoreline survey</h3>
  <div id="sources">${Object.entries(names).map(([id,name])=>`<button id="open${id}" aria-controls="detailCard">
    <span class="coast ${id==="B"?"south":""}"></span>${id} · ${name}</button>`).join("")}</div>
  <p class="hint">Open either record. Interrupt a close by choosing the other record, then try Escape.</p>
  <div id="detailSlot"><p class="hint" id="hint">Choose a record for a closer look.</p>
    <section id="detailCard" aria-labelledby="cardTitle" hidden>
      <span class="coast" id="coast"></span><h3 id="cardTitle"></h3>
      <div class="row"><button id="dismissCard">Close</button><button id="dock">Dock left</button></div>
    </section></div>`);
  const card = q("detailCard");
  let record = null, visible = false, dock = "right", transition = null;
  const rect = el => el.getBoundingClientRect();
  function settle() {
    const old = transition;
    transition = null;
    old?.cancel();
    card.hidden = !visible;
    card.inert = false;
    q("hint").hidden = visible;
  }
  function change(action,value,origin) {
    if (action === "open" && !Object.hasOwn(names,value)) return;
    if (!visible && action !== "open") return;
    const start = rect(card.hidden ? q("open"+value) : card);
    transition?.cancel();
    transition = null;
    if (action === "open") {record=value;visible=true;}
    else if (action === "close") visible=false;
    else if (action === "dock") dock=dock==="left"?"right":"left";
    // Return focus before making the closing card inert. A later Tab belongs to the user.
    if (!visible && origin==="direct") {
      const opener = q("open"+record);
      (opener && !opener.disabled ? opener : q("coastTitle")).focus({preventScroll:true});
    }
    for (const id of Object.keys(names)) q("open"+id)?.setAttribute("aria-expanded",visible && record===id);
    card.hidden=false;
    card.inert=!visible;
    q("hint").hidden=true;
    card.dataset.dock=dock;
    card.dataset.record=record;
    q("cardTitle").textContent=names[record];
    q("coast").classList.toggle("south",record==="B");
    q("dock").textContent=dock==="left"?"Dock right":"Dock left";
    const end = rect(card), opener = q("open"+record);
    const target = visible || !opener ? end : rect(opener);
    const transform = r => `translate(${r.left-end.left}px,${r.top-end.top}px) scale(${r.width/end.width},${r.height/end.height})`;
    if (!enhanced || reduced() || origin==="restore" || document.hidden || !card.animate || !opener) settle();
    else {
      // Snapshot the current on-screen box before cancelling. Only the newest
      // animation owns completion, even when a stale finish event was queued.
      const motion = transition = card.animate([{transform:transform(start)}, {transform:transform(target)}],
        {duration:400,easing:"cubic-bezier(.2,.7,.25,1)",fill:"both"});
      motion.finished.then(()=>{if (transition===motion) settle();},()=>{if (transition===motion) settle();});
    }
    report(visible ? `${names[record]} open on the ${dock}.` : `${names[record]} closed.`);
  }
  for (const id of Object.keys(names)) {
    q("open"+id).setAttribute("aria-expanded","false");
    q("open"+id).onclick=()=>emit("open",id);
  }
  q("dismissCard").onclick=()=>emit("close");
  q("dock").onclick=()=>emit("dock");
  root.onkeydown=e=>{if(e.key==="Escape" && visible){e.preventDefault();emit("close");}};
  let width = root.clientWidth;
  window.addEventListener("resize",()=>{
    if (transition && width !== root.clientWidth) settle();
    width = root.clientWidth;
  },{signal});
  document.addEventListener("visibilitychange",()=>{if(document.hidden) settle();},{signal});
  return {
    steps:[
      {label:"Open North pier",action:"open",value:"A"},
      {label:"Start closing",action:"close"},
      {label:"Reopen North pier",action:"open",value:"A"},
      {label:"Retarget to South inlet",action:"open",value:"B"},
      {label:"Dock on the left",action:"dock"},
      {label:"Dismiss South inlet",action:"close"}
    ],
    act:change,
    motionChanged:small=>{if(small) settle();},
    snapshot:()=>({record,visible,dock})
  };
});

register("tree-navigation", ({root, enhanced, emit, report}) => {
  const q=exercise(root, `<style>
    #tree {display:grid;gap:4px;padding:6px;border:1px solid var(--line);border-radius:12px}
    #tree [data-node]{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:5px;border-radius:6px}
    #tree [aria-level="2"],#tree .child {margin-left:1.3rem;border-left:2px solid #a2bcb0}
    #tree [data-selected=true]{background:#def1e6}
    #tree [data-node]:focus-visible{outline-offset:-1px}
    #tree :is(.branch,.through,.choose) {display:inline-flex;align-items:center;justify-content:center;min-height:38px;
      border:1px solid transparent;background:transparent;color:#204c42;padding:3px 6px;border-radius:7px;cursor:pointer}
    #tree :is(.branch,.through,.choose):hover{background:#fff;border-color:#91ae9e}
    #tree [data-selected=true] .choose {text-decoration:underline;font-weight:bold}
    #tree .through {margin-left:auto;font-size:.82rem;font-weight:500;text-decoration:underline}
    #tree [data-node] .branch {width:36px;font-size:1.1rem;border-color:#91ae9e;background:white}
    #tree .choose {display:flex;gap:6px;align-items:center}
    #requests {display:grid;gap:6px}
    #requests:empty{display:none}
    #requests .row {font-size:.87rem}
    #requests button {min-height:34px}
    #jump {width:10rem}
  </style>
  <div class="row"><label>Find visible item <input type="search" id="jump" autocomplete="off"></label><button id="find">Jump</button></div>
  <p class="hint" id="treeHelp">${enhanced ? "Use arrows to explore, Space to select and Shift + arrows for a range. Type to jump." : "Expand branches and choose an item."} Use Select through here for a visible range.</p>
  <div id="tree" role="${enhanced?"tree":"list"}" aria-label="Orchard" aria-describedby="treeHelp"></div>
  <div class="note"><strong id="selection"></strong><p id="path"></p></div>
  <section class="box"><h3>Simulate a delayed reply</h3>
    <p class="hint" id="loadStatus"></p><div id="requests"></div><button id="retry" hidden>Retry Q</button></section>`);
  const parent = {Almond:"P",Apricot:"P",Quince:"Q",Quinoa:"Q"};
  const keys = ["P","Almond","Apricot","Berry","Q","Quince","Quinoa"];
  let active="P", anchor=null, selection=[], generation=0, load="idle", pending=[];
  let prefix="", lastKey=0;
  const open={P:true,Q:false};
  const shown=()=>keys.filter(id=>!parent[id] || (open[parent[id]] && (parent[id]!=="Q" || load==="loaded")));
  const closest=id=>shown().includes(id)?id:parent[id];
  const moveFocus=id=>q((enhanced?"row-":"choose-")+id).focus({preventScroll:true});
  const tree=q("tree");
  if(enhanced) tree.setAttribute("aria-multiselectable","true");
  // Keep all seven elements stable so delivering a stale reply cannot steal focus.
  for(const id of keys){
    const branch=Object.hasOwn(open,id);
    const row=document.createElement("div");
    row.id="row-"+id;
    row.dataset.node=id;
    row.setAttribute("role",enhanced?"treeitem":"listitem");
    if(enhanced){
      row.setAttribute("aria-label",id);
      row.setAttribute("aria-level",parent[id]?"2":"1");
    } else if (parent[id]) row.className="child";
    // A tree item is one keyboard control. Its visible touch areas have the same actions.
    const part=(name,style,label,text="")=>enhanced
      ? `<span id="${name}-${id}" class="${style}" aria-hidden="true">${text}</span>`
      : `<button id="${name}-${id}" class="${style}" aria-label="${label} ${id}">${text}</button>`;
    row.innerHTML=(branch?part("toggle","branch","Toggle"):"")+
      part("choose","choose","Select")+part("through","through","Select through","Select through here");
    tree.append(row);
    if(enhanced) row.onclick=e=>{if (e.target===row) emit(e.shiftKey?"range":"select",id);};
    if(branch) q("toggle-"+id).onclick=()=>emit("toggle",id);
    q("choose-"+id).onclick=e=>emit(e.shiftKey?"range":"select",id);
    q("through-"+id).onclick=()=>emit("range",id);
  }
  function render() {
    const ids=shown();
    for(const id of keys){
      const row=q("row-"+id), chosen=selection.includes(id);
      row.hidden=!ids.includes(id);
      row.dataset.selected=chosen;
      if(enhanced){
        row.tabIndex=active===id?0:-1;
        row.setAttribute("aria-selected",chosen);
        const siblings=ids.filter(k=>parent[k]===parent[id]);
        if(ids.includes(id)){
          row.setAttribute("aria-posinset",siblings.indexOf(id)+1);
          row.setAttribute("aria-setsize",siblings.length);
        }
      }
      if(Object.hasOwn(open,id)){
        const toggle=q("toggle-"+id);
        toggle.textContent=open[id]?"▾":"▸";
        (enhanced?row:toggle).setAttribute("aria-expanded",open[id]);
      }
      const check=q("choose-"+id);
      check.textContent=(chosen?"☑ ":"☐ ")+id;
      if(!enhanced) check.setAttribute("aria-pressed",chosen);
    }
    q("row-Q").setAttribute("aria-busy",load==="loading");
    q("selection").textContent="Selected · "+(selection.join(", ")||"none");
    q("path").textContent="Current · "+(parent[active]?parent[active]+" / ":"")+active;
    q("loadStatus").textContent={
      idle:"Expand Q to request children. Collapse and reopen to test a late reply.",
      loading:"Q is loading. Choose how a request finishes.",loaded:"Q loaded two items.",
      error:"Q failed to load. Try again.",empty:"Q has no children."
    }[load];
    q("retry").hidden=load!=="error";
    const requests=q("requests");
    requests.querySelectorAll("[data-request]").forEach(el=>{if(!pending.includes(+el.dataset.request))el.remove();});
    for(const n of pending){
      if(requests.querySelector(`[data-request="${n}"]`)) continue;
      const controls=document.createElement("div");
      controls.className="row";
      controls.dataset.request=n;
      controls.textContent="Request "+n;
      for(const [key,text] of [["reply","Load"],["fail","Fail"],["empty","Empty"]]){
        const button=document.createElement("button");
        button.id=key+"-"+n;button.textContent=text;
        button.setAttribute("aria-label",text+" request "+n);
        button.onclick=()=>emit(key,n);
        controls.append(button);
      }
      requests.append(controls);
    }
  }
  function begin() {pending.push(++generation);load="loading";}
  function act(action,value,origin) {
    const ids=shown();
    let focus=false, message="";
    if(action==="toggle" && Object.hasOwn(open,value)){
      active=value;
      open[value]=!open[value];
      if(value==="Q"){
        if(!open.Q && load==="loading") load="idle";
        else if(open.Q && load!=="loaded") begin();
      }
      selection=selection.filter(id=>shown().includes(id));
      if(anchor) anchor=closest(anchor);
      message=value+(open[value]?" expanded.":" collapsed.");
      focus=enhanced;
    }else if(["select","range","move"].includes(action) && ids.includes(value)){
      if(action==="range"){
        anchor=closest(anchor||active);
        const a=ids.indexOf(anchor), b=ids.indexOf(value);
        selection=ids.slice(Math.min(a,b),Math.max(a,b)+1);
      }else if(action==="select"){
        anchor=value;
        selection=selection.includes(value)?selection.filter(id=>id!==value):ids.filter(id=>id===value||selection.includes(id));
      }
      active=value;focus=enhanced || action==="move";
    }else if(action==="retry" && open.Q && load==="error"){
      begin();focus=true;active="Q";
    }else if(["reply","fail","empty"].includes(action) && pending.includes(value)){
      pending=pending.filter(n=>n!==value);
      if(!open.Q || generation!==value || load!=="loading") message="Older reply ignored.";
      else load=action==="reply"?"loaded":action==="empty"?"empty":"error";
      focus=!!document.activeElement.closest("[data-request]");
    }else return;
    render();
    if(focus && origin==="direct") moveFocus(active);
    report(message || (["reply","fail","empty","retry"].includes(action)?q("loadStatus").textContent:
      action==="move"?q("path").textContent:q("selection").textContent));
  }
  if(enhanced) tree.addEventListener("focusin",e=>{
    const id=e.target.dataset.node;
    if(id && active!==id) emit("move",id);
  });
  if(enhanced) tree.onkeydown=e=>{
    if(e.ctrlKey||e.altKey||e.metaKey) return;
    const ids=shown(),i=ids.indexOf(active);
    const target={ArrowUp:ids[Math.max(0,i-1)],ArrowDown:ids[Math.min(ids.length-1,i+1)],Home:ids[0],End:ids.at(-1)}[e.key];
    if(target) emit(e.shiftKey?"range":"move",target);
    else if(e.key===" " || e.key==="Enter") emit(e.shiftKey?"range":"select",active);
    else if(e.key==="ArrowLeft"){
      if(open[active]) emit("toggle",active);
      else if(parent[active]) emit("move",parent[active]);
    }else if(e.key==="ArrowRight"){
      if(open[active]===false) emit("toggle",active);
      else if(parent[ids[i+1]]===active) emit("move",ids[i+1]);
    }else if(/^[a-z]$/i.test(e.key)){
      const now=performance.now(), key=e.key.toLowerCase();
      prefix=now-lastKey>700 || prefix===key?key:prefix+key;
      lastKey=now;
      const match=[...ids.slice(i+1),...ids.slice(0,i+1)].find(id=>id.toLowerCase().startsWith(prefix));
      if(match) emit("move",match);
    }else return;
    e.preventDefault();
  };
  q("find").onclick=()=>{
    const term=q("jump").value.trim().toLowerCase();
    const id=term && shown().find(id=>id.toLowerCase().startsWith(term));
    if(id) emit("move",id); else report("No visible item matches.");
  };
  q("jump").onkeydown=e=>{if(e.key==="Enter") q("find").click();};
  q("retry").onclick=()=>emit("retry");
  render();
  return {act,steps:[
    {label:"Select Apricot",action:"select",value:"Apricot"},
    {label:"Collapse P",action:"toggle",value:"P"},
    {label:"Select through Berry",action:"range",value:"Berry"},
    {label:"Request Q",action:"toggle",value:"Q"},
    {label:"Close Q before it loads",action:"toggle",value:"Q"},
    {label:"Go back to Berry",action:"move",value:"Berry"},
    {label:"Ignore the late reply",action:"reply",value:1},
    {label:"Open Q again",action:"toggle",value:"Q"},
    {label:"Load its children",action:"reply",value:2}
  ],snapshot:()=>({active,anchor,selection,open,load,pending,generation})};
});

register("responsive-board", ({root, enhanced, emit, report, signal}) => {
  const names = {A:"Brief",B:"Assets",C:"Build",D:"Package",E:"Test",F:"Deliver"};
  let order=Object.keys(names), drag=null;
  const undo=[];
  const q=exercise(root,`<style>
    #board {list-style:none;padding:0;margin:0;display:grid;gap:10px;grid-template-columns:minmax(0,1fr)}
    #board li {display:flex;align-items:center;flex-wrap:wrap;gap:8px;padding:12px;border-radius:12px;
      border:1px solid #bdcec7;background:#f6f9f6;min-width:0}
    #board li:first-child {border-top:3px solid #298679}
    #board strong {flex:1 1 8rem}
    #board .pos {font-size:.82rem;color:#44685c;min-width:3.8rem}
    #board .grip {touch-action:none;cursor:grab;user-select:none;font-size:1.5rem;padding:0 6px}
    #board li.target {outline:3px dashed #964819;background:#fff7df}
    #board li.moving {opacity:.68}
    #board .row {gap:5px}
    #board button {font-size:.86rem;padding:6px 8px}
    @media(min-width:740px){
      #board.spatial {grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-rows:1fr}
      #board.spatial li {align-content:space-between;min-height:165px}
      #board.spatial strong {flex-basis:100%}
    }
  </style>
  <div class="row"><strong id="editCount">0 edits</strong><button id="undoMove">Undo move</button></div>
  <p class="hint">Move Assets one place later. Change the window width and check the order.${enhanced?" Drag by the dotted handle or use the buttons.":""}</p>
  <ol id="board" class="${enhanced?"spatial":""}" aria-label="Delivery order"></ol>
  <p class="note" id="sequence"></p>`);
  const board=q("board");
  for (const id of order) {
    const li=document.createElement("li");
    li.dataset.card=id;li.id="card-"+id;
    li.innerHTML=`<span class="pos"></span>${enhanced?'<span aria-hidden="true" class="grip">⠿</span>':""}
      <strong>${id} · ${names[id]}</strong><div class="row">
      <button id="earlier-${id}" aria-label="Move ${id} earlier">Earlier</button>
      <button id="later-${id}" aria-label="Move ${id} later">Later</button></div>`;
    board.append(li);
    for(const [key,d] of [["earlier",-1],["later",1]]) q(key+"-"+id).onclick=()=>{
      const to=order.indexOf(id)+d;
      if(to<0 || to>=order.length) {report("Already at the end of the list in that direction.");return;}
      emit("move",{id,to});
    };
  }
  function render(direct=false) {
    const focused=board.contains(document.activeElement)?document.activeElement:null;
    order.forEach((id,i)=>{
      const card=q("card-"+id);
      if(board.children[i]!==card) board.insertBefore(card,board.children[i]);
      card.querySelector(".pos").textContent=`${i+1} of ${order.length}`;
      q("earlier-"+id).setAttribute("aria-disabled",i===0);
      q("later-"+id).setAttribute("aria-disabled",i===order.length-1);
    });
    if(direct && focused && document.activeElement!==focused) focused.focus({preventScroll:true});
    q("sequence").textContent="Order · "+order.join("  →  ");
    q("editCount").textContent=`${undo.length} edit${undo.length===1?"":"s"}`;
    q("undoMove").setAttribute("aria-disabled",!undo.length);
  }
  function cancel() {
    if(!drag) return;
    for(const child of board.children) child.classList.remove("target","moving");
    drag=null;
    q("sequence").textContent="Order · "+order.join("  →  ");
  }
  if(enhanced){
    const hit=e=>document.elementFromPoint(e.clientX,e.clientY)?.closest("[data-card]")?.dataset.card;
    board.onpointerdown=e=>{
      if(!e.isPrimary || e.button!==0 || !e.target.matches(".grip")) return;
      const card=e.target.closest("[data-card]");
      drag={id:card.dataset.card,pointer:e.pointerId,width:board.clientWidth};
      board.setPointerCapture(e.pointerId);
      card.classList.add("moving");
    };
    board.onpointermove=e=>{
      if(drag?.pointer!==e.pointerId)return;
      const target=hit(e);
      for(const card of board.children) card.classList.toggle("target",card.dataset.card===target);
      q("sequence").textContent=target?`Move ${drag.id} to position ${order.indexOf(target)+1}. Escape cancels.`:"Release outside to cancel.";
    };
    board.onpointerup=e=>{
      if(drag?.pointer!==e.pointerId)return;
      const id=drag.id, to=order.indexOf(hit(e));
      cancel();
      if(to>=0 && to!==order.indexOf(id)) emit("move",{id,to});
    };
    board.onpointercancel=board.onlostpointercapture=cancel;
    document.addEventListener("keydown",e=>{if(e.key==="Escape")cancel();},{signal});
    window.addEventListener("resize",()=>{if(drag && board.clientWidth!==drag.width)cancel();},{signal});
  }
  q("undoMove").onclick=()=>{if(undo.length) emit("undo"); else report("There is no move to undo.");};
  render();
  return {steps:[
    {label:"Move Assets after Build",action:"move",value:{id:"B",to:2}},
    {label:"Move Deliver before Test",action:"move",value:{id:"F",to:4}},
    {label:"Undo the last move",action:"undo"},
    {label:"Restore the original order",action:"undo"}
  ],act(action,value,origin){
    cancel();
    if(action==="move" && order.includes(value?.id) && Number.isInteger(value.to) && value.to>=0 && value.to<order.length){
      undo.push([...order]);
      order.splice(order.indexOf(value.id),1);
      order.splice(value.to,0,value.id);
    }else if(action==="undo" && undo.length)order=undo.pop();
    else return;
    render(origin==="direct");
    report(action==="move"?`${value.id} moved to position ${value.to+1}.`:"Move undone.");
  },snapshot:()=>({order,edits:undo.length})};
});
