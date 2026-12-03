"""Inspect notice candidates in exact pinned JARs for resolved debug classpaths.

Offline, no execution, no extraction, no new dependency pins or redistribution approval.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from dependency_review import SCOPES, validate, pom_licenses
from verify_dependency_coverage import ACTIVE_PIN, ACTIVE_COUNT, read_metadata

MAX_JAR = 32 * 1024 * 1024
MAX_NOTICE = 1024 * 1024
MAX_ENTRIES = 20000
MAX_CANDIDATES = 128
MAX_NOTICE_TOTAL = 8 * 1024 * 1024
NOTICE = re.compile(r"(?:license|licence|notice|copying|copyright|third[-_. ]?party)", re.I)


def pinned_jar(key, pins, cache):
    g, n, v = key
    name = f"{n}-{v}.jar"
    expected = pins.get((*key, name))
    if not expected:
        raise ValueError("resolved JAR is not pinned: " + ":".join(key))
    root = cache.resolve()
    for path in sorted((cache / g / n / v).glob("*/" + name)):
        if (path.is_symlink() or not path.is_file() or
                not path.resolve().is_relative_to(root) or path.stat().st_size > MAX_JAR):
            continue
        with path.open("rb") as stream:
            data = stream.read(MAX_JAR + 1)
        if len(data) <= MAX_JAR and hashlib.sha256(data).hexdigest() == expected:
            return data, expected
    raise ValueError("checksum-matching resolved JAR unavailable: " + ":".join(key))


def inspect_notices(data):
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as jar:
        infos = jar.infolist()
        names = [i.filename for i in infos]
        if not infos or len(infos) > MAX_ENTRIES or len(names) != len(set(names)):
            raise ValueError("invalid JAR entry inventory")
        candidates = []
        total = 0
        for item in sorted(infos, key=lambda i: i.filename):
            name = item.filename
            # Filename heuristic only; no claim that arbitrary embedded text is covered.
            if (item.is_dir() or not NOTICE.search(name.rsplit("/", 1)[-1]) or
                    name.lower().endswith((".class", ".dex", ".kotlin_metadata"))):
                continue
            if (any(part in ("", ".", "..") for part in name.split("/")) or
                    "\\" in name or ":" in name or any(ord(c) < 32 or ord(c) == 127 for c in name)):
                raise ValueError("unsafe notice candidate name")
            total += item.file_size
            if (len(candidates) >= MAX_CANDIDATES or item.file_size > MAX_NOTICE or
                    total > MAX_NOTICE_TOTAL):
                raise ValueError("notice scan budget exceeded")
            with jar.open(item) as stream:
                content = stream.read(MAX_NOTICE + 1)
            if len(content) != item.file_size or len(content) > MAX_NOTICE:
                raise ValueError("notice candidate size mismatch")
            candidates.append({"path": name, "bytes": len(content),
                               "sha256": hashlib.sha256(content).hexdigest()})
        return {"jar_entry_count": len(infos), "notice_candidates": candidates,
                "notice_status": "CANDIDATE_BYTES_HASHED" if candidates else "NO_FILENAME_MATCHES"}


def review(graph, pins, cache):
    membership = validate(graph, {k[:3] for k in pins})
    result = []
    for key, scopes in sorted(membership.items()):
        data, digest = pinned_jar(key, pins, cache)
        runtime = any(s["configuration"] in SCOPES[:2] for s in scopes)
        result.append({"coordinate": ":".join(key), "resolved_scopes": scopes,
                       "usage": "APP_RUNTIME_CANDIDATE" if runtime else "UNIT_TEST_ONLY",
                       "jar_sha256": digest, "jar_bytes": len(data),
                       "pom_license": pom_licenses(key, pins, cache),
                       **inspect_notices(data), "distribution_approved": False})
    return {"scope": "PINNED_RESOLVED_DEBUG_JAR_NOTICE_CANDIDATES_ONLY",
            "resolved_components": len(result), "records": result,
            "notice_completeness_verified": False, "apk_attribution_verified": False,
            "release_approved": False}


def main():
    parser = argparse.ArgumentParser()
    for name in ("graph", "metadata", "cache", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.metadata.read_bytes()).hexdigest() != ACTIVE_PIN:
        raise ValueError("active metadata pin mismatch")
    pins = read_metadata(args.metadata)
    if len(pins) != ACTIVE_COUNT:
        raise ValueError("active pin count mismatch")
    report = review(json.loads(args.graph.read_text()), pins, args.cache)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print("Resolved JAR notice candidates:", report["resolved_components"],
          "components; distribution NOT APPROVED")


if __name__ == "__main__":
    main()
