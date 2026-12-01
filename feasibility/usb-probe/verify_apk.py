"""Inspect the built diagnostic APK, not just its source manifest.

A narrow allowlist for this probe, not a general Android security scanner.
"""
import argparse
import re
import struct
import subprocess
import zipfile
from pathlib import Path

OWN = "Lcom/drivelink/usbprobe/"
ALLOWED = (OWN, "Landroid/app/", "Landroid/content/", "Landroid/hardware/usb/",
           "Landroid/os/", "Landroid/view/", "Landroid/widget/", "Landroid/util/",
           "Landroid/text/", "Ljava/lang/", "Ljava/util/", "Ljava/io/",
           "Ldalvik/annotation/")
# Explicitly disallow indirect execution and dynamic loading entry points.
FORBIDDEN_METHODS = {
    ("Ljava/lang/Class;", "forName"),
    ("Ljava/lang/Class;", "getMethod"),
    ("Ljava/lang/Class;", "getDeclaredMethod"),
    ("Ljava/lang/Class;", "newInstance"),
    ("Ljava/lang/System;", "load"),
    ("Ljava/lang/System;", "loadLibrary"),
    ("Landroid/content/Context;", "startService"),
    ("Landroid/content/Context;", "bindService"),
}
FORBIDDEN = ("Landroid/net/", "Ljava/net/", "Ljavax/net/", "Landroid/bluetooth/",
             "Landroid/webkit/", "Landroid/accessibilityservice/", "Ldalvik/system/",
             "Ljava/lang/reflect/", "Ljava/lang/Runtime;", "Ljava/lang/Process",
             "Ljava/lang/ClassLoader;", "Ljava/io/File", "Ljava/io/RandomAccessFile;",
             "Landroid/app/DownloadManager", "Landroid/content/ContentResolver;",
             "Landroid/content/pm/PackageInstaller", "Landroid/os/ServiceManager;",
             "Landroid/os/Debug;", "Landroid/os/Process;")
USB = "Landroid/hardware/usb/UsbManager;"
REQUIRED = {"getAccessoryList", "hasPermission", "requestPermission", "openAccessory"}
ENTRIES = {"AndroidManifest.xml", "classes.dex", "resources.arsc"}
META = re.compile(r"META-INF/(MANIFEST\.MF|[^/]+\.(SF|RSA|DSA|EC))$")
MAX_DEX = 4 * 1024 * 1024

def require(ok, message):
    if not ok:
        raise ValueError(message)

def inspect_entries(names):
    require(len(names) == len(set(names)), "Duplicate ZIP entry")
    require({"AndroidManifest.xml","classes.dex"} <= set(names), "Missing APK content")
    require(all(n in ENTRIES or META.fullmatch(n) for n in names), "Unexpected APK payload")

def inspect_types(types, definitions, methods):
    for descriptor in types:
        base = descriptor.lstrip("[")
        if base.startswith("L"):
            require(base.startswith(ALLOWED) and not base.startswith(FORBIDDEN),
                    "Unexpected dependency: " + base)
        else:
            require(base in set("VZBSCIJFD"), "Invalid type descriptor")
    require(OWN+"MainActivity;" in definitions and OWN+"ProbePolicy;" in definitions,
            "Missing application classes")
    require(all(t.startswith(OWN) for t in definitions), "Bundled external classes")
    require(not (set(methods) & FORBIDDEN_METHODS), "Forbidden method reference")
    require(REQUIRED <= {name for owner,name in methods if owner == USB},
            "Missing direct USB method reference")

def inspect_dex(data):
    require(112 <= len(data) <= MAX_DEX and data[:4] == b"dex\n" and data[7] == 0,
            "Invalid DEX header or size")
    def u32(offset):
        require(0 <= offset <= len(data)-4, "DEX offset out of range")
        return struct.unpack_from("<I", data, offset)[0]
    require(u32(32) == len(data) and u32(36) == 112 and u32(40) == 0x12345678,
            "Invalid DEX format")
    def table(offset, width):
        count, start = u32(offset), u32(offset+4)
        require(count <= len(data)//width and (count == 0 or 112 <= start <= len(data)-count*width),
                "Invalid DEX table")
        return range(start, start+count*width, width)
    strings = []
    for entry in table(56,4):
        pos = u32(entry)
        require(112 <= pos < len(data), "Invalid string offset")
        for _ in range(5):
            require(pos < len(data), "Truncated string")
            b = data[pos]; pos += 1
            if b < 128:
                break
        else:
            raise ValueError("Invalid string length")
        end = data.find(b"\0",pos)
        require(end >= 0, "Unterminated DEX string")
        strings.append(data[pos:end])
    def string(i):
        require(i < len(strings), "Invalid string index")
        return strings[i].decode("ascii")
    types = [string(u32(entry)) for entry in table(64,4)]
    def dtype(i):
        require(i < len(types), "Invalid type index")
        return types[i]
    definitions = [dtype(u32(entry)) for entry in table(96,32)]
    methods = []
    for entry in table(88,8):
        owner, _, name = struct.unpack_from("<HHI", data, entry)
        methods.append((dtype(owner), string(name)))
    inspect_types(types, definitions, methods)
    return len(types), len(definitions)

