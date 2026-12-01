import io
import unittest
import warnings
import zipfile
from verify_variants import verify_archive, verify_permissions

class VariantGateTests(unittest.TestCase):
    def archive(self,entries):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            for name,content in entries:
                z.writestr(name,content)
        buf.seek(0)
        return buf

    def check(self,entries):
        verify_archive(self.archive(entries),b"LAB",b"ROAD")

    def test_valid(self):
        self.check([("classes.dex",b"LAB"),("classes2.dex",b"other")])

    def test_missing_marker(self):
        with self.assertRaises(ValueError):
            self.check([("classes.dex",b"other")])

    def test_foreign_secondary(self):
        with self.assertRaises(ValueError):
            self.check([("classes.dex",b"LAB"),("classes2.dex",b"ROAD")])

    def test_missing_primary(self):
        with self.assertRaises(ValueError):
            self.check([("classes2.dex",b"LAB")])

    def test_unexpected_dex(self):
        with self.assertRaises(ValueError):
            self.check([("classes.dex",b"LAB"),("assets/hidden.dex",b"ROAD")])

    def test_native_library(self):
        with self.assertRaises(ValueError):
            self.check([("classes.dex",b"LAB"),("lib/arm64-v8a/libx.so",b"x")])

    def test_duplicate(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            buf=self.archive([("classes.dex",b"LAB"),("classes.dex",b"LAB")])
        with self.assertRaises(ValueError):
            verify_archive(buf,b"LAB",b"ROAD")

    def test_permissions(self):
        verify_permissions("package: com.drivelink.foundation.lab\n","lab")
        for output in ("package: com.drivelink.foundation.road","package: com.drivelink.foundation.lab\nuses-permission: android.permission.INTERNET"):
            with self.assertRaises(ValueError):
                verify_permissions(output,"lab")
