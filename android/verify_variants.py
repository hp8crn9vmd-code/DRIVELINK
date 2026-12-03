"""Inspect debug APKs; marker checks are not exhaustive code isolation proof."""
import os
import pathlib
import re
import subprocess
import zipfile
from quality import inspect_size
from permission_manifest import verify_source_manifests
from compiled_apk_guard import verify_compiled_manifest, verify_road_mapping, verify_road_dex_references

def verify_archive(apk, own, other):
    with zipfile.ZipFile(apk) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):
            raise ValueError("duplicate ZIP entries")
        if any(n.startswith("lib/") and not n.endswith("/") for n in names):
            raise ValueError("unexpected native library")
        dex_names=[n for n in names if re.fullmatch(r"classes(?:[2-9]|[1-9][0-9]+)?\.dex",n)]
        if "classes.dex" not in dex_names:
            raise ValueError("missing primary DEX")
        if any(n.endswith(".dex") and n not in dex_names for n in names):
            raise ValueError("unexpected DEX entry")
        present=False
        for name in dex_names:
            dex=z.read(name)
            if own == b"DL_ROAD_DISABLED":
                verify_road_dex_references(dex)
            if other in dex:
                raise ValueError("foreign variant marker")
            present=present or own in dex
        if not present:
            raise ValueError("own variant marker missing")

def verify_permissions(output, flavor):
    if output.strip()!=f"package: com.drivelink.foundation.{flavor}":
        raise ValueError("unexpected package or permissions")

def main():
    root=pathlib.Path(__file__).resolve().parent
    verify_source_manifests(root / "app/src")
    sdk=os.environ["ANDROID_SDK_ROOT"]
    aapt=pathlib.Path(sdk)/"build-tools/36.0.0/aapt2"
    for flavor,own,other in (("lab",b"DL_LAB_FIXTURE_ONLY",b"DL_ROAD_DISABLED"),("road",b"DL_ROAD_DISABLED",b"DL_LAB_FIXTURE_ONLY")):
        apk=root/f"app/build/outputs/apk/{flavor}/debug/app-{flavor}-debug.apk"
        print(flavor, 'raw APK bytes:', apk.stat().st_size, flush=True)
        size,digest=inspect_size(apk)
        print(f'{flavor}: {size} bytes SHA256={digest}')
        verify_archive(apk,own,other)
        verify_permissions(subprocess.check_output([str(aapt),"dump","permissions",str(apk)],text=True),flavor)
        tree=subprocess.check_output([str(aapt),"dump","xmltree",str(apk),"--file","AndroidManifest.xml"],text=True)
        evidence=root/"app/build/reports/apk-security"
        evidence.mkdir(parents=True,exist_ok=True)
        (evidence/f"{flavor}-manifest.txt").write_text(tree,encoding="utf-8")
        verify_compiled_manifest(tree,flavor)
        if flavor=="road":
            mapping=root/"app/build/outputs/mapping/roadDebug/mapping.txt"
            verify_road_mapping(mapping.read_text(encoding="utf-8"))
        print(f"{flavor}: marker, permission and compiled manifest gate PASS")
        if flavor=="road":
            print("road: original R8 class inventory and DEX reference gate PASS")

if __name__=="__main__":
    main()
