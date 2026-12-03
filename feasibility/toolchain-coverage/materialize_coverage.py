"""Publish only verified Maven artifact bytes, never a whole Gradle user home."""
import hashlib
import json
import shutil
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"android")]
from verify_dependency_coverage import read_metadata
MAX_FILE=128*1024*1024
MAX_TOTAL=512*1024*1024

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def materialize(pins,cache,dest,report):
    if (report.get("status")!="NOT_APPROVED" or report.get("advisory_status")!="NO_MATCHES_REPORTED"
        or report.get("flagged") or report["total"]!=len(pins)
        or report["known_matches"]+report["new_matches"]!=len(pins)):
        raise ValueError("comparison or advisory scan not complete")
    if dest.exists():
        raise ValueError("destination already exists")
    plan=[]
    total=0
    for key,sha in sorted(pins.items()):
        g,a,v,name=key
        candidates=[p for p in sorted((cache/g/a/v).glob("*/"+name))
                    if p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_FILE and digest(p)==sha]
        if not candidates:
            raise ValueError("verified bytes absent from observation cache: "+":".join(key))
        source=candidates[0]
        size=source.stat().st_size
        total+=size
        if total>MAX_TOTAL:
            raise ValueError("repository exceeds bound")
        rel=Path(*g.split("."),a,v,name)
        plan.append((source,rel,sha,size))
    dest.mkdir(parents=True)
    manifest=[]
    for source,rel,sha,size in plan:
        path=dest/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,path)
        if path.stat().st_size!=size or digest(path)!=sha:
            raise ValueError("copy mismatch")
        manifest.append({"path":rel.as_posix(),"sha256":sha,"bytes":size})
    if {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}!={r["path"] for r in manifest}:
        raise ValueError("unexpected files")
    return {"status":"VERIFIED_CANDIDATE_NOT_APPROVED","files":manifest,"bytes":total}

def main():
    xml,comparison,cache,dest,out=map(Path,sys.argv[1:])
    report=json.loads(comparison.read_text())
    manifest=materialize(read_metadata(xml),cache,dest,report)
    manifest["verification_xml_sha256"]=digest(xml)
    out.write_text(json.dumps(manifest,indent=2)+"\n")
    print("Candidate repository prepared:",len(manifest["files"]),"files;",manifest["bytes"],"bytes; NOT APPROVED")
if __name__=="__main__":
    main()
