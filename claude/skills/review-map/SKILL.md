---
name: review-map
description: >-
  Map a pull request before reviewing it: cut the diff into 2-4 vertical
  slices that follow the call stack, each with a hardness, so the reviewer can
  plan their energy; once the grouping is agreed, build a temporary review
  view (a `gh stack` of draft PRs, one per slice, never merged) and sync its
  comments and Viewed state back to the PR. Use when the user says "review
  map", "map PR <N>", "help me review PR <N>", "review view", or asks to sync,
  rebuild, redraw or tear down a review view. Not for finding bugs (that is
  /code-review): it gives no findings, fixes or verdicts.
---

# Review Map — Plan a Review, Then Read It Along the Call Stack

A large PR is reviewed file by file in path order, which is neither the
order it was written in nor the order it runs in. The hard part sits beside
mechanical moves, and attention runs out before it gets there.

The map fixes the order before any reading: a few slices, each a call stack
from a test down to what it calls, ranked by how much surprise they can hide.
The review view makes that order real on GitHub: each slice gets its own draft
PR, with its own Files tab, Viewed checkboxes and line comments, and those sync
back to the real PR.

Detail needed at only one point lives in `references/` and `scripts/` beside
this file. Read each one when a section below says to. `BACKLOG.md` lists ideas
and proposed work that are not implemented. Read it only when the user asks to
work on the skill itself, never as instructions.

## Roles

- **User**: the reviewer. Agrees the grouping, reads the code, writes the
  comments, submits every review and approves. Decides when a view is dropped.
- **Agent**: maps, builds the view, renders descriptions, syncs, and tears the
  view down. Read-only apart from the view.

**No findings, no fixes, no verdicts.** If something looks off while mapping,
put it in its group's row as a pointer, not a judgement. A surprise is anything
that departs from the project's conventions or direction: a wrong domain name, a
weak test, a lost model of reality. A good review leaves none.

**Pushes need the user's word each time.** Building, rebuilding and tearing
down all push or delete `review/*` branches and create or close draft PRs. Agreeing
the grouping is the go to build locally. Before each push, say what will be
pushed and where, then wait for an answer. Never submit a review, approve or
merge.

## Dependencies

`git`, `gh` with the `gh stack` extension, `python3`. The scripts take the repo
as `<owner/repo>` and use the user's `gh` login.

## Output style

Answers are high entropy: the least text that still gives the whole picture.
Links given to the user must already work. Never guess an anchor or paste a link
to fix later. Use one formatting convention everywhere: titles, links and
diagram labels.

## 1. Map

Inputs: PR `<N>`, plus any context the user passes (a TDD or refactor stack, a
plan, a ticket), or "none".

1. **Check out** the PR (`gh pr checkout <N>`) and diff it against its base
   branch, not the default branch (`gh pr view <N> --json baseRefName`). Stop if
   the working tree is dirty.
2. **Read the conventions** the diff falls under: the repo's conventions files
   (`AGENTS.md`, `CLAUDE.md`, a contributing guide) at the root and in each
   touched area. Then read the PR description, its commits, and any context
   given. Treat the context as the author's account of intent and decisions.
   Use it to name precedents and explain why a unit exists, but map what is
   in the diff, not what the context says should be there.
