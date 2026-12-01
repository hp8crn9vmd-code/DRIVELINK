import unittest
from verify_apk import inspect_entries, inspect_types, inspect_manifest, inspect_dex, OWN, USB, REQUIRED

class ApkIndependenceTests(unittest.TestCase):
    def setUp(self):
        self.types = [OWN+"MainActivity;",OWN+"ProbePolicy;",USB,"Ljava/lang/String;","[I"]
        self.defs = self.types[:2]
        self.methods = [(USB,n) for n in REQUIRED]
        self.permissions = "package: com.drivelink.usbprobe\n"
        self.xml = "\n".join("E: "+t for t in ["manifest","uses-sdk","uses-feature","application","activity","intent-filter","action","category"]) + "\nandroid.hardware.usb.accessory android.intent.action.MAIN android.intent.category.LAUNCHER"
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
