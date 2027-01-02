"""Public API for StructDoc project memory."""
from collections import Counter, defaultdict
from pathlib import Path
import re

from .archive import load_snapshot, save_snapshots
from .catalog import Catalog
from .core import Document, digest
from .graph import render_map
from .ledger import (COUNTERMEASURES, FACULTIES, FACULTY_NAMES, NEXT_ACTIONS,
                     Ledger, ancestors, dump, fail, identifier, integer,
                     public_binding, source_hash)
from .replay import optimize


def next_step(items, pending, catalog, scope, last):
    """Pick one task, prioritizing known failures over gathering more support."""
    def binding_issue(*priorities):
        for reason in priorities:
            for item in items:
                if item["status"] not in ("retired", "active") and reason in item["reasons"]:
                    return {"reason": reason, "claim": item["id"], "scope": item["scope"],
                            "action": NEXT_ACTIONS[reason]}

    issue = binding_issue("evaluation_failure", "conflicting_claims", "stale_or_nonindependent_evaluation",
                          "cost_regression", "stale_or_unverified_support")
    if issue:
        return issue
    if pending:
        rid = pending[0]
        row = catalog.ledger.records[rid]
        return {"reason": "unlinked_experience", "experience": rid, "scope": row["scope"],
                "action": "Check the source and link a reusable observation if justified."}
    for (s, cid), concept in catalog.concepts.items():
        if (scope is None or s == scope) and concept["review"] in ("stale", "draft"):
            return {"reason": "concept_review", "claim": cid, "scope": s, "event": concept["id"],
                    "action": "Check meaning, aliases and evidence before certification."}
    issue = binding_issue("independent_support", "scope_breadth", "independent_evaluation")
    if issue:
        return issue
    if last:
        return {"reason": last["status"], "experiment": last["id"], "action": last["next"]}
    return {"reason": "stop", "action": "Resume when new evidence or a replay plan is available."}


