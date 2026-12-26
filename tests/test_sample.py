import unittest
from build_sample import build


class SampleTest(unittest.TestCase):
    def test_multilingual_map(self):
        bundle = build()
        terms = bundle["terms"]
        rows = terms["rows"]
        self.assertGreaterEqual(len(rows), 135)
        self.assertGreaterEqual(len(terms["edges"]), 201)
        self.assertEqual(rows[terms["pins"][0]][0], "八正道")
        self.assertEqual({rows[b][0] for a, b, k in terms["edges"]
                          if rows[a][0] == "正思惟" and k == "parent_part_of"},
                         {"離欲", "無瞋", "無害"})
        self.assertNotIn("__MAP_DATA__", bundle["native"])
        self.assertIn("十二因縁", [row[0] for row in rows])
        self.assertTrue("十二因縁" in bundle["native"] or
                        r"\u5341\u4e8c\u56e0\u7e01" in bundle["native"])
