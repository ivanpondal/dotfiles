# Titles and descriptions of review drafts

Every node of a review tree is a draft PR whose title and body follow this
format. The user approved this format and its wording. Don't add banners, notes,
or lines that restate what the tool guarantees ("I know what this is").

## How bodies are produced

The model makes the judgement calls, and scripts do the deterministic work. Two
library scripts in `scripts/` are generic:

- `review_path.py`: `render` (review path), `totals` (size by branch), and
  `progress` (progress line).
- `defined_later.py`: `rows(slices, base, head, skip)` gives the *Defined
  later* candidates.

No generic renderer exists yet (see `BACKLOG.md`). Until one does, write one
render script per view in the scratchpad. It imports those two libraries and
holds the view's data: root number and title, each slice's name, slug,
hardness, call tree and summary, the *Changed later* wording, and `SKIP`. It
writes `<scratch>/body-<pr>.md` and prints the PR's progress line, which is the
contract `scripts/watch.py` expects. Keep the data apart from the code, so a
sync edits only the data. Read commits live (`gh pr view --json
headRefOid,baseRefOid`) and never hard-code them.

Check the rendering with `gh api markdown` before `gh pr edit --body-file`.
Mermaid draws client-side only, so that check cannot show it.

## Title

The title is a breadcrumb, with each step written `name (#n)` as squash-merge
commits do. Earlier ancestors appear by number only, and this draft by its
full name:

    <Root PR title> (#<root>) › <slice name> (#<n>)
    #<root> › <slice name> (#<n>) › <sub-slice name> (#<m>)

The budget is about 72 characters in all. The parent's name gets 72 − 17 (for
the `(#n) › ` and `(#n)` parts) − this draft's name, cut at a word with "…",
and never under about 15 characters. GitHub's hard limit is 256. List rows
truncate by width, so check the budget against the PR list. The number belongs
in the title because the new-PR page shows no number beside it.

## Links

- Every PR reference uses the title's format, `[name (#n)](url)`, with the same
  budgeted names. Never use a bare `#<n>`.
- The current draft's own number gets a zero-width space after `#` (U+200B).
  Otherwise GitHub links it to the page itself.
- No `<kbd>`: it renders monospace.
- Line anchors: `/pull/<pr>/files#diff-<sha256 of repo path>R<line>`, or `L<line>`
  for the old side. The anchor without a line does not land.
- Mermaid `click … href` does not work on GitHub. The diagram is a picture, and
  navigation stays in the links.

## Body

Sections are `###` headings, never bold lead-ins. Headings give linkable anchors
such as `#review-path` and show in GitHub's outline. In order:

    ### Navigation
    [<root title> (#<root>)](url) › [<name> (#<n>)](url) · **<name> (#​<n>)** · [<name> (#<n>)](url)
    Split into: [<name> (#<n>)](url) · …                     (only once split)

There is one navigation line: the breadcrumb, whose last step is the sibling
strip with the current draft in bold and the others linked. Children go below
it.

    ### Summary
    <What changes: the call stack it covers, top-down. Account for every file in
    the slice, helpers included. No bold name: the breadcrumb already has it.>

    | ± | Hardness | Relation |   (one row: this slice; what it builds on)

    ### Review tree
    A mermaid `graph TD`: root --> one `subgraph` per view (`direction LR`), with its drafts
    as a linked list in stack order (`A --> B`). Style this node `stroke-width:3px`. Labels
    are `<name><br/>(<n>)` with no `#`. Wrap the name at words to at most 14 characters per
    line with `<br/>`, and put the number on its own line. GitHub's mermaid measures boxes
    with a mismatched font and clips lines past about 17 characters.

    ### Defined later in the view                          (only when it applies)
    | Symbol | Used in | Defined in |

Add one row per symbol this slice calls whose declaration arrives in a later
sibling. Top-down slicing puts callers first, so such a draft does not compile
on its own. Only the top of the view equals the PR. Building in that order is
fine; leaving it unsaid is not. Used in: ``File`` ([line L](/pull/<draft>/files#diff-<sha>R<L>)).
Defined in: [<sibling name> (#n)](/pull/<n>/files#diff-<sha>R<L>).
`defined_later.rows` finds candidates: identifiers declared on added lines of
later siblings (func, type, case) that appear on this slice's added lines. It
matches names, not declarations, so check each row and add false hits to
`skip`. Its declaration regex fits Swift/Kotlin-like syntax only.

    ### Changed later in the stack                         (only when it applies)
    Rewritten in [<upstack title> (#<n>)](url):
    | File | Now | In #<upstack> |
    Only extended (additions): <files>

Use this section when the author's stack holds a later PR that rewrites this
PR's own lines: lines removed or replaced in the net diff from the root head to
the upstack head, not mere additions. It must be crystal clear. An upstack
rewrite is often the author already acting on a review point. Add one row per
rewrite. *Now* is the code in this PR, then ([line L](/pull/<draft>/files#diff-<sha>R<L>)).
*In #upstack* is what it becomes, then ([diff](/pull/<upstack>/files#diff-<sha>L<L>)),
which shows the removed line with its replacement beside it and also works
for pure deletions. Each cell names its tense; never write a bare "Change".
Key the wording by the removed line's text, not its number, so a moved line
doesn't break it. An unworded rewrite must fail loudly instead of dropping a
row.

    ### Review path
    <pre> call tree (below)

    ### Size by branch
    <pre> sum tree (below)

    <!-- review-tree {"view":"<name>","root":<n>,"rootHead":"<full sha>","parent":<n>,"group":"<slug>","siblings":[…],"children":[…]} -->

### Review path

The review path is drawn by `review_path.render` from a call tree that the
model gives as `(label, path, [children])` nodes (a list draws a forest):

- It is a call tree in which every relation is a branch. A builder's tests
  nest under it. A helper nests under each suite that uses it, repeated.
- Labels are what the reader follows (`aSessionService()`, `tests`). A helper
  says what it is (`PendingEvent reader value(of:)`), never a bare function
  name.
- Every label links to its file's first changed line.
- A Viewed marker from `viewerViewedState` precedes each label: ✅ viewed, ⬜
  not viewed, 🔄 dismissed (viewed, then the diff changed).
- Columns work like `git diff --stat`: padded labels, bold right-aligned
  `+add`, `−del` in its own column, then a bar of 🟩/🟥 in which the node's
  largest file gets 10 squares.

The first line under the heading is the progress line from
`review_path.progress`: 10 squares, 🟦 for viewed and ⬜ for not, weighted by
changed lines (each file counted once), then `<b>N%</b> · done/total lines ·
f/F files`.

### Size by branch

This works "like running `du`, but for reviews". `review_path.totals` draws
the same tree pruned to the nodes that have children. Each node shows its
subtree's ± (files counted once, so a root equals its slice) and a bar, and the
largest root gets 10 squares. No markers.

## Root PR

The root's description belongs to the author. Add the same sections to it only
when the user asks. The root's review path holds every slice's tree, one after
another, linking to the root's own Files tab.

## Author stack PRs

Only when asked. This gives the author's own stacked PRs the same format:

- **Navigation**: `<shared prefix, e.g. a ticket> › ` then the stack strip,
  with names written without the shared prefix.
- **Summary**: the goal, then the table `± | Hardness | Review view` ("Not
  mapped" / "None" when that applies).
- **Changed later in the stack**: against the next PR.
- **Review tree**: a mermaid linked list of the stack, with each PR's review
  view hanging below it.
- **JSON**: `<!-- review-tree {"stack","prs","self","head"[,"views"]} -->`.

PRs in the stack whose description stays the author's still appear in every
strip and diagram.
