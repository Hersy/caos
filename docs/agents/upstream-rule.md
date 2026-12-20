# Upstream changes: the standing rule

The skills here began as a hand-owned copy of mattpocock/skills. A weekly job (`scripts/upstream-diff`, `.github/workflows/upstream-diff.yml`) opens or edits one issue titled `Upstream skills changed since <short sha>`, covering the skills this repo carries; upstream skills not carried get one line each. The crew works that report without the owner, under this rule.

## What is ported, what is skipped

1. An upstream change to a skill this repo carries is ported by hand when it does not contradict a rule of this repo's method. Porting is reading the upstream change against this repo's text and editing by hand; never a patch apply, a mirror or a sync job.
2. A change is skipped when it contradicts this repo's method, or touches a skill this repo does not carry. Every skip is listed with its reason in a comment on the report issue before it closes.
3. A report goes back to the owner as `needs-info` (one comment, recommended answer first) only when (a) an upstream change contradicts a rule of this repo and still looks worth taking, or (b) upstream adds a skill outside its in-progress area that this repo does not carry. Everything else in the same report is still ported; the pin then moves only as far as what was fully reviewed, or the question is split onto its own issue so the report can close.

A port that contradicts this repo's text only in part is ported in the part that fits; the rest is a skip with its reason. That is the worker's call under rule 1, not an owner question.

## The two commits

`upstream/upstream.json` keeps the origin (`tag`, `commit`) for the licence note and a separate `reviewed` commit. The report compares against `reviewed`, and against the origin `commit` while there is none. A skill is carried when its name, mapped through `upstream/names` (upstream name, then this repo's name), is a directory under `skills/`.

## Closing the report

- The change that ports a report moves `reviewed` to the upstream commit that report was made against (named in its first lines), in the same change as the ports.
- The report closes with a comment holding the skip list: each skip and its reason.
- A new report is triaged straight to `ready-for-agent`.

Nothing syncs from upstream, and the weekly job never commits or moves `reviewed` itself.
