"""Conservative source-level regression guard; not a runtime leak detector."""
from pathlib import Path
import re

FLAVORS = ("main", "lab", "road")
RULES = {
    "direct logging": r"\b(?:Log|Timber|Logger|LogManager|PrintStream)\b|\bSystem\s*\.\s*(?:out|err)\b|\b(?:print|println|printStackTrace)\s*\(",
    "clipboard or sharing": r"\b(?:ClipboardManager|ClipData|ACTION_SEND(?:_MULTIPLE)?|FileProvider|MediaStore)\b|\bsetPrimaryClip\s*\(",
    "network": r"\b(?:Socket|ServerSocket|DatagramSocket|HttpURLConnection|HttpsURLConnection|OkHttpClient|WebView|DownloadManager)\b|\bopenConnection\s*\(",
    "persistent output": r"\b(?:FileOutputStream|FileWriter|RandomAccessFile|SharedPreferences)\b|\b(?:openFileOutput|writeText|writeBytes|appendText|appendBytes|getSharedPreferences)\s*\(",
    "selectable report": r"\bsetTextIsSelectable\s*\(\s*true\s*\)",
}
COMPILED = {name: re.compile(pattern) for name, pattern in RULES.items()}
PRIVATE_STORAGE = "lab/java/com/drivelink/foundation/storage/AndroidLocalHints.kt"
STORAGE_API = re.compile(r"\b(?:AtomicFile|KeyStore)\b")


def inspect_source(relative, source):
    """Return rule names and line numbers, never echo source or payload."""
    findings = []
    for name, pattern in COMPILED.items():
        for match in pattern.finditer(source):
            findings.append((name, source.count("\n", 0, match.start()) + 1))
    if relative != PRIVATE_STORAGE:
        for match in STORAGE_API.finditer(source):
            findings.append(("unreviewed storage API", source.count("\n", 0, match.start()) + 1))
    return sorted(findings, key=lambda item: (item[1], item[0]))


def scan_tree(root):
    root = Path(root)
    findings = []
    for flavor in FLAVORS:
        directory = root / flavor
        if not directory.is_dir():
            raise ValueError("missing runtime source root: " + flavor)
        files = sorted(p for p in directory.rglob("*") if p.suffix in (".kt", ".java") and p.is_file())
        if not files:
            raise ValueError("empty runtime source root: " + flavor)
        for path in files:
            relative = path.relative_to(root).as_posix()
            for rule, line in inspect_source(relative, path.read_text(encoding="utf-8")):
                findings.append((relative, line, rule))
    return findings
