"""Materialize a candidate-only Maven file repository from exact observed bytes."""
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"android"),str(ROOT/"feasibility/toolchain-upgrade"),str(ROOT/"feasibility/toolchain-license")]
from review_poms import load_evidence
from dependency_review import NoRedirect
from verify_dependency_coverage import safe_segment
from preflight import retry_delay

MAX_FILE=64*1024*1024
MAX_TOTAL=256*1024*1024
SOURCES=("https://dl.google.com/dl/android/maven2/","https://repo.maven.apache.org/maven2/")

def relative(key):
    g,a,v,name=map(safe_segment,key)
    parts=g.split(".")
    if any(not part or part in (".","..") for part in parts):
        raise ValueError("invalid group")
    return Path(*parts,a,v,name)

def expected_files(metadata,evidence):
    expected={}
    total=0
    for row in evidence:
        key=tuple(row["coordinate"])
        path=relative(key)
        size=row["bytes"]
        if (path in expected or metadata.get(key)!=row["sha256"]
                or type(size) is not int or not 0<size<=MAX_FILE
                or row["source"] not in [prefix+path.as_posix() for prefix in SOURCES]):
            raise ValueError("unexpected artifact identity or source")
        expected[path]=row
        total+=size
    if len(expected)!=len(metadata) or total>MAX_TOTAL:
        raise ValueError("incomplete or oversized cache manifest")
    return expected

def check_file(path,row):
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=row["bytes"]:
        raise ValueError("missing or invalid cached artifact")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(65536),b""):
            h.update(chunk)
    if h.hexdigest()!=row["sha256"]:
        raise ValueError("cached artifact hash mismatch")

def verify(root,expected):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("invalid repository root")
    actual=set()
    for p in root.rglob("*"):
        if p.is_symlink():
            raise ValueError("cache symlink prohibited")
        if p.is_file():
            actual.add(p.relative_to(root))
        elif not p.is_dir():
            raise ValueError("unexpected filesystem entry")
    if actual!=set(expected):
        raise ValueError("cache file set mismatch")
    for path,row in expected.items():
        check_file(root/path,row)

def download(dest,row,opener,sleep=time.sleep):
    for attempt in range(1,4):
        try:
            h=hashlib.sha256()
            size=0
            with opener.open(Request(row["source"],headers={"User-Agent":"DRIVELINK-verified-cache"}),timeout=45) as response:
                if response.status!=200 or response.geturl()!=row["source"]:
                    raise ValueError("unexpected response")
                with dest.open("xb") as f:
                    while True:
                        chunk=response.read(65536)
                        if not chunk:
                            break
                        size+=len(chunk)
                        if size>row["bytes"]:
                            raise ValueError("artifact too large")
                        h.update(chunk)
                        f.write(chunk)
            if size!=row["bytes"] or h.hexdigest()!=row["sha256"]:
                raise ValueError("download hash mismatch")
            return
        except HTTPError as exc:
            delay=retry_delay(exc.headers.get("Retry-After") if exc.headers else None,attempt)
            code=exc.code
            exc.close()
            if code not in (429,502,503,504) or attempt==3 or delay is None:
                raise
            sleep(delay)
        except BaseException:
            dest.unlink(missing_ok=True)
            raise

def main():
    mode,archive,root=sys.argv[1:]
    archive,root=Path(archive),Path(root)
    metadata,evidence,_=load_evidence(archive)
    expected=expected_files(metadata,evidence)
    if mode=="prepare":
        root.mkdir(parents=True,exist_ok=False)
        opener=build_opener(NoRedirect())
        for path,row in sorted(expected.items()):
            dest=root/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            download(dest,row,opener)
    elif mode!="verify":
        raise ValueError("unknown mode")
    verify(root,expected)
    print("Verified candidate repository:",len(expected),"files;",sum(r["bytes"] for r in expected.values()),"bytes; NOT APPROVED")

if __name__=="__main__":
    main()
