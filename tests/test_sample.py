import unittest
from collections import Counter
from build_sample import build


class SampleTest(unittest.TestCase):
    def test_multilingual_map(self):
        bundle = build()
        terms = bundle["terms"]
        rows = terms["rows"]
        self.assertGreaterEqual(len(rows), 130)
        self.assertEqual(Counter(k for _, _, k in terms["edges"]),
                         {"cause": 21, "parent_part_of": 145, "subject_object": 8, "index": 39})
        self.assertEqual(rows[terms["pins"][0]][0], "八正道")
        self.assertEqual({rows[b][0] for a, b, k in terms["edges"]
                          if rows[a][0] == "正思惟" and k == "parent_part_of"},
                         {"離欲", "無瞋", "無害"})
        self.assertNotIn("__MAP_DATA__", bundle["native"])
        self.assertIn("十二因縁", [row[0] for row in rows])
        self.assertTrue("十二因縁" in bundle["native"] or
                        r"\u5341\u4e8c\u56e0\u7e01" in bundle["native"])
        ids = {row[0]: i for i, row in enumerate(rows)}
        factors = {"仏への確信", "法への確信", "僧への確信", "聖者の愛する戒"}
        parent = ids["四預流支"]
        children = [b for a, b, k in terms["edges"] if a == parent and k == "parent_part_of"]
        self.assertCountEqual([rows[b][0] for b in children], factors)
        for child in children:
            self.assertTrue(all(rows[child][1:9]))
            record = terms["evidence"][f"{parent}:{child}:parent_part_of"]
            self.assertEqual(record["sources"], ["SN55_1"])
            self.assertIn(rows[child][0], record["note"])

        for n, item in enumerate(["五蓋", "五取蘊", "六内外処", "七覚支", "四聖諦"], 1):
            key = f"{ids['法念処']}:{ids[item]}:subject_object"
            record = terms["evidence"][key]
            self.assertEqual(record["sources"], ["MN10", "DN22"])
            self.assertIn(f"第{n}項", record["note"])

    def test_evidence_is_tied_to_one_directed_edge(self):
        import json
        from structdoc import DocumentError, Workspace
        from structdoc.graph import load_graph, render_map
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as root:
            w = Workspace(root)
            p = Path(root) / "sample.yaml"
            data = """schema: structdoc.graph/v1
nodes:
  A: {summary: alpha}
  B: {summary: beta, condition_object: ['[[A]]'], condition_support: ['[[A]]']}
evidence:
"""
            item = "  - {from: A, to: B, type: condition_object, sources: [MN10], note: '</script>証拠'}\n"
            p.write_text(data + item, encoding="utf8")
            doc = w.load(p.name)
            edges = load_graph(doc, include_evidence=True)[1]
            self.assertEqual(edges[0]["evidence"]["sources"], ["MN10"])
            self.assertNotIn("evidence", edges[1])
            self.assertNotIn("証拠", json.dumps(w.graph(p.name, "B"), ensure_ascii=False))
            self.assertNotIn("</script>証拠", render_map(doc))
            for bad in [item * 2, item.replace("from: A", "from: B"),
                        item.replace("condition_object", "path"), item.replace("[MN10]", "[]")]:
                p.write_text(data + bad, encoding="utf8")
                with self.assertRaises(DocumentError):
                    load_graph(w.load(p.name))
