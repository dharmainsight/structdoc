"""Stable four-dimensional positions for validated StructDoc relations.

Only containment determines vertical order. Graph W uses explicit support
links. Plain YAML has no causal semantics, so its W tracks document order.
"""
from collections import defaultdict
from graphlib import TopologicalSorter
from math import cos, floor, fsum, pi, sin, sqrt


_ROLES = {"state": -1.17, "origin": -.39, "goal": .39, "path": 1.17}


def _components(outgoing, incoming):
    """Kosaraju, using explicit DFS stacks even on very deep chains."""
    seen = set()
    finish = []
    for start in outgoing:
        if start in seen:
            continue
        stack = [(start, False)]
        while stack:
            v, leaving = stack.pop()
            if leaving:
                finish.append(v)
            elif v not in seen:
                seen.add(v)
                stack.append((v, True))
                stack.extend((u, False) for u in outgoing[v] if u not in seen)

    # Components are numbered in topological order.
    component = {}
    for v in reversed(finish):
        if v in component:
            continue
        component[v] = v
        pending = [v]
        while pending:
            for u in incoming[pending.pop()]:
                if u not in component:
                    component[u] = v
                    pending.append(u)
    return component


def _support_axis(pairs):
    outgoing, incoming = defaultdict(list), defaultdict(list)
    for a, b in pairs:
        outgoing[a].append(b)
        outgoing.setdefault(b, [])
        incoming[b].append(a)
    component = _components(outgoing, incoming)
    dag = {v: [] for v in component.values()}
    for a, b in pairs:
        if component[a] != component[b]:
            dag[component[a]].append(component[b])

    # Normalize each chain locally using its longest prefix and suffix. A
    # short disconnected chain still spans -1 .. +1. A lone cycle stays at 0.
    before = dict.fromkeys(dag, 0)
    after = dict.fromkeys(dag, 0)
    for a, children in dag.items():
        for b in children:
            before[b] = max(before[b], before[a] + 1)
    for a in reversed(dag):
        for b in dag[a]:
            after[a] = max(after[a], after[b] + 1)
    return {v: (before[c] - after[c]) / max(1, before[c] + after[c])
            for v, c in component.items()}


def _depth(index):
    """Base-two radical inverse. Different positive indices give distinct lanes."""
    value, bit = 0., .5
    while index:
        if index & 1:
            value += bit
        bit *= .5
        index >>= 1
    return (value - .5) * 1.64


def _project(x, y, z, w):
    """Opening camera only. Never recompute positions during a camera move."""
    cy, sy = cos(-.32), sin(-.32)
    cp, sp = cos(.285), sin(.285)
    z1 = cy*z - sy*x
    scale = 1 / (1 - w/4.2 - (sp*y + cp*z1)/13.5)
    return (cy*x + sy*z) * scale, (sp*z1 - cp*y) * scale


def _place(preferred, pinned):
    """Resolve visual overlaps without changing Y, W or semantic role order.

    Reserve projected space for hubs and roles first. A spatial grid stores
    up to four representatives per cell to bound work on very dense layers.
    """
    n = len(preferred)
    radius = min(.46, 1.65/sqrt(n))
    occupied = {}
    result = {}
    for i, (name, (x, y, w)) in enumerate(preferred.items(), 1):
        best = -1
        for trial in range(32 if n < 500 else 12):
            # An odd stride changes the leading bits even on power-of-two inputs.
            z = _depth(i + trial*(n | 1))
            shift = 0 if trial < 4 else .18*sin(trial*2.4)
            xx = x if name in pinned else min(1.61, max(-1.61, x + shift))
            u, v = _project(xx, y, z, w)
            a, b = floor(u/radius), floor(v/radius)
            clearance = radius**2
            for j in range(a-1, a+2):
                for k in range(b-1, b+2):
                    for p in occupied.get((j, k), ()):
                        clearance = min(clearance, (u-p[0])**2 + (v-p[1])**2)
            if clearance > best:
                best = clearance
                choice = [xx, y, z, w]
                cell, point = (a, b), (u, v)
            if clearance >= radius**2:
                break
        bucket = occupied.setdefault(cell, [])
        if len(bucket) < 4:
            bucket.append(point)
        result[name] = choice
    return result


