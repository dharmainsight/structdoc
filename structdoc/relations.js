// Keep edge identities separate from display axes. A view never rewrites an edge.
const builtinRelations = ["cause", "parent_part_of", "subject_object", "index"];
const defaultAxes = {x: "cause", y: "parent_part_of", z: "subject_object"};

// The editor supplies Maps, the standalone and translated snapshots use JSON.
function relationCatalog(definitions = {}) {
  const entries = obj => {
    if (obj instanceof Map) return [...obj];
    if (!obj || typeof obj !== "object" || Array.isArray(obj)) throw new Error("Invalid relations");
    return Object.entries(obj);
  };
  const keys = [...builtinRelations], undirected = new Set([3]), extra = [];
  const reserved = new Set([...keys, "causal", "hierarchy", "subject", "all", "pair", "summary",
    "sources", "__proto__", "prototype", "constructor"]);
  const valid = (s, limit) => typeof s === "string" && s && s.trim() === s &&
    Array.from(s).length <= limit && !/[\p{C}\p{Z}]/u.test(s.replaceAll(" ", ""));
  for (const [key, spec] of entries(definitions)) {
    if (typeof key !== "string" || reserved.has(key) || !/^[\p{L}_][\p{L}\p{N}_-]{0,47}$/u.test(key))
      throw new Error("Invalid relation key");
    const fields = Object.fromEntries(entries(spec));
    const {label = key, directed = true, roles, symbol = directed ? "→" : "―"} = fields;
    if (Object.keys(fields).some(k => !["label","directed","roles","symbol"].includes(k)) ||
        !valid(label,48) || !valid(symbol,12) || typeof directed !== "boolean" ||
        (directed ? !Array.isArray(roles) || roles.length !== 2 || !roles.every(s => valid(s,24))
                  : roles !== undefined)) throw new Error("Invalid relation definition");
    if (!directed) undirected.add(keys.length);
    extra.push({label, symbol, roles: roles || [label,label]});
    keys.push(key);
  }
  return {keys, undirected, extra};
}
const builtinCatalog = relationCatalog();

// Keep the original toolbar on existing maps. With custom links, give the
// space to relations that actually have lines to toggle.
function filterKinds(kinds) {
  return new Set(kinds.some(k => k >= 4) ? kinds : [0,1,2,3]);
}

function relationStyles(catalog, labels, palette, dark = false) {
  const hues = dark ? ["#ff99bc","#a2da78","#ffc966","#62d4fa","#c6b0ff","#ffa392"] :
    ["#af315c","#43740b","#8f6200","#006c86","#6044b1","#a53724"];
  const names = labels.slice(0,4), marks = ["━━","┄┄","····","◆"], colors = [...palette];
  const roles = [labels.slice(4,6), labels.slice(6,8), labels.slice(8,10), [labels[3],labels[3]]];
  catalog.extra.forEach((item,i) => {
    names.push(item.label);
    marks.push(item.symbol);
    roles.push(item.roles);
    colors.push(hues[i % hues.length]);
  });
  return {catalog, names, marks, roles, colors};
}

function resolveAxes(settings, ids, catalog = builtinCatalog) {
  if (!settings || Object.keys(settings).length !== 3) throw new Error("Invalid axes");
  const used = new Set();
  return ["x", "y", "z"].map(axis => {
    const value = settings[axis];
    if (Array.isArray(value) && value.length === 2 && value[0] !== value[1] &&
        value.every(name => typeof name === "string" && ids.has(name))) {
      const key = JSON.stringify([...value].sort());
      if (used.has(key)) throw new Error("Duplicate axis");
      used.add(key);
      return {pair: value.map(name => ids.get(name))};
    }
    const kind = typeof value === "string" ? catalog.keys.indexOf(value.replace(/^-/, "")) : -1;
    if (kind < 0 || used.has(kind)) throw new Error("Invalid axis");
    used.add(kind);
    return {kind, sign: value.startsWith("-") ? -1 : 1};
  });
}

