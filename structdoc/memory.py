"""Evidence-gated, recursive memory over a user-owned StructDoc YAML document.

Only immutable claims and events are stored. Scope bindings, indexes and
optimization decisions are derived, so a failed/stale observation cannot leave
a previously materialized index active.
"""
from collections import Counter, defaultdict
from pathlib import Path
import copy
import json
import re

import yaml

from .core import Document, DocumentError, digest
from .graph import render_map

SCHEMA = "structdoc.memory/v1"
FACULTIES = ("faith", "effort", "mindfulness", "concentration", "wisdom")
GOVERNANCE = ("right_view", "right_intention", "right_speech", "right_action",
              "right_livelihood", "right_effort", "right_mindfulness", "right_concentration")
EFFORTS = ("prevent", "abandon", "develop", "maintain")
FACETS = ("body", "feeling", "mind", "dhamma")
RESOURCES = ("goal", "effort", "focus", "investigation")
COUNTERMEASURES = {
    "faith": "Verify sources and assumptions before reuse.",
    "effort": "Add a regression test and validate the corrective procedure.",
    "mindfulness": "Repair the index or retrieve missing mandatory information.",
    "concentration": "Narrow scope and reading budgets; remove unrelated context.",
    "wisdom": "Check the causal explanation against counterexamples.",
}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
METRICS = ("tokens", "baseline_tokens", "calls", "baseline_calls")
DEFAULT_POLICY = {"min_support": 2, "min_evaluations": 2, "min_branches": 2}
NEXT_ACTIONS = {
    "independent_support": "Record another independent chat and source.",
    "scope_breadth": "Validate the claim in another branch; do not broaden it yet.",
    "independent_evaluation": "Run independent evaluation cases with evidence.",
    "stale_or_unverified_support": "Refresh the source or record a new observation.",
    "stale_or_nonindependent_evaluation": "Rerun the case with distinct current evidence.",
    "evaluation_failure": "Investigate the failure and test a corrected case.",
    "explicit_retirement": "Keep the history; do not retrieve this binding.",
    "conflicting_claims": "Compare the evidence and retire or narrow the unsuitable claim.",
    "cost_regression": "Reduce retrieval cost without losing required information.",
}
FACULTY_NAMES = dict(zip(FACULTIES, ("信根・信力", "精進根・精進力", "念根・念力", "定根・定力", "慧根・慧力")))


def fail(message):
    raise DocumentError("MEMORY: " + message)


