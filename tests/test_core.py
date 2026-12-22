import tempfile
import unittest
from pathlib import Path
from structdoc import Workspace, DocumentError


class TestCore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.w = Workspace(self.root)
    def tearDown(self):
        self.tmp.cleanup()
    def file(self,name,body):
        p=self.root/name
        p.write_bytes(body.encode())
        return p
    def apply(self,name,selector,content,**kwargs):
        p=self.w.preview(name,selector,content,**kwargs)
        self.assertTrue(p["changed"])
        return self.w.apply(name,selector,content,p["version"],**kwargs)

    def test_markdown_depth_and_duplicate_edit(self):
        p=self.file("doc.md","# Doc\n\n## A\n\n### Same\n\nfirst\n\n#### Child\n\nkeep\n\n### Same\nsecond\n\n## B\n\nother\n")
        index=self.w.index("doc.md",["Doc"],1)
        self.assertEqual([x["label"] for x in index["nodes"][0]["children"]],["A","B"])
        r=self.w.read("doc.md",["Doc","A","Same"])
        self.assertEqual(r["match_count"],2)
        self.assertNotIn("keep",r["nodes"][0]["content"])
        deeper=self.w.read("doc.md",["Doc","A","Same"],1)
        self.assertIn("keep",deeper["nodes"][0]["children"][0]["content"])
        self.assertEqual(self.apply("doc.md",["Doc","A","Same"],"updated")["match_count"],2)
        self.assertEqual(p.read_text().count("updated"),2)
        self.assertIn("#### Child\n\nkeep",p.read_text())
        self.assertTrue(p.read_text().endswith("## B\n\nother\n"))

    def test_markdown_fences_and_setext(self):
        self.file("doc.md","---\nstatus: draft\n---\n\nTitle\n=====\n\n```md\n# fake\n```\n\n> # quote\n\n## Real\nX")
        r=self.w.index("doc.md",depth=-1)
        self.assertEqual(r["nodes"][0]["children"][0]["label"],"Title")
        self.assertEqual(r["nodes"][0]["children"][0]["children"][0]["label"],"Real")
        with self.assertRaises(DocumentError):
            self.w.preview("doc.md",["Title","Real"],"## New")

    def test_occurrence_and_conflict(self):
        p=self.file("doc.md","# A\na\n# A\nb\n")
        prev=self.w.preview("doc.md",["A"],"c",occurrence=2)
        p.write_text("# A\na\n# A\nchanged\n")
        with self.assertRaisesRegex(DocumentError,"VERSION_CONFLICT"):
            self.w.apply("doc.md",["A"],"c",prev["version"],occurrence=2)
        self.apply("doc.md",["A"],"only",occurrence=2)
        self.assertIn("# A\na\n",p.read_text())
        self.assertIn("only",p.read_text())

    def test_yaml_scalar_preserves_comments_crlf(self):
        p=self.file("c.yaml","system:\r\n  auth:\r\n    enabled: true  # keep\r\n  db: localhost\r\n")
        r=self.w.read("c.yaml",["system","auth"],1)
        self.assertEqual(r["nodes"][0]["children"][0]["content"],"true")
        self.apply("c.yaml",["system","auth","enabled"],"false")
        self.assertEqual(p.read_bytes(),b"system:\r\n  auth:\r\n    enabled: false  # keep\r\n  db: localhost\r\n")

    def test_yaml_subtree_and_sequence(self):
        p=self.file("c.yaml","system:\n  auth:\n    enabled: true\n    methods: [a, b]\n  db: localhost\n")
        self.apply("c.yaml",["system","auth"],"enabled: false\nmethods:\n  - token")
        self.assertTrue(p.read_text().endswith("  db: localhost\n"))
        self.apply("c.yaml",["system","auth","methods",0],"oauth")
        self.assertIn("- oauth",p.read_text())
        self.assertEqual(self.w.read("c.yaml",["system","auth","methods"],1)["nodes"][0]["children"][0]["content"],"oauth")

    def test_yaml_inline_and_null(self):
        p=self.file("c.yaml","a: 1\nb:\nc: [one, two]\n")
        self.apply("c.yaml",["a"],"x: 2\ny: yes")
        self.apply("c.yaml",["b"],"false")
        self.apply("c.yaml",["c",0],"{name: hi}")
        self.assertIn("b: false",p.read_text())
        self.assertIn("name: hi",p.read_text())

    def test_yaml_source_and_markdown_ui(self):
        self.file("c.yaml","a:\n  b: true\n  c: [x,y]\nother: 1\n")
        src=self.w.read("c.yaml",["a"],-1,source=True)["nodes"][0]["content"]
        self.assertEqual(src,"b: true\nc: [x,y]")
        self.assertFalse(self.w.preview("c.yaml",["a"],src)["changed"])
        self.file("doc.md","# A\n\n**hello**\n\n<script>alert(1)</script>\n")
        self.assertIn("<strong>hello</strong>",self.w.read("doc.md",["A"],render=True)["nodes"][0]["html"])
        self.assertNotIn("<script>",self.w.read("doc.md",["A"],render=True)["nodes"][0]["html"])

    def test_yaml_refuse_duplicate_and_alias(self):
        self.file("bad.yaml","a: 1\na: 2\n")
        self.file("alias.yaml","a: &x 1\nb: *x\n")
        for f in ["bad.yaml","alias.yaml"]:
            with self.assertRaises(DocumentError):
                self.w.index(f)

    def test_search_and_budgets(self):
        self.file("a.md","# Doc\n\n## Auth\n\nhello world\n")
        self.file("b.yaml","auth:\n  message: hello again\n")
        results=self.w.search("hello",regex=False)
        self.assertEqual(len(results["matches"]),2)
        self.assertEqual(len(self.w.search("hell.*",regex=True,scope="content")["matches"]),2)
        self.assertTrue(self.w.read("a.md",["Doc","Auth"],max_chars=3)["truncated"])
        self.assertTrue(self.w.index("a.md",depth=-1,max_nodes=1)["truncated"])

    def test_escape_and_invalid_selection(self):
        self.file("a.md","# A\n")
        with self.assertRaises(DocumentError):
            self.w.index("../a.md")
        with self.assertRaises(DocumentError):
            self.w.read("a.md",["not found"])
        self.assertFalse(self.w.preview("a.md",["A"],"")["changed"])


if __name__=="__main__":
    unittest.main()
