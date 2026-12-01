import sys, pathlib, tempfile, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from quality import inspect_size, MAX_APK
class QualityTests(unittest.TestCase):
    def test_size(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"a.apk"
            p.write_bytes(b"abc")
            self.assertEqual(inspect_size(p),(3,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"))
    def test_limits(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"a.apk"
            for size in (0,MAX_APK+1):
                p.write_bytes(b"x"*size)
                with self.assertRaises(ValueError): inspect_size(p)
