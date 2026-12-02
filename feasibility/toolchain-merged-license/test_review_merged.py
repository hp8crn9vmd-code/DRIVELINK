import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from review_merged import collect

class LicenseTests(unittest.TestCase):
    def test_pinned_declaration_notice_and_missing_pom(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            a=root/"g/a/1"
            b=root/"g/b/1"
            a.mkdir(parents=True)
            b.mkdir(parents=True)
            pom=a/"a-1.pom"
            pom.write_text("<project><groupId>g</groupId><artifactId>a</artifactId><version>1</version><licenses><license><name>Apache-2.0</name></license></licenses></project>")
            jar=b/"b-1.jar"
            with zipfile.ZipFile(jar,"w") as z:
                z.writestr("META-INF/LICENSE",b"example")
            pins={("g","a","1",pom.name):hashlib.sha256(pom.read_bytes()).hexdigest(),
                  ("g","b","1",jar.name):hashlib.sha256(jar.read_bytes()).hexdigest()}
            report=collect(pins,root,{"g:a:1","g:b:1"})
            self.assertEqual(report["pom_status_selected"],{"DIRECT_DECLARATION":1,"NO_PINNED_POM":1})
            self.assertEqual(report["jars_with_notice_entries"],1)
            with self.assertRaises(ValueError):
                collect(pins,root,{"g:c:1"})
