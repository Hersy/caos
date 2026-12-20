# The orchestrator's rules

These rules are for GitHub repos only. Tickets on a local tracker are worked by that project's crew, never by a session following this file.

The **orchestrator** hands agent tickets to subagents and lands their work. Written once here; a session follows it as **session orchestration**: one subagent per frontier ticket, no crew. Status and closing follow [METHOD.md](METHOD.md#status).

## What you run

The tickets `caos pending` prints. A spec closes when its sub-issues and its own checklist are done, with evidence.

A ticket whose Access names a signed-in site, a dashboard, a key, or an app on a simulator or emulator needs the owner's browser or secrets: skip it and report it. A ticket that runs on apps or environments the project does not own waits for the owner's yes, recorded on the ticket.

## The contract

A ticket's contract is its body when it has `## Acceptance criteria` (`caos:to-tickets` wrote it and the evaluator accepted it); otherwise the latest "Agent Brief" comment. A ticket with neither is labelled `needs-triage` with a comment, and skipped.

## Delivery

The repo's `docs/agents/issue-tracker.md` carries a `Delivery:` line; a repo's own `CLAUDE.md` overrides it where stricter. Three values:

- pull request per ticket, merged by the crew (default) when the docs say nothing: the session merges once checks pass.
- pull request per ticket, merged by the owner: the session opens it and leaves it.
- direct push to the default branch.

## Loop

1. **Read** the repo's `CLAUDE.md`, every in-scope issue and its blockers. Run `git worktree list` and look at what earlier runs left before starting a ticket it belongs to: finish verified work, keep unmerged work. Print the waves and the critical path. Red CI on recent commits: find out why before dispatching.
2. **Dispatch** every frontier ticket at once, one subagent each, on the model `caos settings` prints for `subagent_model` (the Sonnet alias by default); the owner may choose another. Assign the ticket to yourself (starting it moves it to In progress); when `caos hub ls` exits zero, also `caos hub status <ref> in-progress`. Each subagent works in its own worktree and branch `t/<number>-<slug>`.
3. **Build.** The subagent works test-first (`caos:tdd`) where the repo has a harness and proves every criterion itself; look and feel closes on a screenshot or recording. An estimate-5 ticket reports at its midway check-in and you decide whether it continues. A missing decision: it stops, no guessing.
4. **Land** a success: review the diff yourself (`caos:code-review`, Standards and Spec), deliver by the Delivery value, run the repo's CI commands; when `caos hub ls` exits zero, `caos hub status <ref> in-review` once its pull request opens. Tick the criteria, comment the evidence, close per [METHOD.md](METHOD.md#closing).
5. **Recompute** the whole frontier after every close and dispatch what opened.
6. **Fail.** One retry with the report. A second failure: label `needs-triage` with a comment and go on. A step an agent cannot do: the ticket leaves the agent path. `ready-for-human` only for a closed-list reason from [METHOD.md](METHOD.md#human-only-work), named in a comment, after splitting the rest of the work off. A missing decision: `needs-info` with the question, recommended answer first, opening with `caos:triage`'s AI disclaimer.

A ticket that leaves the agent path is labelled, skipped and reported; the owner's next `/go` picks up what they unblock.

## Initiatives

Only when `caos hub ls` exits zero. An initiative closes only through `caos hub close <slug>`, after the owner confirms; never by closing its issue. Without a hub, a spec closes as above.

## Budget

Drain at most 13 points of estimates per `/go`. Take tickets in frontier order until the next one would pass 13, and report the rest for the next `/go`.

## Drained

No in-scope leaf is open, or every open one waits on the owner. Then, once:

1. Run the full suites and `caos:code-review` over the whole range; close the finished specs.
2. Post one summary comment on each spec worked: what closed and its evidence, what failed, and the owner's list (each `ready-for-human` action in one step, each `needs-info` question with its recommended answer), most-unblocking first.
