"""Debug APK byte inventory only: no release, license grant or attribution inference."""
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path

MAX_APK = 32 * 1024 * 1024
MAX_ENTRY = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_ENTRIES = 4096
NOTICE = re.compile(r"(?:license|licence|notice|copying|copyright|third.party)", re.I)


def digest_stream(stream, limit):
    h = hashlib.sha256()
    size = 0
    while chunk := stream.read(65536):
        size += len(chunk)
        if size > limit:
            raise ValueError("byte budget exceeded")
        h.update(chunk)
    return size, h.hexdigest()


def inspect(apk, flavor):
    if flavor not in ("lab", "road"):
        raise ValueError("unknown debug flavor")
    apk = Path(apk)
    if apk.stat().st_size > MAX_APK:
        raise ValueError("APK budget exceeded")
    with apk.open("rb") as stream:
        size, sha = digest_stream(stream, MAX_APK)
    with zipfile.ZipFile(apk) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        if not infos or len(infos) > MAX_ENTRIES or len(names) != len(set(names)):
            raise ValueError("invalid APK entry inventory")
        if not {"AndroidManifest.xml", "classes.dex"} <= set(names):
            raise ValueError("missing required APK entry")
        if sum(i.file_size for i in infos) > MAX_TOTAL:
            raise ValueError("uncompressed APK budget exceeded")
        entries = []
        for info in sorted(infos, key=lambda i: i.filename):
            name = info.filename
            parts = name.rstrip("/").split("/")
            if (not name or any(p in ("", ".", "..") for p in parts) or
                    "\\" in name or ":" in name or any(ord(c) < 32 or ord(c) == 127 for c in name) or
                    stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1):
                raise ValueError("unsafe APK entry")
            if info.file_size > MAX_ENTRY:
                raise ValueError("entry budget exceeded")
            if info.is_dir():
                if info.file_size:
                    raise ValueError("nonempty directory entry")
                continue
            with archive.open(info) as stream:
                count, digest = digest_stream(stream, MAX_ENTRY)
            if count != info.file_size:
                raise ValueError("entry size mismatch")
            entries.append({"path": name, "bytes": count, "sha256": digest,
                            "possible_license_notice": bool(NOTICE.search(name))})
    return {"scope": "DEBUG_APK_ENTRY_INVENTORY_ONLY", "flavor": flavor,
            "apk_bytes": size, "apk_sha256": sha, "entry_count": len(entries),
            "entries": entries, "notice_candidate_paths": [x["path"] for x in entries
                if x["possible_license_notice"]],
            "dependency_attribution_verified": False, "release_approved": False}


def main():
    root = Path(__file__).resolve().parent
    out = root / "app/build/reports/apk-security"
    out.mkdir(parents=True, exist_ok=True)
    for flavor in ("lab", "road"):
        apk = root / f"app/build/outputs/apk/{flavor}/debug/app-{flavor}-debug.apk"
        result = inspect(apk, flavor)
        (out / f"{flavor}-entry-inventory.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"{flavor}: {result['entry_count']} file entries, SHA256={result['apk_sha256']}; debug evidence only")


if __name__ == "__main__":
    main()
