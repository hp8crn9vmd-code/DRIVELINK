"""Validate the frozen 20.01 historical review; not a live GitHub or implementation audit."""
import csv
import hashlib
import io
import json
import re
from collections import Counter
from verify_requirements import ROOT, IDS, EXEC_HEADER, TRACE_HEADER, PR, require, matrix

FILES = ["docs/plan/evidence/20_01/EXECUTION_MATRIX.csv","docs/plan/evidence/20_01/MASTER_PLAN_TRACEABILITY.csv","docs/plan/REQUIREMENTS_PR_INVENTORY_20_01.csv","docs/plan/REQUIREMENTS_CI_EVIDENCE_20_01.csv","docs/plan/REQUIREMENTS_DISPOSITION_20_01.csv"]
PINS = {
    "docs/plan/evidence/20_01/EXECUTION_MATRIX.csv": "3315c5aac14f5097df561b76745dcc13fb83a9c5",
    "docs/plan/evidence/20_01/MASTER_PLAN_TRACEABILITY.csv": "512a14802bd7defae11c1f35db8e3b4641d51153",
    "docs/plan/REQUIREMENTS_PR_INVENTORY_20_01.csv": "5b68be48009a3d1a5683b636d48dce133eee1ea2",
    "docs/plan/REQUIREMENTS_CI_EVIDENCE_20_01.csv": "1658171743b6966273944957ee76ff8daac6af38",
    "docs/plan/REQUIREMENTS_DISPOSITION_20_01.csv": "21c9026594a6f21655d17b8195aedbb7f9340d4d"
}
INV_HEADER = ("task_id", "scope_status", "formal_acceptance", "plan_pr_url",
              "observed_pr_number", "pr_relation", "observed_pr_state", "observed_head_sha",
              "observed_base_sha", "observed_base_ref", "evidence_review_status")
CI_HEADER = ("task_id", "pr_number", "observed_head_sha", "comparison_target_sha",
             "comparison_status", "behind_by", "merge_base_sha", "success_run_ids",
             "failed_run_ids", "prior_runtime_sha", "prior_runtime_success_run_ids",
             "exception", "review_scope")
DISP_HEADER = ("task_id", "title", "acceptance_criterion", "provenance",
               "recovery_source_or_pr", "recorded_scope", "formal_acceptance",
               "review_decision", "evidence_review_status", "observed_pr_url",
               "observed_head_sha", "exception")
DECISIONS = {
    "APPROVED_PHASE_01": "RETAIN_STATIC_APPROVAL_ONLY",
    "LAB_ONLY_FIELD_GATE_OPEN": "WITHHOLD_FORMAL_FIELD_GATE_OPEN",
    "PROVISIONAL_LAB": "WITHHOLD_FORMAL_PROVISIONAL_LAB",
    "LAB_SHARED_ONLY_EXPANSION_BLOCKED": "WITHHOLD_EXPANSION_ACCEPTANCE",
    "FIELD_READINESS_ONLY_NOT_RUN": "WITHHOLD_FIELD_NOT_RUN",
    "VERIFIED_LAB_FIXTURE_ONLY": "WITHHOLD_FORMAL_LAB_ONLY",
    "RECOVERED_NOT_STARTED": "WITHHOLD_NOT_STARTED",
}
SHA = re.compile(r"[a-f0-9]{40}")
NUMBER = re.compile(r"[1-9][0-9]*")
EXPECTED_FAIL = {"16.07": "46931448138", "17.02": "46937887076",
                 "17.08": "46950453772", "18.05": "47053410736",
                 "18.07": "47058412145"}
PREFIX = "https://github.com/hp8crn9vmd-code/DRIVELINK/pull/"


def evidence_rows(text):
    rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    require(bool(rows) and tuple(rows[0]) == CI_HEADER, "CI header")
    require(all(len(r) == len(CI_HEADER) for r in rows[1:]), "CI row width")
    expected = tuple(i for i in IDS if not (i.startswith("20.") and i != "20.01"))
    require(tuple(r[0] for r in rows[1:]) == expected, "CI missing/duplicate/unordered IDs")
    return {r[0]: dict(zip(CI_HEADER, r)) for r in rows[1:]}


