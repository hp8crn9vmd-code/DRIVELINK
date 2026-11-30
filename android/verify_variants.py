"""Inspect debug APKs; marker checks are not exhaustive code isolation proof."""
import pathlib, zipfile, subprocess, os
from quality import inspect_size
root=pathlib.Path(__file__).resolve().parent
sdk=os.environ["ANDROID_SDK_ROOT"]
aapt=pathlib.Path(sdk)/"build-tools/35.0.0/aapt2"
for flavor,own,other in (("lab",b"DL_LAB_FIXTURE_ONLY",b"DL_ROAD_DISABLED"),("road",b"DL_ROAD_DISABLED",b"DL_LAB_FIXTURE_ONLY")):
    apk=root/f"app/build/outputs/apk/{flavor}/debug/app-{flavor}-debug.apk"
    print(flavor, 'raw APK bytes:', apk.stat().st_size, flush=True)
    print(flavor, inspect_size(apk))
    with zipfile.ZipFile(apk) as z:
        dex=b"".join(z.read(x) for x in z.namelist() if x.startswith("classes") and x.endswith(".dex"))
        if own not in dex or other in dex: raise SystemExit("variant marker mismatch")
    permissions=subprocess.check_output([str(aapt),"dump","permissions",str(apk)],text=True)
    if permissions.strip()!=f"package: com.drivelink.foundation.{flavor}": raise SystemExit(permissions)
    print(f"{flavor}: marker and permission gate PASS")
