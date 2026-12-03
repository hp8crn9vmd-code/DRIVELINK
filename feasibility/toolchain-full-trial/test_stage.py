import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from stage import validate_manifest, extract

class StageTests(unittest.TestCase):
    def test_exact_manifest_and_archive(self):
        data=b"sample"
        digest=hashlib.sha256(data).hexdigest()
        key=("g","a","1","a-1.jar")
        name="g/a/1/a-1.jar"
        manifest={"status":"VERIFIED_CANDIDATE_NOT_APPROVED","verification_xml_sha256":"xml",
                  "files":[{"path":name,"sha256":digest,"bytes":len(data)}],"bytes":len(data)}
        rows=validate_manifest(manifest,{key:digest},"xml")
        with self.assertRaises(ValueError):
            validate_manifest({**manifest,"files":[{**manifest["files"][0],"path":"../bad"}]},{key:digest},"xml")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            archive=root/"raw.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("coverage-maven/"+name,data)
                z.writestr("coverage-manifest.json","{}")
                z.writestr("verification-metadata.xml","xml")
            with zipfile.ZipFile(archive) as z:
                extract(z,rows,root/"repo")
            self.assertEqual((root/"repo"/name).read_bytes(),data)
            with zipfile.ZipFile(archive,"a") as z:
                z.writestr("../unexpected",b"bad")
            with zipfile.ZipFile(archive) as z:
                with self.assertRaises(ValueError):
                    extract(z,rows,root/"bad")