def validate(execution, trace, inventory, evidence, disposition):
    ex = matrix(execution, EXEC_HEADER, "snapshot execution")
    tr = matrix(trace, TRACE_HEADER, "snapshot trace")
    inv = matrix(inventory, INV_HEADER, "inventory")
    disp = matrix(disposition, DISP_HEADER, "disposition")
    ci = evidence_rows(evidence)
    counts, scopes, decisions = Counter(), Counter(), Counter()
    seen_runs, seen_prs = set(), set()
    for e, t, i, d in zip(ex, tr, inv, disp):
        task = e["task_id"]
        status, approval, link = (e[k] for k in ("scope_status", "formal_acceptance", "pr_url"))
        require(status in DECISIONS, f"{task}: unknown status")
        require((status == "APPROVED_PHASE_01") == task.startswith("01.") and
                approval == ("APPROVED" if task.startswith("01.") else "NOT_APPROVED"),
                f"{task}: unauthorized approval")
        require((t["title_or_pr_label"], t["title_provenance"], t["scope_status"],
                 t["formal_acceptance"], t["pr_url"]) ==
                (e["title"], e["provenance"], status, approval, link), f"{task}: trace mismatch")
        require((i["scope_status"], i["formal_acceptance"], i["plan_pr_url"]) ==
                (status, approval, link), f"{task}: inventory mismatch")
        require(bool(e["acceptance_evidence_required"].strip()), f"{task}: missing criterion")
        source = t["source_file"] or link
        require(bool(source) and ((e["provenance"] == "RECOVERED_EXCERPT" and bool(t["source_file"])) or
                (e["provenance"] == "PR_LABEL_ONLY" and not t["source_file"] and PR.fullmatch(link))),
                f"{task}: missing provenance")
        n, head = i["observed_pr_number"], i["observed_head_sha"]
        record = ci.get(task)
        if link:
            require(PR.fullmatch(link) and link == PREFIX + n and i["pr_relation"] == "PLAN_LINK",
                    f"{task}: linked PR mismatch")
            counts["plan_links"] += 1
        elif task in ("19.01", "20.01"):
            require(n == {"19.01": "166", "20.01": "174"}[task] and
                    i["pr_relation"] == "UNCOUNTED_PREPARATION_OR_IN_PROGRESS", f"{task}: uncounted PR mismatch")
            counts["uncounted_prs"] += 1
        else:
            require(i["pr_relation"] == "NO_PR" and not n, f"{task}: unexpected PR")
        if record:
            require(NUMBER.fullmatch(n) and n not in seen_prs, f"{task}: invalid/reused PR")
            seen_prs.add(n)
            require(SHA.fullmatch(head) and SHA.fullmatch(i["observed_base_sha"]) and
                    i["observed_base_ref"] and i["observed_pr_state"] ==
                    ("MERGED" if task.startswith("01.") else "OPEN_DRAFT"), f"{task}: PR metadata")
            require((record["pr_number"], record["observed_head_sha"], record["merge_base_sha"],
                     record["comparison_status"], record["behind_by"]) ==
                    (n, head, head, "ahead", "0") and SHA.fullmatch(record["comparison_target_sha"]) and
                    record["comparison_target_sha"] != head, f"{task}: ancestry mismatch")
            require(record["review_scope"] ==
                    ("FIELD_PREPARATION_ONLY_NOT_RUN" if task in ("10.08", "19.01")
                     else "CI_METADATA_AND_ANCESTRY_ONLY"), f"{task}: scope inflation")
            require(bool(record["success_run_ids"]), f"{task}: missing successful runs")
            require(record["failed_run_ids"] == EXPECTED_FAIL.get(task, ""), f"{task}: historical failure changed")
            require(bool(record["prior_runtime_sha"]) == bool(record["prior_runtime_success_run_ids"]),
                    f"{task}: incomplete prior-runtime evidence")
            if record["prior_runtime_sha"]:
                require(SHA.fullmatch(record["prior_runtime_sha"]) and record["prior_runtime_sha"] != head and
                        "DOCUMENTATION_ONLY_DELTA" in record["exception"], f"{task}: prior-runtime scope")
            if record["failed_run_ids"]:
                require(bool(record["exception"]), f"{task}: missing failure exception")
            for key in ("success_run_ids", "failed_run_ids", "prior_runtime_success_run_ids"):
                for run in record[key].split(";") if record[key] else []:
                    require(NUMBER.fullmatch(run) and run not in seen_runs, f"{task}: invalid/reused run")
                    seen_runs.add(run)
                    counts[key] += 1
            review = {"19.01": "DOCUMENTATION_ONLY_FIELD_NOT_RUN",
                      "20.01": "IN_PROGRESS_BASELINE_CI_AND_ANCESTRY_REVIEWED"}.get(
                          task, "EXACT_HEAD_RUNS_AND_ANCESTRY_REVIEWED")
            counts["reviewed"] += 1
        else:
            require(not any(i[k] for k in ("observed_pr_number", "observed_pr_state",
                        "observed_head_sha", "observed_base_sha", "observed_base_ref")),
                    f"{task}: fabricated observation")
            review = "NOT_STARTED"
            counts["no_pr"] += 1
        decision = {"19.01": "WITHHOLD_FIELD_PREPARATION_NOT_RUN",
                    "20.01": "WITHHOLD_IN_PROGRESS"}.get(task, DECISIONS[status])
        require(i["evidence_review_status"] == review, f"{task}: review status")
        expected = (e["title"], e["acceptance_evidence_required"], e["provenance"], source,
                    status, approval, decision, review, PREFIX+n if n else "", head,
                    record["exception"] if record else "")
        require(tuple(d[k] for k in DISP_HEADER[1:]) == expected, f"{task}: disposition mismatch")
        scopes[status] += 1
        decisions[decision] += 1
    require(dict(counts) == {"plan_links": 151, "uncounted_prs": 2, "reviewed": 153,
            "success_run_ids": 399, "failed_run_ids": 5, "prior_runtime_success_run_ids": 16,
            "no_pr": 7}, "frozen snapshot counts changed")
    return {"scope": "HISTORICAL_REVIEW_CONSISTENCY_ONLY", "tasks": len(ex),
            **counts, "scope_counts": dict(scopes), "decisions": dict(decisions),
            "physical_gates_passed": 0, "new_formal_approvals": 0,
            "live_github_or_implementation_verified": False}


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def verify(root=ROOT):
    texts = []
    for name in FILES:
        data = (root / name).read_bytes()
        require(git_blob(data) == PINS[name], f"frozen blob mismatch: {name}")
        texts.append(data.decode("utf-8"))
    return validate(*texts)


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
