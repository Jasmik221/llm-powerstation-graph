"""Paired synthetic tests of the existing validator. No database or LLM required."""
from pathlib import Path
from copy import deepcopy
from collections import Counter
import csv
import json
import sys
from energy_graph.validation import validate_draft


def control(i):
    voltage, length, power = (110, 220, 400)[i % 3], 10+i, 60+i
    text = (f"Linia L{i} o napięciu {voltage} kV, długości {length} km i mocy {power} MW "
            f"łączy stacje A{i} i B{i}. Stacja C{i} zawiera transformator T{i} "
            f"o napięciach 110/15 kV i mocy znamionowej 25 MVA.")
    def node(code, kind, **attrs):
        return dict(id=code, name=f"{code}{i}", type=kind, attributes=attrs,
                    evidence=dict(quote=text))
    def edge(a, rel, b):
        return dict(source=a, type=rel, target=b, evidence=dict(quote=text))
    return text, dict(entities=[
        node("L","Line",voltage_kv=voltage,length_km=length,power_mw=power),
        node("A","Station"),node("B","Station"),node("C","Station"),
        node("T","Transformer",hv_kv=110,lv_kv=15,rated_power_mva=25)],
        relationships=[edge("L","CONNECTS","A"),edge("L","CONNECTS","B"),
                       edge("C","CONTAINS","T")])


# One deliberate modification per graph. Semantic misses have no existing rule.
tests = [
    ("Brak nazwy", "entities[1].name", "S02", None),
    ("Pusta nazwa", "entities[2].name", "S02", " "),
    ("Powtórzony identyfikator", "entities[2].id", "S01", "A"),
    ("Nieznany typ obiektu", "entities[3].type", "S02", "Foo"),
    ("Brak identyfikatora", "entities[4].id", "S02", None),
    ("Brak celu", "relationships[0].target", "S02", None),
    ("Nieznana relacja", "relationships[1].type", "S02", "FOO"),
    ("Dodatkowe pole", "entities[1].other", "S02", 1),
    ("Napięcie jako tekst", "entities[0].attributes", "S02", "110", "voltage_kv"),
    ("Atrybuty jako lista", "entities[1].attributes", "S02", []),
    ("Nieistniejący cel", "relationships[0]", "T01", "X", "target"),
    ("Nieistniejące źródło", "relationships[1]", "T01", "X", "source"),
    ("Pętla własna", "relationships[0]", "T04", "L", "target"),
    ("Powtórzone połączenie", "relationships[1]", "T04", "A", "target"),
    ("Stacja łączy stację", "relationships[0]", "T03", "C", "source"),
    ("Linia zawiera stację", "relationships[1]", "T03", "CONTAINS", "type"),
    ("Stacja zawiera linię", "relationships[2]", "T03", "L", "target"),
    ("Niewłaściwa stacja początkowa", "relationships[0]", "TREŚĆ", "C", "target"),
    ("Niewłaściwa stacja końcowa", "relationships[1]", "TREŚĆ", "C", "target"),
    ("Transformator w innej stacji", "relationships[2]", "TREŚĆ", "B", "source"),
    ("Zerowa długość", "entities[0].attributes.length_km", "D01", 0),
    ("Ujemna długość", "entities[0].attributes.length_km", "D01", -2),
    ("Ujemne napięcie", "entities[0].attributes.voltage_kv", "D01", -110),
    ("Zerowe napięcie", "entities[0].attributes.voltage_kv", "D01", 0),
    ("Zerowa moc znamionowa", "entities[4].attributes.rated_power_mva", "D01", 0),
    ("Ujemna moc znamionowa", "entities[4].attributes.rated_power_mva", "D01", -25),
    ("Górne napięcie poniżej dolnego", "entities[4].attributes.hv_kv", "D04", 10),
    ("Moc MW niezgodna z opisem", "entities[0].attributes.power_mw", "TREŚĆ", 600),
    ("Długość niezgodna z opisem", "entities[0].attributes.length_km", "TREŚĆ", 350),
    ("Moc MVA niezgodna z opisem", "entities[4].attributes.rated_power_mva", "TREŚĆ", 63),
]


def run(dest):
    dest.mkdir(exist_ok=True,parents=True)
    records, rows = [], []
    for i,(label,path,code,value,*suffix) in enumerate(tests,1):
        text, graph = control(i)
        bad = deepcopy(graph)
        parts = path.replace("[",".").replace("]","").split(".")+suffix
        target = bad
        for p in parts[:-1]:
            target = target[int(p) if p.isdigit() else p]
        if value is None:
            del target[parts[-1]]
        else:
            target[parts[-1]] = value
        clean = validate_draft(graph,text,"qwen")[0]
        report = validate_draft(bad,text,"qwen")[0]
        found = any(x.severity=="error" and x.path==path and
                    (x.code==code or code=="TREŚĆ") for x in report.issues)
        category = ["Struktura","Topologia","Parametry"][(i-1)//10]
        row=dict(nr=i,kategoria=category,blad=label,miejsce=path,regula=code,
                 wykryty=int(found),alarm_na_kontroli=int(bool(clean.issues)),
                 zgloszenia=" | ".join(x.code+" "+x.path for x in report.issues))
        rows.append(row)
        records.append(dict(row=row,text=text,control=graph,mutation=bad,
                            control_report=clean.model_dump(),report=report.model_dump()))
    with (dest/"kontrola.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    (dest/"kontrola.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf8")
    print(Counter(r["kategoria"] for r in rows if r["wykryty"]))
    print("Alarmy",sum(r["alarm_na_kontroli"] for r in rows))
    print("Pominięte", [r["nr"] for r in rows if not r["wykryty"]])


if __name__=="__main__":
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path("kontrola"))