def inspect_manifest(permissions, xmltree):
    lines = [s.strip() for s in permissions.splitlines() if s.strip()]
    require(len(lines)==1 and lines[0]=="package: com.drivelink.usbprobe",
            "Unexpected package or declared permission: " + repr(lines))
    tags = re.findall(r"^\s*E:\s+([\w-]+)", xmltree, re.M)
    expected = ["manifest","uses-sdk","uses-feature","application","activity","intent-filter","action","category"]
    require(sorted(tags)==sorted(expected), "Unexpected manifest component or capability: "+repr(tags))
    # Bind attributes to their owning element, not arbitrary strings in the dump.
    nodes = {}
    current = None
    for line in xmltree.splitlines():
        element = re.match(r"^\s*E:\s+([\w-]+)", line)
        if element:
            current = element.group(1)
            nodes[current] = {}
        line = line.replace("A: http://schemas.android.com/apk/res/android:", "A: android:", 1)
        attr = re.match(r"^\s*A:\s+([\w:-]+)\s*(?:\(0x[0-9a-fA-F]+\))?\s*=\s*(.*)$", line)
        if attr and current:
            key, value = attr.groups()
            require(key not in nodes[current], "Duplicate manifest attribute")
            nodes[current][key] = value.strip()
    def attr_is(tag, key, values):
        value = nodes.get(tag, {}).get(key, "")
        # aapt2 may append a Raw string representation.
        value = re.sub(r"\s*\(Raw:.*$", "", value).strip()
        require(value in values, "Unexpected manifest attribute: " + tag + "/" + key + " actual=" + repr(value))
    attr_is("manifest", "package", {'"com.drivelink.usbprobe"'})
    attr_is("activity", "android:name", {'".MainActivity"', '"com.drivelink.usbprobe.MainActivity"'})
    attr_is("activity", "android:exported", {"(type 0x12)0xffffffff", "true"})
    attr_is("application", "android:allowBackup", {"(type 0x12)0x0", "false"})
    attr_is("uses-sdk", "android:minSdkVersion", {"(type 0x10)0x1d", "29"})
    attr_is("uses-sdk", "android:targetSdkVersion", {"(type 0x10)0x23", "35"})
    attr_is("uses-feature", "android:name", {'"android.hardware.usb.accessory"'})
    attr_is("uses-feature", "android:required", {"(type 0x12)0x0", "false"})
    attr_is("action", "android:name", {'"android.intent.action.MAIN"'})
    attr_is("category", "android:name", {'"android.intent.category.LAUNCHER"'})
    for tag, keys in {
        "application": {"android:label", "android:allowBackup", "android:theme"},
        "activity": {"android:name", "android:exported"},
        "intent-filter": set(),
    }.items():
        require(set(nodes[tag]) <= keys, "Unexpected component attribute: " + tag)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("apk",type=Path)
    p.add_argument("--aapt2",required=True)
    a = p.parse_args()
    with zipfile.ZipFile(a.apk) as z:
        inspect_entries(z.namelist())
        require(z.getinfo("classes.dex").file_size <= MAX_DEX,"DEX too large")
        counts = inspect_dex(z.read("classes.dex"))
    def dump(*args):
        return subprocess.check_output([a.aapt2,"dump",*args,str(a.apk)],text=True,timeout=30)
    xmltree = dump("xmltree","--file","AndroidManifest.xml")
    try:
        inspect_manifest(dump("permissions"), xmltree)
    except ValueError:
        print("Binary manifest diagnostic:\\n" + xmltree, flush=True)
        raise
    print("APK independence static gate: PASS")
    print("DEX type references:",counts[0],"local class definitions:",counts[1])
    print("Zero declared permissions; only launcher activity; no external bundled classes/native libraries.")
    print("Direct Android USB method references verified. Physical USB and runtime independence NOT PROVEN.")

if __name__ == "__main__":
    main()
