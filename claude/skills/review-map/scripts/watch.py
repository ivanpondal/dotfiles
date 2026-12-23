"""Subscribe: every <interval>s run sync.py, redraw the review paths, republish only what changed.
One stdout line per event (for a Monitor); exits when every draft is at 100%.
usage: watch.py <owner/repo> <scratch dir> <interval s> <render script> <root> <draft> [<draft> …]
The render script is called as `<render script> <scratch dir> <pr>`: it reads <scratch>/body-<pr>.md,
writes the redrawn body back to it, and prints that PR's progress line."""
import os, subprocess, sys, time
REPO, S, INTERVAL, RENDER = sys.argv[1], sys.argv[2], int(sys.argv[3]), os.path.abspath(sys.argv[4])
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT, DRAFTS = int(sys.argv[5]), [int(a) for a in sys.argv[6:]]

def run(*a):
    return subprocess.run(a, capture_output=True, text=True, check=True).stdout

def say(*lines):
    for l in lines: print(l, flush=True)

say(f"watching #{ROOT} ← " + ", ".join(f"#{d}" for d in DRAFTS) + f" every {INTERVAL}s")
while True:
    try:
        out = run("python3", "-I", "-B", f"{HERE}/sync.py", REPO, str(ROOT), *map(str, DRAFTS))
        events = [l.strip() for l in out.splitlines()[1:] if l.strip() and l.strip() != "nothing new"]
        say(*(f"synced: {e}" for e in events))
        done = True
        for n in DRAFTS + [ROOT]:
            body = run("gh", "pr", "view", str(n), "-R", REPO, "--json", "body", "-q", ".body")
            path = f"{S}/body-{n}.md"
            open(path, "w").write(body)
            progress = run("python3", "-I", "-B", RENDER, S, str(n)).strip()
            if n in DRAFTS and " 100% " not in progress.replace("<b>", " ").replace("</b>", " "):
                done = False
            new = open(path).read()
            if new.strip() != body.strip() and new.count("<pre>") == 2:
                run("gh", "pr", "edit", str(n), "-R", REPO, "--body-file", path)
                say(f"#{n} {progress}")
        if done:
            say("all drafts at 100%: stopping"); break
    except Exception as e:  # one failed round must not end the watch
        say(f"error: {type(e).__name__}: {getattr(e, 'stderr', '') or e}".strip()[:300])
    time.sleep(INTERVAL)
