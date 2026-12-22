"""Development fixture, annotated before running the model. Requires author review."""

SENTENCE = "LitPol Link działa od 2015 r. i łączy stacje Ełk Bis w Polsce oraz Alytus (Olita) na Litwie."
TEXT = SENTENCE + " Ta dwutorowa linia o napięciu 400 kV"
SOURCE = "https://www.pse.pl/-/wzmocniona-ochrona-polaczenia-polska-litwa"
CASE_ID = "dev-pse-litpol-v1"
GOLD = {
    "entities": [
        {"id": "line", "type": "Line", "name": "LitPol Link", "attributes": {"voltage_kv": 400},
         "evidence": {"quote": TEXT}},
        {"id": "elk", "type": "Station", "name": "Ełk Bis", "evidence": {"quote": SENTENCE}},
        {"id": "alytus", "type": "Station", "name": "Alytus", "evidence": {"quote": SENTENCE}},
    ],
    "relationships": [
        {"source": "line", "type": "CONNECTS", "target": end, "evidence": {"quote": SENTENCE}}
        for end in ("elk", "alytus")
    ],
}
ALIASES = {"alytus (olita)": "alytus", "olita": "alytus"}
