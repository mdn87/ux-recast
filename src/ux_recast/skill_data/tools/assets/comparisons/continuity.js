(() => {
  'use strict';

  const step = (label, action, value = null) => ({label, action, value});
  const clamp = (n, max) => Math.min(Math.max(n, 0), Math.max(0, max));
  const rect = el => el.getBoundingClientRect();
  const offset = (el, box) => rect(el).top - rect(box).top - box.clientTop;

  function place(box, element, y) {
    const top = box.scrollTop + offset(element, box);
    const exposed = clamp(y, box.clientHeight - rect(element).height);
    box.scrollTop = clamp(top - exposed, box.scrollHeight - box.clientHeight);
  }

  // Focus must not scroll the list a second time. In a short frame the
  // outer document may still need to expose the current control.
  function focusHere(el) {
    el.focus({preventScroll:true});
    const bounds = rect(el);
    const dy = bounds.top < 0 ? bounds.top : Math.max(0, bounds.bottom - innerHeight);
    if (dy) window.scrollBy({top:dy,behavior:'instant'});
  }

  function node(tag, text, attrs = {}) {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
    return el;
  }

  function setup(ctx) {
    const {root, emit, enhanced, reduced, replaying, signal, report} = ctx;
    const host = node('section', null, {class:'ct-demo'});
    const style = node('style', `
      .ct-demo { color:#1b3433; background:#fffaf0; padding:.7em; line-height:1.4;
        overflow-wrap:anywhere; font-family:system-ui,sans-serif; min-width:0 }
      .ct-demo * { box-sizing:border-box; min-width:0; max-width:100% }
      .ct-demo [hidden] { display:none !important }
      .ct-demo :is(h2,h3,p) { margin:.45em 0 }
      .ct-demo h2 { font-size:1.22em; letter-spacing:-.025em }
      .ct-demo :is(button,a,select,input) { font:inherit; color:inherit; min-height:40px }
      .ct-demo :is(button,select,input) { padding:.38em .58em; background:#fffefa;
        border:1px solid #8ba19a; border-radius:.45em; white-space:normal; overflow-wrap:anywhere }
      .ct-demo :is(button,a,select) { cursor:pointer }
      .ct-demo a { display:inline-flex; align-items:center; color:#005e59; text-underline-offset:.18em }
      .ct-demo :is([aria-expanded=true],[aria-pressed=true],.primary) { color:white; background:#006461 }
      .ct-demo :focus-visible, .ct-demo .scroll button:focus { outline:3px solid #b0420a; outline-offset:1px }
      .ct-demo .tools { display:flex; align-items:center; gap:.4em; flex-wrap:wrap; margin:.5em 0 }
      .ct-demo .paper { border:1px solid #b0bdb4; border-radius:.65em; padding:.55em; background:#fffefa }
      .ct-demo .status { font-size:.92em; padding:.4em .6em; border-left:.25em solid #007870; background:#e4f2ea }
      .ct-demo .scroll { height:max(7.4em,clamp(200px,36vh,370px)); overflow:auto; overflow-anchor:none;
        container-type:inline-size;
        overscroll-behavior:contain; scroll-padding:5px; scroll-behavior:auto }
      .ct-demo .line { display:flex; flex-wrap:wrap; align-items:center; gap:.55em; padding:.4em;
        border-bottom:1px solid #c4cfc9 }
      .ct-demo .line span { flex-basis:100%; font-size:.92em }
      .ct-demo .line button { flex:1; text-align:left }
      @container (max-width:17em) {
        .ct-demo .line button { flex-basis:100%; padding-inline:.22em }
      }
      .ct-demo .line small { font-variant-numeric:tabular-nums; font-weight:650 }
      .ct-demo .change { border-inline-start:4px solid #007870; background:#e4f2ea }
      .ct-demo .flyout { position:absolute; z-index:2; overflow:auto; box-shadow:0 5px 16px #173b3430 }
      .ct-demo .stage { position:relative; display:flow-root; min-height:16rem }
      .ct-demo .filters label { flex:1 1 7em; font-size:.92em }
      .ct-demo .filters :is(input,select) { display:block; width:100% }
      .ct-demo .flash { animation:ct-change .25s ease-out }
      .ct-demo .arrive { animation:ct-direction .24s ease-out }
      .ct-demo .reorder { animation:ct-reorder .24s ease-out }
      @keyframes ct-reorder { from { transform:translateY(var(--from)) } }
      .ct-demo .unfold::after { content:""; position:absolute; inset:0; border-radius:inherit;
        pointer-events:none; border:3px solid #007870; animation:ct-open .18s ease-out forwards }
      @keyframes ct-change { from { background-color:#9ad8c2 } }
      @keyframes ct-direction { from { transform:translateX(var(--from)) } }
      @keyframes ct-open { from { clip-path:circle(0% at var(--origin)) } to { clip-path:circle(150% at var(--origin)); opacity:0 } }
      @media (prefers-reduced-motion:reduce) {
        .ct-demo *, .ct-demo .unfold::after { animation:none !important }
      }
      html[data-reduced=true] .ct-demo *, html[data-reduced=true] .ct-demo .unfold::after { animation:none !important }
      @media (forced-colors:active) {
        .ct-demo :is([aria-expanded=true],[aria-pressed=true],.change) { border:3px solid Highlight }
        .ct-demo :focus-visible { outline-color:Highlight }
      }
    `);
    const status = node('p', '', {class:'status'});
    root.append(style, host);
    const say = text => {
      status.textContent = text;
      if (!replaying()) report(text);
    };
    const on = (el, type, listener) => el.addEventListener(type, listener, {signal});
    const button = (text, action, value = null) => {
      const b = node('button', text, {type:'button'});
      on(b, 'click', () => emit(action, value));
      return b;
    };
    const link = (text, action, value = null) => {
      const a = node('a', text, {href:'#'});
      on(a, 'click', e => { e.preventDefault(); emit(action, value); });
      return a;
    };
    const tools = (...items) => {
      const bar = node('div', null, {class:'tools'});
      bar.append(...items);
      return bar;
    };
    const cue = (el, name) => {
      if (enhanced && !reduced() && !replaying()) el.classList.add(name);
    };
    return {host, status, say, button, link, tools, on, cue};
  }

  // The parent owns the URL. Only create a same-document entry on a live
  // departure. An explicit return can reuse that entry on the next visit.
  function historyEntry(ctx, back) {
    let active = false;
    let ownsEntry = false;
    window.addEventListener('popstate', () => {
      ownsEntry = false;
      if (active && !ctx.replaying()) ctx.emit(back);
    }, {signal:ctx.signal});
    function ensureHistory() {
      if (!active || ctx.replaying() || ownsEntry) return;
      history.pushState({continuity:true}, '');
      ownsEntry = true;
    }
    // Rebuild one departure for the final view, never an entry per replayed step.
    ctx.onRestored?.(ensureHistory);
    return open => {
      active = open;
      ensureHistory();
    };
  }

  register('return-to-record', ctx => {
    const {emit, enhanced} = ctx;
    const {host, status, say, button, link, tools, on, cue} = setup(ctx);
    const navigate = historyEntry(ctx, 'return');
    const list = node('section');
    const panel = node('section');
    const heading = node('h2', 'Results', {tabindex:-1});
    const box = node('div', null, {class:'paper scroll', 'data-results':'', role:'region',
      'aria-label':'Matching records', tabindex:-1});
    const filters = tools();
    filters.classList.add('filters');
    function field(label, action, options) {
      const wrap = node('label', label);
      const input = options ? node('select') : node('input', null, {type:'search'});
      input.setAttribute('aria-label',label);
      for (const [key, text] of options || []) input.append(node('option', text, {value:key}));
      on(input, options ? 'change' : 'input', () => emit(action, input.value));
      wrap.append(input);
      filters.append(wrap);
      return input;
    }
    const filter = field('Status', 'filter', [['all','All'],['open','Open'],['closed','Closed']]);
    const search = field('Search', 'query');
    const sort = field('Sort', 'sort', [['newest','Newest'],['oldest','Oldest']]);
    const retry = button('Retry', 'retry');
    const wait = tools(retry, button('Reconnect', 'reconnect'), button('Fresh reply', 'fresh'),
      button('Stale reply', 'stale'), button('Cancel return', 'cancel'));
    const jump = button('Jump to newest', 'jump');
    const insert = button('Insert X', 'insert');
    const wrap = button('Wrap row', 'wrap');
    const shorten = button('Simulate keyboard', 'obstruct');
    const changes = tools(insert, wrap, button('Shift B', 'shift'), shorten, jump, button('Reset list', 'reset'));
    list.append(filters, heading, box, wait);
    const back = link('Return to results', 'return');
    const title = node('h2', '', {tabindex:-1});
    panel.append(title, back, node('p','Change the records while this detail is open.'),
      tools(button('Remove record','remove'), button('Mark closed','close'), button('Revoke access','revoke'),
        button('Remove through end','tail'), button('Empty results','empty')),
      tools(button('Delay reply','delay'), button('Go offline','offline'), button('Fresh reply','fresh'),
        button('Stale reply','stale')));
    host.append(list, panel, status, changes);

    const seed = () => {
      const rows = [];
      for (let i = 1; i <= 32; i++) {
        if (i === 17) rows.push(['A','Bay survey'], ['B','Bay survey'], ['C','Bay channel']);
        rows.push(['R' + String(i).padStart(2,'0'), 'Bay station ' + i]);
      }
      rows.push(['D','Bay archive','closed'], ['E','Marsh watch']);
      return rows.map(([key, name, state='open']) => ({key, name, state}));
    };
    let data, detail, saved, pending, mode, version = 0, activations = 0, additions, obstructed;
    let actions = new Map();
    function matches() {
      const term = search.value.trim().toLowerCase();
      const rows = data.filter(r => !r.revoked && (filter.value === 'all' || r.state === filter.value)
        && r.name.toLowerCase().includes(term));
      return sort.value === 'oldest' ? rows.reverse() : rows;
    }
    function anchor() {
      const visible = [...actions].filter(([, b]) => offset(b, box) >= 0 &&
        offset(b, box) + rect(b).height <= box.clientHeight);
      const pair = visible.find(([, b]) => b === document.activeElement) || visible[0];
      return pair && {key:pair[0], y:offset(pair[1], box)};
    }
    function render(pin, changed = false) {
      const previous = new Map();
      const focused = [...actions].find(([, b]) => b === document.activeElement)?.[0];
      if (changed && enhanced) {
        for (const [key, el] of actions) previous.set(key, offset(el,box));
      }
      actions = new Map();
      const fragment = document.createDocumentFragment();
      for (const row of matches()) {
        const line = node('div', null, {class:'line', 'data-key':row.key});
        const action = node('button', 'Open ' + row.name, {type:'button',
          'aria-description':'Record ' + row.key, 'aria-pressed':row.key === 'A'});
        action.addEventListener('click', () => emit('open', {key:row.key, y:offset(action, box)}));
        line.append(node('small', row.key), action);
        if (row.wrap) line.append(node('span', 'Survey notes updated after the morning inspection.'));
        if (enhanced && row.added) line.classList.add('change');
        actions.set(row.key, action);
        fragment.append(line);
      }
      if (!actions.size) fragment.append(node('p','No matches. Change Status or Search, or reset the list.'));
      box.replaceChildren(fragment);
      if (pin && actions.has(pin.key)) place(box, actions.get(pin.key), pin.y);
      else box.scrollTop = 0;
      if (focused) (actions.get(focused) || heading).focus({preventScroll:true});
      if (changed && enhanced) {
        for (const [key, el] of actions) {
          const y = offset(el, box);
          if (y < 0 || y >= box.clientHeight) continue;
          const old = previous.get(key);
          if (old === undefined) cue(el.parentElement,'flash');
          else if (Math.abs(old - y) > 1) {
            // Move only the key label. The action remains at its final location.
            const label = el.previousElementSibling;
            label.style.setProperty('--from',old > y ? '0.6em' : '-0.6em');
            cue(label,'reorder');
          }
        }
      }
      jump.disabled = !actions.size;
      jump.textContent = additions ? `Jump to newest (${additions} new)` : 'Jump to newest';
      insert.textContent = additions ? 'Prepend another' : 'Insert X';
    }

    function cancel() {
      pending = null;
      mode = 'ready';
      wait.hidden = true;
      box.removeAttribute('aria-busy');
    }
    function reset() {
      navigate(false);
      cancel();
      data = seed();
      additions = 0;
      obstructed = false;
      shorten.setAttribute('aria-pressed', false);
      box.style.height = '';
      detail = saved = null;
      jump.hidden = false;
      panel.hidden = true;
      list.hidden = false;
      filter.value = 'open';
      search.value = 'bay';
      sort.value = 'newest';
      render();
      status.textContent = 'Find record B. Open it, change the list and return.';
    }
    function restore(direct) {
      cancel();
      render();
      const index = saved.keys.indexOf(saved.key);
      const order = [saved.key, ...saved.keys.slice(index + 1), ...saved.keys.slice(0,index).reverse()];
      const key = order.find(id => actions.has(id));
      const target = actions.get(key);
      if (target) place(box, target, saved.y);
      if (direct) focusHere(target || heading);
      const rank = [...actions.keys()].indexOf(key);
      const cue = enhanced && rank !== index ? ` Moved from position ${index + 1} to ${rank + 1}.` : '';
      say(key === saved.key ? `Returned to ${key}. ${actions.size} matches.${cue}`
        : `${saved.key} is unavailable. ${key ? 'Focus moved to ' + key + '.' : 'No previous matches remain.'}`);
      saved = null;
    }
    function change(action) {
      const pin = !detail && anchor();
      const key = action === 'shift' ? 'B' : detail || 'B';
      const row = data.find(r => r.key === key);
      if (action === 'insert') {
        additions++;
        data.unshift({key:additions === 1 ? 'X' : 'X' + additions, name:'Bay arrival ' + additions,
          state:'open', added:true});
      } else if (action === 'wrap') {
        const above = data.find(r => r.key === 'R16');
        if (above) above.wrap = !above.wrap;
      } else if (action === 'shift' && row) {
        data = data.filter(r => r !== row);
        data.splice(Math.min(5, data.length), 0, row);
      } else if (action === 'remove') data = data.filter(r => r !== row);
      else if (action === 'close' && row) row.state = 'closed';
      else if (action === 'revoke' && row) row.revoked = true;
      else if (action === 'tail' && saved) {
        const tail = saved.keys.slice(saved.keys.indexOf(key));
        data = data.filter(r => !tail.includes(r.key));
      } else if (action === 'empty') data = [];
      if (!detail && !pending) render(pin, true);
      insert.textContent = additions ? 'Prepend another' : 'Insert X';
      say(detail ? 'Records updated. Return to check your place.' : `${matches().length} matches · ${additions} new`);
    }

    // Deliberate focus movement invalidates a pending return. Replies never
    // move the user away from a new query or another record.
    on(document, 'focusin', e => {
      if (pending && !wait.contains(e.target)) emit('cancel');
    });
    reset();
    return {
      steps:[
        step('Open record B','open','B'), step('Insert X','insert'), step('Wrap row','wrap'),
        step('Return to B','return'), step('Open B again','open','B'),
        step('Remove B','remove'), step('Delay reply','delay'), step('Return while waiting','return'),
        step('Retry','retry'), step('Receive fresh list','fresh'), step('Ignore stale reply','stale')
      ],
      act(action, value, origin = 'direct') {
        const direct = origin === 'direct';
        if (action === 'reset') { reset(); if (direct) filter.focus(); say(status.textContent); return; }
        if (action === 'open' && !detail) {
          const key = typeof value === 'string' ? value : value?.key;
          const el = actions.get(key);
          if (!el) return;
          cancel();
          const y = offset(el, box);
          saved = {key, keys:[...actions.keys()], y:Number.isFinite(value?.y) ? value.y :
            (y >= 0 && y + rect(el).height <= box.clientHeight ? y : box.clientHeight / 3)};
          detail = key;
          version++;
          activations++;
          navigate(true);
          list.hidden = true;
          jump.hidden = true;
          panel.hidden = false;
          title.textContent = key + ' · ' + el.textContent.slice(5);
          if (direct) title.focus();
          say('Detail open. Return using the link or browser Back.');
        } else if (action === 'return' && detail) {
          navigate(false);
          detail = null;
          panel.hidden = true;
          list.hidden = false;
          jump.hidden = false;
          if (mode === 'ready') restore(direct);
          else {
            pending = version;
            wait.hidden = false;
            box.setAttribute('aria-busy', true);
            if (direct) retry.focus();
            say(mode === 'offline' ? 'Offline. Showing saved results. Retry when connected.'
              : 'Waiting for records. Showing saved results.');
          }
        } else if (['insert','wrap','shift','remove','close','revoke','tail','empty'].includes(action)) {
          change(action);
        } else if (action === 'obstruct') {
          const pin = !detail && anchor();
          obstructed = !obstructed;
          shorten.setAttribute('aria-pressed', obstructed);
          box.style.height = obstructed ? 'max(175px, 5.8em)' : '';
          if (pin) place(box, actions.get(pin.key), pin.y);
          say(obstructed ? 'Shorter viewport simulates a keyboard.' : 'Full results height restored.');
        } else if (action === 'jump' && !detail) {
          cancel();
          const newest = data.find(item => actions.has(item.key));
          if (newest) {
            const target = actions.get(newest.key);
            place(box,target,5);
            if (direct) focusHere(target);
            say('Newest matching record · ' + newest.key);
          }
          else if (direct) heading.focus();
        } else if (['filter','query','sort'].includes(action) && !detail && typeof value === 'string') {
          const pin = action === 'sort' && anchor();
          const field = ({filter,query:search,sort})[action];
          // Native select changes can arrive before focus leaves the pending controls.
          const restoreField = wait.contains(document.activeElement);
          cancel();
          field.value = value;
          render(pin, action === 'sort');
          if (direct && restoreField) field.focus({preventScroll:true});
          say(`${actions.size} matching records.`);
        } else if (action === 'cancel' && pending) {
          const move = wait.contains(document.activeElement);
          cancel();
          saved = null;
          if (direct && move) heading.focus();
          say('Return cancelled. Continue with the saved results.');
        } else if ((action === 'delay' || action === 'offline') && detail) {
          mode = action;
          say(mode === 'offline' ? 'Offline. Last results retained.' : 'Next reply delayed.');
        } else if (action === 'retry' && pending) {
          pending = ++version;
          mode = 'delay';
          say('Request sent. Choose Fresh reply to finish.');
        } else if (action === 'stale' || (action === 'fresh' && value != null && value !== version)) {
          say('Ignored an earlier reply.');
        } else if (action === 'fresh' || action === 'reconnect') {
          if (mode === 'offline' && action === 'fresh') {
            say('Still offline. Reconnect or retry before updating.');
            return;
          }
          if (pending) restore(direct);
          else if (detail) { mode = 'ready'; say('Latest records received.'); }
        }
      },
      snapshot() {
        return {detail, activations, pending, version, mode, additions, obstructed, query:search.value,
          filter:filter.value, sort:sort.value, keys:[...actions.keys()],
          focused:[...actions].find(([, b]) => b === document.activeElement)?.[0] || null};
      }
    };
  });

  register('route-return', ctx => {
    const {host, button, say, tools, status, link, cue, on} = setup(ctx);
    const navigate = historyEntry(ctx, 'back');
    const index = node('div');
    const list = node('div', null, {class:'paper scroll', tabindex:-1});
    const detail = node('section');
    const names = ['Dock access','Visitor center','Safety flags','Local wildlife','Boat rental',
      'Wind forecast','Tide tables','Harbor map','Channel markers','Ferry times','Walking routes','Sunset'];
    const entries = names.map((name, i) => {
      const line = node('div', null, {class:'line'});
      const b = node('button', name, {type:'button'});
      on(b, 'click', () => ctx.emit('visit',{index:i, y:offset(b, list)}));
      line.append(node('small', String(i + 1).padStart(2,'0')), b);
      list.append(line);
      return b;
    });
    index.append(node('h2','Field notes'), list);
    const heading = node('h2', '', {tabindex:-1});
    const copy = node('p');
    const draft = node('input', null, {'aria-label':'Reading note', placeholder:'Reading note'});
    on(draft, 'input', () => ctx.emit('note',draft.value));
    const replies = tools(button('Finish loading','resolve'), button('Earlier reply','stale'),
      button('Fail request','fail'));
    const retry = button('Retry','retry');
    const shortcuts = tools(button(names[6],'visit',6), button(names[7],'visit',7));
    detail.append(heading, link('Back to field notes','back'), copy, replies, retry, shortcuts);
    detail.hidden = true;
    host.append(index, detail, draft, status);
    status.textContent = 'Open an entry. Switch destinations before loading finishes.';
    let route = null, pending = null, serial = 0, y = 0, failed = false, center = 0;
    const notes = [
      'Follow the ramp past the north gate.', 'Maps are available beside the front desk.',
      'Check the signal board at the beach entrance.', 'Look for egrets along the marsh edge.',
      'Collect paddles from the boathouse.', 'A west breeze reaches the bay by noon.',
      'High tide at 08:30. Low tide at 14:45.', 'The ferry leaves from the eastern pier.',
      'The marked channel follows the breakwater.', 'The last crossing leaves at six.',
      'The boardwalk loops past the inlet.', 'Watch from the western lookout.'
    ];
    function arrive(text, direct) {
      heading.classList.remove('arrive');
      heading.style.setProperty('--from', '-.45em');
      heading.textContent = text;
      if (direct) heading.focus();
      cue(heading,'arrive');
    }
    function visit(i, position, direct) {
      if (!Number.isInteger(i) || !entries[i]) return;
      if (!index.hidden) center = list.clientHeight / 3;
      if (route !== i) y = Number.isFinite(position) ? position : center;
      route = i;
      navigate(true);
      pending = ++serial;
      failed = false;
      index.hidden = true;
      detail.hidden = replies.hidden = false;
      retry.hidden = true;
      copy.textContent = 'Choose a reply or switch destinations.';
      arrive('Loading ' + names[i], direct);
      say('Request ' + pending + ' is waiting for a reply.');
    }
    return {
      steps:[step('Open Tide tables','visit',6),step('Switch to Harbor map','visit',7),
        step('Receive first response','resolve',1),step('Finish Harbor map','resolve',2),
        step('Go back','back'),step('Open Tide tables again','visit',6),
        step('Cancel loading','back'),step('Receive late reply','resolve',3)],
      act(action, value, origin = 'direct') {
        const direct = origin === 'direct';
        if (action === 'visit') visit(value?.index ?? value, value?.y, direct);
        else if (action === 'note' && typeof value === 'string') draft.value = value;
        else if (action === 'retry' && failed) visit(route,y,direct);
        else if (action === 'back' && route !== null) {
          const b = entries[route];
          navigate(false);
          pending = route = null;
          failed = false;
          detail.hidden = true;
          index.hidden = false;
          place(list, b, y);
          if (direct) focusHere(b);
          const title = index.firstElementChild;
          title.style.setProperty('--from','.45em');
          cue(title, 'arrive');
          say('Back at ' + b.textContent + ' in Field notes.');
        } else if (action === 'stale' || ((action === 'resolve' || action === 'fail') &&
            (!pending || (value != null && pending !== value)))) {
          say('Ignored the earlier response.');
        } else if ((action === 'resolve' || action === 'fail') && pending) {
          pending = null;
          replies.hidden = true;
          failed = action === 'fail';
          retry.hidden = !failed;
          copy.textContent = failed ? 'Could not load this entry. Retry or return to the list.' : notes[route];
          arrive(names[route], direct);
          say(failed ? 'Request failed. Your note is saved here.' : 'Opened ' + names[route] + '.');
        }
      },
      snapshot:() => ({route:route === null ? 'Field notes' : names[route], pending, failed,
        requests:serial, note:draft.value})
    };
  });

  register('breadcrumb-collapse', ctx => {
    const {enhanced} = ctx;
    const {host, button, say, tools, status, link, on} = setup(ctx);
    const path = ['Archive','Coast','North bay','Pier 4','Buoy log'];
    const nav = node('nav', null, {'aria-label':'Page hierarchy'});
    const heading = node('h2','', {tabindex:-1});
    const text = node('p');
    const home = button('Return to buoy log','return');
    const toggle = button('Show ancestors','toggle');
    let level = path.length - 1, expanded = false;
    function draw() {
      const trail = tools();
      const last = level - 1;
      toggle.textContent = expanded ? 'Hide ancestors' : 'Show ancestors';
      toggle.setAttribute('aria-expanded', expanded);
      const showRoot = enhanced && last >= 2;
      if (showRoot) trail.append(link(path[0],'visit',0));
      if (last >= 1) trail.append(toggle);
      if (expanded) {
        for (let i = showRoot ? 1 : 0; i < last; i++) trail.append(link(path[i],'visit',i));
      }
      if (last >= 0) trail.append(link((enhanced ? '' : 'Parent · ') + path[last],'visit',last));
      trail.append(node('strong',path[level], {'aria-current':'page'}));
      nav.replaceChildren(trail);
      heading.textContent = path[level];
      home.hidden = level === path.length - 1;
      text.textContent = ['Browse all survey regions.', 'Browse shoreline records.', 'Browse stations in the bay.',
        'Browse the pier instruments.', 'Readings from the outer channel buoy.'][level];
    }
    host.append(nav, heading, text, home, status);
    status.textContent = 'A parent link opens a location in the archive. It does not restore a previous visit.';
    draw();
    on(nav, 'keydown', event => {
      if (event.key === 'Escape' && expanded) ctx.emit('toggle');
    });
    return {
      steps:[step('Show ancestors','toggle'),step('Visit Coast','visit',1),
        step('Return to buoy log','return'),step('Show ancestors again','toggle'),
        step('Collapse the trail','toggle')],
      act(action, value, origin = 'direct') {
        const direct = origin === 'direct';
        if (action === 'toggle' && nav.contains(toggle)) {
          expanded = !expanded;
          draw();
          if (direct) toggle.focus();
          say(expanded ? 'Full ancestry shown.' : 'Ancestors collapsed.');
        } else if ((action === 'visit' && Number.isInteger(value) && value >= 0 && value < level)
          || action === 'return') {
          level = action === 'return' ? path.length - 1 : value;
          expanded = false;
          draw();
          if (direct) heading.focus();
          say('Opened ' + path[level] + ' in the archive.');
        }
      },
      snapshot:() => ({current:path[level], ancestors:path.slice(0,level), expanded})
    };
  });
  register('origin-aware-menu', ctx => {
    const {enhanced, emit} = ctx;
    const {host, tools, button, on, cue, say, status} = setup(ctx);
    const sort = button('Newest','toggle','sort');
    const view = button('Grid','toggle','view');
    const triggers = {sort, view};
    const choices = {sort:['Newest','Oldest'], view:['Grid','List']};
    const selected = {sort:'Newest', view:'Grid'};
    const bar = tools(sort,view);
    bar.style.justifyContent = 'space-between';
    const stage = node('div', null, {class:'stage'});
    const panel = node('div', null, {role:'group',class:'paper flyout'});
    panel.style.width = 'min(100%, 11em)';
    const results = node('div', null, {class:'tools'});
    panel.hidden = true;
    stage.append(bar, panel, results);
    host.append(node('h2','Station photos'), stage, status);
    status.textContent = enhanced ? 'Point to a control or activate it. Escape closes the options.'
      : 'Activate a control to show options. Escape closes them.';
    let owner = null, hover = false, candidate = null;
    function paint() {
      sort.textContent = 'Sort by ' + selected.sort;
      view.textContent = 'View as ' + selected.view;
      for (const key of Object.keys(triggers)) triggers[key].setAttribute('aria-expanded', key === owner);
      const names = ['East jetty','Watch post','Tide pool','Lighthouse'];
      if (selected.sort === 'Oldest') names.reverse();
      results.replaceChildren(...names.map((name,i) => {
        const item = node('div', null, {class:'paper'});
        item.style.flex = selected.view === 'Grid' ? '1 1 42%' : '1 1 100%';
        const number = selected.sort === 'Oldest' ? i + 1 : 4 - i;
        item.append(node('small','Plate 0' + number), node('p',name));
        return item;
      }));
    }
    function position() {
      if (!owner) return;
      const b = rect(triggers[owner]), s = rect(stage);
      const edge = owner === 'sort' ? b.left : b.right - panel.offsetWidth;
      const left = clamp(edge - s.left, s.width - panel.offsetWidth);
      const above = b.top;
      const below = innerHeight - b.bottom;
      const up = below < panel.scrollHeight + 12 && above > below;
      panel.style.maxHeight = Math.max(62, (up ? above : below) - 8) + 'px';
      panel.style.left = left + 'px';
      panel.style.top = (up ? b.top - panel.offsetHeight - 5 : b.bottom + 5) - s.top + 'px';
      panel.style.setProperty('--origin', `${clamp(b.left + b.width/2 - s.left - left, panel.offsetWidth)}px ${up ? '100%' : '0%'}`);
    }
    function close(restore) {
      const old = triggers[owner];
      owner = candidate = null;
      hover = false;
      panel.hidden = true;
      paint();
      if (restore && old) old.focus();
    }
    function show(key, pointer, direct = false) {
      owner = key;
      candidate = null;
      hover = pointer;
      paint();
      panel.setAttribute('aria-label',key === 'sort' ? 'Sort order' : 'Layout');
      panel.replaceChildren(...choices[key].map(name => {
        const option = button(name,'select',name);
        option.setAttribute('aria-pressed',name === selected[key]);
        option.style.width = '100%';
        return option;
      }));
      panel.classList.remove('unfold');
      panel.hidden = false;
      position();
      cue(panel,'unfold');
      if (direct && !pointer) panel.querySelector('[aria-pressed=true]').focus();
      say('Choose ' + (key === 'sort' ? 'a sort order.' : 'a layout.'));
    }
    paint();
    // Intent is driven by pointer travel, never a timer. Keep the original
    // flyout until the pointer turns away or explicitly selects its neighbor.
    let prior = null;
    on(stage, 'pointermove', e => {
      if (!enhanced || e.pointerType !== 'mouse' || e.buttons) return;
      const last = prior;
      prior = {x:e.clientX, y:e.clientY};
      const key = Object.keys(triggers).find(k => triggers[k].contains(e.target));
      if (!key || owner === key || (!hover && owner)) {
        if (candidate) emit('cancel-intent');
        return;
      }
      if (hover && last) {
        const r = rect(panel);
        const distance = p => Math.hypot(Math.max(0, r.left-p.x, p.x-r.right),
          Math.max(0, r.top-p.y, p.y-r.bottom));
        if (distance(prior) < distance(last)) {
          if (candidate) emit('cancel-intent');
          return;
        }
      }
      emit(candidate === key ? 'intent' : 'hover',key);
    });
    on(stage, 'pointerleave', () => {
      prior = null;
      if (hover || candidate) emit('leave');
    });
    on(document, 'pointerdown', e => {
      if (owner && !bar.contains(e.target) && !panel.contains(e.target)) emit('leave');
    });
    on(document, 'focusin', e => {
      if (owner && !stage.contains(e.target)) emit('leave');
    });
    on(document,'keydown', e => {
      if (!owner && !candidate) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        emit('close');
      } else if (hover && e.key === 'Tab') emit('leave');
      else if (panel.contains(e.target) && ['ArrowUp','ArrowDown'].includes(e.key)) {
        e.preventDefault();
        emit('next');
      }
    });
    on(window, 'resize',position);
    on(window, 'scroll',position);
    on(window, 'blur', () => { if (owner) emit('leave'); });
    return {
      steps:[step('Open sort','toggle','sort'),step('Switch to view','toggle','view'),
        step('Dismiss','close'),step('Open view again','toggle','view'),step('Use list','select','List'),
        step('Return to view','toggle','view'),step('Use grid','select','Grid')],
      act(action, value, origin = 'direct') {
        const direct = origin === 'direct';
        const valid = value === 'sort' || value === 'view';
        if (action === 'toggle' && valid) {
          if (owner === value && !hover) { close(direct); say('Choices closed.'); }
          else show(value,false,direct);
        } else if (action === 'hover' && valid) {
          if (owner && !hover) return;
          candidate = value;
          if (owner === null) show(value,true);
        } else if (action === 'cancel-intent') {
          candidate = null;
        } else if (action === 'intent' && candidate && candidate === value) {
          show(candidate,true);
        } else if (action === 'select' && owner && choices[owner].includes(value)) {
          selected[owner] = value;
          close(direct);
          say('Showing ' + selected.view.toLowerCase() + ', ' + selected.sort.toLowerCase() + ' first.');
        } else if (action === 'close' || action === 'leave') {
          close(direct && action === 'close' && !hover);
          say('Choices closed.');
        } else if (action === 'next' && owner && direct) {
          const [a,b] = panel.children;
          (document.activeElement === a ? b : a).focus();
        }
      },
      snapshot:() => ({owner, ...selected, hover, candidate})
    };
  });

  register('inline-preview', ctx => {
    const {enhanced, emit} = ctx;
    const {host, button, tools, say, status, on, cue} = setup(ctx);
    const stage = node('div',null,{class:'stage'});
    const source = button('Preview North pier','open');
    const slot = tools(source);
    slot.style.justifyContent = 'flex-end';
    const preview = node('section',null,{class:'paper','aria-label':'North pier preview'});
    const dismiss = button('Dismiss','dismiss');
    const rail = node('div');
    const moveLeft = button(enhanced ? 'Move left' : 'Align left','move','left');
    const moveRight = button(enhanced ? 'Move right' : 'Align right','move','right');
    const controls = tools(dismiss,moveLeft,moveRight);
    const handle = node('strong','North pier');
    const picture = node('div',null, {role:'img','aria-label':'Pier extending across the bay toward a rocky island'});
    picture.style.cssText = 'height:4.5em;border-radius:.3em;background:' +
      'linear-gradient(95deg,transparent 32%,#6f4a2d 32% 42%,transparent 42%) 0 100% / 100% 48% no-repeat,' +
      'radial-gradient(ellipse at 74% 60%,#244c43 0 16%,transparent 17%),' +
      'linear-gradient(#b4dcd5 55%,#347f7d 55%)';
    preview.append(handle,picture, node('p','East side · Low tide'),controls);
    preview.hidden = true;
    rail.style.position = 'relative';
    rail.append(preview,node('p','The survey starts at the north pier and continues south along the sea wall.'),
      node('p','Look for the red mark on the last post. Record the water level before leaving the pier.'));
    stage.append(slot,rail);
    host.append(node('h2','Coastal field guide'),stage,status);
    let open = false, edge = 'right', restoring = false, drag = null;
    source.setAttribute('aria-expanded',false);
    if (enhanced) {
      preview.classList.add('flyout');
      preview.style.width = 'min(89%, 14em)';
      preview.style.top = '0';
      handle.style.cssText = 'display:block;cursor:grab;touch-action:none;padding:.3em';
      on(handle,'pointerdown', e => {
        if (!e.isPrimary || e.button !== 0) return;
        handle.setPointerCapture(e.pointerId);
        drag = e.pointerId;
      });
      on(handle,'pointerup', e => {
        if (drag !== e.pointerId) return;
        drag = null;
        emit('move',e.clientX < rect(rail).left + rail.clientWidth/2 ? 'left' : 'right');
      });
      on(handle,'lostpointercapture', () => { drag = null; });
      on(source,'focus', () => {
        if (!restoring && !open && source.matches(':focus-visible')) emit('open');
      });
      on(source,'pointerenter', e => {
        if (!open && e.pointerType === 'mouse') emit('open');
      });
    }
    function position() {
      if (!open || !enhanced) return;
      preview.style.left = edge === 'left' ? '0' : 'auto';
      preview.style.right = edge === 'right' ? '0' : 'auto';
      preview.style.maxHeight = Math.max(150, innerHeight - Math.max(0,rect(rail).top) - 10) + 'px';
      rail.style.minHeight = preview.offsetHeight + 'px';
    }
    on(window,'resize',position);
    on(document,'keydown',e => {
      if (open && e.key === 'Escape') { e.preventDefault(); emit('dismiss'); }
    });
    status.textContent = enhanced ? 'Preview here. Drag the title or choose an edge.' : 'Open the preview in the article.';
    return {
      steps:[step('Preview the pier','open'),step('Choose left edge','move','left'),
        step('Dismiss preview','dismiss'), step('Preview again','open'),
        step('Choose right edge','move','right'),step('Return to the article','dismiss')],
      act(action,value,origin = 'direct') {
        if (action === 'open') {
          if (open) return;
          open = true;
          source.setAttribute('aria-expanded',true);
          preview.hidden = false;
          position();
          cue(picture,'flash');
          say(enhanced ? 'Preview over the article. Escape to return.' : 'Preview in the article. Escape to return.');
        } else if (action === 'move' && open && ['left','right'].includes(value)) {
          edge = value;
          if (!enhanced) preview.style.textAlign = value;
          position();
          say((enhanced ? 'Preview moved ' : 'Caption aligned ') + edge + '.');
        } else if (action === 'dismiss' && open) {
          drag = null;
          open = false;
          preview.hidden = true;
          rail.style.minHeight = '';
          source.setAttribute('aria-expanded',false);
          restoring = true;
          if (origin === 'direct') focusHere(source);
          restoring = false;
          say('Preview closed. Back at North pier.');
        }
      },
      snapshot:() => ({open, edge})
    };
  });
})();
