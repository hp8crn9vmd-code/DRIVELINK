#!/usr/bin/env python3
"""Read-only GitHub Actions job inventory from a fixed run-ID CSV.

No workflow dispatch, rerun, cancellation, billing mutation or log download.
Use a read-only Actions token in GH_TOKEN (or unauthenticated public access).
Output may contain public repository metadata; inspect before publishing.
"""
import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

FIELDS = ("run_id", "job_id", "attempt", "name", "conclusion", "started_at",
          "completed_at", "seconds", "runner_labels")
MAX_PAGES = 1000


def load_ids(path):
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if "id" not in (reader.fieldnames or []):
            raise ValueError("run CSV requires id column")
        ids = [int(row["id"]) for row in reader]
    if not ids or any(i <= 0 for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("empty, invalid or duplicate run IDs")
    return ids


def api_get(repo, run_id, page, token):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("invalid owner/repo")
    if any(part in (".", "..") for part in repo.split("/")):
        raise ValueError("invalid owner/repo")
    url = ("https://api.github.com/repos/" + repo + "/actions/runs/"
           + str(int(run_id)) + "/jobs?filter=all&per_page=100&page=" + str(page))
    headers = {"Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28",
               "User-Agent": "DRIVELINK-CI-readonly-audit"}
    if token:
        headers["Authorization"] = "Bearer " + token
    # Do not forward Authorization to a redirect or non-GitHub host.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None
    opener = urllib.request.build_opener(NoRedirect())
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers, method="GET")
            with opener.open(req, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            delay = e.headers.get("Retry-After", "")
            if delay.isdigit() and int(delay) > 60:
                raise
            time.sleep(max(2 ** attempt, int(delay) if delay.isdigit() else 0))
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def collect_run(run_id, get_page):
    jobs = []
    seen = set()
    expected = None
    for page in range(1, MAX_PAGES + 1):
        data = get_page(run_id, page)
        total = data["total_count"]
        items = data["jobs"]
        if type(total) is not int or total < 0 or not isinstance(items, list):
            raise ValueError("invalid response schema")
        if expected is None:
            expected = total
        if total != expected:
            raise ValueError("job count changed during pagination")
        if len(items) != min(100, expected - len(jobs)):
            raise ValueError("short or oversized job page")
        for j in items:
            jid = j["id"]
            if type(jid) is not int or jid <= 0 or jid in seen:
                raise ValueError("invalid or repeated job ID")
            if j.get("run_id") != run_id:
                raise ValueError("job/run mismatch")
            if type(j.get("run_attempt")) is not int or j["run_attempt"] < 1:
                raise ValueError("missing or invalid attempt")
            if j.get("status") != "completed" or not j.get("conclusion"):
                raise ValueError("job not terminal")
            start, end = j.get("started_at"), j.get("completed_at")
            # Some never-started skipped jobs lack timestamps; retain null duration.
            seconds = None
            if start and end:
                s = dt.datetime.fromisoformat(start.replace("Z", "+00:00"))
                e = dt.datetime.fromisoformat(end.replace("Z", "+00:00"))
                if s.tzinfo is None or e.tzinfo is None or e < s:
                    raise ValueError("invalid job timestamps")
                seconds = (e - s).total_seconds()
            elif j["conclusion"] not in ("skipped", "cancelled"):
                raise ValueError("missing timestamps for executed job")
            seen.add(jid)
            jobs.append(dict(run_id=run_id, job_id=jid, attempt=j["run_attempt"],
                             name=j["name"], conclusion=j["conclusion"],
                             started_at=start, completed_at=end, seconds=seconds,
                             runner_labels=";".join(j.get("labels") or [])))
        if len(jobs) == expected:
            return jobs
    raise ValueError("pagination limit reached")


def collect(ids, get_page):
    jobs, errors, seen = [], [], set()
    for run_id in ids:
        try:
            batch = collect_run(run_id, get_page)
            if seen.intersection(j["job_id"] for j in batch):
                raise ValueError("job ID appears in multiple runs")
            seen.update(j["job_id"] for j in batch)
            jobs.extend(batch)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as e:
            # Never serialize request headers or token.
            errors.append({"run_id": run_id, "error_type": type(e).__name__,
                           "http_status": getattr(e, "code", None)})
            if getattr(e, "code", None) in (401, 403, 429):
                break
    return jobs, errors


def write_output(out, ids, jobs, errors):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    with (out / "jobs.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(jobs)
    summary = dict(requested_runs=len(ids), failed_runs=errors,
                   jobs=len(jobs), unknown_duration_jobs=sum(j["seconds"] is None for j in jobs),
                   observed_job_seconds=sum(j["seconds"] or 0 for j in jobs),
                   complete=not errors,
                   billing_reconciled=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--runs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    ids = load_ids(args.runs)
    token = os.environ.get("GH_TOKEN", "")
    if args.out.exists():
        parser.error("output directory must not already exist")
    jobs, errors = collect(ids, lambda run_id, page: api_get(args.repo, run_id, page, token))
    summary = write_output(args.out, ids, jobs, errors)
    print(json.dumps(summary, indent=2))
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
