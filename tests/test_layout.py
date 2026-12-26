import math
from pathlib import Path
import unittest

from structdoc import Workspace
from structdoc.graph import load_graph
from structdoc.layout import layout, _project


def edge(a, b, kind="condition_support"):
    return {"from": a, "to": b, "type": kind}


def entries(names):
    return {v: {"summary": ""} for v in names}


class TestLayout(unittest.TestCase):
    def check_points(self, nodes, edges):
        points = layout(nodes, edges)
        self.assertEqual(list(nodes), list(points))
        self.assertEqual(len(points), len({tuple(v) for v in points.values()}))
        for v in points.values():
            self.assertIsInstance(v, list)
            self.assertEqual(len(v), 4)
            for val, bound in zip(v, (1.65, 1, .85, 1)):
                self.assertTrue(math.isfinite(val) and abs(val) <= bound)
        for e in edges:
            if e["type"] in ("parent_part_of", "parent_theme"):
                self.assertLess(points[e["from"]][1], points[e["to"]][1])
        return points

    def test_empty_single_and_unconnected(self):
        for names in [[], ["x"], list(range(512))]:
            points = self.check_points(entries(names), [])
            self.assertTrue(all(v[3] == 0 for v in points.values()))

    def test_no_inference_from_names_or_object_links(self):
        names = "無明 行 識 origin goal path cause effect".split()
        nodes = entries(names)
        edges = [edge(a, b, "condition_object") for a, b in zip(names, names[1:])]
        self.assertEqual(layout(nodes, []), self.check_points(nodes, edges))
        self.assertTrue(all(v[3] == 0 for v in layout(nodes, edges).values()))

    def test_hierarchy_and_logical_order(self):
        nodes = entries("ABCDXYZ")
        edges = [edge("X", "A", "state"), edge("X", "B", "origin"),
                 edge("X", "C", "goal"), edge("X", "D", "path"),
                 edge("X", "Y", "parent_theme"), edge("X", "A", "parent_part_of"),
                 edge("Z", "Y", "parent_part_of"), edge("Y", "A", "parent_part_of")]
        points = self.check_points(nodes, edges)
        self.assertEqual(points, layout(nodes, edges[::-1]))
        self.assertEqual(sorted("DCBA", key=lambda v: points[v][0]), list("ABCD"))
        self.assertNotEqual(points["A"][2], points["Y"][2])

    def test_support_condensation_and_separate_chains(self):
        nodes = entries("ABCDEFGHIJK")
        edges = [edge(a,b) for a,b in ("AB","AC","BC","CD","DB","DE",
                                       "FG","HH","IJ","JI","AF")]
        points = self.check_points(nodes, edges)
        self.assertEqual(points, layout(nodes, edges[::-1]))
        w = {n: v[3] for n, v in points.items()}
        self.assertEqual([w[n] for n in "ABCDEFGHIJK"],
                         [-1, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0])
        short = self.check_points(entries("ABCDEXY"), edges[:5] + [edge("X", "Y")])
        self.assertEqual((short["X"][3], short["Y"][3]), (-1, 1))

    def test_deep_support_and_containment(self):
        # Well beyond Python's recursion limit. A closing support edge joins
        # 5,001 terms into a single component without flattening its ancestors.
        nodes = entries(range(10001))
        edges = [edge(i, i+1, k) for i in range(10000)
                 for k in ("parent_part_of", "condition_support")]
        edges.append(edge(10000, 5000))
        points = self.check_points(nodes, edges)
        self.assertTrue(all(points[i][3] < points[i+1][3] for i in range(5000)))
        self.assertTrue(all(points[i][3] == 1 for i in range(5000, 10001)))

    def test_support_series(self):
        workspace = Workspace(Path(__file__).resolve().parents[1] / "demo")
        nodes, edges, _ = load_graph(workspace.load("upanisa.yaml"))
        points = self.check_points(nodes, edges)
        self.assertEqual(len(points), 23)
        self.assertEqual([points[n][3] for n in ("無明", "苦", "尽智")], [-1, 0, 1])
        self.assertTrue(all(points[e["from"]][3] < points[e["to"]][3] for e in edges))

    def test_examples(self):
        workspace = Workspace(Path(__file__).resolve().parents[1] / "demo")
        for name in ("dhamma.yaml", "workflow.yaml"):
            nodes, edges, _ = load_graph(workspace.load(name))
            points = self.check_points(nodes, edges)
            self.assertEqual(points, layout(nodes, edges))
            projected = [_project(*point) for point in points.values()]
            # Distinguishable centers at the opening camera angle.
            self.assertGreater(min(math.dist(p, q) for i, p in enumerate(projected)
                                   for q in projected[:i]), .04)
            for e in edges:
                if e["type"] == "condition_support":
                    self.assertLess(points[e["from"]][3], points[e["to"]][3])
