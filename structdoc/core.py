from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import difflib
import fnmatch
import hashlib
import os
import re
import tempfile
import threading
import textwrap

import yaml
from markdown_it import MarkdownIt
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

MAX_FILE_BYTES = 4 * 1024 * 1024
EXTENSIONS = {".md", ".markdown", ".yaml", ".yml"}
EXCLUDED = {".git", ".venv", "node_modules", "__pycache__", ".codex", ".structdoc-raw"}
_LOCK = threading.RLock()
_MD = MarkdownIt("commonmark")
_RENDER = MarkdownIt("commonmark", {"html": False}).enable(["table","strikethrough"])


class DocumentError(ValueError):
    pass


@dataclass
class Node:
    label: str
    path: tuple = ()
    kind: str = "document"
    start: int = 0
    end: int = 0
    line: int = 1
    children: list[Node] = field(default_factory=list)
    occurrence: int = 1
    body_start: int = 0
    body_end: int = 0
    level: int = 0
    yaml_node: object = None
    parent_flow: bool = False

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def line_offsets(source):
    return [0] + [m.end() for m in re.finditer(r"\r\n|\r|\n", source)]


def parse_md(source, name):
    offsets = line_offsets(source)
    # Frontmatter is part of the preamble, not a heading.
    frontmatter_end = 0
    lines = re.split(r"\r\n|\r|\n", source)
    if lines and lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], 1):
            if line.strip() in ("---", "..."):
                frontmatter_end = i + 1
                break
    pos = lambda n: offsets[n] if n < len(offsets) else len(source)
    tokens = _MD.parse(source[pos(frontmatter_end):])
    root = Node(name, body_end=len(source), end=len(source))
    headings = []
    stack = [root]
    for i, token in enumerate(tokens):
        if token.type != "heading_open" or token.level != 0:
            continue
        level = int(token.tag[1:])
        a, b = [n + frontmatter_end for n in token.map]
        title = tokens[i+1].content
        while stack[-1].level >= level:
            stack.pop()
        parent = stack[-1]
        node = Node(title, parent.path + (title,), "heading",
                    pos(a), len(source), a+1, body_start=pos(b),
                    body_end=len(source), level=level)
        parent.children.append(node)
        headings.append(node)
        stack.append(node)
    root.body_end = headings[0].start if headings else len(source)
    for i, node in enumerate(headings):
        node.body_end = headings[i+1].start if i+1 < len(headings) else len(source)

    return root


def compose_yaml(source):
    try:
        # Aliases share source ranges (and can create cycles). Fail closed in v0.1.
        for event in yaml.parse(source, Loader=yaml.SafeLoader):
            if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
                raise DocumentError("YAML anchors and aliases are not supported in this version")
        root = yaml.compose(source, Loader=yaml.SafeLoader)
    except yaml.YAMLError as e:
        raise DocumentError(f"Invalid or multiple-document YAML: {e}") from e
    if root is None:
        raise DocumentError("Empty YAML document")
    return root


def yaml_children(value):
    if isinstance(value, MappingNode):
        seen = set()
        for key, child in value.value:
            if not isinstance(key, ScalarNode):
                raise DocumentError("Complex YAML mapping keys are not supported")
            label = key.value
            if label in seen:
                raise DocumentError(f"Duplicate YAML mapping key: {label!r}")
            seen.add(label)
            yield label, child
    elif isinstance(value, SequenceNode):
        yield from enumerate(value.value)


def value_end(node):
    # Block collection parser marks may extend through the indentation of the
    # next sibling. Keep that whitespace and trailing comments out of the edit.
    if isinstance(node, MappingNode) and not node.flow_style and node.value:
        return max(value_end(node.value[-1][0]), value_end(node.value[-1][1]))
    if isinstance(node, SequenceNode) and not node.flow_style and node.value:
        return value_end(node.value[-1])
    return node.end_mark.index


