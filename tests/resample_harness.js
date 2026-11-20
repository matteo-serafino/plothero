// Drives the dynamic-resample page script (Figure._dynamic_resample_js) in
// Node with a fake Plotly.js, a fake clock, and a recorded fetch, so the
// pan cache can be tested from pytest (see tests/test_resample_js.py).
//
// Usage: node resample_harness.js <script.js> <steps.json> [<base url>]
//
// <script.js> is the page's plot IIFE (Plotly.newPlot + resample script).
// Each step is one of:
//   {"op": "relayout", "range": [a, b]}  zoom/pan the x-axis to [a, b]
//   {"op": "yzoom"}                       relayout that leaves the x-axis alone
//   {"op": "reset"}                       double-click reset (x autorange)
//   {"op": "timers"}                      run the pending debounce timers
//   {"op": "respond", "order": [k, ...]}  answer outstanding fetches
//                                         (all, oldest first, by default)
// Without a base url, a fetch is answered with {x: [x0, x1], y: [0, 0]},
// echoing the requested bounds. With one, it goes to that server for real.
// Prints, as JSON, the list of events (fetch urls, restyles) per step.
'use strict';
const fs = require('fs');

const script = fs.readFileSync(process.argv[2], 'utf8');
const steps = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const base = process.argv[4] || null;

let events = [];
let timers = [];
let outstanding = [];
let onRelayout = null;

const gd = {
  layout: {},
  on(name, fn) { if (name === 'plotly_relayout') onRelayout = fn; },
};
const Plotly = {
  newPlot(id, data, layout) {
    gd.data = data;
    gd.layout = JSON.parse(JSON.stringify(layout));
    gd.layout.xaxis = Object.assign({autorange: true}, gd.layout.xaxis || {});
  },
  restyle(g, update, indices) {
    const x = update.x[0];
    events.push({restyle: indices[0], first: x[0], last: x[x.length - 1], n: x.length});
  },
};
const document = {getElementById: () => gd};
const fakeSetTimeout = (fn) => { timers.push(fn); return timers.length; };
const fakeClearTimeout = (id) => { if (id) timers[id - 1] = null; };
const fakeFetch = (url) => {
  events.push({fetch: url});
  if (base) {
    // Read the whole body here, so a "respond" step only has to wait for
    // this promise and a few ticks for the page script to handle it.
    const p = fetch(base + url.replace(/^\//, '')).then((r) => r.text().then((body) => ({
      ok: r.ok, status: r.status, json: () => Promise.resolve(JSON.parse(body)),
    })));
    outstanding.push({resolve: null, real: p});
    return p;
  }
  return new Promise((resolve) => outstanding.push({resolve, url}));
};
const quiet = {
  info() {}, debug() {},
  warn(...args) { events.push({warn: args.map(String).join(' ')}); },
  error(...args) { events.push({error: args.map(String).join(' ')}); },
};

new Function('document', 'Plotly', 'fetch', 'setTimeout', 'clearTimeout', 'console', script)(
  document, Plotly, fakeFetch, fakeSetTimeout, fakeClearTimeout, quiet);

const settle = () => new Promise((resolve) => setImmediate(resolve));

function echo(url) {
  const q = new URL(url, 'http://h').searchParams;
  return {x: [q.get('x0'), q.get('x1')], y: [0, 0]};
}

(async () => {
  const out = [];
  for (const step of steps) {
    events = [];
    if (step.op === 'relayout') {
      gd.layout.xaxis.range = step.range.slice();
      gd.layout.xaxis.autorange = false;
      onRelayout({'xaxis.range[0]': step.range[0], 'xaxis.range[1]': step.range[1]});
    } else if (step.op === 'yzoom') {
      onRelayout({'yaxis.range[0]': 0, 'yaxis.range[1]': 1});
    } else if (step.op === 'reset') {
      gd.layout.xaxis.autorange = true;
      onRelayout({'xaxis.autorange': true});
    } else if (step.op === 'timers') {
      const due = timers;
      timers = [];
      due.forEach((fn) => fn && fn());
    } else if (step.op === 'respond') {
      const order = step.order || outstanding.map((_, k) => k);
      const answered = order.map((k) => outstanding[k]);
      outstanding = outstanding.filter((_, k) => !order.includes(k));
      for (const req of answered) {
        if (req.real) {
          await req.real.catch(() => {});
        } else {
          req.resolve({ok: true, json: () => Promise.resolve(echo(req.url))});
        }
        for (let k = 0; k < 10; k++) await settle();
      }
    }
    out.push(events);
  }
  process.stdout.write(JSON.stringify(out));
})();
