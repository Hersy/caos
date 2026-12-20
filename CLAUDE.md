
## What this repo is

`Hersy/caos-skills`: the personal skills provider, plugin and marketplace `caos`. Skills are hand-edited plain text; `upstream/` only records the mattpocock/skills tag the copy started from. Nothing syncs from upstream: no mirror, no overlays.

`Hersy/caos` is the public copy. After each green Checks run on `main`, `.github/workflows/publish.yml` runs `scripts/publish`, which adds one commit there with this repo's files: **everything merged to `main` becomes public**. Never commit to the copy by hand. The workflow's deploy key cannot change files under `.github/workflows/`: when a merge changes one, the Publish run fails, so run `scripts/publish https://github.com/Hersy/caos.git` from an up-to-date `main` after its Checks are green. In a clone of the copy, the tracker named below is private and out of reach.

- Run `tests/check.sh` and `scripts/check` before committing; CI runs both.
- Bump `version` in `.claude-plugin/plugin.json` on every change; add new skills to its `skills` list.
- Refer to skills as `caos:<name>`. No private term in any file: `.github/private-terms` lists them, `scripts/check` fails on one, and the list itself is never published.

## Agent skills

### Skills

The `caos` plugin: `caos:grilling`, `caos:to-spec`, `caos:to-tickets`, `caos:triage`, `caos:tdd`, `caos:diagnosing-bugs`, `caos:code-review`.

### Issue tracker

GitHub Issues on `Hersy/caos-skills`, via `gh -R Hersy/caos-skills`. Cross-repo initiatives live in `Hersy/tracker`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Upstream changes

The weekly upstream report is handled under a standing rule: `docs/agents/upstream-rule.md`.

### Domain docs

Single-context: root `GLOSSARY.md` + `docs/adr/`. See `docs/agents/domain.md`.
