"""Bounded, deterministic retrieval experiments. No model calls or policy writes."""

from collections import defaultdict
from statistics import mean
import yaml

from .core import digest
from .catalog import Catalog
from .ledger import (PROFILES, ancestors, canonical, compact_size, fail, fields,
                     identifier, integer, term, text)

PROTOCOL = "structdoc.replay/v1"
SPLITS = ("train", "validation", "test")
QUALITY_DELTA = 0.02
EFFICIENCY_GAIN = 0.05


def load_plan(ledger, path):
    doc = ledger.workspace.load(text(path, "plan file", 1000))
    if doc.format != "yaml" or doc.file == ledger.doc.file:
        fail("Expected a separate replay YAML file")
    try:
        plan = yaml.safe_load(doc.source)
    except yaml.YAMLError:
        fail("Invalid replay YAML")
    fields(plan, ("schema", "id", "scope", "baseline", "max_chars", "limit", "cases"))
    if identifier(plan["id"], "experiment id").startswith("m-"):
        fail("m- prefix reserved for claims")
    ledger.scope(plan["scope"])
    if plan["schema"] != PROTOCOL or plan["baseline"] not in PROFILES:
        fail("Invalid replay protocol or baseline")
    integer(plan["max_chars"], 256, 200000, "max_chars")
    integer(plan["limit"], 1, 64, "limit")
    cases = plan["cases"]
    if not isinstance(cases, list) or not 3 <= len(cases) <= 96:
        fail("Use 3..96 replay cases")
    groups, queries, ids = {}, set(), set()
    splits = defaultdict(list)
    for case in cases:
        fields(case, ("id", "split", "group", "scope", "query", "expected"), ("blocked", "forbidden"))
        cid = identifier(case["id"], "case id")
        group = term(identifier(case["group"], "source group"))
        query = term(text(case["query"], "query", 1000))
        split = case["split"]
        if plan["scope"] not in ancestors(ledger.scope(case["scope"])) or split not in SPLITS:
            fail("Invalid case scope or split")
        if cid in ids or query in queries or groups.setdefault(group, split) != split:
            fail("Repeated case/query or source group crossing splits")
        ids.add(cid)
        queries.add(query)
        expected = case["expected"]
        if not isinstance(expected, dict) or len(expected) > 64:
            fail("Expected a mapping of claim IDs to required text")
        for claim, fragments in expected.items():
            if not isinstance(fragments, list) or not 1 <= len(fragments) <= 12:
                fail("Each expected claim needs 1..12 required fragments")
            for fragment in fragments:
                text(fragment, "required fragment", 1000)
        for key in ("blocked", "forbidden"):
            values = case.get(key, [])
            if not isinstance(values, list) or len(values) > 64:
                fail("Invalid " + key)
            for value in values:
                identifier(value, key)
            if len(values) != len(set(values)) or set(values).intersection(expected):
                fail("Inconsistent " + key)
        for claim in [*expected, *case.get("blocked", []), *case.get("forbidden", [])]:
            if ledger.records.get(identifier(claim, "claim"), {}).get("kind") != "claim":
                fail("Unknown replay claim")
        splits[split].append(case)
    if set(splits) != set(SPLITS):
        fail("Require train, validation and test")
    return plan, doc.version, splits


def measure(catalog, plan, case, profile):
    result = catalog.recall(case["scope"], query=case["query"], profile=profile,
                            limit=plan["limit"], max_chars=plan["max_chars"])
    actual = {row["id"]: row["content"] for row in result["memories"]}
    blocked = {b["id"] for row in result["blocked"] for b in row["candidates"]}
    expected = case["expected"]
    errors = []
    if result["truncated"] or any(row["truncated"] for row in result["blocked"]):
        errors.append("truncated")
    if not set(expected) <= actual.keys():
        errors.append("missing_claim")
    if not set(case.get("blocked", [])) <= blocked:
        errors.append("missing_blocker")
    if set(case.get("forbidden", [])) & actual.keys() or (not expected and actual):
        errors.append("unexpected_claim")
    for cid in actual.keys() & expected.keys():
        # Match text only in the specified claim, never in governance or JSON keys.
        values = [v for value in actual[cid].values() for v in (value if isinstance(value, list) else [value])]
        if any(not any(fragment in v for v in values) for fragment in expected[cid]):
            errors.append("missing_detail")
            break
    total = len(actual) + len(expected)
    f1 = 2 * len(actual.keys() & expected.keys()) / total if total else 1.0
    return {"hard": errors, "quality": f1, "chars": compact_size(result), "blocked": blocked}


