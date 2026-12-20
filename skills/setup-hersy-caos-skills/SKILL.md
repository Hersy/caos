---
name: setup-hersy-caos-skills
description: "Configure this repo for the caos skills: issue tracker, triage labels, domain docs and delivery rule. Run once per repo before the other skills."
disable-model-invocation: true
---

# Setup caos

Write the per-repo configuration the caos skills read: `docs/agents/*` and an `## Agent skills` block in `CLAUDE.md`. Ask nothing, with one exception: neither a GitHub remote nor a tracker folder (step 2). Never overwrite what the owner wrote outside the managed files.

## 1. Prerequisites

Check `git`, `gh` 2.94 or newer and authenticated (`gh auth status`), and `python3` 3.9 or newer. Name each one that is missing or too old, with how to get it, and stop.

## 2. Tracker

Read the remotes with `git remote -v`.

- A GitHub remote: the tracker is GitHub Issues. Confirm with `gh repo view`. Ask nothing.
- No GitHub remote, and `caos pending` lists a tracker folder (the `tracker_dir_command` setting names it): the tracker is that local tracker. Ask nothing. `caos pending`, `caos claim`, `caos ticket` and `caos estimate` run on it, and `/go` drains it through the crew, which needs Orca and a profile listing this clone. These skills write no specs or tickets there: the tracker's own tooling does.
- No GitHub remote and no tracker folder: the only question. Offer GitLab (`glab`) or local markdown (`.scratch/`), each stated as drafting-only: specs and tickets can be written, but `caos pending`, estimates and the drain of `/go` do not run on them. Recommend local markdown for a repo with no remote at all.

## 3. Labels

Create each of the five labels when absent. An existing label keeps its colour and description: never `--force`, never `gh label edit`.

```sh
gh label list --limit 200 --json name --jq '.[].name' | grep -qx needs-triage || gh label create needs-triage --color fbca04 --description "Maintainer needs to evaluate this issue"
gh label list --limit 200 --json name --jq '.[].name' | grep -qx needs-info || gh label create needs-info --color d876e3 --description "Waiting on reporter for more information"
gh label list --limit 200 --json name --jq '.[].name' | grep -qx ready-for-agent || gh label create ready-for-agent --color 0e8a16 --description "Fully specified, ready for an AFK agent"
gh label list --limit 200 --json name --jq '.[].name' | grep -qx ready-for-human || gh label create ready-for-human --color f97316 --description "One owner-only action: money, unrestorable delete, message as owner, app ship, device sign-in"
gh label list --limit 200 --json name --jq '.[].name' | grep -qx wontfix || gh label create wontfix --color ffffff --description "Will not be actioned"
```

On GitLab, create the same five with `glab label create` where absent. Local markdown and a local tracker have no labels: skip this step.

## 4. Write

Copy these templates from this skill's folder into `docs/agents/`, replacing `<owner>/<repo>`:

- `issue-tracker-github.md`, `issue-tracker-gitlab.md` or `issue-tracker-local.md`, as `issue-tracker.md`
- `triage-labels.md`
- `domain.md`

On a local tracker copy only `domain.md`: the other two describe trackers these skills write to.

Domain docs are single-context (root `GLOSSARY.md` plus `docs/adr/`) unless a `GLOSSARY-MAP.md` exists. A legacy `CONTEXT.md` that is a glossary of domain terms (not, say, an agent context file) is renamed to `GLOSSARY.md` and `domain.md` is adjusted.

`issue-tracker.md` carries the delivery rule as a `Delivery:` line. On GitHub write `Delivery: pull request per ticket, merged by the crew`. The three allowed values:

- pull request per ticket, merged by the crew (default)
- pull request per ticket, merged by the owner
- direct push to the default branch

Add or update this block in `CLAUDE.md` (else `AGENTS.md`; with neither, create `CLAUDE.md`), in place, never duplicated; when that file is a symlink, edit its target:

```markdown
## Agent skills

### Issue tracker

[tracker and repo, e.g. GitHub Issues on `<owner>/<repo>` via `gh -R <owner>/<repo>`; delivery: pull request per ticket, merged by the crew]. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

[single-context or multi-context]. See `docs/agents/domain.md`.
```

On GitLab, end the `### Issue tracker` summary with: "Write merge request (MR) descriptions with the `pr` skill."

On a local tracker, leave out `### Triage labels` and write as the `### Issue tracker` summary: "Local tracker, kept by its own tooling. Read and change tickets only with `caos pending`, `caos claim`, `caos ticket` and `caos estimate`; never write specs or tickets here." It has no `Delivery:` line: the profile's `PR_COMMAND` decides how work lands.

## 5. Done

Report the tracker, which labels were created and which already existed, and the delivery rule; on a local tracker, the tracker folder alone. The docs are editable by hand; rerun only to switch trackers.
