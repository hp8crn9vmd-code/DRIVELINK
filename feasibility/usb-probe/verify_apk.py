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
ENTRIES = {"AndroidManifest.xml", "classes.dex", "resources.arsc", "res/xml/accessory_filter.xml"}
META = re.compile(r"META-INF/(MANIFEST\.MF|[^/]+\.(SF|RSA|DSA|EC))$")
MAX_DEX = 4 * 1024 * 1024

def require(ok, message):
    if not ok:
        raise ValueError(message)

def inspect_entries(names):
    require(len(names) == len(set(names)), "Duplicate ZIP entry")
    require(ENTRIES <= set(names), "Missing APK content")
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

ATTACH = "android.hardware.usb.action.USB_ACCESSORY_ATTACHED"


def parse_tree(text):
    roots, stack = [], []
    for raw in text.splitlines():
        line = raw.replace("A: http://schemas.android.com/apk/res/android:", "A: android:", 1)
        element = re.match(r"^(\s*)E:\s+([\w-]+)(?:\s.*)?$", line)
        if element:
            indent, name = len(element[1]), element[2]
            while stack and stack[-1][0] >= indent:
                stack.pop()
            node = {"name": name, "attrs": {}, "children": []}
            (stack[-1][1]["children"] if stack else roots).append(node)
            stack.append((indent, node))
            continue
        attr = re.match(r"^(\s*)A:\s+([\w:-]+)\s*(?:\(0x[0-9a-fA-F]+\))?\s*=\s*(.*)$", line)
        if attr:
            require(stack and len(attr[1]) > stack[-1][0], "Attribute without owning element")
            attrs = stack[-1][1]["attrs"]
            require(attr[2] not in attrs, "Duplicate manifest attribute")
            attrs[attr[2]] = re.sub(r"\s*\(Raw:.*$", "", attr[3]).strip()
        elif line.strip() and not re.match(r"^\s*N:", line):
            raise ValueError("Unexpected XML dump line")
    require(len(roots) == 1, "Expected single XML root")
    return roots[0]


def shape(node, name, children, allowed=None):
    require(node["name"] == name and [x["name"] for x in node["children"]] == children,
            "Unexpected manifest component or capability: " + name)
    if allowed is not None:
        require(set(node["attrs"]) <= set(allowed), "Unexpected component attribute: " + name)
    return node["children"]


def attr_is(node, key, values):
    value = node["attrs"].get(key, "")
    require(value in values, "Unexpected manifest attribute: " + node["name"] + "/" + key)


def inspect_manifest(permissions, xmltree):
    lines = [s.strip() for s in permissions.splitlines() if s.strip()]
    require(lines == ["package: com.drivelink.usbprobe"], "Unexpected package or declared permission")
    root = parse_tree(xmltree)
    sdk, feature, app = shape(root, "manifest", ["uses-sdk", "uses-feature", "application"])
    attr_is(root, "package", {'"com.drivelink.usbprobe"'})
    shape(sdk, "uses-sdk", [], ["android:minSdkVersion", "android:targetSdkVersion"])
    attr_is(sdk, "android:minSdkVersion", {"(type 0x10)0x1d", "29"})
    attr_is(sdk, "android:targetSdkVersion", {"(type 0x10)0x23", "35"})
    shape(feature, "uses-feature", [], ["android:name", "android:required"])
    attr_is(feature, "android:name", {'"android.hardware.usb.accessory"'})
    attr_is(feature, "android:required", {"(type 0x12)0x0", "false"})
    activity, = shape(app, "application", ["activity"],
                      ["android:label", "android:allowBackup", "android:theme"])
    attr_is(app, "android:allowBackup", {"(type 0x12)0x0", "false"})
    launcher, attach, metadata = shape(activity, "activity", ["intent-filter", "intent-filter", "meta-data"],
                                        ["android:name", "android:exported", "android:launchMode"])
    attr_is(activity, "android:name", {'".MainActivity"', '"com.drivelink.usbprobe.MainActivity"'})
    attr_is(activity, "android:exported", {"(type 0x12)0xffffffff", "true"})
    attr_is(activity, "android:launchMode", {"(type 0x10)0x1", "1", '"singleTop"'})
    launch_action, category = shape(launcher, "intent-filter", ["action", "category"], [])
    attach_action, = shape(attach, "intent-filter", ["action"], [])
    for node, name, value in [(launch_action, "action", "android.intent.action.MAIN"),
                              (category, "category", "android.intent.category.LAUNCHER"),
                              (attach_action, "action", ATTACH)]:
        shape(node, name, [], ["android:name"])
        attr_is(node, "android:name", {'"' + value + '"'})
    shape(metadata, "meta-data", [], ["android:name", "android:resource"])
    attr_is(metadata, "android:name", {'"' + ATTACH + '"'})
    value = metadata["attrs"].get("android:resource", "")
    # aapt2 emits @0x... (or typed reference) for a compiled XML resource.
    match = re.fullmatch(r"(?:@|\(type 0x1\)\s*)(0x[0-9a-fA-F]{8})", value)
    require(match is not None, "Invalid attachment resource reference")
    return match[1].lower()


def inspect_accessory_filter(xmltree, resource_dump, reference):
    root = parse_tree(xmltree)
    accessory, = shape(root, "resources", ["usb-accessory"], [])
    shape(accessory, "usb-accessory", [], ["manufacturer", "model"])
    attr_is(accessory, "manufacturer", {'"Baidu"'})
    attr_is(accessory, "model", {'"CarLife"'})
    matches = re.findall(r"(?mi)^\s*resource\s+(0x[0-9a-f]{8})\s+(?:com\.drivelink\.usbprobe:)?xml/accessory_filter(?:\s|$)", resource_dump)
    require([x.lower() for x in matches] == [reference], "Attachment resource identity mismatch")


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
        reference = inspect_manifest(dump("permissions"), xmltree)
        inspect_accessory_filter(dump("xmltree","--file","res/xml/accessory_filter.xml"), dump("resources"), reference)
    except ValueError:
        print("Binary manifest diagnostic:\\n" + xmltree, flush=True)
        raise
    print("APK independence static gate: PASS")
    print("DEX type references:",counts[0],"local class definitions:",counts[1])
    print("Zero declared permissions; only reviewed launcher/CarLife attachment activity; no external bundled classes/native libraries.")
    print("Direct Android USB method references verified. Physical USB and runtime independence NOT PROVEN.")

if __name__ == "__main__":
    main()
