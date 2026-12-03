import hashlib
import tempfile
import unittest
from pathlib import Path
from verified_repository import relative, expected_files, verify

class VerifiedRepositoryTests(unittest.TestCase):
    def fixture(self):
        key=("org.example","x","1","x-1.jar")
        data=b"test"
        digest=hashlib.sha256(data).hexdigest()
        path=relative(key)
        evidence=[{"coordinate":list(key),"sha256":digest,"bytes":len(data),
                   "source":"https://repo.maven.apache.org/maven2/"+path.as_posix()}]
        return path,data,expected_files({key:digest},evidence)
    def test_exact_set_and_digest(self):
        path,data,expected=self.fixture()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            f=root/path
            f.parent.mkdir(parents=True)
            f.write_bytes(data)
            verify(root,expected)
            f.write_bytes(b"evil")
            with self.assertRaises(ValueError):
                verify(root,expected)
            f.write_bytes(data)
            (root/"extra").write_text("x")
            with self.assertRaises(ValueError):
                verify(root,expected)
    def test_symlink_rejected(self):
        path,data,expected=self.fixture()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"repo"
            f=root/path
            f.parent.mkdir(parents=True)
            target=Path(d)/"outside"
            target.write_bytes(data)
            f.symlink_to(target)
            with self.assertRaises(ValueError):
                verify(root,expected)
    def test_path_and_source_rejected(self):
        with self.assertRaises(ValueError):
            relative(("..","x","1","x.jar"))
        key=("g","a","1","a-1.jar")
        with self.assertRaises(ValueError):
            expected_files({key:"a"},[{"coordinate":list(key),"sha256":"a","bytes":1,"source":"https://example.com/a"}])
