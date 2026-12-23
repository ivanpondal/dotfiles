# review-map backlog

This file tracks ideas and proposed work that are **not implemented**. It is
not part of the skill's instructions: read it only when working on the skill
itself. When an item ships, move its rules into `SKILL.md` or `references/`
and delete it here.

## Proposed work (toward the full skill)

Agreed direction: the model makes the judgement calls, and scripts do the
deterministic work. The tool is built on what GitHub already has (stacks,
drafts, descriptions, comments, Viewed), it is project-agnostic, and its state
lives on GitHub, not in a file.

| Model (judgement) | Scripts (deterministic) | Status |
|---|---|---|
| Grouping: slices, hardness, what and why | `build`: worktree, branches, commits, empty-diff check, submit | manual commands in SKILL.md |
| Wording each slice's summary | `render`: titles and bodies from data (title budget, U+200B, links, mermaid labels wrapped at 14) | per-view scripts only; libraries `review_path.py`, `defined_later.py` |
| Where a surprise would hide | `tree`: live query → ASCII tree in chat | model runs queries by hand |
| Whether to rebuild; where a new file goes | `sync`: staleness, rebuild, replies | `sync.py`, `sync_down.py`, `rebuild.py`, `watch.py` |
| | `replicate`: comments leaf → root, deduplicated across views | one level only (`sync.py`) |
| | `teardown`: unstack, close top-down, delete branches, remove worktree | manual commands in SKILL.md |
| Wording each rewrite's Now/Later | `upstack`: per file `git diff <root head> <stack top> -- f`; removed lines = rewritten, else additions only | done inside per-view scripts, not generic |

1. **Grouping file.** The model's output becomes a file (slices, files, names,
   hardness, summary, call trees, Changed-later wording, `SKIP`): the thing
   the user agrees to. Everything after it is a function of (grouping file,
   PR head), so reruns are safe and a rebuild is a rerun.
2. **One renderer**: `render.py` plus one data file per view
   (`views/<root>-<view>.json`), with commits read live and never hard-coded.
   The trial copied a render script per PR, and the copies diverged (one had
   *Changed later*, another *Defined later*). The shared parts are body,
   breadcrumb, mermaid, path and size sections, *Changed later* from the
   upstack diff, and *Defined later* from the siblings. A sync then becomes
   "edit the data where slices changed, run one command per root". The only
   stop is a short diff of the wording: new files without a slice, stale
   summaries, unworded rewrites. In the trial, syncs were slow because tools
   were built and fixed during the run, wording was edited as Python
   literals, a Viewed precheck turned out to be unnecessary, and the run
   stopped to ask about descriptions.
3. **`tree` script**: the live query and the ASCII tree in chat (format in
   SKILL.md).
4. **`build` and `teardown` scripts** wrapping the manual steps.
5. **Generic `upstack`** for *Changed later in the stack*.
6. **Permissions model**: commits and pushes only on `review/*`, with teardown
   always offered. Settle it before relying on settings. An `ask` rule on
   `git commit` once failed to prompt.
7. **Skip the build** when the author's own commits or stack already match the
   slices: link those instead.
8. **Pagination** in the sync scripts (they read the first 100 files, threads
   and comments).
9. **`defined_later.py` beyond Swift/Kotlin-like declarations.**

## Untried features

- **Recursion.** `<N>` may itself be a review draft. Its group then splits
  into a substack on the draft's own base branch (`review/<root>/<path>.1-<group>`,
  …), checked empty against the draft's head. The split draft gets its
  children filled in and stays open, as every node of the tree does until the
  review ends. Actions travel from the leaves up: a comment on a leaf is
  replicated to its parent, node by node, until it reaches the root. Rebuilds
  start from the root. (A split was once agreed, then superseded before it
  was built.)
- **Sibling views.** Several views of one PR (by hardness and by call stack,
  say), each its own tree under the same root, named by `"view"` in the JSON.
  A view closes only when the user drops it. Comments from different views on
  the same root line are deduplicated on the way up. Ideally comments
  translate across views with the root as hub: up to the root, then down into
  every other view's node holding that file (whole files, so line L is line L
  everywhere). Viewed would move only between drafts holding an identical file
  diff, and would need `markFileAsViewed`. That would make it mean "looked at
  in another view", so whether to write it is the user's call.
- **Deeper trees for reading order.** GitHub orders a draft's files by path,
  not by call order. One draft per layer would fix that.
- **Does a commit page have Viewed?** Unverified. Check on a `/commits/<sha>`
  page. If it does, plain commits might replace drafts in some cases.

## Ideas (undecided)

- Groups = the tiers present, named by content.
- Raise hardness for what later work builds on (a later branch in the stack,
  the plan's next steps). Tiers don't capture "the next PR builds on this".
- Mark each pointer ✓ verified (e.g. test names diffed unchanged) or ?
  pointer. This says what can be skipped, and may answer the open question
  below.
- Don't check out the PR: `git diff <base>...<head>` on fetched branches gives
  the same map without moving off the current branch.
- Follow references inside the given context. A TDD stack may point to a
  refactor stack that is the PR's real account.
- Drill-down of one group: its files with state and ±, each builder beside its
  tests, plus the per-unit detail cut from the top level (precedent, context,
  check).
- A file spanning two groups can't be half-viewed. A candidate rule: it goes
  in its hardest group (today it goes whole in the first).
- If the author splits PRs by review group up front, no view is needed. When
  group order is also dependency order, the view might even build
  (unverified), though it would break "no method without a caller" across PRs.
- A clearer way to show reading order inside a slice.

## Open questions

- Where do pointers ("where a surprise would hide") go now that the table shows
  *what* and *why*, not a "check" phrase? In the row, or only on drill-down? A
  pointer to a specific line helps when tired, but it is a verdict in disguise.

## Settled (don't retry)

- Output size: a table of 11 units with six fields each, and then one of 11
  rows, were both too much to read. 2-4 groups with goal / what / why was
  right, because the group name alone was ambiguous.
- Horizontal (by tier) views set the hard part aside but break the call stack.
  Vertical won ("now that is more like it").
- Group links: no URL filters a PR's files by path. A `#diff-<sha>` anchor alone
  doesn't land, and `/pull/N/files/<sha>` shows every file. A draft's Files tab
  is the link.
- Description: removed a `<details>` file list in call order (not clear),
  `<kbd>` for the current sibling, "builds on" lines and edges (stack order
  implies them), and letters or numbers on groups.
- Titles: `name (#n)` per step over `#n: name` and `#n (name)`, because a colon
  or parentheses demote the name.
- Review path: rejected counts in a far column without bars, `<sub>` stats
  (too small), GitHub's fixed 5-square ratio bar (all green on new files), and
  totals inside the path tree (a separate sum tree instead).
- Viewed after force-push: GitHub dismisses only files whose diff changed, so
  no did-the-diff-change precheck is needed (verified on 43 files;
  `git patch-id --stable` predicts it).
- Mermaid `click … href` does not work on GitHub.
