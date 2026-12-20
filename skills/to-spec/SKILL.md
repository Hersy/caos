---
name: to-spec
description: "Publish the grilled conversation as a spec on the issue tracker, with no interview and no approval round, then continue into to-tickets. Typed by the owner, or reached through caos:go."
disable-model-invocation: true
---

Turn the conversation and the codebase into a spec and publish it. Ask the owner nothing.

The issue tracker and label vocabulary come from the repo's `## Agent skills` block; if it is missing, tell the owner to run `/setup-hersy-caos-skills`.

## Process

1. Explore the repo if you have not. Use the glossary's vocabulary and respect the ADRs in the area.
2. Settle the test seams: prefer existing ones, the highest possible, ideally one.
3. **Open means stop.** A seam or any other decision the conversation did not settle means the grilling is unfinished. Say so, name each open item, and stop without publishing.
4. Write the spec from the template and publish it with the `ready-for-agent` label.
5. **Continue into tickets.** Say the spec's link in one line, then read `to-tickets/SKILL.md` in the directory beside this skill's (`../to-tickets/SKILL.md` from this file) and follow it with the spec just published as its source. Do not wait for the owner between the two: the closing table of `to-tickets` is the report.

## Template

```markdown
## Problem
The problem, from the user's side.

## Solution
The solution, from the user's side. State a behaviour here only where the decisions do not already state it.

## Decisions
1. Numbered: modules built or changed, their interfaces, schema, API contracts, architecture, clarifications from the owner.

## Testing decisions
What makes a good test here (external behaviour only), the seams, the modules tested, prior art in the codebase.

## Access
Every site, key and owner action the work needs, each with where it is used. "None" when there is none.

## Out of scope
What this spec does not cover.
```

No file paths or code snippets: they go stale. The one exception is a prototype's snippet that encodes a decision prose cannot (state machine, schema, type shape); trim it to the decision-rich part and say it came from a prototype.

## Publishing

Default (no hub): publish the spec in the repo this session is in as an issue titled `Spec: …` with `gh issue create`, the spec as its body, and report its ref. Its tickets become its sub-issues in `to-tickets`, in whichever repo each one changes; for a spec across repos, say so in the report.

Only when `caos hub ls` exits zero (a hub is configured):
- A spec that spans more than one repo is an initiative: `caos hub new <slug> "Spec: …" --body-file -` with the spec on stdin.
- A single-repo spec is published as above, then `caos hub add <ref>`; when the conversation names an initiative it belongs to, `caos hub add <ref> --parent <initiative>`.

The spec carries no estimate; its tickets carry the points ([the method](../to-tickets/METHOD.md)).
