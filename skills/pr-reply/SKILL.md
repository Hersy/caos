---
name: pr-reply
description: "Use when the user wants a reply drafted to a review comment on their own pull request: a rebuttal or an answer, with the command to post it. Posts nothing."
---

Draft the user's reply to review comments on their own pull request. It posts nothing: a reply is a message to another person in the user's name, and sending it is the user's.

## Input

A pull request (the current branch's when none is given) and one or more review comments, or all the unresolved ones. Read the thread and the code it points at through `gh`:

```sh
gh pr view --json number,headRefName,commits
gh api repos/{owner}/{repo}/pulls/{number}/comments
gh api repos/{owner}/{repo}/pulls/{number}/reviews
```

Read the code at the commented lines on the pull request's head, not from memory.

## Kind of reply

Per comment, take the kind the user names, else decide:

- **Rebuttal:** explains, with evidence from the code (file, line, a call site, a test), why the requested change is not made.
- **Answer:** replies to a question, or says what was changed and in which commit (`git log` for the SHA).

## Wording

- The language of the thread.
- Follow the repo's own conventions as the `pr` skill does (its "Repos that are not yours" section): contributing guide first, then the recent merged pull requests.
- Tone is what the user asks for, plain when they don't say. Learn no style and keep none between calls.
- Short, specific, no thanks-padding; one reply per comment.

## Output

Per comment: the draft, then the exact command that would post it as a reply in that thread, in a fenced block:

```sh
gh api -X POST repos/{owner}/{repo}/pulls/{number}/comments/{comment_id}/replies -f body='<draft>'
```

Show these blocks and stop. Do not run them, and do not edit or resolve a comment. State once that the user runs them to send.
