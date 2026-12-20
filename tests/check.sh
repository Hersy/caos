#!/bin/sh
# Seam: `scripts/check <root>` exit status and message, against fixture trees.
here="$(cd "$(dirname "$0")/.." && pwd)"
fail=0
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT

fresh() { rm -rf "$t/r"; mkdir -p "$t/r/skills/a"; printf -- '---\nname: a\ndescription: does a\n---\nbody\n' > "$t/r/skills/a/SKILL.md"; }
expect() { # name want(0|1) [message it must print]
  "$here/scripts/check" "$t/r" >"$t/out" 2>&1; got=$?
  if [ "$got" != "$2" ]; then echo "FAIL $1: exit $got, want $2"; cat "$t/out"; fail=1
  elif [ -n "$3" ] && ! grep -qF -e "$3" "$t/out"; then echo "FAIL $1: does not say: $3"; cat "$t/out"; fail=1; else echo "ok   $1"; fi
}

fresh; expect clean 0
fresh; printf -- '---\nname: a\n---\n' > "$t/r/skills/a/SKILL.md"; expect no-description 1
fresh; printf 'no frontmatter\n' > "$t/r/skills/a/SKILL.md"; expect no-frontmatter 1
fresh; printf -- '---\nname: b\ndescription: x\n---\n' > "$t/r/skills/a/SKILL.md"; expect name-not-dir 1
terms() { mkdir -p "$t/r/.github"; printf "$1" > "$t/r/.github/private-terms"; }
fresh; terms '# made up\n\nzorb[l]at\n'; expect private-terms-no-match 0
fresh; terms 'zorb[l]at\n'; printf 'run ZorbLat:tdd\n' >> "$t/r/skills/a/SKILL.md"; expect private-term-in-file 1 'skills/a/SKILL.md:6'
fresh; terms 'zorb[l]at\n'; mkdir -p "$t/r/docs"; : > "$t/r/docs/zorblat.md"; expect private-term-in-file-name 1 'docs/zorblat.md'
fresh; terms 'zorblat\n'; expect private-terms-match-themselves 1 '.github/private-terms:1'
fresh; terms '# only a comment\n'; expect private-terms-empty 1 'holds no term'
fresh; terms 'zorb[lat\n'; expect private-terms-broken 1 'cannot read'
fresh; printf 'run zorblat:tdd\n' >> "$t/r/skills/a/SKILL.md"; expect private-terms-absent 0
fresh; mkdir -p "$t/r/skills/brief"; expect brief-present 1
fresh; mkdir -p "$t/r/skills/ingest"; expect ingest-present 1
fresh; mkdir -p "$t/r/skills/implement"; printf -- '---\nname: implement\ndescription: x\n---\n' > "$t/r/skills/implement/SKILL.md"; expect implement-present 1
fresh; mkdir -p "$t/r/skills/implement-spec"; printf -- '---\nname: implement-spec\ndescription: x\n---\n' > "$t/r/skills/implement-spec/SKILL.md"; expect implement-spec-present 1
fresh; mkdir -p "$t/r/hooks"; : > "$t/r/hooks/brief-gate.sh"; expect gate-present 1
fresh; mkdir -p "$t/r/skills/triage"; printf -- '---\nname: triage\ndescription: x\n---\nExternal Access\n' > "$t/r/skills/triage/SKILL.md"; expect triage-external-access 1
fresh; mkdir -p "$t/r/skills/triage"; printf -- '---\nname: triage\ndescription: x\n---\nmanual testing\n' > "$t/r/skills/triage/SKILL.md"; expect triage-manual-testing 1
fresh; mkdir -p "$t/r/skills/to-tickets"; printf -- '---\nname: to-tickets\ndescription: x\n---\n' > "$t/r/skills/to-tickets/SKILL.md"; expect tickets-without-evaluator 1
LOCAL='1. A local tracker: `caos crew up`, stop. No Orca or no profile: say which is missing, stop. Never orchestrate here.'
addlocal() { awk -v h="$2" -v l="${LOCALCASE-$LOCAL}" '{print} index($0,h)==1 && l!=""{print ""; print l}' "$1" > "$t/x"; mv "$t/x" "$1"; }
TTFM='---\nname: to-tickets\ndescription: x\n---\n'
START='## Starting the work\n\n1. No Orca (`caos crew status` fails): follow [ORCHESTRATOR.md](ORCHESTRATOR.md), drain up to 13 points on the model `caos settings` prints, report the rest for the next `/go`.\n2. A role runs: `caos crew up proj`, stop.\n3. Else `caos crew up proj --dry-run`.\n'
ORCH='For GitHub repos only.\n\n## What you run\n\nThe tickets `caos pending` prints.\n\n## Delivery\n\nDelivery: pull request per ticket, merged by the crew (default); pull request per ticket, merged by the owner; direct push to the default branch. Model: `caos settings`.\n'
settt() { mkdir -p "$t/r/skills/to-tickets"; printf -- "$TTFM$1" > "$t/r/skills/to-tickets/SKILL.md"; addlocal "$t/r/skills/to-tickets/SKILL.md" '## Starting the work'; : > "$t/r/skills/to-tickets/EVALUATOR.md"; printf -- "$ORCH" > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; }
fresh; settt "$START"; expect tickets-with-evaluator 0
fresh; settt "$START"; printf "${ORCH}" | grep -v 'GitHub repos only' > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-lacks-github-limit 1 'does not limit itself to GitHub repos'
fresh; settt "$START"; rm "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-file-missing 1
fresh; settt '## Starting the work\n\nDrain up to 13 points, report the rest for the next `/go`.\n'; expect starting-lacks-orchestrator-link 1
fresh; settt '## Starting the work\n\nFollow [ORCHESTRATOR.md](ORCHESTRATOR.md), report the rest for the next `/go`.\n'; expect starting-lacks-13 1
fresh; settt '## Starting the work\n\nFollow [ORCHESTRATOR.md](ORCHESTRATOR.md): drain up to 13 points.\n'; expect starting-lacks-next-go 1
fresh; settt "${START}Run \`crew up proj\`.\n"; expect starting-bare-crew 1
fresh; settt '## Starting the work\n\nFollow [ORCHESTRATOR.md](ORCHESTRATOR.md): drain up to 13 points on `caos settings`, report the rest for the next `/go`.\n'; expect starting-lacks-crew-up 1 'Starting the work does not name caos crew up'
fresh; settt '## Starting the work\n\nFollow [ORCHESTRATOR.md](ORCHESTRATOR.md): drain up to 13 points on `caos settings`, next `/go`. `caos crew up proj`.\n'; expect starting-lacks-no-orca-fallback 1 'Starting the work does not state the no-Orca fallback'
fresh; settt '## Starting the work\n\nNo Orca (`caos crew status` fails): follow [ORCHESTRATOR.md](ORCHESTRATOR.md), 13 points on `caos settings`, next `/go`. `caos crew up proj`.\n'; expect starting-lacks-dry-run 1
fresh; settt '## Starting the work\n\nFollow [ORCHESTRATOR.md](ORCHESTRATOR.md): drain up to 13 points, report the rest for the next `/go`.\n'; expect starting-lacks-settings 1
fresh; settt "$START"; expect starting-states-local-case 0
LOCALCASE=; fresh; settt "$START"; expect starting-lacks-local-case 1 'Starting the work does not state the local tracker case'
for w in 'caos crew up' 'No Orca' 'no profile' 'Never orchestrate'; do
  LOCALCASE=$(printf '%s' "$LOCAL" | sed "s/$w/x/"); fresh; settt "$START"; expect "starting-local-case-lacks-$w" 1 'Starting the work local tracker case does not'
