// Local, deterministic data fixtures. Only controls dispatch events.
(() => {
  'use strict';

  const step = (label, action, value = null) => ({label, action, value});
  const button = (action, label, value) =>
    `<button type="button" data-do="${action}"${value == null ? '' : ` data-value="${value}"`}>${label}</button>`;
  const styles = `
    .ux-data {
      --ink: #183934; --accent: #006459; --line: #93aaa4; --tint: #dff1e9;
      background: #fffaf0; color: var(--ink); padding: .8rem; line-height: 1.45;
      font-family: system-ui, sans-serif; overflow-wrap: anywhere;
      display: grid; gap: .75rem; grid-template-columns: minmax(0,1fr);
    }
    .ux-data *, .ux-data { box-sizing: border-box; min-width: 0 }
    .ux-data [hidden] { display: none !important }
    .ux-data :is(p,h3,h4,figure) { margin: 0 }
    .ux-data h3 { font-size: 1.1em }
    .ux-data .tools { display: flex; flex-wrap: wrap; align-items: end; gap: .45rem }
    .ux-data label { display: grid; gap: .2em; font-weight: 600; flex: 1 1 9em }
    .ux-data :is(button,input,select) {
      max-width: 100%; min-height: 2.5em; font: inherit; color: inherit;
      border-radius: .45em; border: 1px solid var(--accent); background: #fffefa;
      padding: .35em .55em; white-space: normal; overflow-wrap: anywhere;
    }
    .ux-data :is(input,select) { width: 100%; font-weight: 400; accent-color: var(--accent) }
    .ux-data button { cursor: pointer; font-weight: 600 }
    .ux-data :is([aria-pressed=true],[aria-current=true]) {
      background: var(--tint); text-decoration: underline; text-underline-offset: .2em;
      box-shadow: inset 0 -3px var(--accent);
    }
    .ux-data [aria-invalid=true] { border: 2px dashed #912e15 }
    .ux-data :focus-visible { outline: 3px solid var(--accent); outline-offset: 2px }
    .ux-data .note { padding: .6em .75em; background: var(--tint); border-inline-start: .25em solid var(--accent) }
    .ux-data .scroll { overflow: auto; padding: 6px; border: 1px solid var(--line); border-radius: .5rem }
    .ux-data table { width: 100%; border-collapse: collapse; text-align: right; font: inherit }
    .ux-data caption { text-align: left; font-weight: 600; padding-block-end: .4em }
    .ux-data :is(th,td) { border-bottom: 1px solid var(--line); padding: .35em }
    .ux-data th:first-child { text-align: left }
    .ux-data svg { display: block; max-width: 100%; margin-inline: auto; color: var(--accent) }
    @media (forced-colors: active) {
      .ux-data { --accent: CanvasText; --line: CanvasText }
      .ux-data :focus-visible { outline-color: Highlight }
    }
  `;

  // Markup comes only from fixture constants. User edits stay in values and text nodes.
  function mount({root, enhanced, emit, signal}, markup, css = '') {
    root.innerHTML = `<style>${styles}${css}</style>
      <section class="ux-data${enhanced ? ' extra' : ''}">${markup}</section>`;
    const find = selector => root.querySelector(selector);
    find('.ux-data').addEventListener('click', event => {
      const target = event.target.closest('button[data-do]');
      if (target) emit(target.dataset.do, target.dataset.value ?? null);
    }, {signal});
    return find;
  }

  function write(input, value) {
    if (input.value !== value) input.value = value;
  }

  function reporter(ctx) {
    return text => {
      if (!ctx.replaying()) ctx.report(text);
    };
  }

  register('data-table', ctx => {
    const {root, emit} = ctx;
    const report = reporter(ctx);
    // Store monetary amounts in cents. The input order breaks ties in both directions.
    const rows = [
      {name: 'Alder', price: 125002, count: 12340, change: 375},
      {name: 'Birch', price: 125002, count: 12341, change: -250},
      {name: 'Cedar', price: 125001, count: null, change: 0},
      {name: 'Dune', price: 0, count: 0, change: null},
      {name: 'Elm', price: null, count: 42, change: -1},
    ];
    const headings = {
      'en-US': {price:'Price', count:'Units', change:'Change'},
      'de-DE': {price:'Preis', count:'Stückzahl', change:'Preisänderung'},
      'fr-FR': {price:'Prix', count:'Quantité', change:'Variation du prix'},
    };
    const fields = Object.keys(headings['en-US']);
    const find = mount(ctx, `
      <h3>Stock ledger · USD</h3>
      <div class="tools">
        <label>Filter records<input type="search" autocomplete="off"></label>
        ${button('clear', 'Clear filter')}
        <label>Number format<select>
          <option value="en-US">1,234.56</option><option value="de-DE">1.234,56</option>
          <option value="fr-FR">1 234,56</option>
        </select></label>
      </div>
      <div class="tools">${button('compact','Compact numbers')}
        ${button('columns','Secondary columns')}${button('update','Update Birch')}</div>
      <p data-detail class="note"></p>
      <div class="scroll ledger" tabindex="0" role="region" aria-label="Stock records">
        <table><caption>Inspect a record for exact values</caption>
          <thead><tr><th scope="col">Record</th>${fields.map(key =>
            `<th scope="col" data-key="${key}">${button('sort', '', key)}<span aria-hidden="true"></span></th>`
          ).join('')}</tr></thead><tbody></tbody>
        </table>
        <p hidden>No records match. Clear the filter to restore them.</p>
      </div>`, `
      .ux-data .ledger :is(th,td,button) { white-space: nowrap }
      .ux-data .ledger td { min-width: 8.8em; font-variant-numeric: proportional-nums }
      .ux-data.extra .ledger td { font-variant-numeric: tabular-nums; padding-block: .12em }
      .ux-data.extra .ledger th { padding-block: .15em }
      .ux-data .ledger th span { display:inline-block; width: 1.1em }
      .ux-data .ledger { container-type: inline-size }
      @container (min-width: 29em) {
        .ux-data .ledger th:first-child { position: sticky; left: 0; background: #fffaf0 }
      }
      .ux-data .ledger tr:has([aria-pressed=true]) > * { background: var(--tint) }
    `);
    const filter = find('input'), format = find('select'), body = find('tbody');
    const nodes = new Map();
    for (const row of rows) {
      const tr = body.insertRow();
      tr.innerHTML = `<th scope="row"><button type="button" data-do="inspect" data-value="${row.name}"
        aria-label="Inspect ${row.name}">${row.name}</button></th>`;
      for (const key of fields) tr.insertCell().dataset.key = key;
      nodes.set(row.name, tr);
    }
    let locale = 'en-US', query = '', active = 'Alder', sort = null, direction = 1;
    let compact = false, columnsVisible = false, keys = [];
    function number(row, key, shorten = false) {
      if (row[key] === null) return 'Unknown';
      const money = key !== 'count';
      const value = row[key] / (money ? 100 : 1);
      const options = {
        ...(money ? {style: 'currency', currency: 'USD'} : {}),
        ...(shorten ? {notation: 'compact', maximumSignificantDigits: 3} : {}),
        signDisplay: key === 'change' ? 'exceptZero' : 'auto',
      };
      return new Intl.NumberFormat(locale, options).format(value);
    }
    function orderDescription() {
      return sort ? `${headings[locale][sort]} ${direction === 1 ? 'ascending' : 'descending'}` : 'Original order';
    }
    function render() {
      write(filter, query);
      format.value = locale;
      find('[data-do=compact]').setAttribute('aria-pressed', compact);
      find('[data-do=columns]').setAttribute('aria-pressed', columnsVisible);
      find('caption').textContent = `${orderDescription()} · Inspect a record for exact values`;
      for (const key of fields) {
        const header = find(`th[data-key=${key}]`);
        header.querySelector('button').textContent = headings[locale][key];
        header.lang = locale;
        header.removeAttribute('aria-sort');
        header.querySelector('span').textContent = '';
        if (sort === key) {
          header.setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending');
          header.querySelector('span').textContent = direction === 1 ? ' ↑' : ' ↓';
        }
        for (const cell of root.querySelectorAll(`[data-key=${key}]`)) {
          cell.hidden = key !== 'price' && !columnsVisible;
        }
      }
      const ordered = rows.slice();
      if (sort) ordered.sort((a, b) => {
        if (a[sort] === null || b[sort] === null) return (a[sort] === null) - (b[sort] === null);
        return direction * (a[sort] - b[sort]);
      });
      keys = [];
      const focused = document.activeElement;
      ordered.forEach((row, i) => {
        const tr = nodes.get(row.name);
        if (tr !== body.rows[i]) body.insertBefore(tr, body.rows[i]);
        tr.hidden = !row.name.toLowerCase().includes(query.trim().toLowerCase());
        if (!tr.hidden) keys.push(row.name);
        tr.querySelector('button').setAttribute('aria-pressed', row.name === active);
        fields.forEach((key, j) => { tr.cells[j+1].textContent = number(row, key, compact); });
      });
      if (!ctx.replaying() && body.contains(focused)) {
        if (focused.closest('tr').hidden) filter.focus();
        else if (document.activeElement !== focused) focused.focus();
      }
      find('.ledger p').hidden = keys.length > 0;
      const item = rows.find(row => row.name === active);
      find('[data-detail]').textContent = `${active}${keys.includes(active) ? '' : ' (filtered out)'} · ` +
        `${number(item,'price')} USD · ${number(item,'count')} units · Change ${number(item,'change')} USD`;
    }
    filter.addEventListener('input', () => emit('filter', filter.value));
    format.addEventListener('change', () => emit('locale', format.value));
    render();
    return {
      steps: [
        step('Inspect Birch', 'inspect', 'Birch'), step('Show compact prices', 'compact'),
        step('Sort by source price', 'sort', 'price'), step('Reveal counts and changes', 'columns'),
        step('Update Birch', 'update'), step('Filter to Cedar', 'filter', 'ced'),
        step('Restore the list', 'clear'), step('Inspect Birch again', 'inspect', 'Birch'),
      ],
      act(action, value) {
        switch (action) {
          case 'inspect': if (!keys.includes(value)) return; active = value; break;
          case 'filter': if (typeof value !== 'string') return; query = value; break;
          case 'clear': query = ''; break;
          case 'locale':
            if (typeof value !== 'string' || !Object.hasOwn(headings,value)) return;
            locale = value;
            break;
          case 'compact': compact = !compact; break;
          case 'columns':
            columnsVisible = !columnsVisible;
            if (!columnsVisible && !ctx.replaying() && root.contains(document.activeElement) &&
                document.activeElement.closest('th[data-key]:not([data-key=price])')) {
              find('[data-do=columns]').focus();
            }
            break;
          case 'sort':
            if (!fields.includes(value) || (!columnsVisible && value !== 'price')) return;
            direction = sort === value ? -direction : 1;
            sort = value;
            break;
          case 'update':
            rows[1].price += 100;
            rows[1].change += 100;
            break;
          default: return;
        }
        render();
        report(`${keys.length} of ${rows.length} · ${orderDescription()} · ${find('[data-detail]').textContent}`);
      },
      snapshot: () => ({active, keys: [...keys], query, sort, direction, compact, columnsVisible,
        locale, birchCents: rows[1].price}),
    };
  });

  const dayMs = 86400000;
  const iso = ms => new Date(ms).toISOString().slice(0, 10);
  const zones = ['UTC', 'America/New_York', 'Asia/Tokyo'];

  // Resolve each local midnight independently. A day may have 23 or 25 hours.
  function midnight(ms, zone) {
    const formatter = new Intl.DateTimeFormat('en-US', {
      timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit',
      hourCycle: 'h23', hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
    let guess = ms;
    for (let i = 0; i < 3; i++) {
      const parts = Object.fromEntries(formatter.formatToParts(guess).map(p => [p.type,p.value]));
      const local = Date.UTC(+parts.year, parts.month-1, +parts.day, +parts.hour, +parts.minute, +parts.second);
      if (local === ms) return guess;
      guess += ms - local;
    }
    return null;
  }

  register('date-range', ctx => {
    const {emit, enhanced} = ctx;
    const report = reporter(ctx);
    const find = mount(ctx, `
      <h3>Daily report</h3>
      <p>Use YYYY-MM-DD, from 2000 through 2099. Include both dates.</p>
      <div class="tools">
        <label>Start date<input type="text" data-start aria-describedby="range-message"></label>
        <label>End date<input type="text" data-end aria-describedby="range-message"></label>
      </div>
      <label>Time zone<select>${zones.map(zone => `<option>${zone}</option>`).join('')}</select></label>
      <p id="range-message"></p>
      <div class="tools">${button('apply','Apply range')}${button('restore','Discard edits')}</div>
      <p class="note" data-applied></p>`);
    const seed = {start:'2024-03-09', end:'2024-03-10', zone:'UTC'};
    let draft = {...seed}, applied = null;
    const start = find('[data-start]'), end = find('[data-end]'), zone = find('select');
    const human = new Intl.DateTimeFormat('en-US', {timeZone:'UTC', dateStyle:'long'});
    const parse = text => {
      if (!/^20\d\d-\d\d-\d\d$/.test(text)) return null;
      const ms = Date.parse(text + 'T00:00:00Z');
      return Number.isFinite(ms) && iso(ms) === text ? ms : null;
    };
    function render(commit = false) {
      write(start, draft.start);
      write(end, draft.end);
      zone.value = draft.zone;
      const a = parse(draft.start), b = parse(draft.end);
      const reversed = a !== null && b !== null && a > b;
      start.setAttribute('aria-invalid', a === null || reversed);
      end.setAttribute('aria-invalid', b === null || reversed);
      let message;
      if (a === null || b === null) {
        message = `Enter a valid ${a === null ? 'start' : 'end'} date in YYYY-MM-DD. Check the year and leap day.`;
      } else if (reversed) {
        message = 'The start date must come before or on the end date.';
      } else {
        const from = midnight(a, draft.zone), until = midnight(b + dayMs, draft.zone);
        if (from === null || until === null) {
          message = 'Midnight is unavailable. Choose another time zone.';
        } else {
          const hours = (until - from) / 3600000;
          const stamp = ms => new Date(ms).toISOString().slice(0,16).replace('T',' ');
          const interval = `${hours} hours · ${stamp(from)} to ${stamp(until)} UTC (end excluded)`;
          if (commit) applied = {...draft, interval};
          message = enhanced ? `${human.format(a)} through ${human.format(b)} · ${interval}` :
            `${hours} hours across the selected dates.`;
        }
      }
      find('#range-message').textContent = `${draft.zone} · ${message}`;
      find('[data-applied]').textContent = applied ?
        `Applied ${applied.start} through ${applied.end} · ${applied.zone} · ${applied.interval}` :
        'No range applied.';
      return find('#range-message').textContent;
    }
    start.addEventListener('input', () => emit('start', start.value));
    end.addEventListener('input', () => emit('end', end.value));
    zone.addEventListener('change', () => emit('zone', zone.value));
    render();
    return {
      steps: [
        step('Enter an ambiguous date', 'start', '03/04/24'), step('Try applying it', 'apply'),
        step('Choose leap day', 'start', '2024-02-29'), step('Cross the clock change', 'zone', 'America/New_York'),
        step('Apply corrected dates', 'apply'), step('Reverse the range', 'end', '2024-02-27'),
        step('Restore applied values', 'restore'),
      ],
      act(action,value) {
        if ((action === 'start' || action === 'end') && typeof value === 'string') draft[action] = value;
        else if (action === 'zone' && zones.includes(value)) draft.zone = value;
        else if (action === 'restore') {
          const {start,end,zone} = applied || seed;
          draft = {start,end,zone};
        } else if (action !== 'apply') return;
        const before = applied;
        const status = render(action === 'apply');
        report(applied !== before ? find('[data-applied]').textContent : status);
      },
      snapshot: () => ({...draft, applied: applied && {...applied}}),
    };
  });

  register('series-change', ctx => {
    const {enhanced, reduced, replaying} = ctx;
    const report = reporter(ctx);
    const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
    const readings = [8,0,null,12,14,9,25,32,26,18,14,7];
    let full = false;
    const find = mount(ctx, `
      <h3>Workshop solar · 2024</h3>
      <div class="tools">${button('range','First half','half')}${button('range','Full year','year')}</div>
      <figure><figcaption></figcaption><div data-chart></div></figure>
      <table><caption>Solar output · kWh</caption>
        <thead><tr><th scope="col">Month</th><th scope="col">kWh</th></tr></thead><tbody></tbody>
      </table>`, `
      .ux-data [data-chart] svg { width:100%; max-width:32rem }
      .ux-data [data-chart] text { font: 10px system-ui; fill: currentColor }
      @keyframes ux-data-scale { from { transform: scale(var(--old-x),var(--old-y)) } }
      @keyframes ux-data-in { from { opacity: 0 } }
      @media (prefers-reduced-motion: no-preference) {
        html:not([data-reduced=true]) .ux-data .rescale {
          transform-origin: 30px 116px; animation: ux-data-scale .35s ease-out;
        }
        html:not([data-reduced=true]) .ux-data .incoming { animation: ux-data-in .35s ease-in }
      }
    `);
    function render(animate) {
      const max = full ? 40 : 20, count = full ? 12 : 6;
      const points = [], incoming = [], lines = [], labels = [], rows = [], continuation = [];
      let segment = [];
      for (let i = 0; i < count; i++) {
        const x = 30 + 240 * i / (count-1);
        const month = months[i];
        if (readings[i] === null) {
          if (segment.length) lines.push(segment);
          segment = [];
          labels.push(`<text x="${x}" y="58" text-anchor="middle">Gap</text>`);
        } else {
          const y = 116 - readings[i] * 100 / max;
          const group = i < 6 ? points : incoming;
          group.push(`<circle cx="${x}" cy="${y}" r="3" data-month="${month}"/>`);
          if (i <= 5) segment.push(`${x},${y}`);
          if (full && i >= 5) continuation.push(`${x},${y}`);
        }
        if (!full || i % 2 === 0 || i === count-1) {
          labels.push(`<text x="${x}" y="133" text-anchor="middle">${month}</text>`);
        }
        rows.push(`<tr><th scope="row">${month}</th><td>${readings[i] ?? 'Missing'}</td></tr>`);
      }
      if (segment.length) lines.push(segment);
      const title = `Jan–${months[count-1]} · 0–${max} kWh · March missing`;
      find('figcaption').textContent = title;
      find('[data-value=year]').setAttribute('aria-pressed', full);
      find('[data-value=half]').setAttribute('aria-pressed', !full);
      find('tbody').innerHTML = rows.join('');
      const chart = find('[data-chart]');
      const rect = chart.getBoundingClientRect();
      const visible = rect.bottom > 0 && rect.top < window.innerHeight && rect.width > 0;
      const move = animate && enhanced && visible && !reduced() && !replaying() && !document.hidden;
      const stroke = line => `<polyline points="${line.join(' ')}" fill="none" stroke="currentColor" stroke-width="2"/>`;
      // Only January through June have previous coordinates. Reveal the rest at their true values.
      chart.innerHTML = `
        <svg viewBox="0 0 290 140" role="img" aria-label="Workshop solar. ${title}. Exact values in table.">
          ${[0,1,2].map(n => `<path d="M24 ${116-50*n}H280" stroke="currentColor" opacity=".45"/>
            <text x="2" y="${119-50*n}">${n*max/2}</text>`).join('')}
          ${labels.join('')}
          <g class="${move ? 'rescale' : ''}" style="--old-x:${full ? 11/5 : 5/11};--old-y:${full ? 2 : .5}" fill="currentColor">
            ${lines.map(stroke).join('')}
            ${points.join('')}
          </g>
          ${full ? `<g class="${move ? 'incoming' : ''}" fill="currentColor">
            ${stroke(continuation)}${incoming.join('')}
          </g>` : ''}
        </svg>`;
      return title;
    }
    for (const event of ['animationend','animationcancel']) {
      find('[data-chart]').addEventListener(event, e => e.target.classList.remove('rescale','incoming'));
    }
    render(false);
    return {
      steps: [
        step('Expand the axis', 'range','year'), step('Return to June', 'range','half'),
        step('Compare the winter months', 'range','year'), step('Restore the first half', 'range','half'),
      ],
      act(action, value) {
        if (action !== 'range' || !['year','half'].includes(value)) return;
        const previous = full;
        full = value === 'year';
        report(render(previous !== full));
      },
      snapshot: () => ({unit:'kWh', max:full ? 40 : 20, values:readings.slice(0,full ? 12 : 6)}),
    };
  });

  // Original diagrams use the same small arrays as the text and the import operation.
  register('show-consequence', ctx => {
    const {enhanced} = ctx;
    const report = reporter(ctx);
    const north = ['North'], add = [...north, 'South'], replace = ['South'];
    const before = ['Alder','Birch','Cedar'], after = ['Dune',...before];
    const diagram = (label, drawing, facts) => enhanced ? `
      <svg viewBox="0 0 300 112" role="img" aria-label="${label}">
        <g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">
          ${drawing}
        </g>
      </svg>` : `<dl class="key">${facts.map(([title,value]) =>
        `<dt>${title}</dt><dd>${value}</dd>`).join('')}</dl>`;
    const tag = (x,y,label) => `<text x="${x}" y="${y}" text-anchor="middle"
      stroke="none" fill="currentColor">${label}</text>`;
    const sheet = (x,name) => `<g transform="translate(${x} 9)">
      <path d="M0 0h29l11 11v43H0ZM29 0v11h11M6 20h28M6 30h28M6 40h28M16 20v20"/>
      ${tag(20,69,name)}</g>`;
    const list = (x,items) => items.map((name,i) => {
      // Reserve space for the insertion so the same record stays on the same line.
      const y = 4 + (after.length - items.length + i) * 21;
      return `<rect x="${x}" y="${y}" width="95" height="18" rx="4"
        stroke-width="${name === 'Birch' ? 3 : 1}" />
        ${tag(x+47,y+13,name === 'Birch' ? '✓ Birch' : name)}`;
    }).join('');
    const find = mount(ctx, `
      <h3>Import South into a workbook</h3>
      <div class="tools">${button('text','Text only')}${button('large','Enlarge text')}</div>
      <div class="explanations">
        <article>
          <h4>1. What happens to North?</h4>
          ${diagram('Add keeps North and adds South. Replace leaves only South.',
            sheet(22,add[0]) + sheet(92,add[1]) + sheet(210,replace[0]) +
            '<path d="M158 8v94M72 37h10m-5 -5v10"/>' + tag(77,101,'Add') + tag(230,101,'Replace'),
            [['Add',add.join(' + ')],['Replace',replace[0]]])}
          <p>Add keeps North and creates a second sheet, South. Replace removes North and leaves only South.</p>
          <div class="tools">${button('add','Add sheet')}${button('replace','Replace sheet')}${button('undo','Undo import')}</div>
          <p class="note" data-sheets></p>
        </article>
        <article>
          <h4>2. Why is the list empty?</h4>
          ${diagram('A filter hides both sheets in one workbook. The other workbook has no sheets.',
            '<path d="M150 8v94M27 16h92L84 48v19l-16 7V48ZM202 13h36l12 12v47h-48Z' +
            'M238 13v12h12M214 48h24m-12 -12v24"/>' +
            tag(75,94,`0 of ${add.length} visible`) + tag(225,94,'0 sheets'),
            [['Filtered',`0 of ${add.length} visible`],['Empty','0 sheets']])}
          <p>No matches? Clear the filter to see both sheets. No data? Import a sheet to get started.</p>
        </article>
        <article>
          <h4>3. Which row is selected?</h4>
          ${diagram('Birch moves from row two to row three when Dune enters above Alder. Birch remains selected.',
            list(13,before) + list(192,after) + '<path d="M111 55H186m-7 -6 7 6-7 6"/>' +
            tag(60,104,'Before') + tag(240,104,'After'),
            [['Before',before.join(', ')],['After',after.join(', ')]])}
          <p>Birch stays selected as Dune enters at the top. Its row number changes from two to three.</p>
        </article>
      </div>`, `
      .ux-data .explanations, .ux-data .explanations article { display:grid; gap:.55em }
      .ux-data .explanations article { padding-block-start:.55em; border-top:1px solid var(--line) }
      .ux-data .explanations.large { font-size: 1.5em }
      .ux-data .explanations svg { width:100%; max-width:21rem; font: 12px system-ui }
      .ux-data .explanations .key {
        display:grid; grid-template-columns:1fr 2fr; gap:.3em; margin:0;
        border:1px solid var(--line); padding:.5em; border-radius:.4em;
      }
      .ux-data .explanations dt { font-weight:600 }
      .ux-data .explanations dd { margin:0 }
      .ux-data .explanations.text :is(svg,.key) { display:none }
    `);
    const panel = find('.explanations');
    let sheets = north, textOnly = false, large = false, imports = 0;
    function render() {
      panel.classList.toggle('text', textOnly);
      panel.classList.toggle('large', large);
      find('[data-do=text]').setAttribute('aria-pressed', textOnly);
      find('[data-do=large]').setAttribute('aria-pressed', large);
      find('[data-sheets]').textContent = `Workbook · ${sheets.join(' + ')}. ` +
        (sheets === north ? 'Choose an import.' : 'Undo before another import.');
    }
    render();
    return {
      steps: [
        step('Keep North and add South', 'add'), step('Undo the addition','undo'),
        step('Replace North with South','replace'), step('Check the text alone','text'),
        step('Restore North','undo'), step('Add South again','add'),
      ],
      act(action) {
        if (action === 'add' || action === 'replace') {
          if (sheets !== north) return report('Undo the previous import first.');
          sheets = action === 'add' ? add : replace;
          imports++;
        } else if (action === 'undo') sheets = north;
        else if (action === 'text') textOnly = !textOnly;
        else if (action === 'large') large = !large;
        else return;
        render();
        report(find('[data-sheets]').textContent);
      },
      snapshot: () => ({sheets:[...sheets], textOnly, large, imports}),
    };
  });

  register('live-reading', ctx => {
    const {enhanced} = ctx;
    const report = reporter(ctx);
    const lines = [
      '07:10 · The first truck has arrived at the north gate.',
      '07:16 · Team two is moving the empty pallets inside.',
      '07:23 · The driver signed for the first delivery.',
      '07:30 · Loading has paused for a safety check.',
      '07:32 · Both ramps are clear. Loading can resume.',
      '07:40 · The crew is counting the remaining crates.',
    ];
    const find = mount(ctx, `
      <h3>Receiving log</h3>
      <p>${enhanced ? 'Resume to follow incoming updates. Pause to hold your place.' :
        'Refresh to read new entries. Resume to refresh and jump to the latest.'}</p>
      <div class="scroll transcript" role="region" aria-label="Transcript" tabindex="0">
        ${lines.map(line => `<p>${line}</p>`).join('')}
      </div>
      <p class="note" data-count></p>
      <div class="tools">${button('pause','Pause following')}${button('refresh','Refresh')}
        ${button('resume','Resume following')}</div>
      <div class="tools">${button('append','Append update')}${button('complete','Complete update')}</div>`, `
        .ux-data .transcript { height: 10em; overflow-anchor: none; background: #fffefa }
        .ux-data .transcript p { padding: .55em; border-bottom: 1px solid var(--line) }
      `);
    const log = find('.transcript');
    const updates = [];
    let paused = false, sinceRefresh = 0;
    const count = () => {
      const mode = paused ? 'Paused' : enhanced ? 'Live updates' : 'Manual refresh';
      find('[data-count]').textContent =
        `${mode} · ${sinceRefresh} ${sinceRefresh === 1 ? 'change' : 'changes'} since refresh`;
      find('[data-do=pause]').setAttribute('aria-pressed', paused);
    };
    function publish(jump, automatic = false) {
      // Keep the reader's text nodes in place, even when a selected count finishes.
      const top = log.scrollTop;
      for (const item of updates) {
        if (!item.node) {
          item.node = document.createElement('p');
          item.node.append(`Delivery ${item.id} · `);
          item.suffix = document.createElement('span');
          item.node.append(item.suffix);
          log.append(item.node);
        }
        const suffix = item.complete ? `${item.total} crates received.` : `${String(item.total).slice(0,-1)}… counting`;
        if (automatic && selectionInLog() && window.getSelection().containsNode(item.suffix, true)) continue;
        if (item.suffix.textContent !== suffix) item.suffix.textContent = suffix;
      }
      log.scrollTop = jump ? log.scrollHeight : top;
    }
    // A click on the fixture controls must not collapse a selection in the log.
    const selectionInLog = () => {
      const selection = window.getSelection();
      return selection && !selection.isCollapsed && log.contains(selection.anchorNode);
    };
    find('.ux-data').addEventListener('mousedown', event => {
      if (event.target.closest('button') && selectionInLog()) event.preventDefault();
    });
    log.scrollTop = log.scrollHeight;
    count();
    return {
      steps: [
        step('Hold the reading position','pause'), step('Receive a partial count','append'),
        step('Finish the count','complete'), step('Catch up','resume'),
        step('Receive the next count','append'), step('Refresh the transcript','refresh'),
      ],
      act(action) {
        let message;
        if (action === 'pause') {
          paused = true;
          message = 'Following paused.';
        } else if (action === 'resume' || action === 'refresh') {
          if (action === 'resume') paused = false;
          sinceRefresh = 0;
          publish(action === 'resume');
          message = action === 'resume' ? 'Showing the latest entry.' : 'Transcript refreshed.';
        } else if (action === 'append' || action === 'complete') {
          const last = updates.at(-1);
          if (action === 'append') {
            if (last && !last.complete) return report('Complete the current count first.');
            updates.push({id:updates.length+1, total:18+updates.length, complete:false});
          } else {
            if (!last || last.complete) return report('Append a new count first.');
            last.complete = true;
          }
          sinceRefresh++;
          const selection = window.getSelection();
          const editingSelectedText = action === 'complete' && last.suffix &&
            selectionInLog() && selection.containsNode(last.suffix, true);
          if (!paused && enhanced && !editingSelectedText) {
            const atEnd = log.scrollHeight - log.clientHeight - log.scrollTop <= 1;
            publish(atEnd && !selectionInLog(), true);
          }
          message = editingSelectedText ? 'Count complete. Refresh to update the selected text.' :
            action === 'append' ? 'New delivery count.' : 'Delivery count completed.';
        } else return;
        count();
        report(message);
      },
      snapshot: () => ({paused, sinceRefresh, deliveries:updates.length, complete:updates.at(-1)?.complete ?? false}),
    };
  });

  register('media-seek', ctx => {
    const {enhanced, emit} = ctx;
    const report = reporter(ctx);
    const chapters = [
      {name:'Trailhead', start:0, caption:'The trail begins below the trees.'},
      {name:'Bridge', start:30, caption:'A footbridge crosses the river.'},
      {name:'Lookout', start:60, caption:'Clouds drift over the summit.'},
    ];
    const clock = seconds => `0${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`;
    const chapter = seconds => chapters.filter(item => item.start <= seconds).at(-1);
    const find = mount(ctx, `
      <h3>Ridge walk · silent timeline</h3>
      <p data-position class="note"></p>
      <p data-caption></p>
      <div class="tools" role="group" aria-label="Jump to chapter">
        ${chapters.map(item => `<button type="button" data-do="chapter" data-value="${item.name}"
          aria-description="Jump to ${clock(item.start)}">${item.name}
          <span aria-hidden="true">${clock(item.start)}</span></button>`).join('')}
      </div>
      <label>Seek by five seconds<input type="range" min="0" max="90" step="5" value="0"></label>
      <p data-preview></p>
      <div class="tools">${button('confirm','Confirm seek')}${button('cancel','Cancel seek')}</div>
      <div class="tools">${button('captions','Captions')}${button('unknown','Unknown duration')}</div>
      <p data-help></p>`, `
        .ux-data [data-position], .ux-data [data-preview] { font-variant-numeric: tabular-nums }
        .ux-data [data-do=chapter] span { display:block; font-weight:400; font-variant-numeric:tabular-nums }
        .ux-data.extra [data-preview] { border:1px dashed var(--accent); padding:.6em }
    `);
    const slider = find('input');
    let position = 0, preview = null, unknown = false, captions = false, limit = 90;
    function render() {
      const current = chapter(position);
      const target = preview ?? position;
      const stamp = `${clock(position)} · ${current.name}`;
      find('[data-position]').textContent = `Position ${stamp} · ${unknown ? 'Length unknown' : '01:30 total'}`;
      find('[data-caption]').hidden = !captions;
      find('[data-caption]').textContent = current.caption;
      find('[data-do=captions]').setAttribute('aria-pressed', captions);
      find('[data-do=unknown]').setAttribute('aria-pressed', unknown);
      for (const item of chapters) {
        find(`[data-value="${item.name}"]`).setAttribute('aria-current', item === current);
      }
      slider.max = String(limit);
      slider.value = String(target);
      slider.setAttribute('aria-valuetext', `${preview === null ? 'Position' : 'Preview'} ${clock(target)}`);
      let prompt = 'Choose a chapter or adjust the slider.';
      if (preview !== null) {
        prompt = `Preview only · ${clock(target)}`;
        if (enhanced) {
          prompt += ` · ${chapter(target).name}`;
          if (captions) prompt += ` · ${chapter(target).caption}`;
        }
      }
      find('[data-preview]').textContent = prompt;
      find('[data-help]').textContent = (unknown ? `Indexed through ${clock(limit)}. ` : '') +
        'Arrow keys preview. Enter confirms. Escape cancels.';
      return stamp;
    }
    slider.addEventListener('input', () => emit('preview', slider.valueAsNumber));
    slider.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === 'Escape') {
        event.preventDefault();
        emit(event.key === 'Enter' ? 'confirm' : 'cancel');
      }
    });
    slider.addEventListener('pointercancel', () => emit('cancel'));
    render();
    return {
      steps: [
        step('Hide the total length','unknown'), step('Jump to the bridge','chapter','Bridge'),
        step('Preview another moment','preview',45), step('Cancel the preview','cancel'),
        step('Show captions','captions'), step('Preview the lookout','preview',60),
        step('Confirm the new position','confirm'),
      ],
      act(action,value) {
        switch (action) {
          case 'chapter': {
            const selected = chapters.find(item => item.name === value);
            if (!selected) return;
            position = selected.start;
            preview = null;
            break;
          }
          case 'preview':
            if (!Number.isInteger(value) || value < 0 || value > limit || value % 5) return;
            preview = value;
            break;
          case 'unknown':
            unknown = !unknown;
            // The chapter index establishes a seekable portion even without a duration.
            limit = unknown ? Math.max(position, chapters.at(-1).start) : 90;
            preview = null;
            break;
          case 'captions': captions = !captions; break;
          case 'confirm': position = preview ?? position; preview = null; break;
          case 'cancel': preview = null; break;
          default: return;
        }
        const stamp = render();
        report(action === 'preview' ? `Preview ${clock(preview)}. Position unchanged.` :
          `${action === 'cancel' ? 'Seek cancelled. ' : ''}Position ${stamp}.`);
      },
      snapshot: () => ({position, preview, unknown, limit, captions, chapter:chapter(position).name}),
    };
  });
})();
