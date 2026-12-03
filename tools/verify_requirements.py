"""Offline consistency gate for the recovered 160-task plan, not implementation acceptance."""
import csv
import io
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
EXEC = "docs/plan/EXECUTION_MATRIX.csv"
TRACE = "docs/plan/MASTER_PLAN_TRACEABILITY.csv"
PLAN = "MASTER_PLAN.md"
IDS = tuple(f"{p:02}.{t:02}" for p in range(1, 21) for t in range(1, 9))
EXEC_HEADER = ("task_id", "phase", "title", "provenance",
               "lab_execution_and_real_implementation_guidance", "acceptance_evidence_required",
               "scope_status", "formal_acceptance", "pr_url")
TRACE_HEADER = ("task_id", "title_or_pr_label", "title_provenance", "source_file",
                "pr_url", "scope_status", "formal_acceptance")
STATUSES = frozenset(("APPROVED_PHASE_01", "LAB_ONLY_FIELD_GATE_OPEN", "PROVISIONAL_LAB",
                      "LAB_SHARED_ONLY_EXPANSION_BLOCKED", "FIELD_READINESS_ONLY_NOT_RUN",
                      "VERIFIED_LAB_FIXTURE_ONLY", "RECOVERED_NOT_STARTED"))
PROVENANCE = {"RECOVERED_EXCERPT": "مستعاد", "PR_LABEL_ONLY": "عنوان تنفيذ PR"}
PR = re.compile(r"https://github\.com/hp8crn9vmd-code/DRIVELINK/pull/([1-9][0-9]*)")
ROW = re.compile(r"^\|\s*\d{2}\.\d{2}\s*\|")
SEPARATOR = r"\s*[;؛·]\s*"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def matrix(text, header, label):
    try:
        records = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as exc:
        raise ValueError(f"{label}: invalid CSV") from exc
    require(bool(records) and tuple(records[0]) == header, f"{label}: header")
    rows = records[1:]
    require(all(len(row) == len(header) for row in rows), f"{label}: row width")
    require(tuple(row[0] for row in rows) == IDS, f"{label}: missing, duplicate or unordered task IDs")
    return [dict(zip(header, row)) for row in rows]


def plan_rows(text):
    rows = [tuple(cell.strip() for cell in line.split("|")[1:-1])
            for line in text.splitlines() if ROW.match(line)]
    require(all(len(row) == 5 for row in rows), "plan: row width")
    require(tuple(row[0] for row in rows) == IDS, "plan: missing, duplicate or unordered task IDs")
    return rows


def safe_source(path, root):
    rel = PurePosixPath(path)
    if rel.is_absolute() or ".." in rel.parts or "\\" in path or not path.endswith(".md"):
        return False
    target = root.joinpath(*rel.parts).resolve()
    return target.is_relative_to(root.resolve()) and target.is_file()


def validate(execution, traceability, markdown, source_exists):
    ex = matrix(execution, EXEC_HEADER, "execution")
    tr = matrix(traceability, TRACE_HEADER, "traceability")
    md = plan_rows(markdown)
    scopes, provenance, formal = Counter(), Counter(), Counter()
    links = set()
    for e, t, p in zip(ex, tr, md):
        task = e["task_id"]
        for field in ("phase", "title", "lab_execution_and_real_implementation_guidance",
                      "acceptance_evidence_required"):
            require(bool(e[field].strip()), f"{task}: blank {field}")
        for left, right in (("title", "title_or_pr_label"), ("provenance", "title_provenance"),
                            ("scope_status", "scope_status"), ("formal_acceptance", "formal_acceptance"),
                            ("pr_url", "pr_url")):
            require(e[left] == t[right], f"{task}: matrix mismatch {left}")
        require(p[:4] == (task, e["title"], e["lab_execution_and_real_implementation_guidance"],
                          e["acceptance_evidence_required"]), f"{task}: plan text mismatch")
        status, origin, approval, link = (e[k] for k in
            ("scope_status", "provenance", "formal_acceptance", "pr_url"))
        require(status in STATUSES and origin in PROVENANCE, f"{task}: unknown scope/provenance")
        # Current approved baseline is phase 01 only. Expansion needs explicit policy/evidence review.
        approved = task.startswith("01.")
        require((status == "APPROVED_PHASE_01") == approved and
                approval == ("APPROVED" if approved else "NOT_APPROVED"), f"{task}: unauthorized approval")
        if origin == "RECOVERED_EXCERPT":
            require(bool(t["source_file"]) and source_exists(t["source_file"]), f"{task}: missing recovery source")
        else:
            require(not t["source_file"] and bool(link), f"{task}: PR label provenance")
        require(bool(link) == (status != "RECOVERED_NOT_STARTED"), f"{task}: inconsistent linkage")
        expected = re.escape(PROVENANCE[origin]) + SEPARATOR + re.escape(status)
        if link:
            match = PR.fullmatch(link)
            require(match is not None and link not in links, f"{task}: invalid or reused PR")
            links.add(link)
            expected += SEPARATOR + re.escape(f"[PR #{match[1]}]({link})")
        require(re.fullmatch(expected, p[4]) is not None, f"{task}: plan status/provenance/PR mismatch")
        scopes[status] += 1
        provenance[origin] += 1
        formal[approval] += 1
    return {"scope": "RECOVERED_PLAN_CONSISTENCY_ONLY", "tasks": len(ex),
            "linked_prs": len(links), "unlinked_tasks": len(ex) - len(links),
            "scope_counts": dict(scopes), "provenance_counts": dict(provenance),
            "formal_counts": dict(formal), "original_plan_verbatim_verified": False,
            "implementation_or_field_acceptance_inferred": False}


def verify(root=ROOT):
    return validate(*( (root / name).read_text(encoding="utf-8") for name in (EXEC, TRACE, PLAN)),
                    source_exists=lambda path: safe_source(path, root))


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
