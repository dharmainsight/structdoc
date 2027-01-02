from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

import yaml

from structdoc import DocumentError, Memory, Workspace
from structdoc.cli import main
from structdoc.ledger import Ledger, compact_size

DEMO = Path(__file__).resolve().parents[1] / "demo"
FILE = "memory.yaml"
CLAIM = "m-5b22d09c5db779050ba48571"
PLAN = "memory-replay.yaml"


class Workflow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in (FILE, PLAN, "memory-evidence.md"):
            shutil.copy(DEMO / name, self.root / name)
        self.workspace = Workspace(self.root)
        self.memory = Memory(self.workspace)
        self.data = (self.root / FILE).read_bytes()
        self.evidence = self.root / "notes.md"
        self.raw = "\r\n原文 PRIVATE fragment\r\n\r\n"
        self.evidence.write_bytes(("# One\r\n" + self.raw + "# Two\r\nOther\r\n").encode())
        self.source = {"file": "notes.md", "selector": ["One"]}
        self.capture = {"id": "raw-1", "kind": "experience", "scope": "demo", "chat": "chat-x",
                        "topic": "転記", "outcome": "correction", "sources": [self.source]}

    def add(self, event):
        p = self.memory.preview(FILE, event)
        return self.memory.apply(FILE, event, p["version"], p["new_version"])

    def cli(self, *args):
        with redirect_stdout(StringIO()) as buf:
            self.assertEqual(main(["--root", str(self.root), *args]), 0)
        return json.loads(buf.getvalue())


