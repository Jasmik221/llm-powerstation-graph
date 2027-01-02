import unittest
from energy_graph.semantic import source_facts
from energy_graph.validation import validate_draft
from energy_graph.cases_v2 import CASES_V2


class SemanticTests(unittest.TestCase):
    def codes(self, text, attrs):
        node = dict(id="x",name="Rzeka",type="Line",attributes=attrs,evidence=dict(quote=text))
        draft = dict(entities=[node], relationships=[])
        return [i for i in validate_draft(draft,text,"qwen")[0].issues if i.code.startswith("M")]

    def test_decimal_and_unit(self):
        text = "Linia Rzeka ma długość 8,5 km."
        self.assertFalse(self.codes(text,dict(length_km=8.5)))
        self.assertEqual(self.codes(text,dict(length_km=85))[0].code,"M01")
        self.assertEqual(self.codes(text,{})[0].severity,"warning")
        issue=self.codes("Linia Rzeka ma moc 25 MVA.",dict(power_mw=1))[0]
        self.assertEqual((issue.code,issue.severity),("M05","warning"))

    def test_abstain(self):
        for text in ["Linia Rzeka ma moc ponad 250 MW.","Linia Rzeka ma moc 1 200 MW.",
                     "Linia Rzeka ma moc 20 MW. Linia Rzeka ma moc 30 MW.",
                     "Linia Rzeka nie ma mocy 20 MW."]:
            self.assertFalse(self.codes(text,dict(power_mw=10)))

    def test_names_and_owners(self):
        _,ends,owners=source_facts("Linia Rzeka łączy stacje Nowy Sącz oraz Łódź. SE Most posiada transformator TR7.")
        self.assertIn(frozenset(["nowy sącz","łódź"]),ends["rzeka"])
        self.assertEqual(owners["tr7"],{"most"})

    def test_reference_graphs(self):
        for case in CASES_V2.values():
            report,_=validate_draft(case["gold"],case["text"],"qwen")
            self.assertFalse([i for i in report.issues if i.code.startswith("M")])

