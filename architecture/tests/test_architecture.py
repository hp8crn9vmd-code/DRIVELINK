import json, pathlib, unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
class ArchitectureTests(unittest.TestCase):
    def setUp(self):
        self.m=json.loads((ROOT/"architecture/modules.json").read_text())
    def test_schema(self): self.assertEqual(self.m["schema"],1)
    def test_unique(self):
        ids=[x["id"] for x in self.m["modules"]]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(len(ids),24)
    def test_dependencies(self):
        ids={x["id"] for x in self.m["modules"]}
        for x in self.m["modules"]:
            self.assertTrue(set(x["depends"])<=ids-{x["id"]})
    def test_acyclic(self):
        graph={x["id"]:x["depends"] for x in self.m["modules"]}
        done=set()
        def visit(node,stack):
            self.assertNotIn(node,stack)
            if node in done: return
            for dep in graph[node]: visit(dep,stack|{node})
            done.add(node)
        for node in graph: visit(node,set())
    def test_profiles(self):
        self.assertIs(self.m["profiles"]["lab"]["vehicle_io"],False)
        self.assertIs(self.m["profiles"]["lab"]["actual_launch"],False)
        self.assertIs(self.m["profiles"]["road"]["release_authorized"],False)
        self.assertEqual(self.m["physical_gates"],"pending")
