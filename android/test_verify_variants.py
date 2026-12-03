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


from compiled_apk_guard import verify_compiled_manifest, verify_road_mapping, verify_road_dex_references

COMPILED_FIXTURE = "N: android=http://schemas.android.com/apk/res/android\n  E: manifest (line=2)\n    A: package=\"com.drivelink.foundation.lab\" (Raw: \"com.drivelink.foundation.lab\")\n    A: android:versionCode(0x0101021b)=1\n    E: uses-sdk (line=3)\n      A: android:minSdkVersion(0x0101020c)=29\n      A: android:targetSdkVersion(0x01010270)=35\n    E: application (line=4)\n      A: android:label(0x01010001)=\"DRIVELINK Foundation\"\n      A: android:theme(0x01010000)=@0x01030224\n      A: android:allowBackup(0x01010280)=false\n      A: android:debuggable(0x0101000f)=true\n      E: activity (line=5)\n        A: android:name(0x01010003)=\"com.drivelink.foundation.MainActivity\"\n        A: android:exported(0x01010010)=true\n        E: intent-filter (line=6)\n          E: action (line=7)\n            A: android:name(0x01010003)=\"android.intent.action.MAIN\"\n          E: category (line=8)\n            A: android:name(0x01010003)=\"android.intent.category.LAUNCHER\"\n"

class CompiledGateTests(unittest.TestCase):
    def test_compiled_manifest_expected_debug_variants(self):
        verify_compiled_manifest(COMPILED_FIXTURE, "lab")
        verify_compiled_manifest(COMPILED_FIXTURE.replace(".foundation.lab", ".foundation.road")
            .replace("=false", "=(type 0x12)0x0")
            .replace("=true", "=(type 0x12)0xffffffff")
            .replace("android:", "http://schemas.android.com/apk/res/android:"), "road")

    def test_compiled_manifest_rejects_extra_components_and_filters(self):
        for extra in (
            "      E: receiver (line=9)\n",
            "      E: service (line=9)\n",
            "      E: provider (line=9)\n",
            "      E: activity-alias (line=9)\n",
            "        E: intent-filter (line=9)\n",
            "          E: data (line=9)\n",
            "    E: uses-permission (line=9)\n",
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                verify_compiled_manifest(COMPILED_FIXTURE+extra,"lab")

    def test_compiled_manifest_rejects_authority_and_backup_changes(self):
        for changed in (
            COMPILED_FIXTURE.replace("=false","=true"),
            COMPILED_FIXTURE.replace("android:exported(0x01010010)=true","android:exported(0x01010010)=false"),
            COMPILED_FIXTURE.replace("foundation.MainActivity","foundation.OtherActivity"),
            COMPILED_FIXTURE.replace("action.MAIN","action.VIEW"),
            COMPILED_FIXTURE.replace("category.LAUNCHER","category.DEFAULT"),
            COMPILED_FIXTURE.replace('A: android:debuggable','A: android:backupAgent="X"\n      A: android:debuggable'),
            COMPILED_FIXTURE.replace("android:allowBackup(0x01010280)=false","android:allowBackup(0x01010280)=false\n      A: android:allowBackup(0x01010280)=true"),
            COMPILED_FIXTURE.replace("foundation.lab","foundation.road"),
        ):
            with self.assertRaises(ValueError):
                verify_compiled_manifest(changed,"lab")

    def test_compiled_manifest_rejects_missing_or_malformed_output(self):
        for changed in ("", "unrecognized", COMPILED_FIXTURE.split("E: activity")[0],
                        COMPILED_FIXTURE.replace('A: android:allowBackup(0x01010280)=false','bad line')):
            with self.assertRaises(ValueError):
                verify_compiled_manifest(changed,"lab")

    def test_road_original_class_inventory_rejects_lab_classes(self):
        normal="# compiler: R8\ncom.drivelink.foundation.MainActivity -> a.a:\n    void onCreate() -> a\n"
        verify_road_mapping(normal)
        for namespace in ("car","diagnostics","phone","settings","storage","usb"):
            with self.assertRaises(ValueError):
                verify_road_mapping(normal+f"com.drivelink.foundation.{namespace}.Unexpected -> b.b:\n")
        for malformed in ("", "# compiler: R8\n", "not a mapping\n"):
            with self.assertRaises(ValueError):
                verify_road_mapping(malformed)

    def test_road_dex_references_reject_lab_namespace_without_marker(self):
        verify_road_dex_references(b"Lcom/drivelink/foundation/MainActivity;")
        for namespace in ("car","diagnostics","phone","settings","storage","usb"):
            with self.assertRaises(ValueError):
                verify_road_dex_references(f"Lcom/drivelink/foundation/{namespace}/Unexpected;".encode())
