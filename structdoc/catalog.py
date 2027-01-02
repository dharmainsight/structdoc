"""Scoped discovery and retrieval over a validated memory ledger."""
from collections import defaultdict

from .ledger import FACULTIES, PROFILES, ancestors, compact_size, fail, integer, term


class Catalog:
    """One validated, read-only snapshot shared across queries and replay cases."""

    def __init__(self, ledger):
        self.ledger = ledger
        self.bindings, _ = ledger.derive()
        self.concepts = {}
        self._views = {}
        self._content = {}
        for key, rid in ledger.concepts.items():
            row = ledger.records[rid]
            review = row["review"]
            if review == "certified" and not ledger.fresh(row):
                review = "stale"
            self.concepts[key] = {"id": rid, "review": review, "scope": row["scope"],
                                  "aliases": row["aliases"], "related": row["related"],
                                  "metric": row["metric"]}

    def visible(self, scope):
        self.ledger.scope(scope)
        if scope in self._views:
            return self._views[scope]
        groups = defaultdict(list)
        concepts = {}
        for s in reversed(ancestors(scope)):
            for cid, b in self.bindings[s].items():
                groups[b["faculty"], term(b["topic"])].append(b)
            # A nearer review, including a rejected or stale one, masks the parent.
            for (location, cid), concept in self.concepts.items():
                if location == s:
                    concepts.setdefault(cid, concept)
        visible_ids = {b["id"] for rows in groups.values() for b in rows}
        for cid, entry in concepts.items():
            concepts[cid] = {**entry, "related": [c for c in entry["related"] if c in visible_ids]}
        self._views[scope] = (groups, concepts)
        return self._views[scope]

    def content_matches(self, cid, query):
        if cid not in self._content:
            content = self.ledger.records[cid]["content"]
            self._content[cid] = tuple(term(v) for value in content.values()
                                       for v in (value if isinstance(value, list) else [value]))
        return any(query in v for v in self._content[cid])

    @staticmethod
    def resolve(rows):
        best = next((b for b in rows if b["status"] == "active"), None)

        def blocks(b):
            if best is None:
                return True
            if b["status"] == "retired" and b["id"] != best["id"]:
                return False
            return ((b["id"] != best["id"] and b["support"] > 0) or
                    (b["scope"].count("/") >= best["scope"].count("/") and
                     (b["status"] in ("conflict", "suspended", "retired") or
                      "cost_regression" in b["reasons"])))

        return best, [b for b in rows if blocks(b)]

    def lookup(self, scope, query, faculty=None, profile="full", discovery=False):
        if (not isinstance(query, str) or len(query) > 1000 or
                faculty is not None and faculty not in FACULTIES or profile not in PROFILES):
            fail("Invalid query, faculty or profile")
        groups, concepts = self.visible(scope)
        q = term(query)
        by_id = q in self.ledger.records and self.ledger.records[q]["kind"] == "claim"
        matches, exact_groups = [], set()
        for group, rows in groups.items():
            if faculty is not None and group[0] != faculty:
                continue
            best, blockers = self.resolve(rows)
            names = {group[1]}
            ids = {b["id"] for b in rows}
            if best and not blockers and not discovery:
                ids = {best["id"]}
            for cid in ids:
                concept = concepts.get(cid)
                if concept and (discovery or concept["review"] == "certified"):
                    names.update(term(a) for a in concept["aliases"])
            exact = q in ids or q in names
            if by_id and q not in ids:
                continue
            if not exact and not any(q in name for name in names):
                if profile in ("topic", "focused"):
                    continue
                if not any(self.content_matches(cid, q) for cid in ids):
                    continue
            if exact and not by_id:
                exact_groups.add(group)
            rank = (not exact, best is None or bool(blockers), -rows[0]["scope"].count("/"),
                    -best["passed"] if best else 0, group)
            matches.append((rank, rows, best, blockers))
        for rank, rows, best, blockers in sorted(matches, key=lambda item: item[0]):
            if not discovery and len(exact_groups) > 1 and rank[-1] not in exact_groups:
                # Never route an ambiguous name to an incidental body-text match.
                continue
            ambiguous = len(exact_groups) > 1 and rank[-1] in exact_groups
            yield rows, best, blockers, ambiguous, concepts

    def index(self, scope, query="", faculty=None, limit=12, max_chars=6000):
        """Discovery includes draft entries. No source bodies or procedures."""
        integer(limit, 1, 64, "limit")
        integer(max_chars, 256, 200000, "max_chars")
        result = {"version": self.ledger.doc.version, "scope": self.ledger.scope(scope),
                  "concepts": [], "pending": [], "truncated": False}
        if compact_size(result) > max_chars:
            fail("Budget cannot hold index header")

        def include(key, item):
            if len(result["concepts"]) + len(result["pending"]) >= limit:
                result["truncated"] = True
                return False
            result[key].append(item)
            if compact_size({**result, "truncated": False}) > max_chars:
                result[key].pop()
                result["truncated"] = True
                return False
            return True

        applicable = {best["id"]: best for _, best, blockers, ambiguous, _ in self.lookup(scope, query, faculty)
                      if best and not blockers and not ambiguous}
        for rows, _, _, ambiguous, concepts in self.lookup(scope, query, faculty, discovery=True):
            seen = set()
            for b in rows:
                cid = b["id"]
                if cid in seen:
                    continue
                seen.add(cid)
                binding = applicable.get(cid, b)
                item = {k: binding[k] for k in ("id", "scope", "faculty", "topic", "status", "support", "passed")}
                item["applicable"] = cid in applicable
                item["ambiguous"] = ambiguous
                if cid in concepts:
                    item["concept"] = concepts[cid]
                if not include("concepts", item):
                    return result
        if faculty is None:
            linked = {r.get("experience") for r in self.ledger.records.values()}
            for rid, row in reversed(self.ledger.records.items()):
                if row["kind"] != "experience" or rid in linked or row["scope"] != scope:
                    continue
                if term(query) not in term(row["topic"]) and term(query) != term(rid):
                    continue
                if not include("pending", {"id": rid, "topic": row["topic"], "outcome": row["outcome"],
                                           "source_count": len(row["sources"]),
                                           "source_current": self.ledger.fresh(row)}):
                    break
        return result

    def recall(self, scope, query="", faculty=None, limit=12, max_chars=12000, profile="full"):
        integer(limit, 1, 64, "limit")
        integer(max_chars, 256, 200000, "max_chars")
        result = {"version": self.ledger.doc.version, "scope": self.ledger.scope(scope),
                  "governance": self.ledger.governance, "memories": [], "blocked": [], "truncated": False}
        if compact_size(result) > max_chars:
            fail("Budget cannot hold mandatory governance; increase max_chars")
        for rows, best, blockers, ambiguous, _ in self.lookup(scope, query, faculty, profile):
            if best and not blockers and not ambiguous:
                key = "memories"
                row = {k: best[k] for k in ("id", "scope", "faculty", "topic")}
                content = self.ledger.records[best["id"]]["content"]
                row["content"] = ({"summary": content["summary"]} if profile in ("summary", "focused")
                                  else content)
            else:
                key = "blocked"
                if ambiguous:
                    blockers = rows
                row = {"faculty": rows[0]["faculty"], "topic": rows[0]["topic"],
                       "candidates": [{"id": b["id"], "scope": b["scope"], "status": b["status"],
                                       "reasons": b["reasons"] + (["ambiguous_term"] if ambiguous else [])}
                                      for b in blockers[:8]],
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
