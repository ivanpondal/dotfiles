"""Sync a review view's drafts up to their root PR (prototype of `sync`).

usage: sync.py <owner/repo> <root> <draft> [<draft> …]
- comments: every draft review comment (pending or submitted) not yet on the root, found by the
  hidden `review-tree-origin` note, is copied to the root at the same path/line/side. New threads
  and replies go into my pending review on the root (created if missing), so nothing is published
  that I have not submitted. Only for files byte-identical between draft head and root head.
- Viewed: files I viewed on a draft get marked viewed on the root (add-only).
Comments carrying an origin note (copied down by `sync_down.py`) are skipped.
Prints what it did and what it skipped; never edits or deletes."""
import json, re, subprocess, sys

OWNER, REPO = sys.argv[1].split("/")
ROOT, DRAFTS = int(sys.argv[2]), [int(a) for a in sys.argv[3:]]
ORIGIN = re.compile(r'<!-- review-tree-origin (\{.*?\}) -->')

def gql(query, **variables):
    out = subprocess.run(["gh", "api", "graphql", "--input", "-"], capture_output=True, text=True,
                         input=json.dumps({"query": query, "variables": variables}))
    res = json.loads(out.stdout)
    if "errors" in res: raise SystemExit(f"GraphQL: {res['errors']}")
    return res["data"]

PR_Q = """query($o:String!,$r:String!,$n:Int!) { repository(owner:$o, name:$r) { pullRequest(number:$n) {
  id headRefOid files(first:100) { nodes { path viewerViewedState } }
  reviews(first:50, states:[PENDING]) { nodes { id author { login } } }
  reviewThreads(first:100) { nodes { id path line diffSide comments(first:100) { nodes {
    databaseId body author { login } pullRequestReview { state } } } } } } } }"""

def pr(n): return gql(PR_Q, o=OWNER, r=REPO, n=n)["repository"]["pullRequest"]
def same(path, a, b): return subprocess.run(["git", "diff", "--quiet", a, b, "--", path]).returncode == 0
def mark(n, c): return f'\n\n<!-- review-tree-origin {{"pr":{n},"comment":{c["databaseId"]}}} -->'

me = gql("query { viewer { login } }")["viewer"]["login"]
subprocess.run(["git", "fetch", "-q", "origin"], check=True)
root = pr(ROOT)
copied = {(o["pr"], o["comment"]) for t in root["reviewThreads"]["nodes"] for c in t["comments"]["nodes"]
          for o in map(json.loads, ORIGIN.findall(c["body"]))}
pending = next((r["id"] for r in root["reviews"]["nodes"] if r["author"]["login"] == me), None)
root_viewed = {f["path"] for f in root["files"]["nodes"] if f["viewerViewedState"] == "VIEWED"}
done, skipped = [], []

for n in DRAFTS:
    d = pr(n)
    for t in d["reviewThreads"]["nodes"]:
        # a comment carrying an origin note came from elsewhere (sync_down.py): never copy it back up
        new = [c for c in t["comments"]["nodes"] if (n, c["databaseId"]) not in copied and not ORIGIN.search(c["body"])]
        if not new: continue
        if not same(t["path"], d["headRefOid"], root["headRefOid"]):
            skipped.append(f"#{n} {t['path'].split('/')[-1]}:{t['line']}: file differs from the root"); continue
        # the root thread holding this draft thread's first comment, if already copied
        first = t["comments"]["nodes"][0]["databaseId"]
        target = next((rt["id"] for rt in root["reviewThreads"]["nodes"] for c in rt["comments"]["nodes"]
                       if any(o == {"pr": n, "comment": first} for o in map(json.loads, ORIGIN.findall(c["body"])))), None)
        for c in new:
            if target is None:
                if pending is None:
                    pending = gql("mutation($p:ID!) { addPullRequestReview(input:{pullRequestId:$p}) { pullRequestReview { id } } }",
                                  p=root["id"])["addPullRequestReview"]["pullRequestReview"]["id"]
                target = gql("""mutation($r:ID!,$path:String!,$l:Int!,$s:DiffSide!,$b:String!) { addPullRequestReviewThread(input:{
                    pullRequestReviewId:$r, path:$path, line:$l, side:$s, body:$b}) { thread { id } } }""",
                    r=pending, path=t["path"], l=t["line"], s=t["diffSide"], b=c["body"] + mark(n, c))["addPullRequestReviewThread"]["thread"]["id"]
            else:
                if pending is None:
                    pending = gql("mutation($p:ID!) { addPullRequestReview(input:{pullRequestId:$p}) { pullRequestReview { id } } }",
                                  p=root["id"])["addPullRequestReview"]["pullRequestReview"]["id"]
                gql("""mutation($t:ID!,$r:ID!,$b:String!) { addPullRequestReviewThreadReply(input:{
                    pullRequestReviewThreadId:$t, pullRequestReviewId:$r, body:$b}) { comment { id } } }""",
                    t=target, r=pending, b=c["body"] + mark(n, c))
            done.append(f"#{n} {t['path'].split('/')[-1]}:{t['line']}  {c['body'][:60]!r}")
    for f in d["files"]["nodes"]:
        if f["viewerViewedState"] == "VIEWED" and f["path"] not in root_viewed:
            if same(f["path"], d["headRefOid"], root["headRefOid"]):
                gql("mutation($p:ID!,$f:String!) { markFileAsViewed(input:{pullRequestId:$p, path:$f}) { clientMutationId } }",
                    p=root["id"], f=f["path"])
                root_viewed.add(f["path"]); done.append(f"#{n} viewed {f['path'].split('/')[-1]}")
            else:
                skipped.append(f"#{n} viewed {f['path'].split('/')[-1]}: file differs from the root")

print("copied to #%d:" % ROOT, *(done or ["nothing new"]), sep="\n  ")
if skipped: print("skipped:", *skipped, sep="\n  ")
