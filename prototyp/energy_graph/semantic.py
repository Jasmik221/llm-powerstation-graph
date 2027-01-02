"""Conservative source checks for explicit Polish statements in documentary graphs."""
import re
from collections import Counter, defaultdict
from decimal import Decimal

UNITS = {"km":"length_km", "mw":"power_mw", "mva":"rated_power_mva", "kv":"voltage_kv"}
LABELS = {"km":"km", "mw":"MW", "mva":"MVA", "kv":"kV"}
FIELDS = {"Line":{"km","mw","kv"}, "Transformer":{"mva"}, "Station":{"kv"}}
NAME = r"[\w-]+(?:\s+[A-ZŁŻŚÓĘĄĆŃŹÄÖÜ][\w-]*)*"
PAIR = re.compile(r"(?i:\błączy stacje)\s+("+NAME+r")\s+(?:i|oraz)\s+("+NAME+r")$")
CONTAINS = re.compile(r"(?i:stacja|se)\s+("+NAME+r")\s+(?i:zawiera|posiada)\s+(?i:(?:auto)?transformator)\s+([\w-]+)\b")
MEASURE = re.compile(r"(?<![\w.,/+-])(\d+(?:[.,]\d+)?)\s*(km|MW|MVA|kV)\b",re.I)


def norm(name):
    return " ".join(name.casefold().split())


def source_facts(text):
    measures, ends, owners = defaultdict(set), defaultdict(set), defaultdict(set)
    for sentence in re.split(r"\.(?=\s|$)|[!?\n;…]", text):
        s = " ".join(sentence.strip(" []").split())
        if re.search(r"\b(?:nie|zamiast|zmieniono|wcześniej|dawniej|poprzednio|od|do|około|ponad|poniżej|powyżej)\b|[<>~–—]|\d\s+\d{3}\b",s,re.I):
            continue
        owner = CONTAINS.match(s)
        if owner:
            owners[norm(owner[2])].add(norm(owner[1]))
            kind, name, tail = "Transformer", norm(owner[2]), s[owner.end():]
        else:
            subject = re.match(r"(?i:linia|połączenie|połaczenie|stacja|se|(?:auto)?transformator)\s+(.+)",s)
            # Split off the subject only at an explicit predicate.
            body = subject[1] if subject else s
            parts = re.split(r"\s+(?=ma |o (?:mocy|napięciu|długości) |łączy stacje |pracuje )",body,maxsplit=1,flags=re.I)
            if len(parts)!=2 or not re.fullmatch(NAME,parts[0]):
                continue
            name,tail = norm(parts[0]),parts[1]
            prefix = s.split()[0].casefold()
            if not subject and not name.endswith(" link"):
                continue
            kind = ("Station" if prefix in {"stacja","se"} else
                    "Transformer" if prefix.endswith("transformator") else "Line")
        if kind=="Line":
            pair = PAIR.search(tail)
            if pair and norm(pair[1])!=norm(pair[2]):
                ends[name].add(frozenset((norm(pair[1]),norm(pair[2]))))
            tail = re.split(r"\błączy\b",tail,maxsplit=1,flags=re.I)[0]
        if re.search(r"\b(?:lini[aeię]|stacj[aeię]|(?:auto)?transformator\w*|generator\w*|kabel|szyn\w*|odbiór|obciążenie|strat\w*)\b",tail,re.I):
            continue
        for match in MEASURE.finditer(tail):
            unit = match[2].lower()
            if unit not in FIELDS[kind]:
                continue
            key = (kind,name,UNITS[unit])
            measures[key].add(Decimal(match[1].replace(",",".")))
    return measures, ends, owners


def check_semantics(nodes, paths, relations, text, report):
    measures, ends, owners = source_facts(text)
    names = Counter((n.type,norm(n.name)) for n in nodes.values())
    # Unit mismatches alone warrant review, not rejection: conversions may be legitimate.
    units = set(re.findall(r"(?<![a-z])(?:mw|mva|km|kv)\b",text.casefold()))
    for uid,node in nodes.items():
        if node.evidence.status != "EXPLICIT":
            continue
        for unit,field in UNITS.items():
            if node.attributes.get(field) is not None and unit not in units and norm(node.evidence.quote) in norm(text):
                report.add("M05",paths[uid]+".attributes."+field,
                           f"Brak jednostki {LABELS[unit]} w źródle. Sprawdź wartość i przeliczenie.",warning=True)
        if names[node.type,norm(node.name)] != 1:
            continue
        for unit in FIELDS.get(node.type,()):
            field = UNITS[unit]
            values = measures.get((node.type,norm(node.name),field),set())
            if len(values)!=1:
                continue
            expected = next(iter(values))
            value = node.attributes.get(field)
            path = paths[uid]+".attributes."+field
            if value is None:
                report.add("M04",path,f"W opisie {node.name} występuje {expected} {LABELS[unit]}. Sprawdź brak parametru.",warning=True)
            elif Decimal(str(value)).is_finite() and Decimal(str(value))!=expected:
                report.add("M01",path,f"{node.name}: w tekście {expected} {LABELS[unit]}, w grafie {value} {LABELS[unit]}.")
    for path,edge in relations:
        if edge.evidence.status != "EXPLICIT":
            continue
        a,b = nodes[edge.source],nodes[edge.target]
        if (a.type,edge.type,b.type)==("Line","CONNECTS","Station"):
            pairs = ends.get(norm(a.name),set())
            if len(pairs)==1 and norm(b.name) not in next(iter(pairs)):
                report.add("M02",path,f"Stacja {b.name} nie należy do pary wskazanej dla linii {a.name}.")
        if (a.type,edge.type,b.type)==("Station","CONTAINS","Transformer"):
            stations = owners.get(norm(b.name),set())
            if names[b.type,norm(b.name)] == 1 and len(stations)==1 and norm(a.name) not in stations:
                report.add("M03",path,f"W opisie transformator {b.name} przypisano do stacji {next(iter(stations))}.")

