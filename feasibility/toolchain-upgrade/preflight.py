"""Metadata-only candidate preflight. Never execute or approve candidate binaries."""
import argparse
import hashlib
import json
import re
import time
from urllib.error import HTTPError
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, HTTPRedirectHandler, build_opener
import xml.etree.ElementTree as ET

REPOS={"google":"https://dl.google.com/dl/android/maven2/","central":"https://repo.maven.apache.org/maven2/"}
LIMIT=1024*1024
ROOTS={
    ("com.android.application:com.android.application.gradle.plugin:9.3.1","google"),
    ("com.android.tools.build:gradle:9.3.1","google"),
    ("org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.21","central"),
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def pom_url(coordinate,repo):
    if (coordinate,repo) not in ROOTS:
        raise ValueError("unapproved candidate metadata coordinate")
    g,a,v=coordinate.split(":")
    return REPOS[repo]+g.replace(".","/")+"/"+a+"/"+v+"/"+a+"-"+v+".pom"

def inspect(data,coordinate):
    if len(data)>LIMIT or b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("invalid or oversized POM")
    root=ET.fromstring(data)
    ns="{http://maven.apache.org/POM/4.0.0}"
    if root.tag!=ns+"project":
        raise ValueError("unexpected POM namespace")
    parent=root.find(ns+"parent")
    def field(name):
        return root.findtext(ns+name) or (parent.findtext(ns+name) if parent is not None else None)
    if ":".join(field(k) or "" for k in ("groupId","artifactId","version"))!=coordinate:
        raise ValueError("POM coordinate mismatch")
    deps=[{key:el.findtext(ns+key) for key in ("groupId","artifactId","version","scope","optional")}
          for el in root.findall(ns+"dependencies/"+ns+"dependency")]
    return {"observed_sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data),
            "declared_dependencies":deps,"status":"OBSERVED_NOT_APPROVED"}

# Retry only explicitly transient server errors, without alternate repositories.
RETRYABLE = {429, 502, 503, 504}
MAX_ATTEMPTS = 3
MAX_DELAY = 30

def retry_delay(header, attempt, now=None):
    fallback = 5 * (2 ** (attempt-1))
    if header is None:
        return fallback
    try:
        if header.isascii() and header.isdigit():
            seconds = int(header)
        else:
            date = parsedate_to_datetime(header)
            if date.tzinfo is None:
                return None
            seconds = max(0, (date-(now or datetime.now(timezone.utc))).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None
    # Do not retry sooner than requested, or exceed the bounded CI budget.
    return max(fallback, seconds) if seconds <= MAX_DELAY else None

def fetch_metadata(opener, url, coordinate, sleep=time.sleep):
    attempts = []
    for attempt in range(1, MAX_ATTEMPTS+1):
        try:
            with opener.open(Request(url, headers={"User-Agent":"DRIVELINK-candidate-review"}),timeout=30) as response:
                if response.status!=200 or response.geturl()!=url:
                    raise ValueError("unexpected metadata response")
                result=inspect(response.read(LIMIT+1),coordinate)
            attempts.append({"attempt":attempt,"http_status":200})
            return {**result,"attempts":attempts}
        except HTTPError as exc:
            code=exc.code
            delay=retry_delay(exc.headers.get("Retry-After") if exc.headers else None,attempt)
            exc.close()
            attempts.append({"attempt":attempt,"http_status":code})
            if code not in RETRYABLE or attempt==MAX_ATTEMPTS or delay is None:
                return {"status":"UNAVAILABLE_OR_INVALID","error":"HTTPError","http_status":code,"attempts":attempts}
            attempts[-1]["retry_delay_seconds"]=delay
            sleep(delay)
        except (OSError,ValueError,ET.ParseError) as exc:
            attempts.append({"attempt":attempt,"error":type(exc).__name__})
            return {"status":"UNAVAILABLE_OR_INVALID","error":type(exc).__name__,"attempts":attempts}
    raise AssertionError("unreachable")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("spec",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    spec=json.loads(a.spec.read_text())
    roots=[(r["coordinate"],r["repository"]) for r in spec["roots"]]
    if len(roots)!=len(ROOTS) or set(roots)!=ROOTS or spec["status"]!="UNAPPROVED_METADATA_ONLY":
        raise ValueError("candidate spec mismatch")
    if spec["gradle"]["version"]!="9.5.0" or not re.fullmatch("[a-f0-9]{64}",spec["gradle"]["binary_sha256"]):
        raise ValueError("invalid distribution pin")
    report={"status":"NOT_APPROVED","roots":[],"candidate_binaries_executed":False}
    opener=build_opener(NoRedirect())
    a.output.parent.mkdir(parents=True,exist_ok=True)
    for coord,repo in roots:
        entry={"coordinate":coord,"url":pom_url(coord,repo)}
        entry.update(fetch_metadata(opener,entry["url"],coord))
        report["roots"].append(entry)
        a.output.write_text(json.dumps(report,indent=2)+"\n")
    if any(e["status"]!="OBSERVED_NOT_APPROVED" for e in report["roots"]):
        raise SystemExit("Candidate metadata incomplete; no approval")
    print("Candidate root metadata observed: 3/3; no binaries executed or pins approved")

if __name__=="__main__":
    main()
