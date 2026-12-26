// Local coordinates relative to the selected node. Each relation contributes
// to exactly one axis. Index proximity is symmetric and never a direction.
function relationSpace(center, triples, enabled) {
  const points = new Map();
  for (const [a, b, axis] of triples) {
    if (!enabled[axis] || (a !== center && b !== center)) continue;
    const peer = a === center ? b : a;
    const v = points.get(peer) || [0, 0, 0, 0];
    // Opposing arrows are retained as edges, not cancelled by vector addition.
    if (axis === 3) v[axis] = 1;
    else if (!v[axis]) v[axis] = a === center ? 1 : -1;
    points.set(peer, v);
  }
  const indexed = new Set([...points].filter(([, v]) => v[3]).map(([id]) => id));
  // Allocate distinct screen positions. Causal predecessors prefer the left,
  // parents the top, objects the far plane and index matches a brighter layer.
  function arrange(ids, angles) {
    const vacant = angles.map((_, i) => i);
    const slots = [];
    const ordered = ids.slice().sort((a,b) => Math.abs(points.get(b)[0]) - Math.abs(points.get(a)[0]));
    for (const id of ordered) {
      const [x,y] = points.get(id);
      const score = i => x * Math.cos(angles[i]) + y * Math.sin(angles[i]);
      const slot = vacant.reduce((a,b) => score(b) > score(a) ? b : a);
      slots[slot] = id;
      vacant.splice(vacant.indexOf(slot), 1);
    }
    return slots;
  }
  return { points, indexed, arrange };
}
