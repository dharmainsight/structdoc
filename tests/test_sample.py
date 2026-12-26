import unittest
from collections import Counter
from build_sample import build


class SampleTest(unittest.TestCase):
    def test_multilingual_map(self):
        bundle = build()
        terms = bundle["terms"]
        rows = terms["rows"]
        self.assertGreaterEqual(len(rows), 135)
        self.assertEqual(Counter(k for _, _, k in terms["edges"]),
                         {"cause": 21, "parent_part_of": 149, "subject_object": 8, "index": 40})
        self.assertEqual(rows[terms["pins"][0]][0], "八正道")
        self.assertEqual({rows[b][0] for a, b, k in terms["edges"]
                          if rows[a][0] == "正思惟" and k == "parent_part_of"},
                         {"離欲", "無瞋", "無害"})
        self.assertNotIn("__MAP_DATA__", bundle["native"])
        self.assertIn("十二因縁", [row[0] for row in rows])
        self.assertTrue("十二因縁" in bundle["native"] or
                        r"\u5341\u4e8c\u56e0\u7e01" in bundle["native"])
        ids = {row[0]: i for i, row in enumerate(rows)}
        self.assertIn([ids["安那般那念"], ids["入出息"], "subject_object"], terms["edges"])
        self.assertIn([ids["安那般那念"], ids["四念処"], "cause"], terms["edges"])
        for group, factors, source in [
            ("四預流支", "親近善士 聴聞正法 如理作意 法随法行", "SN55_5"),
            ("四不壊浄", "仏不壊浄 法不壊浄 僧不壊浄 戒不壊浄", "SN55_1"),
            ("身念処", "安那般那念 行住坐臥 正知 不浄観 四界分別観 九墓地観", None),
            ("心念処", "有貪心・離貪心 有瞋心・離瞋心 有痴心・離痴心 収縮心・散乱心 "
                     "広大心・非広大心 有上心・無上心 定心・不定心 解脱心・未解脱心", None),
            ("六内外処", "眼・色 耳・声 鼻・香 舌・味 身・触 意・法", None),
            ("正命", "邪命遠離 正命具足", None),
            ("四正勤", "律儀断 断断 修断 随護断", None),
        ]:
            parent = ids[group]
            children = [b for a, b, k in terms["edges"] if a == parent and k == "parent_part_of"]
            self.assertCountEqual([rows[b][0] for b in children], factors.split())
            for child in children:
                self.assertTrue(all(rows[child][1:9]))
                if source:
                    record = terms["evidence"][f"{parent}:{child}:parent_part_of"]
                    self.assertEqual(record["sources"], [source])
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
