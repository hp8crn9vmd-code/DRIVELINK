"""Collect missing publisher POM license declarations; no build inputs or legal approval."""
import hashlib
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"feasibility/toolchain-license"),str(ROOT/"android")]
from offline_license import load_pom, trace, coordinate
from dependency_review import NoRedirect

EVIDENCE_SHA="adf8b2b5e4cd6236dfc93b0f59f4ab9703cdfc08e3f9b83333000f72695d45c3"
CENTRAL="https://repo.maven.apache.org/maven2/"
GOOGLE="https://dl.google.com/dl/android/maven2/"
MAX=1024*1024
MAX_REQUESTS=100

def read_review(path):
    if path.stat().st_size>MAX or hashlib.sha256(path.read_bytes()).hexdigest()!=EVIDENCE_SHA:
        raise ValueError("review archive digest mismatch")
    with zipfile.ZipFile(path) as z:
        name="merged-license-evidence.json"
        if z.namelist()!=[name] or z.getinfo(name).file_size>MAX:
            raise ValueError("unexpected review archive")
        report=json.loads(z.read(name))
    rows=report["records"]
    if report["status"]!="REVIEW_REQUIRED_NOT_APPROVED" or report["pins"]!=542 or len(rows)!=310 or len({coordinate(r["coordinate"]) for r in rows})!=310:
        raise ValueError("review scope mismatch")
    if sum(r["selected"] for r in rows)!=234:
        raise ValueError("selected scope mismatch")
    missing=[r for r in rows if r["pom_license"]["status"]=="NO_PINNED_POM"]
    if len(missing)!=45 or sum(r["selected"] for r in missing)!=43:
        raise ValueError("unresolved scope mismatch")
    return report,missing

def publisher_url(key):
    g,a,v=coordinate(":".join(key))
    host=GOOGLE if g=="com.android" or g.startswith("com.android.") else CENTRAL
    return host+"/".join((g.replace(".","/"),a,v,a+"-"+v+".pom"))

def fetch(key,opener,sleep=time.sleep):
    url=publisher_url(key)
    for attempt in range(3):
        try:
            with opener.open(Request(url,headers={"User-Agent":"DRIVELINK-license-review"}),timeout=30) as response:
                if response.status!=200 or response.geturl()!=url:
                    raise ValueError("unexpected publisher response")
                data=response.read(MAX+1)
            if not 0<len(data)<=MAX:
                raise ValueError("POM size invalid")
            digest=hashlib.sha256(data).hexdigest()
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/"metadata.pom"
                p.write_bytes(data)
                parsed=load_pom(p,key,digest)
            return {"coordinate":":".join(key),"source":url,"observed_sha256":digest,"bytes":len(data),
                    "status":"PUBLISHER_POM_OBSERVED_NOT_PINNED","pom":parsed}
        except HTTPError as exc:
            code=exc.code
            retry=exc.headers.get("Retry-After") if exc.headers else None
            exc.close()
            if code not in (429,502,503,504) or attempt==2:
                return {"coordinate":":".join(key),"source":url,"status":"PUBLISHER_POM_UNAVAILABLE","http_status":code}
            if retry is not None and (not retry.isdecimal() or int(retry)>30):
                return {"coordinate":":".join(key),"source":url,"status":"PUBLISHER_POM_UNAVAILABLE","http_status":code}
            sleep(max(2**attempt,int(retry or 0)))
    raise AssertionError("unreachable")

def collect(missing,opener,fetcher=fetch):
    cache={}
    parsed={}
    result=[]
    def ensure(key,depth=0,seen=frozenset()):
        if key in seen or depth>=32:
            return
        if key not in cache:
            if len(cache)>=MAX_REQUESTS:
                raise ValueError("publisher request count exceeds bound")
            item=fetcher(key,opener)
            cache[key]=item
            if item.get("status")=="PUBLISHER_POM_OBSERVED_NOT_PINNED":
                parsed[key]=item["pom"]
        row=parsed.get(key)
        if row and not row["licenses"] and row["status"]=="PARSED" and row["parent"] is not None:
            ensure(tuple(row["parent"]),depth+1,seen|{key})
    for row in missing:
        key=coordinate(row["coordinate"])
        ensure(key)
        result.append({"coordinate":row["coordinate"],"selected":row["selected"],"pom_license":trace(key,parsed)})
    return result,[cache[k] for k in sorted(cache)]

def main():
    archive,out=map(Path,sys.argv[1:])
    previous,missing=read_review(archive)
    result,records=collect(missing,build_opener(NoRedirect()))
    declared=[r for r in result if r["pom_license"]["declared"]]
    unresolved=[r for r in result if not r["pom_license"]["declared"]]
    report={"status":"SUPPLEMENTAL_EVIDENCE_NOT_APPROVED","expected":45,"selected_expected":43,
            "publisher_poms_observed":sum(r["status"]=="PUBLISHER_POM_OBSERVED_NOT_PINNED" for r in records),
            "resolved_declarations":len(declared),"selected_resolved":sum(r["selected"] for r in declared),
            "selected_unresolved":[r["coordinate"] for r in unresolved if r["selected"]],
            "records":result,"publisher_evidence":records}
    out.write_text(json.dumps(report,indent=2)+"\n")
    print("Merged supplemental license evidence:",json.dumps({k:v for k,v in report.items() if k not in ("records","publisher_evidence")},sort_keys=True))
    if unresolved:
        raise SystemExit("Incomplete publisher license declarations; review required")
if __name__=="__main__":
    main()
