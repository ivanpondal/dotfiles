"""Rebuild a review view's slice commits on the root's new base/head (same grouping).
usage: rebuild.py <worktree> <newbase> <newhead> <oldbase> <branch>=<extra,files> ..."""
import subprocess as sp, sys
wt, newbase, newhead, oldbase = sys.argv[1:5]
specs = [a.split("=", 1) for a in sys.argv[5:]]
def run(*a, cwd=None): return sp.run(a, capture_output=True, text=True, check=True, cwd=cwd).stdout
def names(a, b): return set(run("git", "diff", "--name-only", a, b).split())
root = names(newbase, newhead)
status = dict(l.split("\t")[::-1] for l in run("git", "diff", "--name-status", "--no-renames", newbase, newhead).splitlines())
prev_old, prev_new, owned = oldbase, newbase, set()
run("git", "worktree", "add", "--detach", wt, newbase)
for branch, extra in specs:
    files = {f for f in names(prev_old, "origin/" + branch) if f in root} | {f for f in extra.split(",") if f}
    owned |= files
    msg = run("git", "log", "--format=%B", "-1", "origin/" + branch)
    run("git", "switch", "-C", branch, prev_new, cwd=wt)
    for f in sorted(files):
        if status[f] == "D": run("git", "rm", "-q", "--", f, cwd=wt)
        else: run("git", "checkout", newhead, "--", f, cwd=wt)
    run("git", "commit", "-q", "-m", msg, cwd=wt)
    print(branch, run("git", "rev-parse", "--short", "HEAD", cwd=wt).strip(), len(files), "files")
    prev_old, prev_new = "origin/" + branch, branch
left = root - owned
print("unassigned:", sorted(left) or "none")
print("top vs root head:", run("git", "diff", "--stat", newhead, prev_new).strip() or "empty")
