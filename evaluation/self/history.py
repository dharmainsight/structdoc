"""Rebuild the three development histories from scored local sessions, never from final tests."""
import argparse
import json
from pathlib import Path
import shutil

import yaml

from structdoc import Memory, Workspace
from .bench import compact, prepare, score

HERE = Path(__file__).parent
LEDGER = "development.yaml"


def append(memory, **event):
    change = memory.preview(LEDGER, event)
    if (change["truncated"] or change["match_count"] != 1 or not change["changed"]
            or event["id"] not in change["diff"]):
        raise ValueError("Unexpected preview")
    result = memory.apply(LEDGER, event, change["version"], change["new_version"])
    return result["claim"]


def rebuild(corpus, runs, destination):
    destination.mkdir(mode=0o700, parents=True)
    shutil.copyfile(HERE / LEDGER, destination / LEDGER)
    memory = Memory(Workspace(destination))
    sessions = set()
    batches = {}

    def evidence(variant, split):
        if (variant, split) in batches:
            return batches[variant, split]
        folder = runs / variant / split
        requests = prepare(corpus, split, variant)
        if compact(requests) != (folder / "inputs.json").read_text(encoding="utf-8"):
            raise ValueError("Prompt mismatch")
        raw = (folder / "outputs.jsonl").read_text(encoding="utf-8")
        report = score(requests, [json.loads(line) for line in raw.splitlines()], split)
        rows = {}
        for request, result in zip(requests, report["rows"]):
            if result["session"] in sessions:
                raise ValueError("Reused inference session")
            sessions.add(result["session"])
            rows[result["id"]] = {**request, **result}
        path = destination / f"{variant}-{split}.yaml"
        path.write_text(yaml.safe_dump(rows, allow_unicode=True, sort_keys=False, width=100000), encoding="utf-8")
        batches[variant, split] = rows
        return rows

    plans = yaml.safe_load((HERE / "rounds.yaml").read_text(encoding="utf-8"))
    for name, plan in plans.items():
        scope = "structdoc/retrieval/" + name
        parent = plan["parent"]
        for ref in plan["examples"]:
            origin, cid = ref.split(":") if ":" in ref else (parent, ref)
            item = evidence(origin, "train")[cid]
            raw_id = f"{name}-raw-{cid}"
            append(memory, id=raw_id, kind="experience", scope=scope, chat=item["session"], topic=plan["title"],
                   outcome="success" if item["pass"] else "failure",
                   sources=[{"file": origin + "-train.yaml", "selector": [cid]}])
            body = f"{cid}: {item['total']} tokens, supported={item['supported']}, correct={item['correct']}"
            claim = append(memory, id=f"{name}-obs-{cid}", kind="observation", scope=scope,
                           faculty="concentration", topic=plan["title"], experience=raw_id,
                           content={"summary": plan["prediction"]}, facets={"body": body, "dhamma": plan["issue"]})
        old = evidence(parent, "validation")
        for cid, row in evidence(name, "validation").items():
            append(memory, id=f"{name}-eval-{cid}", kind="evaluation", scope=scope, claim=claim,
                   case=cid, evaluator="automation", passed=row["correct"], required_complete=row["supported"],
                   metrics={"tokens": row["total"], "baseline_tokens": old[cid]["total"],
                            "calls": 1, "baseline_calls": 1},
                   sources=[{"file": v + "-validation.yaml", "selector": [cid]} for v in (name, parent)])
        print(compact(memory.cycle(LEDGER, scope, brief=True)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for argument in ("corpus", "runs", "destination"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    rebuild(args.corpus, args.runs, args.destination)
