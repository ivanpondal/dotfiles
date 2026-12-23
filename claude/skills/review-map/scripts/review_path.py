"""Render a review path: a linked call tree in <pre>, Viewed markers per file (prototype)."""
import hashlib, json, re, subprocess

MARK = {"VIEWED": "✅", "UNVIEWED": "⬜", "DISMISSED": "🔄"}

def first_changed_line(base, head, path):
    d = subprocess.run(["git", "diff", "-U0", base, head, "--", path], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"^@@ -\d+(?:,\d+)? \+(\d+)", d, re.M)[1])

def viewed(owner, repo, pr):
    q = f'query {{ repository(owner:"{owner}", name:"{repo}") {{ pullRequest(number:{pr}) {{ files(first:100) {{ nodes {{ path viewerViewedState additions deletions }} }} }} }} }}'
    out = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], capture_output=True, text=True, check=True).stdout
    return {n["path"]: n for n in json.loads(out)["data"]["repository"]["pullRequest"]["files"]["nodes"]}

def stats(n, style="plain", scale=None):
    """± beside a name: additions bold, then a diffstat bar (see squares)."""
    add, dele = n.get("additions", 0), n.get("deletions", 0)
    s = f"<b>+{add}</b>" + (f" −{dele}" if dele else "")
    s = f"<sub>({s})</sub>" if style == "sub" else f"({s})"
    return s + (" " + squares(add, dele, scale) if scale else "")

def squares(add, dele, scale):
    """Like git diff --stat: one 🟩 per `scale` added lines, one 🟥 per `scale` removed, min 1."""
    g = lambda k: max(1, round(k / scale)) if k else 0
    return "🟩" * g(add) + "🟥" * g(dele)

def render(tree, *, url, base, head, state, width=10):
    """tree: (label, path, [children]) or a list of them; returns the <pre> block: tree | +add −del | bar, as columns."""
    rows = []  # (prefix, label, path); label None for connector-only lines
    def walk(children, prefix):
        for i, (label, path, kids) in enumerate(children):
            last = i == len(children) - 1
            rows.append((prefix + "│", None, None))
            rows.append((prefix + ("└── " if last else "├── "), label, path))
            walk(kids, prefix + ("    " if last else "│   "))
    for k, root in enumerate(tree if isinstance(tree, list) else [tree]):  # a list draws a forest
        if k: rows.append(("", None, None))
        rows.append(("", root[0], root[1])); walk(root[2], "")
    biggest = max((n.get("additions", 0) + n.get("deletions", 0) for n in state.values()), default=1)
    scale = biggest / width
    name_w = max(len(p) + 2 + len(l) for p, l, _ in rows if l) + 3  # 2 = marker + space
    def counts(n):
        return f'+{n.get("additions", 0)}', (f'−{n["deletions"]}' if n.get("deletions") else "")
    add_w = max(len(counts(state.get(p, {}))[0]) for _, l, p in rows if l)
    del_w = max(len(counts(state.get(p, {}))[1]) for _, l, p in rows if l)
    out = []
    for prefix, label, path in rows:
        if label is None: out.append(prefix); continue
        n = state.get(path, {})
        h = hashlib.sha256(path.encode()).hexdigest()
        a = f'<a href="{url}#diff-{h}R{first_changed_line(base, head, path)}">{label}</a>'
        ad, de = counts(n)
        pad = " " * (name_w - len(prefix) - 2 - len(label))
        col = f"<b>{ad.rjust(add_w)}</b> {de.rjust(del_w)}"
        bar = squares(n.get("additions", 0), n.get("deletions", 0), scale)
        out.append(f'{prefix}{MARK[n.get("viewerViewedState", "UNVIEWED")]} {a}{pad}{col}  {bar}')
    return "<pre>\n" + "\n".join(out) + "\n</pre>"

def files_in(node):
    """Every path in a subtree, each once (the path tree repeats shared helpers)."""
    return {node[1]}.union(*(files_in(k) for k in node[2]))

def totals(tree, *, url, base, head, state, width=10):
    """Sum tree: only nodes with children, each with its subtree's ± (files counted once) and a
    diffstat bar; the largest root gets `width` squares. Returns the <pre> block."""
    roots = tree if isinstance(tree, list) else [tree]
    def sums(node):
        fs = files_in(node)
        return (sum(state.get(p, {}).get("additions", 0) for p in fs),
                sum(state.get(p, {}).get("deletions", 0) for p in fs))
    rows = []
    def walk(children, prefix):
        branches = [k for k in children if k[2]]
        for i, k in enumerate(branches):
            last = i == len(branches) - 1
            rows.append((prefix + "│", None))  # connector-only line, as in the path tree
            rows.append((prefix + ("└── " if last else "├── "), k))
            walk(k[2], prefix + ("    " if last else "│   "))
    for k, root in enumerate(roots):
        if k: rows.append(("", None))
        rows.append(("", root)); walk(root[2], "")
    scale = max(sum(sums(r)) for r in roots) / width
    name_w = max(len(p) + len(n[0]) for p, n in rows if n) + 3
    cells = {id(n): sums(n) for _, n in rows if n}
    add_w = max(len(f"+{a}") for a, _ in cells.values())
    del_w = max(len(f"−{d}") if d else 0 for _, d in cells.values())
    out = []
    for prefix, n in rows:
        if n is None: out.append(prefix); continue
        a, d = cells[id(n)]
        h = hashlib.sha256(n[1].encode()).hexdigest()
        link = f'<a href="{url}#diff-{h}R{first_changed_line(base, head, n[1])}">{n[0]}</a>'
        pad = " " * (name_w - len(prefix) - len(n[0]))
        de = (f"−{d}" if d else "").rjust(del_w)
        out.append(f"{prefix}{link}{pad}<b>{f'+{a}'.rjust(add_w)}</b> {de}  {squares(a, d, scale)}")
    return "<pre>\n" + "\n".join(out) + "\n</pre>"

def progress(tree, state, width=10):
    """One line: viewed share of the node's changed lines (each file once), as 🟦 viewed / ⬜ not."""
    fs = set().union(*(files_in(r) for r in (tree if isinstance(tree, list) else [tree])))
    size = lambda p: state.get(p, {}).get("additions", 0) + state.get(p, {}).get("deletions", 0)
    seen = [p for p in fs if state.get(p, {}).get("viewerViewedState") == "VIEWED"]
    total, done = sum(size(p) for p in fs), sum(size(p) for p in seen)
    filled = round(done / total * width) if total else 0
    if done and not filled: filled = 1
    if done < total and filled == width: filled = width - 1
    return (f"{'🟦' * filled}{'⬜' * (width - filled)}  <b>{round(100 * done / total) if total else 0}%</b>"
            f" · {done}/{total} lines · {len(seen)}/{len(fs)} files")
