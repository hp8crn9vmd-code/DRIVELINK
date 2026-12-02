"""Combine two exact reviewed repositories; no new trust pins or active build changes."""
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from stage import prepare, verify, validate_manifest, bounded_read, sha, read_metadata, MAX_FILE
from verify_dependency_coverage import TAG, NS

DELTA_SMALL="7b91184a9fd17012b48b7dbc509fc6d21e9e4278c6d198b66d194630a318efed"
DELTA_RAW="b00a20b6a3d5c70c90c3bac4525e154e5d0fb8c5b95d8e5c73aa01948c9c80a0"
DELTA_XML="84ae75a2b8ce8e8ac98e6817bb6039804dbd2adb6021490b1acb3c140a9427ad"
ROOT=Path(__file__).resolve().parents[2]
MAX_UNION=768*1024*1024

def combine(left,right):
    for key in left.keys() & right.keys():
        if left[key]!=right[key]:
            raise ValueError("conflicting artifact digest: "+str(key))
    return left|right

def write_xml(pins,path):
    ET.register_namespace("",NS)
    root=ET.Element(TAG("verification-metadata"))
    cfg=ET.SubElement(root,TAG("configuration"))
    ET.SubElement(cfg,TAG("verify-metadata")).text="true"
    ET.SubElement(cfg,TAG("verify-signatures")).text="false"
    comps=ET.SubElement(root,TAG("components"))
    previous=None
    for (g,a,v,name),digest in sorted(pins.items()):
        if (g,a,v)!=previous:
            comp=ET.SubElement(comps,TAG("component"),group=g,name=a,version=v)
            previous=(g,a,v)
        artifact=ET.SubElement(comp,TAG("artifact"),name=name)
        ET.SubElement(artifact,TAG("sha256"),value=digest)
    ET.indent(root)
    ET.ElementTree(root).write(path,encoding="utf-8",xml_declaration=True)
    if read_metadata(path)!=pins:
        raise ValueError("merged XML does not match pin union")

def extract_delta(z,rows,dest):
    names={"delta-maven/"+p:r for p,r in rows.items()}
    entries=z.infolist()
    if len(entries)!=len(names)+2 or {i.filename for i in entries}!=set(names)|{"delta-manifest.json","verification-metadata.xml"}:
        raise ValueError("unexpected delta archive paths")
    dest.mkdir()
    for name,row in sorted(names.items()):
        info=z.getinfo(name)
        if info.is_dir() or info.file_size!=row["bytes"] or ((info.external_attr>>16)&0o170000)==0o120000:
            raise ValueError("invalid delta archive entry")
        path=dest/row["path"]
        path.parent.mkdir(parents=True,exist_ok=True)
        h=hashlib.sha256()
        total=0
        with z.open(info) as source,path.open("xb") as target:
            for chunk in iter(lambda:source.read(65536),b""):
                total+=len(chunk)
                if total>row["bytes"]:
                    raise ValueError("delta file too large")
                h.update(chunk)
                target.write(chunk)
        if total!=row["bytes"] or h.hexdigest()!=row["sha256"]:
            raise ValueError("delta bytes mismatch")
    verify(dest,rows)