def compare(catalog, plan, cases, baseline, profile, train):
    failures, changes, savings = {}, [], []
    chars = 0
    for case, before in zip(cases, baseline):
        after = measure(catalog, plan, case, profile)
        chars += after["chars"]
        errors = after["hard"]
        if before["blocked"] - after["blocked"]:
            errors.append("hidden_blocker")
        if after["quality"] < before["quality"]:
            errors.append("quality_regression")
        if after["chars"] > before["chars"]:
            errors.append("cost_regression")
        if errors:
            failures[case["id"]] = errors
        changes.append(after["quality"] - before["quality"])
        savings.append(1 - after["chars"] / before["chars"])
    delta, gain = mean(changes), mean(savings)
    routes = []
    if not failures:
        if delta >= QUALITY_DELTA:
            routes.append("quality")
        if gain >= EFFICIENCY_GAIN:
            routes.append("efficiency")
    report = {"profile": profile, "cases": len(cases), "failed": len(failures),
              "baseline_chars": sum(m["chars"] for m in baseline), "chars": chars,
              "quality_delta": round(delta, 6), "mean_saving": round(gain, 6),
              "ceiling": mean(m["quality"] == 1 for m in baseline) >= 0.8, "routes": routes}
    if train:
        report["failures"] = dict(list(failures.items())[:8])
        report["truncated"] = len(failures) > 8
    return report


def optimize(ledger, path, expected_plan=None):
    plan, version, splits = load_plan(ledger, path)
    if expected_plan is not None and expected_plan != version:
        fail("VERSION_CONFLICT: replay plan changed")
    catalog = Catalog(ledger)
    baseline = plan["baseline"]
    profiles = [p for p in PROFILES if p != baseline]
    report = {"protocol": PROTOCOL, "baseline": baseline, "scope": plan["scope"],
              "plan_version": version, "version": ledger.doc.version, "id": plan["id"],
              "status": "rejected", "recommended": None, "routes": [],
              "next": "review_train_failures"}
    for split in SPLITS:
        cases = splits[split]
        before = [measure(catalog, plan, c, baseline) for c in cases]
        scores = [compare(catalog, plan, cases, before, p, split == "train") for p in profiles]
        if split == "train":
            report[split] = scores
            feasible = [r for r in scores if r["routes"]]
            if not feasible:
                if any(r["ceiling"] and not r["failed"] for r in scores):
                    report.update(status="needs_evaluator_review", next="add_harder_cases_next_plan")
                break
            winner = max(feasible, key=lambda r: (r["quality_delta"], r["mean_saving"]))
            profiles = [winner["profile"]]
            routes = set(winner["routes"])
        else:
            # Never search again on validation or test. Expose aggregate diagnostics only.
            report[split] = scores[0]
            routes.intersection_update(scores[0]["routes"])
            if not routes:
                report["next"] = "stop_and_collect_new_cases"
                break
    else:
        report.update(status="pilot_candidate", recommended=profiles[0], routes=sorted(routes),
                      next="review_with_independent_tasks")
    # Persist a compact receipt only on explicit preview/apply. It cannot activate a claim.
    report["event"] = {"id": plan["id"], "kind": "optimization", "scope": plan["scope"],
                       "plan": path, "plan_version": version, "ledger_version": ledger.doc.version,
                       "baseline": baseline, "recommended": report["recommended"], "status": report["status"],
                       "next": report["next"],
                       "report_digest": digest(canonical(report).encode("utf-8"))}
    return report
