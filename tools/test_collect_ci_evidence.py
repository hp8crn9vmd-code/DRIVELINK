import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError

from collect_ci_evidence import collect, collect_run, load_ids, write_output, checkpoint_collect


def job(jid=1, rid=7, attempt=1, **overrides):
    value = dict(id=jid, run_id=rid, run_attempt=attempt, status="completed",
                 conclusion="success", name="verify", labels=["ubuntu-24.04"],
                 started_at="2026-12-01T00:00:00Z",
                 completed_at="2026-12-01T00:00:17Z")
    value.update(overrides)
    return value


class CollectorTests(unittest.TestCase):
    def test_duration_and_attempt(self):
        rows = collect_run(7, lambda r, p: {"total_count": 2, "jobs": [job(), job(2, attempt=2)]})
        self.assertEqual([x["attempt"] for x in rows], [1, 2])
        self.assertEqual(sum(x["seconds"] for x in rows), 34)

    def test_pagination(self):
        calls = []
        def fetch(r, p):
            calls.append(p)
            return {"total_count": 101, "jobs": [job(i) for i in (range(1, 101) if p == 1 else [101])]}
        self.assertEqual(len(collect_run(7, fetch)), 101)
        self.assertEqual(calls, [1, 2])

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":2,"jobs":[job(),job()]})

    def test_count_mismatch(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":2,"jobs":[job()]})

    def test_changed_total(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":101 if p == 1 else 102,
                         "jobs":[job(i) for i in range(1,101)] if p == 1 else [job(101)]})

    def test_wrong_run(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":1,"jobs":[job(rid=8)]})

    def test_bad_attempt(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":1,"jobs":[job(attempt=0)]})

    def test_negative_duration(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":1,"jobs":[job(completed_at="2025-01-01T00:00:00Z")]})

    def test_running_job(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":1,"jobs":[job(status="in_progress")]})

    def test_skipped_unknown_time(self):
        rows = collect_run(7, lambda r,p: {"total_count":1,"jobs":[job(conclusion="skipped",started_at=None,completed_at=None)]})
        self.assertIsNone(rows[0]["seconds"])

    def test_missing_success_time(self):
        with self.assertRaises(ValueError):
            collect_run(7, lambda r,p: {"total_count":1,"jobs":[job(started_at=None)]})

    def test_rate_limit_stops(self):
        calls = []
        body = io.BytesIO(b"forbidden")
        def fetch(r,p):
            calls.append(r)
            raise HTTPError("https://api.github.com",403,"Forbidden",{},body)
        jobs, errors = collect([7,8],fetch)
        self.assertEqual(jobs,[])
        self.assertEqual(calls,[7])
        self.assertEqual(errors[0]["http_status"],403)
        self.assertTrue(body.closed)

    def test_cross_run_duplicate(self):
        jobs, errors = collect([7,8],lambda r,p:{"total_count":1,"jobs":[job(rid=r)]})
        self.assertEqual(len(jobs),1)
        self.assertEqual(errors[0]["run_id"],8)

    def test_input_and_output(self):
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/"runs.csv"
            src.write_text("id,name\n7,test\n",encoding="utf-8")
            ids=load_ids(src)
            self.assertEqual(ids,[7])
            jobs, errors=collect(ids,lambda r,p:{"total_count":1,"jobs":[job()]})
            out=Path(t)/"out"
            summary=write_output(out,ids,jobs,errors)
            self.assertTrue(summary["complete"])
            self.assertFalse(summary["billing_reconciled"])
            self.assertEqual(summary["observed_job_seconds"],17)
            self.assertEqual(json.loads((out/"summary.json").read_text()),summary)
            with (out/"jobs.csv").open(newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["job_id"],"1")
            with self.assertRaises(FileExistsError):
                write_output(out,ids,jobs,errors)
            src.write_text("id\n7\n7\n",encoding="utf-8")
            with self.assertRaises(ValueError):
                load_ids(src)

    def test_partial_output(self):
        with tempfile.TemporaryDirectory() as t:
            s=write_output(Path(t)/"out",[7,8],[],[{"run_id":7,"http_status":403}])
            self.assertFalse(s["complete"])

    def test_empty_job_list(self):
        self.assertEqual(collect_run(7,lambda r,p:{"total_count":0,"jobs":[]}),[])


    def test_checkpoint_batch_and_resume(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"out"
            calls=[]
            def fetch(r,p):
                calls.append(r)
                return {"total_count":1,"jobs":[job(jid=r,rid=r)]}
            s=checkpoint_collect(out,"a/b",[7,8,9],fetch,limit=2)
            self.assertFalse(s["complete"])
            self.assertEqual(s["completed_run_ids"],[7,8])
            self.assertEqual(s["pending_run_ids"],[9])
            s=checkpoint_collect(out,"a/b",[7,8,9],fetch,resume=True)
            self.assertTrue(s["complete"])
            self.assertEqual(s["jobs"],3)
            self.assertEqual(calls,[7,8,9])
            checkpoint_collect(out,"a/b",[7,8,9],fetch,resume=True)
            self.assertEqual(calls,[7,8,9])

    def test_checkpoint_identity(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"out"
            fetch=lambda r,p:{"total_count":0,"jobs":[]}
            checkpoint_collect(out,"a/b",[7],fetch)
            for repo,ids in [("x/y",[7]),("a/b",[8])]:
                with self.assertRaises(ValueError):
                    checkpoint_collect(out,repo,ids,fetch,resume=True)

    def test_checkpoint_zero_jobs(self):
        with tempfile.TemporaryDirectory() as t:
            s=checkpoint_collect(Path(t)/"out","a/b",[7],lambda r,p:{"total_count":0,"jobs":[]})
            self.assertTrue(s["complete"])
            self.assertEqual(s["completed_runs"],1)
            self.assertEqual(s["jobs"],0)

    def test_checkpoint_failed_retry(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"out"
            body=io.BytesIO(b"rate limit")
            def fetch(r,p):
                if r==8:
                    raise HTTPError("https://api.github.com",403,"Forbidden",{},body)
                return {"total_count":1,"jobs":[job(jid=r,rid=r)]}
            s=checkpoint_collect(out,"a/b",[7,8,9],fetch)
            self.assertTrue(body.closed)
            self.assertEqual(s["completed_run_ids"],[7])
            self.assertEqual(s["failed_runs"][0]["run_id"],8)
            self.assertEqual(s["pending_run_ids"],[9])
            s=checkpoint_collect(out,"a/b",[7,8,9],lambda r,p:{"total_count":1,"jobs":[job(jid=r,rid=r)]},resume=True)
            self.assertTrue(s["complete"])
            self.assertEqual(s["jobs"],3)

    def test_checkpoint_atomic_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            def fetch(r,p):
                return {"total_count":1,"jobs":[job(rid=r)]} if r==7 else {"total_count":2,"jobs":[job(2,rid=r),job(1,rid=r)]}
            s=checkpoint_collect(Path(t)/"out","a/b",[7,8],fetch)
            self.assertEqual(s["jobs"],1)
            self.assertEqual(s["completed_run_ids"],[7])
            self.assertEqual(s["failed_runs"][0]["run_id"],8)

    def test_checkpoint_interrupt_and_resume(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"out"
            def fetch(r,p):
                if r==8:
                    raise KeyboardInterrupt()
                return {"total_count":1,"jobs":[job(jid=r,rid=r)]}
            with self.assertRaises(KeyboardInterrupt):
                checkpoint_collect(out,"a/b",[7,8],fetch)
            calls=[]
            def retry(r,p):
                calls.append(r)
                return {"total_count":1,"jobs":[job(jid=r,rid=r)]}
            s=checkpoint_collect(out,"a/b",[7,8],retry,resume=True)
            self.assertEqual(calls,[8])
            self.assertTrue(s["complete"])

    def test_checkpoint_resume_missing(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):
                checkpoint_collect(Path(t)/"out","a/b",[7],lambda r,p:None,resume=True)

    def test_checkpoint_invalid_batch(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):
                checkpoint_collect(Path(t)/"out","a/b",[7],lambda r,p:None,limit=0)


if __name__ == "__main__":
    unittest.main()
