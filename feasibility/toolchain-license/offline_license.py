"""Offline license evidence from the exact verified candidate repository.
No legal clearance, class loading, or extraction of JAR contents to disk.
"""
import collections
import hashlib
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"feasibility/toolchain-cache"),str(ROOT/"android")]
from verified_repository import load_evidence, expected_files, verify, relative
from dependency_review import coordinate
NS="{http://maven.apache.org/POM/4.0.0}"
MAX_POM=1024*1024
MAX_NOTICE=1024*1024
MAX_CHAIN=32

def load_pom(path,key,digest):
    data=path.read_bytes()
    if len(data)>MAX_POM or hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError("POM verification failed")
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("unexpected POM declaration")
    try:
        # Reject non-UTF-8 input rather than allow alternate encodings to hide XML declarations.
        decoded=data.decode("utf-8-sig")
        if "\x00" in decoded:
            raise ValueError("embedded NUL")
        node=ET.fromstring(decoded)
    except (ET.ParseError, UnicodeError, ValueError):
        return {"status":"POM_XML_UNSUPPORTED","licenses":[],"parent":None}
    if node.tag not in (NS+"project","project"):
        return {"status":"POM_NAMESPACE_UNSUPPORTED","licenses":[],"parent":None}
    ns=NS if node.tag==NS+"project" else ""
    parent=node.find(ns+"parent")
    def field(name):
        return node.findtext(ns+name) or (parent.findtext(ns+name) if parent is not None and name!="artifactId" else None)
    actual=tuple(field(x) for x in ("groupId","artifactId","version"))
    if actual!=key:
        return {"status":"POM_IDENTITY_UNRESOLVED","licenses":[],"parent":None}
    licenses=[{"name":(el.findtext(ns+"name") or "").strip(),"url":(el.findtext(ns+"url") or "").strip()}
              for el in node.findall(ns+"licenses/"+ns+"license")]
    p=None
    if parent is not None:
        raw=tuple(parent.findtext(ns+x) or "" for x in ("groupId","artifactId","version"))
        try:
            if any("$" in x for x in raw):
                raise ValueError("unresolved property")
            p=coordinate(":".join(raw))
        except ValueError:
            return {"status":"PARENT_IDENTITY_UNRESOLVED","licenses":licenses,"parent":None}
    return {"status":"PARSED","licenses":licenses,"parent":p}

def trace(key,poms):
    chain=[]
    while len(chain)<MAX_CHAIN:
        if key in chain:
            return {"status":"PARENT_CYCLE","chain":[":".join(x) for x in chain],"declared":[]}
        chain.append(key)
        row=poms.get(key)
        if row is None:
            status="NO_PINNED_POM" if len(chain)==1 else "PARENT_POM_NOT_PINNED"
            break
        if row["status"] in ("POM_IDENTITY_UNRESOLVED","POM_XML_UNSUPPORTED","POM_NAMESPACE_UNSUPPORTED"):
            status=row["status"]
            break
        if row["licenses"]:
            return {"status":"DIRECT_DECLARATION" if len(chain)==1 else "INHERITED_DECLARATION",
                    "chain":[":".join(x) for x in chain],"declared":row["licenses"]}
        if row["status"]!="PARSED":
            status=row["status"]
            break
        if row["parent"] is None:
            status="NO_DECLARATION_IN_CHAIN"
            break
        key=row["parent"]
    else:
        status="PARENT_DEPTH_LIMIT"
    return {"status":status,"chain":[":".join(x) for x in chain],"declared":[]}

def notices(path):
    result=[]
    with zipfile.ZipFile(path) as z:
        matches=[]
        for info in z.infolist():
            leaf=info.filename.rsplit("/",1)[-1].upper()
            if not info.is_dir() and any(leaf==x or leaf.startswith(x+".") or leaf.startswith(x+"-")
                  for x in ("LICENSE","LICENCE","NOTICE","COPYING")):
                matches.append(info)
        if len(matches)>100:
            raise ValueError("too many notice entries")
        if len({i.filename for i in matches})!=len(matches):
            raise ValueError("duplicate notice entries")
        for info in sorted(matches,key=lambda i:i.filename):
            if info.file_size>MAX_NOTICE:
                result.append({"name":info.filename,"status":"OVERSIZE_REVIEW_REQUIRED"})
                continue
            with z.open(info) as src:
                data=src.read(MAX_NOTICE+1)
            if len(data)!=info.file_size or len(data)>MAX_NOTICE:
                raise ValueError("invalid notice size")
            result.append({"name":info.filename,"status":"CONTENT_HASHED","bytes":len(data),
                           "sha256":hashlib.sha256(data).hexdigest()})
    return result

def main():
    prior,root,out=map(Path,sys.argv[1:])
    metadata,evidence,selected=load_evidence(prior)
    expected=expected_files(metadata,evidence)
    verify(root,expected)
    poms={}
    jars=collections.defaultdict(list)
    for key,digest in sorted(metadata.items()):
        path=root/relative(key)
        if key[3].endswith(".pom"):
            if key[:3] in poms:
                raise ValueError("multiple pinned POMs for one coordinate")
            poms[key[:3]]=load_pom(path,key[:3],digest)
        elif key[3].endswith(".jar"):
            jars[key[:3]].append({"artifact":key[3],"notices":notices(path)})
    rows=[]
    for key in sorted({k[:3] for k in metadata}):
        coord=":".join(key)
        rows.append({"coordinate":coord,"selected":coord in selected,"pom_license":trace(key,poms),"jars":jars[key]})
    selected_rows=[r for r in rows if r["selected"]]
    counts=lambda items:dict(collections.Counter(r["pom_license"]["status"] for r in items))
    report={"status":"REVIEW_REQUIRED_NOT_APPROVED","coordinates":len(rows),"selected":len(selected_rows),
            "pom_status_all":counts(rows),"pom_status_selected":counts(selected_rows),
            "jar_count":sum(len(r["jars"]) for r in rows),
            "jars_with_notice_entries":sum(bool(j["notices"]) for r in rows for j in r["jars"]),
            "records":rows}
    verify(root,expected)
    out.write_text(json.dumps(report,indent=2)+"\n")
    print("Offline license evidence:",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True))
if __name__=="__main__":
    main()
