// Original illustrative meshes. Each pair shares an origin, scale and orthographic camera.
register("specimen-inspection", ({root, enhanced, emit, report, signal}) => {
  const specimens = {
    Flint:{rim:[[-83,-52],[-8,-70],[70,-44],[70,25],[39,66],[-34,59],[-75,15]],
      apex:[-9,-9,54], clip:0, tones:["#467e80","#407174","#275963","#214854","#245564","#337077","#669898"]},
    Jasper:{rim:[[-70,-32],[-28,-69],[64,-51],[64,18],[30,70],[-43,46],[-82,1]],
      apex:[14,-14,48], clip:4, tones:["#b76941","#a55339","#913f28","#783021","#7e3a28","#984b30","#c17c50"]}
  };
  const names = {L1:"Upper corner", L2:"Ridge", L3:"Side seam", L4:"Lower corner"};
  const poses = {Front:[0,0], Crown:[18,55], Side:[90,0]};
  let specimen = "Flint", saved = "Front", orbit = null, landmark = "L1", outline = false, drag = null;
  const q = id => root.querySelector("#"+id);
  const buttons = (items, key) => Object.entries(items).map(([id,label]) =>
    `<button data-${key}="${id}">${key === "landmark" ? id+" · "+label : id}</button>`).join("");
  root.innerHTML = `<style>
    .controls,.orbit {display:flex;flex-wrap:wrap;align-items:center;gap:6px}
    .controls button,.orbit button {font-size:.92rem;padding:7px 10px}
    .controls {margin-bottom:10px}
    .controls label {display:flex;align-items:center;gap:3px;font-size:.9rem}
    #views {margin-left:auto;display:flex;gap:5px;flex-wrap:wrap}
    .pair {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
    figure {margin:0;background:#eff3ef;border:1px solid #d7e0dc;border-radius:14px;overflow:hidden}
    figcaption {padding:10px 14px 0;font-size:.81rem;letter-spacing:.09em;text-transform:uppercase;font-weight:700}
    svg {display:block;width:100%;max-height:292px}
    .spin svg {cursor:grab;touch-action:none;user-select:none}
    .spin svg:active {cursor:grabbing}
    .caption {display:flex;flex-wrap:wrap;justify-content:space-between;margin:8px 0;font-size:.86rem}
    .orbit {margin-bottom:12px}
    .orbit button {min-width:40px;min-height:40px}
    .orbit small {flex:1 1 12rem}
    #finding {padding:12px 14px;border-radius:10px;background:#e4efe9;border-left:4px solid #16675c}
    #status {position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
    @media(max-width:430px){.pair {grid-template-columns:1fr} #views {margin-left:0} svg{max-height:210px}}
  </style>
  <div class="controls">${buttons(specimens,"specimen")}<div id="views">${buttons(poses,"view")}</div></div>
  <div class="pair ${enhanced ? "spin" : ""}">${["rough","cut"].map(stage =>
    `<figure data-stage="${stage}"><figcaption>${stage}</figcaption>
      <svg id="${stage}" viewBox="-118 -101 236 202" role="img"></svg></figure>`).join("")}</div>
  <div class="caption"><strong id="pose"></strong><span>Illustrative · same scale</span></div>
  ${enhanced ? `<div class="orbit">
    <button data-turn="ArrowLeft" aria-label="Rotate left">←</button>
    <button data-turn="ArrowRight" aria-label="Rotate right">→</button>
    <button data-turn="ArrowUp" aria-label="Rotate up">↑</button>
    <button data-turn="ArrowDown" aria-label="Rotate down">↓</button>
    <button id="return">Return to view</button>
    <small>Drag either stone or use the arrow keys on a rotation button. Escape returns.</small></div>` : ""}
  <div class="controls">${buttons(names,"landmark")}
    <label><input id="outline" type="checkbox">Rough outline</label></div>
  <p id="finding"></p>`;

  // Clip one vertical corner along its adjacent edges. Surviving vertices keep
  // the same indices in both stages. A new bevel has no landmark of its own.
  function mesh(model, cut) {
    const rim = model.rim.flatMap(([x,y],i,all) => {
      if (!cut || i !== model.clip) return [{x,y,i}];
      return [-1,1].map(d => {
        const [u,v] = all[(i+d+all.length)%all.length];
        return {x:x+(u-x)*.56, y:y+(v-y)*.56};
      });
    });
    const front = rim.map(({x,y}) => [x,y,18]);
    const back = rim.map(({x,y}) => [x,y,-38]);
    const faces = [{points:[...back].reverse(), color:"#394d52"}];
    const anchors = {L2:model.apex};
    rim.forEach(({i},j) => {
      const k = (j+1)%rim.length;
      const tone = model.tones[i ?? model.clip];
      faces.push({points:[front[j],front[k],model.apex], color:tone});
      const side = {points:[front[j],back[j],back[k],front[k]], color:tone, side:true};
      faces.push(side);
      if (i === 0) anchors.L1 = front[j];
      if (i === 4) anchors.L4 = front[j];
      if (i === 2) {
        anchors.L3 = [front[j][0], (front[j][1]+front[k][1])/2, -10];
        side.seam = true;
      }
    });
    return {faces, anchors};
  }
  function camera([yaw,pitch]) {
    const a = yaw*Math.PI/180, b = pitch*Math.PI/180;
    return ([x,y,z]) => {
      const depth = x*Math.sin(a)+z*Math.cos(a);
      return [x*Math.cos(a)-z*Math.sin(a), y*Math.cos(b)+depth*Math.sin(b)];
    };
  }
  const cross = ([x,y],[u,v],[a,b]) => (u-x)*(b-y)-(v-y)*(a-x);
  function hull(points) {
    const half = list => {
      const path = [];
      for (const p of list) {
        while (path.length > 1 && cross(path.at(-2),path.at(-1),p) <= 0) path.pop();
        path.push(p);
      }
      return path.slice(0,-1);
    };
    points.sort(([x,y],[u,v]) => x-u || y-v);
    return half(points).concat(half(points.reverse()));
  }
  const coords = points => points.map(([x,y]) => x.toFixed(2)+","+y.toFixed(2)).join(" ");
  function draw(stage, model, project, contour) {
    const {faces, anchors} = mesh(model, stage === "cut");
    const visible = new Set();
    const polygons = [];
    for (const face of faces) {
      const points = face.points.map(project);
      if (cross(...points) <= .001) continue;
      face.points.forEach(p => visible.add(p));
      if (face.seam) visible.add(anchors.L3);
      polygons.push(`<polygon points="${coords(points)}" fill="${face.color}" stroke="#ffffff96" stroke-width=".9"/>`);
      if (face.side) polygons.push(`<polygon points="${coords(points)}" fill="#0c222938"/>`);
    }
    if (contour) polygons.push(`<polygon points="${contour}" fill="none" stroke="#172f39" stroke-dasharray="4 3" stroke-width="1.7"/>`);
    const states = {};
    for (const id of Object.keys(names)) {
      const p = anchors[id];
      if (!p) {
        states[id] = stage === "cut" && id === (model.clip === 0 ? "L1" : "L4") ? "removed" : "unavailable";
        continue;
      }
      if (!visible.has(p)) { states[id] = "hidden"; continue; }
      states[id] = "visible";
      const [x,y] = project(p), active = id === landmark;
      polygons.push(`<g data-marker="${id}" transform="translate(${x.toFixed(2)} ${y.toFixed(2)})">
        <circle r="${active ? 12 : 10}" fill="${active ? "#ffcf69" : "#fffefa"}" stroke="#172f39" stroke-width="1.5"/>
        <text y="3.6" text-anchor="middle" font-size="10" font-weight="bold" fill="#172f39">${id}</text></g>`);
    }
    q(stage).innerHTML = polygons.join("");
    q(stage).setAttribute("aria-label", specimen+" "+stage+". "+Object.entries(states).map(([k,v]) => names[k]+" "+v).join(". "));
    return states;
  }
  function render(angles = orbit) {
    const model = specimens[specimen], project = camera(angles || poses[saved]);
    const contour = outline ? coords(hull(mesh(model,false).faces.flatMap(f => f.points.map(project)))) : "";
    const rough = draw("rough",model,project,""), cut = draw("cut",model,project,contour);
    const view = angles ? `Free · ${angles[0]}° / ${angles[1]}° · saved ${saved}` : saved;
    q("pose").textContent = specimen+" · "+view;
    q("outline").checked = outline;
    for (const [key,current] of Object.entries({specimen, view:angles ? null : saved, landmark})) {
      root.querySelectorAll(`[data-${key}]`).forEach(el => el.setAttribute("aria-pressed", el.dataset[key] === current));
    }
    const hint = rough[landmark] === "hidden" || cut[landmark] === "hidden"
      ? ` Choose ${landmark === "L3" ? "Side" : "Front"} to see it.` : "";
    q("finding").textContent = `${landmark} · ${names[landmark]}. Rough — ${rough[landmark]}. Cut — ${cut[landmark]}.${hint}`;
  }
  for (const key of ["specimen","view","landmark"]) {
    root.querySelectorAll(`[data-${key}]`).forEach(el => el.onclick = () => emit(key, el.dataset[key]));
  }
  q("outline").onchange = () => emit("outline", q("outline").checked);
  if (enhanced) {
    const offset = ([a,b],dx,dy) => [((a+Math.round(dx))%360+360)%360, Math.max(-90,Math.min(90,b+Math.round(dy)))];
    const turns = {ArrowLeft:[-15,0],ArrowRight:[15,0],ArrowUp:[0,15],ArrowDown:[0,-15]};
    const turn = key => emit("orbit",offset(orbit || poses[saved],...turns[key]));
    const restore = () => emit("view",saved);
    q("return").onclick = restore;
    root.querySelectorAll("[data-turn]").forEach(el => el.onclick = () => turn(el.dataset.turn));
    root.onkeydown = e => {
      if (e.key === "Escape") return restore();
      if (e.target.dataset.turn && Object.hasOwn(turns,e.key)) {
        e.preventDefault();
        turn(e.key);
      }
    };
    const pair = root.querySelector(".pair");
    const angle = e => offset(drag.base, (e.clientX-drag.x)*.75, (drag.y-e.clientY)*.75);
    pair.onpointerdown = e => {
      if (drag || e.button !== 0 || !e.isPrimary || !e.target.closest("svg")) return;
      drag = {id:e.pointerId, width:pair.clientWidth, x:e.clientX, y:e.clientY, base:orbit || poses[saved]};
      pair.setPointerCapture(drag.id);
    };
    pair.onpointermove = e => { if (drag?.id === e.pointerId) render(angle(e)); };
    pair.onpointerup = e => {
      if (drag?.id !== e.pointerId) return;
      const value = angle(e);
      if (value.some((v,i) => v !== drag.base[i])) emit("orbit",value);
      else { drag = null; render(); }
    };
    pair.onpointercancel = pair.onlostpointercapture = e => {
      if (drag?.id === e.pointerId) { drag = null; render(); }
    };
    window.addEventListener("resize", () => {
      if (drag && pair.clientWidth !== drag.width) { drag = null; render(); }
    }, {signal});
  }
  render();
  return {
    steps:[
      {label:"Locate the ridge",action:"landmark",value:"L2"},
      {label:"Inspect from above",action:"view",value:"Crown"},
      {label:"Check the upper corner",action:"landmark",value:"L1"},
      {label:"Return to Front",action:"view",value:"Front"},
      {label:"Find the hidden seam",action:"landmark",value:"L3"},
      {label:"Reveal it on both stages",action:"view",value:"Side"},
      {label:"Compare the second specimen",action:"specimen",value:"Jasper"},
      {label:"Check the lower corner",action:"landmark",value:"L4"}
    ],
    act(action,value) {
      drag = null;
      if (action === "specimen" && Object.hasOwn(specimens,value)) {
        specimen = value; saved = "Front"; orbit = null; landmark = "L1";
      } else if (action === "view" && Object.hasOwn(poses,value)) {
        saved = value; orbit = null;
      } else if (action === "landmark" && Object.hasOwn(names,value)) landmark = value;
      else if (action === "orbit" && Array.isArray(value) && value.length === 2 && value.every(Number.isFinite)) {
        orbit = enhanced ? value : null;
      } else if (action === "outline") outline = value === true;
      else return;
      render();
      report(q("pose").textContent+". "+q("finding").textContent);
    },
    snapshot:() => ({specimen, saved, orbit, landmark, outline})
  };
});
