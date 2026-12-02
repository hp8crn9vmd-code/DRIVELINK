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
import hashlib
import sqlite3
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
            delay = e.headers.get("Retry-After", "")
            e.close()
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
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
            if isinstance(e, urllib.error.HTTPError):
                e.close()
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


def checkpoint_collect(out, repo, ids, get_page, limit=100, resume=False):
    """Single-process collection; SQLite commits each completed run atomically."""
    if limit < 1 or not ids or len(set(ids)) != len(ids):
        raise ValueError("invalid batch size or run IDs")
    out = Path(out)
    db_path = out / "checkpoint.sqlite3"
    if resume:
        if not db_path.is_file():
            raise ValueError("checkpoint missing")
    else:
        out.mkdir(parents=True, exist_ok=False)
    fingerprint = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
    identity = json.dumps({"version": 1, "repo": repo, "ids_sha256": fingerprint},
                          sort_keys=True)
    conn = sqlite3.connect(db_path, timeout=5)
    try:
        # Exclusive write transaction prevents concurrent collectors from
        # fetching and committing conflicting batches. Commit per run.
        conn.execute("CREATE TABLE IF NOT EXISTS meta (identity TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, state TEXT NOT NULL, error TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS jobs (id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, payload TEXT NOT NULL)")
        if not resume:
            with conn:
                conn.execute("INSERT INTO meta VALUES (?)", (identity,))
                conn.executemany("INSERT INTO runs VALUES (?, 'pending', NULL)", ((i,) for i in ids))
        if conn.execute("SELECT identity FROM meta").fetchall() != [(identity,)]:
            raise ValueError("checkpoint input or repository differs")
        if set(x[0] for x in conn.execute("SELECT id FROM runs")) != set(ids):
            raise ValueError("checkpoint ledger differs")
        attempted = 0
        for rid in ids:
            if attempted >= limit:
                break
            conn.execute("BEGIN IMMEDIATE")
            try:
                state = conn.execute("SELECT state FROM runs WHERE id=?", (rid,)).fetchone()[0]
                if state == "done":
                    conn.commit()
                    continue
                attempted += 1
                try:
                    batch = collect_run(rid, get_page)
                    # SAVEPOINT rolls back the entire batch if any ID collides.
                    conn.execute("SAVEPOINT batch")
                    try:
                        conn.executemany("INSERT INTO jobs VALUES (?, ?, ?)",
                                         ((j["job_id"], rid, json.dumps(j)) for j in batch))
                    except sqlite3.IntegrityError as e:
                        conn.execute("ROLLBACK TO batch")
                        conn.execute("RELEASE batch")
                        raise ValueError("duplicate job across runs") from e
                    conn.execute("RELEASE batch")
                    conn.execute("UPDATE runs SET state='done', error=NULL WHERE id=?", (rid,))
                    conn.commit()
                except (OSError, ValueError, KeyError, TypeError, RuntimeError) as e:
                    if isinstance(e, urllib.error.HTTPError):
                        e.close()
                    error = json.dumps({"error_type": type(e).__name__,
                                        "http_status": getattr(e, "code", None)})
                    conn.execute("UPDATE runs SET state='failed', error=? WHERE id=?", (error, rid))
                    conn.commit()
                    if getattr(e, "code", None) in (401, 403, 429):
                        break
            except BaseException:
                conn.rollback()
                raise
        # Export a consistent snapshot, including zero-job successful runs.
        conn.execute("BEGIN IMMEDIATE")
        ledger = conn.execute("SELECT id,state,error FROM runs ORDER BY id").fetchall()
        jobs = [json.loads(x[0]) for x in conn.execute("SELECT payload FROM jobs ORDER BY id")]
        done = [i for i, state, _ in ledger if state == "done"]
        failed = [{"run_id": i, **json.loads(err)} for i, state, err in ledger if state == "failed"]
        pending = [i for i, state, _ in ledger if state == "pending"]
        summary = dict(requested_runs=len(ids), completed_runs=len(done),
                       completed_run_ids=done, failed_runs=failed, pending_run_ids=pending,
                       jobs=len(jobs), unknown_duration_jobs=sum(j["seconds"] is None for j in jobs),
                       observed_job_seconds=sum(j["seconds"] or 0 for j in jobs),
                       complete=len(done) == len(ids), billing_reconciled=False,
                       snapshot_note="Completed runs are not refreshed; later reruns require a new inventory.")
        with (out / "jobs.csv.tmp").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(jobs)
        os.replace(out / "jobs.csv.tmp", out / "jobs.csv")
        (out / "summary.json.tmp").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        os.replace(out / "summary.json.tmp", out / "summary.json")
        conn.commit()
        return summary
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--runs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    ids = load_ids(args.runs)
    token = os.environ.get("GH_TOKEN", "")
    if args.batch_size < 1:
        parser.error("batch size must be positive")
    summary = checkpoint_collect(args.out, args.repo, ids,
                                 lambda run_id, page: api_get(args.repo, run_id, page, token),
                                 limit=args.batch_size, resume=args.resume)
    print(json.dumps(summary, indent=2))
    return 0 if summary["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