def merge_prepare(small,raw,delta_small,delta_raw,maven,trial):
    if delta_small.stat().st_size>2*1024*1024 or sha(delta_small)!=DELTA_SMALL or delta_raw.stat().st_size>MAX_UNION or sha(delta_raw)!=DELTA_RAW:
        raise ValueError("delta archive digest mismatch")
    prepare(small,raw,maven,trial)
    xml=trial/"gradle/verification-metadata.xml"
    left=read_metadata(xml)
    left_manifest=json.loads((trial/"candidate-manifest.json").read_text())
    left_rows=validate_manifest(left_manifest,left,sha(xml),328438351)
    with zipfile.ZipFile(delta_small) as z:
        delta_xml=bounded_read(z,"verification-metadata.xml")
        report=json.loads(bounded_read(z,"delta-comparison.json"))
        obs=json.loads(bounded_read(z,"coverage-observation.json"))
    if hashlib.sha256(delta_xml).hexdigest()!=DELTA_XML or obs["status"]!="OBSERVED_NOT_APPROVED" or obs["failures"] or len(obs["scopes"])!=15:
        raise ValueError("delta observation invalid")
    if report["status"]!="NOT_APPROVED" or report["advisory_status"]!="NO_MATCHES_REPORTED" or report["flagged"] or report["total"]!=366 or report["known_matches"]+report["new_matches"]!=366:
        raise ValueError("delta review incomplete")
    with tempfile.TemporaryDirectory(dir=trial.parent) as tmp:
        tmp=Path(tmp)
        p=tmp/"metadata.xml"
        p.write_bytes(delta_xml)
        right=read_metadata(p)
        pins=combine(left,right)
        if len(left)!=328 or len(right)!=366 or len(left.keys()&right.keys())!=152 or len(pins)!=542:
            raise ValueError("unexpected merged coverage")
        with zipfile.ZipFile(delta_raw) as z:
            if bounded_read(z,"verification-metadata.xml")!=delta_xml:
                raise ValueError("delta XML differs")
            manifest=json.loads(bounded_read(z,"delta-manifest.json"))
            right_rows=validate_manifest(manifest,right,DELTA_XML,158164318)
            extract_delta(z,right_rows,tmp/"delta")
        rows=combine(left_rows,right_rows)
        if sum(r["bytes"] for r in rows.values())>MAX_UNION:
            raise ValueError("union exceeds size bound")
        for name,row in sorted(right_rows.items()):
            if name not in left_rows:
                dest=maven/name
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(tmp/"delta"/name,dest)
        verify(maven,rows)
        write_xml(pins,xml)
    (trial/"allowed-coordinates.txt").write_text("\n".join(sorted({":".join(k[:3]) for k in pins}))+"\n")
    spec=json.loads((ROOT/"feasibility/toolchain-actual-delta/coverage.json").read_text())
    old=set((trial/"security-constraints.txt").read_text().splitlines())
    constraints=set(spec["constraints"])
    if not old<=constraints or len(constraints)!=20:
        raise ValueError("security constraint set changed")
    if any(g=="io.netty" and v!="4.1.141.Final" for g,a,v,n in pins):
        raise ValueError("old Netty pin in merged repository")
    (trial/"security-constraints.txt").write_text("\n".join(sorted(constraints))+"\n")
    manifest={"status":"VERIFIED_CANDIDATE_NOT_APPROVED","verification_xml_sha256":sha(xml),
              "bytes":sum(r["bytes"] for r in rows.values()),"files":[rows[k] for k in sorted(rows)]}
    path=trial/"merged-manifest.json"
    path.write_text(json.dumps(manifest,indent=2)+"\n")
    # Store manifest outside the trial build in the trusted runner workspace.
    (trial.parent/"merged-manifest.sha256").write_text(sha(path))
    print("Merged 542 verified files; 152 identical overlaps; no conflicting pins; NOT APPROVED")

def merge_verify(maven,trial):
    manifest_path=trial/"merged-manifest.json"
    if sha(manifest_path)!=(trial.parent/"merged-manifest.sha256").read_text():
        raise ValueError("merged manifest changed")
    manifest=json.loads(manifest_path.read_text())
    xml=trial/"gradle/verification-metadata.xml"
    pins=read_metadata(xml)
    if len(pins)!=542:
        raise ValueError("merged pin count changed")
    rows=validate_manifest(manifest,pins,sha(xml))
    verify(maven,rows)
    print("Merged repository and verification XML unchanged: 542 files")

if __name__=="__main__":
    if sys.argv[1]=="prepare":
        merge_prepare(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=="verify":
        merge_verify(*map(Path,sys.argv[2:]))
    else:
        raise ValueError("unknown command")
