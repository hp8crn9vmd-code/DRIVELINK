"""Optional local matched JVM benchmark; requires exact external reference file."""
import argparse
import csv
from pathlib import Path
import subprocess
import tempfile
from run_primitive_comparison import extract_reference

ROOT=Path(__file__).resolve().parent
HEADER="fork,variant,round,records,checksum,cpu_ns,wall_ns"
CHECKSUM="97891233376"
PASS="PASS records=65536 values_per_implementation=196608 checksum="+CHECKSUM

def validate_rows(lines, fork):
    expected=[]
    for r in range(2,5):
        order=("kotlin","java") if (fork+r)%2==0 else ("java","kotlin")
        expected.extend((str(fork),v,str(r)) for v in order)
    rows=list(csv.reader(lines))
    if len(rows)!=6:
        raise ValueError("incomplete rounds")
    for row,key in zip(rows,expected):
        if len(row)!=7 or tuple(row[:3])!=key or row[3:5]!=["1000000",CHECKSUM]:
            raise ValueError("invalid measurement identity or checksum")
        if any(not x.isascii() or not x.isdecimal() for x in row[5:]):
            raise ValueError("invalid timing")
    return rows

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("reference",type=Path)
    args=ap.parse_args()
    method=extract_reference(args.reference)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="drivelink-jvm-reference-") as td:
        p=Path(td)
        (p/"PrimitiveReference.java").write_text(
            "// Copyright 2017 The Baidu Authors; Apache-2.0; temporary isolated reference method.\n"
            +"public class PrimitiveReference {\n"+method+"\n}\n",encoding="utf-8")
        subprocess.run(["javac","PrimitiveReference.java"],cwd=p,check=True,timeout=30)
        subprocess.run(["kotlinc",str(ROOT/"JvmPrimitiveBench.kt"),"-classpath",str(p),
                        "-include-runtime","-d",str(p/"bench.jar")],cwd=p,check=True,timeout=90)
        for fork in range(1,4):
            result=subprocess.run(["java","-Xms128m","-Xmx128m","-cp",
                "bench.jar"+__import__("os").pathsep+".","JvmPrimitiveBenchKt",str(fork)],
                cwd=p,check=True,capture_output=True,text=True,timeout=60)
            if result.stderr.strip()!=PASS:
                raise ValueError("exhaustive correctness evidence missing")
            rows.extend(validate_rows(result.stdout.splitlines(),fork))
    if len(rows)!=18:
        raise ValueError("incomplete benchmark")
    print(HEADER)
    for row in rows:
        print(",".join(row))

if __name__=="__main__":
    main()
