import unittest
from itertools import combinations
from pathlib import Path

from structdoc import DocumentError, Workspace
from structdoc.graph import FAMILIES, load_graph


class FourRelations(unittest.TestCase):
    def setUp(self):
        self.w = Workspace(Path(__file__).resolve().parents[1] / "demo")

    def test_classes_and_cycles(self):
        self.assertEqual(set(FAMILIES), {"causal", "hierarchy", "subject", "index"})
        for filename in ["dhamma.yaml", "bodhipakkhiya/terms.yaml"]:
            nodes, edges, _ = load_graph(self.w.load(filename), include_evidence=True)
            self.assertFalse(set(nodes) & set("信 精進 念 定 慧 意欲による集中 精進による集中 心による集中 吟味による集中 努力の実践".split()))
            triples = {(e["from"], e["type"], e["to"]): e for e in edges}
            self.assertEqual(len(triples), len(edges))
            for a, b in zip(["四聖諦","道諦","八正道","正見"], ["道諦","八正道","正見","四聖諦"]):
                self.assertIn((a,"parent_part_of",b), triples)
            self.assertNotIn(("正見","subject_object","四聖諦"), triples)
            self.assertIn(("法念処","subject_object","四聖諦"), triples)
            self.assertEqual(triples["法念処","subject_object","四聖諦"]["evidence"]["sources"], ["MN10","DN22"])
            self.assertTrue(all(a != b for a, _, b in triples))

    def test_both_examples_share_the_same_relations(self):
        self.assertEqual(load_graph(self.w.load("dhamma.yaml"), include_evidence=True)[:2],
                         load_graph(self.w.load("bodhipakkhiya/terms.yaml"), include_evidence=True)[:2])

    def test_wisdom_index_and_objects(self):
        peers = {"慧根", "慧力", "正見", "択法覚支"}
        _, edges, _ = load_graph(self.w.load("dhamma.yaml"))
        pairs = [frozenset((e["from"], e["to"])) for e in edges
                 if e["type"] == "index" and e["from"] in peers and e["to"] in peers]
        self.assertCountEqual(pairs, map(frozenset, combinations(peers, 2)))
        for e in edges:
            if e["type"] == "subject_object" and "四聖諦" in (e["from"], e["to"]):
                self.assertFalse(peers & {e["from"], e["to"]})

    def test_faculties_and_powers(self):
        children = {"信": ["四不壊浄"], "精進": ["四正勤"], "念": ["四念処"],
                    "定": ["初禅", "第二禅", "第三禅", "第四禅"], "慧": ["四聖諦"]}
        _, edges, _ = load_graph(self.w.load("dhamma.yaml"), include_evidence=True)
        for suffix, source in [("根", "SN48_8"), ("力", "AN5_15")]:
            for stem, targets in children.items():
                parent = stem + suffix
                links = [e for e in edges if e["from"] == parent and e["type"] == "parent_part_of"]
                self.assertCountEqual([e["to"] for e in links], targets, parent)
                for edge in links:
                    self.assertIn(source, edge["evidence"]["sources"])

    def test_nidanas(self):
        names = "無明 行 識 名色 六処 触 受 愛（渇愛） 取 有 生 老死".split()
        expected = set(zip(names,names[1:])) | {("名色","識")}
        data = self.w.load("bodhipakkhiya/terms.yaml")
        _, edges, _ = load_graph(data, include_evidence=True)
        actual = {(e["from"],e["to"]) for e in edges if e["type"] == "cause"
                  and e["from"] in names and e["to"] in names and e.get("evidence")}
        self.assertEqual(actual, expected)
        for name in ["識", "名色"]:
            result = self.w.graph("bodhipakkhiya/terms.yaml", name, family="causal")
            self.assertEqual(len(result["edges"]), 3)

    def test_index_is_symmetric_and_does_not_create_parents(self):
        peers = set("勤神足 精進根 精進力 精進覚支 正精進 四正勤".split())
        for name in peers:
            info = self.w.graph("dhamma.yaml", name, family="index")
            self.assertEqual(set(info["distance"]), peers)
        for name, parent in zip(["勤神足","精進根","精進力","精進覚支"],["四神足","五根","五力","七覚支"]):
            info = self.w.graph("dhamma.yaml", name, family="hierarchy")
            children = {"四正勤"} if name in {"精進根", "精進力"} else set()
            self.assertEqual(set(info["distance"]), {parent, name} | children)
        with self.assertRaises(DocumentError):
            self.w.graph("dhamma.yaml", "正見", family="analysis")
