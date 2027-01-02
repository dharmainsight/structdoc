from pathlib import Path
import tempfile
import unittest

from structdoc import DocumentError, Workspace
from structdoc.core import Document
from structdoc.graph import load_map_data, parse_graph, render_map


class TestGraph(unittest.TestCase):
    def setUp(self):
        self.w = Workspace(Path(__file__).resolve().parents[1] / "demo")

    def test_relation_legend(self):
        related = self.w.graph("relations.yaml", "因果", family="index")
        self.assertTrue({"時間的先行", "相関", "含意"}.issubset(related["distance"]))
        self.assertFalse(related["truncated"])
        definitions = parse_graph(self.w.load("relations.yaml"))[4]
        self.assertTrue({"質料因", "依存", "含意", "類似", "所属"}.issubset(definitions))
        negative = self.w.graph("relations.yaml", "連言", family="否定")
        self.assertEqual(negative["edges"], [{"from": "連言", "type": "否定", "to": "否定論理積"}])

    def test_file_local_relations_as_axes_and_families(self):
        doc = self.w.load("lunar-cycle.yaml")
        _, edges, _, axes, definitions = parse_graph(doc, include_evidence=True)
        self.assertEqual(axes, {"x": "時間的先行", "y": "含意", "z": "類似"})
        self.assertEqual(definitions["含意"]["roles"], ["前件", "後件"])
        self.assertEqual({e["type"] for e in edges}, set(axes.values()))
        self.assertTrue(any(e["type"] == "含意" and "evidence" in e for e in edges))
        result = self.w.graph("lunar-cycle.yaml", "月食", family="含意")
        self.assertCountEqual(result["edges"], [
            {"from": "皆既月食", "type": "含意", "to": "月食"},
            {"from": "月食", "type": "含意", "to": "満月の頃"},
        ])
        for name in ["月食", "日食"]:
            self.assertEqual(self.w.graph("lunar-cycle.yaml", name, family="類似")["edges"], [
                {"from": "月食", "type": "類似", "to": "日食", "directed": False},
            ])
        with self.assertRaisesRegex(DocumentError, "family"):
            self.w.graph("eclipse.yaml", "月食", family="含意")

    def test_parallel_relations_and_safe_display_labels(self):
        source = """schema: structdoc.graph/v2
relations:
  pre: {label: '</script><b>', symbol: '<', roles: [先, 後]}
  near: {directed: false}
axes: {x: -pre, y: near, z: index}
nodes:
  A: {summary: a, pre: ['[[B]]'], near: ['[[B]]'], index: ['[[B]]']}
  B: {summary: b, pre: ['[[A]]']}
"""
        doc = Document(Path("links.yaml"), source.encode())
        _, edges, _, axes = load_map_data(doc)
        self.assertEqual(axes["x"], "-pre")
        self.assertEqual([e["type"] for e in edges], ["pre", "near", "index", "pre"])
        html = render_map(doc)
        self.assertNotIn("</script><b>", html)
        self.assertIn(r'\u003c/script>\u003cb>', html)
        for bad in ("near: ['[[A]]']", "pre: ['[[B]]']", "pre: ['[[C]]']", "typo: []"):
            with self.subTest(bad=bad), self.assertRaises(DocumentError):
                parse_graph(Document(Path("links.yaml"), source.replace("pre: ['[[A]]']", bad).encode()))

    def test_invalid_relation_declarations(self):
        for fields in ("null", "[]", "{cause: {directed: false}}", "{all: {directed: false}}",
                       "{__proto__: {directed: false}}", "{summary: {directed: false}}",
                       "{-pre: {roles: [a, b]}}", "{pre: {}}", "{pre: {roles: [a]}}",
                       "{pre: {roles: [a, b], directed: false}}", "{pre: {directed: 'false'}}",
                       "{pre: {directed: false, other: 1}}", "{pre: {directed: false, symbol: ''}}"):
            source = f"schema: structdoc.graph/v2\nrelations: {fields}\nnodes: {{A: {{summary: a}}}}"
            with self.subTest(fields=fields), self.assertRaises(DocumentError):
                parse_graph(Document(Path("links.yaml"), source.encode()))

    def test_eclipse_example(self):
        result = self.w.graph("eclipse.yaml", "月食")
        self.assertCountEqual(result["edges"], [
            {"from": "地球による遮光", "type": "cause", "to": "月食"},
            {"from": "食の分類", "type": "parent_part_of", "to": "月食"},
            {"from": "観測者", "type": "subject_object", "to": "月食"},
            {"from": "月食", "type": "index", "to": "日食"},
        ])

    def test_axis_presets_are_display_only(self):
        doc = self.w.load("relations.yaml")
        self.assertEqual(load_map_data(doc)[3], {
            "x": ["自然哲学", "論理学"], "y": "parent_part_of", "z": "index",
        })
        self.assertIsNone(load_map_data(self.w.load("workflow.yaml"))[3])
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            path = Path(root) / "axes.yaml"
            source = self.w.load("eclipse.yaml").source
            path.write_text(source + "axes: {x: -index, y: [月食, 日食], z: cause}\n", encoding="utf8")
            self.assertEqual(w.graph(path.name, "月食")["edges"],
                             self.w.graph("eclipse.yaml", "月食")["edges"])
            html = render_map(w.load(path.name))
            self.assertIn('"axes": {"x": "-index", "y": ["月食", "日食"], "z": "cause"}', html)
            self.assertNotIn("__AXES_CSS__", html)
            self.assertIn("function createAxisPicker", html)

    def test_invalid_axis_presets(self):
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            path = Path(root) / "axes.yaml"
            source = self.w.load("eclipse.yaml").source
            for axes in ("null", "[]", "{x: index}", "{x: cause, y: -cause, z: index}",
                         "{x: [月食, 月食], y: index, z: cause}",
                         "{x: [月食, 未定義], y: index, z: cause}",
                         "{x: [月食, 日食], y: [日食, 月食], z: index}",
                         "{x: index, y: true, z: cause}", "{x: index, y: typo, z: cause}"):
                with self.subTest(axes=axes):
                    path.write_text(source + "axes: " + axes + "\n", encoding="utf8")
                    with self.assertRaisesRegex(DocumentError, "axes"):
                        render_map(w.load(path.name))

    def test_locality(self):
        r = self.w.graph("dhamma.yaml", "正思惟")
        self.assertEqual(set(r["distance"]), {"八正道", "正思惟", "離欲", "無瞋", "無害"})
        self.assertEqual(len(r["edges"]), 4)
        self.assertFalse(r["truncated"])
        self.assertNotIn("正語", str(r))
        self.assertNotIn("敵意", str(r))
        for name in ("離欲", "無瞋", "無害"):
            self.assertIn({"from": "正思惟", "type": "parent_part_of", "to": name}, r["edges"])

    def test_cycle_and_filter(self):
        r = self.w.graph("dhamma.yaml", "正見", depth=3, max_nodes=64)
        self.assertIn("四聖諦", r["distance"])
        self.assertEqual(r["distance"]["正見"], 0)
        self.assertEqual(len(r["edges"]), len({tuple(e.values()) for e in r["edges"]}))
        r = self.w.graph("dhamma.yaml", "正見", family="hierarchy")
        self.assertEqual({(e["from"],e["to"]) for e in r["edges"]},
                         {("八正道","正見"), ("正見","四聖諦")})
        self.assertEqual(len(self.w.graph("workflow.yaml", "レビュー待ち")["edges"]), 4)

    def test_limits(self):
        r = self.w.graph("dhamma.yaml", "四聖諦", depth=0, max_chars=0)
        self.assertEqual((r["summary"], r["edges"], r["truncated"]), ("", [], False))
        r = self.w.graph("dhamma.yaml", "八正道", max_nodes=3, max_chars=4)
        self.assertTrue(r["truncated"])
        self.assertEqual(len(r["distance"]), 3)
        self.assertEqual(len(r["summary"]), 4)
        for kw in (dict(depth=-1), dict(depth=True), dict(family="x"), dict(max_nodes=0),
                   dict(max_chars=2001)):
            with self.assertRaises(DocumentError):
                self.w.graph("dhamma.yaml", "正見", **kw)

    def test_invalid_links_and_html_text(self):
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            p = Path(root) / "sample.yaml"
            start = "schema: structdoc.graph/v1\nnodes:\n  A:\n    summary: '</script><script>bad()'\n"
            p.write_text(start, encoding="utf-8")
            html = render_map(w.load(p.name))
            self.assertNotIn("</script><script>bad()", html)
            for bad in ("unknown: []", "state: ['[[absent]]']", "parent_part_of: ['[[A]]']",
                        "condition_support: ['[[A]]', '[[A]]']", "summary: again"):
                p.write_text(start + "    " + bad, encoding="utf-8")
                with self.assertRaises(DocumentError):
                    w.graph(p.name, "A")

    def test_eight_factors(self):
        for n in ("正見", "正思惟", "正語", "正業", "正命", "正精進", "正念", "正定"):
            r = self.w.graph("dhamma.yaml", n)
            self.assertTrue(any(e["type"] != "index" and "八正道" not in e.values()
                                for e in r["edges"]), n)

    def test_shared_targets(self):
        for node, target in [("正念", "四念処"), ("正精進", "四正勤")]:
            r = self.w.graph("dhamma.yaml", node, family="hierarchy")
            self.assertIn({"from": node, "type": "parent_part_of", "to": target}, r["edges"])

    def test_summary_is_data(self):
        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            p = Path(root) / "graph.yaml"
            p.write_text("""schema: structdoc.graph/v1
nodes:
  A:
    summary: alpha
  B:
    summary: do not return this text
    parent_part_of: ['[[A]]']
    sources: [unrelated]
""", encoding="utf-8")
            result = w.graph("graph.yaml", "A", depth=3)
            self.assertEqual(result["distance"], {"A": 0, "B": 1})
            self.assertNotIn("unrelated", str(result))
            self.assertNotIn("do not return", str(result))
