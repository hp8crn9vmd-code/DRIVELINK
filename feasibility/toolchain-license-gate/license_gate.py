"""Engineering license disposition from fixed publisher evidence and real runtime graphs.
This is not legal clearance and never authorizes distribution.
"""
import collections
import hashlib
import json
import sys
import zipfile
from pathlib import Path

BASE_SHA="adf8b2b5e4cd6236dfc93b0f59f4ab9703cdfc08e3f9b83333000f72695d45c3"
SUP_SHA="f589819c149d5b83f3818c53a606f1e364534616a3b3a39a0fc4aa8f2d036529"
PERMISSIVE={
    "Apache 2.0":"Apache-2.0","Apache License V2.0":"Apache-2.0","Apache License v2.0":"Apache-2.0",
    "Apache License, Version 2.0":"Apache-2.0","Apache-2.0":"Apache-2.0",
    "The Apache License, Version 2.0":"Apache-2.0","The Apache Software License, Version 2.0":"Apache-2.0",
    "BSD-3-Clause":"BSD-3-Clause","New BSD License":"BSD-3-Clause (declared as New BSD)",
    "MIT License":"MIT","MIT license":"MIT","The MIT License":"MIT",
    "EDL 1.0":"EDL-1.0","Eclipse Distribution License - v 1.0":"EDL-1.0"
}
REVIEW={
    "Android Software Development Kit License Agreement":"SDK_TERMS_REVIEW",
    "Mozilla Public License 1.1 (MPL 1.1)":"COPYLEFT_REVIEW",
    "CDDL + GPLv2 with classpath exception":"EXCEPTION_AND_DUAL_TERMS_REVIEW",
    "Eclipse Public License 1.0":"COPYLEFT_REVIEW",
    "Eclipse Public License v. 2.0":"COPYLEFT_REVIEW",
    "Eclipse Public License v2.0":"COPYLEFT_REVIEW",
    "GNU General Public License, version 2 with the GNU Classpath Exception":"EXCEPTION_AND_DUAL_TERMS_REVIEW",
    "LGPL, version 2.1":"COPYLEFT_REVIEW",
    "BSD style":"CUSTOM_TERMS_REVIEW","Public Domain":"CUSTOM_TERMS_REVIEW",
    "Bouncy Castle Licence":"CUSTOM_TERMS_REVIEW",
    "Similar to Apache License but with the acknowledgment clause removed":"CUSTOM_TERMS_REVIEW"
}
SCOPES={"labDebugRuntimeClasspath","roadDebugRuntimeClasspath","labDebugUnitTestRuntimeClasspath","roadDebugUnitTestRuntimeClasspath"}

def archive(path,digest,name):
    if path.stat().st_size>1024*1024 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("wrong evidence archive")
    with zipfile.ZipFile(path) as z:
        if z.namelist()!=[name] or z.getinfo(name).file_size>1024*1024:
            raise ValueError("unexpected evidence content")
        return json.loads(z.read(name))

def dispositions(base,supplement,actual):
    if base["status"]!="REVIEW_REQUIRED_NOT_APPROVED" or base["pins"]!=542:
        raise ValueError("wrong base review")
    if supplement["status"]!="SUPPLEMENTAL_EVIDENCE_NOT_APPROVED" or supplement["resolved_declarations"]!=45 or supplement["selected_unresolved"]:
        raise ValueError("incomplete supplemental review")
    rows={r["coordinate"]:r for r in base["records"]}
    extra={r["coordinate"]:r for r in supplement["records"]}
    missing={k for k,r in rows.items() if r["pom_license"]["status"]=="NO_PINNED_POM"}
    if len(rows)!=310 or len(base["records"])!=310 or set(extra)!=missing or len(extra)!=45:
        raise ValueError("unexpected license coordinate set")
    if actual["status"]!="ACTUAL_RUNTIME_GRAPH_NOT_APPROVED" or set(actual["scopes"])!=SCOPES:
        raise ValueError("actual runtime scope missing")
    scopes={k:set(v) for k,v in actual["scopes"].items()}
    runtime=scopes["labDebugRuntimeClasspath"]|scopes["roadDebugRuntimeClasspath"]
    tests=scopes["labDebugUnitTestRuntimeClasspath"]|scopes["roadDebugUnitTestRuntimeClasspath"]
    if not runtime or not tests or not (runtime|tests)<=rows.keys():
        raise ValueError("actual runtime outside reviewed coordinates")
    result=[]
    for key,r in sorted(rows.items()):
        license_row=extra.get(key,r)["pom_license"]
        names=[l["name"] for l in license_row["declared"]]
        if any(n not in PERMISSIVE and n not in REVIEW for n in names):
            raise ValueError("unclassified publisher declaration: "+key)
        usage="APP_RUNTIME_CANDIDATE" if key in runtime else "UNIT_TEST_ONLY" if key in tests else "BUILD_OR_OTHER_NOT_IN_FOUR_RUNTIME_GRAPHS"
        if not names:
            if r["selected"] or r["jars"] or key in runtime|tests:
                raise ValueError("missing declaration for executable or selected coordinate")
            category="METADATA_ONLY_NO_DECLARATION"
        elif len(names)>1:
            category="MULTIPLE_DECLARATIONS_REVIEW"
        elif names[0] in REVIEW:
            category=REVIEW[names[0]]
        else:
            category="PERMISSIVE_DECLARATION_NOTICE_REVIEW"
        if key in runtime and category!="PERMISSIVE_DECLARATION_NOTICE_REVIEW":
            raise ValueError("nonpermissive or unclassified application runtime: "+key)
        result.append({"coordinate":key,"modeled_selected":r["selected"],"actual_usage":usage,
                       "declarations":license_row["declared"],"category":category,
                       "normalized_permissive_names":[PERMISSIVE[n] for n in names if n in PERMISSIVE],
                       "release_disposition":"NOTICE_AND_DISTRIBUTION_REVIEW_REQUIRED" if key in runtime else "NOT_APPROVED_FOR_REDISTRIBUTION",
                       "jar_notice_evidence":r["jars"]})
    return {"status":"ENGINEERING_CLASSIFIED_NOT_LEGAL_APPROVAL","coordinates":len(result),
            "runtime":sorted(runtime),"unit_test_only":sorted(tests-runtime),
            "categories":dict(collections.Counter(r["category"] for r in result)),
            "selected_with_declarations":sum(r["modeled_selected"] and bool(r["declarations"]) for r in result),
            "release_approved":False,"records":result}

def main():
    base,sup,actual,out=map(Path,sys.argv[1:])
    report=dispositions(archive(base,BASE_SHA,"merged-license-evidence.json"),
                        archive(sup,SUP_SHA,"merged-license-supplement.json"),
                        json.loads(actual.read_text()))
    out.write_text(json.dumps(report,indent=2)+"\n")
    print("License engineering disposition:",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True))
if __name__=="__main__":
    main()
