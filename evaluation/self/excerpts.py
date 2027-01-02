"""Extractive, line-addressed Markdown evidence for a single question."""
import re
import unicodedata

from structdoc.core import DocumentError, _RENDER, line_offsets


def terms(text, variant):
    """Match identifiers and katakana as words, and overlapping kanji pairs."""
    text = unicodedata.normalize("NFKC", text).casefold()
    if variant in ("r1", "r2"):
        keys = set(re.findall(r"[a-z0-9_]+(?:-[a-z0-9_]+)*", text))
        for part in re.findall(r"[ぁ-んァ-ヶ一-龥々ー]+", text):
            keys.update(part[i:i+2] for i in range(len(part) - 1)
                        if not re.fullmatch("[ぁ-ん]{2}", part[i:i+2]))
        return keys
    keys = set(re.findall(r"[a-z0-9_]+(?:-[a-z0-9_]+)*|[ァ-ヶー]+", text))
    for word in re.findall(r"[一-龥々]+", text):
        if len(word) == 1:
            keys.add(word)
        else:
            keys.update(word[i:i+2] for i in range(len(word) - 1))
    return keys


def passages(body, lines, variant):
    """Keep column names for each table row and pair prose with its example."""
    blocks = [t for t in _RENDER.parse(body) if not t.level and t.map and t.nesting >= 0]
    pos = 0
    while pos < len(blocks):
        block = blocks[pos]
        first, end = block.map
        pos += 1
        if variant == "r1":
            yield first, end, None
            continue
        if block.type == "table_open" and end - first > 2:
            for row in range(first + 2, end):
                yield row, row + 1, lines[first]
            continue
        if block.type == "paragraph_open" and pos < len(blocks) and blocks[pos].type == "fence":
            end = blocks[pos].map[1]
            pos += 1
        yield first, end, None


def symbols(raw):
    """Index literal option names and identifiers without generating code."""
    found = re.findall(r"`([.]?[a-zA-Z_][a-zA-Z0-9_.-]*)(?=[`/:= ])", raw)
    flags = re.findall(r"(?<![\w-])--[a-zA-Z][a-zA-Z0-9_-]*", raw)
    return list(dict.fromkeys(f for f in flags + found if f and len(f) <= 80))[:12]


def focus(doc, selector, query, variant, occurrence=None, max_chars=2400):
    """Replay one research candidate without changing the public read operation."""
    if variant not in ("r1", "r2", "r3"):
        raise ValueError("Invalid variant")
    if doc.format != "markdown" or not selector:
        raise DocumentError("Focus requires a Markdown heading")
    if not isinstance(query, str) or not query.strip() or len(query) > 1000:
        raise DocumentError("Expected a question of 1..1000 characters")
    if type(max_chars) is not int or not 1 <= max_chars <= 200000:
        raise DocumentError("Invalid focus budget")
    matches = doc.select(selector, occurrence)
    if len(matches) != 1:
        raise DocumentError("Ambiguous heading: specify occurrence")
    node = matches[0]
    body = doc.content(node)
    start = len(line_offsets(doc.source[:node.body_start]))
    lines = re.split(r"\r\n|\r|\n", body)
    keys = terms(query, variant)
    ranked = []
    for first, end, columns in passages(body, lines, variant):
        raw = "\n".join(lines[first:end])
        hits = keys & terms(raw, variant)
        if hits:
            if columns and variant == "r3":
                hits.update(keys & terms(columns, variant))
            ranked.append((len(hits), first, end, raw, columns))
    ranked.sort(key=lambda r: -r[0])  # Break ties in source order.
    spans = []
    truncated = False
    limit = 1 if variant == "r2" else 2
    for score, first, end, raw, columns in ranked[:limit]:
        if variant == "r3" and score * 5 < ranked[0][0] * 4:
            break
        size = len(raw) + len(columns or "")
        if size > max_chars:
            truncated = True
            break
        max_chars -= size
        span = {"line": start + first, "end": start + end - 1}
        if columns:
            span["columns"] = columns
        span["text"] = raw
        if variant == "r3" and (names := symbols(raw)):
            span["symbols"] = names
        spans.append(span)
    # Preserve the exact field order used for inference in each round.
    output = {"version": doc.version, "selector": selector, "occurrence": node.occurrence}
    if variant == "r3":
        return {**output, "partial": True, "truncated": truncated, "excerpts": spans}
    return {**output, "excerpts": spans, "partial": True, "truncated": truncated}
