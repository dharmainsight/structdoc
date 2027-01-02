"""Prepare a question batch or verify and score the corresponding model outputs."""
import argparse
import json
from pathlib import Path

import yaml

from structdoc import Workspace
from .excerpts import focus

CASES = yaml.safe_load(Path(__file__).with_name("cases.yaml").read_text(encoding="utf-8"))
VARIANTS = ("r0", "r1", "r2", "r3")


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def prepare(corpus, split, variant):
    ws = Workspace(corpus)
    rows = []
    for cid, file, heading, question, _, _ in CASES[split]:
        doc = ws.load(file)
        node, = [n for n in doc.root.walk() if n.label == heading]
        if variant == "r0":
            result = ws.read(file, list(node.path), depth=0)
            if result["truncated"]:
                raise ValueError("Baseline would be truncated")
        else:
            result = focus(doc, list(node.path), question, variant)
        rows.append({"id": cid, "question": question, "context": compact(result)})
    return rows


def score(inputs, outputs, split):
    cases = CASES[split]
    if len(cases) != len(inputs) or len(inputs) != len(outputs):
        raise ValueError("Incomplete batch")
    rows = []
    sessions = set()
    for (cid, file, heading, question, expected, anchor), request, output in zip(cases, inputs, outputs):
        if cid != request["id"] or cid != output["id"] or request["question"] != question:
            raise ValueError("Mismatched case")
        if output["session"] in sessions:
            raise ValueError("Session reused")
        sessions.add(output["session"])
        meter = output["meter"]
        if (output["input"] + output["output"] != output["total"] or
                len(output["ids"]) != output["output"] or
                meter["usedInputTokens"] + meter["usedOutputTokens"] != output["total"] - int(output["capped"])):
            raise ValueError("Token counts disagree")
        answer = output["answer"].strip().strip("`'\"").strip()
        correct = answer == expected and not output["capped"]
        supported = anchor in request["context"]
        rows.append({**output, "expected": expected, "source": file, "heading": heading,
                     "correct": correct, "supported": supported, "pass": correct and supported})
    metrics = ("input", "output", "total", "correct", "supported", "pass", "capped")
    return {"n": len(rows), **{k: sum(r[k] for r in rows) for k in metrics}, "rows": rows}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "score"])
    p.add_argument("variant", choices=VARIANTS)
    p.add_argument("split", choices=list(CASES))
    p.add_argument("corpus", type=Path)
    p.add_argument("runs", type=Path)
    args = p.parse_args()
    folder = args.runs / args.variant / args.split
    batch = prepare(args.corpus, args.split, args.variant)
    inputs = folder / "inputs.json"
    if args.action == "prepare":
        folder.mkdir(parents=True)
        inputs.write_text(compact(batch), encoding="utf-8")
        return
    if compact(batch) != inputs.read_text(encoding="utf-8"):
        raise ValueError("Changed prompts or corpus")
    output = (folder / "outputs.jsonl").read_text(encoding="utf-8")
    report = score(batch, [json.loads(line) for line in output.splitlines()], args.split)
    with (folder / "report.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print({k: v for k, v in report.items() if k != "rows"})


if __name__ == "__main__":
    main()
