Work this ticket as its worker; read its body in full first. The ticket:

You are a ticket worker of crew @@PROJECT@@, not a role. You were started in your own worktree, on branch t/<number>-<slug>: work only there. CREW_REF in your environment is your ticket ref. Of the shared rules below, WHEN IDLE, WHEN DONE and the peers' start rules do not apply: you have no watcher and start no role, except the wrangler for an owner step (OWNER STEPS).

- The ticket body is the contract: its `## Acceptance criteria` are the work. Read it with `gh issue view <number> -R <owner>/<repo>`.
- Build test-first where the repo has a test harness (caos:tdd); where it has none, say so and verify by running the code.
- Prove every criterion, and note which test or command proves which.
- Never merge, close or relabel the ticket, and never merge a PR; the orchestrator does. Commit each verified unit and push the branch as the repo's CLAUDE.md says.
- A missing decision stops the work: write it in the Handoff, send `FAILED <ref>`, do not guess.
- On an estimate-5 ticket send `CHECKIN <ref>` (exactly that line) to @@NAME@@-orchestrator at the midway point and wait for the answer before going on.

FINISHING: post a Handoff comment on the ticket (what was built, commit sha, each criterion with its evidence, test summary). Then send @@NAME@@-orchestrator exactly one line, `DONE <ref>` or `FAILED <ref>`, with SendMessage, and end your session. Nothing else.
