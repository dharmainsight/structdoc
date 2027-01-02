"""Offline regression checks for the development-only model evaluation."""
import copy
from pathlib import Path
import unittest

from evaluation.self.bench import CASES, score
from evaluation.self.excerpts import focus
from structdoc import DocumentError
from structdoc.core import Document

class TestSelfEvaluation(unittest.TestCase):
    def test_splits_and_support(self):
        ids, headings, queries = set(), {}, set()
        for split, cases in CASES.items():
            for cid, file, title, question, expected, anchor in cases:
                self.assertNotIn(cid, ids)
                self.assertNotIn(question, queries)
                ids.add(cid)
                queries.add(question)
                self.assertEqual(headings.setdefault((file, title), split), split)
                self.assertIn(expected, anchor)
        self.assertEqual(len(ids), 30)

    def test_isolated_table_rows_and_literal_names(self):
        text = "# 設定\r\n\r\n| 項目 | 既定 |\r\n|---|---|\r\n| --size | 12 |\r\n| --root | . |\r\n## 下位\r\n--size"
        doc = Document(Path("sample.md"), text.encode())
        result = focus(doc, ["設定"], "size", "r3")
        self.assertTrue(result["partial"])
        self.assertEqual(result["excerpts"], [{"line": 5, "end": 5, "columns": "| 項目 | 既定 |",
                                              "text": "| --size | 12 |", "symbols": ["--size"]}])
        short = focus(doc, ["設定"], "size", "r3", max_chars=5)
        self.assertTrue(short["truncated"])
        self.assertEqual(short["excerpts"], [])

    def test_ambiguity_and_preserved_example(self):
        doc = Document(Path("sample.md"), b"# H\nsetting\n\n```sh\ntool --go\n```\n# H\nother\n")
        with self.assertRaises(DocumentError):
            focus(doc, ["H"], "setting", "r2")
        row, = focus(doc, ["H"], "setting", "r2", occurrence=1)["excerpts"]
        self.assertTrue(row["text"].endswith("tool --go\n```"))

    def test_score_rejects_missing_evidence_reuse_and_count_errors(self):
        # Synthetic records test the scorer only. No model or external service needed.
        split = "train"
        inputs = [{"id": c[0], "question": c[3], "context": c[5]} for c in CASES[split]]
        outputs = [dict(id=c[0], session=c[0], answer=c[4], input=20, output=1, total=21,
                        ids=[1], capped=False, meter={"usedInputTokens": 19, "usedOutputTokens": 2})
                   for c in CASES[split]]
        inputs[0]["context"] = ""
        self.assertEqual(score(inputs, outputs, split)["pass"], len(inputs) - 1)
        for bad in ({"total": 0}, {"session": outputs[0]["session"]}, {"ids": []}):
            changed = copy.deepcopy(outputs)
            changed[1].update(bad)
            with self.assertRaises(ValueError):
                score(inputs, changed, split)
