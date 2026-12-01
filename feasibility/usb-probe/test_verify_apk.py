import unittest
from verify_apk import inspect_entries, inspect_types, inspect_manifest, inspect_dex, OWN, USB, REQUIRED

class ApkIndependenceTests(unittest.TestCase):
    def setUp(self):
        self.types = [OWN+"MainActivity;",OWN+"ProbePolicy;",USB,"Ljava/lang/String;","[I"]
        self.defs = self.types[:2]
        self.methods = [(USB,n) for n in REQUIRED]
        self.permissions = "package: com.drivelink.usbprobe\n"
        self.xml = """E: manifest
  A: package="com.drivelink.usbprobe"
  E: uses-sdk
    A: android:minSdkVersion(0x0101020c)=(type 0x10)0x1d
    A: android:targetSdkVersion(0x01010270)=(type 0x10)0x23
  E: uses-feature
    A: android:name="android.hardware.usb.accessory"
    A: android:required=(type 0x12)0x0
  E: application
    A: android:allowBackup=(type 0x12)0x0
    E: activity
      A: android:name=".MainActivity"
      A: android:exported=(type 0x12)0xffffffff
      E: intent-filter
        E: action
          A: android:name="android.intent.action.MAIN"
        E: category
          A: android:name="android.intent.category.LAUNCHER"
"""
    def test_valid_entries(self):
        inspect_entries(["AndroidManifest.xml","classes.dex","resources.arsc"])
    def test_embedded_binary_rejected(self):
        with self.assertRaises(ValueError): inspect_entries(["AndroidManifest.xml","classes.dex","lib/x.so"])
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError): inspect_entries(["AndroidManifest.xml","classes.dex","classes.dex"])
    def test_valid_dependencies(self):
        inspect_types(self.types,self.defs,self.methods)
    def test_external_reference_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Lcom/google/android/projection/X;"],self.defs,self.methods)
    def test_network_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["[Ljava/net/Socket;"],self.defs,self.methods)
    def test_shell_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Ljava/lang/Runtime;"],self.defs,self.methods)
    def test_external_definition_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types,self.defs+["Landroid/fake/X;"],self.methods)
    def test_missing_usb_reference_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types,self.defs,[])
    def test_manifest_valid(self):
        inspect_manifest(self.permissions,self.xml)
    def test_permission_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions+"uses-permission: name='android.permission.INTERNET'\n",self.xml)
    def test_component_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions,self.xml+"\nE: service")
    def test_invalid_dex_rejected(self):
        with self.assertRaises(ValueError): inspect_dex(b"not dex")
    def test_unneeded_android_namespace_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Landroid/media/MediaPlayer;"],self.defs,self.methods)
    def test_dynamic_loading_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Ljava/lang/Class;"],self.defs,self.methods+[("Ljava/lang/Class;","forName")])
    def test_native_loading_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Ljava/lang/System;"],self.defs,self.methods+[("Ljava/lang/System;","loadLibrary")])
    def test_file_access_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Ljava/io/File;"],self.defs,self.methods)
    def test_download_manager_rejected(self):
        with self.assertRaises(ValueError): inspect_types(self.types+["Landroid/app/DownloadManager;"],self.defs,self.methods)
    def test_backup_enabled_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions,self.xml.replace("allowBackup=(type 0x12)0x0","allowBackup=(type 0x12)0xffffffff"))
    def test_wrong_activity_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions,self.xml.replace(".MainActivity",".OtherActivity"))
    def test_debuggable_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions,self.xml.replace("E: application","E: application\n    A: android:debuggable=true"))
    def test_wrong_sdk_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions,self.xml.replace("0x23","0x22"))
    def test_missing_exported_rejected(self):
        with self.assertRaises(ValueError): inspect_manifest(self.permissions,self.xml.replace("android:exported","android:other"))
    def test_aapt2_attribute_spacing(self):
        xml = self.xml.replace('android:name=".MainActivity"', 'android:name (0x01010003) = ".MainActivity" (Raw: ".MainActivity")')
        inspect_manifest(self.permissions, xml)
    def test_spaced_wrong_activity_rejected(self):
        xml = self.xml.replace('android:name=".MainActivity"', 'android:name (0x01010003) = ".Wrong" (Raw: ".Wrong")')
        with self.assertRaises(ValueError): inspect_manifest(self.permissions, xml)
    def test_observed_aapt2_namespace_uri(self):
        xml = self.xml.replace("A: android:", "A: http://schemas.android.com/apk/res/android:")
        xml = xml.replace("(type 0x10)0x1d","29").replace("(type 0x10)0x23","35").replace("(type 0x12)0xffffffff","true").replace("(type 0x12)0x0","false")
        inspect_manifest(self.permissions, xml)
        with self.assertRaises(ValueError):
            inspect_manifest(self.permissions, xml.replace(".MainActivity", ".Wrong"))
        with self.assertRaises(ValueError):
            inspect_manifest(self.permissions, xml.replace("http://schemas.android.com/apk/res/android:", "http://example.invalid:"))
