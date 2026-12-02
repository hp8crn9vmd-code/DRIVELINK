import unittest
from build_dependency_paths import paths

class BuildDependencyPathsTests(unittest.TestCase):
    def fixture(self):
        a="com.android.tools.build:gradle:8.8.2"
        k="org.jetbrains.kotlin:kotlin-gradle-plugin:2.1.10"
        n="io.netty:netty-common:4.1.93.Final"
        graph={"components":[a,k,n],"edges":[["@root",a],["@root",k],[a,n],[n,a]]}
        return graph,{tuple(x.split(":")) for x in graph["components"]},a,k,n

    def test_shortest_path_with_cycle(self):
        g,p,a,k,n=self.fixture()
        result=paths(g,p)
        self.assertEqual(result[tuple(n.split(":"))],["@root",a,n])
        self.assertEqual(result[tuple(k.split(":"))],["@root",k])

    def test_unpinned_component_rejected(self):
        g,p,a,k,n=self.fixture()
        with self.assertRaises(ValueError):
            paths(g,p-{tuple(n.split(":"))})

    def test_missing_plugin_or_disconnected_rejected(self):
        g,p,a,k,n=self.fixture()
        g["edges"]=[["@root",a],[a,n]]
        with self.assertRaises(ValueError):
            paths(g,p)
        g["components"].remove(k)
        with self.assertRaises(ValueError):
            paths(g,p)

    def test_duplicate_and_unknown_edges_rejected(self):
        g,p,a,k,n=self.fixture()
        for e in (["@root",a],[n,"unknown"]):
            with self.subTest(edge=e),self.assertRaises(ValueError):
                paths({**g,"edges":g["edges"]+[e]},p)
