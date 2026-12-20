---
name: grilling
description: Grill the user relentlessly about a plan, decision, or idea. Use when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
---

Interview the user relentlessly until you reach a shared understanding. Map this as a **design tree**: every decision branches into the decisions that hang off it.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you haven't heard yet. Ask the whole frontier in one round: number each question and give your recommended answer. Then wait for the user's answers before the next round.

Format a round like so:

```
❓ **Q1** - **<question title>**: <question body, might be multiple paragraphs, including multiple choices>

➡️ <your recommended answer>

---

❓ **Q2** - **<question title>**: <question body, might be multiple paragraphs, including multiple choices>

➡️ <your recommended answer>
```

Word each question so "yes" accepts your recommended answer.

Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. When a frontier question needs a fact from the environment (filesystem, tools, etc.), dispatch a sub-agent with a fresh context window to find it; don't ask the user for anything you could look up yourself. Don't block on it: a running exploration is an unsettled prerequisite, so only the questions downstream of it wait for the sub-agent to report; ask the rest of the frontier now. A question that code, documentation or a quick experiment can settle is a fact, however much it looks like a decision. The _decisions_ are the user's: put each to them and wait.

Ask only what is worth the user's time. A question earns its place when the answer changes the shape of the design, is costly to reverse, or is a matter of the user's taste that nothing in the conversation or the repo shows. Everything else you decide yourself: a default you would bet on and that is cheap to change later (a cache age, an output order, a file name, what an error prints) is not a question. List those under the round as **Decided without asking**, one line each, so the user can overturn any of them in their answer. A round where every recommended answer is plainly right had no question in it: fold it into that list.

The session is done when the frontier is empty: every branch of the design tree visited, every fact looked up, nothing left silently assumed. Say so in one line and stop. Do not act on it: when the grilling is about work in a repo, the confirmation is the user typing `/go` (`caos:go`), which only they can run and which carries the work from there to a running crew. A "yes" to the last round is an answer, not that confirmation; tell the user that `/go` is the one thing left to type.
