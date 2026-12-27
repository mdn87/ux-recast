// Inside an opaque, script-only sandbox. Parent supplies IDs and events, never code.
(() => {
  const root = document.querySelector("#example"), status = document.querySelector("#status");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  let run, controller, demo, extraReduction = false, replay = false;
  const reduced = () => motion.matches || extraReduction;
  function motionChanged() {
    document.documentElement.dataset.reduced = String(reduced());
    demo?.motionChanged?.(reduced());
    if (reduced()) document.getAnimations().forEach(a => a.cancel());
  }
  motion.addEventListener("change", motionChanged);
  const send = (type, detail) => parent.postMessage({type, run, ...detail}, "*");
  const escape = text => String(text).replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  })[c]);
  function publish(event) {
    send("state", {event, snapshot:demo.snapshot(), status:status.textContent});
  }
  function emit(action, value = null, origin = "direct") {
    if (replay || !demo || typeof action !== "string") return;
    const event = structuredClone({action, value});
    demo.act(action, value, origin);
    publish(event);
  }
  window.addEventListener("message", ({source, data}) => {
    if (source !== parent || !data || typeof data.run !== "string") return;
    if (data.type === "start" && !run && examples.has(data.id) && Array.isArray(data.history)) {
      run = data.run;
      extraReduction = data.reduced === true;
      replay = true;
      motionChanged();
      controller = new AbortController();
      status.setAttribute("aria-live", "off");
      const report = msg => {status.textContent = String(msg ?? "");};
      const restored = [];
      demo = examples.get(data.id)({root, enhanced:data.variant === "enhanced", emit, report,
        escape, reduced, signal:controller.signal, replaying:() => replay,
        onRestored:callback => restored.push(callback)});
      for (const event of data.history) demo.act(event.action, event.value, "restore");
      replay = false;
      for (const callback of restored) callback();
      status.setAttribute("aria-live","polite");
      send("ready",{steps:demo.steps, snapshot:demo.snapshot(), status:status.textContent});
      const resize = new ResizeObserver(() => {
        send("height", {pixels:Math.ceil(document.body.getBoundingClientRect().height)});
      });
      resize.observe(document.body);
      controller.signal.addEventListener("abort", () => resize.disconnect(), {once:true});
    } else if (run && run === data.run) {
      if (data.type === "reduce") {
        extraReduction = data.reduced === true;
        motionChanged();
      } else if (data.type === "step" && typeof data.event?.action === "string") {
        emit(data.event.action, data.event.value, "guided");
      }
    }
  });
  window.addEventListener("pagehide", () => controller?.abort());
})();
