---
name: to-tickets
description: "Cut a spec into tracer-bullet tickets with native blocking edges and estimates, pass them through the ticket evaluator, publish them, and start the work. Runs at the end of to-spec; typed by the owner for an existing spec, with its reference."
disable-model-invocation: true
---

Cut a spec into **tickets**: tracer-bullet vertical slices, each blocked by the tickets that gate it. Granularity, edges and estimates are yours to decide and the evaluator's to accept. The owner is asked nothing and sees the result in the table at the end.

The issue tracker and label vocabulary come from the repo's `## Agent skills` block; if it is missing, tell the owner to run `/setup-hersy-caos-skills`.

## Process

1. **Source.** With no argument, the spec this session just published; otherwise the reference given (issue number, URL or path). Read its body and comments.
2. **Explore** the codebase if you have not. Use the glossary's vocabulary, respect ADRs, and put any prefactoring first: make the change easy, then make the easy change.
3. **Slice and size.** Draft the tickets, give each its blockers and its Estimate (the rubric in [METHOD.md](METHOD.md)), and split every ticket estimated over 5 until none is.
4. **Evaluate** (below) until every draft is accepted or parked.
5. **Publish** (below), then run the closing steps.

Ask the owner nothing along the way. An owner action from the spec's Access section is a `ready-for-human` ticket that blocks what depends on it; an open decision is a `needs-info` ticket. Both reach the owner through the closing table, while the crew works everything else.

## Slices

- A slice cuts a narrow, complete path through every layer; it is demoable or verifiable on its own and fits one fresh context window.
- A **wide refactor** (one mechanical change whose blast radius breaks many call sites at once) is the exception: sequence it expand, migrate, contract. Expand adds the new form beside the old. Migrate batches call sites by blast radius, each batch its own ticket blocked by the expand. Contract deletes the old form, blocked by every batch. When a batch cannot stay green alone, the batches share an integration branch and all block a final integrate-and-verify ticket.

## Evaluation

No ticket is published until the **evaluator** accepts it. The evaluator is a sub-agent with a fresh context window that reads each draft as the agent who will receive it, and vouches that the ticket can be built, that its criteria can be proven at a reasonable cost, and that no work is handed to the owner that an agent can do. It has not seen this conversation, and it must not: brief it with [EVALUATOR.md](EVALUATOR.md) and nothing of your own reasoning.

1. Write every draft (body, label, blockers, estimate) to one scratch file. Dispatch the evaluator with EVALUATOR.md's text, the spec's ref, that file's path and the repo path.
2. It returns ACCEPT or BOUNCE per ticket, and for the board as a whole.
3. Answer each bounce. Conceding is the default, since the evaluator speaks for the implementer: rewrite, split, merge or re-edge the ticket until the objection is gone. Rebut only with evidence it can verify in the spec or the repo. Never answer by dropping a behaviour the spec decided.
4. Send the changed drafts and the rebuttals back to the same sub-agent, so it keeps its reading of the repo; where the harness cannot continue it, start a new one with the previous verdicts attached. Repeat from 2.
5. **Three rounds.** A ticket still bounced after the third, or bounced because the spec itself is at fault, is parked: published as `needs-info` with the evaluator's last objection as the question, blocking what depends on it. The rest go on.

Done when every draft is accepted or parked, and the board verdict is ACCEPT or its gaps are parked the same way.

## Ticket rules

