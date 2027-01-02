const loadExperiment = (() => {
  const el = id => document.getElementById(id);
  const state = el('expState'), run = el('expRun'), model = el('expModel');
  const results = [];
  const version = el('expVersion');
  let fixture, busy = false;
  const percent = n => n == null ? '—' : n.toLocaleString('pl-PL',{style:'percent',maximumFractionDigits:2});
  const categories = {entities:'Obiekty',relationships:'Relacje',attributes:'Parametry'};
  function add(parent,tag,text) {
    const child = document.createElement(tag);
    child.textContent = text;
    parent.append(child);
    return child;
  }
  function display(result,index) {
    const label = index + ' · ' + result.model + (result.created ? ' · ' + result.created + ' UTC' : ' · pilotaż');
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
    if (result.endpoint_score) {
      const m = result.endpoint_score;
      add(box,'p','F1 relacji po dopasowaniu nienazwanych linii według obu końców: '+percent(m.f1));
      for (const change of result.line_matches) add(box,'p',change.from+' → '+change.to);
    }
    if (result.report) {
      add(box,'strong','Walidacja grafu · ' + result.report.status);
      for (const issue of result.report.issues) add(box,'p',issue.code + ' · ' + issue.path + ' · ' + issue.message);
    }
    if (result.semantic_issues?.length) {
      add(box,'strong','Dodatkowa kontrola treści po eksperymencie');
      for (const issue of result.semantic_issues) add(box,'p',issue.code+' · '+issue.path+' · '+issue.message);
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
    const response = await fetch('/api/experiments' + (options ? '' : '?version='+version.value),options);
    const value = await response.json();
    if (!response.ok) throw new Error(value.detail || 'Błąd eksperymentu.');
    return value;
  }
  const choice = el('expCase'), batch = el('expBatch'), stop = el('expStop');
  let stopping = false;
  function showCase() {
    const item = fixture.cases.find(c=>c.id === choice.value);
    el('expText').textContent = item.text;
    el('expSource').href = item.source;
    el('expNote').textContent = item.note;
    el('expTitle').textContent = item.title;
    el('expStats').textContent = 'Obiekty: ' + item.gold.entities.length +
      ' · Relacje: ' + item.gold.relationships.length + ' · Relacje w serii: ' +
      fixture.cases.reduce((total,c)=>total+c.gold.relationships.length,0);
    renderGraph(item.reference,el('expPanel').querySelector('.graph'),'reference-arrow');
    el('expRows').replaceChildren();
    el('expDetails').replaceChildren();
    const matches = results.filter(r=>r.case_id === item.id);
    matches.forEach((result,index)=>display(result,index+1));
    el('expCount').textContent = 'Zapisane próby dla tego fragmentu: ' + matches.length;
    el('expDownload').disabled = !results.length;
    const table = el('expSummary');
    table.replaceChildren();
    for (const name of new Set(results.map(r=>r.model))) {
      const latest = new Map(results.filter(r=>r.model === name).map(r=>[r.case_id,r]));
      const rows = Object.entries(categories);
      if (fixture.version==='v2') rows.push(['endpoint','Relacje · diagnostyka po końcach']);
      for (const [k,title] of rows) {
        const metrics = [...latest.values()].map(r=>k==='endpoint'?r.endpoint_score:r.metrics?.[k]).filter(Boolean);
        const sum = field => metrics.reduce((s,m)=>s+m[field],0);
        const tp=sum('tp'), fp=sum('fp'), fn=sum('fn');
        const ratio=(n,d)=>d?percent(n/d):'—';
        const row=table.insertRow();
        for (const value of [name,title,metrics.length+' / '+fixture.cases.length,
          latest.size-metrics.length,tp,fp,fn,ratio(tp,tp+fp),ratio(tp,tp+fn),ratio(2*tp,2*tp+fp+fn)]) {
          row.insertCell().textContent=value;
        }
      }
    }
  }
  choice.onchange=showCase;
  function lock(value) {
    busy=value;
    run.disabled=batch.disabled=value || !model.value;
    choice.disabled=model.disabled=version.disabled=value;
  }
  async function execute(cases) {
    if (busy) return;
    lock(true);
    stopping=false;
    const errors=[];
    let finished=0;
    stop.hidden = cases.length===1;
    stop.disabled=false;
    for (const c of cases) {
      if (stopping) break;
      choice.value=c.id;
      showCase();
      const start = Date.now();
      const update = () => state.textContent = (finished+1)+' / '+cases.length+' · '+c.title+' · '+
        Math.floor((Date.now()-start)/1000)+' s'+(stopping?' · Zatrzymanie po tej próbie':'');
      update();
      const timer=setInterval(update,1000);
      try {
        const result=await request({method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({model:model.value,case_id:c.id})});
        results.push(result);
      } catch (error) {
        errors.push(c.title+' · '+error.message);
      } finally {
        clearInterval(timer);
      }
      finished++;
      showCase();
    }
    state.textContent='Zapisane próby: '+(finished-errors.length)+' / '+cases.length+'. '+errors.join(' ');
    stop.hidden=true;
    lock(false);
  }
  stop.onclick=()=>{stopping=true;stop.disabled=true;};
  run.onclick=()=>execute(fixture.cases.filter(c=>c.id===choice.value));
  batch.onclick=()=>execute(fixture.cases);
  el('expDownload').onclick = () => {
    const {cases,parameters}=fixture;
    const blob = new Blob([JSON.stringify({cases,parameters,results},null,2)],{type:'application/json'});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'energygraph-'+fixture.version+'.json';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  };
  version.onchange=()=>loadExperiment();
  return async () => {
    if (busy) return;
    lock(true);
    state.textContent='Wczytywanie danych…';
    try {
      fixture=await request();
      if (fixture.version !== version.value) throw new Error("Uruchom ponownie serwer API.");
      const prev=choice.value, lastModel=model.value;
      results.splice(0,results.length,...fixture.results);
      choice.replaceChildren(...fixture.cases.map(c=>new Option(c.title,c.id)));
      if (fixture.cases.some(c=>c.id===prev)) choice.value=prev;
      model.replaceChildren(...fixture.models.map(name=>new Option(name,name)));
      if (fixture.models.includes(lastModel)) model.value=lastModel;
      showCase();
      state.textContent=model.value?'Próby zapisują się lokalnie. Podczas serii pozostaw kartę otwartą.':'Uruchom Ollamę i otwórz zakładkę ponownie.';
    } catch (error) {
      results.length=0;
      choice.replaceChildren();
      el("expDownload").disabled=true;
      model.replaceChildren();
      state.textContent=error.message;
    } finally {lock(false);}
  };
})();
