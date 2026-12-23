# Keeping a review view in step with its root

A view is a pure function of (root base, root head, grouping). Rebuild it;
never edit it by hand. Every script prints what it did and what it skipped,
and none of them edits or deletes comments. Run each with `python3 -I -B
scripts/<name>.py …` from a clone of the repo.

## Sync up: drafts → root

`scripts/sync.py <owner/repo> <root> <draft>…`

- **Comments**: it copies every draft review comment, pending or submitted,
  that is not yet on the root. Copies land at the same path, line and side, in
  the user's *pending* review on the root (created if missing), so nothing is
  published that the user has not submitted. Each copy carries a hidden `<!--
  review-tree-origin {"pr","comment"} -->` note, which dedupes reruns.
  Replies to a thread that was already copied go into the copied thread.
- It works only for files that are byte-identical between the draft head and
  the root head. With whole files on both sides, view line L is PR line L.
- **Viewed**: files viewed on a draft get marked viewed on the root
  (add-only).
- It skips any comment that carries an origin note, so nothing loops back.

After a sync, redraw the markers and progress lines (the render script) and
republish only the bodies that changed.

## Sync down: root replies → drafts

`scripts/sync_down.py <owner/repo> <root> <draft>…`

A root thread whose first comment carries an origin note came up from that
draft. Each later root comment with no origin note of its own (a reply
written on the root) is posted as a reply on the draft. A draft's comments
usually sit unsubmitted in the user's pending review there, and GitHub allows
only one pending review per PR. The REST replies endpoint then fails (422),
so the copy goes into that pending review through GraphQL
`addPullRequestReviewThreadReply`. Copies carry
`{"pr":<root>,"comment":<id>}`.

## Rebuild: when the root moves

Run a rebuild when the root's head or base changes, or when a stacked parent
was rebased under a draft. Base drift puts the parent's changes in the draft's
Files tab, so the view is stale even though its root didn't move. Bring every
view node back to the root, in this order:

1. **Rebuild, same grouping.**
   `scripts/rebuild.py <worktree> <new base> <new head> <old base> <branch>=<new files,…> …`
   runs bottom up. It detaches a worktree at the new base, and per slice runs
   `git switch -C <branch> <slice below>`, then `git checkout <new head> --
   <files>` (`git rm` for deletions), then makes one commit that reuses the
   old message. It prints the unassigned files and the top-vs-head diff,
   which must be empty.
   - A slice keeps the files still in the root diff, and a file no longer
     changed drops out.
   - A file new to the root diff goes whole to the first slice that uses it
     (`<branch>=<files>`). Placing it is the model's judgement.
   - **Ask before pushing.** Push all branches in one `git push --atomic`,
     with `--force-with-lease=<branch>:<old sha>` for each branch.
     `gh stack`'s local tracking goes stale, and teardown unstacks anyway.
   - After the push, check each draft's file count against its slice.
2. **Viewed** needs nothing done. GitHub carries it through the force-push
   itself: a file whose diff changed becomes `DISMISSED` (🔄, re-review), an
   unchanged one stays `VIEWED`, and a new one is `UNVIEWED`. Report the
   classification without mutating anything.
3. **Replies**: run `sync_down.py`.
4. **Descriptions**, the whole tree in one pass. Update the view's render
   data, then render and republish every body. The model's part is to reword
   each Summary for what the slice now holds, place new files in the call
   trees, word new *Changed later* rows, and check new *Defined later* rows.
   Descriptions are part of every rebuild, so don't stop to ask about them.

## Watch

`scripts/watch.py <owner/repo> <scratch> <interval s> <render script> <root> <draft>…`

Every interval, it runs `sync.py`, redraws each body through the render
script, and republishes only the bodies that changed. It prints one stdout
line per event and stops when every draft is at 100%. Run it under a Claude
Code Monitor, where each line is an event. Monitors expire after about 30
minutes, so re-arm them. Silent rounds cost no model turns and a few GraphQL
points each. Viewed fires no webhook and its state is per user, so polling
with the user's `gh` login is the only way to track it. 60 s worked.

## Limits

- Queries take the first 100 files, threads and comments, with no pagination.
- Sync goes one level up (draft → root). There is no recursion and no dedupe
  across sibling views (see `BACKLOG.md`).