def yaml_tree(value, name, path=(), parent_flow=False):
    label = str(path[-1]) if path else name
    kind = ("mapping" if isinstance(value, MappingNode) else
            "sequence" if isinstance(value, SequenceNode) else "scalar")
    start = value.start_mark.index
    end = value_end(value)
    node = Node(label, path, kind, start, end, value.start_mark.line+1,
                body_start=start, body_end=end, yaml_node=value, parent_flow=parent_flow)
    node.children = [yaml_tree(child, name, path+(key,), bool(value.flow_style))
                     for key, child in yaml_children(value)] if kind != "scalar" else []
    return node


def signature_yaml(node, path=(), replacements=None):
    if replacements and path in replacements:
        return replacements[path]
    if isinstance(node, ScalarNode):
        return (node.id, node.tag, node.value)
    if isinstance(node, MappingNode):
        # Validate duplicate names including keys with differing tags.
        list(yaml_children(node))
        return (node.id, node.tag, tuple(
            ((k.tag,k.value), signature_yaml(v,path+(k.value,),replacements))
            for k,v in node.value))
    return (node.id, node.tag, tuple(
        signature_yaml(v,path+(i,),replacements) for i,v in enumerate(node.value)))


def yaml_payload(source):
    body = textwrap.dedent(source).lstrip("\r\n")
    if not body.strip():
        raise DocumentError("Give an explicit YAML value, e.g. null")
    # Embedded documents cannot contain document boundaries/directives.
    if re.search(r"(?m)^(?:---|\.\.\.)(?:\s|$)|^%", body):
        raise DocumentError("YAML replacement must be a value, without document markers")
    value = compose_yaml(body)
    signature_yaml(value)
    return body, value


def to_flow(value):
    def adjust(n):
        if isinstance(n, (MappingNode, SequenceNode)):
            n.flow_style = True
            if isinstance(n, MappingNode):
                for k,v in n.value:
                    adjust(k)
                    adjust(v)
            else:
                for v in n.value:
                    adjust(v)
        elif n.style in ("|", ">"):
            n.style = '"'
    adjust(value)
    out = yaml.serialize(value, Dumper=yaml.SafeDumper,
                         allow_unicode=True, width=10**8)
    out = re.sub(r"\n\.\.\.\n$", "", out).rstrip("\n")
    return out


def yaml_edit(source, node, payload):
    body, new_value = yaml_payload(payload)
    desired = signature_yaml(new_value)
    start,end = node.start,node.end
    old = source[start:end]
    lines=old.splitlines(keepends=True)
    col=node.yaml_node.start_mark.column
    dedented="".join([lines[0]]+[x[min(col,len(x)-len(x.lstrip(" "))):] for x in lines[1:]]) if lines else ""
    if body.strip("\r\n")==dedented.strip("\r\n") and desired==signature_yaml(node.yaml_node):
        return start,end,old,desired
    line_begin = max(source.rfind("\n",0,start), source.rfind("\r",0,start))+1
    prefix = source[line_begin:start]
    newline = "\r\n" if "\r\n" in source else "\n"
    # Inline value contexts require flow syntax for replacement block values.
    inline = node.parent_flow or bool(prefix.strip())
    if inline:
        # Keep the caller's simple raw scalars, including quote style.
        if "\n" in body.rstrip("\r\n") or "\r" in body.rstrip("\r\n") or new_value.id != "scalar":
            body = to_flow(new_value)
        else:
            body = body.rstrip("\r\n")
        if prefix.endswith(":") or prefix.endswith("-"):
            body = " " + body
    else:
        body = re.sub(r"\r\n|\r|\n", "\n",body)
        col = node.yaml_node.start_mark.column
        parts=body.split("\n")
        body=parts[0]+"".join(newline+(" "*col+p if p else "") for p in parts[1:])
        if not old.endswith(("\n","\r")) and not isinstance(new_value, ScalarNode):
            body=body.rstrip("\r\n")
    if old.endswith(("\n","\r")) and not body.endswith(("\n","\r")):
        body += newline
    return start,end,body,desired


