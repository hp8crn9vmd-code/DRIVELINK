import io
import pathlib
import tempfile
from permission_manifest import verify_manifest, verify_source_manifests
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

    def test_source_manifest_current_contract(self):
        verify_source_manifests(pathlib.Path(__file__).resolve().parent / "app/src")

    def test_source_manifest_rejects_new_privileges_and_components(self):
        source=(pathlib.Path(__file__).resolve().parent / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        for changed in (
            source.replace("<application", '<uses-permission android:name="android.permission.INTERNET"/><application'),
            source.replace("<application", '<uses-permission-sdk-23 android:name="android.permission.CAMERA"/><application'),
            source.replace("</application>", '<service android:name=".Unexpected" android:exported="false"/></application>'),
            source.replace("</application>", '<receiver android:name=".Unexpected" android:exported="true"/></application>'),
            source.replace('android:allowBackup="false"', 'android:allowBackup="true"'),
            source.replace('android:exported="true"', 'android:exported="false"'),
            source.replace("</manifest>", '<queries><package android:name="other.app"/></queries></manifest>'),
            source.replace("</activity>", '<intent-filter><action android:name="android.intent.action.VIEW"/></intent-filter></activity>'),
            source.replace("</application>", '<provider android:name=".Unexpected" android:authorities="x"/></application>'),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                verify_manifest(changed)

    def test_source_manifest_rejects_flavor_overlay(self):
        source=(pathlib.Path(__file__).resolve().parent / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            src=pathlib.Path(d)
            (src/"main").mkdir()
            (src/"main/AndroidManifest.xml").write_text(source,encoding="utf-8")
            verify_source_manifests(src)
            (src/"lab").mkdir()
            (src/"lab/AndroidManifest.xml").write_text(source,encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_source_manifests(src)
