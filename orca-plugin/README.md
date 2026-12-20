# Wrangler

Optional Orca plugin that shows the wrangler's waiting list: the steps only the owner can do.

- **Status bar**: `⚑ <n>`. Pressing it runs `wrangler.focus`, which focuses the terminal titled `wrangler` in the WRANGLER workspace.
- **Panel** (`src/panel.tsx`): the items in file order. A ref written `owner/repo#n` links to its GitHub issue; a ref without an owner is plain text.
- **Notification**: one per ref new in the list (title the ref, body the step); the first load raises none.

## Data

The worker (`src/worker.ts`) reads `~/.caos/wrangler/waiting.json`, watches the folder and polls every 5 s. `CREW_WRANGLER_DIR` overrides the folder; it must be set in the environment Orca runs in. The file is an array:

```json
[{ "ref": "acme/app#71", "step": "Sign in to the dashboard", "how_long": "2 min", "reply": "done", "listed_at": "2026-01-01T00:00:00Z" }]
```

## Develop

Run from this folder. The typings in `.orca/` are generated and untracked; regenerate them after a clone or an Orca update.

```sh
orca plugin types .      # write the typings
orca plugin test .       # src/*.test.ts(x)
orca plugin check .      # render the panel in each scenario of src/panel.check.ts
orca plugin validate .   # manifest and files
orca plugin shot . --scenario three --out panel.png   # needs Orca's window hidden or minimized
```

## Load into Orca

```sh
orca plugin dev load .
```

The plugin runs code, so the first load stops with `approval_required`, lists the access it asks for and prints the command to run again with `--approve <fingerprint>`. `orca plugin dev unload .` removes it.
