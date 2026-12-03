"""Bounded tracked-tree credential and workflow-policy check; not a history scan."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 2 * 1024 * 1024
WRITER = ".github/workflows/store-reviewed-metadata.yml"
WRITER_BLOB = "948662ffb800627f44d6df7933c5f23f84b9a7cd"
RULES = {
    "private-key-header": r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----",
    "github-token": r"(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{50,255})(?![A-Za-z0-9_])",
    "aws-access-key-id": r"(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])",
    "google-api-key": r"(?<![A-Za-z0-9_])AIza[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])",
    "slack-token": r"(?<![A-Za-z0-9_])xox[baprs]-[A-Za-z0-9-]{20,250}(?![A-Za-z0-9-])",
}
PATTERNS = {k: re.compile(v) for k, v in RULES.items()}


def credential_findings(text):
    return sorted((name, text.count("\n", 0, m.start()) + 1)
                  for name, pattern in PATTERNS.items() for m in pattern.finditer(text))


# The repository does not distribute signing material or machine-local credentials.
# Filename policy is intentionally conservative; it is not a content classifier.
SENSITIVE_NAMES = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
                   "local.properties", "key.properties", "keystore.properties",
                   "signing.properties", "credentials.json", ".netrc"}
SENSITIVE_SUFFIXES = (".jks", ".keystore", ".p12", ".pfx", ".pkcs12", ".pem", ".key")


def sensitive_path(path):
    name = path.rsplit("/", 1)[-1].lower()
    return (name in SENSITIVE_NAMES or name == ".env" or name.startswith(".env.")
            or name.endswith(SENSITIVE_SUFFIXES))


def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def workflow_findings(path, text):
    # Narrow lexical guard for this repository's reviewed YAML style.
    # Not a general YAML parser, event trust analysis or Actions sandbox.
    if path == WRITER:
        return [] if blob_sha(text.encode("utf-8")) == WRITER_BLOB else ["historical-writer-changed"]
    findings = []
    if re.search(r"(?m)^\s*(?:pull_request_target|workflow_run)\s*:", text):
        findings.append("privileged-event")
    # Deny flow-style or quoted permissions keys and job-level overrides.
    keys = re.findall(r"(?m)^([ \t]*)(?:permissions|['\"]permissions['\"])[ \t]*:[ \t]*(.*?)$", text)
    if keys != [("", "")]:
        findings.append("permission-block-shape")
    block = re.search(r"(?m)^permissions:[ \t]*\n((?:  [^\n]+\n)+)", text)
    if not block:
        findings.append("missing-read-permissions")
    else:
        lines = block.group(1).splitlines()
        if "  contents: read" not in lines or any(
                l not in ("  contents: read", "  actions: read") for l in lines):
            findings.append("permission-outside-read-policy")
    if re.search(r"(?m)^\s*(?:[A-Za-z_-]+\s*:\s*write|permissions\s*:\s*write-all)\s*(?:#.*)?$", text):
        findings.append("write-permission")
    uses = re.findall(r"(?m)^\s*(?:-\s*)?uses:\s*(\S+)\s*(?:#.*)?$", text)
    if not uses:
        findings.append("no-reviewed-action-reference")
    for action in uses:
        if not re.fullmatch(r"actions/(?:checkout|setup-python|upload-artifact)@[0-9a-f]{40}", action):
            findings.append("unreviewed-or-unpinned-action")
    # Require each checkout step's own with block to disable token retention.
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not re.match(r"^\s*-\s+uses:\s+actions/checkout@", line):
            continue
        indent = len(line) - len(line.lstrip())
        end = index + 1
        while end < len(lines):
            current = lines[end]
            if current.strip() and len(current) - len(current.lstrip()) <= indent:
                break
            end += 1
        if not any(re.fullmatch(r"\s+persist-credentials:\s+false\s*", x)
                   for x in lines[index+1:end]):
            findings.append("checkout-credentials-not-disabled")
    if re.search(r"\$\{\{\s*github\.event\.(?:issue|comment|pull_request|review|discussion)\.[^}\n]*(?:body|title|name|label)[^}\n]*\}\}", text):
        # Existing ci-evidence uses only head.repo.full_name in a job if;
        # no direct interpolated event text in shell commands is permitted.
        for line in lines:
            if re.search(r"\$\{\{\s*github\.event\.(?:issue|comment|pull_request|review|discussion)\.", line):
                if not re.match(r"^\s*if:", line):
                    findings.append("event-expression-needs-review")
    return sorted(set(findings))


def scan(root=ROOT):
    root = Path(root).resolve()
    entries = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--stage"],
                             check=True, capture_output=True).stdout.split(b"\0")
    findings, counts = [], {"tracked_files": 0, "decoded_files": 0, "workflows": 0}
    seen = set()
    for entry in filter(None, entries):
        metadata, raw_path = entry.split(b"\t", 1)
        mode, _, stage = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8", errors="strict")
        path_issues = credential_findings(path)
        safe_path = ("redacted-path:" + hashlib.sha256(raw_path).hexdigest()
                     if path_issues else path)
        def add(rule, line=0):
            findings.append({"path": safe_path, "line": line, "rule": rule})
        for rule, line in path_issues:
            add("path-" + rule, line)
        if sensitive_path(path):
            add("prohibited-sensitive-filename")
        counts["tracked_files"] += 1
        if path in seen or stage != "0" or mode not in ("100644", "100755"):
            add("unsupported-index-entry")
            continue
        seen.add(path)
        file = root / path
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(root):
            add("unsafe-or-missing-file")
            continue
        if file.stat().st_size > MAX_BYTES:
            add("file-over-scan-budget")
            continue
        data = file.read_bytes()
        if len(data) > MAX_BYTES or b"\0" in data:
            add("binary-or-over-budget")
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            add("unsupported-text-encoding")
            continue
        counts["decoded_files"] += 1
        for rule, line in credential_findings(text):
            add(rule, line)
        if path.startswith(".github/workflows/") and path.endswith((".yml", ".yaml")):
            counts["workflows"] += 1
            for rule in workflow_findings(path, text):
                add(rule)
    if counts["tracked_files"] == 0 or counts["workflows"] == 0:
        findings.append({"path": "<repository>", "line": 0, "rule": "empty-scan-scope"})
    return {"scope": "TRACKED_UTF8_WORKTREE_AND_LEXICAL_WORKFLOW_POLICY_ONLY",
            **counts, "finding_count": len(findings), "findings": findings,
            "history_scanned": False, "all_secret_formats_covered": False,
            "release_approved": False}


if __name__ == "__main__":
    result = scan()
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    raise SystemExit(1 if result["finding_count"] else 0)
