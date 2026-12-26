import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

from structdoc import DocumentError, Workspace
from structdoc.graph import map_data, render_map
from structdoc.web import create_http


def embedded_data(html):
    return json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
                                html, re.S).group(1))


class TestMap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.workspace = Workspace(self.root)

    def load(self, content, name="example.yaml"):
        (self.root / name).write_text(content, encoding="utf-8")
        return self.workspace.load(name)

    def test_tree_paths_are_typed_and_round_trip(self):
        doc = self.load('nodes:\n  "0": [!custom hello, {"a/b": true}]\n  "": null\n')
        sel = ["nodes", "0", 1, "a/b"]
        data = map_data(doc, selector=sel)
        self.assertTrue(data["tree"])
        self.assertEqual(data["title"], "example.yaml")
        self.assertEqual(data["focus"], '["nodes","0",1,"a/b"]')
        self.assertEqual(data["nodes"][data["focus"]]["summary"], "true")
        self.assertEqual(data["source"]['["nodes","0",0]'], "!custom hello")
        self.assertEqual(data["pins"], ["[]"])
        self.assertEqual(len(data["edges"]), len(data["nodes"]) - 1)
        self.assertEqual(set(data["nodes"]), set(data["coords"]))
        for key, path in data["selectors"].items():
            self.assertEqual(json.loads(key), path)
            self.assertEqual(data["nodes"][key]["line"], doc.select(path)[0].line)
            self.assertEqual(len(data["coords"][key]), 4)
        for edge in data["edges"]:
            self.assertEqual(edge["type"], "parent_part_of")
            self.assertEqual(json.loads(edge["from"]), json.loads(edge["to"])[:-1])
        self.assertEqual(map_data(doc, json.dumps(sel)), data)
        self.assertEqual(map_data(doc)["coords"], data["coords"])
        for invalid in ('nodes', 'null', '["nodes",0]', '[true]', '["missing"]'):
            with self.assertRaises(DocumentError):
                map_data(doc, invalid)
        with self.assertRaises(DocumentError):
            map_data(doc, "[]", selector=[])

    def test_all_nodes_with_bounded_collection_previews(self):
        content = "values: [" + ", ".join(str(i) for i in range(350)) + "]\n"
        data = map_data(self.load(content + "message: " + "a" * 6000))
        self.assertEqual(len(data["nodes"]), 353)
        self.assertTrue(data["nodes"]["[]"]["source_truncated"])
        self.assertLess(len(data["source"]["[]"]), 1600)
        self.assertEqual(data["source"]['["message"]'], "a" * 6000)
        self.assertIn('["values",349]', data["coords"])

    def test_document_order_is_not_a_causal_relation(self):
        data = map_data(self.load('a: [first, second]\nb: {}\nc: [third, fourth]'))
        self.assertEqual(data["w_basis"], "document_order")
        self.assertEqual([point[3] for point in data["coords"].values()],
                         [0, -.75, -1, -.5, 0, .75, .5, 1])
        self.assertTrue(all(e["type"] == "parent_part_of" for e in data["edges"]))

    def test_single_scalar_and_empty_collections(self):
        for text in ['"text"', "null", "{}", "[]"]:
            data = map_data(self.load(text))
            self.assertEqual(data["source"], {"[]": text})
            self.assertEqual(data["edges"], [])
            self.assertEqual(data["focus"], "[]")
            self.assertEqual(data["coords"]["[]"][3], 0)

    def test_declared_graph_is_never_reinterpreted_as_tree(self):
        header = "schema: structdoc.graph/v1\nnodes:\n"
        for broken in ["  A: {}",
                       "  A: {summary: test, parent_theme: ['[[A]]']}",
                       "  A: {summary: test, goal: ['[[missing]]']}"]:
            with self.assertRaises(DocumentError):
                map_data(self.load(header + broken))
        doc = self.load(header + "  A: {summary: test}")
        data = map_data(doc, selector=["nodes", "A", "summary"])
        self.assertEqual(data, map_data(doc, "A"))
        self.assertFalse(data["tree"])
        self.assertEqual(data["w_basis"], "condition_support")
        self.assertEqual(data["selectors"], {"A": ["nodes", "A"]})
        with self.assertRaises(DocumentError):
            map_data(doc, "absent")
        with self.assertRaises(DocumentError):
            map_data(self.load("# Heading", "intro.md"))
        self.load("tasks: [a, b]")
        with self.assertRaises(DocumentError):
            self.workspace.graph("example.yaml", "tasks")

    def test_template_markers_and_tags_are_data(self):
        literal = "__MAP_STYLE__ __MAP_SCRIPT__ __MAP_DATA__ </script><script>alert(1)"
        doc = self.load(f"message: '{literal}'\nescaped: \"\\uD800\"")
        html = render_map(doc)
        self.assertNotIn("</script><script>alert(1)", html)
        self.assertEqual(embedded_data(html.encode().decode()), map_data(doc))
        self.assertNotIn('<script src=', html)

    def test_cli_json_matches_html(self):
        doc = self.load("list: [壱, 弐]")
        cmd = [sys.executable, "-m", "structdoc", "--root", str(self.root), "map",
               doc.file.name, "--node", '["list", 1]']
        data = json.loads(subprocess.check_output(cmd + ["--json"]))
        self.assertEqual(data["focus"], '["list",1]')
        self.assertEqual(embedded_data(subprocess.check_output(cmd).decode()), data)

    def test_ui_selection_over_authenticated_http(self):
        doc = self.load("rows: [first, second]")
        server, token = create_http(self.workspace)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        body = {"file": doc.file.name, "selector": ["rows", 1]}
        req = Request(f"http://127.0.0.1:{server.server_port}/api/map", json.dumps(body).encode(),
                      {"X-Structdoc-Token": token, "Content-Type": "application/json"})
        with urlopen(req, timeout=4) as response:
            html = json.load(response)["html"]
        self.assertNotIn(token, html)
        self.assertEqual(embedded_data(html)["focus"], '["rows",1]')
