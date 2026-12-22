# caos

Claude Code skills for an engineering method: grilling, specs, tickets, triage, TDD and review. Every skill under `skills/` is plain text, edited directly; a small `caos` command (`bin/caos`) adds `pending`, `estimate`, `settings` and `hub`. The repo is a plugin and its own marketplace.

`Hersy/caos` is the public copy: the work happens in a private repo, and each commit here is one published state of its files.

## Install

```
/plugin marketplace add Hersy/caos
/plugin install caos@caos
```

Skills are invoked as `caos:<name>`.

## Prerequisites

- Claude Code.
- `git`, and `gh` 2.94 or newer, authenticated (`gh auth status`).
- `python3` 3.9 or newer (the `caos` command).

`/caos:setup-hersy-caos-skills` checks all three and names what is missing.

## First run

1. In a repo, run `/caos:setup-hersy-caos-skills` once. It picks the issue tracker, creates the five triage labels where absent and writes `docs/agents/*` plus an `## Agent skills` block in `CLAUDE.md`.
2. Describe what you want built and let the grilling (`caos:grilling`) settle it, one question at a time.
3. Type `/go`. It writes the spec, cuts tickets, has each one evaluated, publishes the accepted ones and starts the work. With no grilling in the conversation, `/go` drains the repo's runnable tickets instead (see [Trackers](#trackers) for where that works); `/caos:pending` lists them.

## Trackers

