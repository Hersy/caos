# The method: estimates, status, closing, human-only work

Shared by `to-spec`, `to-tickets`, its evaluator and `triage`. Read the section you need.

## Estimation rubric

Estimates come only from facts an agent can check, so two agents reach the same number. Score each factor, take the **highest** level any factor reaches, and record it with `caos estimate <ref> <N> "<rationale>"`. The rationale names the deciding factor and its measured value. Only leaf issues are estimated: an issue with sub-issues (a spec) carries no estimate, since its tickets' points would count twice.

| Factor | 1 | 2 | 3 | 5 | 8 |
| --- | --- | --- | --- | --- | --- |
| **Blast radius**: direct dependents, summed over the symbols the change edits, counted by grep (call sites of each symbol), or with a code-graph tool when the repo has one. The rationale names the source. | ≤ 3 | ≤ 10 | ≤ 30 | ≤ 100 | more |
| **Unknowns**: questions the ticket leaves for the implementer | none | one, answered by reading | several, answered by reading | one needing an experiment or external behavior | an open design question |
| **Verification** | existing tests or one command | new tests at an existing seam, or a scripted check | a new test seam, or a browser-driven check with a screenshot or recording as evidence | manual checks across tools, devices or a live external system (GitHub writes, CI dispatch) | cannot be verified within one session |
| **Repos touched** | 1 | | 2 | 3 | 4 or more |

What the number means:

- **1-3** fits one session or one crew worker.
- **5** fits one session with a midway check-in: the agent stops at a stated point and reports before continuing.
- **8** must be split before it is labelled `ready-for-agent`. An 8 is a signal, not a size to schedule. An "open design question" goes back to grilling, not into a ticket.

Example rationale: `3. Blast radius 14 (grep: parse_ref callers); verification via the stub-gh test seam; one repo.`

An issue gets `ready-for-agent` only with an estimate of 5 or less.

## Status

Status is read from the issue itself; no Project is involved.

- **Todo**: the issue is open and unassigned.
- **In progress**: the issue is assigned. The agent that starts it assigns it to itself.
- **In review**: a pull request is linked to it. A direct push to the default branch skips this.
- **Done**: the issue is closed.

Only when `caos hub ls` exits zero, an issue on an initiative's Project also carries its Status there, set with `caos hub status <ref> <todo|in-progress|in-review|done>`; without a hub no Project is involved.

## Closing

An agent closes an issue without asking, once it has verified the work.

- **A leaf ticket** closes through a closing pull request (`Closes #N` in the pull request or commit). A ticket with no commit of its own (owner steps on a closed-list ticket, verification, a settings change) closes with `gh issue close` once every acceptance criterion holds: tick the boxes, comment the evidence (commands and their output, no secrets), then close.
- **A spec** closes once every sub-issue is closed and its own checklist holds, with the same evidence comment.
- **An initiative** (only when `caos hub ls` exits zero) closes only through `caos hub close <slug>`, after the owner confirms; the catch-all initiative never closes.

A ticket with a criterion that cannot be verified stays open, with a comment naming what is missing.

## Human-only work

`ready-for-human` holds exactly one action from this closed list, named in the ticket, and only when no agent route (an API, a CLI, the operator's signed-in browser, a simulator) reaches the same result:

1. Spending money or changing a paid plan.
2. Deleting what cannot be restored and has no backup.
3. Sending a message to another person as the owner.
4. An app build or ship.
5. A sign-in bound to the owner's device (a second-factor code, a passkey, Touch ID).

Nothing else qualifies. Testing or operating a website, dashboard, key or account is agent work. An open decision is `needs-info`, never `ready-for-human`.