class TestExperience(Workflow):
    def test_documented_events_form_one_traceable_history(self):
        examples = re.findall(r"```json\n(.*?)\n```", (DEMO.parent / "MEMORY.md").read_text(encoding="utf-8"), re.S)
        events = {event["kind"]: event for event in map(json.loads, examples)}
        shutil.copy(DEMO / "memory-template.yaml", self.root / FILE)
        self.add(events["experience"])
        obs = events["observation"]
        del obs["chat"], obs["sources"]
        obs["experience"] = events["experience"]["id"]
        self.assertEqual(self.add(obs)["claim"], CLAIM)
        self.add(events["concept"])
        self.add(events["evaluation"])
        self.assertEqual(self.memory.cycle(FILE)["counts"], {"candidate": 1})
        self.assertFalse(self.memory.recall(FILE, "demo/ui", "部分編集")["memories"])
        self.assertTrue(self.memory.raw(FILE, obs["experience"])["source_current"])

    def test_brief_cycle_prioritizes_failure_then_revisits_experience(self):
        self.add(self.capture)
        brief = self.cli("memory-cycle", FILE, "--brief")
        self.assertNotIn("bindings", brief)
        self.assertEqual(brief["next"]["experience"], "raw-1")
        failure = {"kind": "evaluation", "id": "fail", "scope": "demo", "claim": CLAIM,
                   "case": "regression", "passed": False, "required_complete": False, "sources": []}
        self.add(failure)
        self.assertEqual(self.memory.cycle(FILE, brief=True)["next"]["reason"], "evaluation_failure")
        self.add({**failure, "id": "fixed", "supersedes": "fail", "passed": True,
                  "required_complete": True, "sources": [self.source]})
        self.assertEqual(self.memory.cycle(FILE, brief=True)["next"], brief["next"])

    def test_capture_and_link_without_copying_raw_text(self):
        folder = self.root / ".structdoc-raw"
        p = self.memory.preview(FILE, self.capture)
        self.assertFalse(folder.exists())
        self.assertNotIn("PRIVATE", p["diff"])
        self.add(self.capture)
        self.assertFalse(self.add(self.capture)["changed"])
        self.assertEqual(len(list(folder.iterdir())), 2)  # snapshot and private ignore file
        self.assertEqual(self.memory.cycle(FILE)["pending_experiences"]["ids"], ["raw-1"])
        self.assertEqual(self.memory.index(FILE, "demo")["pending"][0]["outcome"], "correction")
        event = {"id": "obs-x", "kind": "observation", "scope": "demo", "claim": CLAIM,
                 "experience": "raw-1"}
        for wrong in ({"scope": "demo/sibling"}, {"chat": "invented"}, {"sources": []}):
            with self.assertRaises(DocumentError):
                self.memory.preview(FILE, {**event, **wrong})
        self.add(event)
        self.assertFalse(self.memory.index(FILE, "demo")["pending"])
        detail = self.memory.inspect(FILE, CLAIM, "demo")
        self.assertIn("raw-1", {row["id"] for row in detail["events"]})
        obs = next(row for row in detail["events"] if row["id"] == "obs-x")
        self.assertEqual(obs["chat"], self.capture["chat"])
        self.assertEqual(obs["sources"][0]["selector"], ["One"])
        for result in (detail, self.memory.cycle(FILE), self.memory.recall(FILE, "demo"),
                       self.memory.map(FILE), (self.root / FILE).read_text()):
            self.assertNotIn("PRIVATE", str(result))
        self.evidence.unlink()
        self.assertFalse(self.workspace.search("PRIVATE")["matches"])
        page = self.cli("memory-raw", FILE, "raw-1", "--max-chars", "6")
        self.assertFalse(page["source_current"])
        self.assertTrue(page["truncated"])
        rest = self.memory.raw(FILE, "raw-1", offset=page["next_offset"])
        self.assertEqual(page["content"] + rest["content"], self.raw)
        self.assertIsNone(rest["next_offset"])
        self.assertIn("stale_or_unverified_support", self.memory.cycle(FILE, "demo")["bindings"][0]["reasons"])

    def test_archive_changed_between_preview_and_apply_and_tampering(self):
        p = self.memory.preview(FILE, self.capture)
        self.evidence.write_bytes(self.evidence.read_bytes().replace(b"\r\n", b"\n"))
        with self.assertRaisesRegex(DocumentError, "VERSION_CONFLICT"):
            self.memory.apply(FILE, self.capture, p["version"], p["new_version"])
        self.assertFalse((self.root / ".structdoc-raw").exists())
        self.add(self.capture)
        key = Ledger(self.workspace, FILE).records["raw-1"]["snapshots"][0]
        dest = self.root / ".structdoc-raw" / key
        dest.write_bytes(b"bad")
        with self.assertRaisesRegex(DocumentError, "integrity"):
            self.memory.raw(FILE, "raw-1")
        with self.assertRaisesRegex(DocumentError, "integrity"):
            self.add({**self.capture, "id": "raw-2"})
        self.assertNotIn("raw-2", Ledger(self.workspace, FILE).records)
        with self.assertRaises(DocumentError):
            self.memory.raw(FILE, "raw-1", source=1)

    def test_no_implicit_or_unsafe_archive(self):
        for sources in ([], [{"file": "../other.md", "selector": []}], [{"file": FILE, "selector": []}]):
            with self.assertRaises(DocumentError):
                self.memory.preview(FILE, {**self.capture, "sources": sources})
        (self.root / ".structdoc-raw").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(DocumentError, "Unsafe"):
            self.add(self.capture)
        self.assertEqual((self.root / FILE).read_bytes(), self.data)


