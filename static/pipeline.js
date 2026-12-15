let questions = [];
let csrf = '';
const message = document.querySelector('#pipeline-message');
async function api(path, data) {
  const result = await fetch('/api' + path, {method: data ? 'POST' : 'GET', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf}, body: data ? JSON.stringify(data) : undefined});
  const body = await result.json();
  if (!result.ok) throw new Error(body.error || body.stages?.find(s => s.error)?.error || 'The request could not be completed.');
  return body;
}
async function showRuns() {
  const runs = await api('/pipeline/runs');
  const run = runs[0];
  document.querySelector('#pipeline-stages').replaceChildren();
  if (!run) {document.querySelector('#pipeline-errors').textContent = 'No pipeline runs yet.'; return;}
  for (const stage of run.stages) {
    const tr = document.createElement('tr');
    for (const value of [stage.name, stage.status, stage.records_in, stage.records_out, stage.milliseconds]) {const td = document.createElement('td'); td.textContent = value; tr.append(td);}
    document.querySelector('#pipeline-stages').append(tr);
  }
  const results = document.querySelector('#pipeline-errors'); results.replaceChildren(); const summary = document.createElement('p'); summary.textContent = run.status === 'done' ? `Import finished: ${run.summary?.imported || 0} questions saved.` : 'Import stopped. Fix the issues below and try again.'; results.append(summary); const list = document.createElement('ul'); for (const rejected of run.rejected || []) { const li = document.createElement('li'); li.textContent = `Row ${rejected.row}: ${rejected.reason}`; list.append(li); } for (const stage of run.stages.filter(s => s.status === 'failed')) { const li = document.createElement('li'); li.textContent = `${stage.name}: ${stage.error || 'Please check the file and retry.'}`; list.append(li); } results.append(list);
}
async function action(button, job) {
  button.disabled = true; message.textContent = 'Working…';
  try {await job();} catch(error) {message.textContent = error.message;} finally {button.disabled = false; await showRuns().catch(error => {message.textContent = error.message;});}
}
document.querySelector('#trivia-preview').onclick = function() {action(this, async () => {
  questions = (await api('/trivia/preview', {amount: 5})).questions;
  const list = document.querySelector('#trivia-questions'); list.replaceChildren();
  for (const q of questions) {const li = document.createElement('li'); li.textContent = `${q.prompt} — ${q.options.join(' / ')} (Key: ${'ABCD'[q.correct]})`; list.append(li);}
  document.querySelector('#trivia-import').disabled = false; message.textContent = 'Review all questions and their keys, then import.';
});};
document.querySelector('#trivia-import').onclick = function() {action(this, async () => {await api('/pipeline/import', {rows: questions}); message.textContent = 'Import complete. Questions are in your bank.';});};
document.querySelector('#pipeline-csv').onclick = function() {action(this, async () => {const file = document.querySelector('#pipeline-file').files[0]; if (!file) throw new Error('Choose a CSV first.'); if (file.size > 400000) throw new Error('Use a CSV smaller than 400 KB.'); await api('/pipeline/import', {rows: await file.text()}); message.textContent = 'CSV imported. Open the question bank to review.';});};
api('/session').then(data => {csrf = data.csrf; return showRuns();}).catch(error => {message.textContent = error.message;});
