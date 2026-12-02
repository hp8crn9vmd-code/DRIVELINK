import unittest
from supplement_merged import collect,publisher_url

class SupplementalTests(unittest.TestCase):
    def test_exact_publisher_paths(self):
        self.assertEqual(publisher_url(("com.android.tools.build","gradle","9.3.1")),"https://dl.google.com/dl/android/maven2/com/android/tools/build/gradle/9.3.1/gradle-9.3.1.pom")
        self.assertEqual(publisher_url(("org.jetbrains.kotlin","kotlin-stdlib","2.4.21")),"https://repo.maven.apache.org/maven2/org/jetbrains/kotlin/kotlin-stdlib/2.4.21/kotlin-stdlib-2.4.21.pom")
    def test_parent_inheritance_and_deduplicated_fetch(self):
        parent=("g","parent","1")
        seen=[]
        def fetcher(key,opener):
            seen.append(key)
            return {"status":"PUBLISHER_POM_OBSERVED_NOT_PINNED","pom":{"status":"PARSED","parent":None if key==parent else parent,"licenses":[{"name":"Apache-2.0","url":""}] if key==parent else []}}
        result,records=collect([{"coordinate":"g:a:1","selected":True},{"coordinate":"g:b:1","selected":False}],None,fetcher)
        self.assertEqual(len(records),3)
        self.assertEqual(seen.count(parent),1)
        self.assertTrue(all(r["pom_license"]["status"]=="INHERITED_DECLARATION" for r in result))
    def test_missing_publisher_stays_unresolved(self):
        result,_=collect([{"coordinate":"g:a:1","selected":True}],None,lambda key,opener:{"status":"PUBLISHER_POM_UNAVAILABLE"})
        self.assertEqual(result[0]["pom_license"]["status"],"NO_PINNED_POM")
