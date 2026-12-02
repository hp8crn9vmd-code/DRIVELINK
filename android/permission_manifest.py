"""Exact source manifest contract for the current permission-free foundation.

The separate APK aapt2 permission gate remains mandatory. This source check is
not a proof of all merged components or runtime behavior.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"

def verify_manifest(text):
    if "<!" in text:
        raise ValueError("manifest declarations/comments require review")
    root = ET.fromstring(text)
    def check(node, tag, attrs, children):
        expected = {ANDROID + key: value for key, value in attrs.items()}
        if (node.tag != tag or node.attrib != expected or
                [child.tag for child in node] != children or
                (node.text or "").strip() or (node.tail or "").strip()):
            raise ValueError("unexpected manifest contract: " + tag)
    check(root, "manifest", {}, ["application"])
    app = root[0]
    check(app, "application", {"label": "DRIVELINK Foundation",
          "allowBackup": "false", "theme": "@android:style/Theme.Material.NoActionBar"}, ["activity"])
    activity = app[0]
    check(activity, "activity", {"name": ".MainActivity", "exported": "true"}, ["intent-filter"])
    filt = activity[0]
    check(filt, "intent-filter", {}, ["action", "category"])
    check(filt[0], "action", {"name": "android.intent.action.MAIN"}, [])
    check(filt[1], "category", {"name": "android.intent.category.LAUNCHER"}, [])

def verify_source_manifests(src):
    src = Path(src)
    manifests = sorted(p.relative_to(src).as_posix() for p in src.rglob("AndroidManifest.xml"))
    if manifests != ["main/AndroidManifest.xml"]:
        raise ValueError("unexpected app source manifests")
    verify_manifest((src / manifests[0]).read_text(encoding="utf-8"))
