"""Fail-closed review of compiled debug manifest and ROAD R8 class inventory.

This is defense in depth, not complete bytecode isolation or release approval.
"""
import re
from collections import Counter

URI = "http://schemas.android.com/apk/res/android:"
ELEMENT = re.compile(r"^( +)?E: ([\w-]+)(?: \(line=\d+\))?$")
ATTRIBUTE = re.compile(r"^( +)?A: ([^\s=(]+)(?:\(0x[0-9a-fA-F]+\))?=(.+)$")
EXPECTED = Counter({
    ("manifest",): 1,
    ("manifest", "uses-sdk"): 1,
    ("manifest", "application"): 1,
    ("manifest", "application", "activity"): 1,
    ("manifest", "application", "activity", "intent-filter"): 1,
    ("manifest", "application", "activity", "intent-filter", "action"): 1,
    ("manifest", "application", "activity", "intent-filter", "category"): 1,
})
APP = ("manifest", "application")
ACTIVITY = APP + ("activity",)
FILTER = ACTIVITY + ("intent-filter",)
LAB_NAMESPACES = ("car", "diagnostics", "phone", "settings", "storage", "usb")
PREFIX = "com.drivelink.foundation."


def verify_compiled_manifest(output, flavor):
    if flavor not in ("lab", "road"):
        raise ValueError("unknown variant")
    stack = []
    nodes = Counter()
    attrs = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        if line.strip().startswith("N: "):
            continue
        element = ELEMENT.fullmatch(line)
        if element:
            depth = len(element.group(1) or "")
            while stack and stack[-1][0] >= depth:
                stack.pop()
            stack.append((depth, element.group(2)))
            path = tuple(name for _, name in stack)
            nodes[path] += 1
            if path not in EXPECTED or nodes[path] > EXPECTED[path]:
                raise ValueError("unexpected compiled manifest element: " + "/".join(path))
            attrs[path] = {}
            continue
        attribute = ATTRIBUTE.fullmatch(line)
        if not attribute or not stack or len(attribute.group(1) or "") <= stack[-1][0]:
            raise ValueError("unrecognized compiled manifest output")
        path = tuple(name for _, name in stack)
        key = attribute.group(2)
        if key.startswith(URI):
            key = "android:" + key[len(URI):]
        if key in attrs[path]:
            raise ValueError("duplicate manifest attribute")
        attrs[path][key] = attribute.group(3).strip()
    if nodes != EXPECTED:
        raise ValueError("compiled manifest structure mismatch")

    def keys(path, required, optional=()):
        actual = set(attrs[path])
        if not set(required) <= actual <= set(required) | set(optional):
            raise ValueError("unexpected manifest attributes: " + "/".join(path))

    def string(path, name, value):
        actual = attrs[path].get(name, "")
        if actual not in (f'"{value}"', f'"{value}" (Raw: "{value}")', value):
            raise ValueError("unexpected manifest value: " + name)

    def boolean(path, name, expected):
        actual = attrs[path].get(name, "")
        values = ("true", "(type 0x12)0xffffffff", "(type 0x12)0x1") if expected else (
            "false", "(type 0x12)0x0")
        if actual not in values:
            raise ValueError("unexpected manifest boolean: " + name)

    keys(("manifest",), ("package",), (
        "android:versionCode", "android:versionName", "android:compileSdkVersion",
        "android:compileSdkVersionCodename", "platformBuildVersionCode", "platformBuildVersionName"))
    string(("manifest",), "package", PREFIX + flavor)
    keys(("manifest", "uses-sdk"), ("android:minSdkVersion", "android:targetSdkVersion"))
    keys(APP, ("android:allowBackup", "android:label", "android:theme"),
         ("android:debuggable", "android:extractNativeLibs", "android:testOnly"))
    boolean(APP, "android:allowBackup", False)
    # Debug-only APKs: flags are not release signing or security approval.
    keys(ACTIVITY, ("android:name", "android:exported"))
    string(ACTIVITY, "android:name", PREFIX + "MainActivity")
    boolean(ACTIVITY, "android:exported", True)
    keys(FILTER, ())
    keys(FILTER + ("action",), ("android:name",))
    string(FILTER + ("action",), "android:name", "android.intent.action.MAIN")
    keys(FILTER + ("category",), ("android:name",))
    string(FILTER + ("category",), "android:name", "android.intent.category.LAUNCHER")


def verify_road_mapping(mapping):
    """Look at original R8 class names, not obfuscated output names."""
    count = 0
    for line in mapping.splitlines():
        if not line or line[0].isspace() or line.startswith("#"):
            continue
        match = re.fullmatch(r"(\S+) -> (\S+):", line)
        if not match:
            raise ValueError("unrecognized R8 class mapping")
        count += 1
        original = match.group(1)
        if original.startswith(tuple(PREFIX + name + "." for name in LAB_NAMESPACES)):
            raise ValueError("LAB class in ROAD mapping: " + original)
    if not count:
        raise ValueError("empty R8 class inventory")


def verify_road_dex_references(dex):
    # Complement the R8 mapping with retained original type descriptors.
    for name in LAB_NAMESPACES:
        if ("Lcom/drivelink/foundation/" + name + "/").encode("ascii") in dex:
            raise ValueError("LAB type descriptor in ROAD DEX")
