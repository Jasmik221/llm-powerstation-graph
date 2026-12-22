const loadExperiment = (() => {
  const el = id => document.getElementById(id);
  const state = el('expState'), run = el('expRun'), model = el('expModel');
  const results = [];
  let fixture, busy = false;
  const percent = n => n == null ? '—' : n.toLocaleString('pl-PL',{style:'percent',maximumFractionDigits:2});
  const categories = {entities:'Obiekty',relationships:'Relacje',attributes:'Parametry'};
  function add(parent,tag,text) {
    const child = document.createElement(tag);
    child.textContent = text;
    parent.append(child);
    return child;
  }
  function display(result) {
    results.push(result);
    const label = results.length + ' · ' + result.model;
    const box = add(el('expDetails'),'article','');
    add(box,'h3',label + ' · ' + (result.elapsed_ms/1000).toFixed(2) + ' s');
    if (!result.metrics) add(box,'p',result.error || 'Brak oceny z powodu błędu struktury.');
    for (const [key,m] of Object.entries(result.metrics || {})) {
      const row = el('expRows').insertRow();
      for (const v of [label,categories[key],m.tp,m.fp,m.fn,percent(m.precision),percent(m.recall),percent(m.f1)]) {
        row.insertCell().textContent = v;
      }
      for (const v of m.missed) add(box,'p','Pominięto · ' + v);
      for (const v of m.extra) add(box,'p','Nadmiarowe · ' + v);
    }
    if (result.report) {
      add(box,'strong','Walidacja grafu · ' + result.report.status);
      for (const issue of result.report.issues) add(box,'p',issue.code + ' · ' + issue.path + ' · ' + issue.message);
    }
    if (result.source_mismatches) {
      add(box,'p','Kontrola pochodzenia · błędne identyfikatory źródła: ' + result.source_mismatches +
        '. Oczekiwano „input”. Ten błąd nie zmienia F1.').className='sourceWarning';
    }
    const detail = add(box,'details','');
    add(detail,'summary','Surowa odpowiedź modelu');
    add(detail,'pre',result.draft);
    el('expDownload').disabled = false;
  }
  async function request(options) {
    const response = await fetch('/api/experiments',options);
    const value = await response.json();
    if (!response.ok) throw new Error(value.detail || 'Błąd eksperymentu.');
    return value;
  }
  run.onclick = async () => {
    busy = run.disabled = model.disabled = true;
    const start = Date.now();
    const update = () => state.textContent = 'Analiza w Ollamie · ' + Math.floor((Date.now()-start)/1000) + ' s';
    update();
    const timer = setInterval(update,1000);
    try {
      display(await request({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({model:model.value})}));
      state.textContent = 'Dodano wynik. Przed odświeżeniem strony pobierz JSON z próbami.';
    } catch (error) {
      state.textContent = error.message;
    } finally {
      clearInterval(timer);
      busy = run.disabled = model.disabled = false;
    }
  };
  el('expDownload').onclick = () => {
    const {baseline,models,...data} = fixture;
    const blob = new Blob([JSON.stringify({...data,results},null,2)],{type:'application/json'});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = fixture.id + '.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  };
  return async () => {
    if (busy) return;
    busy = run.disabled = true;
    state.textContent = 'Wczytywanie danych…';
    try {
      const data = await request();
      if (!fixture) {
        fixture = data;
        el('expText').textContent = data.text;
        el('expSource').href = data.source;
        const graph = el('expPanel').querySelector('.graph');
        renderGraph(data.reference,graph,'reference-arrow');
        if (data.baseline) display(data.baseline);
      }
      model.replaceChildren(...data.models.map(name=>new Option(name,name)));
      run.disabled = !model.value;
      state.textContent = model.value ? 'Pierwsza próba jest zapisana w projekcie. Kolejne wyniki pozostają w tej karcie do odświeżenia.' :
        'Brak modeli. Uruchom Ollamę i otwórz zakładkę ponownie.';
    } catch (error) {
      state.textContent = error.message;
    } finally { busy = false; }
  };
})();
