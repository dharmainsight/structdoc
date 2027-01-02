"""Bounded navigation and human-readable snapshots from a StructDoc YAML graph."""

from collections import deque
from importlib.resources import files
import json
import re
import yaml

from .core import DocumentError

# Built-ins retain their existing storage directions and CLI family names.
FAMILIES = {
    "causal": ("cause",),
    "hierarchy": ("parent_part_of",),
    "subject": ("subject_object",),
    "index": ("index",),
}
RELATIONS = {key: family for family, keys in FAMILIES.items() for key in keys}
RESERVED_RELATIONS = {*RELATIONS, *FAMILIES, "all", "pair", "summary", "sources",
                      "__proto__", "prototype", "constructor"}
ID = re.compile(r"[\w一-龥々ぁ-んァ-ヶー][\w .・()（）/+ー々-]{0,47}")


def strings(values):
    return isinstance(values, list) and all(isinstance(v, str) for v in values)


def validate_relations(definitions):
    """Validate file-local binary relations without extending the global registry."""
    if not isinstance(definitions, dict):
        raise DocumentError("Expected a relations mapping")

    def text(value, limit):
        return (isinstance(value, str) and 0 < len(value) <= limit
                and value == value.strip() and value.isprintable())

    for key, fields in definitions.items():
        if (not isinstance(key, str) or key in RESERVED_RELATIONS
                or not re.fullmatch(r"[\w-]{1,48}", key)
                or not (key[0].isalpha() or key[0] == "_")):
            raise DocumentError(f"Invalid or reserved relation key: {key}")
        if not isinstance(fields, dict) or set(fields) - {"label", "symbol", "roles", "directed"}:
            raise DocumentError(f"Invalid fields in relations.{key}")
        if not text(fields.get("label", key), 48) or not text(fields.get("symbol", "→"), 12):
            raise DocumentError(f"Invalid label or symbol in relations.{key}")
        directed = fields.get("directed", True)
        roles = fields.get("roles")
        if type(directed) is not bool:
            raise DocumentError(f"Expected a boolean in relations.{key}.directed")
        if directed:
            if not strings(roles) or len(roles) != 2 or not all(text(role, 24) for role in roles):
                raise DocumentError(f"Expected two roles in relations.{key}")
        elif "roles" in fields:
            raise DocumentError(f"Undirected relations.{key} cannot have ordered roles")


def validate_axes(axes, nodes, definitions=()):
    """An axis is a relation (optionally reversed) or an ordered pair of node names."""
    if not isinstance(axes, dict) or set(axes) != {"x", "y", "z"}:
        raise DocumentError("Expected axes with x, y and z")
    allowed = RELATIONS.keys() | set(definitions)
    seen = set()
    for axis, value in axes.items():
        if isinstance(value, str) and value.removeprefix("-") in allowed:
            key = value.removeprefix("-")
        elif (strings(value) and len(value) == 2 and value[0] != value[1]
              and all(name in nodes for name in value)):
            key = frozenset(value)
        else:
            raise DocumentError(f"Expected a relation or two distinct node names in axes.{axis}")
        if key in seen:
            raise DocumentError(f"Duplicate coordinate axis in axes.{axis}")
        seen.add(key)


def load_graph(doc, *, include_evidence=False):
    nodes, edges, pins, _ = load_map_data(doc, include_evidence=include_evidence)
    return nodes, edges, pins


def load_map_data(doc, *, include_evidence=False):
    return parse_graph(doc, include_evidence=include_evidence)[:4]


