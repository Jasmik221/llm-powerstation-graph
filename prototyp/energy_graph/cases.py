"""Short Polish excerpts. All cases are for development, pending manual review."""
from .pilot import CASE_ID, GOLD, SOURCE, TEXT

CASES = {CASE_ID: dict(id=CASE_ID, title="LitPol Link", text=TEXT, source=SOURCE, gold=GOLD,
    note="400 kV dotyczy linii. Alytus i Olita to nazwy tej samej stacji.")}


def add(slug, title, source, text, note, nodes, edges=()):
    uid = "dev-pse-" + slug + "-v1"
    gold = dict(entities=[
        dict(id=key, type=kind, name=name, attributes=attrs, evidence={"quote": text})
        for key, kind, name, attrs in nodes
    ], relationships=[
        dict(source=a, type=kind, target=b, evidence={"quote": text})
        for a, kind, b in edges
    ])
    CASES[uid] = dict(id=uid, title=title, source=source, text=text, note=note, gold=gold)


add("swepol", "SwePol Link",
    "https://www.pse.pl/-/wzmocniona-ochrona-polaczenia-polska-szwecja",
    "Połaczenie SwePol Link ma moc 600 MW i łączy stacje Słupsk i Stärno w pobliżu Karlshamm na południowym wybrzeżu Szwecji.",
    "Zachowano pisownię PSE. Karlshamm to lokalizacja, a 600 MW to moc połączenia.",
    [("line", "Line", "SwePol Link", {"power_mw": 600}),
     ("slupsk", "Station", "Słupsk", {}), ("starno", "Station", "Stärno", {})],
    [("line", "CONNECTS", "slupsk"), ("line", "CONNECTS", "starno")])

add("dobrzen", "Dobrzeń – Pasikurowice (Ostrów)",
    "https://inwestycje.pse.pl/linia-elektroenergetyczna-dobrzen-pasikurowice-z-decyzja-lokalizacyjna/",
    "25 kwietnia 2025 r. wojewoda dolnośląski wydał decyzję lokalizacyjną dla budowy linii 400 kV Dobrzeń – Pasikurowice (Ostrów).",
    "Planowana linia. Sama nazwa trasy nie potwierdza typu końców. Oczekiwane ostrzeżenie T02.",
    [("line", "Line", "Dobrzeń – Pasikurowice (Ostrów)", {"voltage_kv": 400})])

add("lomza", "Łomża i Ołtarzew",
    "https://www.pse.pl/-/kolejne-zakonczone-inwestycje-w-strategicznym-projekcie-budowy-polaczenia-elektroenergetycznego-polska-8211-litwa",
    "Stacja elektroenergetyczna (SE) 400 kV Łomża to kolejny po stacji Ołtarzew obiekt, który został uruchomiony",
    "400 kV dotyczy Łomży. Kolejność uruchomienia nie dowodzi połączenia obu stacji.",
    [("lomza", "Station", "Łomża", {"voltage_kv": 400}), ("oltarzew", "Station", "Ołtarzew", {})])

add("polaniec", "Połaniec · AT3",
    "https://inwestycje.pse.pl/modernizacja-stacji-elektroenergetycznej-polaniec-zakonczono-pierwszy-etap-prac/",
    "instalację nowego autotransformatora AT3 400/110 kV o mocy 330 MVA,",
    "Fragment listy prac. Oceniana jest moc znamionowa. Para napięć pozostaje w cytacie poza zakresem metryk. Nazwa stacji występuje poza fragmentem.",
    [("at3", "Transformer", "AT3", {"rated_power_mva": 330})])

add("jamki", "Jamki · planowana instalacja",
    "https://inwestycje.pse.pl/",
    "Celem inwestycji jest instalacja nowej jednostki autotransformatora AT3 mocy 275 MVA w SE Jamki",
    "Planowany stan stacji. Relacja opisuje projekt, bez potwierdzenia uruchomienia. Źródło PSE, sekcja wymiany transformatora w Jamkach.",
    [("jamki", "Station", "Jamki", {}), ("at3", "Transformer", "AT3", {"rated_power_mva": 275})],
    [("jamki", "CONTAINS", "at3")])
