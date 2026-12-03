"""Compare generated dependency hashes and independently verify missing pinned artifacts.

No metadata updates or dependency execution. Every baseline artifact must be covered.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

NS = "https://schema.gradle.org/dependency-verification"
TAG = lambda name: "{" + NS + "}" + name
ROOTS = (
    "https://dl.google.com/dl/android/maven2/",
    "https://repo.maven.apache.org/maven2/",
    "https://plugins.gradle.org/m2/",
    # Sonatype canonical HTTPS endpoint: https://central.sonatype.org/faq/ssl/
    "https://repo1.maven.org/maven2/",
    # Google Cloud hosted Central mirror, passive checksum audit only.
    # https://docs.cloud.google.com/docs/buildpacks/java
    "https://maven-central.storage-download.googleapis.com/maven2/",
)
HOSTS = {"dl.google.com", "repo.maven.apache.org", "plugins.gradle.org", "plugins-artifacts.gradle.org", "repo1.maven.org",
         "maven-central.storage-download.googleapis.com"}
# Historical 443-pin baseline retained for isolated migration evidence readers.
PIN = "23c95d609c517a69696881fed83e545bf29ed0dd6e6e671e18ce96ea0dd3ad3f"
ACTIVE_PIN = "dafb01b3217cd91c89df3379c40f56a4509745e19bcda4b5fd733a175977fb15"
ACTIVE_COUNT = 542


def safe_segment(value):
    if not re.fullmatch(r"[A-Za-z0-9_.+\-]+", value or "") or value in (".", ".."):
        raise ValueError("invalid coordinate segment")
    return value


def read_metadata(path):
    root = ET.parse(path).getroot()
    if root.tag != TAG("verification-metadata") or [x.tag for x in root] != [TAG("configuration"), TAG("components")]:
        raise ValueError("unexpected verification structure")
    config, components = root
    if [(x.tag, x.text, len(x), x.attrib) for x in config] != [
        (TAG("verify-metadata"), "true", 0, {}), (TAG("verify-signatures"), "false", 0, {})
    ] or config.attrib or components.attrib:
        raise ValueError("unexpected verification policy")
    entries = {}
    seen_components = set()
    for component in components:
        if component.tag != TAG("component") or set(component.attrib) != {"group", "name", "version"} or not len(component):
            raise ValueError("invalid component")
        g, n, v = (safe_segment(component.attrib[k]) for k in ("group", "name", "version"))
        if any(not x for x in g.split(".")) or (g,n,v) in seen_components:
            raise ValueError("invalid or duplicate component")
        seen_components.add((g,n,v))
        for artifact in component:
            if artifact.tag != TAG("artifact") or set(artifact.attrib) != {"name"} or len(artifact) != 1:
                raise ValueError("invalid artifact")
            a = safe_segment(artifact.attrib["name"])
            if not a.startswith(n + "-" + v + ".") and not a.startswith(n + "-" + v + "-"):
                raise ValueError("artifact does not match component")
            checksum = artifact[0]
            digest = checksum.get("value", "")
            if checksum.tag != TAG("sha256") or len(checksum) or set(checksum.attrib) - {"value", "origin"} or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("unexpected checksum")
            key = (g,n,v,a)
            if key in entries:
                raise ValueError("duplicate artifact")
            entries[key] = digest
    if not entries:
        raise ValueError("empty metadata")
    return entries


def missing_entries(baseline, generated):
    for key, digest in generated.items():
        if baseline.get(key) != digest:
            raise ValueError("new or changed artifact: " + ":".join(key))
    return {key: digest for key, digest in baseline.items() if key not in generated}


class BlockedDownloadDestination(ValueError):
    """A redirect was rejected before the untrusted destination was contacted."""


def check_url(url):
    u = urlsplit(url)
    if (u.scheme != "https" or u.netloc not in HOSTS or u.fragment
            or (u.netloc in {"repo1.maven.org", "maven-central.storage-download.googleapis.com"}
                and (not u.path.startswith("/maven2/") or u.query
                     or "%" in u.path or any(part in (".", "..") for part in u.path.split("/"))))):
        raise BlockedDownloadDestination("unexpected download destination: " + repr(u.hostname))
    return url


class RestrictedRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def verify_missing(key, expected):
    g,n,v,a = key
    relative = "/".join([g.replace(".", "/"),n,v,a])
    opener = build_opener(RestrictedRedirect())
    blocked = []
    transient = []
    for root in ROOTS:
        url = check_url(root + relative)
        try:
            with opener.open(Request(url, headers={"User-Agent": "DRIVELINK-dependency-audit"}), timeout=30) as response:
                check_url(response.geturl())
                if response.status != 200:
                    raise ValueError("unexpected HTTP status")
                digest = hashlib.sha256()
                total = 0
                while True:
                    chunk = response.read(1024*1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 512*1024*1024:
                        raise ValueError("artifact exceeds audit size limit")
                    digest.update(chunk)
                if digest.hexdigest() != expected:
                    raise ValueError("download hash mismatch: " + ":".join(key))
                return {"coordinate": list(key), "sha256": expected, "source": response.geturl(), "bytes": total}
        except BlockedDownloadDestination as exc:
            # Do not follow the rejected redirect. Only try the next fixed,
            # already-allowlisted repository with the same exact checksum.
            blocked.append(f"{urlsplit(root).hostname}: {exc}")
            print("Blocked redirect for " + ":".join(key) + " via " + blocked[-1], flush=True)
        except HTTPError as exc:
            if exc.code in (408, 429, 500, 502, 503, 504):
                transient.append(f"{urlsplit(root).hostname}: HTTP {exc.code}")
                print("Temporary repository failure for " + ":".join(key) + " via " + transient[-1], flush=True)
            elif exc.code not in (404, 410):
                raise
            exc.close()
    if blocked or transient:
        raise ValueError("missing pinned artifact after repository failures: " + ":".join(key) + "; " + "; ".join(blocked + transient))
    raise ValueError("missing pinned artifact: " + ":".join(key))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.baseline.read_bytes()).hexdigest() != ACTIVE_PIN:
        raise ValueError("active pin mismatch")
    baseline = read_metadata(args.baseline)
    generated = read_metadata(args.generated)
    if len(baseline) != ACTIVE_COUNT:
        raise ValueError("unexpected baseline size")
    missing = missing_entries(baseline, generated)
    print(f"Generated hashes matched: {len(generated)}/{len(baseline)}; independent downloads required: {len(missing)}", flush=True)
    verified = []
    for key, expected in sorted(missing.items()):
        verified.append(verify_missing(key, expected))
        print("Independent download matched: " + ":".join(key), flush=True)
    args.report.write_text(json.dumps({"baseline_sha256": ACTIVE_PIN, "baseline_artifacts": len(baseline), "generated_matches": len(generated), "independently_downloaded": verified, "total_verified": len(generated)+len(verified)}, indent=2)+"\n", encoding="utf-8")
    print(f"Full pinned artifact coverage PASS: {len(generated)+len(verified)}/{len(baseline)}")


if __name__ == "__main__":
    main()
