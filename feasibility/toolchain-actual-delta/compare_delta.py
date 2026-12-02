"""Independently compare only the actual inventory delta; never approve trust pins."""
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.request import Request, build_opener
from urllib.error import HTTPError
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"android"),str(ROOT/"feasibility/toolchain-coverage")]
from verify_dependency_coverage import read_metadata, verify_missing, PIN
from dependency_review import coordinate, osv_scan, NoRedirect
from compare_coverage import validate, roots_for

GAPS_SHA="66267ff3522853983b2cb30896eaa8b51c0fe07ea81d4802b99d6ef8e586691a"
PREVIOUS_SHA="6d34ad1e9bbe894bf679369bd405bdad93b5bdca3b7b972801629287b4e3c369"
MAX_EVIDENCE=2*1024*1024

def read_archive(path,digest,names):
    if path.stat().st_size>MAX_EVIDENCE or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("prior evidence archive mismatch")
    with zipfile.ZipFile(path) as z:
        result={}
        for name in names:
            if z.getinfo(name).file_size>MAX_EVIDENCE:
                raise ValueError("oversized evidence")
            result[name]=z.read(name)
        return result

def normalize(value):
    match=re.fullmatch(r"([^:]+:[^:]+):\{strictly ([^{}: ]+)\}",value)
    return coordinate(match.group(1)+":"+match.group(2) if match else value)

def validate_requests(spec,gaps):
    if gaps.get("status")!="REVIEW_REQUIRED_NOT_APPROVED" or gaps.get("configuration_count")!=61 or len(gaps["blocked_configurations"])!=16 or gaps["errors"]:
        raise ValueError("actual inventory changed")
    expected={normalize(x) for x in gaps["requested_or_unreviewed"]}
    scopes=spec["scopes"]
    actual=[roots_for(v) for values in scopes.values() for v in values]
    if len(expected)!=15 or len(actual)!=15 or len(scopes)!=15 or any(len(v)!=1 for v in scopes.values()) or set(actual)!=expected:
        raise ValueError("modeled requests differ from actual gap inventory")

def known_pins(baseline,previous):
    if hashlib.sha256(baseline.read_bytes()).hexdigest()!=PIN:
        raise ValueError("baseline changed")
    evidence=read_archive(previous,PREVIOUS_SHA,["verification-metadata.xml","coverage-comparison.json"])
    report=json.loads(evidence["coverage-comparison.json"])
    if report["status"]!="NOT_APPROVED" or report["advisory_status"]!="NO_MATCHES_REPORTED" or report["flagged"] or report["total"]!=328 or report["known_matches"]+report["new_matches"]!=328:
        raise ValueError("previous coverage not clean and complete")
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"verification-metadata.xml"
        path.write_bytes(evidence["verification-metadata.xml"])
        prior=read_metadata(path)
    if len(prior)!=328:
        raise ValueError("prior pin count changed")
    known=read_metadata(baseline)
    for key,sha in prior.items():
        if key in known and known[key]!=sha:
            raise ValueError("previous evidence disagrees with baseline")
        known[key]=sha
    return known

NETTY_VERSION="4.1.141.Final"
NETTY_MODULES={"netty-buffer","netty-codec","netty-codec-http","netty-codec-http2","netty-codec-socks","netty-common","netty-handler","netty-handler-proxy","netty-resolver","netty-transport","netty-transport-native-unix-common"}

def validate_netty(model,observation,pins):
    required={"io.netty:"+m+":"+NETTY_VERSION for m in NETTY_MODULES}
    if not required<=set(model["constraints"]):
        raise ValueError("missing aligned Netty constraints")
    selected=set()
    for scope in observation["scopes"].values():
        for value in scope["components"]:
            if value.startswith("io.netty:"):
                selected.add(value)
    if selected!=required:
        raise ValueError("Netty family changed or incomplete: "+str(sorted(selected^required)))
    for g,a,v,name in pins:
        if g=="io.netty" and (a not in NETTY_MODULES|{"netty-parent","netty-bom"} or v!=NETTY_VERSION):
            raise ValueError("unexpected Netty metadata or artifact: "+":".join((g,a,v,name)))

PARTIAL_SHA="4f016627ab308c571e3afbfb0ef9dd5bcac4bcb9498fd62d9feb8b85ef8e2fd5"
CENTRAL="https://repo.maven.apache.org/maven2/"
CENTRAL_ALTERNATE="https://repo1.maven.org/maven2/"
GOOGLE="https://dl.google.com/dl/android/maven2/"

def official_url(key,root):
    from verify_dependency_coverage import safe_segment
    g,a,v,name=map(safe_segment,key)
    if any(not p for p in g.split(".")):
        raise ValueError("invalid group")
    return root+"/".join((g.replace(".","/"),a,v,name))