done
LOCALCASE=; fresh; settt "$START"; printf '%s\n' "$LOCAL" >> "$t/r/skills/to-tickets/SKILL.md"; expect starting-local-case-last 1 'Starting the work'
unset LOCALCASE
fresh; settt "${START}4. Not a local tracker: go on.\n"; expect starting-local-tracker-twice 1 'on more than one line'
RUN='## What you run\n\n'
DEL='\nFor GitHub repos only.\n\n## Delivery\n\nDelivery: pull request per ticket, merged by the crew (default); pull request per ticket, merged by the owner; direct push to the default branch. Model: `caos settings`.\n'
fresh; settt "$START"; printf "${RUN}Issues labelled ready-for-agent with zero open native blockers.\n$DEL" > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-lacks-pending 1
fresh; settt "$START"; printf "${RUN}The tickets \`caos pending\` prints: ready-for-agent with zero open native blockers.\n$DEL" > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-restates-runnable 1
fresh; settt "$START"; printf "${RUN}The tickets \`caos pending\` prints.\n$DEL" > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-names-pending 0
fresh; settt "$START"; printf 'Delivery: pull request per ticket, merged by the crew (default); pull request per ticket, merged by the owner; direct push to the default branch.\n' > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-lacks-settings 1
fresh; settt "$START"; printf 'Delivery: pull request per ticket, merged by the crew (default); direct push to the default branch.\n' > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-lacks-delivery-value 1
fresh; settt "$START"; printf 'Delivery: pull request per ticket, merged by the crew; pull request per ticket, merged by the owner; direct push to the default branch.\n' > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect orchestrator-lacks-default 1
for w in Hersy "tracker#4" repo-context disk-clean ponytail src/CLAUDE.md graphify "crew up p" "crew prompt" "initiative add 1"; do
  fresh; settt "$START"; printf "$ORCH" > "$t/r/skills/to-tickets/ORCHESTRATOR.md"; printf '%s\n' "see $w" >> "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect "orchestrator-names-$w" 1
