from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
import secrets

from .core import DocumentError, MAX_FILE_BYTES


def create_http(workspace,port=0):
    token=secrets.token_urlsafe(32)
    page=files("structdoc").joinpath("ui.html").read_text(encoding="utf-8").replace("__STRUCTDOC_TOKEN__",token).encode()
    from .graph import render_map
    operations={k:getattr(workspace,k) for k in ("files","graph","index","read","search","preview","apply")}

    def snapshot(file, node=None):
        return {"html": render_map(workspace.load(file), node)}

    operations["map"] = snapshot
    from .memory import Memory
    memory = Memory(workspace)
    for name in ("cycle", "index", "recall", "inspect", "raw", "optimize", "preview", "apply"):
        operations["memory_" + name] = getattr(memory, name)

    def memory_snapshot(file, scope=None, limit=64):
        return {"html": memory.map(file, scope, limit)}

    operations["memory_map"] = memory_snapshot

    class Handler(BaseHTTPRequestHandler):
        def allowed(self):
            host=self.headers.get("Host","")
            return host in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}")
        def respond(self,status,value,typ="application/json"):
            data=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False,separators=(",",":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type",typ+"; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.send_header("Referrer-Policy","no-referrer")
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if not self.allowed():
                return self.respond(403,{"error":"Invalid host"})
            if self.path=="/":
                return self.respond(200,page,"text/html")
            return self.respond(404,{"error":"Not found"})
        def do_POST(self):
            if not self.allowed() or not secrets.compare_digest(self.headers.get("X-Structdoc-Token",""),token):
                return self.respond(403,{"error":"Invalid host or request token"})
            key=self.path.removeprefix("/api/")
            if self.path!=f"/api/{key}" or key not in operations:
                return self.respond(404,{"error":"Not found"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0 < size <= MAX_FILE_BYTES*2:
                    raise DocumentError("Invalid request size")
                request=json.loads(self.rfile.read(size))
                if not isinstance(request,dict):
                    raise DocumentError("Expected JSON object")
                return self.respond(200,operations[key](**request))
            except (ValueError,OSError,TypeError,RecursionError) as exc:
                return self.respond(409 if "VERSION_CONFLICT" in str(exc) else 400,{"error":str(exc)})

    server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    return server,token


def serve(workspace,port=8765):
    server,_=create_http(workspace,port)
    print(f"StructDoc: http://127.0.0.1:{server.server_port}/",flush=True)
    print("Serving the selected workspace locally. Ctrl+C to stop.",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