def reuse_partial(archive,pins,known):
    evidence=read_archive(archive,PARTIAL_SHA,["verification-metadata.xml","delta-comparison.json"])
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"verification-metadata.xml"
        path.write_bytes(evidence["verification-metadata.xml"])
        old=read_metadata(path)
    report=json.loads(evidence["delta-comparison.json"])
    if old!=pins or report["status"]!="NOT_APPROVED" or report["advisory_status"]!="NOT_COMPLETED" or report["total"]!=366 or report["known_matches"]!=141 or report["new_matches"]!=155:
        raise ValueError("partial evidence does not match exact new observation")
    seen=set()
    for row in report["new_evidence"]:
        key=tuple(row["coordinate"])
        if len(key)!=4 or key in seen or key in known or pins.get(key)!=row["sha256"] or type(row["bytes"]) is not int or not 0<row["bytes"]<=512*1024*1024:
            raise ValueError("invalid partial match")
        if row["source"] not in (official_url(key,CENTRAL),official_url(key,GOOGLE)):
            raise ValueError("partial source not official exact path")
        seen.add(key)
    if len(seen)!=155:
        raise ValueError("partial evidence incomplete")
    return report["new_evidence"]

def verify_direct(key,expected,opener=None):
    # Both Central TLS endpoints are documented by Sonatype.
    # Never follow a redirect; request the exact artifact on the second
    # canonical endpoint only after a redirect response from the first.
    if key[0]!="org.jetbrains.kotlin":
        return verify_missing(key,expected)
    opener=opener or build_opener(NoRedirect())
    urls=[official_url(key,root) for root in (CENTRAL,CENTRAL_ALTERNATE)]
    for index,url in enumerate(urls):
        try:
            with opener.open(Request(url,headers={"User-Agent":"DRIVELINK-dependency-audit"}),timeout=60) as response:
                if response.status!=200 or response.geturl()!=url:
                    raise ValueError("unexpected Kotlin publisher response")
                h=hashlib.sha256()
                size=0
                for chunk in iter(lambda:response.read(1024*1024),b""):
                    size+=len(chunk)
                    if size>512*1024*1024:
                        raise ValueError("artifact too large")
                    h.update(chunk)
            if size==0 or h.hexdigest()!=expected:
                raise ValueError("Kotlin artifact digest mismatch: "+":".join(key))
            return {"coordinate":list(key),"sha256":expected,"source":url,"bytes":size}
        except HTTPError as exc:
            code=exc.code
            # Log hostname only, not arbitrary redirect URLs or query strings.
            target=urlsplit(exc.headers.get("Location","") if exc.headers else "").hostname
            exc.close()
            print("Publisher HTTP status:",code,"redirect host:",target or "(none)",flush=True)
            if index!=0 or code not in (301,302,303,307,308):
                raise
    raise AssertionError("unreachable")

def main():
    spec,obs,xml,gaps,previous,baseline,partial,out=map(Path,sys.argv[1:])
    model=json.loads(spec.read_text())
    inventory=json.loads(read_archive(gaps,GAPS_SHA,["actual-gaps.json"])["actual-gaps.json"])
    validate_requests(model,inventory)
    known=known_pins(baseline,previous)
    pins=read_metadata(xml)
    observation=json.loads(obs.read_text())
    entries=validate(model,observation,pins,known)
    validate_netty(model,observation,pins)
    reused=reuse_partial(partial,pins,known)
    reused_by_key={tuple(r["coordinate"]):r for r in reused}
    report={"status":"NOT_APPROVED","total":len(entries),"known_matches":0,"new_matches":0,"new_evidence":[],
            "scope_counts":{k:len(v["components"]) for k,v in observation["scopes"].items()},
            "advisory_status":"NOT_COMPLETED","reused_partial_matches":len(reused)}
    def save(): out.write_text(json.dumps(report,indent=2)+"\n")
    save()
    for key,sha in entries:
        if known.get(key)==sha:
            report["known_matches"]+=1
        else:
            print("Comparing artifact:",":".join(key),flush=True)
            report["new_evidence"].append(reused_by_key[key] if key in reused_by_key else verify_direct(key,sha))
            report["new_matches"]+=1
        save()
    advisories=osv_scan(sorted({k[:3] for k in pins}))
    report["flagged"]={":".join(k):v for k,v in advisories.items() if v}
    report["advisory_status"]="REVIEW_REQUIRED" if report["flagged"] else "NO_MATCHES_REPORTED"
    save()
    print("Actual delta comparison:",report["known_matches"],"known +",report["new_matches"],"new /",report["total"],"flagged:",len(report["flagged"]),"; NOT APPROVED")
    if report["flagged"]:
        raise SystemExit("Delta has unresolved advisories")
if __name__=="__main__":
    main()
