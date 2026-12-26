"""Bounded graph navigation and self-contained NenMap snapshots for YAML."""

from collections import deque
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
import json
import re
import yaml

from .core import DocumentError

# Edge direction: analysis -> role, parent -> child, condition -> dependent.
FAMILIES = {
    "analysis": ("state", "origin", "goal", "path"),
    "containment": ("parent_part_of", "parent_theme"),
    "condition": ("condition_object", "condition_support"),
}
RELATIONS = {key: family for family, keys in FAMILIES.items() for key in keys}
ID = re.compile(r"[\w一-龥々ぁ-んァ-ヶー][\w .・()（）/+ー々-]{0,47}")


def strings(values):
    return isinstance(values, list) and all(isinstance(v, str) for v in values)


def load_graph(doc):
    if doc.format != "yaml":
        raise DocumentError("Expected a StructDoc graph YAML file")
    # Workspace.load has already rejected duplicate keys and aliases.
    try:
        data = yaml.safe_load(doc.source)
    except yaml.YAMLError as e:
        raise DocumentError("Invalid graph YAML") from e
    if not isinstance(data, dict) or data.get("schema") != "structdoc.graph/v1":
        raise DocumentError("Expected schema: structdoc.graph/v1")
    nodes = data.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        raise DocumentError("Expected a non-empty nodes mapping")
    pins = data.get("pins", [])
    if not strings(pins) or any(n not in nodes for n in pins):
        raise DocumentError("Invalid graph pins")
    edges = []
    parents = TopologicalSorter()
    for name, row in nodes.items():
        if (not isinstance(name, str) or not ID.fullmatch(name) or
                name.strip() != name or name in {"__proto__", "prototype", "constructor"}):
            raise DocumentError("Invalid node identifier")
        if (not isinstance(row, dict) or not isinstance(row.get("summary"), str)
                or not strings(row.get("sources", []))):
            raise DocumentError(f"Invalid summary or sources in {name}")
        for key, values in row.items():
            if key in ("summary", "sources"):
                continue
            if key not in RELATIONS or not strings(values) or len(values) != len(set(values)):
                raise DocumentError(f"Invalid relation in {name}")
            for raw in values:
                other = raw[2:-2]
                if raw != f"[[{other}]]" or other not in nodes:
                    raise DocumentError(f"Unresolved link in {name}.{key}")
                a, b = (name, other) if RELATIONS[key] == "analysis" else (other, name)
                edges.append({"from": a, "type": key, "to": b})
                if RELATIONS[key] == "containment":
                    parents.add(b, a)
    try:
        parents.prepare()
    except CycleError as e:
        raise DocumentError("Containment cycle") from e
    return nodes, edges, pins


def neighborhood(doc, node, depth=1, family="all", max_nodes=12, max_chars=320):
    if not isinstance(node, str) or family not in ("all", *FAMILIES):
        raise DocumentError("Invalid node or relation family")
    for value, low, high in [(depth, 0, 3), (max_nodes, 1, 64), (max_chars, 0, 2000)]:
        if type(value) is not int or not low <= value <= high:
            raise DocumentError(f"Expected an integer in {low}..{high}")
    nodes, edges, _ = load_graph(doc)
    if node not in nodes:
        raise DocumentError("Unknown graph node")
    graph = {n: [] for n in nodes}
    for edge in edges:
        if family == "all" or RELATIONS[edge["type"]] == family:
            for n in (edge["from"], edge["to"]):
                graph[n].append(edge)
    queue = deque([node])
    seen = {node: 0}
    links = []
    used = set()
    text = nodes[node]["summary"]
    truncated = bool(max_chars and len(text) > max_chars)
    while queue:
        n = queue.popleft()
        if seen[n] >= depth:
            continue
        for edge in graph[n]:
            if id(edge) in used:
                continue
            other = edge["to"] if edge["from"] == n else edge["from"]
            if len(links) >= 2 * max_nodes or (other not in seen and len(seen) >= max_nodes):
                truncated = True
                continue
            used.add(id(edge))
            links.append(edge)
            if other not in seen:
                seen[other] = seen[n] + 1
                queue.append(other)
    # Return names and typed edges only beyond the selected summary.
    return {"version": doc.version, "selector": ["nodes", node], "summary": text[:max_chars],
            "distance": seen, "edges": links, "truncated": truncated}