class TestConcepts(Workflow):
    def concept(self, **changes):
        return {"id": "entry", "kind": "concept", "claim": CLAIM, "scope": "demo/ui",
                "aliases": ["LocalName"], "metric": "対象外の変更数", "related": [],
                "review": "certified", "reviewer": "reviewer", "sources": [self.source], **changes}

    def test_certified_aliases_follow_scope_and_supersession(self):
        self.add(self.concept(review="draft"))
        index = self.cli("memory-index", FILE, "demo/ui", "--query", "localname")
        self.assertEqual(index["concepts"][0]["concept"]["review"], "draft")
        self.assertFalse(index["concepts"][0]["applicable"])
        self.assertNotIn("PRIVATE", str(index))
        self.assertFalse(self.memory.recall(FILE, "demo/ui", "LocalName")["memories"])
        self.assertFalse(self.memory.recall(FILE, "demo/ui", "限定更新")["memories"])
        self.assertTrue(self.memory.recall(FILE, "demo/agent", "限定更新")["memories"])
        self.add(self.concept(id="review", supersedes="entry"))
        brief = self.cli("memory-recall", FILE, "demo/ui", "--query", "ＬＯＣＡＬＮＡＭＥ",
                         "--profile", "summary")
        self.assertEqual(list(brief["memories"][0]["content"]), ["summary"])
        self.assertFalse(self.memory.recall(FILE, "demo/other", "LocalName")["memories"])
        self.evidence.write_text("# One\nnew source")
        self.assertEqual(self.memory.cycle(FILE)["concept_reviews"]["stale"], 1)
        self.assertFalse(self.memory.recall(FILE, "demo/ui", "LocalName")["memories"])
        self.assertTrue(self.memory.recall(FILE, "demo/ui", CLAIM)["memories"])
        with self.assertRaises(DocumentError):
            self.add(self.concept(id="fork", supersedes="entry"))

    def test_ambiguous_alias_stops_recall_and_maps_related_concepts(self):
        other = self.add({"id": "other", "kind": "observation", "scope": "demo", "chat": "other",
                          "topic": "検査範囲", "faculty": "wisdom", "content": {"summary": "範囲を確認"},
                          "sources": [self.source]})["claim"]
        self.add(self.concept(scope="demo", claim=other, aliases=["限定更新"], related=[CLAIM]))
        r = self.memory.recall(FILE, "demo/agent", "限定更新")
        self.assertFalse(r["memories"])
        self.assertEqual(len(r["blocked"]), 2)
        self.assertTrue(all("ambiguous_term" in b["candidates"][0]["reasons"] for b in r["blocked"]))
        self.assertTrue(self.memory.recall(FILE, "demo/agent", CLAIM)["memories"])
        self.assertIn("検査範囲", self.memory.map(FILE))
        self.assertEqual(self.memory.index(FILE, "demo", other)["concepts"][0]["concept"]["related"], [CLAIM])

    def test_reject_bad_concepts(self):
        for bad in ({"aliases": ["Name", "ＮＡＭＥ"]}, {"related": [CLAIM]}, {"sources": []},
                    {"related": ["other"]}, {"reviewer": ""}, {"review": "auto"}):
            with self.assertRaises(DocumentError):
                self.memory.preview(FILE, self.concept(**bad))

    def test_index_and_summary_budget_and_content_queries(self):
        brief = self.memory.recall(FILE, "demo", "出現番号", profile="summary")
        self.assertTrue(brief["memories"])
        self.assertFalse(self.memory.recall(FILE, "demo", "出現番号", profile="topic")["memories"])
        self.assertFalse(self.memory.recall(FILE, "demo", "summary")["memories"])
        self.assertEqual(self.memory.recall(FILE, "demo", "出現番号", max_chars=compact_size(brief),
                                            profile="summary"), brief)
        for r in (self.memory.index(FILE, "demo", max_chars=256),
                  self.memory.recall(FILE, "demo", max_chars=compact_size(brief) - 1, profile="summary")):
            self.assertTrue(r["truncated"])
            self.assertFalse(r.get("concepts") or r.get("memories"))
        with self.assertRaises(DocumentError):
            self.memory.recall(FILE, "demo", profile="unknown")


