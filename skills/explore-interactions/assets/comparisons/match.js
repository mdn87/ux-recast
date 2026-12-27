// Offline scenario search v1. The vocabulary lives in scenarios.json.
// Tests compare the complete result with ux_recast.scenarios for both views.
(() => {
  "use strict";

  function tokens(text, spec) {
    const words = text.normalize("NFKC").match(/[\p{L}\p{N}]+/gu) || [];
    return words.map(word => Array.from(word, c => spec.lowercase[c] || c).join(""));
  }

  function lookup(catalog, name) {
    const ids = [];
    for (const entry of catalog.entries) {
      const terms = [entry.id, entry.title, ...entry.sources];
      if (entry.legacy) terms.push(entry.legacy.title);
      if (terms.some(t => tokens(t, catalog.matching).join(" ") === name)) ids.push(entry.id);
    }
    if (ids.length) return ids;
    let key = name.replaceAll(" ", "-");
    const seen = new Set();
    while (Object.hasOwn(catalog.redirects, key)) {
      if (seen.has(key)) throw new Error("Redirect cycle");
      seen.add(key);
      key = catalog.redirects[key];
    }
    return seen.size ? [key] : null;
  }

  function concepts(raw, spec) {
    const longest = Math.max(...Object.keys(spec.aliases).map(a => a.split(" ").length));
    const words = [];
    for (let i = 0; i < raw.length;) {
      for (let size = Math.min(longest, raw.length - i); size > 0; size--) {
        const phrase = raw.slice(i, i + size).join(" ");
        const alias = Object.hasOwn(spec.aliases, phrase);
        if (alias || size === 1) {
          const word = alias ? spec.aliases[phrase] : phrase;
          if (!spec.stopwords.includes(word)) words.push(word);
          i += size;
          break;
        }
      }
    }
    return words;
  }

  function contains(words, phrases) {
    const padded = " " + words.join(" ") + " ";
    return phrases.some(p => padded.includes(" " + p + " "));
  }

  function rank(rule, words, present, scoring) {
    let best = {score: 0};
    if (rule.qualifier.length && !rule.qualifier.some(w => present.has(w))) return best;
    const [objects, actions] = rule.required.map(group => group.filter(w => present.has(w)));
    for (const obj of objects) {
      for (const action of actions) {
        if (obj === action) continue;
        const complete = rule.phrases.some(p =>
          (p === obj + " " + action || p === action + " " + obj) && contains(words, [p]));
        let score = complete ? scoring.phrase : scoring.assembled;
        const detail = [obj, action];
        const groups = [rule.symptoms, ...rule.context.slice(0, 2)];
        for (const [index, group] of groups.entries()) {
          const term = group.find(w => present.has(w) && !detail.includes(w));
          if (term) {
            detail.push(term);
            score += index === 0 ? scoring.symptom : scoring.context;
          }
        }
        if (score > best.score) {
          best = {score, intent: rule.name, reason: rule.name + " (" + detail.join(", ") + ")."};
        }
      }
    }
    return best;
  }

  window.scenarioSearch = (catalog, query, {surface = "web", family = null, ids = null} = {}) => {
    const spec = catalog.matching;
    const scoring = spec.scoring;
    const raw = tokens(query, spec);
    const direct = lookup(catalog, raw.join(" "));
    const words = concepts(raw, spec);
    const conflict = contains(raw, spec.conflicts) || contains(words, spec.conflicts);
    const present = new Set(words.filter((w, i) => !i || !spec.negations.includes(words[i - 1])));
    const allowed = ids === null ? null : new Set(ids);
    const matches = [];
    let hints = [];
    const skipped = surface === "web" ? "" : " Execution skipped on " + surface + ". Comparisons run on the web only.";
    for (const entry of catalog.entries) {
      if ((allowed && !allowed.has(entry.id)) || !entry.surfaces.includes(surface)) continue;
      const families = [...entry.families, entry.legacy?.family || ""];
      if (family && !families.some(f => f.toLowerCase() === family.toLowerCase())) continue;
      let best = {score: 0};
      if (direct) {
        if (!direct.includes(entry.id)) continue;
        best = {score: scoring.exact, intent: entry.title, reason: "Exact catalog lookup."};
      } else {
        if (conflict || entry.kind === "caution" || contains(words, entry.exclusions)) continue;
        for (const rule of entry.intents.concat((entry.exercises || []).map(e => e.intent))) {
          if (rule.required.some(group => group.some(w => present.has(w)))) hints.push(...entry.families);
          const candidate = rank(rule, words, present, scoring);
          if (candidate.score > best.score) best = candidate;
        }
        if (best.score < scoring.minimum) continue;
      }
      matches.push({...JSON.parse(JSON.stringify(entry)), ...best, reason: best.reason + skipped,
        execution: !skipped && entry.kind === "comparison" ? "available" : "skipped"});
    }
    matches.sort((a, b) => b.score - a.score || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
    let reason;
    if (matches.length) {
      reason = "Matched local scenarios.";
      hints = [];
    } else if (direct) {
      reason = "This entry is outside the selected view. Clear filters or browse another surface.";
    } else if (conflict) {
      reason = "The query describes a different domain. Describe a UI task or browse a family.";
    } else if (present.size === 1 && present.has("focus")) {
      reason = "For focus, name a menu trigger, list row or route and what went wrong.";
      hints = ["Continuity", "Layout"];
    } else if (hints.length) {
      reason = "Add the control, action and a symptom, or browse a related family.";
    } else {
      reason = words.length ? "No local task recognized for “" + words[0] + "”." : "No task terms found.";
      reason += " Clear filters, browse a family or record a gap.";
    }
    return {matches: direct ? matches : matches.slice(0, scoring.limit), total: matches.length,
      families: [...new Set(hints)].slice(0, 2), reason: reason + skipped};
  };
})();