class Document:
    def __init__(self, path: Path, raw: bytes):
        self.file = path
        self.raw = raw
        self.version = digest(raw)
        try:
            self.source = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            raise DocumentError("Only UTF-8 documents are supported") from e
        self.format = "markdown" if path.suffix.lower() in (".md",".markdown") else "yaml"
        if self.source.startswith("\ufeff"):
            raise DocumentError("UTF-8 BOM is not supported in this version")
        if self.format == "markdown":
            self.root = parse_md(self.source, path.name)
        else:
            self.root = yaml_tree(compose_yaml(self.source),path.name)
        counts = {}
        for n in self.root.walk():
            counts[n.path] = counts.get(n.path,0)+1
            n.occurrence = counts[n.path]

    def select(self, selector, occurrence=None):
        if not isinstance(selector,list) or any(type(x) not in (str,int) for x in selector):
            raise DocumentError("selector must be a JSON array of strings/integers")
        if occurrence is not None and (type(occurrence) is not int or occurrence<1):
            raise DocumentError("occurrence must be a positive integer")
        selected = [n for n in self.root.walk()
                    if n.path == tuple(selector) and (occurrence is None or n.occurrence == occurrence)]
        if not selected:
            raise DocumentError(f"Node not found: {selector}")
        return selected

    def content(self,n):
        if self.format == "markdown":
            return self.source[n.body_start:n.body_end]
        return self.source[n.start:n.end] if n.kind == "scalar" else None

    def view(self, selector, depth, include_content, occurrence, max_chars, max_nodes, source=False, render=False):
        if type(depth) is not int or depth < -1 or depth > 100:
            raise DocumentError("depth must be -1 (all) or 0..100")
        if not 1 <= max_chars <= 200000 or not 1 <= max_nodes <= 2000:
            raise DocumentError("Invalid output budget")
        selected = self.select(selector,occurrence)
        if source and (self.format != "yaml" or depth != -1):
            raise DocumentError("source=True requires YAML and depth=-1")
        states = {"chars":0,"nodes":0,"truncated":False}
        def project(n,d):
            if states["nodes"] >= max_nodes:
                states["truncated"] = True
                return None
            states["nodes"] += 1
            out = {"label":n.label,"selector":list(n.path),"occurrence":n.occurrence,
                   "kind":n.kind,"line":n.line,"child_count":len(n.children)}
            if include_content:
                if source:
                    raw=self.source[n.start:n.end]
                    col=n.yaml_node.start_mark.column
                    lines=raw.splitlines(keepends=True)
                    value="".join([lines[0]]+[x[min(col,len(x)-len(x.lstrip(" "))):] for x in lines[1:]]) if lines else ""
                else:
                    value = self.content(n)
                if value is not None:
                    remaining = max_chars-states["chars"]
                    if len(value)>remaining:
                        out["content_truncated"]=True
                        states["truncated"]=True
                    out["content"]=value[:remaining]
                    states["chars"] += len(out["content"])
                    if render and self.format=="markdown" and not out.get("content_truncated"):
                        out["html"]=_RENDER.render(out["content"])
            if d != 0 and not source:
                out["children"] = []
                for child in n.children:
                    item=project(child, d-1 if d>0 else -1)
                    if item is None:
                        break
                    out["children"].append(item)
            return out
        views=[]
        for n in selected:
            item=project(n,depth)
            if item is None:
                break
            views.append(item)
        return {"format":self.format,"version":self.version,
                "match_count":len(selected),"nodes":views,
                "truncated":states["truncated"],"returned_nodes":states["nodes"]}

    def search(self, query, regex, selector, scope, limit):
        if scope not in ("all","label","content","path"):
            raise DocumentError("Unknown scope")
        try:
            matcher = re.compile(query if regex else re.escape(query),re.IGNORECASE)
        except re.error as e:
            raise DocumentError(f"Invalid regex: {e}") from e
        if selector is not None:
            self.select(selector)
        result=[]
        for n in self.root.walk():
            if selector is not None and n.path[:len(selector)] != tuple(selector):
                continue
            fields=[]
            if scope in ("all","label"):
                fields.append(("label",n.label))
            if scope in ("all","path"):
                fields.append(("path"," / ".join(map(str,n.path))))
            if scope in ("all","content"):
                fields.append(("content",self.content(n) or ""))
            for kind,content in fields:
                m=matcher.search(content)
                if m:
                    snippet=content[max(0,m.start()-60):min(len(content),m.start()+180)]
                    result.append({"selector":list(n.path),"occurrence":n.occurrence,
                                   "line":n.line,"kind":n.kind,"field":kind,"snippet":snippet})
                    break
            if len(result)>limit:
                break
        return result[:limit],len(result)>limit

    def change(self, selector, occurrence, operation, content):
        if not isinstance(content,str) or len(content)>MAX_FILE_BYTES:
            raise DocumentError("Invalid replacement content")
        selected=self.select(selector,occurrence)
        edits=[]
        if self.format=="markdown":
            if operation not in ("replace","append","prepend"):
                raise DocumentError("Markdown operations: replace, append, prepend")
            for n in selected:
                if n.kind!="heading":
                    raise DocumentError("Select a heading, not the document root")
                start,end=n.body_start,n.body_end
                nl="\r\n" if "\r\n" in self.source else "\n"
                raw_body=self.source[start:end]
                supplied=re.sub(r"\r\n|\r|\n",nl,content.strip("\r\n"))
                old=raw_body.strip("\r\n")
                if (operation=="replace" and supplied==old) or (operation!="replace" and not supplied):
                    edits.append((start,end,raw_body))
                    continue
                pieces=([supplied] if operation=="replace" else
                        [old,supplied] if operation=="append" else [supplied,old])
                # Only replace the selected heading's own body; descendants survive.
                body=(nl*2).join(p for p in pieces if p)
                prefix="" if start>0 and self.source[start-1] in "\r\n" else nl
                replacement=prefix + (nl+body+nl*2 if body else nl)
                edits.append((start,end,replacement))
        else:
            if operation!="replace":
                raise DocumentError("YAML operation: replace (value or subtree)")
            expected={}
            for n in selected:
                start,end,body,desired=yaml_edit(self.source,n,content)
                edits.append((start,end,body))
                expected[n.path]=desired
        edits.sort()
        if any(a[1]>b[0] for a,b in zip(edits,edits[1:])):
            raise DocumentError("Overlapping edit targets")
        result=self.source
        for a,b,body in reversed(edits):
            result=result[:a]+body+result[b:]
        raw=result.encode("utf-8")
        if len(raw)>MAX_FILE_BYTES:
            raise DocumentError("Output exceeds file size limit")
        check=Document(self.file,raw)
        if self.format == "markdown":
            sig=lambda doc:[(n.path,n.level,n.occurrence) for n in doc.root.walk()]
            if sig(self)!=sig(check):
                raise DocumentError("Edit changes the heading structure; refused")
        elif signature_yaml(check.root.yaml_node)!=signature_yaml(self.root.yaml_node,replacements=expected):
            raise DocumentError("YAML edit changes more than the selected value or cannot preserve its semantics")
        return check,edits


