/* Local diagram viewer. User YAML is parsed as data and rendered with textContent. */
(() => {
  "use strict";
  const mount = document.querySelector(".tbi-kmap");
  if (!mount) return;
  const langs = ["ja", "en", "ko", "zh-Hant", "es", "pt-BR", "pi", "sa"],
    languages = ["日本語", "English", "한국어", "繁體中文", "Español", "Português", "Pāli", "संस्कृतम्"];
  const lang = document.documentElement.lang,
    idx = Math.max(0, langs.indexOf(lang)),
    terms = mount.dataset.map === "terms";
  const t = [
    "用語を検索|表示言語|戻る|最初に戻る|直接の関係|出典|さらに先|設定例|関係の例|初期値に戻す|入力内容を保存|図に反映しました|入力を確認してください|行|直前の図を表示中|リンク先がありません|同じキーが複数あります|空白と記号を確認してください|アンカーと別名は使えません|上限|項目|入力欄|選択範囲|コピー|コピーしました|選択してコピーしてください|該当なし|図を広げる|閉じる|分類|依頼|確認|担当|担当者を決める|提出前に内容を確かめる|複数の文書は使えません|項目名と要約、リンクの形式を確認してください|詳しく見る|設定ファイル|この項目を中心に表示|前へ|次へ",
    "Find a term|Display language|Back|Home|Direct connections|Sources|Beyond this view|Settings|Relationships|Reset example|Save YAML|Diagram updated|Check input|Line|Showing last valid diagram|Unknown link|Duplicate key|Check indentation and punctuation|Anchors and aliases are not supported|Limit|items|Input|Selection|Copy|Copied|Select and copy the text|No results|Expand|Close|Group|Request|Review|Owner|Assign an owner|Review before sending|Use a single document|Check entry names, summaries and link syntax|Explore|Configuration|Center on this entry|Previous|Next",
    "용어 검색|표시 언어|뒤로|처음으로|직접 연결|출처|다음 단계|설정 예시|관계 예시|예시 초기화|YAML 저장|도표에 반영됨|입력을 확인하세요|행|마지막 유효한 도표 표시 중|없는 연결 대상|중복 키|들여쓰기와 기호를 확인하세요|앵커와 별칭은 지원하지 않습니다|한도|항목|입력|선택 범위|복사|복사 완료|텍스트를 선택해 복사하세요|결과 없음|확대|닫기|분류|요청|확인|담당|담당자를 정합니다|제출 전에 검토합니다|문서 하나만 입력하세요|항목 이름과 요약, 링크 형식을 확인하세요|자세히|설정 파일|이 항목을 중심으로 보기|이전|다음",
    "搜尋術語|顯示語言|返回|回到起點|直接關係|出處|下一層|設定範例|關係範例|重設範例|儲存 YAML|圖形已更新|請檢查輸入|行|保留上次有效圖形|找不到連結目標|鍵名重複|請檢查縮排及標點|不支援錨點與別名|上限|項目|輸入|選取範圍|複製|已複製|請選取文字後複製|無結果|放大|關閉|分類|申請|確認|負責人|指定負責人|送出前確認內容|請只輸入一份文件|請檢查項目名稱、摘要和連結格式|查看詳情|設定檔|以此項為中心|上一頁|下一頁",
    "Buscar término|Idioma|Volver|Inicio|Conexiones directas|Fuentes|Siguiente nivel|Configuración|Relaciones|Restablecer ejemplo|Guardar YAML|Diagrama actualizado|Revisa los datos|Línea|Último diagrama válido|Enlace sin destino|Clave duplicada|Revisa la sangría y los signos|No se admiten anclas ni alias|Límite|elementos|Entrada|Selección|Copiar|Copiado|Selecciona y copia el texto|Sin resultados|Ampliar|Cerrar|Grupo|Solicitud|Revisión|Responsable|Asignar responsable|Revisar antes de enviar|Usa un solo documento|Revisa nombres, resúmenes y enlaces|Explorar|Configuración|Centrar en este elemento|Anterior|Siguiente",
    "Buscar termo|Idioma|Voltar|Início|Conexões diretas|Fontes|Próximo nível|Configuração|Relações|Restaurar exemplo|Salvar YAML|Diagrama atualizado|Verifique a entrada|Linha|Último diagrama válido|Link sem destino|Chave duplicada|Verifique o recuo e a pontuação|Âncoras e aliases não são aceitos|Limite|itens|Entrada|Seleção|Copiar|Copiado|Selecione e copie o texto|Sem resultados|Ampliar|Fechar|Grupo|Pedido|Revisão|Responsável|Definir responsável|Revisar antes de enviar|Use apenas um documento|Verifique nomes, resumos e links|Explorar|Configuração|Centralizar neste item|Anterior|Próximo",
  ][idx].split("|");
  let styles, kinds, colours, usedKinds;
  const labels = [
    "因果|親子|主客|索引|因|果|親|子|主|客",
    "Causality|Hierarchy|Subject & object|Index|Cause|Effect|Parent|Child|Subject|Object",
    "인과|상하|주객|색인|원인|결과|상위|하위|주체|대상",
    "因果|親子|主客|索引|因|果|親|子|主|客",
    "Causalidad|Jerarquía|Sujeto y objeto|Índice|Causa|Efecto|Padre|Hijo|Sujeto|Objeto",
    "Causalidade|Hierarquia|Sujeito e objeto|Índice|Causa|Efeito|Pai|Filho|Sujeito|Objeto",
  ][idx].split("|");
  const roles = kind => styles.roles[kind];
  const el = (tag, p, txt, cls) => {
    const x = document.createElement(tag);
    if (cls) x.className = "km-" + cls;
    if (txt != null) x.textContent = txt;
    p?.append(x);
    return x;
  };
  function btn(p, label, fn, cls) {
    let b = el("button", p, label, cls);
    b.type = "button";
    b.onclick = fn;
    return b;
  }
  const short = (s, k = 28) =>
    Array.from(s).length > k
      ? Array.from(s)
          .slice(0, k - 1)
          .join("") + "…"
      : s;
  const getType = k => kinds.indexOf(k);
  const label = k => styles.names[getType(k)];
  const col = k => colours[getType(k)];
  let rows = [],
    edges = [],
    cur = 0,
    home = 0,
    history = [],
    variant = idx,
    page = 0,
    mode = 0,
    inputs,
    area,
    filter,
    active = -1;
  const title = (i) => {
    if (!terms) return rows[i].title;
    if (variant === 0 && rows[cur][0] === "苦諦" && rows[i][0] === "五取蘊") return "五蘊盛苦";
    return rows[i][variant];
  };
  const copy = [
    "奥行き|縮小|拡大|視点を戻す|動きを止める|動きを再開|ドラッグで回転 · 項目を選んで移動|YAMLを編集|図を表示",
    "Depth|Zoom out|Zoom in|Reset view|Pause motion|Resume motion|Drag to orbit · Select a node to move|Edit YAML|Show graph",
    "깊이|축소|확대|시점 초기화|동작 정지|동작 재생|드래그로 회전 · 항목을 선택하여 이동|YAML 편집|그래프 보기",
    "深度|縮小|放大|重設視角|暫停動態|恢復動態|拖曳旋轉 · 選取節點前往|編輯 YAML|顯示關係圖",
    "Profundidad|Alejar|Acercar|Restablecer vista|Pausar movimiento|Reanudar movimiento|Arrastra para girar · Elige un nodo para ir a él|Editar YAML|Mostrar gráfico",
    "Profundidade|Reduzir|Ampliar|Redefinir vista|Pausar movimento|Retomar movimento|Arraste para girar · Escolha um item para navegar|Editar YAML|Mostrar gráfico",
  ][idx].split("|");
  const control = el("div", mount, null, "bar");
  let absolute = false, world, triples;
  const modes = el("div", control, null, "coordinates");
  const names = ["相対|絶対","Relative|Absolute","상대|절대","相對|絕對","Relativo|Absoluto","Relativo|Absoluto"][idx];
  names.split("|").forEach((name,i) => {
    const b = btn(modes, name, () => {
      if (absolute === Boolean(i)) return;
      absolute = Boolean(i);
      for (const button of modes.children) button.setAttribute("aria-pressed", String(button === b));
      chip.lastChild.textContent = copy[6];
      motionKey.style.display = absolute ? "none" : "";
      depthGroup.style.display = absolute ? "none" : "";
      resetView();
      draw();
    });
    b.setAttribute("aria-pressed", String(!i));
  });
  const axisButton = el("button", control, "", "axis-button");
  axisButton.type = "button";
  axisButton.disabled = true;
  const back = btn(control, "← " + t[2], () => {
    if (history.length) go(history.pop(), false);
  });
  const homeButton = btn(control, t[3], () => go(home));

  const expand = btn(control, t[27], () => {
    const on = mount.classList.toggle("km-wide");
    expand.textContent = on ? t[28] : t[27];
    if (on) {
      mount.dataset.scroll = String(scrollY);
      document.documentElement.classList.add("km-open");
      mount.scrollTop = 0;
    } else {
      document.documentElement.classList.remove("km-open");
      scrollTo(0, Number(mount.dataset.scroll));
    }
    expand.setAttribute("aria-expanded", String(on));
    parent.postMessage({nenmap: "expand", on}, "*");
    requestAnimationFrame(resize);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !mount.querySelector("dialog[open]") && mount.classList.contains("km-wide")) expand.click();
  });
  const results = el("div", mount, null, "results"),
    nav = el("div", mount, null, "nav");
  if (terms) {
    rows = window.TbiTerms.rows;
    edges = window.TbiTerms.edges;
    cur = home = window.TbiTerms.pins[0];
    const sel = el("select", control);
    sel.setAttribute("aria-label", t[1]);
    for (const j of [...new Set([idx, 3, 6, 7, 0, 1, 2, 4, 5])]) sel.add(new Option(languages[j], j));
    sel.value = idx;
    sel.onchange = () => {
      variant = Number(sel.value);
      picker.showSelection();
      setNav();
      draw();
      find();
    };
    filter = el("input", control, null, "find");
    filter.type = "search";
    filter.placeholder = t[0];
    filter.setAttribute("aria-label", t[0]);
    filter.oninput = find;
    filter.onkeydown = (e) => {
      if (e.key === "Enter") results.querySelector("button")?.click();
    };
    setNav();
  } else {
    const [precedence, earlier, later] = [
      "時間的先行|先|後", "Precedence|Earlier|Later", "시간적 선행|이전|이후",
      "時間先後|先|後", "Precedencia|Antes|Después", "Precedência|Antes|Depois",
    ][idx].split("|");
    inputs = [
      "system:\n  database:\n    host: localhost\n    port: 5432\n  auth:\n    enabled: true\n    methods: [email, code]\n",
      `schema: structdoc.graph/v2
relations:
  precedes: {label: ${precedence}, symbol: '<', roles: [${earlier}, ${later}]}
axes: {x: precedes, y: parent_part_of, z: subject_object}
nodes:
  ${t[30]}:
    summary: ${t[34]}
    precedes: ['[[${t[31]}]]']
    subject_object: ['[[${t[31]}]]']
  ${t[31]}:
    summary: ${t[34]}
  ${t[32]}:
    summary: ${t[33]}
    parent_part_of: ['[[${t[31]}]]']
    cause: ['[[${t[30]}]]']
`,
    ];
    const drafts = inputs.slice();
    for (let i = 0; i < 2; i++)
      btn(nav, t[7 + i], () => {
        drafts[mode] = area.value;
        mode = i;
        area.value = drafts[i];
        apply(true);
      });
    btn(nav, t[9], () => {
      area.value = inputs[mode];
      apply(true);
    });
    btn(nav, t[10], () => {
      const url = URL.createObjectURL(new Blob([area.value], { type: "application/yaml" })),
        a = el("a");
      a.href = url;
      a.download = "example.yaml";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    });
  }
  function setNav() {
    nav.replaceChildren();
    for (let i of [window.TbiTerms.pins[1], window.TbiTerms.pins[0], ...window.TbiTerms.pins.slice(2)]) {
      const b = btn(nav, title(i), () => go(i));
      b.lang = langs[variant];
      b.classList.toggle("km-current", i === cur);
    }
  }
  function find() {
    results.replaceChildren();
    const norm = (s) =>
        s
          .normalize("NFD")
          .replace(/[\u0300-\u036f]/g, "")
          .toLowerCase()
          .trim(),
      q = norm(filter.value);
    if (!q) return;
    for (const [i, r] of rows.entries())
      if ((r[0] === "五取蘊" && "五蘊盛苦".includes(q)) || r.slice(0, 9).some((s) => norm(s).includes(q))) {
        const b = btn(results, title(i) + (variant === idx ? "" : " · " + r[idx]), () => {
          filter.value = "";
          results.replaceChildren();
          go(i);
        });
        b.lang = langs[variant];
      }
    if (!results.children.length) results.textContent = t[26];
  }
  control.append(expand);
  expand.className = "km-expand";
  const editor = el("div", mount, null, terms ? "viewer" : "editor");
  if (!terms) {
    area = el("textarea", editor);
    area.spellcheck = false;
    area.setAttribute("aria-label", "YAML · " + t[21]);
    area.value = inputs[0];
    area.autocomplete = "off";
    area.autocapitalize = "off";
    area.setAttribute("translate", "no");
    let timer;
    area.oninput = () => {
      clearTimeout(timer);
      timer = setTimeout(() => apply(false), 180);
    };
    area.onkeydown = (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        const prefix = area.value.slice(0, area.selectionStart).split("\n").pop();
        if (!prefix.trim()) return;
        e.preventDefault();
        area.setRangeText(
          "\n" + prefix.match(/^ */)[0] + (prefix.trim().endsWith(":") ? "  " : ""),
          area.selectionStart,
          area.selectionEnd,
          "end",
        );
        area.oninput();
      }
    };
  }
  const right = el("div", editor, null, "view"),
    status = el("div", right, null, "message"),
    stage = el("div", right, null, "stage");
  status.setAttribute("role", "status");
  status.hidden = terms;
  const canvas = el("canvas", stage);
  canvas.setAttribute("aria-hidden", "true");
  stage.setAttribute("role", "group");
  stage.setAttribute("aria-label", "3D · " + copy[6]);
  stage.tabIndex = 0;
  const ctx = canvas.getContext("2d", { alpha: true });
  const peers = el("div", right, null, "peers");
  peers.hidden = true;
  const foot = el("div", right, null, "foot"),
    side = el("div", mount, null, "side");
  side.setAttribute("aria-live", "polite");
  let nodeButtons = new Map();
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  let paused = motion.matches,
    depth = 4,
    over = -1;
  let w = 0,
    h = 0,
    dpr = 1,
    focus = 0,
    zoom = 1,
    desired = 1,
    yaw = 0,
    pitch = 0;
  let frameId = 0,
    visible = true,
    updatedAt = 0,
    elapsed = 0,
    scene = null,
    flight = null,
    painted = new Map();
  let camera = { x: 0, y: 0, z: 0 },
    stamps = [],
    draftVersion = 0;

  const limit = (x, l, u) => Math.max(l, Math.min(u, x)),
    mix = (a, b, t) => a + (b - a) * t,
    pi = Math.PI;
  const picker = createAxisPicker({
    button: axisButton, container: mount, language: idx,
    title: id => terms ? rows[id][variant] : rows[id].path?.join(" / ") || title(id),
    onApply() {
      world = null;
      draw();
    },
  });
  function loadAxes(ids, catalog, settings, preserve, exportable) {
    styles = relationStyles(catalog, labels, ["#ffb866", "#6fc2ff", "#52e4c0", "#dfb1ff"], true);
    kinds = catalog.keys;
    colours = styles.colors;
    triples = edges.map(([a,b,k]) => [a,b,getType(k)]);
    usedKinds = filterKinds(triples.map(e => e[2]));
    picker.load(ids, triples, styles, settings, preserve, exportable);
    world = null;
  }
  const clamps = (v, lim) => limit(v, -lim, lim);
  const groupType = (k) => getType(k);
  const directColour = (es) => colours[groupType(es[0][2])];
  const mainLabel = (i) => {
    const n = rows[i];
    return title(i) + (n.path && n.value !== undefined ? " = " + String(n.value) : "");
  };

  function go(id, save = true) {
    const moving = id !== cur;
    if (save && moving) history.push(cur);
    cur = id;
    page = 0;
    active = -1;
    if (terms) setNav();
    draw(moving);
  }
  function around(id) {
    const neighbors = new Map();
    for (const e of edges) {
      const [a, b, k] = e;
      if (k === "index" && active !== 3) continue;
      if (active >= 0 && getType(k) !== active) continue;
      if (a !== id && b !== id) continue;
      const other = a === id ? b : a;
      if (!neighbors.has(other)) neighbors.set(other, []);
      neighbors.get(other).push(e);
    }
    return neighbors;
  }
  function addSources(refs, sources) {
    for (const s of sources) {
      if (!/^(?:MN|SN|AN|DN)\d+(?:_\d+)?$/.test(s)) {
        refs.append(s + "　");
        continue;
      }
      const a = el("a", refs, s.replace("_", "."));
      a.href = "https://www.dhammatalks.org/suttas/" + s.slice(0, 2) + "/" + s + ".html";
      a.target = "_blank";
      a.rel = "noopener";
      refs.append("　");
    }
  }
  function detail() {
    side.replaceChildren();
    const n = rows[cur],
      caption = el("div", side, title(cur), "caption");
    if (terms) {
      caption.lang = langs[variant];
      const groups = window.TbiTerms.groups;
      const group = edges.find(([a, b, k]) => b === cur && k === "parent_part_of" && groups.includes(a));
      const counter = [
        "37項目の一つ",
        "One of the 37",
        "37개 항목 중 하나",
        "三十七項之一",
        "Uno de los 37",
        "Um dos 37",
      ][idx];
      const related = [
        "関連項目",
        "Related entry",
        "관련 항목",
        "相關條目",
        "Entrada relacionada",
        "Item relacionado",
      ][idx];
      el(
        "div",
        side,
        group
          ? counter + " · " + title(group[0])
          : groups.includes(cur)
            ? t[29] + " · " + (groups.indexOf(cur) + 1) + " / 7"
            : cur === window.TbiTerms.pins[1]
              ? "4 + 4 + 4 + 5 + 5 + 7 + 8 = 37"
              : related,
        "badge",
      );

      const cells = el("div", side, null, "terms");
      for (const j of new Set([idx, 3, 6, 7])) {
        let r = el("div", cells);
        el("small", r, languages[j]);
        el("div", r, n[j], "term").lang = langs[j];
        if (j === 7) el("small", r, n[8]).lang = "sa-Latn";
      }
      if (idx === 0) el("div", side, n[9]);
      let refs = el("div", side);
      refs.append(t[5] + "　");
      addSources(refs, n[10]);
    } else {
      const snippet = n.path
        ? { selector: n.path, ...(n.size != null ? { size: n.size } : { value: n.value }) }
        : {
            selector: ["nodes", n.title],
            summary: Array.from(n.summary).slice(0, 320).join(""),
            edges: edges
              .filter(([a, b]) => a === cur || b === cur)
              .slice(0, 24)
              .map(([a, b, k]) => ({ from: title(a), type: k, to: title(b) })),
          };
      const pre = el("pre", side, JSON.stringify(snippet, null, 2), "snippet");
      btn(side, t[23], async (e) => {
        let b = e.currentTarget;
        try {
          await navigator.clipboard.writeText(pre.textContent);
          b.textContent = t[24];
        } catch {
          let r = document.createRange();
          r.selectNodeContents(pre);
          getSelection().removeAllRanges();
          getSelection().addRange(r);
          b.textContent = t[25];
        }
      });
    }
    const all = around(cur);
    el("small", side, t[4] + " · " + all.size);
    const rel = el("div", side, null, "rel");
    for (let [j, list] of all) {
      let b = btn(rel, "", () => go(j));
      for (let [a, b1, k] of list) {
        let r = el(
          "span",
          b,
          (styles.catalog.undirected.has(getType(k)) ? label(k) :
            (getType(k) >= 4 ? label(k) + " " : "") +
            (a === cur ? "→ " : "← ") + roles(getType(k))[a === cur ? 1 : 0]) + " · ",
        );
        r.style.color = col(k);
      }
      el("span", b, title(j)).lang = terms ? langs[variant] : lang;
      if (terms) for (const [from, to, kind] of list) {
        const proof = window.TbiTerms.evidence?.[[from, to, kind].join(":")];
        if (!proof) continue;
        const box = el("details", rel, null, "evidence");
        const joiner = styles.catalog.undirected.has(getType(kind)) ? " ― " : " → ";
        el("summary", box, title(from) + joiner + title(to) + " · " + label(kind) + " · " + t[5]);
        if (proof.note) el("p", box, proof.note).lang = "ja";
        addSources(box, proof.sources);
      }
    }
  }
  // Keep the canvas, text labels and keyboard controls in one coordinate system.
  const icons = {
    back: "M19 12H4m6-6-6 6 6 6",
    home: "m3 11 9-8 9 8M5 10v10h5v-6h4v6h5V10",
    target: "M12 2v4m10 6h-4m-6 10v-4M2 12h4M12 4a8 8 0 1 0 .01 0M12 10a2 2 0 1 0 .01 0",
    pause: "M8 5v14m8-14v14",
    play: "m7 4 12 8-12 8z",
    minus: "M5 12h14",
    plus: "M5 12h14M12 5v14",
  };
  function icon(b, key, name) {
    b.title = name;
    b.setAttribute("aria-label", name);
    const ns = "http://www.w3.org/2000/svg",
      svg = document.createElementNS(ns, "svg"),
      path = document.createElementNS(ns, "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", icons[key]);
    svg.append(path);
    b.replaceChildren(svg);
  }
  icon(back, "back", t[2]);
  icon(homeButton, "home", t[3]);
  expand.setAttribute("aria-expanded", "false");
  const chip = el("div", stage, null, "hint");
  chip.setAttribute("aria-hidden", "true");
  el("span", chip, "3D", "dimension");
  el("span", chip, copy[6]);

  const counts = el("div", stage, null, "count");
  const tooltip = el("div", stage, null, "tooltip");
  tooltip.hidden = true;
  const legend = el("div", foot, null, "legend"),
    pages = el("div", foot, null, "pages");
  const controls = el("div", foot, null, "lens");
  const depthGroup = el("div", controls, null, "depth");
  el("span", depthGroup, copy[0]);
  const layers = [];
  for (let i = 1; i <= 4; i++) {
    const b = btn(depthGroup, i, () => {
      depth = i;
      draw();
    });
    b.title = copy[0] + " · " + i;
    b.setAttribute("aria-label", b.title);
    layers.push(b);
  }
  const tools = el("div", controls, null, "tools");
  function tool(k, name, fn) {
    const b = btn(tools, "", fn);
    icon(b, k, name);
    return b;
  }
  tool("minus", copy[1], () => magnify(1 / 1.2));
  const factor = btn(tools, "100%", () => magnify(0), "percent");
  factor.title = copy[3];
  tool("plus", copy[2], () => magnify(1.2));
  tool("target", copy[3], () => resetView());
  const motionKey = tool("pause", copy[4], () => pause(!paused));
  function pause(v) {
    paused = v;
    icon(motionKey, v ? "play" : "pause", v ? copy[5] : copy[4]);
    motionKey.setAttribute("aria-pressed", String(v));
    if (paused) {
      if (flight) yaw = pitch = 0;
      flight = null;
      zoom = desired;
    }
    requestPaint();
  }
  motion.addEventListener?.("change", (e) => pause(e.matches));
  function magnify(k) {
    desired = k ? limit(desired * k, 0.55, absolute ? 6 : 2.25) : 1;
    if (paused) zoom = desired;
    factor.textContent = Math.round(desired * 100) + "%";
    requestPaint();
  }
  function resetView() {
    yaw = pitch = 0;
    flight = null;
    magnify(0);
    zoom = 1;
    requestPaint();
  }
  if (area) {
    const sourcePane = el("div", editor, null, "source");
    editor.prepend(sourcePane);
    const bar = el("div", sourcePane, null, "file");
    el("span", bar, "YAML");
    let info = el("span", bar);
    sourcePane.append(area);
    const refresh = () => {
      info.textContent =
        area.value.split("\n").length +
        " " +
        (idx === 0 ? "行" : ["", "lines", "줄", "行", "líneas", "linhas"][idx]);
    };
    area.addEventListener("input", refresh);
    nav.addEventListener("click", refresh);
    refresh();
    btn(
      sourcePane,
      copy[8] + " ↓",
      () => {
        right.scrollIntoView({ block: "center", behavior: paused ? "instant" : "smooth" });
        stage.focus({ preventScroll: true });
      },
      "jump",
    );
    btn(
      right,
      copy[7] + " ↑",
      () => {
        sourcePane.scrollIntoView({ block: "center", behavior: paused ? "instant" : "smooth" });
        area.focus({ preventScroll: true });
      },
      "jump",
    );
  }
  function rebuildFooter(count, cap) {
    back.disabled = !history.length;
    legend.replaceChildren();
    pages.replaceChildren();
    if (terms || !rows[0].path) {
      for (let i = 0; i < kinds.length; i++) {
        if (!usedKinds.has(i)) continue;
        const b = btn(legend, "", () => {
          active = active === i ? -1 : i;
          page = 0;
          draw();
        });
        b.style.setProperty("--accent", colours[i]);
        if (i < 4) el("i", b, null, "line" + i);
        else el("span", b, styles.marks[i]).style.color = colours[i];
        el("span", b, styles.names[i]);
        b.setAttribute("aria-pressed", String(active === i));
        b.classList.toggle("km-muted", active >= 0 && active !== i);
      }
    } else {
      let path = el("span", legend, JSON.stringify(rows[cur].path), "note");
      path.title = path.textContent;
    }
    if (count > cap) {
      btn(pages, "‹ " + t[40], () => {
        page--;
        draw();
      }).disabled = !page;
      el("span", pages, page + 1 + " / " + Math.ceil(count / cap));
      btn(pages, t[41] + " ›", () => {
        page++;
        draw();
      }).disabled = (page + 1) * cap >= count;
    }
    for (const [i, b] of layers.entries()) b.setAttribute("aria-pressed", String(depth === i + 1));
    if (!count && active !== -1) counts.textContent = t[26];
    else counts.textContent = "";
  }

  // Coordinates are in world units. Start the next layout at the selected object's
  // actual 3D position, including a point picked part way through a camera flight.
  function prepareSize() {
    const nw = stage.clientWidth,
      nh = stage.clientHeight,
      ratio = Math.min(2, window.devicePixelRatio || 1);
    if (w === nw && h === nh && dpr === ratio) return false;
    w = nw;
    h = nh;
    dpr = ratio;
    focus = Math.max(460, h * 1.13, w * 0.71);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
    return true;
  }
  function resize() {
    if (!rows.length || !prepareSize()) return;
    draw(false, true);
  }
  function makeScene(base) {
    const near = around(cur);
    const space = relationSpace(cur, triples, kinds.map((_,i) => active < 0 || i === active), picker.projection);
    const related = space.indexed;
    const isChild = (id) => near.get(id).some(([a, , k]) => a === cur && k === "parent_part_of");
    const isParent = (id) => near.get(id).some(([, b, k]) => b === cur && k === "parent_part_of");
    const all = [...near.keys()].filter((i) => i !== cur);
    all.sort((a, b) => Number(isChild(b)) - Number(isChild(a)));
    const mini = w < 540,
      cap = w > 760 && h > 480 ? 10 : 8;
    page = Math.min(page, Math.max(0, Math.ceil(all.length / cap) - 1));
    const direct = all.slice(page * cap, (page + 1) * cap);
    const N = direct.length;
    // A consistent first bearing preserves the order of a list between selections.
    if (N < 6) direct.sort((a, b) => Number(isParent(b)) - Number(isParent(a)));
    const adj = new Map();
    for (const [a, b, k] of edges)
      if (a !== b && k !== "index" && (active < 0 || getType(k) === active)) {
        for (let [i, j] of [
          [a, b],
          [b, a],
        ]) {
          if (!adj.has(i)) adj.set(i, []);
          adj.get(i).push([j, k]);
        }
      }
    const spots = new Map(),
      taken = [];
    const put = (id, l, x, y, z, r, c, parent, showLabel = true) => {
      const s = 1 + z / focus;
      const p = {
        id,
        l,
        x: base.x + x * s,
        y: base.y + y * s,
        z: base.z + z,
        r: r * s,
        c,
        parent,
        showLabel,
        alpha: 1,
        px: x,
        py: y,
      };
      spots.set(id, p);
      taken.push({ x, y, r: l < 2 ? r + 10 : l === 2 ? 14 : 9 });
      return p;
    };
    let R = limit(Math.min(w * 0.085, h * 0.127), mini ? 43 : 54, 84);
    let r = limit(Math.min(w * 0.071, h * 0.092), mini ? 35 : 42, 62);
    if (!terms && w > 460) {
      R += 6;
      r += N < 5 ? 7 : 3;
    }
    if (mini && N >= 7) r = limit(w * 0.104, 29, 37);
    if (mini && N >= 6) R = Math.min(R, w * 0.13);
    const rx = Math.min(w / 2 - r - (mini ? 12 : 34), w * (N <= 4 ? 0.331 : 0.378), h * 0.663);
    const ry = Math.min(h * 0.344, h / 2 - r - 37);
    put(cur, 0, 0, 0, 0, R, "#69e0fb", null);
    let start = -pi / 2;
    // Keep a triangle visible when two neighbors also link to each other.
    const triangle = N === 2 && (adj.get(direct[0]) || []).some(([id]) => id === direct[1]);
    if (N === 2 && w > 540 && !direct.some(isParent)) start = pi + 0.36;
    if (N === 1) start = isChild(direct[0]) ? pi * 0.38 : -pi * 0.63;
    if (N === 4 && w > 570 && direct.every((i) => !isParent(i))) start = -pi * 0.75;
    if (N >= 6 && mini && N % 2 === 0) start += pi / N;
    if (N === 10 && !mini) start += pi / N;
    const angles = direct.map((_, j) => triangle ? (mini ? [-1.01, 1.01] : [pi + 0.72, -0.72])[j] : start + (j * 2 * pi) / N);
    space.arrange(direct, angles).forEach((id, j) => {
      const a = angles[j];
      const x = rx * Math.cos(a),
        y = ry * Math.sin(a);
      const z = focus * (0.16 - 0.125 * Math.sin(a) + 0.052 * Math.cos(a * 2 + 0.45) + 0.16 * space.points.get(id)[2]);
      let radius = r * (0.97 + 0.067 * Math.sin(a));
      if (N >= 6)
        for (let i = 0; i < N; i++) {
          if (i === j) continue;
          const b = start + (i * 2 * pi) / N;
          radius = Math.min(radius, (Math.hypot(x - rx * Math.cos(b), y - ry * Math.sin(b)) - 10) * 0.48);
        }
      radius = Math.min(radius, Math.hypot(x, y) - R - (mini ? 16 : 35));
      put(id, 1, x, y, z, Math.max(23, radius), directColour(near.get(id)), cur);
    });
    // Breadth-first, round-robin across branches. Only real edges generate nodes.
    // Keep the backdrop clear of the main arrowheads and their end labels.
    for (const id of direct) {
      const point = spots.get(id);
      const len = Math.hypot(point.px, point.py);
      for (let d = R + 10; d < len - point.r; d += 20) {
        taken.push({ x: (d * point.px) / len, y: (d * point.py) / len, r: mini ? 9 : 16 });
      }
    }
    let frontier = direct;
    const maxNodes = mini ? 42 : 92;
    for (let l = 2; l <= depth && frontier.length && spots.size < maxNodes; l++) {
      let next = [],
        pending = new Set();
      const groups = frontier.map((i) =>
        (adj.get(i) || []).filter(([j]) => !spots.has(j) && !near.has(j)),
      );
      const span = Math.max(...groups.map((g) => g.length));
      for (let q = 0; q < span && spots.size < maxNodes; q++)
        for (let m = 0; m < groups.length && spots.size < maxNodes; m++) {
          const pair = groups[m][q];
          if (!pair) continue;
          const [id, k] = pair;
          if (pending.has(id)) continue;
          pending.add(id);
          const parent = frontier[m],
            origin = spots.get(parent);
          const angle = Math.atan2(origin.py, origin.px);
          const reach = Math.min(w, h) * (l === 2 ? 0.263 : 0.181);
          let best = -Infinity,
            x = 0,
            y = 0,
            space = 0;
          for (let s = 0; s < 100; s++) {
            const a = angle + (s + id * 7 + l * 3) * 2.3999632;
            const move = reach * (0.43 + ((id * 17 + s * 47) % 103) / 79);
            const u = origin.px + move * Math.cos(a),
              v = origin.py + move * Math.sin(a);
            if (Math.abs(u) > w / 2 - 18 || v > h / 2 - 26 || v < -h / 2 + 43) continue;
            let gap = 108;
            for (const p of taken) {
              const dx = u - p.x,
                dy = v - p.y;
              gap = Math.min(gap, Math.sqrt(dx * dx + dy * dy) - p.r);
            }
            let score =
              Math.min(gap, mini ? 31 : 58) * 1.8 -
              Math.abs(move - reach) * 0.19 +
              Math.cos(angle - a) * 7;
            if (gap < 0) score -= 200;
            if (score > best) {
              best = score;
              x = u;
              y = v;
              space = gap;
            }
          }
          const far = focus * (l === 2 ? 0.62 : l === 3 ? 1.13 : 1.75) + focus * (((id * 13) % 17) / 95);
          put(
            id,
            l,
            x,
            y,
            far,
            l === 2 ? 5.3 : l === 3 ? 3.5 : 2.6,
            colours[getType(k)],
            parent,
            space > (mini ? 12 : 18),
          );
          next.push(id);
        }
      frontier = next;
    }
    // A peer outside the selected depth gets a separate marker, not a fabricated parent.
    const outside = [...related].filter(id => !spots.has(id));
    for (const [j,id] of outside.slice(0, 12).entries()) {
      const angle = (j + 0.5) * 2 * pi / Math.min(12, outside.length);
      put(id, 3, (w/2 - 48)*Math.cos(angle), (h/2 - 54)*Math.sin(angle), focus*.68, 6, colours[3], null);
    }
    for (const id of related) if (spots.has(id)) spots.get(id).c = colours[3];
    const lines = [];
    const parallels = new Map();
    for (const [a, b, k] of edges) {
      if (k === "index") continue;
      if (!spots.has(a) || !spots.has(b) || (active !== -1 && active !== getType(k)) || a === b) continue;
      const key = Math.min(a, b) + "-" + Math.max(a, b);
      let count = parallels.get(key) || 0;
      parallels.set(key, count + 1);
      lines.push({ a, b, k, key, count, front: a === cur || b === cur });
    }
    for (const e of lines)
      e.offset = (e.count - (parallels.get(e.key) - 1) / 2) * 12 * (e.a > e.b ? -1 : 1);

    return { base, spots, lines, related, cur, cap, total: all.length, draftVersion };
  }
  function fitLabels() {
    if (!scene) return;
    for (const [i, b] of nodeButtons) {
      const d = scene.spots.get(i);
      if (!d || d.l > 1) continue;
      const name = b.firstChild,
        span = d.r / (1 + (d.z - scene.base.z) / focus);
      let size = limit(span * (d.l === 0 ? 0.397 : 0.36), 12, d.l === 0 ? 32 : 22);
      if (!terms) size = Math.min(size, span * 0.32);
      const room = span * 1.56;
      const glyphs = Array.from(name.textContent).length;
      const weight = terms && [0, 2, 3].includes(variant) ? 1 : 0.6;
      const count = glyphs * weight;
      size = Math.min(
        size,
        (room * Math.max(1, Math.min(2.5, Math.ceil((count * size) / room)))) / Math.max(1, count),
      );
      if (!terms && b.childElementCount > 1) {
        size = Math.min(size, room / Math.max(1, count * 0.6));
        b.style.setProperty(
          "--scalar",
          Math.max(
            10,
            Math.floor(Math.min(size, (span * 1.64) / (0.61 * b.lastChild.textContent.length))),
          ) + "px",
        );
      }
      b.style.setProperty("--label", Math.max(10, Math.round(size)) + "px");
    }
  }
  function makeButton(id) {
    const b = btn(stage, "", () => {
      if (id !== cur) go(id);
      else resetView();
    });
    b.addEventListener("pointerenter", (e) => {
      if (e.pointerType !== "touch") hover(id);
    });
    b.addEventListener("pointerleave", () => {
      if (over === id) hover(-1);
    });
    b.addEventListener("focus", () => {
      if (b.matches(":focus-visible")) hover(id);
    });
    b.addEventListener("blur", () => {
      if (over === id) hover(-1);
    });
    return b;
  }
  function hover(id) {
    over = id;
    tooltip.hidden = true;
    if (absolute) { redraw(); return; }
    if (id !== -1 && scene?.spots.has(id)) {
      const p = scene.spots.get(id);
      if (p.l >= 2 || mainLabel(id).length > 10) {
        tooltip.textContent = short(mainLabel(id), 155);
        tooltip.lang = terms ? langs[variant] : lang;
        tooltip.hidden = false;
      }
    }
    requestPaint();
  }
  function syncButtons() {
    const fresh = new Map();
    for (const [i, p] of scene.spots) {
      const b = nodeButtons.get(i) || makeButton(i);
      b.style.cssText = "";
      b._diameter = undefined;
      b.className = p.l === 0 ? "km-focus" : p.l === 1 ? "km-neighbor" : "km-outer";
      b.lang = terms ? langs[variant] : lang;
      b.setAttribute("aria-label", mainLabel(i));
      b.setAttribute("aria-pressed", String(cur === i));
      b.title = mainLabel(i);
      b.dataset.depth = p.l;
      b.replaceChildren();
      if (p.l <= 1) {
        el("span", b, short(title(i), 52), "label");
        const value = rows[i].value;
        if (value !== undefined) el("span", b, short(String(value), 22), "value");
      }
      if (!ctx) {
        b.textContent = mainLabel(i);
        b.style.setProperty("--shade", p.c);
      }
      fresh.set(i, b);
    }
    for (const [i, b] of nodeButtons) if (!fresh.has(i)) b.remove();
    nodeButtons = fresh;
    if (!absolute) fitLabels();
  }
  function draw(travel = false, sized = false) {
    if (!rows.length) return;
    prepareSize();
    if (!w || !h) return;
    if (absolute) {
      world ??= absoluteSpace(rows.map((_,i) => i), triples, picker.projection);
      flight = null;
      chip.lastChild.textContent = coordinates(world.get(cur));
      const spots = new Map([...world.keys()].map(id => [id,{id,l:2}]));
      scene = {spots,lines:[]};
      over = -1;
      tooltip.hidden = true;
      syncButtons();
      peers.replaceChildren();
      const related = relationSpace(cur, triples, kinds.map((_,i) => active<0 || active===i)).indexed;
      peers.hidden = !related.size;
      if (related.size) el("strong",peers,labels[3]);
      for (const id of related) btn(peers,title(id),()=>go(id));
      detail();
      rebuildFooter(world.size,world.size);
      stage.dataset.travel = "settled";
      paint(performance.now());
      return;
    }
    const previous = scene;
    if (travel && previous?.draftVersion === draftVersion) {
      const box = stage.getBoundingClientRect();
      const center = box.top + box.height / 2;
      if (center < 60 || center > innerHeight - 60) {
        stage.scrollIntoView({ block: "center", behavior: paused ? "instant" : "smooth" });
      }
    }
    let origin = painted.get(cur);
    const sameDoc = previous?.draftVersion === draftVersion;
    travel = Boolean(travel && sameDoc && !paused && ctx);
    if (travel && !origin) {
      // A search or shortcut can target a point beyond the visible neighborhood.
      origin = { x: camera.x + w * 0.29, y: camera.y - h * 0.25, z: camera.z + focus * 0.86 };
    }
    let base = travel ? { x: origin.x, y: origin.y, z: origin.z } : { x: 0, y: 0, z: 0 };
    if (!origin || travel || !sameDoc || previous?.cur !== cur) {
      if (!sameDoc || previous?.cur !== cur) {
        desired = 1;
        factor.textContent = "100%";
      }
      if (!travel) {
        yaw = pitch = 0;
        zoom = desired;
      }
    }
    scene = makeScene(base);
    flight = null;
    if (travel) {
      const points = new Map();
      for (const [id, d] of scene.spots) {
        let from = painted.get(id);
        if (!from) {
          const start = painted.get(d.parent) || origin;
          from = {
            ...d,
            x: mix(start.x, d.x, 0.4),
            y: mix(start.y, d.y, 0.4),
            z: d.z + focus * 0.28,
            r: d.r * 0.46,
            alpha: 0,
          };
        }
        points.set(id, { from, to: d });
      }
      const departing = [];
      for (const [id, q] of painted) if (!points.has(id) && q.alpha > 0.1) departing.push(q);
      flight = {
        ts: performance.now(),
        camera: { ...camera },
        zoom,
        yaw,
        pitch,
        points,
        departing,
        previous,
        duration: 930,
      };
    } else camera = { ...base };
    hover(-1);
    syncButtons();
    if (!sized) {
      peers.replaceChildren();
      peers.hidden = !scene.related.size;
      if (scene.related.size) {
        el("strong", peers, labels[3]);
        for (const id of scene.related) {
          const peer = btn(peers, title(id), () => go(id));
          peer.lang = terms ? langs[variant] : lang;
        }
      }
      detail();
    }
    rebuildFooter(scene.total, scene.cap);
    stage.dataset.travel = flight ? "moving" : "settled";
    paint(performance.now());
    requestPaint();
  }

  // World -> camera -> image plane. Panning, depth, pitch and yaw affect the same
  // projection for the lights, node text, arcs, hit areas and distant branches.
  function project(p, view) {
    const dx = p.x - camera.x,
      dy = p.y - camera.y,
      dz = p.z - camera.z;
    const sx = dx * view.cy + dz * view.sy;
    const depth = dz * view.cy - dx * view.sy;
    const sy = dy * view.cp - depth * view.sp,
      sz = dy * view.sp + depth * view.cp;
    const scale = (view.zoom * focus) / Math.max(0.26 * focus, focus + sz);
    return {
      ...p,
      sx: w / 2 + sx * scale,
      sy: h / 2 + sy * scale,
      sd: sz,
      scale,
      sr: scale * p.r,
      alpha: p.alpha * limit((sz / focus + 0.64) * 4, 0, 1),
    };
  }
  const textures = new Map();
  function glass(color, selected) {
    const key = color + (selected ? "*" : "");
    if (textures.has(key)) return textures.get(key);
    const sprite = document.createElement("canvas");
    sprite.width = sprite.height = 536;
    const c = sprite.getContext("2d");
    c.translate(268, 268);
    const r = 162;
    function disc(g, size = r) {
      c.fillStyle = g;
      c.beginPath();
      c.arc(0, 0, size, 0, 2 * pi);
      c.fill();
    }
    function rim(radius, stroke, l = 1, from = 0, to = 2 * pi) {
      c.strokeStyle = stroke;
      c.lineWidth = l;
      c.beginPath();
      c.arc(0, 0, radius, from, to);
      c.stroke();
    }
    function gradient(x, y, d, stops) {
      const g = c.createRadialGradient(x, y, 0, x, y, d);
      for (const [k, s] of stops) g.addColorStop(k, s);
      return g;
    }
    disc(
      gradient(0, 0, 267, [
        [0, color + "40"],
        [0.52, color + (selected ? "5e" : "42")],
        [0.66, color + "24"],
        [0.84, color + "0c"],
        [1, color + "00"],
      ]),
      267,
    );
    disc("#051123");
    // A colored Fresnel edge, a cool upper-left key light and a soft reflected floor.
    disc(
      gradient(0, 0, r, [
        [0, "#112842"],
        [0.65, "#10253d"],
        [0.82, "#102a45"],
        [0.945, color + "60"],
        [0.99, color + "ba"],
        [1, "#d3efff"],
      ]),
    );
    disc(
      gradient(-52, -102, 195, [
        [0, "#f0ffff2e"],
        [0.48, color + "1b"],
        [1, color + "00"],
      ]),
    );
    disc(
      gradient(70, 172, 165, [
        [0, color + "70"],
        [1, color + "00"],
      ]),
    );
    c.save();
    c.beginPath();
    c.arc(0, 0, r - 2, 0, pi * 2);
    c.clip();
    c.rotate(-0.43);
    c.scale(1, 0.65);
    disc(
      gradient(0, -228, 159, [
        [0, "#edffff44"],
        [0.68, "#ecfeff08"],
        [1, "#ffffff00"],
      ]),
      360,
    );
    c.restore();
    rim(r - 1, color + "d4", 2.4);
    rim(r + 8, color + "63", 1.4);
    rim(r - 6, "#011a3475", 3);
    rim(r - 2, "#efffffcc", 3.3, 3.57, 4.89);
    rim(r - 2, color, 2.6, 0.42, 1.3);
    if (selected) {
      rim(r + 18, color + "83", 1.5);
      rim(r + 25, color + "35", 1);
      for (let j = 0; j < 4; j++) rim(r + 18, "#d6faff", 3.8, (j * pi) / 2 - 0.078, (j * pi) / 2 + 0.078);
    }
    textures.set(key, sprite);
    return sprite;
  }
  function dot(x, y, r, c) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, pi * 2);
    ctx.fillStyle = c;
    ctx.fill();
  }
  function stroke(x, y, a, b, c, l = 1) {
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(a, b);
    ctx.strokeStyle = c;
    ctx.lineWidth = l;
    ctx.stroke();
  }
  function field(view) {
    // A fine perspective lattice is tethered to the world, not to the viewport.
    const offX = camera.x + camera.z * 0.33,
      offY = camera.y - camera.z * 0.2;
    for (let i = 0; i < 2; i++) {
      const space = i ? 119 : 62;
      const shiftX = ((offX % space) + space) % space,
        shiftY = ((offY % space) + space) % space;
      const depth = i ? focus * 0.43 : focus * 1.38;
      const extent = w * 1.6,
        ey = h * 1.57;
      const x0 = -(Math.ceil(extent / space) * space) - shiftX,
        y0 = -(Math.ceil(ey / space) * space) - shiftY;
      const sw = (view.zoom * focus) / (focus + depth);

      const xMid = w / 2 + view.sy * depth * sw,
        yMid = h / 2 - view.sp * depth * sw;
      for (let y = y0; y < ey; y += space) {
        const yy = yMid + y * sw;
        if (yy < 0 || yy > h) continue;
        for (let x = x0; x < extent; x += space) {
          const xx = xMid + x * sw;
          if (xx < 0 || xx > w) continue;
          const a =
            0.45 + 0.55 * (1 - Math.min(1, Math.hypot((xx - w * 0.5) / w, (yy - h * 0.5) / h) * 1.26));
          ctx.globalAlpha = a * (i ? 0.3 : 0.32);
          ctx.fillStyle = "#9cc3dc";
          if (i) {
            ctx.fillRect(xx - 2, yy, 4, 0.8);
            ctx.fillRect(xx, yy - 2, 0.8, 4);
          } else ctx.fillRect(xx, yy, 1.12, 1.12);
        }
      }
    }
    ctx.globalAlpha = 1;
  }
  function axes(view) {
    if (w < 430) return;
    const x = w - 35,
      y = 29;
    for (const [dx, dy, col] of [
      [view.cy * 0.85 + view.sy * 0.56, view.sy * view.sp + 0.46 * view.cy, "#7695b7"],
      [view.sy * 0.85 - view.cy * 0.56, -view.cy * view.sp + 0.56 * view.cy, "#66ceee"],
      [0, -view.cp, "#9bb7c7"],
    ]) {
      const X = x + 16 * dx,
        Y = y + 16 * dy;
      stroke(x, y, X, Y, col, 1.1);
      dot(X, Y, 2, col);
    }
    dot(x, y, 2.4, "#d4eeff");
  }
  function drawText(str, x, y, color, size, alpha = 1, forced = false, center = false) {
    if (!str || alpha < 0.045) return false;
    ctx.font = "500 " + size + 'px system-ui, "TbiDeva", sans-serif';
    const width = ctx.measureText(str).width + 6,
      height = size + 4;
    if (!forced) {
      if (x - width / 2 < 4 || x + width / 2 > w - 4 || y - height / 2 < 29 || y + height / 2 > h - 3)
        return false;
      for (const p of stamps) {
        const dx = Math.abs(p.x - x),
          dy = Math.abs(p.y - y);
        if (p.face) {
          if (Math.hypot(Math.max(0, dx - width / 2), Math.max(0, dy - height / 2)) < p.face + 1)
            return false;
        } else if (dx < (width + p.w) / 2 && dy < (height + p.h) / 2) return false;
      }
    }
    stamps.push({ x, y, w: width + 3, h: height + 2 });
    ctx.globalAlpha = alpha;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#071427ea";
    ctx.lineWidth = center ? 5 : 3.5;
    ctx.strokeText(str, x, y);
    ctx.fillStyle = color;
    ctx.fillText(str, x, y);
    ctx.globalAlpha = 1;
    return true;
  }
  function join(edge, pts, progress, labels, opacity = 1) {
    const a = pts.get(edge.a),
      b = pts.get(edge.b);
    if (!a || !b) return;
    const k = edge.k,
      kind = getType(k),
      hot = over === a.id || over === b.id;
    const strong = edge.front,
      color = colours[kind];
    const dx = b.sx - a.sx,
      dy = b.sy - a.sy,
      len = Math.hypot(dx, dy);
    if (len < a.sr + b.sr + 4) return;
    const u = dx / len,
      v = dy / len,
      off = edge.offset;
    const x = a.sx + u * (a.sr + 2) - off * v,
      y = a.sy + v * (a.sr + 2) + off * u;
    const X = b.sx - u * (b.sr + 2) - off * v,
      Y = b.sy - v * (b.sr + 2) + off * u;
    const d = Math.hypot(X - x, Y - y);
    const alpha = limit(opacity * Math.min(a.alpha, b.alpha), 0, 1);
    if (alpha < 0.015) return;
    ctx.globalAlpha =
      alpha *
      (strong ? (hot ? 1 : 0.84) : hot ? 0.91 : limit(0.5 - 0.105 * Math.max(a.l, b.l), 0.085, 0.3));
    if (!strong) {
      if (a.l === 1 && b.l === 1) {
        if (kind === 1) ctx.setLineDash([5, 5]);
        if (kind === 2) ctx.setLineDash([1, 5]);
      }
      stroke(x, y, X, Y, color, hot ? 1.55 : 0.88);
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
      return;
    }
    ctx.lineCap = "round";
    stroke(x, y, X, Y, color + "18", hot ? 8 : 5.2);
    stroke(x, y, X, Y, color + "53", 0.85);
    if (kind === 1) ctx.setLineDash([5, 5]);
    if (kind === 2) ctx.setLineDash([1, 5]);
    stroke(x, y, X, Y, color, hot ? 2.3 : 1.55);
    ctx.setLineDash([]);
    const directed = !styles.catalog.undirected.has(kind);
    if (directed && d > 24) {
      const m = (x + X) / 2,
        n = (y + Y) / 2;
      ctx.beginPath();
      ctx.moveTo(m + u * 5, n + v * 5);
      ctx.lineTo(m - 4 * u + 3.5 * v, n - 4 * v - 3.5 * u);
      ctx.lineTo(m - 2 * u, n - 2 * v);
      ctx.lineTo(m - 4 * u - 3.5 * v, n - 4 * v + 3.5 * u);
      ctx.closePath();
      ctx.lineWidth = 1.8;
      ctx.strokeStyle = "#091425";
      ctx.stroke();
      ctx.fillStyle = color;
      ctx.fill();
    }
    if (directed && !paused && d > 28) {
      const f = (progress * 0.000245 + ((edge.a * 3 + edge.b * 7) % 17) / 17) % 1;
      const S = x + u * d * f,
        T = y + v * d * f;
      ctx.globalAlpha = alpha * Math.sin(pi * f);
      const L = Math.min(33, f * d);
      const g = ctx.createLinearGradient(S - u * L, T - v * L, S, T);
      g.addColorStop(0, color + "00");
      g.addColorStop(1, color);
      stroke(S - u * L, T - v * L, S, T, g, 2.3);
      dot(S, T, 5, color + "3f");
      dot(S, T, 1.8, "#eaffff");
    }
    ctx.globalAlpha = 1;
    if (d < 35 || alpha < 0.5) return;
    const marks = off === 0 && directed ? roles(kind) : [roles(kind)[0], ""];
    marks.forEach((text, i) => {
      if (!text) return;
      const z = Math.min(d * 0.29, 21);
      const s = off === 0 ? 1 : Math.sign(off);
      labels.push([
        text,
        (i ? X - u * z : x + u * z) - s * v * 11,
        (i ? Y - v * z : y + v * z) + s * u * 11,
        color,
        w < 470 ? 10.5 : 12,
        alpha,
        hot || (kind === 0 && edge.front),
      ]);
    });
  }
  function position(p) {
    const b = nodeButtons.get(p.id);
    if (!b) return;
    const isGhost = p.l > 1;
    const rad = isGhost ? Math.max(13, p.sr + 5) : p.sr;
    const ref = isGhost
      ? 14
      : Math.max(10, scene.spots.get(p.id).r / (1 + (scene.spots.get(p.id).z - scene.base.z) / focus));
    const size = ref * 2;
    const style = b.style;
    const hide =
      isGhost &&
      (p.sx < 5 ||
        p.sy < 0 ||
        p.sx > w - 5 ||
        p.sy > h - 5 ||
        stamps.some((s) => s.face && Math.hypot(s.x - p.sx, s.y - p.sy) < s.face + 8));
    if (!isGhost) stamps.push({ x: p.sx, y: p.sy, w: rad * 1.75, h: rad * 1.75, face: rad });
    if (b._diameter !== size) {
      style.width = style.height = size + "px";
      b._diameter = size;
    }
    style.transform =
      "translate3d(" +
      (p.sx - ref).toFixed(2) +
      "px," +
      (p.sy - ref).toFixed(2) +
      "px,0) scale(" +
      (rad / ref).toFixed(4) +
      ")";
    style.opacity = hide ? 0 : p.alpha;
    style.pointerEvents = hide ? "none" : "";
    const tab = hide || isGhost ? -1 : 0;
    if (b.tabIndex !== tab) b.tabIndex = tab;
    if (p.id === over && !tooltip.hidden) {
      tooltip.style.left = limit(p.sx, Math.min(w * 0.32, 128), w - Math.min(w * 0.32, 128)) + "px";
      tooltip.style.top = Math.max(8, p.sy - rad - 44) + "px";
    }
  }
  function paint(clock) {
    if (!scene || !w || !h) return;
    if (absolute) {
      ctx.clearRect(0,0,w,h);
      const {hits} = drawOverview(ctx,world,triples,{
        width:w,top:38,bottom:h,yaw,pitch,zoom,selected:cur,hover:over,colors:colours,
        enabled:kinds.map((_,i) => active<0 || active===i),...picker.legend(),label:title,dark:true
      });
      const visibleIds = new Set(hits.map(p => p.n));
      for (const [id,b] of nodeButtons) if (!visibleIds.has(id)) b.style.display = "none";
      for (const {n,x,y} of hits) {
        const b = nodeButtons.get(n);
        b.tabIndex = n === cur ? 0 : -1;
        b.style.cssText = "width:16px;height:16px;transform:translate("+(x-8)+"px,"+(y-8)+"px)";
      }
      return;
    }
    let amt = flight ? limit((clock - flight.ts) / flight.duration, 0, 1) : 1;
    if (amt >= 1 && flight) {
      flight = null;
      yaw = pitch = 0;
      zoom = 1;
    }
    let ease = amt * amt * amt * (10 + amt * (-15 + 6 * amt));
    let loft = Math.sin(ease * pi);
    const to = scene.base;
    let live = flight;
    if (live) {
      const eye = live.camera;
      camera = {
        x: mix(eye.x, to.x, ease),
        y: mix(eye.y, to.y, ease) - focus * 0.058 * loft,
        z: mix(eye.z, to.z, ease) - focus * 0.2 * loft,
      };
      yaw = live.yaw * (1 - ease) + 0.103 * loft;
      pitch = live.pitch * (1 - ease) + 0.046 * loft;
      zoom = mix(live.zoom, 1, ease);
    } else {
      camera = { ...to };
      if (stage.dataset.travel !== "settled") stage.dataset.travel = "settled";
    }
    // Gently displace only deeper layers in the idle view. Text and targets
    // on the active ring stay fixed, including during keyboard navigation.
    const view = { cy: Math.cos(yaw), sy: Math.sin(yaw), cp: Math.cos(pitch), sp: Math.sin(pitch), zoom };
    const drift = paused || live ? 0 : Math.min(w, h) * 0.009;
    const driftX = drift * Math.sin(elapsed / 3200),
      driftY = drift * Math.cos(elapsed / 4100) * 0.54;
    const pts = new Map();
    painted = new Map();
    for (const [i, p] of scene.spots) {
      let q = p;
      if (live) {
        const b = live.points.get(i).from;
        q = {
          ...p,
          x: mix(b.x, p.x, ease),
          y: mix(b.y, p.y, ease),
          z: mix(b.z, p.z, ease),
          r: mix(b.r, p.r, ease),
          alpha: mix(b.alpha, 1, ease),
        };
      }
      painted.set(i, q);
      const projected = project(q, view);
      if (p.l > 1) {
        projected.sx += driftX * (p.l - 1);
        projected.sy += driftY * (p.l - 1);
      }
      pts.set(i, projected);
    }
    stamps = [];
    for (const l of [true, false]) for (const p of pts.values()) if (p.l <= 1 === l) position(p);
    if (!ctx) return;
    ctx.clearRect(0, 0, w, h);
    field(view);
    const captions = [];
    if (live) {
      const oldPts = new Map(pts);
      for (const p of live.departing)
        oldPts.set(
          p.id,
          project({ ...p, z: p.z + loft * focus * 0.4, alpha: (1 - ease) * p.alpha }, view),
        );
      for (const e of live.previous.lines) join(e, oldPts, elapsed, [], 1 - ease);
      for (const p of live.departing) {
        const q = oldPts.get(p.id);
        if (q.alpha < 0.02 || q.sr > w) continue;
        ctx.globalAlpha = q.alpha;
        if (p.l <= 1) {
          const sz = q.sr * 1.65;
          ctx.drawImage(glass(q.c, false), q.sx - sz, q.sy - sz, sz * 2, sz * 2);
          drawText(
            short(title(p.id), 12),
            q.sx,
            q.sy,
            "#c3d7ed",
            Math.max(11, q.sr * 0.32),
            q.alpha,
            true,
          );
        } else dot(q.sx, q.sy, q.sr, q.c);
      }
      ctx.globalAlpha = 1;
    }
    for (const f of [false, true])
      for (const link of scene.lines)
        if (link.front === f) join(link, pts, elapsed, captions, live ? Math.min(1, ease * 1.8) : 1);
    const front = [],
      far = [];
    for (const p of pts.values()) {
      if (p.alpha < 0.01 || p.sx < -p.sr || p.sx > w + p.sr || p.sy < -p.sr || p.sy > h + p.sr) continue;
      if (p.l <= 1) {
        front.push(p);
        continue;
      }
      // A former foreground sphere recedes and loses its label gradually.
      const old = live?.points.get(p.id)?.from;
      if (old && old.l < 2 && ease < 0.88) {
        const sz = p.sr * 1.65;
        ctx.globalAlpha = p.alpha * (1 - ease / 0.88);
        ctx.drawImage(glass(old.c, old.l === 0), p.sx - sz, p.sy - sz, 2 * sz, 2 * sz);
        if (p.sr > 16)
          drawText(
            short(title(p.id), 12),
            p.sx,
            p.sy,
            "#e6f3fe",
            Math.max(10, p.sr * 0.33),
            ctx.globalAlpha,
            true,
          );
        if (ease < 0.64) continue;
      }
      far.push(p);
      let a = p.alpha * (over === p.id ? 1 : p.l === 2 ? 0.73 : p.l === 3 ? 0.45 : 0.28);
      ctx.globalAlpha = scene.related.has(p.id) ? 1 : a;
      const radius = Math.max(scene.related.has(p.id) ? 6 : 1, p.sr) * (over === p.id ? 1.45 : 1);
      dot(p.sx, p.sy, radius * 2.5, p.c + "13");
      dot(p.sx, p.sy, radius * 1.55, p.c + "30");
      dot(p.sx, p.sy, radius, p.c + "55");
      ctx.strokeStyle = p.c;
      ctx.lineWidth = 0.8;
      ctx.stroke();
      dot(p.sx, p.sy, Math.max(1, radius * 0.48), p.c);
    }
    ctx.globalAlpha = 1;
    for (const p of front.sort((a, b) => b.sd - a.sd)) {
      const r = p.sr * (over === p.id ? 1.045 : 1),
        sz = r * 1.65;
      if (sz < 0.5 || sz > w * 3) continue;
      ctx.globalAlpha = p.alpha;
      ctx.drawImage(glass(p.c, p.l === 0), p.sx - sz, p.sy - sz, 2 * sz, 2 * sz);
    }
    ctx.globalAlpha = 1;
    for (const v of captions) drawText(...v, true);
    for (const p of far) stamps.push({ x: p.sx, y: p.sy, w: p.sr * 1.6, h: p.sr * 1.6 });
    for (const p of far) {
      if (scene.related.has(p.id)) {
        drawText(short(title(p.id), 21), p.sx, p.sy - p.sr - 12, colours[3], 14, 1, true);
        continue;
      }
      if (!p.showLabel || p.l > 3 || p.sr < 2 || p.id === over) continue;
      const s = short(title(p.id), w < 510 ? 13 : 21);
      const alpha = (p.l === 2 ? 0.61 : 0.32) * p.alpha;
      const size = p.l === 2 ? (w < 510 ? 11 : 13) : 11;
      for (let sign of [1, -1])
        if (drawText(s, p.sx, p.sy + sign * (p.sr + 11), "#a7c6e3", size, alpha)) break;
    }
    axes(view);
  }
  function requestPaint() {
    if (!frameId && visible && !document.hidden) frameId = requestAnimationFrame(tick);
  }
  function tick(clock) {
    frameId = 0;
    if (!visible || document.hidden || !scene) return;
    const dt = Math.max(0, Math.min(80, clock - updatedAt));
    const animating = flight || Math.abs(desired - zoom) > 0.0005;
    if (animating || !updatedAt || dt >= 40 || dirty || paused) {
      if (!flight) zoom = paused ? desired : mix(zoom, desired, 1 - Math.exp(-dt / 78));
      if (!paused) elapsed += dt;
      updatedAt = clock;
      paint(clock);
      dirty = false;
    }
    if (!paused && (animating || scene.lines.some((e) => e.front))) requestPaint();
  }

  let dirty = true;
  function redraw() {
    dirty = true;
    requestPaint();
  }
  function turn(x, y) {
    if (flight) {
      flight = null;
      yaw = pitch = 0;
      zoom = desired;
    }
    yaw = absolute ? yaw + x : clamps(yaw + x, 1.27);
    pitch = clamps(pitch + y, 1.04);
    redraw();
  }
  const fingers = new Map();
  let pointer = null,
    gap = 0,
    dragged = false;
  function distance() {
    const [a, b] = fingers.values();
    return Math.hypot(a.x - b.x, a.y - b.y);
  }
  stage.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    dragged = false;
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (fingers.size === 1) pointer = { x: e.clientX, y: e.clientY, id: e.pointerId };
    else if (fingers.size === 2) {
      gap = distance();
      dragged = true;
    }
  });
  stage.addEventListener("pointermove", (e) => {
    if (!pointer || !fingers.has(e.pointerId)) return;
    fingers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    const dx = e.clientX - pointer.x,
      dy = e.clientY - pointer.y;
    if (!dragged && Math.hypot(dx, dy) < 5) return;
    dragged = true;
    if (!stage.hasPointerCapture(e.pointerId)) stage.setPointerCapture(e.pointerId);
    stage.classList.add("km-drag");
    hover(-1);
    if (fingers.size === 2) {
      const current = distance();
      if (gap > 1 && current > 1) magnify(current / gap);
      gap = current;
    } else if (fingers.size === 1) turn(dx * 0.005, -dy * 0.005);
    pointer = { x: e.clientX, y: e.clientY, id: e.pointerId };
  });
  function release(e) {
    if (e?.pointerId != null) fingers.delete(e.pointerId);
    else fingers.clear();
    if (fingers.size === 1) pointer = [...fingers.values()][0];
    if (!fingers.size) {
      pointer = null;
      stage.classList.remove("km-drag");
    }
  }
  for (const s of ["pointerup", "pointercancel", "lostpointercapture"])
    stage.addEventListener(s, release);
  window.addEventListener("blur", () => release());
  window.addEventListener("pointerup", release);
  stage.addEventListener(
    "click",
    (e) => {
      if (dragged && e.detail) {
        e.preventDefault();
        e.stopPropagation();
        dragged = false;
      }
    },
    true,
  );
  stage.addEventListener(
    "wheel",
    (e) => {
      if (!mount.classList.contains("km-wide") && !e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      magnify(Math.exp(-clamps(e.deltaY, 100) * 0.0028));
    },
    { passive: false },
  );
  stage.onkeydown = (e) => {
    let action = {
      ArrowLeft: () => turn(-0.12, 0),
      ArrowRight: () => turn(0.12, 0),
      ArrowUp: () => turn(0, 0.12),
      ArrowDown: () => turn(0, -0.12),
      "+": () => magnify(1.2),
      "=": () => magnify(1.2),
      "-": () => magnify(1 / 1.2),
      0: resetView,
      Home: resetView,
    }[e.key];
    if (typeof action === "function" && !e.altKey && !e.metaKey && !e.ctrlKey) {
      e.preventDefault();
      action();
    }
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) release();
    else redraw();
  });
  if ("IntersectionObserver" in window)
    new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (visible) redraw();
    }).observe(stage);
  if ("ResizeObserver" in window) new ResizeObserver(resize).observe(stage);
  window.addEventListener("resize", resize);
  if (!ctx) stage.classList.add("km-no-canvas");
  pause(paused);

  // A browser preview only. Keep the previous result until a full document passes validation.
  function apply(reset) {
    const Y = window.TbiYaml,
      source = area.value;
    const next = [],
      links = [],
      limit = t[19] + " · 64 KiB / 300 " + t[20] + " / 32";
    const fail = (i, extra = "") => {
      throw { reason: t[i] + extra };
    };
    const bound = () => {
      throw { reason: limit };
    };
    for (let i = 0; i < 2; i++) {
      nav.children[i].classList.toggle("km-current", mode === i);
      nav.children[i].setAttribute("aria-pressed", String(i === mode));
    }
    try {
      if (new Blob([source]).size > 65536) bound();
      const doc = Y.parseDocument(source, {
        version: "1.2",
        uniqueKeys: true,
        strict: true,
        logLevel: "error",
        schema: "core",
      });
      const err = doc.errors[0];
      if (err) {
        const ln = err.linePos?.[0]?.line;
        fail(
          err.code === "DUPLICATE_KEY" ? 16 : err.code === "MULTIPLE_DOCS" ? 35 : 17,
          ln ? " · " + t[13] + " " + ln : "",
        );
      }
      if (!doc.contents || doc.warnings.length) fail(17);
      function inspect(a, d) {
        if (d > 32) bound();
        if (!a) return;
        if (a.anchor || a.tag || Y.isAlias(a)) fail(18);
        if (Y.isMap(a))
          for (const pair of a.items) {
            if (!Y.isScalar(pair.key) || typeof pair.key.value !== "string" || !pair.key.value.trim())
              fail(17);
            inspect(pair.key, d + 1);
            inspect(pair.value, d + 1);
          }
        else if (Y.isSeq(a)) a.items.forEach((v) => inspect(v, d + 1));
        else if (
          typeof a.value === "number" &&
          (!Number.isFinite(a.value) || (Number.isInteger(a.value) && !Number.isSafeInteger(a.value)))
        )
          fail(17);
      }
      inspect(doc.contents, 0);
      const data = doc.toJS({ mapAsMap: true, maxAliasCount: 0 });
      let initial = 0, settings = defaultAxes, catalog = builtinCatalog;
      if (data instanceof Map && (data.get("schema") === "structdoc.graph/v2" || mode === 1)) {
        const nodes = data.get("nodes"),
          strings = (v) => Array.isArray(v) && v.every((x) => typeof x === "string");
        if (data.get("schema") !== "structdoc.graph/v2" || !(nodes instanceof Map) || !nodes.size)
          fail(36);
        if (nodes.size > 300) bound();
        const ids = new Map();
        for (const [name, node] of nodes) {
          if (
            !/^[\p{L}\p{N}_][\p{L}\p{N}_ .・()（）/+々-]{0,47}$/u.test(name) ||
            name.trim() !== name ||
            ["__proto__", "prototype", "constructor"].includes(name) ||
            !(node instanceof Map) ||
            typeof node.get("summary") !== "string" ||
            (node.has("sources") && !strings(node.get("sources")))
          )
            fail(36);
          ids.set(name, next.length);
          next.push({ title: name, summary: node.get("summary") });
        }
        const pins = data.has("pins") ? data.get("pins") : [];
        if (!strings(pins) || pins.some((n) => !ids.has(n))) fail(15);
        if (data.has("relations")) {
          try { catalog = relationCatalog(data.get("relations")); }
          catch { fail(36, " · relations"); }
        }
        if (data.has("axes")) {
          if (!(data.get("axes") instanceof Map)) fail(36, " · axes");
          settings = Object.fromEntries(data.get("axes"));
          try { resolveAxes(settings, ids, catalog); }
          catch { fail(36, " · axes"); }
        }
        initial = ids.get(pins[0]) ?? 0;
        const pairs = new Set();
        for (const [name, node] of nodes)
          for (const [k, values] of node) {
            if (["summary", "sources"].includes(k)) continue;
            const kind = catalog.keys.indexOf(k);
            if (kind < 0 || !strings(values) || values.length !== new Set(values).size)
              fail(36);
            for (const v of values) {
              const target = v.slice(2, -2);
              if (v !== "[[" + target + "]]" || !ids.has(target)) fail(15, " · " + short(v));
              const a = ids.get(name),
                b = ids.get(target);
              if (a === b) fail(36);
              if (catalog.undirected.has(kind)) {
                const pair = [kind, Math.min(a,b), Math.max(a,b)].join(":");
                if (pairs.has(pair)) fail(36, " · " + k);
                pairs.add(pair);
              }
              links.push(k === "cause" || k === "parent_part_of" ? [b, a, k] : [a, b, k]);
            }
          }
      } else {
        if (mode === 1) fail(36);
        function add(v, path, parent) {
          const i = next.length;
          if (i >= 300) bound();
          const name = path.length ? path.at(-1) : t[38],
            branch = v instanceof Map || Array.isArray(v);
          next.push({
            title: typeof name === "number" ? "[" + name + "]" : name,
            path,
            ...(branch ? { size: v.size ?? v.length } : { value: v }),
          });
          if (parent != null) links.push([parent, i, "parent_part_of"]);
          if (branch) for (const [k, child] of v.entries()) add(child, [...path, k], i);
        }
        if (data instanceof Map && data.size === 1) {
          const [[key, val]] = data;
          add(val, [key]);
        } else add(data, []);
        initial = Math.max(
          0,
          next.findIndex((x) => JSON.stringify(x.path) === '["system","database"]'),
        );
      }
      const key = (x) => (x?.path ? JSON.stringify(x.path) : x?.title);
      const before = key(rows[cur]),
        same = next.findIndex((x) => key(x) === before);
      draftVersion++;
      rows = next;
      edges = links;
      loadAxes(new Map(rows.map((row,i) => [key(row),i])), catalog, settings, !reset, !rows[0].path);
      home = initial;
      history = [];
      status.classList.remove("km-bad");
      status.textContent = t[11] + " · " + rows.length + " " + t[20];
      area.setAttribute("aria-invalid", "false");
      go(!reset && same !== -1 ? same : initial, false);
    } catch (e) {
      status.classList.add("km-bad");
      status.textContent = t[12] + " · " + (e.reason || t[17]) + (rows.length ? " · " + t[14] : "");
      area.setAttribute("aria-invalid", "true");
    }
  }
  if (terms) {
    loadAxes(new Map(rows.map((row,i) => [row[0],i])), relationCatalog(window.TbiTerms.relations),
      window.TbiTerms.axes ?? defaultAxes, false, true);
    draw();
  } else apply(true);
  document.fonts?.ready.then(() => {
    if (scene) {
      fitLabels();
      requestPaint();
    }
  });
})();