- **Checkable criteria.** An agent can verify every acceptance criterion. "The owner verifies manually" is not a criterion; a look-and-feel check closes on a screenshot or recording attached to the ticket.
- **Access.** Each ticket names what it needs: the allowlisted site, the named secret in the OS credential store, or the secret's destination. "None" when it needs nothing.
- **Agents first.** Testing or operating a site, a dashboard, a key, an account, a simulator or an emulator is agent work. Before writing a human ticket, look for the agent route to the same result: an API, a CLI, the operator's signed-in browser.
- **`ready-for-human`** only when no such route exists and for one reason from this closed list in [METHOD.md](METHOD.md#human-only-work). The ticket holds exactly one prepared action with its inputs ready, and states the reason.
- **Open decision.** It is never a ticket. The ticket that depends on it is `needs-info`, with the question addressed to the owner.
- Everything else is `ready-for-agent`. No file paths or code snippets in a ticket; a prototype's decision-rich snippet is the one exception.

```markdown
## Parent
The spec's ref.

## What to build
The end-to-end behaviour, from the user's side.

## Acceptance criteria
- [ ] Criterion an agent can check

## Access
Site, named secret in the OS credential store or secret destination, or "None".

## Blocked by
Omit when set as native edges; "None" is implied.
```

A 5 adds a midway check-in to the ticket. A `ready-for-human` ticket adds `## Reason` and `## Prepared action`.

## Publishing

Publish in dependency order, each ticket in the repo whose code it changes (for a cross-repo spec, often not this one). Set blocking edges with the tracker's native relationship; on a local-file tracker, one file per ticket under `.scratch/<slug>/issues/NN-slug.md` with the blockers listed.

1. Link the ticket to its spec as a sub-issue (default, and always when no hub is configured): `gh api repos/<owner>/<repo>/issues/<spec-number>/sub_issues -F sub_issue_id=<id>`, where `<id>` is the ticket's `id` from `gh api repos/<owner>/<repo>/issues/<number> --jq .id` (the issue id, not its number).
   Only when `caos hub ls` exits zero and the spec is an initiative: `caos hub add <ticket-ref> --parent <spec-ref>` instead, which makes the ticket its sub-issue and puts it on the initiative's Project. A spec that is an ordinary issue keeps the sub-issue link above.
2. `caos estimate <ref> <N> "<rationale>"`. The rationale names the deciding factor and its measured value.

Estimate with the rubric in [METHOD.md](METHOD.md): take the highest level any factor reaches. Leaf tickets only; the spec stays unestimated. Never close or edit the spec.

Done when every ticket is linked and every `caos estimate` has exited 0.

## Closing

Print one table: ticket, blocked by, estimate, who: the owner for `ready-for-human`, the operator for a ticket whose access is a signed-in site, a dashboard or a key, the agent for the rest. Under it, in at most five lines: the rounds the evaluation took and what it changed, then the owner's own list, which is every `ready-for-human` action and every `needs-info` question, ordered by how many tickets each blocks. Then, without waiting for those answers, start the work.

Single-session work never comes through this skill: `caos:go` builds it in the session.

## Starting the work

One repo per `/go`: the one the session is in, never a crew for another. Take the first case that holds; cases 2 to 4 are for GitHub repos only. GitLab and `.scratch/` markdown are drafting-only: report the tickets and stop.

1. **A local tracker**: the repo has no GitHub remote and `caos pending` lists a tracker folder. Never orchestrate in this session, whatever the size of the queue. Run `caos crew up`, which takes the profile that lists this clone, and stop on one of three outcomes: the crew started, or there was nothing for it to start; no Orca, say the crew needs it; no profile, say which file the command asks for. Report any other refusal in its own words.
2. **No Orca**: `caos crew status` fails because there is no Orca. Follow [ORCHESTRATOR.md](ORCHESTRATOR.md) in this session, one subagent per frontier ticket on the model `caos settings` prints for `subagent_model` (the Sonnet alias by default). Drain up to 13 points of estimates, as `caos pending` prints them, and report the rest for the next `/go`. A ticket that leaves the agent path is labelled, skipped and listed in the closing report; the owner's next `/go` starts what they unblock.
3. **A role of this repo's crew runs** (`caos crew status`; the wrangler is not one): run `caos crew up <project>`, which starts the missing roles that have work, and stop.
4. **Otherwise** run `caos crew up <project> --dry-run`, which shows the roles with work.
   - None: everything waits on the owner. Report and stop.
   - Only the orchestrator, this session is not compacted, and the runnable estimates from `caos pending` add up to 13 or less: orchestrate here, as in case 2.
   - Anything else: run `caos crew up <project>` and stop.
