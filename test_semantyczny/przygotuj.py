"""Definicje par. Etap przygotowania nie importuje walidatora."""
from pathlib import Path
from copy import deepcopy
import json
from hashlib import sha256
root=Path(__file__).parent
cases=[]
def pair(group,rule,text,nodes,edges,path,value):
    gold=dict(entities=[dict(id=k,type=t,name=n,attributes=a,evidence=dict(quote=text)) for k,t,n,a in nodes],
              relationships=[dict(source=s,type=t,target=d,evidence=dict(quote=text)) for s,t,d in edges])
    bad=deepcopy(gold)
    p=path.replace("[",".").replace("]","").split(".")
    obj=bad
    for part in p[:-1]:
        obj=obj[int(part) if part.isdigit() else part]
    old=obj[p[-1]]
    assert old!=value
    obj[p[-1]]=value
    cases.append(dict(id=f"{rule}-{len(cases)%10+1:02d}",category=group,text=text,control=gold,mutation=bad,
                      expected=dict(code=rule,path=path.split("].")[0]+"]" if rule!="M01" else path,
                                    field=path,before=old,after=value)))

for text,kind,name,field,correct,wrong in [
("Stacja Topola pracuje na napięciu 110 kV.","Station","Topola","voltage_kv",110,220),
("Autotransformator AT7 ma moc znamionową 160 MVA.","Transformer","AT7","rated_power_mva",160,16),
("Napięcie znamionowe stacji Wydma wynosi 220 kV.","Station","Wydma","voltage_kv",220,110),
("W stacji o nazwie Ogród napięcie znamionowe wynosi 110 kV.","Station","Ogród","voltage_kv",110,400),
("Transformator TR5 o mocy 31,5 MVA przeszedł przegląd.","Transformer","TR5","rated_power_mva",31.5,315),
("Dla transformatora TR8 podano moc znamionową równą 63 MVA.","Transformer","TR8","rated_power_mva",63,630),
("Stacja Biała Wieś ma napięcie 400 kV.","Station","Biała Wieś","voltage_kv",400,40),
("TR9 to autotransformator. Jego moc znamionowa wynosi 250 MVA.","Transformer","TR9","rated_power_mva",250,25),
("Transformator Z4 ma moc 1 200 MVA.","Transformer","Z4","rated_power_mva",1200,200),
("Stacja Wrzos pracuje na napięciu 220 kV, a nie 110 kV.","Station","Wrzos","voltage_kv",220,110)]:
    pair("Parametry","M01",text,[("a",kind,name,{field:correct})],[],"entities[0].attributes."+field,wrong)

for i,s in enumerate([
"Linia {l} łączy stacje {a} oraz {b}.",
"Linia {l} biegnie od stacji {a} do stacji {b}.",
"Stacje {a} i {b} połączono linią {l}.",
"Linia {l} łączy stacje {a} i {b}.",
"Między stacjami {a} i {b} pracuje linia {l}.",
"Linia {l} ma dwa końce. Są nimi stacje {a} i {b}.",
"Linia {l} łączy stacje {a} oraz {b} i pracuje od maja.",
"Połączenie {l} łączy stacje {a} i {b}.",
"Linia {l} łączy stacje {a} i {b}, bez odgałęzień.",
"Na jednym końcu linii {l} znajduje się stacja {a}, na drugim stacja {b}."]):
    a,b,l="Nowy Las","Zielona Dolina",f"K{i+21}"
    text=s.format(a=a,b=b,l=l)+" Osobno opisano stację Młyn."
    nodes=[("l","Line",l,{}),("a","Station",a,{}),("b","Station",b,{}),("c","Station","Młyn",{})]
    pair("Końce linii","M02",text,nodes,[("l","CONNECTS","a"),("l","CONNECTS","b")],
         f"relationships[{i%2}].target","c")
for i,s in enumerate([
"Stacja {a} posiada transformator {t}.",
"W stacji {a} znajduje się transformator {t}.",
"Transformator {t} zainstalowano na terenie stacji {a}.",
"SE {a} zawiera autotransformator {t}.",
"Na wyposażeniu stacji {a} jest transformator {t}.",
"Stacja {a} zawiera transformator {t}, który przeszedł przegląd.",
"Transformator {t} należy do wyposażenia stacji {a}.",
"Stacja {a} ma na wyposażeniu transformator {t}.",
"Stacja {a} została zmodernizowana. W jej obrębie pracuje transformator {t}.",
"Stacja {a} mieści transformator {t}."]):
    a,t="Stary Most",f"TR{i+40}"
    text=s.format(a=a,t=t)+" Stacja Gaj pozostaje w eksploatacji."
    nodes=[("a","Station",a,{}),("b","Station","Gaj",{}),("t","Transformer",t,{})]
    pair("Przynależność transformatora","M03",text,nodes,[("a","CONTAINS","t")],"relationships[0].source","b")
assert len({x['text'] for x in cases})==30
data=json.dumps(cases,ensure_ascii=False,indent=2).encode()
with (root/'pary.json').open('xb') as f:f.write(data)
(root/'pary.sha256').write_text(sha256(data).hexdigest(),encoding='ascii')
print(len(cases),sha256(data).hexdigest())
