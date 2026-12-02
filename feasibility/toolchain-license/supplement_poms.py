"""Collect supplemental publisher POM declarations for the exact unresolved set.
Supplemental POMs are evidence only, not verification pins or executable build inputs.
"""
import hashlib
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from offline_license import load_pom, coordinate
from verified_repository import load_evidence, expected_files, relative, SOURCES
from dependency_review import NoRedirect
from preflight import retry_delay

LICENSE_SHA="93a145362bb8d56ed99bec4646c4d160566618f2ddbe87bc3eaf976bb59ee4c9"
MAX=1024*1024

def read_review(archive):
    if archive.stat().st_size>MAX or hashlib.sha256(archive.read_bytes()).hexdigest()!=LICENSE_SHA:
        raise ValueError("license evidence archive mismatch")
    with zipfile.ZipFile(archive) as z:
        if z.namelist()!=["offline-license-evidence.json"] or z.getinfo("offline-license-evidence.json").file_size>MAX:
            raise ValueError("unexpected review archive")
        return json.loads(z.read("offline-license-evidence.json"))

def requests_for(report,metadata,evidence,selected):
    expected_files(metadata,evidence)
    rows=report["records"]
    keys={k[:3] for k in metadata}
    if report.get("status")!="REVIEW_REQUIRED_NOT_APPROVED" or len(rows)!=164 or {coordinate(r["coordinate"]) for r in rows}!=keys:
        raise ValueError("review coverage mismatch")
    if {r["coordinate"] for r in rows if r["selected"]}!=selected:
        raise ValueError("selected review scope mismatch")
    missing=[r for r in rows if r["pom_license"]["status"]=="NO_PINNED_POM"]
    if len(missing)!=23 or len([r for r in rows if r["pom_license"]["status"]=="NO_DECLARATION_IN_CHAIN"])!=2:
        raise ValueError("unexpected unresolved counts")
    requests=[]
    for r in missing:
        key=coordinate(r["coordinate"])
        if any(k[:3]==key and k[3].endswith(".pom") for k in metadata):
            raise ValueError("POM unexpectedly already pinned")
        hosts={prefix for e in evidence if tuple(e["coordinate"][:3])==key
               for prefix in SOURCES if e["source"]==prefix+relative(tuple(e["coordinate"])).as_posix()}
        if len(hosts)!=1:
            raise ValueError("ambiguous publisher source")
        g,a,v=key
        requests.append((r,next(iter(hosts))+relative((g,a,v,f"{a}-{v}.pom")).as_posix()))
    return requests

def fetch(url,opener,sleep=time.sleep):
    for attempt in range(1,4):
        try:
            with opener.open(Request(url,headers={"User-Agent":"DRIVELINK-supplemental-license-review"}),timeout=30) as response:
                if response.status!=200 or response.geturl()!=url:
                    raise ValueError("unexpected publisher response")
                data=response.read(MAX+1)
            if len(data)>MAX:
                raise ValueError("oversized publisher POM")
            return data
        except HTTPError as exc:
            code=exc.code
            delay=retry_delay(exc.headers.get("Retry-After") if exc.headers else None,attempt)
            exc.close()
            if code not in (429,502,503,504) or attempt==3 or delay is None:
                raise
            sleep(delay)
    raise AssertionError("unreachable")

def collect(row,url,opener):
    key=coordinate(row["coordinate"])
    try:
        data=fetch(url,opener)
        digest=hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"metadata.pom"
            p.write_bytes(data)
            parsed=load_pom(p,key,digest)
        # Hash is an observation of publisher bytes, NOT an approved pin.
        return {"coordinate":row["coordinate"],"selected":row["selected"],"source":url,
                "observed_sha256":digest,"bytes":len(data),"status":"PUBLISHER_POM_OBSERVED_NOT_PINNED",
                "pom":parsed}
    except HTTPError as exc:
        return {"coordinate":row["coordinate"],"selected":row["selected"],"source":url,
                "status":"PUBLISHER_POM_UNAVAILABLE","http_status":exc.code}

def main():
    prior,review,out=map(Path,sys.argv[1:])
    metadata,evidence,selected=load_evidence(prior)
    previous=read_review(review)
    requests=requests_for(previous,metadata,evidence,selected)
    report={"status":"SUPPLEMENTAL_EVIDENCE_NOT_APPROVED","expected":len(requests),"records":[],
            "metadata_only_without_declaration":[r["coordinate"] for r in previous["records"]
                if r["pom_license"]["status"]=="NO_DECLARATION_IN_CHAIN" and not r["selected"] and not r["jars"]]}
    def save():
        out.write_text(json.dumps(report,indent=2)+"\n")
    save()
    opener=build_opener(NoRedirect())
    for row,url in requests:
        result=collect(row,url,opener)
        report["records"].append(result)
        save()
        if result.get("http_status")==429:
            break
    report["observed"]=sum(r["status"]=="PUBLISHER_POM_OBSERVED_NOT_PINNED" for r in report["records"])
    report["direct_declarations"]=sum(bool(r.get("pom",{}).get("licenses")) for r in report["records"])
    report["remaining"]=report["expected"]-report["direct_declarations"]
    save()
    print("Supplemental POMs observed:",report["observed"],"/",report["expected"],
          "direct declarations:",report["direct_declarations"],"; NOT APPROVED")
    if report["observed"]!=report["expected"]:
        raise SystemExit("Incomplete supplemental review; no approval")
if __name__=="__main__":
    main()
