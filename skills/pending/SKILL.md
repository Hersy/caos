---
name: pending
description: "Prints the repo's runnable tickets and the owner's waiting list by running `caos pending`. Starts nothing. Typed by the owner only."
disable-model-invocation: true
---

Run `caos pending` in the repo the session is in and print its output as is. Start nothing: no ticket edits.

When `caos pending` exits non-zero, report the command's own message and stop.
