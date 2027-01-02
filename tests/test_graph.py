from pathlib import Path
import tempfile
import unittest

from structdoc import DocumentError, Workspace
from structdoc.graph import load_map_data, render_map


class TestGraph(unittest.TestCase):
    def setUp(self):
        self.w = Workspace(Path(__file__).resolve().parents[1] / "demo")

    def test_relation_legend(self):
        related = self.w.graph("relations.yaml", "因果", family="index")
        self.assertTrue({"時間的先行", "相関", "含意"}.issubset(related["distance"]))
        self.assertFalse(related["truncated"])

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
