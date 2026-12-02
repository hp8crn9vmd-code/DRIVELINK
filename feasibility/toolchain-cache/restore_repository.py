"""Restore only the exact previously observed raw dependency repository."""
import hashlib
import sys
import zipfile
from pathlib import Path
from verified_repository import load_evidence, expected_files, verify

ARCHIVE_SHA="98f746a06f27b3d4b432e5a439e87d9ae7d91ecafbabc313e8129d96ffe70ef1"
MAX_ARCHIVE=160*1024*1024

def restore(archive,root,expected,digest=ARCHIVE_SHA):
    if archive.stat().st_size>MAX_ARCHIVE:
        raise ValueError("archive exceeds bound")
    with archive.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
            raise ValueError("archive digest mismatch")
    with zipfile.ZipFile(archive) as z:
        names={p.as_posix():row for p,row in expected.items()}
        infos=z.infolist()
        if len(infos)!=len(names) or {i.filename for i in infos}!=set(names):
            raise ValueError("archive file set mismatch")
        for info in infos:
            row=names[info.filename]
            if info.is_dir() or info.file_size!=row["bytes"] or (info.external_attr>>16)&0o170000==0o120000:
                raise ValueError("invalid archive entry")
        root.mkdir(parents=True,exist_ok=False)
        for info in infos:
            dest=root/info.filename
            dest.parent.mkdir(parents=True,exist_ok=True)
            h=hashlib.sha256()
            total=0
            with z.open(info) as src,dest.open("xb") as out:
                for chunk in iter(lambda:src.read(65536),b""):
                    total+=len(chunk)
                    if total>names[info.filename]["bytes"]:
                        raise ValueError("entry exceeds bound")
                    h.update(chunk)
                    out.write(chunk)
            if total!=names[info.filename]["bytes"] or h.hexdigest()!=names[info.filename]["sha256"]:
                raise ValueError("archive entry digest mismatch")
    verify(root,expected)

if __name__=="__main__":
    prior,archive,root=map(Path,sys.argv[1:])
    metadata,evidence,_=load_evidence(prior)
    expected=expected_files(metadata,evidence)
    restore(archive,root,expected)
    print("Restored and reverified",len(expected),"candidate files; NOT APPROVED")