3. **Work out the review units yourself** (don't print them). A unit is one
   concern, not one file: a builder and its own tests are one unit, and so is
   a suite migration. For each unit, note its tier (below), its precedent, its
   context, and where a surprise would hide: names in domain words, a default
   that lets a buggy implementation pass, a test whose name and act disagree,
   a double that allows what the real collaborator forbids, a migrated test
   whose claim was dropped or weakened.
4. **Output**:
   - One line with the PR's goal.
   - A table of 2-4 **groups**, not units, ordered from easiest to hardest:
     `group | +/- | hardness | what changes | why`. Hardness is Low, Medium or
     High, taken from the highest tier inside the group. Each cell is one
     phrase.
   - Under the table, each group's files on one line.
   - One line saying where to spend energy.

   Nothing else. Give per-unit detail only when asked. **Stop**: the grouping
   is agreed before anything is built.

Groups are **vertical slices**: each follows a call stack from a test down to
what it calls, so the reviewer reads top-down. The author's order of work is
often that cut. A file two slices share goes whole in the first. Slice
horizontally (by tier) only when no call-stack cut exists. Groups carry no
letters or numbers, because the stack order already numbers them.

### Tiers

Tiers rank surprise potential, not size:

1. **Mechanical**: moves, renames and migrations meant to change no behaviour.
2. **Copy**: new code that follows a named precedent.
3. **Vocabulary**: new domain names or test-support API that other code will
   build on.
4. **Model**: changes to how behaviour, concurrency or the platform is
   modelled, and anything with no precedent.

## 2. Build the review view

Once the grouping is agreed, build the view. It is a temporary `gh stack` with
one draft PR per group, and it is never merged.

1. `git worktree add` at the PR's merge base (in the scratchpad), then
   `git switch -c review/<N>/1-<group>` there. Then run `gh stack init --base
   <PR base branch> review/<N>/1-<group> review/<N>/2-<group> …` in table
   order. `init` refuses on a detached HEAD, or on a branch that is already
   in a stack, such as the base.
2. Per branch, bottom up: `git merge --ff-only <branch below>`, then `git
   checkout <PR head> -- <group's files>`, then make one commit. Files come as
   they are. Commits need not build, but a slice that calls into a later slice
   must say so (*Defined later in the view*, see the descriptions reference).
3. Check that `git diff <PR head> <top review branch>` is empty. This is the
   guarantee: reviewing the view means reviewing the PR's content (but not its
   commits).
4. **Ask before pushing.** Then `gh stack submit --auto` creates the drafts.
   Set each one's title and body as described in `references/descriptions.md`
   (read it now), then `gh pr edit --body-file`.
5. Check that each draft's file count and ± match its group (`gh pr view
   --json changedFiles,additions,deletions`).

Reply with the table again, each group linked to its draft's Files tab
(`/pull/<draft>/files`), then draw the tree in chat (below).

## 3. During the review

Read `references/sync.md` before any of these:

- **Sync up**: comments and Viewed state from the drafts go to the root PR.
  Comments land in the user's *pending* review there, never published.
- **Sync down**: replies written on the root go to the draft thread they
  answer.
- **Rebuild**: when the root's head or base moves, or a stacked parent is
  rebased under it (base drift), rebuild the view with the same grouping.
  Never edit a view by hand.
- **Watch**: a polling loop under a Monitor that syncs and redraws until
  every draft reaches 100%.

### Tree in chat

Draw this when the user asks for the tree, and after any build. Draw it from
live data, never from memory. For each open draft, read its review-tree JSON
(from its body), its ±, and its Viewed state (GraphQL `files { additions
deletions viewerViewedState }`). The root's `headRefOid` compared with
`rootHead` gives fresh or stale.

    #<root>  <root title>                                   @<head short>  fresh|stale
    │
    └─ view: <name>
       ├─ #<n>  <name>   +<a>/−<d>   <hardness>   [■■■·······]  <viewed lines>/<lines>  <f>/<F> files
       └─ #<n>  <name>   …

Siblings go in stack order, so what a slice builds on is always above it. The
bar has 10 cells, one ■ per tenth of lines viewed. If a query fails, say so
instead of drawing.

## 4. Teardown

When the user drops the view, ask first, because this deletes pushed branches.
Then:

1. `gh stack unstack <stack>`.
2. Close the drafts top-down with `gh pr close --delete-branch`. Deleting a
   lower draft's branch auto-closes the one above it without a close comment,
   so go top-down.
3. Remove the worktree (`git worktree remove`, or `git worktree prune` if the
   scratchpad was cleared).

## Author stack descriptions

Only when asked. This gives the author's own stacked PRs the same description
format, so they link to their review views. See the last section of
`references/descriptions.md`.

## Task

$ARGUMENTS
