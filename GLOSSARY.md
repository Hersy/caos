# caos

The engineering method this plugin carries: a design is grilled, confirmed, turned into tickets and built by agents. These are the words the skills and commands share.

## Language

### People and sessions

**Owner**:
The person who runs the session and whose decisions the method waits on.
_Avoid_: User, human, maintainer

**Crew**:
A set of role sessions working one project's tickets at the same time, each in its own terminal.
_Avoid_: Team, swarm, agents

**Role**:
One session's job within a crew: orchestrator, operator, unlocker, planner or wrangler.
_Avoid_: Agent type

**Worker**:
The session that runs one ticket in its own worktree.

**Orchestrator**:
The role that hands agent tickets to workers, or to subagents where a profile says so, and lands their work.

**Operator**:
The role that does what needs the signed-in browser, a dashboard or a named secret.

**Second operator**:
An optional operator on its own Claude Code configuration directory that works only the tickets carrying one label.

**Unlocker**:
The role that triages tickets and answers the questions blocking them.

**Planner**:
The role that turns the next spec in the queue into tickets.

**Wrangler**:
The role that brings questions and owner steps to the owner and records the answers, for every project on one configuration directory.

**Session orchestration**:
One session doing the orchestrator's job itself, with subagents and no crew.
_Avoid_: Light mode, solo crew

### Work

**Owner step**:
The one action on a ticket only the owner can take, written as a comment: the action, how long it takes, what to reply.

**Spec**:
An issue that states one buildable design and parents the tickets that build it.
_Avoid_: PRD, epic, plan

**Ticket**:
A leaf issue one agent can finish and prove in one session.
_Avoid_: Task, story, card

**Estimate**:
A ticket's size, one of 1, 2, 3, 5 or 8, scored from checkable facts and recorded on the issue itself.
_Avoid_: Points, story points, size

**Runnable**:
A ticket an agent may start now: marked ready for an agent, with no open blocker, no assignee, no linked pull request and no sub-issues.
_Avoid_: Ready, available, unblocked

**Frontier**:
The runnable tickets at this moment; it moves outward as blockers close.

**Waiting list**:
The tickets that wait on the owner: a decision, or an action only they can take.
_Avoid_: Backlog, inbox

**Drain**:
To work a repo's runnable tickets until none is left.

**Local tracker**:
A folder of ticket files, kept by tooling of its own, that holds a repo's tickets in place of GitHub.
_Avoid_: Markdown tracker, docs repo

**Ticket log**:
The file beside a local tracker's ticket that holds its briefs, handoffs, evidence, questions and answers.
_Avoid_: Comments, notes

### Across repos

**Project**:
What a crew is scoped to: one repo by default, or the repos a profile names.
_Avoid_: Workspace

**Profile**:
The owner's description of a project, required when it spans repos or uses a local tracker: its repos, its initiative and any extra rules per role.

**Hub**:
An optional repo of the owner's that holds initiatives spanning several repos. Without one, every spec lives in the repo it changes.
_Avoid_: Tracker, board

**Initiative**:
A hub issue that parents the specs of one cross-repo effort.
_Avoid_: Epic, milestone

**Delivery**:
A repo's rule for how finished ticket work lands: a pull request the crew merges, a pull request the owner merges, or a direct push.
