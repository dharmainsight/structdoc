"""Build the multilingual NenMap sample with the installed StructDoc renderer."""
import json
from pathlib import Path
from structdoc import Workspace
from structdoc.graph import parse_graph, render_map

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "demo/bodhipakkhiya"


def build():
    doc = Workspace(SAMPLE).load("terms.yaml")
    nodes, links, pins, axes, relations = parse_graph(doc, include_evidence=True)
    labels = json.loads((SAMPLE / "labels.json").read_text(encoding="utf8"))
    ids = {name: i for i, name in enumerate(nodes)}
    if set(labels) != set(nodes) or any(len(v) != 8 for v in labels.values()):
        raise ValueError("Expected eight translations per term")
    terms = {
        "rows": [[n, *labels[n], row["summary"], row.get("sources", [])]
                 for n, row in nodes.items()],
        "edges": [[ids[e["from"]], ids[e["to"]], e["type"]] for e in links],
        "evidence": {f"{ids[e['from']]}:{ids[e['to']]}:{e['type']}": e["evidence"]
                     for e in links if "evidence" in e},
        "pins": [ids[n] for n in pins],
        "groups": [ids[n] for n in ("四念処", "四正勤", "四神足", "五根", "五力", "七覚支", "八正道")],
    }
    if axes is not None:
        terms["axes"] = axes
    if relations:
        terms["relations"] = relations
    return dict(version=1, terms=terms, native=render_map(doc, pins[0]),
                css="\n".join((ROOT / "structdoc" / name).read_text(encoding="utf8")
                              for name in ("nenmap.css", "axes.css")),
                js="\n".join((ROOT / "structdoc" / name).read_text(encoding="utf8")
                             for name in ("relations.js", "axes.js", "nenmap.js")))


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
