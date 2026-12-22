(() => {
  const el = id => document.getElementById(id);
  const panel = el('historyPanel');
  const list = el('historyList');
  const state = el('historyState');
  let items = [], selected, revision = 0;
  const date = item => new Date(Number(item.created_ms)).toLocaleString('pl-PL');
  const labels = {VALID: 'Poprawny', INCOMPLETE: 'Z ostrzeżeniami'};

  // Share the table headings with the editor, keeping both views independent.
  for (const part of document.querySelectorAll('#analysis .relations, #analysis .table-wrap')) {
    const copy = part.cloneNode(true);
    const body = copy.querySelector('tbody');
    if (body) {
      body.removeAttribute('id');
      body.replaceChildren();
    }
    el('savedData').append(copy);
  }

  async function get(path) {
    const response = await fetch('/api/graphs' + path, {cache: 'no-store'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Nie udało się odczytać danych.');
    return data;
  }

  function clearPreview(title) {
    el('savedView').hidden = el('savedData').hidden = true;
    el('savedTitle').textContent = title;
    el('savedMeta').textContent = '';
  }

  async function openItem(id) {
    const turn = ++revision;
    selected = id;
    for (const button of list.children) button.setAttribute('aria-pressed', button.dataset.id === id);
    clearPreview('Pobieranie grafu…');
    try {
      const item = await get('/' + id);
      if (turn !== revision) return;
      render(item.graph, panel);
      el('savedTitle').textContent = item.name;
      const duration = item.elapsed_ms >= 1000 ? (item.elapsed_ms / 1000).toLocaleString('pl-PL') + ' s'
        : item.elapsed_ms.toLocaleString('pl-PL') + ' ms';
      el('savedMeta').textContent = [item.model, date(item), 'Czas analizy: ' + duration,
        item.edited ? 'Po korekcie' : 'Bez korekty'].join(' · ');
      el('savedSource').textContent = item.description;
      el('savedIds').textContent = 'Dokument: ' + item.document_id + '\nEkstrakcja: ' + item.extraction_id;
      el('savedStatus').dataset.status = item.status;
      el('savedStatus').textContent = labels[item.status] + ' · Liczba uwag: ' + item.report.issues.length;
      el('savedIssues').replaceChildren(...item.report.issues.map(issue => {
        const li = document.createElement('li');
        li.textContent = [issue.code, issue.path, issue.message].join(' · ');
        return li;
      }));
      el('savedView').hidden = el('savedData').hidden = false;
    } catch (error) {
      if (turn === revision) clearPreview('Błąd odczytu. ' + error.message);
    }
  }

  function filterItems() {
    const query = el('searchHistory').value.trim().toLowerCase();
    const matches = items.filter(i => (i.name + ' ' + i.model).toLowerCase().includes(query));
    list.replaceChildren();
    state.textContent = items.length ? 'Wyniki: ' + matches.length + ' z ' + items.length :
      'Brak zapisów. Zatwierdź pierwszy graf w zakładce Ekstrakcja.';
    for (const item of matches) {
      const button = document.createElement('button');
      button.dataset.id = item.extraction_id;
      const name = document.createElement('strong');
      name.textContent = item.name;
      const info = document.createElement('span');
      info.textContent = item.model + ' · ' + date(item);
      const counts = document.createElement('span');
      counts.textContent = 'Węzły: ' + item.node_count + ' · Relacje: ' + item.relationship_count +
        ' · ' + labels[item.status];
      button.append(name, info, counts);
      button.addEventListener('click', () => openItem(item.extraction_id));
      list.append(button);
    }
    if (matches.length) {
      openItem((matches.find(i => i.extraction_id === selected) || matches[0]).extraction_id);
    } else {
      revision++;
      clearPreview(items.length ? 'Brak wyników wyszukiwania' : 'Brak grafów');
    }
  }

  async function refresh() {
    const turn = ++revision;
    list.replaceChildren();
    state.textContent = 'Pobieranie listy…';
    el('searchHistory').disabled = true;
    clearPreview('Wybierz graf');
    try {
      const data = await get('');
      if (turn !== revision) return;
      items = data.items;
      el('searchHistory').disabled = false;
      filterItems();
    } catch (error) {
      if (turn === revision) state.textContent = 'Błąd odczytu. ' + error.message;
    }
  }

  function switchView(history, querying = false, experiments = false) {
    panel.hidden = !history;
    el('analysis').hidden = history || querying || experiments;
    el('expPanel').hidden = !experiments;
    el('expTab').setAttribute('aria-pressed', experiments);
    if (experiments) loadExperiment();
    el('queryPanel').hidden = !querying;
    el('queryTab').setAttribute('aria-pressed', querying);
    el('newTab').setAttribute('aria-pressed', !history && !querying && !experiments);
    el('historyTab').setAttribute('aria-pressed', history);
    if (history) refresh();
    if (querying) loadQueries(get, selected);
  }
  el('expTab').onclick = () => switchView(false, false, true);
  el('queryTab').onclick = () => switchView(false, true);
  el('newTab').onclick = () => switchView(false);
  el('historyTab').onclick = () => switchView(true);
  el('reloadHistory').onclick = refresh;
  el('searchHistory').oninput = filterItems;
})();
