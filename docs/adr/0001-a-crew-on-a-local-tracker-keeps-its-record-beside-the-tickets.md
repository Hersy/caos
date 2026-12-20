# A crew on a local tracker keeps its record beside the tickets and leaves status to the tracker's command

A crew also runs where tickets are files in a folder that other tooling keeps and may publish or overwrite. So a crew never edits a ticket's body: handoffs, evidence, questions and answers go in a log file per ticket beside it, and a status changes only through the command the owner configures. The crew ends at a posted pull request, and a ticket waits until its blocker is merged.

## Considered Options

- Keep local trackers at listing and counting: rejected, because `/go` then finds work it cannot do.
- Write the record into the ticket body: rejected, because the tracker's tooling publishes the body and can overwrite it.
- Let the crew edit the status field itself: kept only as the fallback when no command is configured, because it bypasses the workflow the tooling enforces.
- Stack a ticket on its blocker's open pull request: rejected, because a requested change would have to be carried through every branch above it.
- One wrangler for every project: rejected, because it would read one account's tickets from another account's session. Each configuration directory has its own.
