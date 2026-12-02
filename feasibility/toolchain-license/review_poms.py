"""Review pinned candidate POM declarations without re-resolving or executing plugins."""
import collections
import hashlib
import json
import sys
import time
import tempfile
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"android"),str(ROOT/"feasibility/toolchain-upgrade")]
from verify_dependency_coverage import read_metadata, check_url
from dependency_review import NoRedirect, pom_licenses
from verify_candidate_artifacts import validate
from candidate_license_evidence import verify_comparison
from preflight import retry_delay

ARCHIVE_SHA="1f5b84f8e8e0ea586343f439ccb82aebbf4a7651b29b05081021450b46d694d2"
LIMIT=1024*1024

def load_evidence(archive):
    if archive.stat().st_size>2*LIMIT or hashlib.sha256(archive.read_bytes()).hexdigest()!=ARCHIVE_SHA:
        raise ValueError("prior artifact archive digest mismatch")
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        def read(name):
            info=z.getinfo(name)
            if info.file_size>2*LIMIT:
                raise ValueError("oversized prior evidence")
            return z.read(info)
        xml=Path(tmp)/"metadata.xml"
        xml.write_bytes(read("candidate-verification.xml"))
        metadata=read_metadata(xml)
        graph=json.loads(read("candidate-graph.json"))
        records=json.loads(read("candidate-artifacts.json"))
        comparison=json.loads(read("candidate-artifact-comparison.json"))
        validate(graph,records,metadata)
        verify_comparison(metadata,comparison)
        return metadata, comparison["evidence"], set(graph["components"])

def fetch_pom(row, opener, sleep=time.sleep):
    url=check_url(row["source"])
    for attempt in range(1,4):
        try:
            with opener.open(Request(url,headers={"User-Agent":"DRIVELINK-license-review"}),timeout=30) as response:
                if response.status!=200 or response.geturl()!=url:
                    raise ValueError("unexpected POM response")
                data=response.read(LIMIT+1)
            if len(data)>LIMIT or hashlib.sha256(data).hexdigest()!=row["sha256"]:
                raise ValueError("POM digest or size mismatch")
            return data
        except HTTPError as exc:
            code=exc.code
            delay=retry_delay(exc.headers.get("Retry-After") if exc.headers else None,attempt)
            exc.close()
            if code not in (429,502,503,504) or attempt==3 or delay is None:
                raise
            sleep(delay)
    raise AssertionError("unreachable")

def main():
    archive,out=map(Path,sys.argv[1:])
    metadata,evidence,selected=load_evidence(archive)
    report={"status":"INCOMPLETE_NOT_APPROVED","prior_archive_sha256":ARCHIVE_SHA,
            "selected_components":len(selected),"expected_poms":sum(k[3].endswith(".pom") for k in metadata),
            "records":[],"errors":[]}
    def save():
        out.write_text(json.dumps(report,indent=2)+"\n")
    save()
    opener=build_opener(NoRedirect())
    with tempfile.TemporaryDirectory() as tmp:
        cache=Path(tmp)
        for row in evidence:
            key=tuple(row["coordinate"])
            if not key[3].endswith(".pom"):
                continue
            try:
                data=fetch_pom(row,opener)
            except HTTPError as exc:
                report["errors"].append({"coordinate":list(key),"http_status":exc.code})
                save()
                # Do not bombard the same source after repeated rate limiting.
                if exc.code==429:
                    break
                continue
            g,n,v,name=key
            dest=cache/g/n/v/"verified"/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
            report["records"].append({"coordinate":":".join(key[:3]),"selected":":".join(key[:3]) in selected,
                "license_evidence":pom_licenses(key[:3],metadata,cache)})
            save()
        report["pom_status_counts"]=dict(collections.Counter(r["license_evidence"]["status"] for r in report["records"]))
        report["components_without_pinned_pom"]=sorted(":".join(k) for k in {x[:3] for x in metadata} if not any(x[:3]==k and x[3].endswith(".pom") for x in metadata))
    if len(report["records"])==report["expected_poms"] and not report["errors"]:
        report["status"]="DECLARATIONS_COLLECTED_REVIEW_REQUIRED"
    save()
    print("Verified POM license declarations:",len(report["records"]),"/",report["expected_poms"],report["status"])
    if report["status"]!="DECLARATIONS_COLLECTED_REVIEW_REQUIRED":
        raise SystemExit("Incomplete license evidence; no approval")

if __name__=="__main__":
    main()
