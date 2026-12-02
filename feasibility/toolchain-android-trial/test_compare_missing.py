import unittest
from compare_missing import validate, ROOTS

class MissingComparisonTests(unittest.TestCase):
    def fixture(self):
        rows=[]
        pins={}
        for value in sorted(ROOTS):
            g,a,v=value.split(":")
            name=f"{a}-{v}.jar"
            pins[(g,a,v,name)]="a"*64
            rows.append({"coordinate":value,"name":name,"sha256":"a"*64})
        return {"status":"OBSERVED_NOT_APPROVED","components":sorted(ROOTS),"artifacts":rows},pins
    def test_complete(self):
        obs,pins=self.fixture()
        self.assertEqual(len(validate(obs,pins)),3)
    def test_missing_or_changed_rejected(self):
        obs,pins=self.fixture()
        obs["artifacts"].pop()
        with self.assertRaises(ValueError):
            validate(obs,pins)
        obs,pins=self.fixture()
        obs["artifacts"][0]["sha256"]="b"*64
        with self.assertRaises(ValueError):
            validate(obs,pins)