def fields(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys() or set(value) - set(required) - set(optional):
        fail("Invalid fields; required: " + ", ".join(required))
    return value


def text(value, label, maximum=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        fail("Invalid " + label)
    return value.strip()


def identifier(value, label):
    if not isinstance(value, str) or not ID.fullmatch(value):
        fail("Invalid " + label)
    return value


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        fail(f"{label} must be an integer in {low}..{high}")
    return value


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def claim_id(claim):
    return "m-" + digest(canonical(claim).encode("utf-8"))[:24]


def ancestors(scope):
    parts = scope.split("/")
    return ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]


def compact_size(value):
    return len(canonical(value))


def normalize_content(value):
    fields(value, ("summary",), ("problem", "root_cause", "target", "steps"))
    output = {"summary": text(value["summary"], "summary", 1000)}
    problem_fields = {"problem", "root_cause", "target", "steps"}
    if problem_fields & value.keys():
        if not problem_fields <= value.keys():
            fail("A problem needs problem, root_cause, target and steps")
        for key in ("problem", "root_cause", "target"):
            output[key] = text(value[key], key, 1000)
        steps = value["steps"]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
            fail("steps must contain 1..12 items")
        output["steps"] = [text(s, "step", 500) for s in steps]
    return output


def normalize_claim(faculty, topic, content):
    if faculty not in FACULTIES:
        fail("Unknown faculty")
    return {"kind": "claim", "faculty": faculty, "topic": text(topic, "topic", 120),
            "content": normalize_content(content)}


def small_mapping(value, keys, label):
    fields(value, (), keys)
    return {k: text(v, label, 1000) for k, v in value.items()}


def metrics(value):
    fields(value, (), METRICS)
    for k, v in value.items():
        integer(v, 0, 10**9, k)
    for a, b in (("tokens", "baseline_tokens"), ("calls", "baseline_calls")):
        if (a in value) != (b in value):
            fail("Metrics must include both measured and baseline values")
    return value


def dump(value):
    class Dumper(yaml.SafeDumper):
        def ignore_aliases(self, data):
            return True
    return yaml.dump(value, Dumper=Dumper, allow_unicode=True, sort_keys=False)


def latest_records(records, kind, key):
    """An evaluation/decision can replace only the latest event of its own chain."""
    groups = defaultdict(dict)
    for rid, row in records.items():
        if row["kind"] == kind:
            groups[key(row)][rid] = row
    result = {}
    for group, members in groups.items():
        replaced = set()
        for rid, row in members.items():
            prev = row.get("supersedes")
            if prev is not None:
                if prev not in members or prev == rid or prev in replaced:
                    fail("Invalid or forked supersedes chain")
                replaced.add(prev)
        heads = set(members) - replaced
        if len(heads) != 1:
            fail("Repeated case/decision requires explicit supersedes")
        head = next(iter(heads))
        seen = set()
        cursor = head
        while cursor is not None and cursor not in seen:
            seen.add(cursor)
            cursor = members[cursor].get("supersedes")
        if cursor is not None or seen != set(members):
            fail("Cyclic or disconnected supersedes chain")
        result[group] = head
    return result


class Ledger:
    """A validated snapshot, including a per-run cache of source documents."""

    def __init__(self, workspace, file):
        self.workspace = workspace
        self.file = file
        self.doc = workspace.load(file)
        self.sources = {}
        try:
            data = yaml.safe_load(self.doc.source)
        except yaml.YAMLError as exc:
            raise DocumentError("MEMORY: Invalid YAML") from exc
        fields(data, ("schema", "project", "records"))
        if data["schema"] != SCHEMA or self.doc.format != "yaml":
            fail("Expected schema: " + SCHEMA)
        project = fields(data["project"], ("id", "governance"), ("policy",))
        self.project = identifier(project["id"], "project id")
        self.governance = fields(project["governance"], GOVERNANCE)
        for k, v in self.governance.items():
            text(v, k, 1000)
        policy = fields(project.get("policy", {}), (), DEFAULT_POLICY)
        self.policy = {k: integer(policy.get(k, v), 2, 20, k) for k, v in DEFAULT_POLICY.items()}
        self.records = data["records"]
        if not isinstance(self.records, dict):
            fail("records must be a mapping")
        self.validate()

    def scope(self, value):
        if not isinstance(value, str) or len(value) > 240:
            fail("Invalid scope")
        parts = value.split("/")
        if len(parts) > 12 or parts[0] != self.project or not all(ID.fullmatch(p) for p in parts):
            fail("Scope must start at project id and use slash-separated identifiers")
        return value

    def source_shape(self, source, stored):
        fields(source, ("file", "selector", "digest") if stored else ("file", "selector"),
               ("occurrence",) if stored else ("occurrence", "digest"))
        text(source["file"], "source file", 1000)
        selector = source["selector"]
        if not isinstance(selector, list) or len(selector) > 100 or any(type(p) not in (str, int) for p in selector):
            fail("Invalid source selector")
        if "occurrence" in source:
            integer(source["occurrence"], 1, 10**9, "occurrence")
        if "digest" in source and (not isinstance(source["digest"], str) or not re.fullmatch(r"[0-9a-f]{64}", source["digest"])):
            fail("Invalid source digest")
        return source

    def source_digest(self, source):
        path = self.workspace.resolve(source["file"])
        if path == self.doc.file:
            fail("Evidence cannot reference its own memory ledger")
        # Resolve first so aliases of the same path share one snapshot.
        if path not in self.sources:
            self.sources[path] = self.workspace.load(source["file"])
        doc = self.sources[path]
        selected = doc.select(source["selector"], source.get("occurrence"))
        if len(selected) != 1:
            fail("Ambiguous source; specify occurrence")
        node = selected[0]
        if not source["selector"]:
            value = doc.source
        else:
            value = doc.content(node) if doc.format == "markdown" else doc.source[node.start:node.end]
        # Git checkout may use CRLF on Windows; line endings are not evidence drift.
        return digest(value.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8"))

    def evidence(self, values, stored=False):
        if not isinstance(values, list) or len(values) > 16:
            fail("sources must contain at most 16 source locators")
        output = []
        for source in values:
            source = self.source_shape(source, stored)
            if not stored:
                actual = self.source_digest(source)
                if "digest" in source and source["digest"] != actual:
                    fail("VERSION_CONFLICT: source changed")
                source = {**source, "file": self.workspace.resolve(source["file"]).relative_to(self.workspace.root).as_posix(),
                          "occurrence": source.get("occurrence", 1), "digest": actual}
            output.append(source)
        if len({canonical(s) for s in output}) != len(output):
            fail("Duplicate evidence")
        return output

    def fresh(self, row):
        if not row.get("sources"):
            return False
        try:
            return all(self.source_digest(s) == s["digest"] for s in row["sources"])
        except (ValueError, OSError):
            return False

    def validate_event(self, row, stored=False):
        kind = row.get("kind") if isinstance(row, dict) else None
        common = ("kind", "claim", "scope")
        if kind == "observation":
            fields(row, (*common, "chat", "sources"), ("facets", "effort", "resources"))
            if text(row["chat"], "chat", 160) != row["chat"]:
                fail("Chat identifier must not have surrounding whitespace")
            if "effort" in row and row["effort"] not in EFFORTS:
                fail("Unknown effort")
            small_mapping(row.get("facets", {}), FACETS, "facet")
            small_mapping(row.get("resources", {}), RESOURCES, "resource")
        elif kind == "evaluation":
            fields(row, (*common, "case", "passed", "required_complete", "sources"), ("metrics", "supersedes", "evaluator"))
            if text(row["case"], "case", 160) != row["case"]:
                fail("Case identifier must not have surrounding whitespace")
            if type(row["passed"]) is not bool or type(row["required_complete"]) is not bool:
                fail("Evaluation flags must be booleans")
            metrics(row.get("metrics", {}))
            if "evaluator" in row and row["evaluator"] not in ("human", "ai", "automation"):
                fail("Unknown evaluator")
        elif kind == "decision":
            fields(row, (*common, "action", "reason"), ("supersedes",))
            if row["action"] not in ("retire", "reinstate"):
                fail("Unknown decision")
            text(row["reason"], "reason", 1000)
        else:
            fail("Unknown event kind")
        self.scope(row["scope"])
        identifier(row["claim"], "claim")
        referenced = self.records.get(row["claim"])
        if not isinstance(referenced, dict) or referenced.get("kind") != "claim":
            fail("Unknown claim")
        if "supersedes" in row:
            identifier(row["supersedes"], "supersedes")
        if kind != "decision":
            row = {**row, "sources": self.evidence(row["sources"], stored)}
        return row

    def validate(self):
        for rid, row in self.records.items():
            identifier(rid, "record id")
            if not isinstance(row, dict):
                fail("Invalid record")
            if row.get("kind") == "claim":
                fields(row, ("kind", "faculty", "topic", "content"))
                normalized = normalize_claim(row["faculty"], row["topic"], row["content"])
                if row != normalized or rid != claim_id(normalized):
                    fail("Claim content or stable ID changed; submit a new claim")
            else:
                if rid.startswith("m-"):
                    fail("m- prefix reserved for claims")
                self.validate_event(row, stored=True)
        self.evaluations = latest_records(self.records, "evaluation",
            lambda r: (r["scope"], r["claim"], r["case"]))
        self.decisions = latest_records(self.records, "decision",
            lambda r: (r["scope"], r["claim"]))

    def add(self, event):
        """Normalize an event into the snapshot; no I/O writes."""
        if not isinstance(event, dict):
            fail("Expected an event object")
        event = copy.deepcopy(event)
        rid = identifier(event.pop("id", None), "event id")
        if rid.startswith("m-"):
            fail("m- prefix reserved for claims")
        if event.get("kind") == "observation" and "claim" not in event:
            claim = normalize_claim(event.pop("faculty", None), event.pop("topic", None),
                                    event.pop("content", None))
            cid = claim_id(claim)
            if cid in self.records and self.records[cid] != claim:
                fail("Claim ID collision")
            self.records[cid] = claim
            event["claim"] = cid
        row = self.validate_event(event)
        # A reported failure may be recorded without proof, but cannot be
        # erased by an unevidenced passing rerun.
        if row["kind"] == "evaluation" and "supersedes" in row and not row["sources"]:
            fail("Superseding an evaluation requires source evidence")
        existing = self.records.get(rid)
        if existing is not None and existing != row:
            fail("Event ID already exists; use a new ID")
        if existing is None and "supersedes" in row:
            key = ((row["scope"], row["claim"], row["case"]) if row["kind"] == "evaluation"
                   else (row["scope"], row["claim"]))
            heads = self.evaluations if row["kind"] == "evaluation" else self.decisions
            if heads.get(key) != row["supersedes"]:
                fail("Supersedes must target the current event")
        self.records[rid] = row
        self.validate()
        return {"id": rid, "claim": row["claim"], "kind": row["kind"]}

    def evidence_keys(self, row):
        return {(self.workspace.resolve(src["file"]).relative_to(self.workspace.root).as_posix(),
                 tuple(src["selector"]), src.get("occurrence", 1)) for src in row["sources"]}

    @staticmethod
    def novel_evidence(keys, seen):
        def overlaps(a, b):
            if a[0] != b[0]:
                return False
            if a[1] == b[1]:
                return not a[1] or a[2] == b[2]
            # Treat a subtree and its ancestor as overlapping, conservatively.
            return a[1][:len(b[1])] == b[1] or b[1][:len(a[1])] == a[1]
        return any(not any(overlaps(key, other) for other in seen) for key in keys)

    def independent_support(self, ids):
        # An identical source location or chat must not inflate support.
        seen_chats, seen_sources, chosen = set(), set(), set()
        for rid in sorted(ids):
            row = self.records[rid]
            keys = self.evidence_keys(row)
            if row["chat"] not in seen_chats and self.novel_evidence(keys, seen_sources):
                chosen.add(rid)
                seen_chats.add(row["chat"])
                seen_sources.update(keys)
        return chosen, seen_chats, seen_sources

    def derive(self):
        """Bottom-up fixed point: only active child bindings can support a parent.

        A claim is stored once regardless of the number of scopes. Evidence
        remains linked by IDs and is never counted twice across descendants.
        """
        direct = defaultdict(lambda: defaultdict(set))
        children = defaultdict(set)
        scopes = {self.project}
        evals = defaultdict(list)
        extra = defaultdict(set)
        for (scope, cid, _), eid in self.evaluations.items():
            evals[scope, cid].append(eid)
            extra[scope].add(cid)
        for scope, cid in self.decisions:
            extra[scope].add(cid)
        for rid, row in self.records.items():
            if row["kind"] == "claim":
                continue
            for s in ancestors(row["scope"]):
                scopes.add(s)
                if "/" in s:
                    children[s.rsplit("/", 1)[0]].add(s)
            if row["kind"] == "observation":
                direct[row["scope"]][row["claim"]].add(rid)
        freshness = {}
        def fresh(rid):
            if rid not in freshness:
                freshness[rid] = self.fresh(self.records[rid])
            return freshness[rid]
        bindings = defaultdict(dict)
        for scope in sorted(scopes, key=lambda x: (-x.count("/"), x)):
            # Direct evidence and active descendants create distinct branches.
            inherited = defaultdict(dict)
            for child in sorted(children[scope]):
                for cid, b in bindings[child].items():
                    if b["status"] == "active":
                        inherited[cid][child] = b
            cids = set(direct[scope]) | set(inherited) | extra[scope]
            variants = defaultdict(set)
            for cid in sorted(cids):
                claim = self.records[cid]
                local = direct[scope][cid]
                valid_local = {rid for rid in local if fresh(rid)}
                possible = valid_local.union(*(b["_support"] for b in inherited[cid].values()))
                support, chats, used_sources = self.independent_support(possible)
                direct_support = bool(support & valid_local)
                child_support = {child for child, b in inherited[cid].items() if support & b["_support"]}
                evaluated_sources = set().union(*(b["_evaluation_sources"] for b in inherited[cid].values()))
                used_sources.update(evaluated_sources)
                used_cases = set().union(*(b["_cases"] for b in inherited[cid].values()))
                cases = evals[scope, cid]
                passed, failed, unverified = [], [], []
                for eid in sorted(cases):
                    ev = self.records[eid]
                    if not ev["passed"] or not ev["required_complete"]:
                        failed.append(eid)
                    elif not fresh(eid) or ev["case"] in chats or ev["case"] in used_cases:
                        unverified.append(eid)
                    else:
                        keys = self.evidence_keys(ev)
                        if not self.novel_evidence(keys, used_sources):
                            unverified.append(eid)
                        else:
                            passed.append(eid)
                            used_sources.update(keys)
                            evaluated_sources.update(keys)
                            used_cases.add(ev["case"])
                decision = self.records.get(self.decisions.get((scope, cid)), {})
                reasons = []
                if len(chats) < self.policy["min_support"]:
                    reasons.append("independent_support")
                if not direct_support and len(child_support) < self.policy["min_branches"]:
                    reasons.append("scope_breadth")
                if len(passed) < self.policy["min_evaluations"]:
                    reasons.append("independent_evaluation")
                if local - valid_local:
                    reasons.append("stale_or_unverified_support")
                if unverified:
                    reasons.append("stale_or_nonindependent_evaluation")
                if failed:
                    reasons.append("evaluation_failure")
                cost = {}
                for key in ("tokens", "calls"):
                    pairs = [self.records[eid].get("metrics", {}) for eid in passed
                             if key in self.records[eid].get("metrics", {})]
                    if pairs:
                        cost[key] = {"measured": sum(p[key] for p in pairs),
                                     "baseline": sum(p["baseline_" + key] for p in pairs),
                                     "pairs": len(pairs)}
                if any(m["measured"] > m["baseline"] for m in cost.values()):
                    reasons.append("cost_regression")
                if decision.get("action") == "retire":
                    status = "retired"
                    reasons.append("explicit_retirement")
                elif failed or unverified:
                    status = "suspended"
                elif any(r != "stale_or_unverified_support" for r in reasons):
                    status = "candidate"
                else:
                    status = "active"
                b = {"id": cid, "scope": scope, "faculty": claim["faculty"], "topic": claim["topic"],
                     "status": status, "support": len(chats), "passed": len(passed), "failed": len(failed),
                     "branches": len(child_support) + direct_support, "reasons": reasons, "cost": cost,
                     "_support": support, "_observed": local | possible, "_passed": passed,
                     "_parents": sorted(child_support), "_evaluation_sources": evaluated_sources,
                     "_cases": used_cases}
                bindings[scope][cid] = b
                if support and status != "retired":
                    variants[(claim["faculty"], claim["topic"].casefold())].add(cid)
            for group in variants.values():
                if len(group) > 1:
                    for cid in group:
                        b = bindings[scope][cid]
                        b["status"] = "conflict"
                        b["reasons"].append("conflicting_claims")
        return bindings, freshness


def public_binding(binding):
    return {k: v for k, v in binding.items() if not k.startswith("_")}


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
        applied = self.workspace.apply(file, ["records"], content, version)
        return {**applied, **result}

    def cycle(self, file, scope=None, limit=64):
        ledger = Ledger(self.workspace, file)
        integer(limit, 1, 256, "limit")
        if scope is not None:
            ledger.scope(scope)
        bindings, _ = ledger.derive()
        items = [public_binding(b) for s in sorted(bindings) if scope is None or s == scope
                 for b in bindings[s].values()]
        items.sort(key=lambda b: (b["status"] == "active", b["scope"], b["faculty"], b["topic"], b["id"]))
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
        return {"version": ledger.doc.version, "project": ledger.project, "policy": ledger.policy,
                "scope": scope, "counts": dict(Counter(b["status"] for b in items)),
                "bindings": items[:limit], "truncated": len(items) > limit,
                "trends": trends, "measurements": measurements, "evaluators": dict(evaluators),
                "optimization": optimization}

    def recall(self, file, scope, query="", faculty=None, limit=12, max_chars=12000):
        ledger = Ledger(self.workspace, file)
        scope = ledger.scope(scope)
        integer(limit, 1, 64, "limit")
        integer(max_chars, 256, 200000, "max_chars")
        if not isinstance(query, str) or len(query) > 1000 or faculty is not None and faculty not in FACULTIES:
            fail("Invalid query or faculty")
        bindings, _ = ledger.derive()
        groups = defaultdict(list)
        for s in reversed(ancestors(scope)):
            for cid, b in bindings[s].items():
                if faculty is not None and b["faculty"] != faculty:
                    continue
                groups[(b["faculty"], b["topic"].casefold())].append(b)
        result = {"version": ledger.doc.version, "scope": scope, "governance": ledger.governance,
                  "memories": [], "blocked": [], "truncated": False}
        # No partial claims or truncated mandatory project governance.
        if compact_size({**result, "truncated": False}) > max_chars:
            fail("Budget cannot hold mandatory governance; increase max_chars")
        def relevance(group):
            rows = groups[group]
            q = query.casefold()
            if not any(q in canonical({"id": b["id"], **ledger.records[b["id"]]}).casefold() for b in rows):
                return None
            exact = any(q in (b["id"].casefold(), b["topic"].casefold()) for b in rows)
            active = [b for b in rows if b["status"] == "active"]
            return (not exact, not bool(active), -max(b["scope"].count("/") for b in rows),
                    -max((b["passed"] for b in active), default=0), group)
        ranked = [(rank, group) for group in groups if (rank := relevance(group)) is not None]
        for _, group in sorted(ranked):
            rows = groups[group]
            active = [b for b in rows if b["status"] == "active"]
            # Different applicable claims or a nearer negative result must not
            # be hidden by a successful ancestor.
            best = active[0] if active else None
            def blocks(b):
                if best is None:
                    return True
                if b["status"] == "retired" and b["id"] != best["id"]:
                    return False
                return ((b["id"] != best["id"] and b["support"] > 0) or
                        (b["scope"].count("/") >= best["scope"].count("/") and
                         (b["status"] in ("conflict", "suspended", "retired") or
                          "cost_regression" in b["reasons"])))
            blockers = [b for b in rows if blocks(b)]
            if best and not blockers:
                key = "memories"
                row = {"id": best["id"], "scope": best["scope"], "faculty": best["faculty"],
                       "topic": best["topic"], "content": ledger.records[best["id"]]["content"]}
            else:
                key = "blocked"
                row = {"faculty": group[0], "topic": rows[0]["topic"],
                       "candidates": [{"id": b["id"], "scope": b["scope"], "status": b["status"],
                                       "reasons": b["reasons"]} for b in blockers[:8]],
                       "truncated": len(blockers) > 8}
            if len(result["memories"]) + len(result["blocked"]) >= limit:
                result["truncated"] = True
                break
            result[key].append(row)
            if compact_size({**result, "truncated": False}) > max_chars:
                result[key].pop()
                result["truncated"] = True
                break
        return result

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
        bindings, _ = ledger.derive()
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
        for b in rows[:limit]:
            parent = root
            for scope_name in ancestors(b["scope"])[1:]:
                sid = label("Scope", scope_name.split("/")[-1], scope_name)
                nodes.setdefault(sid, {"summary": scope_name, "parent_part_of": ["[[" + parent + "]]"]})
                parent = sid
            cid = b["id"]
            claim = ledger.records[cid]
            name = label("Rule", claim["topic"], cid)
            row = nodes.setdefault(name, {"summary": cid + "\n" + claim["content"]["summary"],
                                           "parent_part_of": [], "index": ["[[" + FACULTY_NAMES[b["faculty"]] + "]]"]})
            row["parent_part_of"].append("[[" + parent + "]]")
            row["summary"] += "\n" + b["scope"] + ": " + b["status"]
        if len(rows) > limit:
            nodes[root]["summary"] += f" (showing {limit}/{len(rows)} bindings)"
        graph = {"schema": "structdoc.graph/v2", "pins": [root], "nodes": nodes}
        return render_map(Document(Path("memory-map.yaml"), dump(graph).encode("utf-8")))
