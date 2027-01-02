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
    p=sub.add_parser("graph", help="Read only the focused summary and nearby typed links")
    p.add_argument("file")
    p.add_argument("node")
    p.add_argument("--family", default="all",
                   help="all, causal, hierarchy, subject, index, or a key declared in relations")
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--max-nodes", type=int, default=12)
    p.add_argument("--max-chars", type=int, default=320)
    p=sub.add_parser("map", help="Print a standalone NenMap HTML map for a graph YAML file")
    p.add_argument("file")
    p.add_argument("--node")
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
    from .ledger import FACULTIES, PROFILES
    for command in ("memory-cycle", "memory-map"):
        p=sub.add_parser(command, help="Compute recursive memory state" if command == "memory-cycle" else "Render a derived NenMap")
        p.add_argument("file")
        p.add_argument("--scope")
        p.add_argument("--limit", type=int, default=64)
        if command == "memory-cycle":
            p.add_argument("--brief", action="store_true", help="Return counts and one next action only")
    for command in ("memory-index", "memory-recall"):
        recall = command == "memory-recall"
        p=sub.add_parser(command, help="Retrieve verified claims and governance" if recall
                         else "Discover concepts and pending experiences without raw evidence")
        p.add_argument("file")
        p.add_argument("scope")
        p.add_argument("--query", default="")
        p.add_argument("--faculty", choices=FACULTIES)
        p.add_argument("--limit", type=int, default=12)
        p.add_argument("--max-chars", type=int, default=12000 if recall else 6000)
        if recall:
            p.add_argument("--profile", choices=PROFILES, default="full")
    p=sub.add_parser("memory-raw", help="Read an explicitly archived source fragment by experience ID")
    p.add_argument("file")
    p.add_argument("experience")
    p.add_argument("--source", type=int, default=0)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--max-chars", type=int, default=1200)
    p=sub.add_parser("memory-optimize", help="Replay a fixed YAML evaluation plan without writes")
    p.add_argument("file")
    p.add_argument("plan")
    p.add_argument("--expected-plan", help="Expected SHA-256 of the replay plan")
    p=sub.add_parser("memory-inspect", help="Inspect a stable claim and its evidence")
    p.add_argument("file")
    p.add_argument("claim")
    p.add_argument("--scope")
    p.add_argument("--limit", type=int, default=24)
    for command in ("memory-preview", "memory-apply"):
        p=sub.add_parser(command, help="Preview or atomically append one memory event")
        p.add_argument("file")
        p.add_argument("--event-file", required=True, help="JSON event file, or - for stdin")
        p.add_argument("--version", required=command == "memory-apply")
        if command == "memory-apply":
            p.add_argument("--expected", required=True, help="new_version from memory-preview")
        else:
            p.add_argument("--max-diff", type=int, default=12000)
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
            from .graph import render_map
            html = render_map(w.load(options["file"]), options["node"])
            sys.stdout.buffer.write(html.encode("utf-8"))
            return 0
        if command=="serve":
            from .web import serve
            serve(w,**options)
            return 0
        if command=="mcp":
            from .mcp_server import run
            run(w)
            return 0
        if command.startswith("memory-"):
            from .memory import Memory
            if command in ("memory-preview", "memory-apply"):
                path=options.pop("event_file")
                options["event"]=json.loads(sys.stdin.read() if path=="-" else Path(path).read_text(encoding="utf-8"))
            result=getattr(Memory(w),command.removeprefix("memory-"))(**options)
            if command == "memory-map":
                sys.stdout.buffer.write(result.encode("utf-8"))
            else:
                print(json.dumps(result,ensure_ascii=False,indent=2 if pretty else None,separators=None if pretty else (",",":")))
            return 0
        if command in ("preview","apply"):
            path=options.pop("content_file")
            if path is not None:
                options["content"]=sys.stdin.read() if path=="-" else Path(path).read_text(encoding="utf-8")
        result=getattr(w,command)(**options)
        print(json.dumps(result,ensure_ascii=False,indent=2 if pretty else None,separators=None if pretty else (",",":")))
        return 0
    except (ValueError,OSError,ImportError,TypeError,RecursionError) as e:
        print(json.dumps({"error":str(e)},ensure_ascii=False),file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
