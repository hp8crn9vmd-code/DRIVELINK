"""Restore the exact reviewed expanded candidate evidence and stage real Android sources."""
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"android"))
from verify_dependency_coverage import read_metadata
SMALL_SHA="6d34ad1e9bbe894bf679369bd405bdad93b5bdca3b7b972801629287b4e3c369"
RAW_SHA="1d89858608ee5b9e6ab59e393d129a5bdc3b6656f173bbc6407b6f52119b81a9"
XML_SHA="4761ff18f1984397e33ea2dd98f563e991e6dd85a54c51018b15c4bba102e38e"
MAX_TOTAL=512*1024*1024
MAX_FILE=128*1024*1024

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def bounded_read(z,name,limit=2*1024*1024):
    info=z.getinfo(name)
    if info.file_size>limit:
        raise ValueError("oversized evidence")
    return z.read(info)

def validate_manifest(manifest,pins,xml_sha,expected_bytes=None):
    expected={( "/".join((g.replace(".","/"),a,v,name)) ):digest for (g,a,v,name),digest in pins.items()}
    if manifest.get("status")!="VERIFIED_CANDIDATE_NOT_APPROVED" or manifest.get("verification_xml_sha256")!=xml_sha:
        raise ValueError("wrong manifest status or XML digest")
    rows=manifest["files"]
    if len(rows)!=len(expected) or {r["path"]:r["sha256"] for r in rows}!=expected:
        raise ValueError("manifest identity or hash mismatch")
    if any(type(r["bytes"]) is not int or not 0<r["bytes"]<=MAX_FILE for r in rows):
        raise ValueError("invalid artifact size")
    total=sum(r["bytes"] for r in rows)
    if total!=manifest["bytes"] or total>MAX_TOTAL or (expected_bytes is not None and total!=expected_bytes):
        raise ValueError("wrong manifest size")
    return {r["path"]:r for r in rows}

def extract(z,rows,dest):
    names={"coverage-maven/"+p:r for p,r in rows.items()}
    entries=z.infolist()
    if len(entries)!=len(names)+2 or {i.filename for i in entries}!=set(names)|{"coverage-manifest.json","verification-metadata.xml"}:
        raise ValueError("unexpected archive paths or duplicate entries")
    dest.mkdir(parents=True,exist_ok=False)
    for name,row in sorted(names.items()):
        info=z.getinfo(name)
        if info.is_dir() or info.file_size!=row["bytes"] or ((info.external_attr>>16)&0o170000)==0o120000:
            raise ValueError("invalid archive entry")
        path=dest/row["path"]
        path.parent.mkdir(parents=True,exist_ok=True)
        digest=hashlib.sha256()
        size=0
        with z.open(info) as source,path.open("xb") as target:
            for chunk in iter(lambda:source.read(65536),b""):
                size+=len(chunk)
                if size>row["bytes"]:
                    raise ValueError("oversized entry")
                digest.update(chunk)
                target.write(chunk)
        if size!=row["bytes"] or digest.hexdigest()!=row["sha256"]:
            raise ValueError("artifact digest mismatch")
    verify(dest,rows)

def verify(dest,rows):
    actual=set()
    for p in dest.rglob("*"):
        if p.is_symlink():
            raise ValueError("symlink prohibited")
        if p.is_file():
            actual.add(p.relative_to(dest).as_posix())
        elif not p.is_dir():
            raise ValueError("unexpected entry")
    if actual!=set(rows):
        raise ValueError("repository file set mismatch")
    for name,row in rows.items():
        p=dest/name
        if p.stat().st_size!=row["bytes"] or sha(p)!=row["sha256"]:
            raise ValueError("repository bytes changed")

def prepare(small,raw,maven,trial):
    if small.stat().st_size>2*1024*1024 or sha(small)!=SMALL_SHA or raw.stat().st_size>MAX_TOTAL or sha(raw)!=RAW_SHA:
        raise ValueError("candidate archive digest mismatch")
    with zipfile.ZipFile(small) as z:
        xml=bounded_read(z,"verification-metadata.xml")
        obs=json.loads(bounded_read(z,"coverage-observation.json"))
        comparison=json.loads(bounded_read(z,"coverage-comparison.json"))
    if hashlib.sha256(xml).hexdigest()!=XML_SHA or obs["status"]!="OBSERVED_NOT_APPROVED" or obs["failures"]:
        raise ValueError("candidate observation invalid")
    if comparison["status"]!="NOT_APPROVED" or comparison["advisory_status"]!="NO_MATCHES_REPORTED" or comparison["flagged"] or comparison["total"]!=328 or comparison["known_matches"]+comparison["new_matches"]!=328:
        raise ValueError("candidate review incomplete")
    if trial.exists():
        raise ValueError("trial must be new")
    shutil.copytree(ROOT/"android",trial,ignore=shutil.ignore_patterns(".gradle","build","local.properties"))
    xml_path=trial/"gradle/verification-metadata.xml"
    xml_path.write_bytes(xml)
    pins=read_metadata(xml_path)
    if len(pins)!=328:
        raise ValueError("candidate pin count changed")
    with zipfile.ZipFile(raw) as z:
        if bounded_read(z,"verification-metadata.xml")!=xml:
            raise ValueError("raw archive metadata differs")
        manifest=json.loads(bounded_read(z,"coverage-manifest.json"))
        rows=validate_manifest(manifest,pins,XML_SHA,328438351)
        extract(z,rows,maven)
    here=Path(__file__).resolve().parent
    for name in ("build.gradle.kts","settings.gradle.kts"):
        shutil.copyfile(here/name,trial/name)
    app=(ROOT/"feasibility/toolchain-upgrade/app.build.gradle.kts.candidate").read_text()
    if app.count('id("com.android.application")')!=1 or 'it.enable = false' not in app:
        raise ValueError("unexpected app configuration")
    (trial/"app/build.gradle.kts").write_text(app)
    spec=json.loads((ROOT/"feasibility/toolchain-coverage/coverage.json").read_text())
    if set(obs["scopes"])!=set(spec["scopes"]):
        raise ValueError("scope mismatch")
    (trial/"expected-classpath.txt").write_text("\n".join(sorted(obs["scopes"]["scriptClasspath"]["components"]))+"\n")
    (trial/"allowed-coordinates.txt").write_text("\n".join(sorted({":".join(k[:3]) for k in pins}))+"\n")
    (trial/"security-constraints.txt").write_text("\n".join(spec["constraints"])+"\n")
    if "org.gradle.caching=false" not in (trial/"gradle.properties").read_text():
        raise ValueError("build cache must remain disabled")
    (trial/"candidate-manifest.json").write_text(json.dumps(manifest))
    print("Restored",len(rows),"verified candidate files; staged actual Android sources; NOT APPROVED")

if __name__=="__main__":
    if sys.argv[1]=="prepare":
        prepare(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=="verify":
        maven,trial=map(Path,sys.argv[2:])
        manifest=json.loads((trial/"candidate-manifest.json").read_text())
        xml=trial/"gradle/verification-metadata.xml"
        if sha(xml)!=XML_SHA:
            raise ValueError("XML changed")
        verify(maven,validate_manifest(manifest,read_metadata(xml),XML_SHA,328438351))
        print("Expanded repository unchanged")
    else:
        raise ValueError("unknown command")
