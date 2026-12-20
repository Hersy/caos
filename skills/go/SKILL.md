---
name: go
description: "After a grilling: the owner's confirmation that it is settled, which runs spec, tickets, evaluation and the work, or the build itself when the work is small. With no grilling: drains the repo's pending tickets, through its crew or, in a GitHub repo only, in the session. Typed by the owner only."
disable-model-invocation: true
---

Two uses, told apart by the conversation. Either way, ask nothing from here to the closing report.

## No design in this conversation: drain

The owner wants this repo's pending tickets worked.

1. Run `caos pending` and print its output. When it exits non-zero, report its message and stop.
2. **A local tracker** (no GitHub remote, and `caos pending` listed a tracker folder): never orchestrate in this session, whatever the size of the queue. Run `caos crew up`, which takes the profile that lists this clone, and stop on one of three outcomes: the crew started, or there was nothing for it to start; no Orca, say the crew needs it; no profile, say which file the command asks for. Report any other refusal in its own words.
3. In a GitHub repo, stop when the output has no runnable ticket. Otherwise start the work by the Starting the work section of `../to-tickets/SKILL.md` (beside this skill's directory), taking the first of its GitHub cases that holds:
   - No Orca (`caos crew status` fails): the session orchestrates, draining up to 13 points of estimates and reporting the rest for the next `/go`.
   - A role of this repo's crew runs (the wrangler is not one): `caos crew up <project>` starts the missing roles that have work; stop.
   - Otherwise `caos crew up <project> --dry-run` shows the roles with work. None: everything waits on the owner; report and stop. Only the orchestrator, this session not compacted and the runnable estimates adding up to 13 or less: the session orchestrates. Anything else: `caos crew up <project>`, then stop.

One repo per `/go`: the one you are in, never a crew for another.

## A grilled design in this conversation: build it

Typing this is the owner's confirmation that the conversation reached a shared understanding.

1. **Open means stop.** A decision the conversation left open means the grilling is unfinished. Name each open item, recommended answer first, and stop.
2. **Size the work.** It is single-session when it stays in one repo and exploring, building and verifying it fits this context window. Everything else is ticketed.
3. **Ticketed**: read `to-spec/SKILL.md` in the directory beside this skill's (`../to-spec/SKILL.md` from this file) and follow it to its end. It publishes the spec, continues into `to-tickets`, passes the evaluator and starts the work.
4. **Single-session**: state the steps in three lines and build now. Call the Skill tool for "tdd" when the repo has a test harness, then for "code-review" on the diff, and commit by the repo's rules. Report what changed and how it was verified.
