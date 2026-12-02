"""Independently compare only the actual inventory delta; never approve trust pins."""
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"android"),str(ROOT/"feasibility/toolchain-coverage")]
from verify_dependency_coverage import read_metadata, verify_missing, PIN
from dependency_review import coordinate, osv_scan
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

def main():
    spec,obs,xml,gaps,previous,baseline,out=map(Path,sys.argv[1:])
    model=json.loads(spec.read_text())
    inventory=json.loads(read_archive(gaps,GAPS_SHA,["actual-gaps.json"])["actual-gaps.json"])
    validate_requests(model,inventory)
    known=known_pins(baseline,previous)
    pins=read_metadata(xml)
    observation=json.loads(obs.read_text())
    entries=validate(model,observation,pins,known)
    validate_netty(model,observation,pins)
    report={"status":"NOT_APPROVED","total":len(entries),"known_matches":0,"new_matches":0,"new_evidence":[],
            "scope_counts":{k:len(v["components"]) for k,v in observation["scopes"].items()},
            "advisory_status":"NOT_COMPLETED"}
    def save(): out.write_text(json.dumps(report,indent=2)+"\n")
    save()
    for key,sha in entries:
        if known.get(key)==sha:
            report["known_matches"]+=1
        else:
            report["new_evidence"].append(verify_missing(key,sha))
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