def _path_id(path):
    # Preserve the distinction between a mapping key "0" and a sequence index 0.
    return json.dumps(path, ensure_ascii=False, separators=(",", ":"))


def _yaml_tree(doc):
    # Work directly with the validated representation tree. Reconstructing
    # Python values would coerce keys, dates, tags and multiline strings.
    nodes, edges, selectors, source = {}, [], {}, {}
    for n in doc.root.walk():
        key = _path_id(n.path)
        selectors[key] = list(n.path)
        title = n.label or '""'
        if n.path:
            if isinstance(n.path[-1], int):
                title = f"[{n.label}]"
            edges.append({"from": _path_id(n.path[:-1]), "type": "parent_part_of", "to": key})
        end = n.end
        if n.kind == "scalar":
            summary = n.yaml_node.value
            if not summary:
                summary = "null" if n.yaml_node.tag == "tag:yaml.org,2002:null" else '""'
        else:
            kind = "マッピング" if n.kind == "mapping" else "配列"
            summary = f"{kind}（{len(n.children)}項目）"
            # Copying every full subtree would duplicate a long scalar once
            # per ancestor. Bound collection previews but keep all leaves.
            end = min(end, n.start + 1500)
        preview = doc.source[n.start:end]
        if n.kind != "scalar" and n.yaml_node.start_mark.column:
            # The first line starts at the collection's initial token. Strip
            # its outer indentation from the remaining lines for display.
            indent = n.yaml_node.start_mark.column
            preview = re.sub(r"(?<=\n) {1," + str(indent) + "}", "", preview)
        if end < n.end:
            preview += "\n…（以下省略）"
        source[key] = preview
        nodes[key] = {"title": title, "summary": summary, "kind": n.kind,
                      "line": n.line, "source_truncated": end < n.end}
    return nodes, edges, selectors, source


def map_data(doc, node=None, *, selector=None):
    """Build the complete human-facing snapshot, independent of graph budgets."""
    from .layout import layout

    if doc.format != "yaml":
        raise DocumentError("NenMap requires a YAML file")
    if selector is not None:
        if node is not None:
            raise DocumentError("Use either node or selector")
        doc.select(selector)
    graph = any(n.label == "schema" and n.kind == "scalar"
                and n.yaml_node.value == "structdoc.graph/v1" for n in doc.root.children)
    if graph:
        # A declared graph always goes through strict link and cycle validation.
        nodes, edges, pins = load_graph(doc)
        if selector and len(selector) > 1 and selector[0] == "nodes":
            node = selector[1]
        if node is not None and (not isinstance(node, str) or node not in nodes):
            raise DocumentError("Unknown graph node")
        selectors = {n: ["nodes", n] for n in nodes}
        source = {n: yaml.safe_dump(row, allow_unicode=True, sort_keys=False)
                  for n, row in nodes.items()}
    else:
        if node is not None:
            try:
                selector = json.loads(node)
            except (TypeError, ValueError) as exc:
                raise DocumentError("Use a JSON array for the YAML path") from exc
            doc.select(selector)
        nodes, edges, selectors, source = _yaml_tree(doc)
        pins = ["[]"]
        node = _path_id(selector) if selector is not None else "[]"
    return {"nodes": nodes, "edges": edges, "source": source, "pins": pins or [next(iter(nodes))],
            "focus": node, "tree": not graph, "title": doc.file.name,
            "selectors": selectors, "coords": layout(nodes, edges, document_order=not graph),
            "w_basis": "condition_support" if graph else "document_order"}


def render_map(doc, node=None, *, selector=None):
    payload = map_data(doc, node, selector=selector)
    assets = files("structdoc")
    template = assets.joinpath("map.html").read_text(encoding="utf-8")
    for marker, filename in [("__MAP_STYLE__", "map.css"), ("__MAP_SCRIPT__", "map.js")]:
        template = template.replace(marker, assets.joinpath(filename).read_text(encoding="utf-8"))
    # Insert user data last so template markers and HTML in YAML stay literal.
    # YAML escape sequences can even describe isolated UTF-16 surrogates.
    # Leave those escaped in the UTF-8 HTML document.
    safe_json = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    return template.replace("__MAP_DATA__", safe_json.replace("<", r"\u003c"))