def _document_axis(nodes, parents):
    """Map ordered YAML leaves to [-1, 1], centering each branch on its span.

    Input comes from the document's pre-order walk, so a single reverse pass
    visits every child before its only parent. Empty collections are leaves.
    """
    branches = {p for values in parents.values() for p in values}
    leaves = [v for v in nodes if v not in branches]
    last = len(leaves) - 1
    span = {v: (i, i) for i, v in enumerate(leaves)}
    for v in reversed(nodes):
        if parents[v]:
            p, = parents[v]
            lo, hi = span[v]
            span[p] = (lo, span[p][1] if p in span else hi)
    return {v: (lo + hi - last) / max(1, last) for v, (lo, hi) in span.items()}


def layout(nodes, edges, *, document_order=False):
    """Return {key: [x, y, z, w]} in input order, independent of selection."""
    if not nodes:
        return {}
    parents = {name: [] for name in nodes}
    roles = defaultdict(list)
    supports = []
    branches = dict.fromkeys(nodes, 0)
    for edge in edges:
        a, b, kind = edge["from"], edge["to"], edge["type"]
        if kind in ("parent_part_of", "parent_theme"):
            parents[b].append(a)
            branches[a] += 1
        elif kind in _ROLES:
            roles[b].append(_ROLES[kind])
            branches[a] += 1
        elif kind == "condition_support":
            supports.append((a, b))

    # A term can have multiple parents or play different roles. Preserve
    # every constraint on height, and average conflicting role anchors.
    w = _document_axis(nodes, parents) if document_order else _support_axis(supports)
    anchors = {v: fsum(r)/len(r) for v, r in roles.items()}
    columns = defaultdict(list)
    for v in nodes:
        if v in anchors:
            columns[anchors[v]].append(v)
    for column in columns.values():
        for i, v in enumerate(column):
            anchors[v] += .56*((i+.5)/len(column) - .5)
    rank = {}
    for v in TopologicalSorter(parents).static_order():
        rank[v] = max((rank[a]+1 for a in parents[v]), default=0)
    layers = defaultdict(list)
    for v in nodes:
        layers[rank[v]].append(v)

    # With no hierarchy or roles, display a support series on an open arc
    # in the XZ plane. Leave a gap between the ends, even for long chains.
    if len(layers) == 1 and not roles and len(w) == len(nodes) and len(nodes) > 3:
        ordered = sorted(nodes, key=w.get)
        angle = {v: .86*pi*(2*i/(len(nodes)-1) - 1) for i, v in enumerate(ordered)}
        return {v: [1.43*sin(angle[v]), 0., .78*cos(angle[v]), w[v]] for v in nodes}

    # Keep families together in declaration order, then spread siblings
    # laterally. Weighted vertical spacing gives wide layers more room.
    centers, position = {}, {}
    # Place the busiest roots near the middle rather than at the left boundary.
    roots = sorted(layers[0], key=lambda v: -branches[v])
    root_order = {v: (-1)**i * i/len(roots) for i, v in enumerate(roots)}

    def parent_center(v):
        if v in anchors:
            return anchors[v]
        if not parents[v]:
            return w.get(v, root_order[v])
        return fsum(position[a] for a in parents[v])/len(parents[v])

    height = 0.
    for level in range(len(layers)):
        layer = layers[level]
        weight = sqrt(len(layer))
        centers[level] = height + weight/2
        height += weight
        layer.sort(key=parent_center)
        for i, v in enumerate(layer):
            span = 2.9 * ((i+.5)/len(layer) - .5)
            # Let deep single-file chains meander, so many small increments
            # of Y do not collapse into one vertical line in the default view.
            if len(layer) == 1 and len(layers) > 8:
                span = 1.16*sin(level*2.4)
            position[v] = anchors.get(v, span)
    extent = centers[len(layers)-1] - centers[0]
    half = .88 if len(layers) > 2 else .52
    preferred = {}
    for v in sorted(nodes, key=lambda v: (v not in anchors, -branches[v])):
        y = half*(2*(centers[rank[v]] - centers[0])/extent - 1) if extent else 0.
        preferred[v] = position[v], y, w.get(v, 0.)
    placed = _place(preferred, anchors)
    return {v: placed[v] for v in nodes}
