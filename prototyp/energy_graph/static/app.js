const dbStatus = document.querySelector('#dbStatus');
async function checkDatabase() {
  dbStatus.disabled = true;
  delete dbStatus.dataset.ok;
  dbStatus.textContent = 'Neo4j · Sprawdzanie…';
  try {
    const response = await fetch('/api/neo4j/status', {cache: 'no-store', signal: AbortSignal.timeout(12000)});
    if (!response.ok) throw new Error();
    const result = await response.json();
    dbStatus.dataset.ok = String(result.ok);
    dbStatus.textContent = 'Neo4j · ' + result.message;
  } catch {
    dbStatus.dataset.ok = 'false';
    dbStatus.textContent = 'Neo4j · Brak odpowiedzi API';
  } finally {
    dbStatus.disabled = false;
  }
}
dbStatus.addEventListener('click', checkDatabase);
checkDatabase();

const description = document.querySelector('#description');
const parseButton = document.querySelector('#parseButton');
const exampleButton = document.querySelector('#exampleButton');
const message = document.querySelector('#message');
const graph = document.querySelector('#graph');
const svg = document.querySelector('#graphSvg');
const nodeRows = document.querySelector('#nodeRows');
const nodeCount = document.querySelector('#nodeCount');
const relationCount = document.querySelector('#relationCount');

const example = `Szyna B1 ma napięcie 110 kV.
Szyna B2 ma napięcie 110 kV.
Szyna B1 jest połączona linią L1 z szyną B2 o długości 10 km.
Do szyny B2 podłączono odbiór O1 o mocy 20 MW.`;

const method = document.querySelector('#method');
const elapsed = document.querySelector('#elapsed');
const legend = document.querySelector('.legend');
const relationRows = document.querySelector('#relationRows');
const hint = document.querySelector('#hint');
const documentaryExample = `Stacja elektroenergetyczna Alfa pracuje na napięciu 110 kV.
W stacji Alfa znajduje się szyna B1 oraz transformator T1.
Stacja Alfa jest zasilana ze źródła Z1.
Stacja Beta pracuje na napięciu 110 kV.
Linia L1 łączy stację Alfa ze stacją Beta.`;
const types = {
  Switchgear: ['Rozdzielnia', '#5a687c'],
  Bus: ['Szyna', '#2479c5'], Line: ['Linia', '#087f88'], Load: ['Odbiór', '#ba5d14'],
  Station: ['Stacja', '#324b73'], PowerSource: ['Źródło', '#24824a'],
  Transformer: ['Transformator', '#814bad'], Generator: ['Generator', '#aa4465']
};

const summary = document.querySelector('#summary');
const issues = document.querySelector('#issues');
const editor = document.querySelector('#editor');
const draft = document.querySelector('#draft');
const revalidate = document.querySelector('#revalidate');
const savePanel = document.querySelector('#savePanel');
const saveButton = document.querySelector('#saveGraph');
const documentName = document.querySelector('#documentName');
const acceptWarnings = document.querySelector('#acceptWarnings');
const warningLabel = document.querySelector('#warningLabel');
const saveInfo = document.querySelector('#saveInfo');
let originalDraft, analysisMs, extractionId;

function resetApproval() {
  savePanel.hidden = true;
  acceptWarnings.checked = false;
  saveButton.disabled = true;
  saveInfo.textContent = '';
  documentName.disabled = acceptWarnings.disabled = false;
  extractionId = null;
}

