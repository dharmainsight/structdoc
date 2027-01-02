import importlib.util
import unittest
from pathlib import Path

from structdoc import Workspace


@unittest.skipUnless(importlib.util.find_spec("mcp"), "optional MCP dependency not installed")
class TestMemoryMCP(unittest.IsolatedAsyncioTestCase):
    async def test_tools_registered_and_cycle(self):
        from structdoc.mcp_server import create_server
        import json
        workspace=Workspace(Path(__file__).resolve().parents[1] / "demo")
        server=create_server(workspace)
        tools=await server.list_tools()
        names={t.name for t in tools}
        self.assertTrue({"memory_cycle","memory_recall","memory_inspect","memory_preview","memory_apply",
                         "memory_index","memory_raw","memory_optimize"} <= names)
        result=await server.call_tool("memory_cycle",{"file":"memory.yaml"})
        # structured_output=False returns a list of TextContent objects.
        if isinstance(result, tuple):
            result=result[0]
        self.assertEqual(json.loads(result[0].text)["counts"],{"active":3})
        result=await server.call_tool("memory_optimize",{"file":"memory.yaml","plan":"memory-replay.yaml"})
        if isinstance(result, tuple):
            result=result[0]
        self.assertEqual(json.loads(result[0].text)["recommended"],"summary")