| Tracker | Specs and tickets | `caos pending`, estimates | `/go` drain |
|---|---|---|---|
| GitHub Issues (`gh`) | yes | yes | yes: in the session, or through the crew |
| GitLab (`glab`) | drafting only | no | no |
| Local markdown (`.scratch/`) | drafting only | no | no |
| Local tracker folder (`tracker_dir_command`) | no (written by the tracker's own tooling) | yes, and `caos claim`, `caos ticket set`, `log` and `show` | through the crew only: needs Orca and a [profile](#a-profile-for-a-local-tracker), and says which is missing |

### Changing a local ticket's status

`caos ticket set <ref> <status>` changes the status of one ticket of the current repo's tracker folder; `caos claim <ref>` sets `in-progress` the same way, after checking that the ticket is `ready-for-agent` and not blocked. A ref is `<folder>/<number>` (`demo-app/074`, `_shared/012`, leading zeros optional), a bare number or the ticket's key; a `_shared` ticket counts only when its `repo:` names this repo. The change goes through `tracker_status_command` when that is set (see [Settings](#settings)). Writes by `caos` to one tracker repo wait for each other, and `caos` never pushes it.

### A local ticket's log and estimate

```
caos ticket log <ref> <kind>                 # append stdin to the ticket's log; commits only the log file
caos ticket show <ref>                       # the ticket file, then its log
caos estimate <ref> <1|2|3|5|8> "<rationale>"
```

The log keeps handoffs, evidence, questions and answers out of the ticket file, which the tracker's own tooling may publish or overwrite. It is `log/<ticket file name>` beside the ticket (a `_shared` ticket's is under `_shared/log/`), created on the first entry. An entry opens with `## <UTC time> <kind> <writer>`; the writer is the session's `CREW_ROLE`, or `owner` outside a crew. Kinds: `brief`, `handoff`, `evidence`, `question`, `owner-step`, `reply`, `note`. Files under `log/` are never listed as tickets.

On a local ref, `caos estimate` writes `estimate` in the file's frontmatter and the rationale as a `note` in the log, in one commit, and leaves the body alone. `caos pending` shows that field, or the `**Estimate:**` line in the body where there is none. In a repo with a github.com remote a bare number is the GitHub issue.

## Session orchestration

In a GitHub repo, `/go` can work the tickets inside your Claude Code session: one subagent per runnable ticket (on the `subagent_model` setting, `sonnet` by default), each in its own worktree and branch, up to 13 points of estimates per `/go`, the rest left for the next one. This needs nothing beyond the prerequisites above: no extra command, daemon or service. A local tracker is never worked this way. The delivery rule per repo (pull request merged by the session, pull request merged by you, or direct push) is set at setup.

## Upstream and licence

The method skills began as a copy of [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, see `upstream/LICENSE`). `upstream/upstream.json` records the repo, the tag and commit the copy was taken at (`tag`, `commit`: the origin, kept for the licence note) and a separate `reviewed` commit: upstream's state up to which changes have been read against this repo's text, ported or skipped. A weekly job reports what changed upstream since the reviewed commit (the origin commit while there is none), for the skills this repo carries; `upstream/names` maps the upstream names that differ here. Changes are ported by hand under the standing rule in `docs/agents/upstream-rule.md`. It is a reference only: nothing syncs from it. This repo is MIT-licensed too, see `LICENSE`.

## Check

`scripts/check` fails when a skill's frontmatter does not parse (name and description present, name equal to its directory), when a file or a file name matches `.github/private-terms` (a list kept out of the public copy, where this check is skipped), when `brief`, `ingest`, `implement`, `implement-spec` or the brief gate exist, when `to-tickets` has no evaluator brief or no Starting the work section naming `caos crew up`, its `--dry-run` and the no-Orca fallback that orchestrates in the session, when `go`'s drain does not state the same cases, when `to-spec` does not continue into `to-tickets`, when `go` is not owner-typed, when `corrupt` or `pending` starts a crew, when `pr-reply` does not state that it posts nothing, is owner-typed only or names a posting command outside its draft block, or when a file under `skills/` names the author's account, a home-directory path, `initiative`, `repo-context`, `agent-setup`, `tickets-to-github`, a bare `pending` or `crew` command, or another plugin's skills. `tests/check.sh` tests it, and `scripts/publish` too where `gitleaks` is installed; CI runs both (`.github/workflows/checks.yml`).

## Settings

`caos` reads user-level settings from `~/.config/caos/settings` (override the path with `CAOS_CONFIG`): plain `key = value` lines, `#` comments. `caos settings` prints every key with its effective value and warns on stderr about keys it does not know. Every key has a default that needs no file.

- `hub`: the `owner/repo` that holds the cross-repo initiatives. Default: unset, which means no hub; `caos hub` then says so and exits non-zero. The owner may be a user or an organisation.
- `hub_dir`: path of the local clone of the hub repo. `caos hub backup` writes to its `backup` directory by default and `caos hub close` commits and pushes the backup there. Default: unset; those commands then say to set it and exit non-zero (`backup --out <dir>` needs no clone).
- `subagent_model`: the model alias `/go` dispatches each ticket subagent on. Default: `sonnet`.
- `role_modes`: comma-separated `role:mode` pairs (roles: `orchestrator`, `operator`, `unlocker`, `planner`, `wrangler`, and `operator-<name>` with `second_operator` set), the Claude Code permission mode `caos crew up` passes to that role, for example `orchestrator:bypassPermissions`. Default: unset, which passes no permission-mode flag.
- `role_models`: comma-separated `role:model` pairs, the model `caos crew up` gives that role. Default: unset, which means the `opus` alias for every role.
- `never_here`: comma-separated entries naming where the crew must never run: a path (starts with `/` or `~`; a repo whose clone is inside it is refused) or a repo owner (anything else). Default: unset, nothing is barred.
- `worker_model`: the model alias `caos crew worker` starts each ticket worker on. Default: `sonnet`.
- `wrangler_status`: the label of an Orca workspace status (a board column). When set, `caos crew wrangler-sync` moves the wrangler's workspace there while something waits on the owner, and to `todo` when nothing does. Default: unset, the column is never touched.
- `wrangler_opening`: text put in front of the wrangler's opening line, for example a skill call. Default: unset.
- `claude_config_dir`: a Claude Code configuration directory; `caos crew up` and `crew worker` prefix `CLAUDE_CONFIG_DIR=<value>` to every session's launch line; a local profile's `CONFIG_DIR` wins over it. Orca terminals inherit Orca's environment, not the shell that ran `crew up`, so exporting the variable around `crew up` does not reach the sessions. Default: unset, sessions use the default configuration. Leave it unset for `~/.claude`: Claude Code keeps a separate login for a directory named in `CLAUDE_CONFIG_DIR`, even that one.
- `second_operator`: `<name>:<label>` or `<name>:<label>:<config dir>`, for example `acme:client:~/.claude-acme`. Adds the role `operator-<name>`, a second operator that works only the tickets carrying the label. With a directory (absolute or under `~/`; it wins over `claude_config_dir`) its session runs on that Claude Code configuration; without one, on the crew's. A session on another directory than its folder's default cannot be resumed by Orca, which runs a plain `claude --resume`. Any other form is refused. Default: unset, no second operator.
- `browser_accounts`: comma-separated `role:account` pairs, the account an operator must find signed in when it checks its browser, for example `operator:me@example.com, operator-acme:Acme`. With several browsers connected to one Claude account, the operator selects the one whose name in the Claude extension is that text, so name each browser after its account. Default: unset; an operator then checks only that exactly one browser is connected.
- `effort`: the effort level, for example `medium`, passed as `--effort` to every crew session (roles, wrangler, ticket workers) and set on the `crew-doer` subagent. Default: unset, no flag.
- `doer_model`: the model alias of the `crew-doer` subagent. Default: `sonnet`.
- `tracker_dir_command`: a shell command that prints the folder holding a repo's local-markdown tickets; `caos` appends the repo path as its last argument. Where it prints a folder and the repo has no github.com remote, `caos pending`, `caos crew up --dry-run`, `caos claim`, `caos ticket` and `caos estimate` use that folder instead of GitHub (`_shared/*.md` beside it with a matching `repo:` count too). Default: unset, GitHub only.
- `tracker_root`: a directory whose subfolders are local-tracker repo folders (`_`-prefixed ones skipped). `caos pending --all` adds a section per subfolder with runnable or waiting tickets, wherever it runs, GitHub-backed repo included. Default: unset, `--all` reads the parent of the current repo's tracker folder when there is one.
- `tracker_status_command`: a shell command that changes a local ticket's status; `caos ticket set` and `caos claim` run it with the ticket file's path and the status as its last two arguments, and leave the commit to it. When it exits non-zero, or the file does not hold the asked status afterwards, `caos` prints its output, exits non-zero and writes nothing itself. Default: unset, `caos` edits the file and commits only that file.
- `unblocking_statuses`: comma-separated statuses of a local blocker that free the tickets waiting on it, in `caos pending`, `caos claim` and `caos crew up --dry-run`. Setting it replaces the default: `done,wontfix`.
- `pace_command`: a shell command `caos crew filler` runs first; when it exits zero the filler prints nothing and exits 1, when it exits non-zero the filler goes on. Default: unset, the check is skipped.

## Hub

With `hub` set, `caos hub` carries the cross-repo model. An initiative is a hub issue (carrying an `<!-- initiative: <slug> -->` marker) with its own GitHub Project that has a Status field (Todo, In progress, In review, Done) and a numeric Estimate field. Needs `gh` with the `project` scope.

```
caos hub new <slug> "<title>" [--body-file <path|->]
caos hub add <ref> [--parent <ref>]      # no parent: the catch-all initiative `maintenance`, created on first use; a full one (100 sub-issues) drops its oldest closed sub-issues, which stay on its Project
caos hub status <ref> <todo|in-progress|in-review|done>
caos hub ls                              # open initiatives, points done/total, leaf estimates only
caos hub move <ref> --parent <ref|slug>  # the issue and its sub-issues to another initiative, keeping Estimate and Status
caos hub backup [--out <dir>]            # one JSON file per initiative: ref, title, state, Status, Estimate
caos hub close <slug|ref>                # backup, commit and push in `hub_dir`, then close the issue and its Project
```

`caos estimate` also sets the Estimate field when the issue is on a Project.

## Crew prompts

```
caos crew prompt <orchestrator|operator|operator-<name>|unlocker|planner|worker> [project] [--part=open|body] [--pilot]
caos crew prompt <wrangler|wrangler-<name>> [--part=open|body]
caos crew agents                     # the `crew-doer` subagent definition as JSON, with `doer_model` and `effort` applied; the launch line reads it
caos crew state [project|wrangler|wrangler-<name>]   # fingerprint of the open issues: number, labels, update time of needs-info ones (local tracker: see below)
caos crew watch [project|wrangler|wrangler-<name>] <state>   # poll; print `changed: <fingerprint>` and exit 0 when it differs
```

A project is the repo you are in, `owner/repo`, or a profile: `~/.config/caos/projects/<name>.md` (directory: `CAOS_PROJECTS`). Fields before the first heading: `REPOS`, `SHARED`, `INITIATIVE`, `OWNER` (default owner for bare repo names), `DIR`, `WORKERS` (default `orca`, also with no profile: the orchestrator dispatches each ticket through `caos crew worker`; `WORKERS: claude` keeps ticket work in subagents of the orchestrator's session), `WORKERS_MAX` (cap on live workers, default 3). Then `## all` and `## <role>` headings hold extra rules, appended under a heading that says they override. Without a `hub` setting no prompt mentions initiatives, a hub or the filler loop. `CAOS_CREW_POLL` sets the watch interval in seconds (default 120). Templates live in `crew/templates/`; `scripts/check` bans private names there.

### A profile for a local tracker

A profile whose `REPOS` are paths of local clones (starting with `/` or `~`) describes a project on a local tracker. Each clone's tracker folder comes from `tracker_dir_command`. Its fields:

| Field | Meaning | Default |
|---|---|---|
| `REPOS` | paths of the clones, separated by spaces | required |
| `CONFIG_DIR` | Claude Code configuration directory of every session of the crew | setting `claude_config_dir` |
| `BASE` | branch the ticket worktrees start from | the remote's default branch |
| `BRANCH` | pattern of the ticket branches, with `{num}`, `{key}` and `{slug}`; it needs `{num}` or `{key}` | `t/{num}-{slug}` |
| `PR_COMMAND` | command that posts the pull request, run in the ticket's worktree after the review | none: the reviewed branch stays local and its name goes in the ticket's log |
| `COMMIT` | `owner`: the crew never commits; workers stage, the orchestrator reviews the staged diff and `caos crew commit-step <project> <ref>` hands the owner the exact `git commit` through the wrangler | left out: agents commit |
| `WRANGLER` | the wrangler is `wrangler-<name>`; profiles with the same one share it and need the same `CONFIG_DIR` | the project's name |

`DIR`, `WORKERS_MAX` and the rule headings work as above. `WORKERS` does not apply: workers are always Orca workers. `SHARED` and `INITIATIVE` are refused, and so are paths mixed with GitHub repos and a clone with no tracker folder.

In a clone that a profile lists, the crew commands need no project argument. In a clone with a local tracker and no profile they name the file to write and exit non-zero; only `crew up --dry-run` still counts the tickets there. The fingerprint of `state` and `watch` covers each open ticket's status, board status, assignee and blockers, and the last log entry of a `needs-info` or `ready-for-human` ticket. No command on a local project calls `gh`.

With no role named, `crew up` starts the roles that have work:

| Role | Its tickets |
|---|---|
| orchestrator | `ready-for-agent`, unassigned, with no open blocker |
| unlocker | `needs-triage`, no status, and `needs-info` with no log entry or with a `reply` last |
| wrangler | `ready-for-human`, and `needs-info` with a `question` last; `up` starts `wrangler-<name>` |

Every other status, and a board status (`jira_status`) caos does not know, starts nothing. The operator starts only by name; the planner and the second operator are refused. `--dry-run` prints the number of tickets per role, and with a profile also the launch lines.

Before anything starts, each clone must exist, be known to Orca and be off the `never_here` list, its tracker folder must be inside a git repo, `CONFIG_DIR` must exist when set, and no other running crew may share a clone. The check of `CLAUDE.md` and `docs/agents` does not apply.

`caos crew worker <project> <folder>/<number>` (for example `demo-app/074`) fetches, has Orca create the worktree from `BASE` on `origin`, on a branch named by `BRANCH` (an empty `{key}` leaves no doubled separator), records the ref as `branch.<branch>.workitem` in the clone's git config, claims the ticket and opens the tab. A refused claim removes the worktree and branch it just made. A ticket whose recorded worktree still exists gets a new tab there: with no second claim when it is `in-progress`, after a claim when it is `ready-for-agent` again. It refuses a ticket with a live worker, a start beyond `WORKERS_MAX`, and a branch name that is taken. `--close` closes the tab and removes the worktree only when it is clean and the ticket's status is one of `unblocking_statuses`; it always keeps the branch, and says what it kept and why. `--dry-run` prints the Orca calls and changes nothing; it does not go with `--close`.

The templates carry no private rule (no named company, browser, device tool or other plugin's skill); an author adds those in a profile section, for example:

```
## operator
Never open a pull request on a repo outside the project. Verify device behavior with adb, and pages in a signed-in browser only when the ticket names it.
```

## Crew launcher

```
caos crew up [project] [--dry-run] [--pilot] [role...]   # open each missing role as an Orca terminal running a Claude Code session `<project>-<role>`
caos crew down [project] [role...]                       # close the crew's terminals, the orchestrator last and the caller's own after it; with no role named, its worker tabs too
caos crew exit                                           # close the caller's own Orca tab and nothing else: how a role ends itself
caos crew status [project]                               # which roles run, the wrangler too, and each live worker with its ticket ref; outside a repo, every crew session
caos crew up wrangler [--dry-run]                        # the wrangler of the GitHub projects; `wrangler-<name>` for local ones, here and in down and status
caos crew down wrangler                                  # close it; `down <project>` never does
caos crew status wrangler                                # running or down
caos crew wrangler-sync                                  # the waiting list, JSON on stdin, to waiting.json and the wrangler's workspace
caos crew wrangler-overdue <ref>                         # print the item and exit 0 when it has waited an hour, else exit 1
caos crew hook <precompact|resume>                       # session hooks; silent outside a crew session
caos crew worker <project> <ref> [--dry-run]             # one ticket worker in its own Orca worktree and terminal
caos crew worker --close <project> <ref>                 # close its terminal; remove worktree and branch when clean and merged (local tracker: see above)
caos crew filler [project] [--pilot]                     # print and lock the next small maintenance ticket, or exit 1
caos crew filler --release <ref>                         # free a ticket's lock
caos crew pilot --release [project]                      # end the pilot for that crew's sessions
```

`crew exit` reads the tab from `ORCA_TERMINAL_HANDLE`, which Orca sets in each terminal; outside an Orca terminal it says so and exits non-zero.

Orca resumes a session whose tab closed while Claude was still running in it, the next time its workspace is opened. So `crew exit`, `crew down` and `crew worker --close` first press ctrl-C until Claude has exited, which takes a few seconds a tab and cuts off a turn in progress, and then close the tab. A tab whose Claude has not exited after 30 seconds (`CREW_CLOSE_SECONDS`) stays open: `crew down` closes the others, names the ones it left and exits non-zero. A session that closes its own tab ends before the close is done, so a detached process does it. Tabs that `crew down` left open, and a failed close of the caller's own tab, are written to `close.log` in the state directory (`$CAOS_STATE`, default `~/.local/state/caos`).

`crew worker` takes a ref of a repo of the project (`owner/repo#n` or `repo#n`), creates an Orca worktree and branch `t/<n>-<slug>` from the repo's origin default branch, and opens a terminal `<project>-worker-<repo>-<n>` running a Claude Code session on the `worker_model` setting. It refuses a ref outside the project, a ticket that already has a live worker, and a start beyond `WORKERS_MAX` (profile field, default 3; a value that is not a number is refused). `--close` closes the terminal, then removes the worktree and branch only when it has no uncommitted changes and its HEAD is in the origin default branch; otherwise it keeps them and says which.

`crew filler` needs a `hub`; it takes the open leaf tickets of the `maintenance` initiative with an estimate of 3 or less, labelled `ready-for-agent` and not blocked, the ones blocking the most open issues first and the oldest among ties, skips repos a running crew holds or that fail the launcher's preflight, locks the ticket under `$CAOS_STATE` (default `~/.local/state/caos/filler`) and prints it. A lock older than a day whose crew is not running is dropped; `--release` frees one. It prints nothing and exits 1 with no hub, when `pace_command` exits zero, when nothing is eligible, and for a pilot crew (`--pilot`, or `CREW_PILOT` in the session) that has not been released. A repo's delivery rule does not make its tickets ineligible.

`crew up --pilot` starts each role with the pilot rule appended to its prompt (one unit of work, report, wait for the owner's release; a peer cannot lift it) and clears an earlier release of the project. A failed dispatch ends the unit too, and an empty queue does not end a pilot: the session reports and waits. Until the release, `crew down` and `crew exit` refuse in a pilot session (`CREW_PILOT` set): they close nothing, exit non-zero and name the release command. `crew down wrangler`, `crew worker --close` and a terminal without `CREW_PILOT` are not affected. `crew pilot --release` records the release under `$CAOS_STATE/pilot-released`, after which the filler, `crew down` and `crew exit` stop refusing that crew's sessions; a session runs it only when the owner types the release in its chat.

Needs Orca (`orca` on `PATH`); without it `up`, `down` and `status` say so and exit non-zero, while `prompt`, `state` and `watch` still work. With no role named, `up` starts only the roles with work: agent tickets for the orchestrator; unlabelled, `needs-triage` or answered `needs-info` issues for the unlocker; `ready-for-human` tickets and unanswered `needs-info` questions for the wrangler; grilling hand-backs and specs with no tickets for the planner. The operator is never started by default: the orchestrator starts it when a ticket needs it. The second operator starts when a runnable `ready-for-agent` ticket carries its label. `--dry-run` prints one launch line per role and starts nothing. Sessions run the Opus alias unless a setting names another model, and get no permission-mode flag unless a setting names a mode for the role. `crew/agents.json` (the `crew-doer` subagent, with `doer_model` and `effort` applied by `caos crew agents`) and `crew/settings.json` (the compaction hooks) are passed to every session.

A repo's clone is the directory among those `orca repo list` shows whose git remote names `owner/repo` (for a project with no profile, the repo you are in comes first). Before anything starts, every repo must have such a clone, have `## Agent skills` in its `CLAUDE.md` or `.claude/CLAUDE.md`, have `docs/agents/{issue-tracker,triage-labels,domain}.md`, be off the `never_here` list, and the working directory (`DIR` or the first repo's clone) must be known to Orca; no other running crew may share a repo. A local project has [checks of its own](#a-profile-for-a-local-tracker). Each failure is named with the fix where there is one, such as `orca repo add --path <dir>`.

### The second operator

With `second_operator` set, `up`, `down`, `status`, `prompt`, `role_modes` and `role_models` accept `operator-<name>`; its session is `<project>-operator-<name>`. It gets the operator prompt plus its own rules: only tickets with the label, and a connector rather than the browser where one can do the job. The first operator skips those tickets, the orchestrator never dispatches them, the filler never hands them out, and the unlocker and planner put the label on tickets that touch a system the project does not own. A profile section `## operator-<name>` reaches that role only; `## operator` does not reach it. When the setting names a configuration directory, the plugin must be installed and signed in there too.

Before its first browser step each operator checks that exactly one browser is connected or, with `browser_accounts` naming its role, selects the browser of that name among several and checks that the expected account is signed in. When a check fails it posts an "Owner step" to reconnect and works the tickets that need no browser.

### The wrangler

One session for every GitHub project, and the only role besides the planner that talks to the owner. The other roles put an "Owner step" comment on the ticket, label it `ready-for-human` and wake the wrangler, which brings each item down to one step, verifies what the owner did and records answers. Its scope is the union of `REPOS` and `SHARED` of every GitHub profile in `~/.config/caos/projects`; a bare repo name needs `OWNER` in its profile. With no profile, `up`, `prompt`, `state` and `watch wrangler` say so and exit non-zero, and `crew up <project>` starts the other roles and prints why the wrangler did not start.

It runs in its own folder, `~/.caos/wrangler` (override: `CREW_WRANGLER_DIR`), an Orca folder workspace named `WRANGLER`. `wrangler-sync` reads a JSON array of `{ref, step, how_long, reply}` (strings, `ref` as `owner/repo#n`, each listed once), writes `waiting.json` there with `listed_at` (UTC, kept while the ref stays listed), names the workspace `WRANGLER · <n> waiting` and marks it unread when a ref is new; an empty array restores the name and marks it read. Invalid input changes nothing. The `wrangler_status` label is looked up in Orca's own state database (override: `CREW_ORCA_DB`).

Local projects have their own: `wrangler-<name>`, from the profile's `WRANGLER` or the project's name. It covers every local profile that resolves to that name and runs on their `CONFIG_DIR`. `up`, `down`, `status`, `prompt`, `state` and `watch` take the name, and the `wrangler` entries of `role_modes` and `role_models` apply to it. `crew up <project>` starts it when tickets wait on the owner; `down <project>` never closes it. Its folder is the first wrangler's with `-<name>` appended (`~/.caos/wrangler-<name>`) and its workspace is `WRANGLER-<name>`. Its launch line sets `CREW_WRANGLER`, by which `wrangler-sync` and `wrangler-overdue` find that folder; there a ref is `<folder>/<number>`. It reads `question` and `owner-step` entries and writes the owner's answer as a `reply`.

## Running an unattended crew

Recorded on a stock install: a clean Claude Code configuration directory holding only a sign-in and this plugin, `PATH` without the author's scripts, a scratch repo with two agent tickets (one blocking the other) and one untriaged issue. The crew closed both tickets in dependency order with evidence comments and the unlocker triaged the third, in about five minutes.

- **Orca is required.** `crew up`, `down`, `status` and `worker` drive Orca terminals; there is no other launcher.
- **What a role session inherits.** The environment of the Orca app and its login shell, not the shell that ran `caos crew up`: its `PATH`, and its Claude Code configuration unless `claude_config_dir` is set. The launch line adds `CREW_ROLE`, `CREW_PROJECT`, `--model`, `--effort` when the `effort` setting names one, `--settings crew/settings.json` (compaction hooks), `--agents` (what `caos crew agents` prints) and the role prompt. Nothing else: no permission mode, no allowed tools, no environment.
- **What an unattended crew needs.** The plugin installed and enabled in the configuration directory the sessions use; `claude_config_dir` set when that is not the default; `role_modes` set, because with no mode every role stops at its first `gh`, `git` or edit prompt (`orchestrator:auto,unlocker:auto` worked; `bypassPermissions` was not tried); `crew/settings.json`, which every session loads, allows `Bash(caos crew:*)`, because the `auto` classifier otherwise denies a role's `caos crew up` of a peer, so roles must call the bare `caos crew`, not its full path; the owner opens `claude` once in each repo folder and answers the folder-trust dialog (once per folder per configuration directory) and the Claude in Chrome notice (once), because no permission mode answers them. Run `crew up` with the repo set up by `setup-hersy-caos-skills`.
- **Limits found.** First-run dialogs stall a fresh configuration directory. `crew status`, `up` and `down` match a session by the name Orca was given, since Claude Code rewrites the terminal title while it works. Peer messaging between role sessions was not observed in that run. `crew status` uses terminal handles recorded at `crew up`, not session files.

## Orca plugin (optional)

`orca-plugin/` is an Orca plugin that shows the wrangler's waiting list: a status bar count, a sidebar panel and a notification per new item. Nothing else here needs it, and installing the `caos` plugin does not load it. `orca-plugin/README.md` says how to check it and load it into Orca.

## Trying a change

```sh
claude --plugin-dir .
```

Bump `version` in `.claude-plugin/plugin.json` on every change, or installs keep the old copy.