// Distance ignores edge direction and index highlights. An unreachable pole
// contributes zero proximity, including when the two poles are disconnected.
function proximity(neighbors, pole) {
  const distance = new Map([[pole, 0]]);
  for (const [id, d] of distance) {
    for (const next of neighbors.get(id))
      if (!distance.has(next)) distance.set(next, d + 1);
  }
  return id => distance.has(id) ? 1 / (1 + distance.get(id)) : 0;
}

// Rank the acyclic graph of components in both directions. A reciprocal pair
// has no preferred order; isolated nodes have a neutral score before centering.
function directedRanks(names, links) {
  const ids = new Map(names.map((id,i) => [id,i]));
  const {groups,group,out} = orderedComponents(names.length, links.map(([a,b]) => [ids.get(a),ids.get(b)]));
  const before = groups.map(() => 0), after = groups.map(() => 0);
  for (const members of groups)
    for (const a of members) for (const b of out[a]) if (group[a] !== group[b])
      before[group[b]] = Math.max(before[group[b]],before[group[a]] + 1);
  for (const members of groups.reverse())
    for (const a of members) for (const b of out[a]) if (group[a] !== group[b])
      after[group[a]] = Math.max(after[group[a]],after[group[b]] + 1);
  return id => {
    const i = group[ids.get(id)];
    return (before[i] - after[i]) / 2;
  };
}

function axisProjection(settings, ids, triples, catalog = builtinCatalog) {
  const columns = resolveAxes(settings, ids, catalog);
  const custom = columns.some(({kind, sign}, i) => kind !== i || sign !== 1);
  if (!custom) return {columns, custom};
  const names = [...ids.values()];
  const neighbors = new Map(names.map(n => [n, []]));
  for (const [a,b,k] of triples) {
    if (k !== 3) {
      neighbors.get(a).push(b);
      neighbors.get(b).push(a);
    }
  }
  const values = columns.map(({pair, kind, sign}) => {
    if (kind < 3) return null;
    let score;
    if (pair) {
      const minus = proximity(neighbors, pair[0]), plus = proximity(neighbors, pair[1]);
      score = id => plus(id) - minus(id);
    } else if (catalog.undirected.has(kind)) {
      const counts = new Map(names.map(n => [n, 0]));
      for (const [a,b,k] of triples) if (k === kind) {
        counts.set(a, counts.get(a) + 1);
        counts.set(b, counts.get(b) + 1);
      }
      score = id => sign * counts.get(id);
    } else {
      const rank = directedRanks(names, triples.filter(([,,k]) => k === kind));
      score = id => sign * rank(id);
    }
    const mean = names.reduce((sum,id) => sum + score(id), 0) / names.length;
    // Proximity differences are usually much smaller than one graph step.
    // Give each pair a unit standard deviation, keeping counts in links.
    const scale = pair
      ? Math.sqrt(names.reduce((sum,id) => sum + (score(id) - mean) ** 2, 0) / names.length)
      : 1;
    return new Map(names.map(id => [id, (score(id) - mean) / scale]));
  });
  function project(id, point, center) {
    return columns.map(({kind, sign}, i) => {
      if (kind < 3 || (center !== undefined && kind !== undefined && !catalog.undirected.has(kind)))
        return sign * (point[kind] || 0);
      const value = values[i].get(id);
      if (center === undefined) return value;
      return Math.max(-1, Math.min(1, value - values[i].get(center)));
    });
  }
  return {columns, custom, project};
}

