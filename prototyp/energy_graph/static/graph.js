function renderGraph(data, container, arrow) {
  const canvas = container.querySelector('svg');
  canvas.replaceChildren();
  container.querySelector('.zoomBar')?.remove();
  container.parentElement.querySelector('.inspector')?.remove();
  container.classList.toggle('empty', !data.nodes.length);
  canvas.onpointerdown = canvas.onpointermove = canvas.onpointerup = canvas.onpointercancel = canvas.onwheel = null;
  if (!data.nodes.length) return;
  canvas.setAttribute('role', 'group');

  function shape(parent, tag, attrs, value) {
    const element = document.createElementNS(canvas.namespaceURI, tag);
    for (const [k,v] of Object.entries(attrs)) element.setAttribute(k, v);
    if (value != null) element.textContent = value;
    parent.append(element);
    return element;
  }
  function html(parent, tag, text) {
    const element = document.createElement(tag);
    element.textContent = text;
    parent.append(element);
    return element;
  }

  const bar = html(container, 'div', '');
  bar.className = 'zoomBar';
  const info = document.createElement('aside');
  info.className = 'inspector';
  info.setAttribute('aria-live', 'polite');
  container.parentElement.querySelector('.legend').after(info);
  const marker = shape(shape(canvas,'defs',{}),'marker',
    {id:arrow,markerWidth:7,markerHeight:7,refX:7,refY:3.5,orient:'auto'});
  shape(marker,'path',{d:'M0 0 L7 3.5 L0 7Z',fill:'#53788d'});
  const width = Math.max(720, data.nodes.length * 100);
  const height = width * .58;
  const nodes = new Map();
  const edges = [];
  let zoom, x, y, drag;

  function select(item) {
    info.replaceChildren();
    const linked = new Set();
    for (const edge of edges) {
      const match = edge === item || edge.a === item || edge.b === item;
      edge.group.classList.toggle('active', match);
      edge.group.classList.toggle('muted', !!item && !match);
      if (match) { linked.add(edge.a); linked.add(edge.b); }
    }
    for (const node of nodes.values()) {
      node.group.classList.toggle('active', node === item);
      node.group.classList.toggle('muted', !!item && item !== node && !linked.has(node));
    }
    if (!item) {
      html(info,'span','Wybierz węzeł lub relację, aby zobaczyć szczegóły. Przeciągnij węzeł lub tło, aby zmienić widok.');
      return;
    }
    const close = html(info,'button','×');
    close.setAttribute('aria-label','Zamknij szczegóły');
    close.onclick = () => select(null);
    const record = item.record;
    html(info,'strong',item.label);
    html(info,'div',item.a ? record.from + ' → ' + record.to : 'ID: ' + record.id);
    if (Object.keys(record.properties || {}).length) html(info,'p',attributes(record));
    html(info,'blockquote',record.evidence ? evidenceText(record.evidence) : 'Brak cytatu źródłowego.');
    const related = item.a ? [item.a,item.b] : edges.filter(e => e.a === item || e.b === item);
    for (const other of related) {
      html(info,'button',other.label).onclick = () => select(other);
    }
  }

  function group(item) {
    const g = shape(canvas,'g',{tabindex:0,role:'button','aria-label':item.label,
      class:item.a ? 'edge' : 'vertex'});
    item.group = g;
    shape(g,'title',{},item.label);
    g.onkeydown = event => {
      if (event.key === 'Escape') select(null);
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        select(item);
      }
    };
    g.onclick = event => { if (!event.detail) select(item); };
    g.onpointerdown = event => begin(event,item);
    return g;
  }
  for (const record of data.nodes) {
    const name = record.name || record.id;
    nodes.set(record.id,{record,name,label:types[record.type][0] + ' · ' + name});
  }
  for (const record of data.relationships) {
    const a = nodes.get(record.from), b = nodes.get(record.to);
    const edge = {a,b,record,label:a.name + ' → ' + record.type + ' → ' + b.name};
    const g = group(edge);
    edge.hit = shape(g,'line',{stroke:'transparent','stroke-width':20});
    edge.line = shape(g,'line',{'marker-end':'url(#' + arrow + ')',class:'link'});
    edge.text = shape(g,'text',{'text-anchor':'middle'}, record.type);
    edges.push(edge);
  }
  for (const node of nodes.values()) {
    const g = group(node);
    const [kind,color] = types[node.record.type];
    const name = node.name;
    shape(g,'circle',{r:32,fill:color});
    shape(g,'text',{y:5,'text-anchor':'middle',fill:'white','font-weight':700},
      name.length > 6 ? kind.slice(0,3) : name);
    shape(g,'text',{y:49,'text-anchor':'middle',fill:'#304e64'},
      name.length > 16 ? name.slice(0,15)+'…' : name.length > 6 ? name : kind);
  }

  function draw() {
    for (const n of nodes.values()) n.group.setAttribute('transform','translate('+n.x+' '+n.y+')');
    for (const {a,b,hit,line,text} of edges) {
      const angle = Math.atan2(b.y-a.y,b.x-a.x);
      for (const el of [hit,line]) {
        el.setAttribute('x1',a.x);
        el.setAttribute('y1',a.y);
        el.setAttribute('x2',b.x-35*Math.cos(angle));
        el.setAttribute('y2',b.y-35*Math.sin(angle));
      }
      text.setAttribute('x',(a.x+b.x)/2);
      text.setAttribute('y',(a.y+b.y)/2-7);
    }
  }

  function view() {
    canvas.setAttribute('viewBox',[x,y,width/zoom,height/zoom].join(' '));
    scale.textContent = Math.round(zoom*100)+'%';
    minus.disabled = zoom <= .4;
    plus.disabled = zoom >= 5;
  }
  function reset() {
    zoom=1; x=0; y=0;
    let i = 0;
    for (const n of nodes.values()) {
      const t = -Math.PI/2 + i++ * 2*Math.PI/nodes.size;
      n.x = width/2 + (nodes.size===1 ? 0 : width/2-94)*Math.cos(t);
      n.y = height/2 + (nodes.size===1 ? 0 : height/2-84)*Math.sin(t);
    }
    view();
    draw();
    select(null);
  }
  function magnify(factor, point={x:x+width/(2*zoom), y:y+height/(2*zoom)}) {
    const next = Math.max(.4,Math.min(5,zoom*factor));
    x += (point.x-x)*(1-zoom/next);
    y += (point.y-y)*(1-zoom/next);
    zoom=next;
    view();
  }
  const minus=html(bar,'button','−');
  const scale=html(bar,'output','');
  const plus=html(bar,'button','+');
  minus.setAttribute('aria-label','Pomniejsz graf');
  plus.setAttribute('aria-label','Powiększ graf');
  minus.onclick=()=>magnify(.8);
  plus.onclick=()=>magnify(1.25);
  html(bar,'button','Resetuj widok').onclick=reset;
  canvas.onwheel = e => {
    if (e.ctrlKey || drag) return;
    e.preventDefault();
    const p = new DOMPoint(e.clientX,e.clientY).matrixTransform(canvas.getScreenCTM().inverse());
    magnify(e.deltaY < 0 ? 1.15 : 1/1.15,p);
  };
  function begin(e,item) {
    if (e.button !== 0 || drag) return;
    e.stopPropagation();
    const node = item && !item.a ? item : null;
    drag = {item,node,id:e.pointerId,x:e.clientX,y:e.clientY,
      left:node ? node.x : x,top:node ? node.y : y,scale:canvas.getScreenCTM().a};
    canvas.setPointerCapture(e.pointerId);
  }
  canvas.onpointerdown = e => begin(e,null);
  canvas.onpointermove = e => {
    if (!drag || e.pointerId!==drag.id) return;
    const dx=e.clientX-drag.x, dy=e.clientY-drag.y;
    if (!drag.moved && Math.hypot(dx,dy)<4) return;
    drag.moved=true;
    if (drag.node) {
      drag.node.x=drag.left+dx/drag.scale;
      drag.node.y=drag.top+dy/drag.scale;
      draw();
    } else {
      x=drag.left-dx/drag.scale;
      y=drag.top-dy/drag.scale;
      view();
    }
  };
  canvas.onpointerup = e => {
    if (drag?.id !== e.pointerId) return;
    if (!drag.moved || drag.node) select(drag.item);
    drag=null;
  };
  canvas.onpointercancel = canvas.onlostpointercapture = () => { drag=null; };
  reset();
  return {
    showResults(rows, anchor) {
      select(null);
      const ids = new Set(rows.map(r => r.id));
      for (const [id,node] of nodes) {
        node.group.classList.toggle('active',ids.has(id));
        node.group.classList.toggle('muted',ids.size > 0 && !ids.has(id) && id !== anchor);
      }
      for (const edge of edges) {
        const {from,to,type} = edge.record;
        const match = rows.some(r => r.relation === type &&
          ((from === anchor && to === r.id) || (to === anchor && from === r.id)));
        edge.group.classList.toggle('active',match);
        edge.group.classList.toggle('muted',ids.size > 0 && !match);
      }
    },
    inspect(id) { select(nodes.get(id)); }
  };
}
