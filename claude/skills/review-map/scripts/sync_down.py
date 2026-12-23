"""Copy root replies down to the draft threads they answer (the other direction of `sync.py`).

usage: sync_down.py <owner/repo> <root> <draft> [<draft> …]
A root thread whose first comment carries `review-tree-origin {"pr":<draft>,"comment":<id>}` came
up from that draft. Every later root comment with no origin note of its own (a reply written on the
root) is posted as a reply to <id> on the draft, inside my pending review there if I have one (GitHub
allows one per PR, and a draft's comments usually sit in it unsubmitted), else published, with the note
`{"pr":<root>,"comment":<root comment id>}` so reruns skip it and `sync.py` doesn't copy it back up.
Prints what it did; never edits or deletes."""
import json, re, subprocess, sys

OWNER, REPO = sys.argv[1].split("/")
ROOT, DRAFTS = int(sys.argv[2]), {int(a) for a in sys.argv[3:]}
ORIGIN = re.compile(r'<!-- review-tree-origin (\{.*?\}) -->')
Q = """query($o:String!,$r:String!,$n:Int!) { viewer { login } repository(owner:$o, name:$r) { pullRequest(number:$n) {
  reviews(first:50, states:[PENDING]) { nodes { id author { login } } }
  reviewThreads(first:100) { nodes { id comments(first:100) { nodes { databaseId body } } } } } } }"""

def gql(query, **v):
    res = json.loads(subprocess.run(["gh", "api", "graphql", "--input", "-"], capture_output=True, text=True,
                                    input=json.dumps({"query": query, "variables": v})).stdout)
    if "errors" in res: raise SystemExit(f"GraphQL: {res['errors']}")
    return res["data"]
def pr(n): return gql(Q, o=OWNER, r=REPO, n=n)
def threads(n): return [t["comments"]["nodes"] for t in pr(n)["repository"]["pullRequest"]["reviewThreads"]["nodes"]]
def origins(body): return [json.loads(o) for o in ORIGIN.findall(body)]

drafts = {n: pr(n) for n in DRAFTS}
down = {n: {(o["pr"], o["comment"]) for t in d["repository"]["pullRequest"]["reviewThreads"]["nodes"]
            for c in t["comments"]["nodes"] for o in origins(c["body"])} for n, d in drafts.items()}
def thread_of(n, comment):
    return next(t["id"] for t in drafts[n]["repository"]["pullRequest"]["reviewThreads"]["nodes"]
                if any(c["databaseId"] == comment for c in t["comments"]["nodes"]))
def pending(n):
    d = drafts[n]
    return next((r["id"] for r in d["repository"]["pullRequest"]["reviews"]["nodes"]
                 if r["author"]["login"] == d["viewer"]["login"]), None)
done = []
for t in threads(ROOT):
    up = next((o for o in origins(t[0]["body"]) if o["pr"] in DRAFTS), None)
    if not up: continue
    for c in t[1:]:
        if origins(c["body"]) or (ROOT, c["databaseId"]) in down[up["pr"]]: continue
        body = c["body"] + f'\n\n<!-- review-tree-origin {{"pr":{ROOT},"comment":{c["databaseId"]}}} -->'
        review = pending(up["pr"])
        gql("""mutation($t:ID!,$r:ID,$b:String!) { addPullRequestReviewThreadReply(input:{
            pullRequestReviewThreadId:$t, pullRequestReviewId:$r, body:$b}) { comment { id } } }""",
            t=thread_of(up["pr"], up["comment"]), r=review, b=body)
        done.append(f"#{up['pr']} ← #{ROOT} {c['databaseId']} ({'pending' if review else 'published'}): "
                    f"{c['body'].splitlines()[-1][:50]!r}")
print(f"copied down from #{ROOT}:", *(done or ["nothing new"]), sep="\n  ")
