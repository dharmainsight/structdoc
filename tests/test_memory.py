import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from structdoc import DocumentError, Memory, Workspace
from structdoc.cli import main
from structdoc.memory import Ledger

TEMPLATE = Path(__file__).resolve().parents[1] / "demo" / "memory-template.yaml"


class TestMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copy(TEMPLATE, self.root / "memory.yaml")
        self.file = "memory.yaml"
        self.ws = Workspace(self.root)
        self.memory = Memory(self.ws)
        self.n = 0

    def source(self, name=None):
        self.n += 1
        name = name or f"E{self.n}"
        if not (self.root / "evidence.md").exists():
            (self.root / "evidence.md").write_text("", encoding="utf-8")
        with (self.root / "evidence.md").open("a", encoding="utf-8") as out:
            out.write(f"# {name}\n\nEvidence {self.n}\n\n")
        return [{"file": "evidence.md", "selector": [name]}]

    def add(self, event):
        preview = self.memory.preview(self.file, event)
        return self.memory.apply(self.file, event, preview["version"], preview["new_version"])

    def observation(self, scope="demo", chat=None, summary="Preview before apply", sources=None):
        self.n += 1
        return {"id": f"obs-{self.n}", "kind": "observation", "scope": scope,
                "chat": chat or f"chat-{self.n}", "faculty": "effort", "topic": "safe-update",
                "content": {"summary": summary}, "sources": self.source() if sources is None else sources,
                "facets": {"body": "Observed change"}, "effort": "prevent",
                "resources": {"focus": "selected document"}}

    def evaluation(self, cid, scope="demo", passed=True, case=None, supersedes=None, sources=None, cost=None):
        self.n += 1
        row = {"id": f"eval-{self.n}", "kind": "evaluation", "scope": scope, "claim": cid,
               "case": case or f"case-{self.n}", "passed": passed, "required_complete": passed,
               "sources": self.source() if sources is None else sources}
        if supersedes:
            row["supersedes"] = supersedes
        if cost:
            row["metrics"] = cost
        return row

    def binding(self, cid, scope="demo"):
        return next(b for b in self.memory.cycle(self.file, scope)["bindings"] if b["id"] == cid)

    def activate(self, scope="demo"):
        a = self.add(self.observation(scope))["claim"]
        self.assertEqual(self.add(self.observation(scope))["claim"], a)
        self.add(self.evaluation(a, scope))
        self.add(self.evaluation(a, scope))
        self.assertEqual(self.binding(a, scope)["status"], "active")
        return a

    def test_candidate_and_idempotent_append(self):
        e = self.observation()
        p = self.memory.preview(self.file, e)
        raw = (self.root / self.file).read_bytes()
        self.assertEqual(raw, (self.root / self.file).read_bytes())
        result = self.memory.apply(self.file, e, p["version"], p["new_version"])
        cid = result["claim"]
        self.assertEqual(self.binding(cid)["status"], "candidate")
        self.assertEqual(self.memory.recall(self.file, "demo")["memories"], [])
        self.assertFalse(self.add(e)["changed"])
        rows = yaml.safe_load((self.root / self.file).read_text())["records"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.add(self.observation())["claim"], cid)
        self.assertEqual(len([r for r in Ledger(self.ws, self.file).records.values() if r["kind"] == "claim"]), 1)

    def test_independence_of_chat_source_case(self):
        e = self.observation()
        cid = self.add(e)["claim"]
        self.add(self.observation(chat=e["chat"]))
        self.add(self.observation(sources=e["sources"]))
        self.assertEqual(self.binding(cid)["support"], 1)
        self.add(self.observation())
        self.assertEqual(self.binding(cid)["support"], 2)
        first = self.evaluation(cid)
        self.add(first)
        self.add(self.evaluation(cid, sources=first["sources"]))
        self.assertEqual(self.binding(cid)["passed"], 1)
        self.assertEqual(self.binding(cid)["status"], "suspended")
        with self.assertRaises(DocumentError):
            self.add(self.evaluation(cid, case=first["case"]))
        self.assertEqual(self.memory.recall(self.file, "demo")["memories"], [])

    def test_ancestor_and_child_source_overlap(self):
        source = self.source()
        cid = self.add(self.observation(sources=[{"file": "evidence.md", "selector": []}]))["claim"]
        self.add(self.observation(sources=source))
        self.assertEqual(self.binding(cid)["support"], 1)

    def test_parent_cannot_reuse_child_evaluation(self):
        cid = self.activate("demo/a")
        self.activate("demo/b")
        child_eval = next(row for row in Ledger(self.ws, self.file).records.values()
                          if row["kind"] == "evaluation" and row["scope"] == "demo/a")
        self.add(self.evaluation(cid, sources=child_eval["sources"]))
        self.add(self.evaluation(cid))
        self.assertEqual(self.binding(cid)["status"], "suspended")
        self.assertEqual(self.binding(cid)["passed"], 1)

    def test_recursive_abstraction_and_recall(self):
        cid = self.activate("demo/a/x")
        self.assertEqual(self.binding(cid, "demo/a")["status"], "candidate")
        self.assertIn("scope_breadth", self.binding(cid, "demo/a")["reasons"])
        self.assertEqual(self.activate("demo/a/y"), cid)
        self.add(self.evaluation(cid, "demo/a"))
        self.add(self.evaluation(cid, "demo/a"))
        self.assertEqual(self.binding(cid, "demo/a")["status"], "active")
        self.assertEqual(self.activate("demo/b"), cid)
        self.add(self.evaluation(cid))
        self.add(self.evaluation(cid))
        self.assertEqual(self.binding(cid)["status"], "active")
        r = self.memory.recall(self.file, "demo/other", "safe-update")
        self.assertEqual([x["id"] for x in r["memories"]], [cid])
        self.assertEqual(r["memories"][0]["scope"], "demo")
        self.assertEqual(len(r["governance"]), 8)
        details = self.memory.inspect(self.file, cid, "demo")
        self.assertEqual(details["bindings"][0]["derived_from_scopes"], ["demo/a", "demo/b"])
        self.assertEqual(len([x for x in details["events"] if x["kind"] == "observation"]), 6)
        html = self.memory.map(self.file)
        self.assertIn(cid, html)
        self.assertIn("safe-update", html)
        self.assertNotIn("__MAP_DATA__", html)

    def test_failure_and_explicit_supersession_propagate(self):
        cid = self.activate("demo/a")
        self.activate("demo/b")
        self.add(self.evaluation(cid))
        self.add(self.evaluation(cid))
        failure = self.evaluation(cid, "demo/a", passed=False)
        self.add(failure)
        self.assertEqual(self.binding(cid, "demo/a")["status"], "suspended")
        self.assertEqual(self.binding(cid)["status"], "candidate")
        self.assertEqual(self.memory.recall(self.file, "demo/a")["memories"], [])
        with self.assertRaises(DocumentError):
            self.add(self.evaluation(cid, "demo/a", case=failure["case"], supersedes=failure["id"], sources=[]))
        rerun = self.evaluation(cid, "demo/a", case=failure["case"], supersedes=failure["id"])
        self.add(rerun)
        self.assertEqual(self.binding(cid, "demo/a")["status"], "active")
        self.assertEqual(self.binding(cid)["status"], "active")

    def test_conflict_not_hidden_by_id_query_and_retirement(self):
        cid = self.activate()
        variant = self.add(self.observation(summary="Apply without preview"))["claim"]
        self.assertNotEqual(cid, variant)
        self.assertEqual(self.binding(cid)["status"], "conflict")
        result = self.memory.recall(self.file, "demo", cid)
        self.assertEqual(result["memories"], [])
        self.assertEqual(len(result["blocked"][0]["candidates"]), 2)
        retire = {"id": "decision-1", "kind": "decision", "scope": "demo", "claim": variant,
                  "action": "retire", "reason": "Conflicting rule; validation needed"}
        self.add(retire)
        self.assertEqual(self.binding(cid)["status"], "active")
        self.assertEqual(self.memory.recall(self.file, "demo")["memories"][0]["id"], cid)
        self.add({**retire, "id": "decision-2", "supersedes": "decision-1", "action": "reinstate"})
        self.assertEqual(self.binding(cid)["status"], "conflict")

    def test_source_drift_is_local_and_removes_activation(self):
        first = self.observation()
        cid = self.add(first)["claim"]
        self.add(self.observation())
        self.add(self.evaluation(cid))
        self.add(self.evaluation(cid))
        self.assertEqual(self.binding(cid)["status"], "active")
        self.source("Unrelated")
        self.assertEqual(self.binding(cid)["status"], "active")
        source_file = self.root / "evidence.md"
        source_file.write_bytes(source_file.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.binding(cid)["status"], "active")
        p = self.ws.preview("evidence.md", first["sources"][0]["selector"], "Changed")
        self.ws.apply("evidence.md", first["sources"][0]["selector"], "Changed", p["version"])
        self.assertEqual(self.binding(cid)["status"], "candidate")
        self.assertIn("stale_or_unverified_support", self.binding(cid)["reasons"])
        self.assertFalse(self.memory.recall(self.file, "demo")["memories"])

    def test_cost_regression_and_metrics(self):
        cid = self.add(self.observation())["claim"]
        self.add(self.observation())
        case = self.evaluation(cid, cost={"tokens": 500, "baseline_tokens": 100, "calls": 5, "baseline_calls": 2})
        self.add(case)
        self.add(self.evaluation(cid))
        self.assertIn("cost_regression", self.binding(cid)["reasons"])
        self.assertEqual(self.binding(cid)["status"], "candidate")
        replacement = self.evaluation(cid, case=case["case"], supersedes=case["id"],
                                      cost={"tokens": 50, "baseline_tokens": 100, "calls": 1, "baseline_calls": 2})
        self.add(replacement)
        self.assertEqual(self.binding(cid)["status"], "active")
        self.assertEqual(self.memory.cycle(self.file)["measurements"]["tokens"], {"measured": 50, "baseline": 100, "pairs": 1})

    def test_savings_cannot_mask_an_individual_regression(self):
        cid = self.activate()
        self.add(self.evaluation(cid, cost={"calls": 1, "baseline_calls": 10}))
        self.add(self.evaluation(cid, cost={"calls": 2, "baseline_calls": 1}))
        self.assertIn("cost_regression", self.binding(cid)["reasons"])
        self.assertFalse(self.memory.recall(self.file, "demo")["memories"])

    def test_preview_conflict_for_ledger_or_evidence(self):
        e = self.observation()
        p = self.memory.preview(self.file, e)
        q = self.ws.preview("evidence.md", e["sources"][0]["selector"], "Different evidence")
        self.ws.apply("evidence.md", e["sources"][0]["selector"], "Different evidence", q["version"])
        with self.assertRaisesRegex(DocumentError, "VERSION_CONFLICT"):
            self.memory.apply(self.file, e, p["version"], p["new_version"])
        p = self.memory.preview(self.file, e)
        self.add(self.observation())
        with self.assertRaisesRegex(DocumentError, "VERSION_CONFLICT"):
            self.memory.apply(self.file, e, p["version"], p["new_version"])

    def test_guardrails_and_budget(self):
        cid = self.activate()
        e = self.observation(sources=[{"file": "../outside.md", "selector": []}])
        with self.assertRaises((DocumentError, OSError)):
            self.memory.preview(self.file, e)
        with self.assertRaises(DocumentError):
            self.memory.preview(self.file, {**e, "scope": "outside"})
        with self.assertRaises(DocumentError):
            self.memory.recall(self.file, "demo", max_chars=256)
        result = self.memory.recall(self.file, "demo", max_chars=1200)
        self.assertLessEqual(len(json.dumps(result, separators=(",", ":"), ensure_ascii=False)), 1200)
        self.assertEqual(len(result["governance"]), 8)
        self.assertEqual(self.memory.inspect(self.file, cid, limit=1)["truncated"], True)

    def test_preserve_existing_record_comments_and_catch_tampering(self):
        cid = self.add(self.observation())["claim"]
        path = self.root / self.file
        raw = path.read_text()
        path.write_text(raw.replace("kind: claim", "kind: claim # Keep this comment"), encoding="utf-8")
        self.add(self.observation())
        self.assertIn("# Keep this comment", path.read_text())
        path.write_text(path.read_text().replace("Preview before apply", "Apply first"), encoding="utf-8")
        with self.assertRaisesRegex(DocumentError, "Claim content"):
            self.memory.cycle(self.file)

    def test_cli(self):
        event = self.observation()
        path = self.root / "event.json"
        path.write_text(json.dumps(event), encoding="utf-8")
        from io import StringIO
        from contextlib import redirect_stdout
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--root", str(self.root), "memory-preview", self.file, "--event-file", str(path)]), 0)
        preview = json.loads(out.getvalue())
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--root", str(self.root), "memory-apply", self.file, "--event-file", str(path),
                                   "--version", preview["version"], "--expected", preview["new_version"]]), 0)
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--root", str(self.root), "memory-cycle", self.file]), 0)
        self.assertEqual(json.loads(out.getvalue())["counts"], {"candidate": 1})


if __name__ == "__main__":
    unittest.main()