class Memory:
    """Shared memory API used by CLI, HTTP, MCP and Python."""
    def __init__(self, workspace):
        self.workspace = workspace

    @staticmethod
    def payload(ledger, event):
        """Append to existing block YAML without reserializing old records."""
        old_keys = set(ledger.records)
        result = ledger.add(event)
        additions = {k: v for k, v in ledger.records.items() if k not in old_keys}
        if additions and result["kind"] == "optimization":
            # Receipts have no effect on the catalog. Replay with the original document version.
            row = additions[result["id"]]
            if row["ledger_version"] != ledger.doc.version:
                fail("VERSION_CONFLICT: replay the current memory ledger")
            report = optimize(ledger, row["plan"], row["plan_version"])
            if report["event"] != event:
                fail("VERSION_CONFLICT: optimization result changed")
        node = ledger.doc.select(["records"])[0]
        raw = ledger.doc.source[node.start:node.end]
        col = node.yaml_node.start_mark.column
        lines = raw.splitlines(keepends=True)
        raw = lines[0] + "".join(x[min(col, len(x) - len(x.lstrip(" "))):]
                                 for x in lines[1:])
        if not additions:
            return result, raw
        if not old_keys or node.yaml_node.flow_style:
            return result, dump(ledger.records)
        following = ledger.doc.source[node.end:].split("\n", 1)[0]
        if following.lstrip().startswith("#"):
            fail("Move the final inline record comment to its own line before appending")
        return result, raw.rstrip("\r\n") + "\n" + dump(additions)

    def preview(self, file, event, version=None, max_diff=12000):
        ledger = Ledger(self.workspace, file)
        if version is not None and version != ledger.doc.version:
            fail("VERSION_CONFLICT: reread the memory ledger")
        result, content = self.payload(ledger, event)
        change = self.workspace.preview(file, ["records"], content, version=ledger.doc.version, max_diff=max_diff)
        return {**change, **result}

    def apply(self, file, event, version, expected):
        if not version or not expected:
            fail("Preview version and new_version are required")
        ledger = Ledger(self.workspace, file)
        if ledger.doc.version != version:
            fail("VERSION_CONFLICT: reread the memory ledger")
        result, content = self.payload(ledger, event)
        change = self.workspace.preview(file, ["records"], content, version=version)
        if change["new_version"] != expected:
            fail("VERSION_CONFLICT: event or evidence changed since preview")
        # Never publish a record referencing an incomplete private snapshot.
        save_snapshots(self.workspace.root, ledger.snapshots)
        applied = self.workspace.apply(file, ["records"], content, version)
        return {**applied, **result}

    def raw(self, file, experience, source=0, offset=0, max_chars=1200):
        """Read one verified fragment only on explicit request, even after source drift."""
        ledger = Ledger(self.workspace, file)
        row = ledger.records.get(identifier(experience, "experience"), {})
        if row.get("kind") != "experience":
            fail("Unknown experience")
        integer(source, 0, len(row["sources"]) - 1, "source")
        integer(max_chars, 1, 200000, "max_chars")
        locator = row["sources"][source]
        value = load_snapshot(self.workspace.root, row["snapshots"][source])
        if source_hash(value) != locator["digest"]:
            fail("Archive does not match recorded source")
        integer(offset, 0, len(value), "offset")
        end = offset + max_chars
        return {"experience": experience, "source": source, "offset": offset,
                "content": value[offset:end], "source_current": ledger.fresh({"sources": [locator]}),
                "truncated": end < len(value), "next_offset": end if end < len(value) else None}

    def cycle(self, file, scope=None, limit=64, brief=False):
        ledger = Ledger(self.workspace, file)
        integer(limit, 1, 256, "limit")
        if type(brief) is not bool:
            fail("brief must be a boolean")
        if scope is not None:
            ledger.scope(scope)
        catalog = Catalog(ledger)
        bindings = catalog.bindings
        items = [public_binding(b) for s in sorted(bindings) if scope is None or s == scope
                 for b in bindings[s].values()]
        items.sort(key=lambda b: (b["status"] == "active", b["scope"], b["faculty"], b["topic"], b["id"]))
        linked = {r.get("experience") for r in ledger.records.values()}
        pending = [rid for rid, row in ledger.records.items() if row["kind"] == "experience"
                   and rid not in linked and (scope is None or row["scope"] == scope)]
        reviews = Counter(c["review"] for c in catalog.concepts.values()
                          if scope is None or c["scope"] == scope)
        last = next(({"id": rid, **row} for rid, row in reversed(ledger.records.items())
                     if row["kind"] == "optimization" and (scope is None or row["scope"] == scope)), None)
        summary = {"version": ledger.doc.version, "project": ledger.project, "scope": scope,
                   "counts": dict(Counter(b["status"] for b in items)),
                   "next": next_step(items, pending, catalog, scope, last)}
        if brief:
            return summary
        trends = {f: {"failed": 0, "countermeasure": COUNTERMEASURES[f]} for f in FACULTIES}
        measurements = {k: {"measured": 0, "baseline": 0, "pairs": 0} for k in ("tokens", "calls")}
        evaluators = defaultdict(lambda: {"accepted_passes": 0, "reported_failures": 0, "unverified": 0})
        counted = {eid for s in bindings if scope is None or s == scope
                   for b in bindings[s].values() for eid in b["_passed"]}
        for (s, cid, _), eid in ledger.evaluations.items():
            if scope is not None and scope != s:
                continue
            ev = ledger.records[eid]
            faculty = ledger.records[cid]["faculty"]
            actor = evaluators[ev.get("evaluator", "unspecified")]
            if not ev["passed"] or not ev["required_complete"]:
                trends[faculty]["failed"] += 1
                actor["reported_failures"] += 1
            elif eid in counted:
                actor["accepted_passes"] += 1
            else:
                actor["unverified"] += 1
            if eid not in counted:
                continue
            for k, m in measurements.items():
                values = ev.get("metrics", {})
                if k in values:
                    m["measured"] += values[k]
                    m["baseline"] += values["baseline_" + k]
                    m["pairs"] += 1
        reasons = Counter(reason for b in items for reason in b["reasons"])
        optimization = [{"reason": reason, "count": count, "action": NEXT_ACTIONS[reason]}
                        for reason, count in sorted(reasons.items())]
        return {**summary, "policy": ledger.policy,
                "bindings": items[:limit], "truncated": len(items) > limit,
                "trends": trends, "measurements": measurements, "evaluators": dict(evaluators),
                "optimization": optimization, "last_experiment": last, "concept_reviews": dict(reviews),
                "pending_experiences": {"count": len(pending), "ids": pending[:limit],
                                        "truncated": len(pending) > limit}}

    def index(self, file, scope, query="", faculty=None, limit=12, max_chars=6000):
        return Catalog(Ledger(self.workspace, file)).index(scope, query, faculty, limit, max_chars)

    def optimize(self, file, plan, expected_plan=None):
        return optimize(Ledger(self.workspace, file), plan, expected_plan)

    def recall(self, file, scope, query="", faculty=None, limit=12, max_chars=12000, profile="full"):
        return Catalog(Ledger(self.workspace, file)).recall(scope, query, faculty, limit, max_chars, profile)

    def inspect(self, file, claim, scope=None, limit=24):
        ledger = Ledger(self.workspace, file)
        integer(limit, 1, 100, "limit")
        identifier(claim, "claim")
        if ledger.records.get(claim, {}).get("kind") != "claim":
            fail("Unknown claim")
        if scope is not None:
            ledger.scope(scope)
        bindings, _ = ledger.derive()
        selected = [b for s in sorted(bindings) if scope is None or s == scope
                    for cid, b in bindings[s].items() if cid == claim]
        support = set().union(*(b["_observed"] for b in selected))
        ids = set(support)
        for rid, row in ledger.records.items():
            if row.get("claim") == claim and (scope is None or row["scope"] == scope):
                ids.add(rid)
        ids.update(ledger.records[rid]["experience"] for rid in list(ids)
                   if "experience" in ledger.records[rid])
        events = []
        for rid in sorted(ids)[:limit]:
            row = ledger.records[rid]
            events.append({"id": rid, **row, "evidence_current": ledger.fresh(row) if "sources" in row else None})
        return {"version": ledger.doc.version, "id": claim, "claim": ledger.records[claim],
                "bindings": [{**public_binding(b), "derived_from_scopes": b["_parents"]} for b in selected[:limit]],
                "events": events, "truncated": len(ids) > limit or len(selected) > limit}

    def map(self, file, scope=None, limit=64):
        ledger = Ledger(self.workspace, file)
        integer(limit, 1, 64, "limit")
        if scope is not None:
            ledger.scope(scope)
        catalog = Catalog(ledger)
        bindings = catalog.bindings
        rows = [b for s in sorted(bindings) if scope is None or s == scope for b in bindings[s].values()]
        rows.sort(key=lambda b: (b["status"] != "active", b["scope"], b["id"]))
        def label(prefix, title, identity):
            clean = re.sub(r"[^\w .・()（）/+ー々-]", " ", title).strip()[:26]
            return prefix + " " + clean + " " + digest(identity.encode("utf-8"))[:10]
        root = label("Project", ledger.project, ledger.project)
        nodes = {root: {"summary": ledger.project + " / project governance"}}
        for faculty in FACULTIES:
            nodes[FACULTY_NAMES[faculty]] = {"summary": COUNTERMEASURES[faculty],
                                            "parent_part_of": ["[[" + root + "]]"]}
        names, links = {}, set()
        for b in rows[:limit]:
            parent = root
            for scope_name in ancestors(b["scope"])[1:]:
                sid = label("Scope", scope_name.split("/")[-1], scope_name)
                nodes.setdefault(sid, {"summary": scope_name, "parent_part_of": ["[[" + parent + "]]"]})
                parent = sid
            cid = b["id"]
            claim = ledger.records[cid]
            name = label("Rule", claim["topic"], cid)
            names[cid] = name
            row = nodes.setdefault(name, {"summary": cid + "\n" + claim["content"]["summary"],
                                           "parent_part_of": [], "index": ["[[" + FACULTY_NAMES[b["faculty"]] + "]]"]})
            row["parent_part_of"].append("[[" + parent + "]]")
            row["summary"] += "\n" + b["scope"] + ": " + b["status"]
            concept = catalog.concepts.get((b["scope"], cid))
            if concept and concept["review"] == "certified":
                row["summary"] += "\n" + " / ".join(concept["aliases"]) + "\n" + concept["metric"]
                links.update(tuple(sorted((cid, other))) for other in concept["related"])
        for a, b in sorted(links):
            if a in names and b in names:
                nodes[names[a]]["index"].append("[[" + names[b] + "]]")
        if len(rows) > limit:
            nodes[root]["summary"] += f" (showing {limit}/{len(rows)} bindings)"
        graph = {"schema": "structdoc.graph/v2", "pins": [root], "nodes": nodes}
        return render_map(Document(Path("memory-map.yaml"), dump(graph).encode("utf-8")))
