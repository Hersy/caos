WORKERS: ORCA. This project runs agent tickets as Orca workers, not subagents. It replaces the dispatch and cross-repo worktree rules of step 2.
- Dispatch each frontier ticket with `@@CREW@@ worker @@PROJECT@@ <ref>`: it creates the worktree and the tab. No worktree of your own, no subagent for a ticket.
- Keep at most @@WORKERS_MAX@@ running (the cap, WORKERS_MAX in the profile). When one ends, dispatch the next. A launch refused because of the cap is not a failure: wait for a slot.
- Wait for the worker's DONE, FAILED or CHECKIN line, then re-read the ticket on GitHub; the Handoff there is the report. Answer a CHECKIN with one line.
- After review, merge and close, run `@@CREW@@ worker --close @@PROJECT@@ <ref>`.
{{hub}}
- A filler ticket is outside this project, where `@@CREW@@ worker` refuses it: one subagent, by the cross-repo worktree rule of step 2.
{{/hub}}
- Verification and review helpers stay subagents.