function updateApproval() {
  saveButton.disabled = !extractionId || !documentName.value.trim() ||
    (!warningLabel.hidden && !acceptWarnings.checked);
}
documentName.addEventListener('input', updateApproval);
acceptWarnings.addEventListener('change', updateApproval);
saveButton.addEventListener('click', async () => {
  if (saveButton.disabled) return;
  const controls = [parseButton, method, exampleButton, description, draft, revalidate];
  controls.forEach(control => control.disabled = true);
  saveButton.disabled = documentName.disabled = acceptWarnings.disabled = true;
  saveInfo.dataset.status = '';
  saveInfo.textContent = 'Zapisywanie grafu…';
  try {
    const response = await fetch('/api/graphs', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        name: documentName.value.trim(), description: description.value, method: method.value,
        draft: draft.value, extraction_id: extractionId, approved: true,
        accept_warnings: acceptWarnings.checked, elapsed_ms: analysisMs,
        edited: originalDraft !== draft.value
      })
    });
    const result = await response.json();
    if (!response.ok || !result.ok) throw new Error(result.error || 'Sprawdź dane zapisu.');
    saveInfo.dataset.status = 'VALID';
    saveInfo.textContent = 'Zapisano w Neo4j · Węzły: ' + result.nodes +
      ' · Relacje: ' + result.relationships + ' · ID: ' + result.extraction_id;
    extractionId = null;
  } catch (error) {
    saveInfo.dataset.status = 'INVALID';
    saveInfo.textContent = 'Nie potwierdzono zapisu. ' + error.message;
    documentName.disabled = acceptWarnings.disabled = false;
    updateApproval();
  } finally {
    controls.forEach(control => control.disabled = false);
    checkDatabase();
  }
});

function showReport(result, checking) {
  const report = result.report;
  const errors = report.issues.filter(issue => issue.severity === 'error').length;
  const warnings = report.issues.length - errors;
  const labels = {VALID: 'Walidacja zakończona', INCOMPLETE: 'Wymaga sprawdzenia', INVALID: 'Zatwierdzenie zablokowane'};
  summary.dataset.status = report.status;
  summary.textContent = labels[report.status] + ' · Błędy: ' + errors + ' · Ostrzeżenia: ' + warnings;
  issues.replaceChildren();
  for (const issue of report.issues) {
    const row = document.createElement('li');
    row.className = issue.severity;
    const level = issue.severity === 'error' ? 'Błąd' : 'Ostrzeżenie';
    row.textContent = [level, issue.code, issue.path, issue.message].join(' · ');
    issues.append(row);
  }
  if (!checking && typeof result.draft === 'string') {
    try {
      draft.value = JSON.stringify(JSON.parse(result.draft), null, 2);
    } catch {
      draft.value = result.draft;
    }
    editor.hidden = false;
    editor.open = errors > 0;
  }
  if (!checking) {
    originalDraft = draft.value;
    analysisMs = result.elapsed_ms;
  }
  if (result.graph?.nodes.length && !errors) {
    savePanel.hidden = false;
    warningLabel.hidden = !warnings;
    extractionId = crypto.randomUUID();
    updateApproval();
  }
  render(result.graph || result.preview || {nodes: [], relationships: []});
  message.className = 'message' + (errors ? ' error' : '');
  message.textContent = errors ? (editor.hidden ? result.error :
    'Sprawdź raport poniżej. Podgląd obejmuje tylko elementy możliwe do wyświetlenia.') :
    warnings ? 'Sprawdź ostrzeżenia w raporcie.' : 'Wynik przeszedł walidację. Sprawdź zgodność z opisem.';
}

draft.addEventListener('input', () => {
  resetApproval();
  summary.dataset.status = '';
  summary.textContent = 'Zmieniono graf. Uruchom ponowną walidację.';
  issues.replaceChildren();
  message.textContent = '';
  render({nodes: [], relationships: []});
});

function clearResult() {
  resetApproval();
  documentName.value = '';
  editor.hidden = true;
  editor.open = false;
  draft.value = '';
  issues.replaceChildren();
  summary.dataset.status = '';
  summary.textContent = 'Uruchom analizę, aby sprawdzić graf.';
  render({nodes: [], relationships: []});
  message.textContent = '';
  elapsed.textContent = 'Czas analizy: —';
}

