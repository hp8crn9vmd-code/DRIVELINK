import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from restore_repository import restore

class RestoreTests(unittest.TestCase):
    def test_exact_restore(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            archive=p/"a.zip"
            name="g/a/1/a.jar"
            data=b"sample"
            expected={Path(name):{"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}}
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr(name,data)
            digest=hashlib.sha256(archive.read_bytes()).hexdigest()
            restore(archive,p/"repo",expected,digest)
            self.assertEqual((p/"repo"/name).read_bytes(),data)
            with self.assertRaises(ValueError):
                restore(archive,p/"invalid",expected,"0"*64)
    def test_unexpected_entry_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            archive=p/"a.zip"
            with zipfile.ZipFile(archive,"w") as z:
                z.writestr("../outside",b"test")
            with self.assertRaises(ValueError):
                restore(archive,p/"repo",{},hashlib.sha256(archive.read_bytes()).hexdigest())
            self.assertFalse((p/"outside").exists())
