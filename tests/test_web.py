import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from structdoc import Workspace
from structdoc.web import create_http


class TestHTTP(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        (self.root/"a.md").write_text("# A\n\nold\n\n# A\n\nsecond\n",encoding="utf-8")
        self.server,self.token=create_http(Workspace(self.root),0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()
    def call(self,endpoint,args,token=None):
        headers={"Content-Type":"application/json","X-Structdoc-Token":self.token if token is None else token}
        req=Request(self.url+"/api/"+endpoint,json.dumps(args).encode(),headers,method="POST")
        with urlopen(req,timeout=3) as res:
            return json.load(res)
    def test_http_workflow(self):
        with urlopen(self.url) as res:
            self.assertIn("StructDoc",res.read().decode())
        i=self.call("index",{"file":"a.md"})
        self.assertEqual(len(i["nodes"][0]["children"]),2)
        r=self.call("read",{"file":"a.md","selector":["A"]})
        self.assertEqual(r["match_count"],2)
        args={"file":"a.md","selector":["A"],"content":"updated","version":r["version"]}
        p=self.call("preview",args)
        self.assertEqual(p["match_count"],2)
        self.assertNotIn("updated",(self.root/"a.md").read_text())
        a=self.call("apply",args)
        self.assertEqual(a["match_count"],2)
        self.assertEqual((self.root/"a.md").read_text().count("updated"),2)
        with self.assertRaises(HTTPError) as e:
            self.call("apply",args)
        self.assertEqual(e.exception.code,409)
    def test_graph_and_snapshot(self):
        (self.root / "sample.yaml").write_text(
            "schema: structdoc.graph/v1\nnodes:\n  A:\n    summary: example\n", encoding="utf-8")
        args = {"file": "sample.yaml", "node": "A"}
        self.assertEqual(self.call("graph", args)["summary"], "example")
        with self.assertRaises(HTTPError) as e:
            self.call("map", args, token="bad")
        self.assertEqual(e.exception.code, 403)
        html = self.call("map", args)["html"]
        self.assertNotIn(self.token, html)
        self.assertNotIn("__MAP_DATA__", html)
        self.assertIn("example", html)

    def test_memory_http_cycle_preview_apply_and_map(self):
        template=Path(__file__).resolve().parents[1] / "demo" / "memory-template.yaml"
        (self.root / "memory.yaml").write_bytes(template.read_bytes())
        event={"id":"obs-1","kind":"observation","scope":"demo","chat":"chat-1",
               "faculty":"effort","topic":"updates","content":{"summary":"Preview carefully"},
               "sources":[{"file":"a.md","selector":["A"],"occurrence":1}]}
        args={"file":"memory.yaml","event":event}
        p=self.call("memory_preview",args)
        args.update(version=p["version"],expected=p["new_version"])
        with self.assertRaises(HTTPError) as e:
            self.call("memory_apply",args,token="bad")
        self.assertEqual(e.exception.code,403)
        written=self.call("memory_apply",args)
        self.assertEqual(written["claim"],p["claim"])
        self.assertEqual(self.call("memory_cycle",{"file":"memory.yaml"})["counts"],{"candidate":1})
        result=self.call("memory_recall",{"file":"memory.yaml","scope":"demo"})
        self.assertEqual(len(result["blocked"]),1)
        index=self.call("memory_index",{"file":"memory.yaml","scope":"demo"})
        self.assertFalse(index["concepts"][0]["applicable"])
        capture={"id":"raw-1","kind":"experience","scope":"demo","chat":"chat-a",
                 "outcome":"failure","topic":"review","sources":event["sources"]}
        raw_args={"file":"memory.yaml","event":capture}
        raw_preview=self.call("memory_preview",raw_args)
        self.call("memory_apply",{**raw_args,"version":raw_preview["version"],"expected":raw_preview["new_version"]})
        with self.assertRaises(HTTPError) as e:
            self.call("memory_raw",{"file":"memory.yaml","experience":"raw-1"},token="bad")
        self.assertEqual(e.exception.code,403)
        raw=self.call("memory_raw",{"file":"memory.yaml","experience":"raw-1"})
        self.assertEqual(raw["content"].strip(),"old")
        self.assertIn(written["claim"],self.call("memory_map",{"file":"memory.yaml"})["html"])
        with self.assertRaises(HTTPError) as e:
            self.call("memory_apply",args)
        self.assertEqual(e.exception.code,409)

    def test_request_token(self):
        with self.assertRaises(HTTPError) as e:
            self.call("files",{},token="bad")
        self.assertEqual(e.exception.code,403)


if __name__=="__main__":
    unittest.main()
