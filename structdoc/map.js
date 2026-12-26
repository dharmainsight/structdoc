(() => {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));
  const app = $(".app"),
    canvas = $("canvas"),
    ctx = canvas.getContext("2d");
  const data = JSON.parse($("#map-data").textContent);
  const keys = Object.keys(data.nodes);
  const ids = new Map(keys.map((key, i) => [key, i]));
  const rows = keys.map((key) => data.nodes[key]);
  const name = (i) => rows[i].title ?? keys[i];
  const selector = (i) => JSON.stringify(data.selectors[keys[i]]);
  const xyz = keys.map((key) => data.coords[key]);
  const edges = data.edges.map((e) => [ids.get(e.from), ids.get(e.to), e.type]);
  const pins = data.pins.map((key) => ids.get(key));
  const root = ids.get(data.focus) ?? pins[0] ?? 0;
  document.title = data.title + " · NenMap 4D";
  $("#filename").textContent = data.title;
  $("#filename").title = data.title;
  if (data.w_basis === "document_order") {
    $(".keys .blue").textContent = "−W　先頭";
    $(".keys .red").textContent = "＋W　末尾";
    $("#cut label").textContent = "文書順・W断面";
  }
  const icons = {
    back: "M20 12H4m7-7-7 7 7 7",
    forward: "M4 12h16m-7-7 7 7-7 7",
    home: "M3 10 12 3l9 7v11h-6v-7H9v7H3z",
    help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2m0 3v.2",
    panel: "M3 4h18v16H3zM15 4v16",
    copy: "M9 9h12v12H9zM15 6V3H3v12h3",
    search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
    expand: "M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6",
    fold: "M3 9h6V3m6 0v6h6M3 15h6v6m6 0v-6h6",
    adjust: "M3 6h5m4 0h9M3 18h10m4 0h4M3 12h12m4 0h2M8 4v4m9 2v4m-3 2v4",
    plus: "M4 12h16M12 4v16",
    minus: "M4 12h16",
    target: "M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M2 12h4m12 0h4M12 2v4m0 12v4m0-8v.1",
    right: "M9 5l7 7-7 7",
    play: "M7 4 20 12 7 20Z",
    pause: "M8 5v14m8-14v14",
    link: "M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2",
    route:
      "M7 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 6a2 2 0 1 1 4 0 2 2 0 1 1-4 0M17 6H6a3 3 0 0 0 0 6h12a3 3 0 0 1 0 6H7",
    save: "M4 15v6h16v-6M12 2v14m-5-5 5 5 5-5",
    flip: "M3 9h18l-5-5m5 11H3l5 5",
    close: "M6 6l12 12m0-12L6 18",
  };
  function icon(key) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    el.setAttribute("width", 18);
    el.setAttribute("height", 18);
    el.setAttribute("viewBox", "0 0 24 24");
    el.setAttribute("aria-hidden", "true");
    el.innerHTML =
      '<path stroke="currentColor" fill="' +
      (key === "play" ? "currentColor" : "none") +
      '" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" d="' +
      icons[key] +
      '"/>';
    return el;
  }
  function setIcon(el, key, title) {
    el.querySelector("svg")?.remove();
    el.prepend(icon(key));
    if (title) {
      el.title = title;
      el.setAttribute("aria-label", title);
    }
  }
  $$("[data-icon]").forEach((el) => setIcon(el, el.dataset.icon, el.title));
  $$("[data-i]").forEach((el) => el.append(icon(el.dataset.i)));
  function add(parent, tag, txt, fn) {
    const el = document.createElement(tag);
    el.textContent = txt ?? "";
    parent.append(el);
    if (fn) el.onclick = fn;
    return el;
  }
  function on(id, fn) {
    $("#" + id).onclick = fn;
  }
  const pressed = (el, v) => el.setAttribute("aria-pressed", String(!!v));
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)),
    mix = (a, b, t) => a + (b - a) * t;
  const types = {
    state: "課題",
    origin: "原因",
    goal: "目的",
    path: "手段",
    parent_part_of: "親",
    parent_theme: "索引",
    condition_object: "対象",
    condition_support: "支え",
  };
  const kind = (k) => (k.startsWith("parent") ? 1 : k.startsWith("condition") ? 2 : 0);
  const typeColors = ["#ffbd7d", "#7fc6ff", "#69e1c4"];
  const adj = rows.map(() => new Map());
  for (const e of edges) {
    const [a, b] = e;
    for (const [u, v] of [
      [a, b],
      [b, a],
    ]) {
      if (u === v && adj[u].get(v)?.at(-1) === e) continue;
      if (!adj[u].has(v)) adj[u].set(v, []);
      adj[u].get(v).push(e);
    }
  }
  const children = rows.map(() => []);
  const support = rows.map(() => ({ before: [], after: [] }));
  const parentIndex = new Map();
  for (const [a, b, k] of edges) {
    if (k === "parent_part_of") {
      children[a].push(b);
      if (!parentIndex.has(b)) parentIndex.set(b, a);
    } else if (k === "condition_support") {
      support[a].after.push(b);
      support[b].before.push(a);
    }
  }
  const parent = (i) => parentIndex.get(i);
  const pinnedIds = new Set(pins);
  const importantIds = new Set(pins);
  // Landmark nodes provide context without changing the underlying layout.
  for (let i = 0; i < rows.length; i++) {
    if (children[i].length >= 2 || (!parentIndex.has(i) && adj[i].size > 1)) importantIds.add(i);
  }
  const firstSupport = support.findIndex((x) => x.after.length);
  $("#chain").hidden = firstSupport < 0;
  const hasSupport = (i) => support[i].before.length || support[i].after.length;
  const filters = new Set();
  let selected = root,
    mode = "overview",
    past = [],
    future = [],
    anchor = null,
    route = [],
    hover = -1,
    distances = [];
  let toastTimer,
    angles = 0,
    plane = 0,
    playing = false,
    flip = null,
    flight = null;
  let focusBlend = 0,
    pinned = false;
  const supportSeries =
    rows.length > 3 &&
    support.every((_, i) => hasSupport(i)) &&
    edges.every(([, , k]) => k === "condition_support");
  const initialPitch = supportSeries ? 0.64 : 0.285;
  let yaw = -0.32,
    pitch = initialPitch,
    zoom = 1,
    panX = 0,
    panY = 0,
    origin = [0, 0, 0, 0];
  let web = matchMedia("(prefers-reduced-motion: reduce)");
  $("#still").checked = web.matches;
  web.addEventListener?.("change", () => {
    $("#still").checked = web.matches;
    stopAll();
  });
  const reduced = () => $("#still").checked;
  const search = $("#search"),
    results = $("#results");
  function toast(msg) {
    clearTimeout(toastTimer);
    $("#toast").textContent = msg;
    $("#toast").hidden = false;
    toastTimer = setTimeout(() => ($("#toast").hidden = true), 2600);
  }
  function matches(e) {
    return filters.size === 0 || filters.has(kind(e[2]));
  }
  function distancesFrom(start, filtered = true) {
    const queue = [start],
      dist = rows.map(() => Infinity),
      via = [];
    dist[start] = 0;
    for (const u of queue)
      for (const [v, es] of adj[u]) {
        if (dist[v] !== Infinity || (filtered && !es.some(matches))) continue;
        queue.push(v);
        dist[v] = dist[u] + 1;
        via[v] = u;
      }
    return { dist, via };
  }
  function select(id, how = id === root ? "overview" : "around", record = true) {
    if (!rows[id]) return;
    if (record && (id !== selected || mode !== how)) {
      past.push([selected, mode]);
      future = [];
    }

    selected = id;
    mode = how;
    hover = -1;
    $("#tip").hidden = true;

    if ($("#only").checked) {
      $("#only").checked = false;
      $("#frame").disabled = false;
    }
    closeSearch();
    update();
    fly();
    $("aside").scrollTop = 0;
  }
  function moveHistory(from, to) {
    if (!from.length) return;
    to.push([selected, mode]);
    select(...from.pop(), false);
  }
  on("back", () => moveHistory(past, future));
  on("forward", () => moveHistory(future, past));
  function reset() {
    stopAll();
    yaw = -0.32;
    pitch = initialPitch;
    angles = 0;
    plane = 0;
    $("#plane").selectedIndex = 0;
    $("#slice").value = 0;
    $("#distance").value = 3.6;
    fly(true);
  }
  on("home", () => {
    pin(false);
    filters.clear();
    anchor = null;
    $("#projection").selectedIndex = 0;
    $("#only").checked = false;
    $("#frame").disabled = false;
    $("#frame").checked = true;
    $("#density").selectedIndex = 0;
    $("#depth").value = "3";
    projection();
    select(root);
    reset();
  });
  on("overview", () => {
    anchor = null;
    filters.clear();
    select(root);
    reset();
  });
  function pin(v) {
    pinned = v;
    pressed($("#pin"), v);
  }
  on("pin", () => {
    pin(!pinned);
    fly();
  });
  on("around", () => {
    anchor = null;
    pin(false);
    select(selected, "around");
  });
  on("chain", () => {
    anchor = null;
    filters.clear();
    select(hasSupport(selected) ? selected : firstSupport, "chain");
  });
  on("path", () => {
    anchor = anchor === null ? selected : null;
    filters.clear();
    update();
    if (anchor !== null) {
      search.focus();
      find();
    } else fly();
  });
  // Match Workspace.graph's default one-hop context without exposing neighbours' contents.
  function contextJSON() {
    const key = keys[selected],
      summary = Array.from(rows[selected].summary);
    const distance = new Map([[key, 0]]),
      links = [];
    let truncated = summary.length > 320;
    for (const e of data.edges) {
      if (e.from !== key && e.to !== key) continue;
      const other = e.from === key ? e.to : e.from;
      if (links.length >= 24 || (!distance.has(other) && distance.size >= 12)) {
        truncated = true;
        continue;
      }
      if (other !== key) distance.set(other, 1);
      links.push(e);
    }
    return JSON.stringify(
      {
        selector: data.selectors[key],
        summary: summary.slice(0, 320).join(""),
        distance: Object.fromEntries(distance),
        edges: links,
        truncated,
      },
      null,
      2,
    );
  }
  async function copy(el) {
    try {
      await navigator.clipboard.writeText(el.textContent);
      toast("コピーしました");
    } catch {
      if (el === $("#json")) $("#cli").open = true;
      const range = document.createRange();
      range.selectNodeContents(el);
      const sel = getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      toast("選択したテキストをコピーしてください");
    }
  }
  on("agent", () => copy($("#json")));
  on("link", () => copy($("#selector")));
  function detail() {
    const id = selected,
      row = rows[id],
      key = keys[id];
    const category = { scalar: "値", mapping: "マッピング", sequence: "配列" };
    $("#category").textContent = data.tree
      ? category[row.kind] + "　／　" + row.line + " 行目"
      : "関係グラフ　／　" + adj[id].size + " 件";
    $("#name").textContent = name(id) || '""';
    $("#selector").textContent = selector(id);
    const coords = $("#coords");
    coords.replaceChildren();
    xyz[id].forEach((v, i) => {
      const cell = add(coords, "span", "XYZW"[i] + " ");
      add(cell, "b", (v > 0 ? "+" : "") + v.toFixed(2));
    });
    $("#note").textContent = row.summary;
    $("#source").textContent = data.source[key] || "値の記述なし（null）";
    $("#json").textContent = contextJSON();
    const refs = $("#refs");
    refs.replaceChildren();
    if (row.sources?.length) {
      refs.append("出典");
      for (const code of row.sources) {
        if (/^(?:MN|SN|AN|DN)\d+(?:_\d+)?$/.test(code)) {
          const a = add(refs, "a", code.replace("_", ".") + " ↗");
          a.href = "https://www.dhammatalks.org/suttas/" + code.slice(0, 2) + "/" + code + ".html";
          a.target = "_blank";
          a.rel = "noopener";
        } else add(refs, "span", code);
      }
    }
    $("#cursor").style.left = "calc(" + (50 + 50 * xyz[id][3]) + "% + " + -7 * xyz[id][3] + "px)";
    $("#sequence").hidden = mode !== "chain";
    if (mode === "chain") {
      $("#steps").replaceChildren();
      for (const [arr, prefix] of [
        [support[id].before, "← "],
        [support[id].after, "→ "],
      ])
        for (const j of arr) add($("#steps"), "button", prefix + name(j), () => select(j, "chain"));
      $("#slice").value = xyz[id][3];
    }
  }
  function relations() {
    const list = $("#list");
    list.replaceChildren();
    const multi = [...adj[selected]].map(([n, es]) => [n, es.filter(matches)]).filter(([, es]) => es.length);
    $("#total").textContent = multi.length;
    if (!multi.length) add(list, "p", filters.size ? "この種類の関係はありません。" : "直接の関係はありません。");
    for (const [n, es] of multi) {
      const b = add(list, "button", "", () => {
        select(n);
        afterPick();
      });
      const labels = add(b, "small");
      for (const [a, , k] of es) {
        const out = a === selected;
        let label = k === "parent_part_of" ? (out ? "子" : "親") : types[k];
        const span = add(labels, "span", (out ? "→ " : "← ") + label);
        span.style.color = typeColors[kind(k)];
        span.title = name(a) + " → " + name(out ? n : selected) + "　" + types[k];
      }
      add(b, "b", name(n));
      b.append(icon("right"));
      b.onmouseenter = () => highlight(n);
      b.onmouseleave = () => highlight(-1);
      b.onfocus = () => highlight(n);
      b.onblur = () => highlight(-1);
    }
    $$(".tabs button").forEach((el, i) => pressed(el, i === 0 ? !filters.size : filters.has(i - 1)));
    const panel = $("#route");
    panel.replaceChildren();
    route = [];
    panel.hidden = anchor === null;
    pressed($("#path"), anchor !== null);
    if (anchor !== null) {
      const { via, dist } = distancesFrom(anchor, false);
      if (anchor === selected) panel.textContent = name(anchor) + " からの行き先を選んでください。";
      else if (!isFinite(dist[selected])) panel.textContent = "経路が見つかりません。";
      else {
        for (let i = selected; i !== undefined; i = via[i]) route.push(i);
        route.reverse();
        add(panel, "div", "最短経路　" + dist[selected] + "区間");
        route.forEach((i, j) => {
          if (j) {
            const es = adj[route[j - 1]].get(i);
            panel.append(es.some((e) => e[0] === i) ? " ← " : " → ");
          }
          add(panel, "button", name(i), () => select(i));
        });
      }
      add(panel, "button", "解除", () => {
        anchor = null;
        update();
        fly();
      });
    }
  }
  function update() {
    distances = distancesFrom(selected).dist;
    $("#back").disabled = !past.length;
    $("#forward").disabled = !future.length;
    for (const id of ["overview", "around", "chain"]) pressed($("#" + id), mode === id);
    detail();
    relations();
    $("nav").replaceChildren();
    for (const i of new Set([...pins.slice(0, 3), ...past.slice(-3).map((x) => x[0]), selected])) {
      const el = add($("nav"), "button", name(i), () => {
        select(i);
        afterPick();
      });
      el.title = selector(i);
      pressed(el, i === selected);
    }
    request();
  }
  function afterPick() {
    if (app.clientWidth <= 780) canvas.scrollIntoView({ block: "nearest", behavior: "instant" });
    canvas.focus({ preventScroll: true });
  }
  $(".tabs").hidden = data.tree;
  ["すべて", "論理", "包含", "条件"].forEach((text, i) => {
    const b = add($(".tabs"), "button", text, () => {
      if (!i) filters.clear();
      else if (filters.has(i - 1)) filters.delete(i - 1);
      else filters.add(i - 1);
      if (filters.size === 3) filters.clear();
      update();
    });
    if (i) {
      b.style.setProperty("--style", ["solid", "dashed", "dotted"][i - 1]);
      b.style.setProperty("--color", typeColors[i - 1]);
    }
  });
  function highlight(i) {
    hover = i;
    request();
  }
  const norm = (s) =>
    s
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .trim()
      .toLowerCase();
  let cursor = -1;
  function closeSearch() {
    search.value = "";
    results.hidden = true;
    search.setAttribute("aria-expanded", "false");
    cursor = -1;
    highlight(-1);
  }
  function find() {
    results.replaceChildren();
    cursor = -1;
    const q = norm(search.value);
    const found = rows
      .map((row, i) => {
        const t = norm(name(i));
        const rank =
          t === q
            ? 0
            : t.startsWith(q)
              ? 1
              : t.includes(q)
                ? 2
                : norm(row.summary).includes(q) || norm(selector(i)).includes(q)
                  ? 3
                  : 4;
        return { i, rank };
      })
      .filter((t) => t.rank < 4)
      .sort((a, b) => a.rank - b.rank);
    let shown = 0;
    function more() {
      for (const { i } of found.slice(shown, shown + 80)) {
        const el = add(results, "button", "", () => {
          select(i);
          afterPick();
        });
        el.onmousedown = (e) => e.preventDefault();
        add(el, "span", name(i) || '""');
        add(el, "small", data.tree ? selector(i) : rows[i].summary.slice(0, 88));
        el.onmouseenter = () => highlight(i);
      }
      shown += 80;
    }
    more();
    results.onscroll = () => {
      if (shown < found.length && results.scrollTop + results.clientHeight >= results.scrollHeight - 80) more();
    };
    if (!found.length) results.textContent = "該当する項目はありません";
    results.hidden = false;
    results.scrollTop = 0;
    search.setAttribute("aria-expanded", "true");
  }
  search.oninput = find;
  search.onfocus = find;
  search.onclick = () => {
    if (results.hidden) find();
  };
  search.onkeydown = (e) => {
    if (e.isComposing) return;
    const items = Array.from(results.children);
    if (e.key === "Enter") {
      e.preventDefault();
      items[Math.max(0, cursor)]?.click();
    }
    if (/^Arrow(Down|Up)$/.test(e.key) && items.length) {
      e.preventDefault();
      cursor = (cursor + (e.key === "ArrowDown" ? 1 : cursor === -1 ? 0 : -1) + items.length) % items.length;
      items.forEach((el, i) => el.classList.toggle("mark", i === cursor));
      items[cursor].scrollIntoView({ block: "nearest" });
    }
  };
  $("#finder").onfocusout = (e) => {
    if (!$("#finder").contains(e.relatedTarget)) closeSearch();
  };
  // Signed W rotation, central projection from 4D and then a 3D camera.
  const blue = "#448eff",
    red = "#ff5969",
    white = "#ecfaff",
    tau = Math.PI * 2;
  const groupColors = ["#5be5cf", "#bf9aff", "#7cb5ff", "#fbbe74", "#ff93bf", "#9adea3", "#68d4ff"];
  const tones = rows.map((_, i) =>
    supportSeries
      ? xyz[i][3] < 0
        ? "#6fa7ff"
        : xyz[i][3] > 0
          ? "#ff8594"
          : "#73e3da"
      : groupColors[(parent(i) ?? i) % groupColors.length],
  );
  const box = Array.from({ length: 16 }, (_, i) => [1.65, 1, 0.85, 1].map((a, j) => (i & (1 << j) ? a : -a)));
  const ribs = box.flatMap((v, i) => [1, 2, 4, 8].filter((b) => !(i & b)).map((b) => [i, i + b]));
  const faces = [
    [0, 1, 3, 2],
    [4, 5, 7, 6],
    [0, 1, 5, 4],
    [2, 3, 7, 6],
    [0, 2, 6, 4],
    [1, 3, 7, 5],
  ];
  let W,
    H,
    dpr,
    hits = [],
    linkTargets = [],
    markers = [],
    dirty = false,
    lastTime = 0;
  const slice = $("#slice"),
    angle = $("#angle"),
    projectionControl = $("#projection");
  function camera() {
    const sch = !!projectionControl.selectedIndex,
      d = sch ? +$("#distance").value : 4.2;
    const phi = sch ? 0 : (angles * Math.PI) / 180,
      co = Math.cos(phi),
      si = Math.sin(phi);
    const cy = Math.cos(yaw),
      sy = Math.sin(yaw),
      cp = Math.cos(pitch),
      sp = Math.sin(pitch);
    function world(v) {
      const p = [v[0], v[1], v[2]],
        w = p[plane] * si + v[3] * co;
      p[plane] = p[plane] * co - v[3] * si;
      const f = (sch ? d - 1 : d) / (d - w);
      return [p[0] * f, p[1] * f, p[2] * f, w, f];
    }
    const target = world(origin);
    const eye = 13.5;
    function view(v) {
      const [i, j, k, w, f] = world(v),
        x = i - target[0],
        y = j - target[1],
        z = k - target[2];
      const z1 = cy * z - sy * x,
        depth = sp * y + cp * z1,
        scale = eye / Math.max(0.8, eye - depth);
      return { x: (cy * x + sy * z) * scale, y: (sp * z1 - cp * y) * scale, w, depth, scale: scale * f };
    }

    // Fit the full rotating frame. Use an origin independent of the current
    // selection when interpolating the camera so clicks never rearrange terms.
    const bounds = box.map((v) => {
      const [x, y, z] = world(v),
        z1 = cy * z - sy * x,
        s = eye / (eye - sp * y - cp * z1);
      return [(cy * x + sy * z) * s, (sp * z1 - cp * y) * s];
    });
    const xs = bounds.map((p) => p[0]),
      ys = bounds.map((p) => p[1]);
    const left = Math.min(...xs),
      right = Math.max(...xs),
      top = Math.min(...ys),
      bottom = Math.max(...ys);
    const fit = Math.min((W - (W < 520 ? 32 : 86)) / (right - left), (H - 119) / (bottom - top));
    const base = Math.min((W - 22) / 4.8, (H - 90) / 3.6);
    const blend = focusBlend;
    const factor = mix(fit, base, blend) * zoom;
    const ox = W / 2 + panX - ((left + right) * factor * (1 - blend)) / 2;
    const oy = H / 2 + 15 + panY - ((top + bottom) * factor * (1 - blend)) / 2;
    function screen(v) {
      const p = view(v);
      p.x = ox + p.x * factor;
      p.y = oy + p.y * factor;
      p.fade = clamp(0.63 + (p.scale - 1) * 0.8, 0.14, 1);
      return p;
    }
    return screen;
  }
  function stroke(a, b, color, thick = 1, opacity = 1, dash = []) {
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.strokeStyle = color;
    ctx.lineWidth = thick;
    ctx.globalAlpha = opacity;
    ctx.setLineDash(dash);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
  }
  function disk(p, r, color, alpha = 1) {
    ctx.fillStyle = color;
    ctx.globalAlpha = alpha;
    ctx.beginPath();
    ctx.arc(p.x, p.y, r, 0, tau);
    ctx.fill();
    ctx.globalAlpha = 1;
  }
  function halo(p, r, color, alpha) {
    const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
    grad.addColorStop(0, color);
    grad.addColorStop(0.35, color + "59");
    grad.addColorStop(1, color + "00");
    disk(p, r, grad, alpha);
  }
  function arrow(a, b, color, size, t = 0.64, opacity = 1) {
    const x = mix(a.x, b.x, t),
      y = mix(a.y, b.y, t),
      theta = Math.atan2(b.y - a.y, b.x - a.x);
    ctx.fillStyle = color;
    ctx.globalAlpha = opacity;
    ctx.beginPath();
    ctx.moveTo(x, y);
    for (const num of [-0.46, 0.46])
      ctx.lineTo(x - size * Math.cos(theta + num), y - size * Math.sin(theta + num));
    ctx.fill();
    ctx.globalAlpha = 1;
  }
  function frame(P, only) {
    const ps = box.map(P),
      section = box.slice(0, 8).map((v) => P([...v.slice(0, 3), +slice.value]));
    const intensity = only ? 1 : mode === "around" ? 0.32 : 0.81;
    for (const off of [0, 8]) {
      const color = off ? red : blue;
      for (const face of faces) {
        ctx.beginPath();
        for (const j of face) {
          const a = ps[off + j];
          ctx.lineTo(a.x, a.y);
        }
        ctx.fillStyle = color;
        ctx.globalAlpha = only ? 0.052 : 0.011 * intensity;
        ctx.closePath();
        ctx.fill();
        ctx.globalAlpha = 1;
      }
    }
    for (const [i, j] of ribs) {
      const a = ps[i],
        b = ps[j],
        c = i >= 8 ? red : blue;
      if (j - i === 8) {
        const zero = P([...box[i].slice(0, 3), 0]);
        for (const [p, color] of [
          [a, blue],
          [b, red],
        ]) {
          stroke(zero, p, color, only ? 1.6 : 1, intensity * 0.64);
          if (Math.hypot(zero.x - p.x, zero.y - p.y) > 14) arrow(zero, p, color, only ? 8 : 5, 0.79, intensity);
        }
        disk(zero, 1.5, white, intensity * 0.8);
      } else {
        const proximity = (a.fade + b.fade) / 2;
        stroke(a, b, c, (only ? 2 : 1.2) * (0.7 + proximity * 0.5), intensity * (0.45 + 0.55 * proximity));
        if (j < 8 && Math.abs(+slice.value) < 1)
          stroke(section[i], section[j], white, 1, intensity * (+slice.value === 0 ? 0.22 : 0.55), [3, 6]);
      }
    }
    ps.forEach((p, i) => {
      const color = i >= 8 ? red : blue;
      halo(p, only ? 15 : 9, color, intensity * 0.9);
      disk(p, only ? 4 : 2.3, color, intensity + 0.1);
      disk(p, 1, white, intensity);
    });
  }
  function field(P) {
    // A plane of reference beneath the graph, fixed to the same world coordinates.
    for (let x = -24; x <= 24; x++)
      for (let z = -12; z <= 12; z++) {
        const p = P([x * 0.17, -1.02, z * 0.17, 0]);
        if (p.x > 0 && p.x < W && p.y > 0 && p.y < H)
          disk(p, 0.85, "#82b5e6", 0.24 * (1 - Math.abs(x / 25)) * (1 - Math.abs(z / 13)));
      }
  }
  function compass(P) {
    const center = { x: 63, y: H - 90 };
    const base = P([0, 0, 0, 0]);
    const used = [];
    const colors = ["#ffd090", "#74e5dc", "#a790f2", "#ff8292"];
    for (const j of [2, 1, 0, 3]) {
      // The positive W ray projects to a point at the origin at 0 degrees.
      const v = [0, 0, 0, 0];
      v[j] = 0.015;
      const q = P(v);
      let unit = 0;
      for (let k = 0; k < 3; k++) {
        const u = [0, 0, 0, 0];
        u[k] = 0.015;
        const m = P(u);
        unit = Math.max(unit, Math.hypot(m.x - base.x, m.y - base.y));
      }
      const x = (q.x - base.x) / unit,
        y = (q.y - base.y) / unit;
      const length = Math.hypot(x, y),
        c = colors[j];
      const pt = { x: center.x + x * 33, y: center.y + y * 33 };
      if (length > 0.12) {
        stroke(center, pt, c, 1.7, 0.92);
        arrow(center, pt, c, 5.5, 1);
      } else {
        ctx.beginPath();
        ctx.arc(center.x, center.y, 6, 0, tau);
        ctx.strokeStyle = c;
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }
      const lx = length > 0.12 ? pt.x + (10 * x) / length : center.x - 12;
      let ly = length > 0.12 ? pt.y + (10 * y) / length : center.y - 9;
      for (const pos of used) if (Math.hypot(lx - pos.x, ly - pos.y) < 12) ly += 12;
      used.push({ x: lx, y: ly });
      ctx.fillStyle = c;
      ctx.font = "600 11px monospace";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("XYZW"[j], lx, ly);
    }
    disk(center, 2.5, white);
  }
  function textTag(p, txt, color, primary, important, used) {
    const mobile = W < 550,
      base = primary ? (mobile ? 14 : 18) : important ? (mobile ? 12 : 15) : mobile ? 11 : 12;
    const size = clamp(
      base * (0.93 + 0.12 * (p.scale - 1) + 0.08 * Math.log2(Math.max(1, zoom))),
      base - 1,
      base + 2,
    );
    ctx.font = (primary || important ? "600 " : "500 ") + size + "px system-ui,sans-serif";
    const cap = Math.min(W * (primary ? 0.5 : mobile ? 0.29 : 0.47), primary ? 240 : important ? 160 : 132);
    const full = txt;
    txt = txt.slice(0, 120);
    if (ctx.measureText(txt).width > cap) {
      let a = Array.from(txt);
      while (a.length && ctx.measureText(a.join("") + "…").width > cap) a.pop();
      txt = a.join("") + "…";
    }
    const w = ctx.measureText(txt).width + (important || primary ? 19 : 10),
      h = size + (primary ? 13 : important ? 10 : 6);
    const dx = w / 2 + p.r + 6,
      dy = h / 2 + p.r + 7;
    const sign = p.x < W / 2 ? -1 : 1;
    let best = null;
    const candidates = [
      [0, dy],
      [dx * sign, 0],
      [-dx * sign, 0],
      [0, -dy],
      [dx * sign, dy],
      [-dx * sign, dy],
      [dx * sign, -dy],
      [-dx * sign, -dy],
      [0, dy + 22],
      [0, -dy - 22],
    ];
    if (important && !primary && mode === "overview" && W < 520) candidates.unshift([dx * sign, 0]);
    for (const [u, v] of candidates) {
      const x = clamp(p.x + u, w / 2 + 4, W - w / 2 - 4),
        y = clamp(p.y + v, h / 2 + 62, H - h / 2 - 34);
      if (used.some((q) => Math.abs(q.x - x) < (q.w + w) / 2 + 2 && Math.abs(q.y - y) < (q.h + h) / 2 + 2))
        continue;
      best = { x, y, w, h };
      break;
    }
    if (!best && (primary || (important && used.length < 65))) {
      // A short leader can be preferable to losing a neighbour on a phone.
      let least = Infinity;
      for (let y = h / 2 + 62; y <= H - h / 2 - 34; y += h + 3)
        for (let x = w / 2 + 6; x <= W - w / 2 - 3; x += 15) {
          const cost = Math.hypot(x - p.x, y - p.y);
          if (
            cost >= least ||
            used.some((q) => Math.abs(q.x - x) < (q.w + w) / 2 + 2 && Math.abs(q.y - y) < (q.h + h) / 2 + 2)
          )
            continue;
          best = { x, y, w, h };
          least = cost;
        }
    }
    if (!best) return;
    const { x, y } = best;
    used.push(best);
    hits.push({ ...best, id: p.id, full });
    if (Math.hypot(x - p.x, y - p.y) > dy + 1) stroke(p, best, color, 0.9, 0.6);
    ctx.beginPath();
    ctx.roundRect(x - w / 2, y - h / 2, w, h, primary ? 9 : 6);
    ctx.globalAlpha = primary || important ? 1 : clamp(p.opacity + 0.26, 0.55, 1);
    ctx.fillStyle = primary ? "#f3e0b8" : important ? "#0e2034f5" : "#091726e6";
    ctx.fill();
    if (important && !primary) {
      ctx.strokeStyle = color + "99";
      ctx.lineWidth = 1;
      ctx.stroke();
    }
    ctx.fillStyle = primary ? "#172534" : important ? "#f2f9ff" : "#d4e6f8";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(txt, x, y + 0.3);
    ctx.globalAlpha = 1;
  }
  function paint() {
    if (!W || !H) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const bg = ctx.createRadialGradient(W * 0.48, H * 0.45, 0, W / 2, H / 2, Math.max(W * 0.61, H * 0.75));
    bg.addColorStop(0, "#132b43");
    bg.addColorStop(0.56, "#0b192a");
    bg.addColorStop(1, "#060e1b");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);
    const only = $("#only").checked,
      P = camera();
    hits = [];
    linkTargets = [];
    markers = [];
    if (!only) field(P);
    if ($("#frame").checked || only) frame(P, only);
    $("#scale").textContent = Math.round(zoom * 100) + "%";
    $("#degrees").textContent = Math.round(angles) + "°";
    angle.value = angles;
    $("#zero").textContent = (+slice.value > 0 ? "+" : "") + (+slice.value).toFixed(2);
    $("#dist").textContent = (+$("#distance").value).toFixed(2);
    if (only) {
      if (W > 640 && H > 380) compass(P);
      $("#stats").textContent = "16 頂点　32 辺　8 胞";
      return;
    }
    const cutoff = +$("#depth").value,
      epoch = mode === "chain",
      all = mode === "overview";
    const onPath = new Map(route.map((id, i) => [id, i]));
    const prior = new Set(support[selected].before);
    const later = new Set(support[selected].after);
    const scores = xyz.map((v, i) => {
      const p = P(v),
        dist = distances[i],
        focus = i === selected || i === hover,
        group = importantIds.has(i);
      const j = prior.has(i) ? -1 : later.has(i) ? 1 : 0,
        member = epoch && !!hasSupport(i),
        near = dist === 1,
        major = (all && (pinnedIds.has(i) || rows.length <= (W < 550 ? 10 : 18))) || near || onPath.has(i);
      const active = focus || major || member || (all && supportSeries && rows.length <= 48);
      const r = i === selected ? 10 : major ? 7 : member ? 4.3 : group ? 3.6 : parentIndex.has(i) ? 3.4 : 2.5;
      const mag = Math.sqrt(zoom) * p.scale * (W < 540 ? 0.72 : 1);
      p.r = clamp(r * mag, 0.95, focus ? 16 : major ? 11 : 6);
      if (!focus && rows.length > 350) p.r = Math.min(p.r, Math.max(1, Math.sqrt((W * H) / rows.length) * 0.13));
      p.opacity = focus
        ? 1
        : active
          ? 0.57 + 0.43 * p.fade
          : clamp((0.2 + 0.7 * p.fade) * (dist <= cutoff ? 1 : all ? 0.82 : 0.52), 0.13, 0.95);
      p.id = i;
      p.active = active;
      p.important = major;
      p.member = member;
      p.color =
        i === selected
          ? "#ffdb95"
          : member
            ? j < 0 || (!j && xyz[i][3] < xyz[selected][3])
              ? "#6fa7ff"
              : "#ff8594"
            : tones[i];
      p.priority =
        (i === hover
          ? 1100
          : i === selected
            ? 1200
            : onPath.has(i)
              ? 950
              : member
                ? j
                  ? 940
                  : 500
                : major
                  ? 800
                  : group
                    ? 500
                    : parentIndex.has(i)
                      ? 200
                      : 100) +
        p.fade * 16;
      return p;
    });
    // Enlarge the important points only where the projection leaves room.
    if (scores.length < 400)
      for (const p of scores) {
        if (!p.important && p.id !== selected) continue;
        const closest = Math.min(
          ...scores.filter((q) => q.active && q !== p).map((q) => Math.hypot(p.x - q.x, p.y - q.y)),
        );
        p.r = Math.min(Math.max(4, closest * 0.29), p.r * (W > 680 && !epoch ? 1.45 : 1));
      }
    const links = [];
    for (const edge of edges) {
      const [a, b, k] = edge;
      const p = scores[a],
        q = scores[b];
      const direct = a === selected || b === selected;
      const path = onPath.has(a) && onPath.has(b) && Math.abs(onPath.get(a) - onPath.get(b)) === 1;
      const cond = (epoch || (all && supportSeries)) && k === "condition_support";
      if (!matches([a, b, k]) && !path) continue;
      const level = Math.max(distances[a], distances[b]);
      const weight = path
        ? 5
        : direct
          ? 4
          : cond
            ? 3
            : a === hover || b === hover || (all && rows.length <= 30)
              ? 2
              : level <= cutoff
                ? 1
                : 0;
      const color = path
        ? "#ffdb95"
        : cond
          ? b === selected
            ? p.color
            : q.color
          : direct && selected === root
            ? q.color
            : typeColors[kind(k)];
      const es = adj[a].get(b);
      const lanes = es.length > 1 ? es.filter((e) => path || matches(e)) : es;
      // Opposite directions share the same physical normal.
      const lane = lanes.length > 1 ? (lanes.indexOf(edge) - (lanes.length - 1) / 2) * (a < b ? 1 : -1) : 0;
      links.push({ p, q, color, weight, k, lane });
    }
    links.sort((a, b) => a.weight - b.weight);
    for (const { p, q, color, weight, k, lane } of links) {
      const d = Math.hypot(q.x - p.x, q.y - p.y);
      if (d < 2) {
        if (p === q) {
          ctx.strokeStyle = color;
          ctx.lineWidth = 1.4;
          ctx.beginPath();
          ctx.arc(p.x + p.r + 9, p.y - p.r - 9, 12, 0, tau);
          ctx.stroke();
          arrow({ x: p.x + p.r + 17, y: p.y - p.r - 3 }, { x: p.x + p.r + 9, y: p.y - p.r + 3 }, color, 6, 1);
        }
        continue;
      }
      const vis = (p.fade + q.fade) / 2;
      const a = [
        (all ? 0.18 : 0.085) * vis,
        0.14 + vis * 0.25,
        0.32 + vis * 0.48,
        0.5 + vis * 0.41,
        0.66 + vis * 0.28,
        1,
      ][weight];
      const width = [0.84, 1, 1.35, 1.7, 1.6, 2.8][weight];
      const style = weight !== 5 ? [[], [6, 4], [2, 3]][kind(k)] : [];
      const target = weight >= 4 ? { p, q, k } : null;
      if (target) linkTargets.push(target);
      if (lane) {
        const off = Math.min(0.65, 39 / d) * lane;
        const mid = { x: (p.x + q.x) / 2 + (q.y - p.y) * off, y: (p.y + q.y) / 2 - (q.x - p.x) * off };
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        if (target) target.mid = mid;
        ctx.quadraticCurveTo(mid.x, mid.y, q.x, q.y);
        ctx.strokeStyle = color;
        ctx.lineWidth = width;
        ctx.globalAlpha = a;
        ctx.setLineDash(style);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.globalAlpha = 1;
        arrow(
          { x: (p.x + mid.x) / 2, y: (p.y + mid.y) / 2 },
          { x: (q.x + mid.x) / 2, y: (q.y + mid.y) / 2 },
          color,
          7,
          0.65,
          a,
        );
        continue;
      }
      if (weight > 2 && scores.length < 1200) stroke(p, q, color, width + 4, a * 0.085);
      stroke(p, q, color, width, a, style);
      if (weight >= 2 && d > 22) arrow(p, q, color, 7, Math.min(0.76, 1 - (q.r + 3) / d), a);
    }
    for (const p of scores.sort((a, b) => Number(a.active) - Number(b.active) || a.scale - b.scale)) {
      if (p.x < 0 || p.x > W || p.y < 0 || p.y > H) continue;
      markers.push(p);
      const { r, color, opacity } = p;
      if ((p.active || p.r > 2.1) && (scores.length < 1200 || p.id === selected))
        halo(p, r * (p.active ? 4.3 : 3.5), color, p.active ? 0.39 : opacity * 0.44);
      if (p.id === selected || (p.important && p.r > 3) || p.id === hover) {
        ctx.strokeStyle = color;
        ctx.globalAlpha = 0.74;
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        ctx.arc(p.x, p.y, r + 4, 0, tau);
        ctx.stroke();
        if (p.id === selected) {
          ctx.globalAlpha = 0.36;
          ctx.beginPath();
          ctx.arc(p.x, p.y, r + 9, 0, tau);
          ctx.stroke();
        }
        ctx.globalAlpha = 1;
      }
      if (r > 4 && p.active) {
        const light = ctx.createRadialGradient(p.x - r * 0.32, p.y - r * 0.38, r * 0.045, p.x, p.y, r);
        light.addColorStop(0, "#ffffff");
        light.addColorStop(0.25, color);
        light.addColorStop(0.68, color + "98");
        light.addColorStop(0.9, "#132238");
        light.addColorStop(1, color);
        disk(p, r, "#102235");
        disk(p, r, light, opacity);
      } else {
        disk(p, r, color, opacity);
        if (r > 2) disk({ x: p.x - r * 0.21, y: p.y - r * 0.24 }, r * 0.45, white, opacity * 0.78);
      }
    }
    const used = W <= 780 ? [{ x: W - 91, y: H - 23, w: 182, h: 48 }] : [{ x: W - 29, y: H / 2, w: 50, h: 184 }];
    if (W > 640 && H > 380) {
      compass(P);
      used.push({ x: 63, y: H - 90, w: 100, h: 94 });
    }
    // Geometry is never depth-capped. Limit only annotation work to the viewport.
    const capacity = Math.max(12, Math.min(110, Math.floor((W * H) / 4300)));
    const sorted = markers
      .slice()
      .sort((a, b) => b.priority - a.priority)
      .slice(0, capacity);
    for (const p of sorted.filter((p) => p.active)) used.push({ x: p.x, y: p.y, w: p.r * 2, h: p.r * 2 });
    const density = $("#density").selectedIndex;
    for (const p of sorted) {
      const main = p.id === selected || p.id === hover;
      if (!main && density === 0 && hits.length >= Math.max(8, Math.min(32, Math.floor((W * H) / 22500))))
        continue;
      if (!main && (density === 2 || (!density && !p.active && (W < 540 || p.r < (all ? 5.6 : 4.9))))) continue;
      const role = adj[selected].get(p.id)?.find((e) => kind(e[2]) === 0 && e[0] === selected && matches(e));
      const prefix = role && W > 580 ? types[role[2]] + "  ·  " : "";
      let extra = "";
      if (data.tree && rows[p.id].kind === "scalar" && (W > 570 || name(p.id).startsWith("["))) {
        extra = "  ·  " + rows[p.id].summary.slice(0, 48).replace(/\s+/g, " ");
      } else if (all && W > 570 && children[p.id].length) extra = "  ·  " + children[p.id].length;
      textTag(p, prefix + name(p.id) + extra, p.color, p.id === selected, p.important || main, used);
    }
    // Relationship captions use free space left by the node labels.
    if (!all && density !== 2 && markers.length < 500)
      for (const { p, q, k, weight, color, lane } of links) {
        if (weight < 4 || lane || Math.hypot(p.x - q.x, p.y - q.y) < 85) continue;
        const label = k === "parent_part_of" ? (p.id === selected ? "子" : "親") : types[k];
        const w = label.length * 12 + 10,
          h = 19;
        for (const t of [0.46, 0.57, 0.35]) {
          const x = mix(p.x, q.x, t),
            y = mix(p.y, q.y, t);
          if (
            x < w / 2 ||
            x > W - w / 2 ||
            y < 70 ||
            y > H - 42 ||
            used.some((a) => Math.abs(a.x - x) < (w + a.w) / 2 + 3 && Math.abs(a.y - y) < (h + a.h) / 2 + 2)
          )
            continue;
          used.push({ x, y, w, h });
          ctx.fillStyle = "#0a1828";
          ctx.beginPath();
          ctx.roundRect(x - w / 2, y - h / 2, w, h, 5);
          ctx.fill();
          ctx.font = "500 12px system-ui,sans-serif";
          ctx.fillStyle = color;
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText(label, x, y);
          break;
        }
      }
    $("#stats").textContent =
      rows.length +
      " 項目　" +
      edges.length +
      " 関係" +
      (W <= 780 ? "\n画面内 " : "　／　画面内 ") +
      markers.length +
      " 項目";
  }
  function request() {
    if (!dirty) {
      dirty = true;
      requestAnimationFrame(tick);
    }
  }
  function tick(t) {
    dirty = false;
    const dt = Math.min(50, t - lastTime);
    lastTime = t;
    const progress = (start, len) => 0.5 - 0.5 * Math.cos(Math.PI * clamp((t - start) / len, 0, 1));
    if (playing) angles = (angles + dt * 0.021) % 360;
    if (flip) {
      const u = progress(flip.t, 2150);
      angles = mix(flip.a, flip.b, u) % 360;
      if (u >= 1) pause();
    }
    if (flight) {
      const f = flight,
        u = progress(f.t, 540);
      focusBlend = mix(f.start, f.goal, u);
      origin = f.from.map((a, i) => mix(a, f.to[i], u));
      zoom = mix(f.zoom, f.final, u);
      panX = f.x * (1 - u);
      panY = f.y * (1 - u);
      if (u >= 1) flight = null;
    }
    paint();
    if (flight || playing || flip) request();
  }
  function fly(now = false) {
    const globalView = mode === "overview" || $("#only").checked || pinned || route.length > 1;
    const dest = globalView ? [0, 0, 0, 0] : xyz[selected];
    const goal = globalView ? 0 : 1;
    const targetZoom = globalView
      ? 1
      : rows.length < 20
        ? 1.4
        : mode === "chain"
          ? 2.15
          : importantIds.has(selected)
            ? 2.6
            : parentIndex.has(selected)
              ? 3.2
              : 2.05;
    if (reduced() || now) {
      focusBlend = goal;
      origin = dest.slice();
      zoom = targetZoom;
      panX = panY = 0;
      flight = null;
    } else
      flight = {
        start: focusBlend,
        goal,
        from: origin,
        to: dest,
        zoom,
        final: targetZoom,
        x: panX,
        y: panY,
        t: performance.now(),
      };
    request();
  }
  function pause() {
    playing = false;
    flip = null;
    setIcon($("#play"), "play", "四次元回転を再生");
  }
  function stopAll() {
    pause();

    if (flight) fly(true);
  }
  function projection() {
    const sch = !!projectionControl.selectedIndex;
    pause();
    $("#angleBar").hidden = sch;
    $("#schBar").hidden = !sch;
    $("#flip").disabled = sch;
    request();
  }
  projectionControl.onchange = projection;
  function setAngle(a) {
    pause();
    angles = a;
    request();
  }
  for (const t of [0, 90, 180, 270, 360]) add($("#ticks"), "button", t + "°", () => setAngle(t));
  angle.oninput = () => setAngle(+angle.value);
  on("flip", () => {
    pause();
    if (reduced()) setAngle((angles + 180) % 360);
    else {
      flip = { t: performance.now(), a: angles, b: angles + 180 };
      setIcon($("#play"), "pause", "回転を停止");
    }
    request();
  });
  on("play", () => {
    if (playing || flip) {
      pause();
      return;
    }
    playing = true;
    setIcon($("#play"), "pause", "回転を停止");
    request();
  });
  $("#plane").onchange = (e) => {
    plane = e.target.selectedIndex;
    request();
  };
  $("#only").onchange = (e) => {
    $("#frame").disabled = e.target.checked;
    fly(true);
  };
  $("#still").onchange = stopAll;
  for (const id of ["frame", "depth", "density", "distance", "slice"]) $("#" + id).oninput = request;
  on("zero", () => {
    slice.value = 0;
    request();
  });
  on("reset", reset);
  function magnify(n, x = W / 2, y = H / 2) {
    flight = null;
    const target = n ? clamp(zoom * n, 0.35, 12) : 1;
    panX = n ? x - W / 2 - ((x - W / 2 - panX) * target) / zoom : 0;
    panY = n ? y - H / 2 - ((y - H / 2 - panY) * target) / zoom : 0;
    zoom = target;
    request();
  }
  on("plus", () => magnify(1.26));
  on("minus", () => magnify(1 / 1.26));
  on("scale", () => magnify(0));
  function prefs(show) {
    $("#prefs").hidden = !show;
    $("#settings").setAttribute("aria-expanded", show);
  }
  on("settings", () => prefs($("#prefs").hidden));
  on("closePrefs", () => {
    prefs(false);
    $("#settings").focus();
  });
  on("help", () => {
    $("dialog").showModal();
  });
  on("close", () => $("dialog").close());
  app.addEventListener("pointerdown", (e) => {
    if (!e.target.closest("#settings,#prefs")) prefs(false);
    if (!e.target.closest("#finder")) closeSearch();
  });
  function panel() {
    const hidden = app.classList.toggle("compact");
    $("#panel").setAttribute("aria-expanded", String(!hidden));
  }
  on("panel", panel);
  let oldOverflow = "";
  function toggleWide() {
    const wide = app.classList.toggle("wide");
    if (wide) app.requestFullscreen?.().catch(() => {});
    else if (document.fullscreenElement === app) document.exitFullscreen().catch(() => {});
    if (wide) {
      oldOverflow = document.documentElement.style.overflow;
      document.documentElement.style.overflow = "hidden";
      app.scrollTop = 0;
    } else document.documentElement.style.overflow = oldOverflow;
    setIcon($("#wide"), wide ? "fold" : "expand", wide ? "閉じる" : "図を広げる");
    $("#wide").setAttribute("aria-expanded", wide);
  }
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement && app.classList.contains("wide")) toggleWide();
  });
  on("wide", toggleWide);
  on("save", () => {
    const a = document.createElement("a");
    a.download = "NenMap-" + data.title + ".png";
    a.href = canvas.toDataURL();
    a.click();
    prefs(false);
  });
  on("positions", () => {
    const file = new Blob(
      [
        JSON.stringify(
          { axes: ["x", "y", "z", "w"], w_basis: data.w_basis, coords: data.coords, selectors: data.selectors },
          null,
          2,
        ),
      ],
      { type: "application/json" },
    );
    const a = document.createElement("a");
    a.href = URL.createObjectURL(file);
    a.download = data.title + ".4d.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    prefs(false);
  });
  function resize() {
    W = canvas.clientWidth;
    H = canvas.clientHeight;
    dpr = Math.min(devicePixelRatio, 2);
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    request();
  }
  new ResizeObserver(resize).observe(canvas);
  function edgeAt(x, y) {
    // Test only highlighted links. The same control point is used for drawing.
    for (const { p, q, k, mid } of linkTargets) {
      const dx = q.x - p.x,
        dy = q.y - p.y;
      const u = ((x - p.x) * dx + (y - p.y) * dy) / (dx * dx + dy * dy);
      if (u <= 0 || u >= 1) continue;
      const offset = 2 * u * (1 - u);
      const px = mix(p.x, q.x, u) + (mid ? offset * (mid.x - (p.x + q.x) / 2) : 0);
      const py = mix(p.y, q.y, u) + (mid ? offset * (mid.y - (p.y + q.y) / 2) : 0);
      if (Math.hypot(px - x, py - y) < 5)
        return name(p.id) + " → " + name(q.id) + "　" + (k === "parent_part_of" ? "親 → 子" : types[k]);
    }
    return "";
  }
  function pick(x, y, touch = false) {
    const tag = hits.find((h) => Math.abs(h.x - x) <= h.w / 2 && Math.abs(h.y - y) <= h.h / 2);
    if (tag) return tag.id;
    let best = Infinity,
      id = -1;
    for (const p of markers) {
      const d = Math.hypot(p.x - x, p.y - y);
      if (d < best && d < Math.max(touch ? 16 : 8, p.r + 4)) {
        id = p.id;
        best = d;
      }
    }
    return id;
  }
  const pointers = new Map();
  let dragging = false,
    down,
    gap;
  function separation() {
    const [a, b] = [...pointers.values()];
    return Math.hypot(a.x - b.x, a.y - b.y);
  }
  canvas.onpointerdown = (e) => {
    if (e.button !== 0) return;
    canvas.setPointerCapture(e.pointerId);
    down = { x: e.clientX, y: e.clientY };
    pointers.set(e.pointerId, down);
    dragging = pointers.size > 1;
    if (dragging) gap = separation();
    $("#tip").hidden = true;
    canvas.style.cursor = "grabbing";
  };
  canvas.onpointermove = (e) => {
    const old = pointers.get(e.pointerId);
    if (!old) {
      const i = pick(e.offsetX, e.offsetY);
      canvas.style.cursor = i < 0 ? "grab" : "pointer";
      const tip = $("#tip");
      const edge = i < 0 ? edgeAt(e.offsetX, e.offsetY) : "";
      tip.hidden = i < 0 && !edge;
      if (i >= 0 || edge) {
        if (edge) tip.textContent = edge;
        else {
          const rel = (adj[selected].get(i) || []).map(
            ([a, b, k]) =>
              (selected === a ? "→ " : "← ") + (k === "parent_part_of" && selected === a ? "子" : types[k]),
          );
          tip.textContent =
            name(i) +
            "  ·  " +
            (data.tree ? selector(i) : rows[i].summary).slice(0, 80) +
            (rel.length ? "　" + rel.join(" ・ ") : "");
        }
        tip.style.left = clamp(e.offsetX + 12, 5, W - tip.offsetWidth - 5) + "px";
        tip.style.top = clamp(e.offsetY - 54, 5, H - tip.offsetHeight - 5) + "px";
      }
      if (hover !== i) highlight(i);
      return;
    }
    const x = e.clientX,
      y = e.clientY;
    if (Math.hypot(x - down.x, y - down.y) > 5) dragging = true;
    if (!dragging) return;
    pointers.set(e.pointerId, { x, y });
    if (pointers.size > 1) {
      const next = separation();
      if (gap > 0 && next > 0) magnify(next / gap);
      gap = next;
    } else if (e.shiftKey) {
      panX += x - old.x;
      panY += y - old.y;
    } else {
      yaw += (x - old.x) * 0.007;
      pitch -= (y - old.y) * 0.007;
    }
    highlight(-1);
  };
  canvas.onpointerup = (e) => {
    pointers.delete(e.pointerId);
    canvas.style.cursor = "grab";
    if (!dragging) {
      const i = pick(e.offsetX, e.offsetY, e.pointerType === "touch");
      if (i >= 0) {
        if (i === selected) panel();
        else select(i, mode === "chain" && hasSupport(i) ? "chain" : undefined);
      }
    }
  };
  canvas.onpointercancel = (e) => {
    dragging = true;
    pointers.delete(e.pointerId);
  };
  canvas.onpointerleave = () => {
    $("#tip").hidden = true;
    highlight(-1);
  };
  canvas.addEventListener(
    "wheel",
    (e) => {
      if (e.defaultPrevented) return;
      e.preventDefault();
      magnify(Math.exp(-clamp(e.deltaY, -160, 160) * 0.002), e.offsetX, e.offsetY);
    },
    { passive: false },
  );
  canvas.onkeydown = (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const handlers = {
      ArrowUp: () => (pitch += 0.1),
      ArrowDown: () => (pitch -= 0.1),
      ArrowRight: () => (yaw += 0.1),
      ArrowLeft: () => (yaw -= 0.1),
      "+": () => magnify(1.2),
      "=": () => magnify(1.2),
      "-": () => magnify(1 / 1.2),
      0: reset,
      Home: () => $("#home").click(),
    };
    if (Object.hasOwn(handlers, e.key)) {
      e.preventDefault();
      handlers[e.key]();
      request();
    }
  };
  document.addEventListener("keydown", (e) => {
    if ($("dialog").open || e.isComposing) return;
    if (e.target === document.body && !e.metaKey && !e.ctrlKey && !e.altKey) {
      if (e.key === "ArrowLeft") $("#back").click();
      if (e.key === "ArrowRight") $("#forward").click();
      if (e.key === "0") reset();
      if (e.key === "+" || e.key === "=") magnify(1.2);
      if (e.key === "-") magnify(1 / 1.2);
    }
    if (e.key === "Escape") {
      if (!results.hidden) closeSearch();
      else if (!$("#prefs").hidden) prefs(false);
      else if (app.classList.contains("wide")) toggleWide();
      else stopAll();
    }
    if (
      e.key === "/" &&
      !e.metaKey &&
      !e.ctrlKey &&
      !e.altKey &&
      document.activeElement !== search &&
      !e.target.matches("input,textarea,[contenteditable]")
    ) {
      e.preventDefault();
      search.focus();
      find();
    }
    if (app.classList.contains("wide") && e.key === "Tab") {
      const items = $$("button,input,summary,select,a,canvas").filter(
        (el) => !el.disabled && el.getClientRects().length,
      );
      if (e.shiftKey && document.activeElement === items[0]) {
        e.preventDefault();
        items.at(-1).focus();
      } else if (!e.shiftKey && document.activeElement === items.at(-1)) {
        e.preventDefault();
        items[0].focus();
      }
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopAll();
  });
  resize();
  update();

  document.fonts.ready.then(request);
})();