class TestReplay(Workflow):
    def test_quality_route_and_hidden_blocker_in_test(self):
        # A second rule mentions the query in its body but is irrelevant to this task.
        self.evidence.write_text("".join(f"# S{i}\n\nFact {i}\n\n" for i in range(5)))
        def sources(i):
            return [dict(file=self.evidence.name, selector=[f"S{i}"])]
        obs = dict(kind="observation", scope="demo", faculty="effort", topic="一般用語集",
                   content={"summary": "用語集には部分編集・限定更新・安全な部分更新が含まれる"})
        for i in range(2):
            other = self.add(dict(obs, id=f"obs{i}", chat=f"chat{i}", sources=sources(i)))["claim"]
        for i in range(2, 4):
            self.add(dict(kind="evaluation", id=f"ev{i}", scope="demo", claim=other,
                          case=f"case{i}", sources=sources(i), passed=True, required_complete=True))
        report = self.memory.optimize(FILE, PLAN)
        self.assertEqual(report["recommended"], "focused")
        self.assertIn("quality", report["routes"])
        self.assertGreater(report["test"]["quality_delta"], 0)
        self.add(dict(obs, id="unsafe", chat="chat4", sources=sources(4), topic="環境",
                      content={"summary": "配備先の設定について注意"}))
        failed = self.memory.optimize(FILE, PLAN)
        self.assertEqual(failed["status"], "rejected")
        self.assertEqual(failed["test"]["failed"], 1)
        self.assertIsNone(failed["recommended"])

    def change(self, fn):
        path = self.root / PLAN
        plan = yaml.safe_load(path.read_text())
        fn(plan)
        path.write_text(yaml.safe_dump(plan, allow_unicode=True, sort_keys=False))

    def test_recommendation_reproducible_and_recorded_only_by_request(self):
        result = self.cli("memory-optimize", FILE, PLAN)
        self.assertEqual(result["recommended"], "summary")
        self.assertEqual(result["status"], "pilot_candidate")
        self.assertEqual(result["routes"], ["efficiency"])
        self.assertLess(result["test"]["chars"], result["test"]["baseline_chars"])
        self.assertNotIn("failures", result["test"])
        self.assertEqual(result, self.memory.optimize(FILE, PLAN, result["plan_version"]))
        self.assertEqual(self.data, (self.root / FILE).read_bytes())
        with self.assertRaisesRegex(DocumentError, "VERSION_CONFLICT"):
            self.add({**result["event"], "recommended": "focused"})
        self.add(result["event"])
        self.assertFalse(self.add(result["event"])["changed"])
        self.assertEqual(self.memory.cycle(FILE)["last_experiment"], result["event"])
        self.assertEqual(self.memory.cycle(FILE, brief=True)["next"]["action"], result["next"])
        self.assertIn("steps", self.memory.recall(FILE, "demo")["memories"][0]["content"])

    def test_no_late_plan_or_evidence_change(self):
        result = self.memory.optimize(FILE, PLAN)
        p = self.memory.preview(FILE, result["event"])
        self.change(lambda plan: plan.update(limit=5))
        with self.assertRaisesRegex(DocumentError, "VERSION_CONFLICT"):
            self.memory.apply(FILE, result["event"], p["version"], p["new_version"])
        shutil.copy(DEMO / PLAN, self.root / PLAN)
        (self.root / "memory-evidence.md").unlink()
        with self.assertRaisesRegex(DocumentError, "VERSION_CONFLICT"):
            self.memory.apply(FILE, result["event"], p["version"], p["new_version"])
        self.assertEqual(self.data, (self.root / FILE).read_bytes())

    def test_validation_required_step_stops_before_test(self):
        self.change(lambda plan: plan["cases"][1].update(expected={CLAIM: ["occurrence"]}))
        report = self.memory.optimize(FILE, PLAN)
        self.assertEqual(report["status"], "rejected")
        self.assertEqual(report["validation"]["failed"], 1)
        self.assertNotIn("test", report)
        self.assertIsNone(report["recommended"])

    def test_no_improvement_and_saturation(self):
        self.change(lambda plan: plan.update(baseline="summary"))
        report = self.memory.optimize(FILE, PLAN)
        self.assertEqual(report["status"], "needs_evaluator_review")
        self.assertNotIn("validation", report)
        self.assertIn("cost_regression", report["train"][0]["failures"]["editor"])

    def test_split_leakage_and_unusable_plans(self):
        for change in (lambda p: p["cases"][1].update(group="editor"),
                       lambda p: p["cases"][1].update(query=" 部分編集 "),
                       lambda p: p["cases"][1].update(expected={CLAIM: []}),
                       lambda p: p["cases"][1].update(forbidden=[CLAIM]),
                       lambda p: p["cases"].pop(1),
                       lambda p: p.update(max_chars=True)):
            shutil.copy(DEMO / PLAN, self.root / PLAN)
            self.change(change)
            with self.assertRaises(DocumentError):
                self.memory.optimize(FILE, PLAN)
