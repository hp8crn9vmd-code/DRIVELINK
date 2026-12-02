"""Build-only resolved Maven inventory, verified POM license evidence and OSV advisory IDs."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET
from verify_dependency_coverage import ACTIVE_PIN, ACTIVE_COUNT, read_metadata, safe_segment
from build_dependency_paths import paths as build_paths

SCOPES = ("labDebugRuntimeClasspath", "roadDebugRuntimeClasspath",
          "labDebugUnitTestRuntimeClasspath", "roadDebugUnitTestRuntimeClasspath")
OSV = "https://api.osv.dev/v1/querybatch"

def coordinate(value):
    parts = value.split(":")
    if len(parts) != 3:
        raise ValueError("invalid Maven coordinate")
    return tuple(safe_segment(x) for x in parts)

def validate(graph, pins):
    if set(graph) != set(SCOPES):
        raise ValueError("missing or unknown scope")
    membership = {}
    for scope, data in graph.items():
        if set(data) != {"components", "direct"}:
            raise ValueError("unexpected graph shape")
        items, direct = data["components"], data["direct"]
        if len(items) != len(set(items)) or len(direct) != len(set(direct)) or not set(direct) <= set(items):
            raise ValueError("duplicate or invalid direct dependency")
        for value in items:
            key = coordinate(value)
            if key not in pins:
                raise ValueError("resolved component is not pinned: " + value)
            membership.setdefault(key, []).append({"configuration": scope, "direct": value in direct})
    if not membership:
        raise ValueError("empty resolved inventory")
    return membership

def pom_licenses(key, baseline, cache):
    g, n, v = key
    name = f"{n}-{v}.pom"
    expected = baseline.get((*key, name))
    if not expected:
        return {"status": "NO_PINNED_POM", "declared": []}
    for p in sorted((cache / g / n / v).glob("*/" + name)):
        if p.stat().st_size > 1024 * 1024:
            continue
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            continue
        if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
            raise ValueError("unexpected POM declaration")
        root = ET.fromstring(data)
        ns = root.tag.partition("}")[0] + "}" if root.tag.startswith("{") else ""
        licenses = [{"name": el.findtext(ns+"name") or "", "url": el.findtext(ns+"url") or ""}
                    for el in root.findall(f"{ns}licenses/{ns}license")]
        return {"status": "DECLARED_REVIEW_REQUIRED" if licenses else "NOT_DECLARED_OR_INHERITED",
                "declared": licenses, "pom_sha256": expected}
    return {"status": "VERIFIED_POM_NOT_IN_CACHE", "declared": []}

def response_ids(response, count):
    rows = response.get("results")
    if not isinstance(rows, list) or len(rows) != count:
        raise ValueError("incomplete OSV response")
    result = []
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"vulns", "next_page_token"}:
            raise ValueError("unknown OSV result")
        if row.get("next_page_token"):
            raise ValueError("paginated OSV response requires further review")
        values = row.get("vulns", [])
        if not isinstance(values, list):
            raise ValueError("invalid advisory list")
        ids = []
        for item in values:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
                raise ValueError("missing advisory identifier")
            ids.append(item["id"])
        result.append(sorted(set(ids)))
    return result

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def osv_scan(keys):
    result = {}
    opener = build_opener(NoRedirect())
    for start in range(0, len(keys), 50):
        batch = keys[start:start+50]
        queries = [{"package":{"ecosystem":"Maven","name":g+":"+n}, "version":v} for g,n,v in batch]
        request = Request(OSV, json.dumps({"queries":queries}).encode(),
                          {"Content-Type":"application/json"}, method="POST")
        with opener.open(request, timeout=30) as r:
            if r.status != 200 or r.geturl() != OSV:
                raise ValueError("unexpected OSV response")
            data = r.read(4*1024*1024+1)
        if len(data)>4*1024*1024:
            raise ValueError("oversized OSV response")
        result.update(zip(batch,response_ids(json.loads(data),len(batch))))
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("graph",type=Path)
    parser.add_argument("metadata",type=Path)
    parser.add_argument("cache",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--build-graph",type=Path,required=True)
    args=parser.parse_args()
    if hashlib.sha256(args.metadata.read_bytes()).hexdigest()!=ACTIVE_PIN:
        raise ValueError("baseline pin mismatch")
    baseline=read_metadata(args.metadata)
    if len(baseline)!=ACTIVE_COUNT:
        raise ValueError("active pin count mismatch")
    pins={k[:3] for k in baseline}
    membership=validate(json.loads(args.graph.read_text()),pins)
    build=build_paths(json.loads(args.build_graph.read_text()),pins)
    keys=sorted(pins)
    records=[]
    for key in keys:
        g,n,v=key
        purl="pkg:maven/"+quote(g,safe="")+"/"+quote(n,safe="")+"@"+quote(v,safe="")
        records.append({"coordinate":":".join(key),"purl":purl,
                        "resolved_scopes":membership.get(key,[]),
                        "root_plugin_path":build.get(key),
                        "license_evidence":pom_licenses(key,baseline,args.cache)})
    args.output.mkdir(parents=True,exist_ok=True)
    # Scope-specific inventory, not an APK file-level composition claim.
    components=[{"type":"library","group":k[0],"name":k[1],"version":k[2],
                 "purl":r["purl"],"bom-ref":r["purl"],
                 "properties":[{"name":"drivelink:configuration","value":s["configuration"]}
                               for s in r["resolved_scopes"]]}
                for k,r in zip(keys,records) if k in membership]
    (args.output/"sbom.cdx.json").write_text(json.dumps({"bomFormat":"CycloneDX","specVersion":"1.5",
        "version":1,"components":components},indent=2)+"\n")
    # Write the inventory before contacting the advisory service; never call an absent scan clean.
    report={"baseline_artifacts":len(baseline),"pinned_components":len(keys),
            "resolved_components":len(membership),"root_plugin_components":len(build),"components":records,"advisory_status":"NOT_COMPLETED"}
    dest=args.output/"dependency-review.json"
    dest.write_text(json.dumps(report,indent=2)+"\n")
    found=osv_scan(keys)
    for k,r in zip(keys,records):
        r["osv_ids"]=found[k]
    report["advisory_status"]="REVIEW_REQUIRED" if any(found.values()) else "NO_MATCHES_REPORTED"
    report["advisory_scope_counts"]={
        "app_runtime":sum(bool(found[k]) and any(s["configuration"] in SCOPES[:2] for s in membership.get(k,[])) for k in keys),
        "test_runtime":sum(bool(found[k]) and any(s["configuration"] in SCOPES[2:] for s in membership.get(k,[])) for k in keys),
        "root_plugin_classpath":sum(bool(found[k]) and k in build for k in keys),
        "outside_inspected_scopes":sum(bool(found[k]) and k not in membership and k not in build for k in keys)}
    report["queried_at_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    report["components_with_advisories"]=sum(bool(v) for v in found.values())
    dest.write_text(json.dumps(report,indent=2)+"\n")
    print("Advisory scope counts:",json.dumps(report["advisory_scope_counts"],sort_keys=True))
    print("Root plugin components:",len(build))
    print("Resolved components:",len(membership),"Pinned coordinates:",len(keys),
          "Advisory matches:",report["components_with_advisories"],"Status:",report["advisory_status"])
    if any(found.values()):
        raise SystemExit("Active dependency advisory review required")

if __name__=="__main__":
    main()