// Local coordinates relative to the selected node. The fourth component
// remains a highlight flag regardless of the choice of X, Y and Z.
function relationSpace(center, triples, enabled, projection) {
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
  if (projection?.custom) {
    for (const [id, point] of points)
      points.set(id, [...projection.project(id, point, center), point[3]]);
  }
  // Allocate distinct screen positions. Causal predecessors prefer the left,
  // parents the top, objects the far plane and index matches a brighter layer.
  function arrange(ids, angles) {
    // With only one or two neighbors, rotate the available slots so the
    // strongest planar difference actually follows the chosen axis.
    if (projection?.custom && ids.length && ids.length <= 2) {
      const [x,y] = points.get(ids[0]);
      const [u,v] = ids.length === 2 ? points.get(ids[1]) : [0,0];
      if (x !== u || y !== v) {
        angles[0] = Math.atan2(y - v, x - u);
        if (ids.length === 2) angles[1] = angles[0] + Math.PI;
      }
    }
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

// Group cycles before enforcing signed distances. A cycle cannot have a
// positive displacement on every edge. Keep all its arrows for rendering.
function orderedComponents(count, pairs) {
  const out = Array.from({length: count}, () => []);
  const rev = out.map(() => []);
  for (const [a,b] of pairs) { out[a].push(b); rev[b].push(a); }
  const seen = new Set(), order = [], groups = [], group = [];
  for (let i = 0; i < count; i++) {
    const stack = [i];
    while (stack.length) {
      const a = stack.pop();
      if (a < 0) { order.push(~a); continue; }
      if (seen.has(a)) continue;
      seen.add(a);
      stack.push(~a);
      for (const b of out[a]) stack.push(b);
    }
  }
  for (const i of order.reverse()) {
    if (group[i] !== undefined) continue;
    const members = [], stack = [i];
    while (stack.length) {
      const a = stack.pop();
      if (group[a] !== undefined) continue;
      group[a] = groups.length;
      members.push(a);
      for (const b of rev[a]) stack.push(b);
    }
    groups.push(members);
  }
  return {groups, group, out};
}

function absoluteSpace(ids, triples, projection) {
  // Only the three built-in directed axes use the spring layout.
  if (projection?.custom && projection.columns.every(c => c.pair || c.kind >= 3))
    return new Map(ids.map(id => [id,projection.project(id)]));
  const n = ids.length, number = new Map(ids.map((id,i) => [id,i]));
  const links = triples.filter(([a,b,k]) => k >= 0 && k < 3 && a !== b)
    .map(([a,b,k]) => [number.get(a),number.get(b),k]);
  const axes = [0,1,2].map(k => orderedComponents(n, links.filter(e => e[2] === k)));
  // Deterministic seed for siblings, isolated nodes and reciprocal pairs.
  const p = ids.map((_,i) => [Math.cos(i*2.4), Math.sin(i*2.4), Math.sin(i*1.37)]);
  const degree = ids.map(() => 1);
  for (const [a,b] of links) { degree[a]++; degree[b]++; }
  // Relax springs toward a unit displacement along the relation's own axis.
  // Bound the repulsion work for large documents by sampling rotating offsets.
  for (let t = 0; t < 120; t++) {
    const delta = ids.map(() => [0,0,0]);
    for (const [a,b,k] of links) {
      for (let j = 0; j < 3; j++) {
        const f = (p[b][j] - p[a][j] - (k === j ? 1 : 0)) * (k === j ? 1 : 0.28);
        delta[a][j] += f;
        delta[b][j] -= f;
      }
    }
    const span = Math.min(160, n-1);
    for (let a = 0; a < n; a++) {
      for (let step = 0; step < span; step++) {
        const b = (a + 1 + (t*span + step) % (n-1)) % n;
        const x = p[a][0]-p[b][0], y = p[a][1]-p[b][1], z = p[a][2]-p[b][2];
        const d = x*x + y*y + z*z;
        if (d > 4) continue;
        const f = 0.12 / (0.025 + d*d);
        delta[a][0] += f*x;
        delta[a][1] += f*y;
        delta[a][2] += f*z;
      }
    }
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < 3; j++)
        p[i][j] += (delta[i][j] / degree[i] - 0.02*p[i][j]) * (0.26 - t*0.0018);
    }
    axes.forEach(({groups, group, out}, k) => {
      for (const members of groups) for (const a of members) for (const b of out[a])
        if (group[a] !== group[b]) p[b][k] = Math.max(p[b][k], p[a][k] + 0.65);
    });
  }
  for (let j = 0; j < 3; j++) {
    const mean = p.reduce((sum,v) => sum + v[j], 0) / (n || 1);
    for (const v of p) v[j] -= mean;
  }
  return new Map(ids.map((id,i) => [id,projection?.custom ? projection.project(id, p[i]) : p[i]]));
}