done
fresh; mkdir -p "$t/r/skills/to-tickets"; printf -- '---\nname: to-tickets\ndescription: x\n---\nRun crew up.\n' > "$t/r/skills/to-tickets/SKILL.md"; : > "$t/r/skills/to-tickets/EVALUATOR.md"; expect tickets-always-start-crew 1
fresh; mkdir -p "$t/r/skills/to-spec"; printf -- '---\nname: to-spec\ndescription: x\n---\npublish and stop\n' > "$t/r/skills/to-spec/SKILL.md"; expect spec-does-not-chain 1
fresh; mkdir -p "$t/r/skills/to-spec"; printf -- '---\nname: to-spec\ndescription: x\n---\nthen follow to-tickets\n' > "$t/r/skills/to-spec/SKILL.md"; expect spec-chains 0
GOFM='---\nname: go\ndescription: x\ndisable-model-invocation: true\n---\n'
DRAIN='## No design in this conversation: drain\n\nRun `caos pending`, print it. Then Starting the work: no Orca (`caos crew status` fails): drain up to 13 points, report the rest for the next `/go`; else `caos crew up proj --dry-run`, then `caos crew up proj`.\n\n## Other\n'
PFM='---\nname: pending\ndescription: x\ndisable-model-invocation: true\n---\n'
setgo() { mkdir -p "$t/r/skills/go"; printf -- "$GOFM$1" > "$t/r/skills/go/SKILL.md"; addlocal "$t/r/skills/go/SKILL.md" '## No design'; }
setpending() { mkdir -p "$t/r/skills/pending"; printf -- "$1" > "$t/r/skills/pending/SKILL.md"; }
goodset() { fresh; setgo "$DRAIN"; setpending "${PFM}Run \`caos pending\`.\n"; }
fresh; mkdir -p "$t/r/skills/go"; printf -- '---\nname: go\ndescription: x\n---\n' > "$t/r/skills/go/SKILL.md"; expect go-model-invocable 1
goodset; expect go-owner-only 0
fresh; setgo "$DRAIN"; expect pending-missing 1
goodset; setpending '---\nname: pending\ndescription: x\n---\nRun `caos pending`.\n'; expect pending-model-invocable 1
goodset; setpending "${PFM}Print the list.\n"; expect pending-does-not-run-pending 1
goodset; setpending "${PFM}Run \`caos pending\`, then crew up.\n"; expect pending-starts-crew 1
goodset; mkdir -p "$t/r/.claude-plugin"; printf '{"skills": ["./skills/go", "./skills/a"]}\n' > "$t/r/.claude-plugin/plugin.json"; expect pending-not-in-manifest 1
goodset; mkdir -p "$t/r/.claude-plugin"; printf '{"skills": ["./skills/go", "./skills/pending", "./skills/a"]}\n' > "$t/r/.claude-plugin/plugin.json"; expect pending-in-manifest 0
goodset; setgo '## No design in this conversation: drain\n\nList the tickets.\n\n## Other\n'; expect drain-does-not-run-pending 1
goodset; setgo '## No design in this conversation: drain\n\nRun `pending`. Starting the work: 13 points, next `/go`.\n\n## Other\n'; expect drain-runs-bare-pending 1
goodset; setpending "${PFM}Run \`pending\`.\n"; expect pending-skill-runs-bare-pending 1
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`, then `crew up proj`. Starting the work: 13 points, next `/go`.\n\n## Other\n'; expect drain-bare-crew 1
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work: 13 points, next `/go`.\n\n## Other\n'; expect drain-lacks-crew-up 1 'drain section does not name caos crew up'
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work: 13 points, next `/go`, `caos crew up proj --dry-run`.\n\n## Other\n'; expect drain-lacks-no-orca-fallback 1 'drain section does not state the no-Orca fallback'
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work: no Orca, 13 points, next `/go`, `caos crew up proj`.\n\n## Other\n'; expect drain-lacks-dry-run 1
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work, report the rest for the next `/go`.\n\n## Other\n'; expect drain-lacks-13 1
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work: 13 points.\n\n## Other\n'; expect drain-lacks-next-go 1
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work: 13 points, next `/go`. **Runnable**: ready-for-agent.\n\n## Other\n'; expect drain-restates-runnable 1
goodset; setgo '## No design in this conversation: drain\n\nRun `caos pending`. Starting the work: 13 points, next `/go`. A ticket with every blocker closed.\n\n## Other\n'; expect drain-restates-blockers 1
goodset; setgo 'Run `caos pending` here.\n\n## No design in this conversation: drain\n\nList.\n\n## Other\n'; expect pending-outside-drain 1
goodset; expect drain-states-local-case 0
LOCALCASE=; goodset; expect drain-lacks-local-case 1 'drain section does not state the local tracker case'
for w in 'caos crew up' 'No Orca' 'no profile' 'Never orchestrate'; do
  LOCALCASE=$(printf '%s' "$LOCAL" | sed "s/$w/x/"); goodset; expect "drain-local-case-lacks-$w" 1 'drain section local tracker case does not'
done
LOCALCASE=; goodset; printf '%s\n' "$LOCAL" >> "$t/r/skills/go/SKILL.md"; expect drain-local-case-outside 1 'drain section'
unset LOCALCASE
fresh; mkdir -p "$t/r/skills/corrupt"; printf -- '---\nname: corrupt\ndescription: x\n---\nthen crew up the project\n' > "$t/r/skills/corrupt/SKILL.md"; expect corrupt-starts-crew 1
fresh; mkdir -p "$t/r/skills/corrupt"; printf -- '---\nname: corrupt\ndescription: x\n---\nthen `caos crew up proj`\n' > "$t/r/skills/corrupt/SKILL.md"; expect corrupt-starts-caos-crew 1
fresh; mkdir -p "$t/r/skills/corrupt"; printf -- '---\nname: corrupt\ndescription: x\n---\nRun `repo-context <path>` on each repo.\n' > "$t/r/skills/corrupt/SKILL.md"; expect corrupt-names-repo-context 1
OLDSETUP="setup-matt""-pocock-skills"; OLDASK="ask""-matt"
fresh; mkdir -p "$t/r/skills/$OLDSETUP"; expect old-setup-dir 1
fresh; mkdir -p "$t/r/skills/$OLDASK"; expect old-ask-dir 1
fresh; printf '%s\n' "run /$OLDSETUP" >> "$t/r/skills/a/SKILL.md"; expect old-setup-name 1
fresh; printf '%s\n' "see $OLDASK" >> "$t/r/skills/a/SKILL.md"; expect old-ask-name 1
SFM='---\nname: setup-hersy-caos-skills\ndescription: x\ndisable-model-invocation: true\n---\n'
AFM='---\nname: ask-hersy\ndescription: x\ndisable-model-invocation: true\n---\n'
LABELS="needs-triage needs-info ready-for-agent ready-for-human wontfix"
DELIV='pull request per ticket, merged by the crew; pull request per ticket, merged by the owner; direct push to the default branch\n'
labelcmds() { for l in $LABELS; do [ "$l" = "$1" ] || printf 'gh label list | grep -qx %s || gh label create %s\n' "$l" "$l"; done; }
setsetup() { mkdir -p "$t/r/skills/setup-hersy-caos-skills"; printf -- "$SFM%s\n$2" "$(labelcmds "$1")" > "$t/r/skills/setup-hersy-caos-skills/SKILL.md"; }
setask() { mkdir -p "$t/r/skills/ask-hersy"; printf -- "$AFM$1" > "$t/r/skills/ask-hersy/SKILL.md"; }
fresh; setsetup none "$DELIV"; expect setup-complete 0
for l in $LABELS; do fresh; setsetup "$l" "$DELIV"; expect "setup-lacks-$l" 1; done
fresh; setsetup none ""; expect setup-lacks-delivery 1
fresh; setsetup none "pull request per ticket, merged by the crew; pull request per ticket, merged by the owner\n"; expect setup-lacks-third-delivery 1
fresh; setsetup none "$DELIV"; printf 'gh label create x --force\n' >> "$t/r/skills/setup-hersy-caos-skills/SKILL.md"; expect setup-overwrites-label 1
fresh; setsetup none "$DELIV"; sed -i.bak '/^disable-model-invocation/d' "$t/r/skills/setup-hersy-caos-skills/SKILL.md"; rm "$t/r/skills/setup-hersy-caos-skills/SKILL.md.bak"; expect setup-model-invocable 1
fresh; setask 'setup-hersy-caos-skills\n'; expect ask-hersy-routes-setup 0
fresh; setask 'nothing\n'; expect ask-hersy-lacks-setup 1
fresh; setask 'setup-hersy-caos-skills\n'; sed -i.bak '/^disable-model-invocation/d' "$t/r/skills/ask-hersy/SKILL.md"; rm "$t/r/skills/ask-hersy/SKILL.md.bak"; expect ask-hersy-model-invocable 1
fresh; setask 'setup-hersy-caos-skills\n'; setsetup none "$DELIV"; mkdir -p "$t/r/.claude-plugin"; printf '{"skills": ["./skills/a"]}\n' > "$t/r/.claude-plugin/plugin.json"; expect setup-and-ask-not-in-manifest 1
fresh; setask 'setup-hersy-caos-skills\n'; setsetup none "$DELIV"; mkdir -p "$t/r/.claude-plugin"; printf '{"skills": ["./skills/ask-hersy", "./skills/setup-hersy-caos-skills"]}\n' > "$t/r/.claude-plugin/plugin.json"; expect setup-and-ask-in-manifest 0
TSP='---\nname: to-spec\ndescription: x\n---\nthen follow to-tickets\n'
setfour() {
  case "$1" in
    spec) d=to-spec; f=SKILL.md ;; tickets) d=to-tickets; f=SKILL.md ;; eval) d=to-tickets; f=EVALUATOR.md ;; triage) d=triage; f=SKILL.md ;;
  esac
  fresh; mkdir -p "$t/r/skills/to-spec" "$t/r/skills/to-tickets" "$t/r/skills/triage"
  printf -- "$TSP" > "$t/r/skills/to-spec/SKILL.md"
  settt "$START"
  printf -- '---\nname: triage\ndescription: x\n---\n' > "$t/r/skills/triage/SKILL.md"
  printf '%s\n' "$2" >> "$t/r/skills/$d/$f"
}
setfour spec 'GitHub issues, gh and caos estimate'; expect method-files-clean 0
for w in spec tickets eval triage; do
  setfour $w 'run initiative add 1'; expect "$w-names-initiative-command" 1
  setfour $w 'Initiative parent'; expect "$w-names-initiative-noun" 0
  setfour $w 'the hub README'; expect "$w-names-hub" 0
  setfour $w 'caos hub initiative close'; expect "$w-hub-prefixed-command" 0
  setfour $w 'see tracker#4'; expect "$w-names-hub-issue" 1
  setfour $w 'standing maintenance work'; expect "$w-names-maintenance" 1
  setfour $w 'owned by Hersy'; expect "$w-names-Hersy" 1
  setfour $w 'gh api repos/acme/tracker/readme -H x'; expect "$w-fetches-readme" 1
done
setfour spec 'GitHub'; printf 'owned by Hersy\n' > "$t/r/skills/to-tickets/METHOD.md"; expect method-reference-names-Hersy 1
setfour spec 'GitHub'; printf 'hub and initiative are fine in the reference\n' > "$t/r/skills/to-tickets/METHOD.md"; expect method-reference-names-hub 0
setfour spec 'GitHub'; printf 'run initiative close x\n' > "$t/r/skills/to-tickets/METHOD.md"; expect method-reference-initiative-command 1
for w in Hersy '~/notes' '/Users/me' '$HOME/x' 'initiative new' 'initiative backup' 'tracker#9' repo-context agent-setup tickets-to-github '`pending`' '`pending now`' '`crew`' '`crew up p`' ponytail graphify claude-mem superpowers; do
  fresh; printf '%s\n' "see $w" >> "$t/r/skills/a/SKILL.md"; expect "skills-name-$w" 1
done
fresh; printf '%s\n' 'run `caos pending` and `caos crew`; lowercase ask-hersy and setup-hersy-caos-skills are fine; the crew merges' >> "$t/r/skills/a/SKILL.md"; expect skills-public-wording 0
fresh; printf '%s\n' 'the initiative closes through caos hub close; hub issue'  >> "$t/r/skills/a/SKILL.md"; expect skills-hub-wording 0
fresh; printf '%s\n' 'Hersy initiative ponytail' > "$t/r/README.md"; expect outside-skills-unchecked 0
CT="$t/r/crew/templates"
crewt() { fresh; mkdir -p "$CT"; printf '%s\n' "$1" > "$CT/orchestrator.md"; }
crewt 'Run caos hub add, the initiative stays a noun and closes, caos hub status.'; expect crew-template-clean 0
crewt 'Use `caos hub initiative close`.'; expect crew-template-caos-hub-prefix-allowed 0
for w in Hersy 'tracker#4' 'src/CLAUDE.md' ponytail i-have-adhd graphify disk-clean repo-context agent-setup Keychain Chrome; do
  crewt "see $w here"; expect "crew-template-names-$w" 1
done
for v in new add move estimate status ls close backup; do
  crewt "run initiative $v now"; expect "crew-template-retired-initiative-$v" 1
done
fresh; mkdir -p "$CT"; printf 'Hersy\n' > "$t/r/crew/notes.md"; expect crew-outside-templates-ignored 0
for w in company Chrome adb orca-cli; do
  crewt "see $w here"; expect "crew-template-names-$w" 1
  fresh; mkdir -p "$t/r/crew"; printf '{"prompt":"use %s"}\n' "$w" > "$t/r/crew/agents.json"; expect "agents-json-names-$w" 1
  fresh; settt "$START"; printf '%s\n' "see $w" >> "$t/r/skills/to-tickets/ORCHESTRATOR.md"; expect "orchestrator-md-names-$w" 1
done
fresh; mkdir -p "$t/r/crew"; printf '{"prompt":"a signed-in browser, the operator browser, accompany"}\n' > "$t/r/crew/agents.json"; expect agents-json-generic-wording 0
PRFM='---\nname: pr\ndescription: x\n---\nTemplate body.\n'
PRRULE='## Repos that are not yours\n\nWhen you cannot push to the base repo (`gh repo view --json viewerPermission`), or the pull request is opened from a fork, follow that repo: its contributing guide and pull request template, in the language of its recent merged pull requests. With a template, fill it and skip the template above; with none, use the template above in that language. Tone is what the request asks for, plain otherwise. Learn no style, keep none. Say where you looked: one line naming the guide and the template, or that the repo has neither.\n'
setpr() { mkdir -p "$t/r/skills/pr"; printf -- "$PRFM$1" > "$t/r/skills/pr/SKILL.md"; }
fresh; setpr ''; expect pr-lacks-foreign-repo-rule 1
fresh; setpr "$PRRULE"; expect pr-states-foreign-repo-rule 0
fresh; setpr "$PRRULE"; sed 's/ or the pull request is opened from a fork//' "$t/r/skills/pr/SKILL.md" > "$t/x"; mv "$t/x" "$t/r/skills/pr/SKILL.md"; expect pr-lacks-fork 1
fresh; setpr "$PRRULE"; sed 's/, or that the repo has neither//' "$t/r/skills/pr/SKILL.md" > "$t/x"; mv "$t/x" "$t/r/skills/pr/SKILL.md"; expect pr-lacks-where-looked 1
fresh; setpr "$PRRULE"; sed 's/Tone is what the request asks for, plain otherwise\.//' "$t/r/skills/pr/SKILL.md" > "$t/x"; mv "$t/x" "$t/r/skills/pr/SKILL.md"; expect pr-lacks-tone 1
fresh; setpr "$PRRULE"; sed 's/ in the language of its recent merged pull requests//' "$t/r/skills/pr/SKILL.md" > "$t/x"; mv "$t/x" "$t/r/skills/pr/SKILL.md"; expect pr-lacks-language 1
PRRFM='---\nname: pr-reply\ndescription: x\n---\n'
PRRRULE='It posts nothing: a reply is a message to another person in the user'"'"'s name, and sending it is the user'"'"'s.\n\n```sh\ngh api -X POST repos/o/r/pulls/1/comments/2/replies -f body="..."\n```\n'
setprr() { mkdir -p "$t/r/skills/pr-reply"; printf -- "$PRRFM$1" > "$t/r/skills/pr-reply/SKILL.md"; }
fresh; setprr 'Draft replies.\n'; expect pr-reply-lacks-posts-nothing 1
fresh; setprr "$PRRRULE"; expect pr-reply-states-posts-nothing 0
fresh; setprr "$PRRRULE"; sed 's/ and sending it is the user.s//' "$t/r/skills/pr-reply/SKILL.md" > "$t/x"; mv "$t/x" "$t/r/skills/pr-reply/SKILL.md"; expect pr-reply-lacks-users-to-send 1
fresh; setprr "$PRRRULE"; sed 's/^name: pr-reply/disable-model-invocation: true\nname: pr-reply/' "$t/r/skills/pr-reply/SKILL.md" > "$t/x"; mv "$t/x" "$t/r/skills/pr-reply/SKILL.md"; expect pr-reply-owner-typed-only 1
fresh; setprr "$PRRRULE"; printf 'Then run gh api -X POST repos/o/r/issues/1/comments.\n' >> "$t/r/skills/pr-reply/SKILL.md"; expect pr-reply-posts-outside-draft 1
python3 "$here/tests/test_caos_pending.py" || fail=1
python3 "$here/tests/test_caos_pending_local.py" || fail=1
python3 "$here/tests/test_caos_ticket_set.py" || fail=1
python3 "$here/tests/test_caos_ticket_log.py" || fail=1
python3 "$here/tests/test_caos_estimate.py" || fail=1
python3 "$here/tests/test_caos_hub.py" || fail=1
python3 "$here/tests/test_caos_crew.py" || fail=1
python3 "$here/tests/test_caos_crew_up.py" || fail=1
python3 "$here/tests/test_caos_crew_worker.py" || fail=1
python3 "$here/tests/test_caos_crew_wrangler.py" || fail=1
python3 "$here/tests/test_caos_crew_second.py" || fail=1
python3 "$here/tests/test_caos_crew_local.py" || fail=1
python3 "$here/tests/test_caos_crew_local_up.py" || fail=1
python3 "$here/tests/test_caos_crew_local_wrangler.py" || fail=1
python3 "$here/tests/test_caos_crew_local_worker.py" || fail=1
python3 "$here/tests/test_publish.py" || fail=1
exit $fail
