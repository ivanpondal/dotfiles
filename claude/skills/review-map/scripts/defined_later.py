"""Defined later in the view: symbols a slice uses whose declaration arrives in a later sibling.
Text match on added lines (Swift/Kotlin-ish declarations); not a compiler. Prototype.
rows(slices, base, head) -> {slice index: [(symbol, used_path, used_line, def_index, def_path, def_line)]}"""
import re, subprocess

DECL = re.compile(r"\b(?:func|struct|class|enum|actor|protocol|typealias)\s+(\w+)(?:\s*<[^>]*>)?\s*(\()?\s*(\w+)?"
                  r"|\bcase\s+(\w+)")

def added(base, head, path):
    """[(line number in head, text)] of added lines."""
    d = subprocess.run(["git", "diff", "-U0", base, head, "--", path], capture_output=True, text=True, check=True).stdout
    out, n = [], 0
    for l in d.splitlines():
        m = re.match(r"@@ -\S+ \+(\d+)", l)
        if m: n = int(m[1]); continue
        if l.startswith("+") and not l.startswith("+++"): out.append((n, l[1:])); n += 1
        elif not l.startswith("-"): n += 1
    return out

def pattern(m):
    """How a use of this declaration looks: `name(label:` for labelled funcs, `name(` or the bare name otherwise."""
    if m[4]: return m[4], re.compile(rf"\.{m[4]}\b")
    name, paren, label = m[1], m[2], m[3]
    if paren and label and label != "_": return f"{name}({label}:)", re.compile(rf"\b{name}\(\s*{label}:")
    if paren: return f"{name}(…)", re.compile(rf"\b{name}\(")
    return name, re.compile(rf"\b{name}\b")

def rows(slices, base, head, skip=()):
    """slices: [[paths], …] in stack order; skip: symbols the model judged false hits."""
    lines = [{p: added(base, head, p) for p in files} for files in slices]
    decls = []  # (slice index, path, line, symbol, use pattern, decl text)
    for i, per in enumerate(lines):
        for p, ls in per.items():
            for n, text in ls:
                for m in DECL.finditer(text):
                    sym, use = pattern(m)
                    decls.append((i, p, n, sym, use, text.strip()))
    out = {}
    for i, per in enumerate(lines):
        mine = {d[3] for d in decls if d[0] <= i}  # declared here or earlier: not "later"
        for j, dp, dn, sym, use, dtext in decls:
            if j <= i or sym in mine or sym.startswith("test") or sym in skip: continue
            hit = next(((p, n) for p, ls in per.items() for n, text in ls
                        if use.search(text) and text.strip() != dtext), None)
            if hit and not any(r[0] == sym for r in out.get(i, [])):
                out.setdefault(i, []).append((sym, hit[0], hit[1], j, dp, dn))
    return out