def parse_graph(doc, *, include_evidence=False):
    if doc.format != "yaml":
        raise DocumentError("Expected a StructDoc graph YAML file")
    # Workspace.load has already rejected duplicate keys and aliases.
    try:
        data = yaml.safe_load(doc.source)
    except yaml.YAMLError as e:
        raise DocumentError("Invalid graph YAML") from e
    if not isinstance(data, dict) or data.get("schema") not in ("structdoc.graph/v1", "structdoc.graph/v2"):
        raise DocumentError("Expected schema: structdoc.graph/v2")
    nodes = data.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        raise DocumentError("Expected a non-empty nodes mapping")
    pins = data.get("pins", [])
    if not strings(pins) or any(n not in nodes for n in pins):
        raise DocumentError("Invalid graph pins")
    edges = []
    legacy = data["schema"] == "structdoc.graph/v1"
    definitions = {} if legacy else data.get("relations", {})
    validate_relations(definitions)
    undirected = {"index"} | {key for key, spec in definitions.items() if not spec.get("directed", True)}
    axes = None
    if not legacy and "axes" in data:
        axes = data["axes"]
        validate_axes(axes, nodes, definitions)
    pairs = set()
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
            if legacy:
                if key in ("state", "origin", "goal", "path"):
                    # Still validate legacy references without inventing causal links.
                    if not strings(values) or any(v != f"[[{v[2:-2]}]]" or v[2:-2] not in nodes
                                                  for v in values):
                        raise DocumentError(f"Invalid legacy relation in {name}")
                    continue
                key = {"condition_support": "cause", "condition_object": "subject_object",
                       "parent_theme": "index"}.get(key, key)
            if ((key not in RELATIONS and key not in definitions)
                    or not strings(values) or len(values) != len(set(values))):
                raise DocumentError(f"Invalid relation in {name}.{key}")
            for raw in values:
                other = raw[2:-2]
                if raw != f"[[{other}]]" or other not in nodes:
                    raise DocumentError(f"Unresolved link in {name}.{key}")
                if name == other:
                    raise DocumentError(f"Self link in {name}.{key}")
                a, b = (other, name) if key in ("cause", "parent_part_of") else (name, other)
                edge = {"from": a, "type": key, "to": b}
                if key in undirected:
                    pair = (key, frozenset((a, b)))
                    if pair in pairs:
                        raise DocumentError(f"Duplicate {key} pair")
                    pairs.add(pair)
                    if key != "index":
                        edge["directed"] = False
                edges.append(edge)
    # Cycles across distinct nodes are valid. All traversals track visited nodes.
    # Evidence uses the stored order even when the relation is symmetric.
    records = data.get("evidence", [])
    if not isinstance(records, list):
        raise DocumentError("Expected an evidence list")
    index = {(e["from"], e["type"], e["to"]): e for e in edges}
    for record in records:
        if not isinstance(record, dict) or set(record) - {"from", "type", "to", "sources", "note"}:
            raise DocumentError("Invalid evidence fields")
        key = (record.get("from"), record.get("type"), record.get("to"))
        if legacy and key[1] == "condition_object":
            key = (key[2], "subject_object", key[0])
        elif legacy and key[1] == "condition_support":
            key = (key[0], "cause", key[2])
        elif legacy and key[1] == "parent_theme":
            key = (key[2], "index", key[0])
        if not all(isinstance(k, str) for k in key) or key not in index:
            raise DocumentError("Unknown or duplicate evidence edge")
        sources, note = record.get("sources"), record.get("note", "")
        if (not strings(sources) or not sources or any(not s.strip() for s in sources)
                or not isinstance(note, str)):
            raise DocumentError("Expected evidence sources and an optional text note")
        edge = index.pop(key)
        if include_evidence:
            edge["evidence"] = {"sources": sources, "note": note}
    return nodes, edges, pins, axes, definitions


def neighborhood(doc, node, depth=1, family="all", max_nodes=12, max_chars=320):
    if not isinstance(node, str) or not isinstance(family, str):
        raise DocumentError("Invalid node or relation family")
    for value, low, high in [(depth, 0, 3), (max_nodes, 1, 64), (max_chars, 0, 2000)]:
        if type(value) is not int or not low <= value <= high:
            raise DocumentError(f"Expected an integer in {low}..{high}")
    nodes, edges, _, _, definitions = parse_graph(doc)
    if family != "all" and family not in FAMILIES and family not in definitions:
        raise DocumentError("Invalid node or relation family")
    if node not in nodes:
        raise DocumentError("Unknown graph node")
    graph = {n: [] for n in nodes}
    for edge in edges:
        if family == "all" or RELATIONS.get(edge["type"], edge["type"]) == family:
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


def render_map(doc, node=None):
    nodes, edges, pins, axes, definitions = parse_graph(doc, include_evidence=True)
    if node is not None and (not isinstance(node, str) or node not in nodes):
        raise DocumentError("Unknown graph node")
    source = {n: yaml.safe_dump(row, allow_unicode=True, sort_keys=False)
              for n, row in nodes.items()}
    payload = {"nodes": nodes, "edges": edges, "source": source,
               "pins": pins or [next(iter(nodes))], "focus": node, "axes": axes,
               "relations": definitions}
    template = files("structdoc").joinpath("map.html").read_text(encoding="utf-8")
    safe_json = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    assets = files("structdoc")
    script = "\n".join(assets.joinpath(name).read_text(encoding="utf-8")
                       for name in ("relations.js", "axes.js"))
    styles = assets.joinpath("axes.css").read_text(encoding="utf-8")
    return (template.replace("__AXES_CSS__", styles).replace("__RELATIONS__", script)
            .replace("__MAP_DATA__", safe_json))
