"""Optional manual host reproduction. No network or runtime dependency."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
REFERENCE_BLOB="3f17dafc99817624854d30f95d2b35cc8111f470"
HEADER="fork,variant,round,records,checksum,cpu_ns,wall_ns"
METHOD=re.compile(r"public static int bytesToUshort\(byte\[\] source, int offset\)\s*\{[^{}]*\}")

def extract_reference(path):
    raw=path.read_bytes()
    if len(raw)>65536:
        raise ValueError("unexpected reference size")
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()
    if blob!=REFERENCE_BLOB:
        raise ValueError("reference blob mismatch")
    text=raw.decode("utf-8")
    if "Copyright 2017 The Baidu Authors" not in text or "Apache License, Version 2.0" not in text:
        raise ValueError("reference attribution mismatch")
    matches=METHOD.findall(text)
    if len(matches)!=1:
        raise ValueError("reference method mismatch")
    return matches[0].replace("\r\n","\n")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("reference",type=Path,help="exact external ByteConvert.java; never copied into repository")
    args=ap.parse_args()
    method=extract_reference(args.reference)
    template=(ROOT/"PrimitiveBench.java.in").read_text(encoding="utf-8")
    if template.count("/* REFERENCE_METHOD */")!=1:
        raise ValueError("template mismatch")
    rows=[]
    with tempfile.TemporaryDirectory(prefix="drivelink-reference-") as td:
        p=Path(td)
        (p/"PrimitiveBench.java").write_text(
            "// Copyright 2017 The Baidu Authors (reference method), Apache-2.0\n"+
            template.replace("/* REFERENCE_METHOD */",method),encoding="utf-8")
        subprocess.run(["javac","PrimitiveBench.java"],cwd=p,check=True,timeout=30)
        for fork in range(1,4):
            order=("python","java") if fork==2 else ("java","python")
            for variant in order:
                command=(["java","-Xms128m","-Xmx128m","PrimitiveBench"] if variant=="java" else
                         [sys.executable,str(ROOT/"primitive_bench.py")])
                result=subprocess.run(command,cwd=p,check=True,capture_output=True,text=True,timeout=60)
                lines=result.stdout.splitlines()
                if len(lines)!=3:
                    raise ValueError("expected three measured rounds")
                for line in lines:
                    fields=next(csv.reader([line]))
                    expected="reference_java" if variant=="java" else "drivelink_python"
                    if len(fields)!=6 or fields[0]!=expected or fields[1] not in ("2","3","4") or fields[2:4]!=["1000000","98685000000"]:
                        raise ValueError("invalid measurement row")
                    if any(int(x)<0 for x in fields[4:]):
                        raise ValueError("invalid timing")
                    rows.append(str(fork)+","+line)
    if len(rows)!=18:
        raise ValueError("incomplete measurement")
    print(HEADER)
    print("\n".join(rows))

if __name__=="__main__":
    main()
