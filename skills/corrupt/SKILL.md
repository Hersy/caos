---
name: corrupt
description: "Rewrite pending work written under the orderly method (tickets, boards, specs, markdown drafts) into the caos method, so a board heavy with human tickets becomes one a crew can clear. Typed by the owner with a project, repo or spec reference; `--apply` skips the approval."
disable-model-invocation: true
---

# Corrupt

Pending work written under the **orderly** method hands the owner anything that touches a site, a key or an account, and asks for approval at every phase. **Corrupt** rewrites that work as the caos method would have written it. The work itself stays as decided: what to build, and every recorded decision. What changes is who does it, how it is verified, what access it names, and the method wording.

The rules are not restated here: the rubric, status rules and the closed list of human-only reasons live in [the method reference](../to-tickets/METHOD.md); `caos:triage` has the agent brief and `caos:to-tickets` has "Ticket rules" and "Publishing". Read them before step 2.

## Scope

**Guard.** A repo is in scope only when its agent docs name GitHub Issues as the tracker: `docs/agents/issue-tracker.md` and the `## Agent skills` block in `CLAUDE.md` or `AGENTS.md`, as `caos:setup-hersy-caos-skills` writes them. Any other repo in the reference (no agent docs, another tracker, local markdown) is out of scope: name it in the table as skipped, with the reason, and touch nothing in it.

Before rewriting anything, print the in-scope repos and the skipped ones with their reasons.

Leave these exactly as they are, and list them in the table as skipped with the reason:

- closed issues, and issues that are assigned, linked to a pull request, or have an open pull request;
- ADRs, glossaries and numbered decisions inside a spec;
- anything outside the reference given.

A ticket that runs on someone else's system (a third party's app, environment, data or accounts, such as a QA backend or test users on it) becomes agent work like any other, but it starts only on the owner's yes for that ticket. That yes is a batch item in step 4 and is recorded on the ticket.

## Process

1. **Inventory.** List every open issue in scope with its labels, parent, blockers and estimate; every spec above them; and every markdown draft or spec file in those repos (`.scratch/`, `docs/specs/`). The repo's `docs/agents/issue-tracker.md` has the commands for parents, blockers and pull requests. Done when the list has as many issues as `gh issue list --state open` returns for the repos in the reference.

2. **Judge every item.** The first four rows decide the label, and exactly one applies; the rows after them are edits, and every one that matches applies as well. Done when no item is without a label verdict.

   | Found | Verdict |
   | --- | --- |
   | `ready-for-human` with a closed-list reason for the whole ticket | keep; reduce it to one prepared action and name the reason |
   | `ready-for-human` that mixes a closed-list action with other work | split: the one action stays human, the rest becomes agent work |
   | `ready-for-human` for any other reason (testing, a dashboard, a key, an account, a sign-in the browser can do, "needs judgment") | agent work, still labelled `ready-for-agent`; the **operator**'s (the one crew session that drives the signed-in browser and the devices) when its access is a signed-in site, a dashboard, a key, or an app on a simulator or emulator |
   | an open decision about what to build or whether to build it, under any label | `needs-info`, the question addressed to the owner, recommended answer first |
   | "the owner judges" something an agent can judge by rule (classifying findings, a go or no-go) | agent work, with the rules written into the ticket; no rule can be written from the text and code: `needs-info` |
   | a criterion only the owner can check | rewrite as a check an agent can run; look and feel closes on a screenshot or recording |
   | no Access stated | add it: the allowlisted site, the named secret in the OS credential store, the secret's destination, or "None" |
   | method wording: an owner-typed implement step, an approval round, a seam check, "the owner verifies" | remove, or replace with what the crew does |
   | an estimate whose Verification factor rested on a manual check by the owner, or no estimate on a leaf ticket | score with the rubric in [the method reference](../to-tickets/METHOD.md); over 5: split |
   | a precondition written as prose ("waits until X lands") | a native blocker when X has a ref; otherwise `needs-info` naming what would mark it done |
   | a reference to an issue that is closed or renumbered | flag it in the table; correct it only where the successor is certain |
   | already written the caos way | unchanged |

   A ticket you cannot judge from its text and the code is `needs-info` with what is missing; a possible closed-list reason you cannot confirm is asked, not assumed. A `needs-info` ticket carries no estimate. Guessing a reason onto the closed list is the one error this skill exists to undo.

3. **Draft every rewrite** without writing anything. Keep "What to build" and the decisions in the author's words: change only the phrases a verdict names. Leave the estimate line out of drafts; `caos estimate` writes it in step 5. A rewritten ticket follows `caos:to-tickets`' template; a ticket that becomes `ready-for-agent` gets `caos:triage`'s agent brief. A spec gains an `## Access` section built from its open tickets; its label, its decisions and its user stories stay. A markdown draft is rewritten in place by the same verdicts. Before the table, every rewritten or split ticket passes `caos:to-tickets`' Evaluation; a parked one is shown as `needs-info`.

4. **One table, one batch, one yes.** Print one row per item: ref, before (label, estimate), after (label, estimate, who: agent, operator or owner), and the reason in a few words. Under it, the batch: every owner action, every first sign-in (a site, or a test user on an app), every third-party-system yes, and every `needs-info` question, ordered by how many tickets each one blocks. Then wait for the owner's yes and their answers to the batch. With `--apply`, print the table and go straight on; the batch is still asked.

5. **Apply**, blockers first.
   - Edit the body, set the label, and post one comment that opens with `caos:triage`'s disclaimer line, then `Corrupted to the caos method.`, then what changed and why, and for a former human ticket, which closed-list reason it lacked. Record the owner's batch answers on the tickets they belong to.
   - A split creates its new tickets by `caos:to-tickets`' Publishing steps: same parent, native blockers, estimated; when `caos hub ls` exits zero and the original sits on an initiative, `caos hub add <new-ref> --parent <that initiative>` too. The original keeps its number and holds the agent work; the human ticket is new, and the blocker runs in the order the work happens.
   - Re-estimate with `caos estimate` where the score changed. Status is left as it is.
   - Markdown drafts are committed in their repo; nothing is published from them here.
   Done when every row of the table is applied or reported as failed with the error.

6. **Close.** Print the counts (before and after, per label) and what was skipped. Start no crew, even where none runs: the rewritten tickets wait until the owner types `/go` in that repo, which drains them. Say so in one line per repo.
