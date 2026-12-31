"""Eksperyment v2. Nie zmienia danych zapisanych w aplikacji."""
import re, json, argparse
from pathlib import Path
from energy_graph.experiments import CASES, evaluate
from energy_graph.extraction_models import ALLOWED_PATTERNS, EntityType, RelationshipType, DocumentaryGraph
from energy_graph.documentary_extractor import SYSTEM_PROMPT
from ollama import Client
from time import perf_counter
ROOT=Path(__file__).resolve().parent
def rules(text):
    nodes,edges={},[]
    def node(t,n,**props):
        key=t+'_'+n.replace(' ','_')
        if key not in nodes:
            nodes[key]=dict(type=t,id=key,name=n,attributes={},evidence={'quote':text})
        nodes[key]['attributes'].update(props)
        return key
    def edge(s,t,r='CONNECTS'):
        edges.append(dict(type=r,source=s,target=t,evidence={'quote':text}))
    name=r'[A-ZŁŻŚÓĘĄĆŃŹÄÖÜ][\w-]*'
    link=re.search(r'('+name+r' Link)\b',text)
    power=re.search(r'(\d+)\s*MW\b',text)
    kv=re.search(r'(\d+)\s*kV\b',text)
    if link:
        line=node('Line',link[1])
        if power: nodes[line]['attributes']['power_mw']=int(power[1])
        if kv: nodes[line]['attributes']['voltage_kv']=int(kv[1])
        pair=re.search(r'łączy stacje ('+name+r'(?: '+name+r')*)(?: w \S+)? (?:oraz|i) ('+name+r'(?: '+name+r')*)',text)
        if pair:
            for n in pair.groups():edge(line,node('Station',n))
    for m in re.finditer(r'\b(?:[Ss]tacj[ai]|SE)\s+(?:\(SE\) )?(?:(\d+) kV )?('+name+r')',text):
        node('Station',m[2],**({'voltage_kv':int(m[1])} if m[1] else {}))
    tr=re.search(r'\b(?:auto)?transformatora (AT\d+|T\d+)\b',text)
    if tr:
        rating=re.search(r'(\d+)\s*MVA\b',text)
        t=node('Transformer',tr[1],**({'rated_power_mva':int(rating[1])} if rating else {}))
        station=re.search(r'\bw SE ('+name+r')',text)
        if station:edge(node('Station',station[1]),t,'CONTAINS')
    return dict(entities=list(nodes.values()),relationships=edges)
def setup():
    ALLOWED_PATTERNS.add((EntityType.LINE,RelationshipType.CONNECTS,EntityType.LINE))
    prompt=SYSTEM_PROMPT.replace('- Line -[CONNECTS]-> Bus','- Line -[CONNECTS]-> Bus\n- Line -[CONNECTS]-> Line').replace('Station albo Bus.', 'Station, Bus albo Line.')
    prompt+='\nPrzy jawnym wpięciu jednej linii do drugiej kierunek prowadzi od przyłączanej do docelowej. Plan oznacz attributes.planned=true. Moc w MW zapisuj jako power_mw, moc w MVA jako rated_power_mva.'
    shots=[]
    for t in ['Delta Link ma moc 80 MW i łączy stacje Brzeg i Most.', 'Zaplanowano instalację autotransformatora T9 o mocy 25 MVA w SE Las.']:
        g=rules(t)
        if 'Zaplanowano' in t:
            g['relationships'][0]['attributes']={'planned':True}
        DocumentaryGraph.model_validate(g)
        shots.extend([dict(role='user',content=t),dict(role='assistant',content=json.dumps(g,ensure_ascii=False))])
    return prompt,shots
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['rules','base','few','verify'])
    ap.add_argument('--model',choices=['qwen3:4b','qwen3:8b','llama3.2:3b','qwen3:14b'],default='qwen3:4b')
    args=ap.parse_args()
    if args.mode=='verify':
        archive=json.loads((ROOT.parent/'pilot/archive.json').read_text('utf8'))
        for m,rs in archive['results'].items():
            for r in rs:
                assert evaluate(r)['metrics']==r['metrics']
                assert (ROOT.parent/'pilot/raw'/f"{m.replace(':','-')}_{r['case_id']}.txt").read_bytes()==r['draft'].encode()
        print('OK: 18 odpowiedzi v1')
        raise SystemExit
    prompt,shots=setup()
    model='rules' if args.mode=='rules' else args.model
    output=[]
    for uid,c in CASES.items():
        start=perf_counter()
        if model=='rules':
            raw=json.dumps(rules(c['text']),ensure_ascii=False)
        else:
            messages=[dict(role='system',content=prompt)]+(shots if args.mode=='few' else [])+[dict(role='user',content=c['text'])]
            raw=Client(host='http://127.0.0.1:11434',timeout=300,trust_env=False).chat(model=model,messages=messages,format=DocumentaryGraph.model_json_schema(),think=False,options={'seed':42,'temperature':0,'num_predict':2048,'num_ctx':8192}).message.content
        output.append(evaluate(dict(case_id=uid,model=model,draft=raw,elapsed_ms=(perf_counter()-start)*1000)))
    (ROOT/f"{args.mode}_{model.replace(':','-')}.json").write_text(json.dumps(output,indent=2,ensure_ascii=False),encoding='utf8')
    for key in ['entities','relationships','attributes']:
        print(key, [sum(r['metrics'][key][k] for r in output if r['metrics']) for k in ['tp','fp','fn']])
    print('Ocenione',sum(bool(r['metrics']) for r in output))

