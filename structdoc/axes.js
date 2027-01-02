// Shared by the standalone map, translated sample and YAML editor.
// Configuration uses original YAML keys, never translated display names.
function createAxisPicker({button, container, title, onApply, language = 0}) {
  const [heading, pair, reverse, low, high, reset, cancel, apply, invalid, hint, few, many, initial] = [
    "座標軸|2項目を選ぶ|反転|負の側|正の側|初期値に戻す|キャンセル|適用|異なる2項目を選び、同じ軸の重複を避けてください。|2項目を選ぶと、各項目への近さで配置します。索引など向きのない関係では、つながる項目数を使います。|索引少|索引多|YAMLの初期設定",
    "Axes|Choose two nodes|Reverse|Negative|Positive|Reset|Cancel|Apply|Choose distinct nodes and avoid duplicate axes.|Place nodes by proximity to two endpoints. Undirected relations such as Index use the link count.|Fewer links|More links|YAML settings",
    "좌표축|두 항목 선택|반전|음의 방향|양의 방향|초기화|취소|적용|서로 다른 두 항목을 선택하고 축을 중복하지 마세요.|두 항목과의 거리를 기준으로 배치합니다. 색인과 같은 무방향 관계는 연결 개수를 사용합니다.|색인 적음|색인 많음|YAML 설정",
    "座標軸|選擇兩個項目|反轉|負向|正向|還原預設|取消|套用|請選擇不同的項目，避免重複的軸。|依與兩個項目的距離排列。索引等無向關係使用連結數量。|索引少|索引多|YAML 設定",
    "Ejes|Elegir dos elementos|Invertir|Negativo|Positivo|Restablecer|Cancelar|Aplicar|Elige dos elementos distintos y evita repetir ejes.|Posición según la cercanía a dos elementos. Las relaciones sin dirección, como el índice, usan la cantidad de enlaces.|Menos enlaces|Más enlaces|Ajustes YAML",
    "Eixos|Escolher dois itens|Inverter|Negativo|Positivo|Restaurar|Cancelar|Aplicar|Escolha dois itens distintos e evite eixos repetidos.|Posição pela proximidade a dois itens. As relações sem direção, como o índice, usam o número de links.|Menos links|Mais links|Configuração YAML",
  ][language].split("|");
  const letters = ["x", "y", "z"];
  function add(parent, tag, text, cls) {
    const element = document.createElement(tag);
    if (text !== null) element.textContent = text;
    if (cls) element.className = "nm-" + cls;
    if (tag === "button") element.type = "button";
    parent.append(element);
    return element;
  }
  const dialog = add(container, "dialog", null, "axes");
  dialog.setAttribute("aria-label", heading);
  button.textContent = heading;
  button.setAttribute("aria-haspopup", "dialog");
  add(dialog, "h2", heading);
  add(dialog, "p", hint);
  const fields = add(dialog, "div", null, "fields");
  const error = add(dialog, "div", null, "warning");
  error.setAttribute("role", "alert");
  const details = add(dialog, "details", null);
  add(details, "summary", initial);
  const yaml = add(details, "pre", null);
  const footer = add(dialog, "div", null, "actions");
  const restore = add(footer, "button", reset);
  add(footer, "button", cancel).onclick = () => dialog.close();
  const confirm = add(footer, "button", apply, "apply");
  let ids, triples, defaults, current, draft, counts, projection, styles;

  function rolePair(kind) {
    if (kind === 3) return [few, many];
    if (styles.catalog.undirected.has(kind)) {
      const ends = ["少|多", "Low|High", "적음|많음", "少|多", "Menos|Más", "Menos|Mais"][language];
      return ends.split("|").map(end => styles.names[kind] + " " + end);
    }
    return [...styles.roles[kind]];
  }
  function legend() {
    const roles = [], axisColors = [];
    for (const column of projection.columns) {
      const ends = column.pair ? column.pair.map(title) : rolePair(column.kind);
      roles.push(column.sign === -1 ? ends.reverse() : ends);
      axisColors.push(styles.colors[column.kind] || styles.colors[roles.length - 1]);
    }
    return {roles, axisColors, undirected: styles.catalog.undirected,
      spread: projection.columns.some(c => c.pair || c.kind >= 3)};
  }
  function showSelection() {
    button.dataset.custom = String(projection.custom);
    button.title = legend().roles.map((ends,i) => "XYZ"[i] + "  " + ends.join(" → ")).join("\n");
  }
  // Keep a manual choice while editing the same YAML, provided its poles still exist.
  function load(keys, edges, style, settings = defaultAxes, preserve = false, exportable = true) {
    let next = settings;
    if (preserve && JSON.stringify(defaults) === JSON.stringify(settings)) {
      try {
        resolveAxes(current, keys, style.catalog);
        next = current;
      } catch {
        // A selected node or relation was removed.
      }
    }
    projection = axisProjection(next, keys, edges, style.catalog);
    styles = style;
    ids = keys;
    triples = edges;
    defaults = settings;
    current = next;
    counts = styles.catalog.keys.map(() => 0);
    for (const [,,kind] of triples) counts[kind]++;
    details.hidden = !exportable;
    button.disabled = !ids.size;
    if (dialog.open) dialog.close();
    showSelection();
  }
  function preview() {
    try {
      resolveAxes(draft, ids, styles.catalog);
      error.textContent = "";
      confirm.disabled = false;
    } catch {
      error.textContent = invalid;
      confirm.disabled = true;
    }
    yaml.textContent = "axes:\n" + letters.map(axis => {
      const v = draft[axis];
      const quote = Array.isArray(v) || /^(yes|no|true|false|on|off|null)$/i.test(v);
      return "  " + axis + ": " + (quote ? JSON.stringify(v) : v);
    }).join("\n");
  }
  const base = value => Array.isArray(value) ? "pair" : value.replace(/^-/, "");
  function update(axis, value, focus) {
    draft[axis] = value;
    render();
    fields.querySelector('[data-axis="' + axis + '"] .' + focus).focus();
  }
  function render() {
    fields.replaceChildren();
    for (const [i, axis] of letters.entries()) {
      const name = axis.toUpperCase(), value = draft[axis], key = base(value);
      const kind = styles.catalog.keys.indexOf(key);
      const row = add(fields, "div", null, "axis");
      row.dataset.axis = axis;
      const mark = add(row, "b", name);
      mark.style.color = styles.colors[kind < 0 ? i : kind];
      const source = add(row, "select", null, "source");
      source.setAttribute("aria-label", name + " · " + heading);
      // A large legend can declare dozens of unused keys. Keep the relations
      // that affect this map and the two-node option within easy reach.
      const unused = [];
      for (const [k, relation] of styles.catalog.keys.entries()) {
        const symbol = k < 4 ? "" : styles.marks[k] + " ";
        const option = new Option(symbol + styles.names[k] + "  (" + counts[k] + ")", relation);
        if (styles.catalog.extra.length && !counts[k]) unused.push(option);
        else source.add(option);
      }
      if (ids.size > 1) source.add(new Option(pair, "pair"));
      source.append(...unused);
      source.value = key;
      source.onchange = () => {
        // Swapping an occupied relation keeps all three axes distinct in one step.
        const other = letters.find(a => base(draft[a]) === source.value);
        if (source.value !== "pair" && other) draft[other] = value;
        let next = source.value;
        if (next === "pair") {
          const keys = [...ids.keys()];
          next = [keys[0], keys[1]];
          for (let j = 1; j < keys.length; j++) {
            next = [keys[0], keys[j]];
            if (!letters.some(a => Array.isArray(draft[a]) && next.every(n => draft[a].includes(n)))) break;
          }
        }
        update(axis, next, "nm-source");
      };
      const flip = add(row, "button", "⇄", "flip");
      flip.setAttribute("aria-label", name + " · " + reverse);
      flip.title = reverse;
      flip.onclick = () => update(axis, Array.isArray(value) ? [...value].reverse() :
        value === key ? "-" + key : key, "nm-flip");
      const poles = add(row, "div", null, "poles");
      const ends = kind === -1 ? value : rolePair(kind);
      if (kind >= 0 && key !== value) ends.reverse();
      for (const [j, prefix] of ["−", "+"].entries()) {
        add(poles, "span", prefix);
        if (kind >= 0) add(poles, "span", ends[j]);
        else {
          const select = add(poles, "select", null);
          select.setAttribute("aria-label", name + " · " + (j ? high : low));
          for (const [key, id] of ids) select.add(new Option(title(id), key));
          select.value = ends[j];
          select.onchange = () => {
            const pair = [...draft[axis]];
            pair[j] = select.value;
            draft[axis] = pair;
            preview();
          };
        }
      }
    }
    preview();
  }
  restore.onclick = () => {
    draft = {...defaults};
    render();
  };
  confirm.onclick = () => {
    projection = axisProjection(draft, ids, triples, styles.catalog);
    current = draft;
    dialog.close();
    showSelection();
    onApply();
  };
  button.onclick = () => {
    draft = {...current};
    details.open = false;
    render();
    dialog.showModal();
  };
  return {load, legend, showSelection, get projection() { return projection; }};
}
