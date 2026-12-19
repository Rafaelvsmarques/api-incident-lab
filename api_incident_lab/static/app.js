'use strict';
const el = id => document.getElementById(id);
let scenarios = [];
let current = null;

async function api(path, init) {
  const response = await fetch(path, init);
  if (!response.ok) {
    const body = await response.json();
    throw Error(body.error || 'Request failed');
  }
  return response.json();
}
function put(id, value) { el(id).textContent = value; }
function rowOf(parent, values) {
  const row = document.createElement('tr');
  for (const value of values) {
    const cell = document.createElement('td');
    if (value instanceof Node) cell.append(value); else cell.textContent = value;
    row.append(cell);
  }
  parent.append(row);
}
function showReport(report) {
  current = report;
  el('empty').hidden = true;
  el('report').hidden = false;
  el('export').disabled = false;
  put('final-status', String(report.final_status).toUpperCase());
  put('outcome', report.outcome.toUpperCase());
  put('meta', report.scenario + '  •  ' + report.duration_ms + ' ms  •  ' + report.id);
  put('cause', report.root_cause_hypothesis);
  put('recommendation', report.recommendation);
  el('trace').replaceChildren();
  report.attempts.forEach(a => rowOf(el('trace'), [
    a.number, String(a.status).toUpperCase(), a.duration_ms + ' ms',
    a.next_retry_ms === null ? '—' : a.next_retry_ms + ' ms'
  ]));
}
async function refresh() {
  const [metrics, incidents] = await Promise.all([api('/api/metrics'), api('/api/incidents')]);
  put('total', metrics.total);
  put('successful', metrics.successful);
  put('recovered', metrics.recovered + ' recovered by retry');
  put('failed', metrics.failed);
  put('avg', metrics.avg_duration_ms + ' ms');
  el('history').replaceChildren();
  if (!incidents.length) rowOf(el('history'), ['No runs yet', '—', '—', '—', '—']);
  for (const item of incidents) {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'secondary'; button.textContent = 'View report';
    button.addEventListener('click', () => showReport(item));
    rowOf(el('history'), [new Date(item.timestamp).toLocaleTimeString(), item.scenario,
      item.outcome, item.duration_ms + ' ms', button]);
  }
}
function updateExpected() {
  const selected = scenarios.find(s => s.id === el('scenario').value);
  if(selected) put('expected', 'Expected response: ' + selected.expected);
}
el('scenario').addEventListener('change', updateExpected);
el('run-form').addEventListener('submit', async event => {
  event.preventDefault();
  el('run').disabled = true;
  put('message', 'Executing local HTTP diagnostics…');
  try {
    const report = await api('/api/diagnose', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({scenario:el('scenario').value, attempts:Number(el('attempts').value), credentials:el('credentials').value})
    });
    showReport(report);
    await refresh();
    put('message', 'Diagnostic complete.');
  } catch (error) { put('message', 'Error: ' + error.message); }
  finally { el('run').disabled = false; }
});
el('export').addEventListener('click', () => {
  if (!current) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(current, null, 2)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = 'incident-' + current.id + '.json';
  link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
});
el('refresh').addEventListener('click', () => refresh().catch(error => put('message', error.message)));
(async () => {
  try {
    scenarios = await api('/api/scenarios');
    for (const s of scenarios) {
      const option = document.createElement('option'); option.value = s.id; option.textContent = s.label;
      el('scenario').append(option);
    }
    updateExpected();
    await refresh();
  } catch(error) { put('message', 'Initialization error: ' + error.message); }
})();