function selectMethod() {
  clearResult();
  const qwen = method.value === 'qwen';
  hint.textContent = qwen
    ? 'Swobodny opis po polsku. Qwen działa lokalnie i wskazuje cytaty źródłowe. Pierwsze uruchomienie może potrwać kilka minut.'
    : 'Użyj wzorców zdań z przykładu. Regex rozpoznaje szyny, linie i odbiory. Cytaty są dostępne w trybie Qwen.';
  description.placeholder = qwen ? 'Stacja Alfa pracuje na napięciu 110 kV…' : 'Szyna B1 ma napięcie 110 kV…';
}
method.addEventListener('change', selectMethod);
description.addEventListener('input', clearResult);
exampleButton.addEventListener('click', () => {
  clearResult();
  description.value = method.value === 'qwen' ? documentaryExample : example;
  description.focus();
});

parseButton.addEventListener('click', () => analyze(false));
revalidate.addEventListener('click', () => analyze(true));

async function analyze(checking) {
  resetApproval();
  if (!checking) clearResult();
  message.className = 'message';
  if (!description.value.trim()) {
    message.classList.add('error');
    message.textContent = 'Wprowadź opis infrastruktury.';
    return;
  }
  const controls = [parseButton, method, exampleButton, description, draft, revalidate];
  controls.forEach(control => control.disabled = true);
  message.textContent = checking ? 'Trwa walidacja…' : 'Trwa analiza i walidacja…';
  const start = performance.now();
  const timer = setInterval(() => {
    elapsed.textContent = 'Oczekiwanie: ' + Math.floor((performance.now() - start) / 1000) + ' s';
  }, 500);
  try {
    const payload = {description: description.value, method: method.value};
    if (checking) payload.draft = draft.value;
    const response = await fetch(checking ? '/api/validate' : '/api/parse', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    elapsed.textContent = (checking ? 'Czas walidacji: ' : 'Czas analizy: ') + (result.elapsed_ms == null ? '—' :
      result.elapsed_ms.toLocaleString('pl-PL') + ' ms');
    if (!result.report) throw new Error(result.error || 'Sprawdź dane wejściowe.');
    showReport(result, checking);
  } catch (error) {
    message.classList.add('error');
    if (error instanceof TypeError || error instanceof SyntaxError) {
      elapsed.textContent = 'Czas analizy: —';
      message.textContent = 'Brak poprawnej odpowiedzi serwera. Sprawdź, czy działa FastAPI.';
    } else {
      message.textContent = error.message;
    }
  } finally {
    clearInterval(timer);
    controls.forEach(control => control.disabled = false);
  }
}

function evidenceText(evidence) {
  if (!evidence) return '—';
  const label = evidence.status === 'INFERRED' ? 'Wniosek modelu' : 'Cytat';
  return [label + ' (' + evidence.source_id + ')', evidence.quote, evidence.reason].filter(Boolean).join('\n');
}

function fillRows(body, records, columns) {
  body.replaceChildren();
  if (!records.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = columns;
    cell.className = 'placeholder';
    cell.textContent = 'Brak danych';
  }
  for (const record of records) {
    const row = body.insertRow();
    for (const value of record) row.insertCell().textContent = value;
  }
}

function attributes(item) {
  return Object.entries(item.properties || {}).map(([key, value]) => key + ': ' + (value ?? '—')).join('\n') || '—';
}

function render(data, target = document.querySelector('#analysis')) {
  const [nodeRows, relationRows] = target.querySelectorAll('tbody');
  const legend = target.querySelector('.legend');
  if (target.id === 'analysis') {
    nodeCount.textContent = data.nodes.length;
    relationCount.textContent = data.relationships.length;
  }
  fillRows(nodeRows, data.nodes.map(n => [
    n.name && n.name !== n.id ? n.name + '\n' + n.id : n.id, n.type, attributes(n), evidenceText(n.evidence)
  ]), 4);
  fillRows(relationRows, data.relationships.map(r => [
    r.from, r.type, r.to, attributes(r), evidenceText(r.evidence)
  ]), 5);
  legend.replaceChildren();
  for (const type of new Set(data.nodes.map(n => n.type))) {
    const label = document.createElement('span');
    const dot = document.createElement('i');
    dot.className = 'dot';
    dot.style.backgroundColor = types[type][1];
    label.append(dot, types[type][0]);
    legend.append(label);
  }
  renderGraph(data, target.querySelector('.graph'), target.id + '-arrow');
}

selectMethod();
