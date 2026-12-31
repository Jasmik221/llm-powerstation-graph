"""Second development set. Source excerpts are separated by explicit cuts."""
from copy import deepcopy
from .cases import CASES as V1

CASES_V2 = {}


def register(slug, title, text, note, nodes, edges):
    old = V1[f"dev-pse-{slug}-v1"]
    uid = f"dev-pse-{slug}-v2"
    entities = [dict(id=key, type=kind, name=name, attributes=attrs,
                     evidence={"quote": quote}) for key, kind, name, attrs, quote in nodes]
    relationships = [dict(source=a, type=kind, target=b, attributes=attrs,
                          evidence={"quote": quote}) for a, kind, b, attrs, quote in edges]
    CASES_V2[uid] = dict(id=uid, title=title, text=text, source=old["source"], note=note,
                         gold=dict(entities=entities, relationships=relationships))


for slug, suffix, attrs, note in [
    ("litpol", " zostanie wykorzystana do synchronizacji systemów elektroenergetycznych Państw Bałtyckich z systemem Europy kontynentalnej.",
     {"circuits": 2}, "Dwa tory jednej linii. Alytus i Olita oznaczają tę samą stację."),
    ("swepol", " To kabel prądu stałego (HVDC) o łącznej długości ponad 250 km.",
     {"length_km": 250, "length_qualifier": "gt"},
     "600 MW to moc połączenia. 250 km jest dolną granicą, nie dokładną długością.")
]:
    case = deepcopy(V1[f"dev-pse-{slug}-v1"])
    case["id"] = f"dev-pse-{slug}-v2"
    case["text"] += suffix
    case["note"] = note
    line = case["gold"]["entities"][0]
    line["attributes"].update(attrs)
    line["evidence"]["quote"] = case["text"]
    CASES_V2[case["id"]] = case


first = V1["dev-pse-dobrzen-v1"]["text"]
connection = ("W okolicy miejscowości Goszcz (gm. Twardogóra) linia zostanie podłączona "
              "do istniejącej już linii 400 kV relacji Pasikurowice – Ostrów.")
description = first + " […] " + connection + " Łączna długość wyniesie około 40 km."
register("dobrzen", "Dobrzeń · planowane wpięcie koło Goszczu", description,
         "Nowa linia → istniejąca linia. Brak pozostałych końców w opisie uzasadnia ostrzeżenia T02.",
         [("new", "Line", "Dobrzeń – Pasikurowice (Ostrów)",
           dict(voltage_kv=400, planned=True, length_km=40, length_qualifier="approx"), description),
          ("existing", "Line", "Pasikurowice – Ostrów", {"voltage_kv": 400}, connection)],
         [("new", "CONNECTS", "existing", {"planned": True}, connection)])

intro = V1["dev-pse-lomza-v1"]["text"]
heading = "Zostały do niego wprowadzone 2 napowietrzne linie przesyłowe:"
narew = "jednotorowa linia 400 kV ze stacji Narew,"
ostro = "dwutorowa linia 400 kV ze stacji Ostrołęka,"
description = intro + " […] " + heading + "\n" + narew + "\n" + ostro
nodes = [("lomza", "Station", "Łomża", {"voltage_kv": 400}, intro),
         ("oltarzew", "Station", "Ołtarzew", {}, intro)]
edges = []
for key, name, excerpt, circuits in [("narew", "Narew", narew, 1),
                                     ("ostroleka", "Ostrołęka", ostro, 2)]:
    line_id = "line_" + key
    nodes.extend([(key, "Station", name, {}, excerpt),
                  (line_id, "Line", name + " – Łomża",
                   dict(voltage_kv=400, circuits=circuits), description)])
    edges.extend([(line_id, "CONNECTS", key, {}, excerpt),
                  (line_id, "CONNECTS", "lomza", {}, description)])
register("lomza", "Łomża · dwie wprowadzone linie", description,
         "Nazwy linii utworzono z końców. Ołtarzew to porównanie chronologiczne. "
         "Zakres obejmuje dwie wprowadzone linie, bez późniejszego planu Ełk-Bis.", nodes, edges)

station = "modernizacji stacji 400/220/110/15 kV Połaniec"
unit = V1["dev-pse-polaniec-v1"]["text"]
cable = "wykonanie linii kablowej 110 kV między autotransformatorem AT3 a rozdzielnią 110 kV."
description = " […] ".join((station, unit, cable))
register("polaniec", "Połaniec · AT3, kabel i rozdzielnia", description,
         "400/110 kV to strony AT3. Wielopoziomowe napięcia stacji pozostają w cytacie. "
         "Rozdzielnia jest osobnym obiektem. Nie zakładamy dodatkowych szyn.",
         [("station", "Station", "Połaniec", {}, station),
          ("at3", "Transformer", "AT3", dict(hv_kv=400, lv_kv=110, rated_power_mva=330), unit),
          ("line", "Line", "linia kablowa 110 kV", {"voltage_kv": 110}, cable),
          ("switch", "Switchgear", "rozdzielnia 110 kV", {"voltage_kv": 110}, cable)],
         [("station", "CONTAINS", "at3", {}, description),
          ("line", "CONNECTS", "at3", {}, cable),
          ("line", "CONNECTS", "switch", {}, cable)])

title = "Wymiana transformatora wraz z dostosowaniem infrastruktury w stacji 220/110 kV Jamki (w budowie)"
body = V1["dev-pse-jamki-v1"]["text"]
register("jamki", "Jamki · planowany AT3", title + "\n" + body,
         "220/110 kV dotyczy stacji. Instalacja AT3 jest celem inwestycji.",
         [("jamki", "Station", "Jamki", dict(hv_kv=220, lv_kv=110), title),
          ("at3", "Transformer", "AT3", dict(rated_power_mva=275, planned=True), body)],
         [("jamki", "CONTAINS", "at3", {"planned": True}, body)])

