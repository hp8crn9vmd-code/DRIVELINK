import hashlib
from pathlib import Path
MAX_APK=2*1024*1024
def inspect_size(path):
    p=Path(path)
    size=p.stat().st_size
    if not 0<size<=MAX_APK:
        raise ValueError("foundation APK size outside budget")
    return size,hashlib.sha256(p.read_bytes()).hexdigest()
