"""Recheck committed pins without regenerating metadata or executing unverified dependencies."""
import hashlib
import json
import sys
from pathlib import Path
from verify_dependency_coverage import ACTIVE_PIN, ACTIVE_COUNT, read_metadata, verify_missing

def compare_cache(pins,cache,fetch=verify_missing):
    result=[]
    for key,digest in sorted(pins.items()):
        g,a,v,name=key
        matches=list((cache/g/a/v).glob("*/"+name))
        if any(not p.is_file() or p.is_symlink() or p.stat().st_size>512*1024*1024 for p in matches):
            raise ValueError("unsafe cache artifact: "+":".join(key))
        if matches:
            for p in matches:
                with p.open("rb") as stream:
                    if hashlib.file_digest(stream,"sha256").hexdigest()!=digest:
                        raise ValueError("cached artifact mismatch: "+":".join(key))
            result.append({"coordinate":list(key),"sha256":digest,"source":"STRICT_BUILD_CACHE","bytes":matches[0].stat().st_size})
        else:
            result.append(fetch(key,digest))
    return result

def main():
    xml,cache,out=map(Path,sys.argv[1:])
    if hashlib.sha256(xml.read_bytes()).hexdigest()!=ACTIVE_PIN:
        raise ValueError("active metadata digest changed")
    pins=read_metadata(xml)
    if len(pins)!=ACTIVE_COUNT:
        raise ValueError("active pin count changed")
    allowed=xml.parent.parent/"allowed-coordinates.txt"
    if set(allowed.read_text().splitlines())!={":".join(k[:3]) for k in pins}:
        raise ValueError("allowed coordinates differ from pinned components")
    rows=compare_cache(pins,cache)
    if len(rows)!=ACTIVE_COUNT or {tuple(r["coordinate"]):r["sha256"] for r in rows}!=pins:
        raise ValueError("coverage incomplete")
    out.write_text(json.dumps({"status":"ACTIVE_PIN_COVERAGE_VERIFIED","total_verified":len(rows),
                              "metadata_sha256":ACTIVE_PIN,"records":rows},indent=2)+"\n")
    print("Full active pin coverage:",len(rows),"/",ACTIVE_COUNT)
if __name__=="__main__":
    main()
