"""Candidate license evidence from verified cached POMs and JAR notice filenames."""
import collections
import hashlib
import json
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"android"))
from verify_dependency_coverage import read_metadata
from dependency_review import pom_licenses, coordinate
from verify_candidate_artifacts import validate

def verify_comparison(metadata, report):
    if report.get("status")!="NOT_APPROVED" or report.get("comparison")!="MATCHED_INDEPENDENT_DOWNLOADS":
        raise ValueError("comparison incomplete")
    evidence=report["evidence"]
    observed={tuple(row["coordinate"]):row["sha256"] for row in evidence}
    if (len(evidence)!=len(metadata) or observed!=metadata or
            report["total"]!=len(metadata) or report["matched"]!=len(metadata)):
        raise ValueError("comparison coverage mismatch")

def jar_notices(cache,key,digest):
    g,n,v,name=key
    for p in sorted((cache/g/n/v).glob("*/"+name)):
        sha=hashlib.sha256()
        with p.open("rb") as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b""):
                sha.update(chunk)
        if sha.hexdigest()!=digest:
            continue
        try:
            with zipfile.ZipFile(p) as jar:
                names=[]
                for entry in jar.infolist():
                    # Names only; no extraction, class loading, or decompression.
                    if entry.is_dir():
                        continue
                    leaf=entry.filename.rsplit("/",1)[-1].upper()
                    if any(leaf==x or leaf.startswith(x+".") or leaf.startswith(x+"-") for x in ("LICENSE","LICENCE","NOTICE","COPYING")):
                        names.append(entry.filename)
                return {"status":"NOTICE_NAMES_FOUND" if names else "NO_NOTICE_NAMES_FOUND",
                        "names":sorted(set(names))[:100],"truncated":len(set(names))>100}
        except zipfile.BadZipFile:
            return {"status":"INVALID_JAR","names":[]}
    return {"status":"VERIFIED_JAR_NOT_IN_CACHE","names":[]}

def main():
    graph,records,xml,comparison,cache,out=map(Path,sys.argv[1:])
    metadata=read_metadata(xml)
    graph=json.loads(graph.read_text())
    validate(graph,json.loads(records.read_text()),metadata)
    verify_comparison(metadata,json.loads(comparison.read_text()))
    selected={coordinate(x) for x in graph["components"]}
    rows=[]
    for key in sorted({k[:3] for k in metadata}):
        jars=[{"artifact":k[3],**jar_notices(cache,k,digest)}
              for k,digest in sorted(metadata.items()) if k[:3]==key and k[3].endswith(".jar")]
        rows.append({"coordinate":":".join(key),"selected":key in selected,
                     "pom":pom_licenses(key,metadata,cache),"jars":jars})
    counts=collections.Counter(r["pom"]["status"] for r in rows)
    report={"status":"REVIEW_REQUIRED_NOT_APPROVED","components":len(rows),
            "selected_components":len(selected),"pom_status_counts":dict(counts),
            "records":rows}
    out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("Candidate license evidence:",len(rows),"coordinates;",json.dumps(counts,sort_keys=True),
          "; review required, no license clearance")
if __name__=="__main__":
    main()
