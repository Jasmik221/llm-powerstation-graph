"""Uruchom z zainstalowanym pakietem energy_graph lub PYTHONPATH wskazującym na prototyp."""
import json,csv,html
from pathlib import Path
from hashlib import sha256
from energy_graph import validation,semantic
from energy_graph.extraction_models import DocumentaryGraph
root=Path(__file__).parent
raw=(root/'pary.json').read_bytes()
if sha256(raw).hexdigest()!=(root/'pary.sha256').read_text('ascii'):raise ValueError("Inna wersja par")
data=json.loads(raw)
rows=[]
details=[]
def diff(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        return sum(diff(a[k],b[k]) for k in a)
    if isinstance(a,list):
        assert len(a)==len(b)
        return sum(diff(x,y) for x,y in zip(a,b))
    return int(a!=b)
for c in data:
    assert diff(c['mutation'],c['control'])==1
    e=c['expected']
    for k in ['mutation','control']:DocumentaryGraph.model_validate(c[k])
    reports={k+str(int(flag)):validation.validate_draft(c[k],c['text'],'qwen',semantic=flag)[0] for flag in [False,True] for k in ['mutation','control']}
    for flag in [0,1]:
        control,bad=reports['control'+str(flag)],reports['mutation'+str(flag)]
        hit=any(x.severity=="error" and x.code==e['code'] and x.path==e['path'] for x in bad.issues)
        rows.append(dict(id=c['id'],kategoria=c['category'],semantyka=flag,trafienie=int(hit),blokada=int(bad.status=='INVALID'),alarm_kontrola=int(bool(control.issues)),tekst=c['text'],pole=e['field'],poprawne=e['before'],bledne=e['after'],komunikat=' | '.join(i.message for i in bad.issues)))
    details.append(dict(id=c['id'],reports={k:v.model_dump() for k,v in reports.items()}))
with (root/'wyniki.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],delimiter=';')
    w.writeheader();w.writerows(rows)
(root/'raporty.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf8')
for m in [semantic,validation]:
    file=Path(m.__file__)
    print(file.name,sha256(file.read_bytes()).hexdigest())
summary=[]
for cat in [*dict.fromkeys(c['category'] for c in data),None]:
    selected=[r for r in rows if not cat or r['kategoria']==cat]
    nums=[sum(r[key] for r in selected if r['semantyka']==flag) for flag in [0,1] for key in ['trafienie','blokada','alarm_kontrola']]
    summary.append([cat or 'Łącznie',len(selected)//2,*nums])
print(summary)
print('Wykryte', [r['id'] for r in rows if r['semantyka'] and r['trafienie']])
print('Alarmy', [r['id'] for r in rows if r['alarm_kontrola']])
def table(headers,body):
    def row(values,tag):
        return '<tr>'+''.join(f'<{tag}>{html.escape(str(v))}</{tag}>' for v in values)+'</tr>'
    return '<table>'+row(headers,'th')+''.join(row(v,'td') for v in body)+'</table>'
page="""<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kontrola semantyczna grafów</title>
<style>body{margin:4vw auto;max-width:980px;padding:0 3vw;font:16px/1.5 system-ui;color:#18324b}h1{line-height:1.15}p{max-width:84ch}small,b{color:#00675e}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:9px;text-align:left;border-bottom:1px solid #cfdee3}th{background:#173853;color:white}tr:nth-child(odd){background:#e8f4f4}summary{cursor:pointer}details{margin-top:16px}article{overflow:auto}tr{break-inside:avoid}@media print{th{color:black}td,th{padding:4px}}</style>
<small>ENERGYGRAPH &nbsp; / &nbsp; TEST REGUŁ SEMANTYCZNYCH</small>
<h1>Jak walidator radzi sobie ze zmianą sformułowania</h1>"""
total=summary[-1]
page+=f'<p><b>Wykryto {total[5]} z {total[1]} błędów ({100*total[5]/total[1]:.1f}%).</b> Liczba poprawnych grafów z alarmem wyniosła {total[7]}. Wynik dotyczy nowych opisów syntetycznych. Nie testowano tu modeli LLM.</p>'.replace('33.3','33,3')
page+=table(['Kategoria','Pary','Bez semantyki','Z semantyką','Pominięte','Alarmy na kontrolach'],[[s[0],s[1],s[2],s[5],s[1]-s[5],s[7]] for s in summary])
page+='<h2>Jak czytać wynik</h2><p>Każdy z 30 opisów otrzymał poprawny graf oraz kopię z jednym zmienionym polem. Oba grafy spełniają schemat. Porównano walidację z wyłączonymi oraz włączonymi regułami semantycznymi. Trafienie wymagało błędu o oczekiwanym kodzie i właściwej ścieżce. Alarm na kontroli oznacza dowolne ostrzeżenie lub błąd.</p>'
page+='<p>Poprzednie 30/30 dotyczyło powtórnego sprawdzenia znanych przykładów, obejmujących też strukturę i topologię. Tutaj celowo wybrano wyłącznie sprzeczności z opisem. Zbiory różnią się trudnością i składem. Bezpośrednie porównanie procentów byłoby mylące.</p>'
page+='<p>Przykłady przygotowała AI znająca reguły. Oczekiwane wyniki zapisano przed testem. Zestaw służy do rozwoju i wymaga sprawdzenia przez autora. Nie wchodzi do 60 odłożonych tekstów rzeczywistych.</p>'
page+='<h2>Wszystkie pary</h2><p>Strzałka pokazuje zmianę wprowadzoną do kopii grafu. Litery a, b i c oznaczają kolejne stacje w opisie.</p><article>'+table(['ID','Tekst','Zmiana','Wynik'],[[r['id'],r['tekst'],str(r['poprawne'])+' → '+str(r['bledne']),'Wykryty' if r['trafienie'] else 'Pominięty'] for r in rows if r['semantyka']])+'</article></html>'
(root/'raport.html').write_text(page,encoding='utf8')

