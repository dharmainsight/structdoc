import argparse
import json
import sys
from pathlib import Path

from .core import Workspace, DocumentError


def array(value):
    result=json.loads(value)
    if not isinstance(result,list):
        raise argparse.ArgumentTypeError("Use a JSON array for the selector")
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description="StructDoc edits Markdown and YAML with YuzuDoc and visualizes connections with NenMap.")
    parser.add_argument("--root",default=".",help="workspace root")
    parser.add_argument("--pretty",action="store_true",help="indent JSON output")
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("files")
    p.add_argument("--glob",default="*")
    for operation in ("index","read"):
        p=sub.add_parser(operation)
        p.add_argument("file")
        p.add_argument("--selector",type=array,default=[])
        p.add_argument("--occurrence",type=int)
        p.add_argument("--depth",type=int,default=1 if operation=="index" else 0)
        p.add_argument("--max-nodes",type=int,default=200)
        if operation=="read":
            p.add_argument("--max-chars",type=int,default=12000)
            p.add_argument("--source",action="store_true",help="YAML raw subtree; requires depth=-1")
    from .graph import FAMILIES
    p=sub.add_parser("graph", help="Read only the focused summary and nearby typed links")
    p.add_argument("file")
    p.add_argument("node")
    p.add_argument("--family", choices=["all", *FAMILIES], default="all")
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--max-nodes", type=int, default=12)
    p.add_argument("--max-chars", type=int, default=320)
    p=sub.add_parser("map", help="Print a standalone NenMap 4D view of a YAML file")
    p.add_argument("file")
    p.add_argument("--node", help='Graph name or JSON path, e.g. ["services",0]')
    p.add_argument("--json", action="store_true", help="Export the full map data and 4D coordinates")
    p=sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("--file")
    p.add_argument("--glob",default="*")
    p.add_argument("--selector",type=array)
    p.add_argument("--scope",choices=["all","label","path","content"],default="all")
    p.add_argument("--regex",action="store_true")
    p.add_argument("--limit",type=int,default=30)
    for operation in ("preview","apply"):
        p=sub.add_parser(operation)
        p.add_argument("file")
        p.add_argument("--selector",type=array,required=True)
        p.add_argument("--occurrence",type=int)
        p.add_argument("--operation",choices=["replace","append","prepend"],default="replace")
        p.add_argument("--version",required=operation=="apply")
        content=p.add_mutually_exclusive_group(required=True)
        content.add_argument("--content")
        content.add_argument("--content-file",help="UTF-8 file, or - for stdin")
    p=sub.add_parser("serve")
    p.add_argument("--port",type=int,default=8765)
    sub.add_parser("mcp")
    args=parser.parse_args(argv)
    try:
        options=vars(args).copy()
        root=options.pop("root")
        pretty=options.pop("pretty")
        command=options.pop("command")
        w=Workspace(root)
        if command == "map":
            from .graph import map_data, render_map
            doc = w.load(options["file"])
            if options["json"]:
                data = map_data(doc, options["node"])
                output = json.dumps(data, ensure_ascii=False, indent=2 if pretty else None,
                                    allow_nan=False) + "\n"
            else:
                output = render_map(doc, options["node"])
            sys.stdout.buffer.write(output.encode("utf-8", errors="backslashreplace"))
            return 0
        if command=="serve":
            from .web import serve
            serve(w,**options)
            return 0
        if command=="mcp":
            from .mcp_server import run
            run(w)
            return 0
        if command in ("preview","apply"):
            path=options.pop("content_file")
            if path is not None:
                options["content"]=sys.stdin.read() if path=="-" else Path(path).read_text(encoding="utf-8")
        result=getattr(w,command)(**options)
        print(json.dumps(result,ensure_ascii=False,indent=2 if pretty else None,separators=None if pretty else (",",":")))
        return 0
    except (ValueError,OSError,ImportError) as e:
        print(json.dumps({"error":str(e)},ensure_ascii=False),file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