class Workspace:
    def __init__(self, root):
        self.root=Path(root).expanduser().resolve(strict=True)
        if not self.root.is_dir():
            raise DocumentError("Root must be a directory")

    def resolve(self,file):
        rel=Path(file)
        if rel.is_absolute() or ".." in rel.parts:
            raise DocumentError("Use a workspace-relative file path")
        p=(self.root/rel).resolve(strict=True)
        if not p.is_relative_to(self.root) or not p.is_file() or p.suffix.lower() not in EXTENSIONS:
            raise DocumentError("Unsupported or out-of-workspace file")
        if any(part in EXCLUDED for part in p.relative_to(self.root).parts):
            raise DocumentError("Excluded path")
        return p

    def files(self,glob="*",limit=1000):
        if type(limit) is not int or not 1<=limit<=1000:
            raise DocumentError("File list limit must be 1..1000")
        results=[]
        for parent,dirs,files in os.walk(self.root,followlinks=False):
            dirs[:]=sorted(d for d in dirs if d not in EXCLUDED and not (Path(parent)/d).is_symlink())
            for f in sorted(files):
                p=Path(parent)/f
                rel=p.relative_to(self.root).as_posix()
                if p.suffix.lower() in EXTENSIONS and not p.is_symlink() and fnmatch.fnmatchcase(rel,glob):
                    results.append(rel)
                    if len(results)>limit:
                        return {"files":results[:limit],"truncated":True}
        return {"files":results,"truncated":False}

    def load(self,file):
        p=self.resolve(file)
        if p.stat().st_size>MAX_FILE_BYTES:
            raise DocumentError("File exceeds 4 MiB limit")
        raw=p.read_bytes()
        if len(raw)>MAX_FILE_BYTES:
            raise DocumentError("File exceeds 4 MiB limit")
        return Document(p,raw)

    def graph(self, file, node, depth=1, family="all", max_nodes=12, max_chars=320):
        from .graph import neighborhood
        return neighborhood(self.load(file), node, depth, family, max_nodes, max_chars)

    def index(self,file,selector=None,depth=1,occurrence=None,max_nodes=200):
        return self.load(file).view([] if selector is None else selector,depth,False,occurrence,1,max_nodes)

    def read(self,file,selector=None,depth=0,occurrence=None,max_chars=12000,max_nodes=200,source=False,render=False):
        return self.load(file).view([] if selector is None else selector,depth,True,occurrence,max_chars,max_nodes,source,render)

    def search(self,query,file=None,glob="*",selector=None,regex=False,scope="all",limit=30):
        if not query or len(query)>1000 or not 1<=limit<=200:
            raise DocumentError("Invalid query or limit")
        listing={"files":[file],"truncated":False} if file else self.files(glob,1000)
        results=[]
        errors=[]
        truncated=listing["truncated"]
        for f in listing["files"]:
            try:
                doc=self.load(f)
                rows,more=doc.search(query,regex,selector,scope,limit-len(results))
                results.extend({"file":f,"version":doc.version,**r} for r in rows)
                if more or len(results)>=limit:
                    truncated=True
                    break
            except (ValueError,OSError) as e:
                if file:
                    raise
                if len(errors)<10:
                    errors.append({"file":f,"error":str(e)})
        return {"matches":results,"truncated":truncated,"errors":errors}

    def preview(self,file,selector,content,operation="replace",occurrence=None,version=None,max_diff=12000):
        if type(max_diff) is not int or not 1<=max_diff<=200000:
            raise DocumentError("Invalid diff budget")
        doc=self.load(file)
        if version is not None and version!=doc.version:
            raise DocumentError("VERSION_CONFLICT: reread the file")
        updated,edits=doc.change(selector,occurrence,operation,content)
        diff="".join(difflib.unified_diff(doc.source.splitlines(True),updated.source.splitlines(True),
                                           fromfile=file,tofile=file,n=2))
        return {"version":doc.version,"new_version":updated.version,"match_count":len(edits),
                "changed":updated.version!=doc.version,"diff":diff[:max_diff],
                "truncated":len(diff)>max_diff}

    def apply(self,file,selector,content,version,operation="replace",occurrence=None):
        if not version:
            raise DocumentError("Expected version is required; preview before apply")
        with _LOCK:
            doc=self.load(file)
            if version!=doc.version:
                raise DocumentError("VERSION_CONFLICT: reread the file")
            updated,edits=doc.change(selector,occurrence,operation,content)
            if updated.version==doc.version:
                return {"changed":False,"version":doc.version,"match_count":len(edits)}
            fd,tmp=tempfile.mkstemp(prefix=".structdoc-",dir=doc.file.parent)
            try:
                with os.fdopen(fd,"wb") as stream:
                    stream.write(updated.raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.chmod(tmp,doc.file.stat().st_mode)
                if digest(doc.file.read_bytes())!=version:
                    raise DocumentError("VERSION_CONFLICT: reread the file")
                os.replace(tmp,doc.file)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            return {"changed":True,"version":updated.version,"match_count":len(edits)}