function coordinates(p) {
  return p.map((x,i) => "XYZ"[i] + " " + (x > 0.005 ? "+" : "") + x.toFixed(2)).join("   ");
}

// Equal link counts or distances can put many nodes on a single point.
// Move only screen-space hit targets, in document order, before painting edges.
function separatePoints(points, width, top, bottom) {
  const occupied = new Set();
  const step = width < 500 ? 11 : 15;
  for (const p of points.values()) {
    const [x,y] = p;
    if (x < 0 || x > width || y < top || y > bottom) continue;
    for (let i = 0; i < 2 * points.size; i++) {
      const r = step * Math.sqrt(i / Math.PI);
      const X = x + r * Math.cos(i * 2.4), Y = y + r * Math.sin(i * 2.4);
      if (X < 4 || X > width-4 || Y < top+4 || Y > bottom-4) continue;
      const key = Math.floor(X / step) + "," + Math.floor(Y / step);
      if (occupied.has(key)) continue;
      occupied.add(key);
      p[0] = X;
      p[1] = Y;
      break;
    }
  }
}

// Orthographic overview shared by the standalone and multilingual maps.
// Camera rotation and selection never write to world coordinates.
function drawOverview(ctx, world, triples, {width, top, bottom, yaw, pitch, zoom,
    selected, hover, enabled, colors, roles, axisColors = colors, spread = false, label,
    undirected = builtinCatalog.undirected, dark = false}) {
  const cx = width/2, cy = (top+bottom)/2;
  const ink = dark ? "#ecf5ff" : "#19395f", paper = dark ? "#091a31" : "#f7fbff";
  const u = yaw + 0.56, v = pitch - 0.38;
  const radius = [...world.values()].reduce((m,p) => Math.max(m, Math.hypot(...p)), 1);
  let scale = 1;
  function project([x,y,z]) {
    const d = z*Math.cos(u) - x*Math.sin(u);
    return [cx + scale*(x*Math.cos(u)+z*Math.sin(u)),
      cy + scale*(y*Math.cos(v)-d*Math.sin(v)), y*Math.sin(v)+d*Math.cos(v)];
  }
  let extentX = 0.01, extentY = 0.01;
  for (const p of world.values()) {
    const [x,y] = project(p);
    extentX = Math.max(extentX,Math.abs(x-cx));
    extentY = Math.max(extentY,Math.abs(y-cy));
  }
  scale = zoom * Math.min(Math.max(1,cx-22)/extentX, Math.max(1,cy-top-25)/extentY);
  const points = new Map([...world].map(([id,p]) => [id,project(p)]));
  if (spread) separatePoints(points, width, top, bottom);
  const near = new Map(), hits = [], lines = [], occupied = [];
  ctx.save();
  ctx.beginPath();
  ctx.rect(0,top,width,Math.max(1,bottom-top));
  ctx.clip();
  ctx.textBaseline = "middle";
  ctx.textAlign = "center";
  function line(x,y,X,Y,color,weight,alpha) {
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = color;
    ctx.lineWidth = weight;
    ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(X,Y); ctx.stroke();
  }
  function text(str,x,y,color,bold) {
    ctx.globalAlpha = 1;
    ctx.font = bold ? "bold 13px system-ui" : "12px system-ui";
    const w = ctx.measureText(str).width/2 + 4;
    if (x-w < 0 || x+w > width || y < top+9 || y > bottom-9 ||
        occupied.some(([a,b,r]) => Math.abs(y-b)<18 && Math.abs(x-a)<r+w)) return false;
    occupied.push([x,y,w]);
    ctx.lineWidth = 4; ctx.strokeStyle = paper; ctx.lineJoin = "round";
    ctx.strokeText(str,x,y); ctx.fillStyle = color; ctx.fillText(str,x,y);
    return true;
  }
  for (let k=0; k<3; k++) for (const sign of [-1,1]) {
    const axis = [0,0,0];
    axis[k] = sign/scale;
    const [ax,ay] = project(axis), dx = ax-cx, dy = ay-cy;
    if (Math.hypot(dx,dy) < 0.02) continue;
    let role = roles[k][sign<0?0:1];
    if (role.length > 12) role = role.slice(0, 11) + "…";
    const length = Math.min((cx-Math.min(cx/2, 20+role.length*7))/Math.max(0.01,Math.abs(dx)),
      (cy-top-16)/Math.max(0.01,Math.abs(dy)));
    const x = cx+dx*length, y = cy+dy*length;
    ctx.setLineDash([4,5]);
    line(cx,cy,x,y,axisColors[k],1,0.57);
    ctx.setLineDash([]);
    text((sign<0 ? "−" : "+")+"XYZ"[k]+" "+role,x,y,axisColors[k],true);
  }
  occupied.push([cx,cy,10]);
  line(cx-4,cy,cx+4,cy,ink,1.5,1);
  line(cx,cy-4,cx,cy+4,ink,1.5,1);
  const visible = triples.filter(([a,b,k]) => enabled[k] && (k!==3 || a===selected || b===selected));
  for (const [a,b,k] of visible) {
    const direct = a===selected || b===selected;
    const other = a===selected ? b : a;
    if (direct && near.get(other)!==3) near.set(other,k);
    const [x,y] = points.get(a), [X,Y] = points.get(b);
    const len = Math.hypot(X-x,Y-y) || 1;
    const dx = (X-x)/len, dy = (Y-y)/len;
    const offset = direct ? 2 : 0;
    if (k===3) ctx.setLineDash([3,4]);
    line(x-dy*offset,y+dx*offset,X-dy*offset,Y+dx*offset,colors[k],direct?1.8:0.9,direct?0.95:0.32);
    ctx.setLineDash([]);
    if (direct) lines.push({a:[x,y],b:[X,Y],edge:[a,b,k]});
    if (undirected.has(k) || len<15) continue;
    const px=x+dx*len*0.64-dy*offset, py=y+dy*len*0.64+dx*offset;
    const r=direct?6:3;
    for (const s of [-1,1])
      line(px,py,px-dx*r+s*dy*r/2,py-dy*r-s*dx*r/2,colors[k],direct?1.8:1,direct?1:0.55);
  }
  const rank = id => id===hover ? 4 : id===selected ? 3 : near.get(id)===3 ? 2 : near.has(id)?1:0;
  const ordered = [...points].sort(([a,p],[b,q]) => rank(a)-rank(b) || p[2]-q[2]);
  for (const [id,[x,y,z]] of ordered) {
    if (x<0 || x>width || y<top || y>bottom) continue;
    const r = rank(id)>=3 ? 7 : near.has(id)?5:3.5+z/radius;
    ctx.globalAlpha = rank(id) ? 1 : 0.8;
    ctx.fillStyle = id===selected ? ink : colors[near.get(id)] || (dark?"#96cdeb":"#5887bb");
    ctx.strokeStyle = paper; ctx.lineWidth = 1.3;
    ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2); ctx.fill(); ctx.stroke();
    hits.push({n:id,x,y,r:Math.max(8,r)});
  }
  for (const {n,x,y} of hits.slice().reverse()) {
    const color = near.get(n)===3 ? colors[3] : ink;
    const name = label(n);
    if (rank(n) === 0 && width < 500 && zoom < 1.3 && occupied.length >= 23) continue;
    for (const dy of [-14,15]) if (text(name,x,y+dy,color,!!rank(n))) break;
  }
  ctx.globalAlpha = 1;
  ctx.strokeStyle = ink; ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.arc(cx,cy,5,0,2*Math.PI); ctx.stroke();
  ctx.restore();
  return {hits,lines};
}
