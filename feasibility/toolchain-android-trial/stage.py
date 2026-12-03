"""Stage a real Android trial from immutable source and independently compared candidate pins."""
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

def main():
    repo,trial,prior=map(Path,sys.argv[1:])
    if hashlib.sha256(prior.read_bytes()).hexdigest()!="1f5b84f8e8e0ea586343f439ccb82aebbf4a7651b29b05081021450b46d694d2":
        raise ValueError("prior artifact digest mismatch")
    if trial.exists():
        raise ValueError("trial destination must be new")
    shutil.copytree(repo/"android",trial,ignore=shutil.ignore_patterns(".gradle","build","local.properties"))
    here=Path(__file__).resolve().parent
    for name in ("build.gradle.kts","settings.gradle.kts"):
        shutil.copyfile(here/name,trial/name)
    app=(repo/"feasibility/toolchain-upgrade/app.build.gradle.kts.candidate").read_text()
    if app.count('id("com.android.application")')!=1 or 'it.enable = false' not in app:
        raise ValueError("unexpected candidate app configuration")
    (trial/"app/build.gradle.kts").write_text(app)
    with zipfile.ZipFile(prior) as z:
        graph=json.loads(z.read("candidate-graph.json"))
        expected=set(graph["components"])
        marker="com.android.application:com.android.application.gradle.plugin:9.3.1"
        if len(expected)!=112 or marker not in expected:
            raise ValueError("unexpected reviewed graph")
        (trial/"expected-classpath.txt").write_text("\n".join(sorted(expected-{marker}))+"\n")
        xml=z.read("candidate-verification.xml")
        if hashlib.sha256(xml).hexdigest()!="03493f61b647ea22d01213b6d1e64c7aa29f6663fd25ab2340a4b17d83cb2c98":
            raise ValueError("candidate XML digest mismatch")
        (trial/"gradle/verification-metadata.xml").write_bytes(xml)
    if "org.gradle.caching=false" not in (trial/"gradle.properties").read_text():
        raise ValueError("build cache policy missing")
    print("Staged actual Android sources and isolated strict candidate pins; no approval")
if __name__=="__main__":
    main()
