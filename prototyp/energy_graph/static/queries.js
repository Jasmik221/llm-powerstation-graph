const loadQueries = (() => {
  const el = id => document.getElementById(id);
  const graphChoice = el('queryGraph'), question = el('question'), param = el('parameter');
  const answers = el('answers'), state = el('queryState'), run = el('runQuery');
  const definitions = {
    contains: ['Co znajduje się w stacji?', 'Station'],
    supplies: ['Jakie źródła zasilają stację?', 'Station'],
    ends: ['Jakie obiekty łączy linia?', 'Line'],
    voltage: ['Które stacje mają wybrane napięcie?', 'Station', true],
    bus_voltage: ['Które szyny mają wybrane napięcie?', 'Bus', true]
  };
  let version = 0, get, chart, nodes;
  const kv = ({properties:p}) => [p.vn_kv ?? p.voltage_kv, p.hv_kv, p.lv_kv].filter(Number.isFinite);
  function clear(message) {
    version++;
    state.textContent = message;
    answers.replaceChildren();
    chart?.showResults([], null);
    run.disabled = !param.value;
  }
  function setParameter() {
    param.replaceChildren();
    const def = definitions[question.value];
    if (!def) return clear('Brak elementów pasujących do dostępnych pytań.');
    const [,type,byVoltage] = def;
    const choices = nodes.filter(n => n.type === type);
    el('parameterLabel').textContent = byVoltage ? 'Napięcie znamionowe' : types[type][0];
    if (byVoltage) {
      const values = new Set(choices.flatMap(kv));
      for (const value of [...values].sort((a,b) => a-b)) param.add(new Option(value + ' kV',value));
    } else {
      for (const node of choices) param.add(new Option(node.name + ' · ' + node.id,node.id));
    }
    clear('');
  }
  function resetView(message) {
    chart = null;
    question.replaceChildren();
    param.replaceChildren();
    el('queryTitle').textContent = 'Wybierz zapisany graf';
    el('queryView').hidden = true;
    clear(message);
    return version;
  }
  async function openGraph() {
    const turn = resetView('Odczyt grafu…');
    try {
      const item = await get('/' + graphChoice.value);
      if (turn !== version) return;
      nodes = item.graph.nodes;
      const view = el('queryView');
      chart = renderGraph(item.graph,view.querySelector('.graph'),'query-arrow');
      const legend = view.querySelector('.legend');
      legend.replaceChildren();
      for (const type of new Set(nodes.map(n => n.type))) {
        const label = document.createElement('span'), dot = document.createElement('i');
        dot.className = 'dot';
        dot.style.backgroundColor = types[type][1];
        label.append(dot,types[type][0]);
        legend.append(label);
      }
      el('queryTitle').textContent = item.name;
      view.hidden = false;
      for (const [key,[text,type,requiresKv]] of Object.entries(definitions)) {
        if (nodes.some(n => n.type === type && (!requiresKv || kv(n).length))) {
          question.add(new Option(text,key));
        }
      }
      setParameter();
    } catch (error) {
      if (turn === version) state.textContent = error.message;
    }
  }
  graphChoice.onchange = openGraph;
  question.onchange = setParameter;
  param.onchange = () => clear('');
  el('queryForm').onsubmit = async event => {
    event.preventDefault();
    if (run.disabled) return;
    clear('Odczyt z Neo4j…');
    const turn = version;
    run.disabled = true;
    const byVoltage = definitions[question.value][2];
    const args = new URLSearchParams({kind:question.value, [byVoltage ? 'voltage':'target']:param.value});
    try {
      const {items} = await get('/' + graphChoice.value + '/query?' + args);
      if (turn !== version) return;
      chart.showResults(items,byVoltage ? null : param.value);
      state.textContent = items.length ? 'Liczba wyników: ' + items.length + ' · Wybierz wynik, aby zobaczyć szczegóły.'
        : 'W tym grafie nie zapisano pasujących informacji.';
      for (const item of items) {
        const node = nodes.find(n => n.id === item.id);
        const button = document.createElement('button');
        button.textContent = types[node.type][0] + ' · ' + node.name;
        const evidence = document.createElement('span');
        evidence.textContent = item.quote || (item.relation ? item.relation : kv(node).join('/') + ' kV');
        button.append(evidence);
        button.onclick = () => chart.inspect(item.id);
        answers.append(button);
      }
    } catch (error) {
      if (turn === version) state.textContent = error.message;
    } finally {
      if (turn === version) run.disabled = false;
    }
  };
  return async (fetchGraph, preferred) => {
    get = fetchGraph;
    const previous = graphChoice.value;
    graphChoice.replaceChildren();
    const turn = resetView('Pobieranie zapisów…');
    try {
      const {items} = await get('');
      if (turn !== version) return;
      for (const item of items) {
        const date = new Date(Number(item.created_ms)).toLocaleString('pl-PL');
        graphChoice.add(new Option([item.name,item.model,date].join(' · '),item.extraction_id));
      }
      if (!items.length) {
        state.textContent = 'Najpierw zapisz graf w zakładce Ekstrakcja.';
        return;
      }
      const id = preferred || previous;
      if (items.some(i => i.extraction_id === id)) graphChoice.value = id;
      await openGraph();
    } catch (error) {
      if (turn === version) state.textContent = error.message;
    }
  };
})();
