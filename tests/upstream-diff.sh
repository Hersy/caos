#!/bin/sh
# Seam: `scripts/upstream-diff` stdout and `gh` calls, against a local fixture upstream and a stub gh.
here="$(cd "$(dirname "$0")/.." && pwd)"
fail=0
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir -p "$t/bin" "$t/skills/a" "$t/skills/foo-here"
cat > "$t/bin/gh" <<'STUB'
#!/bin/sh
echo "$*" >> "$STUB_DIR/gh.log"
filter=; title=; prev=
for x in "$@"; do
  [ "$prev" = --jq ] && filter=$x
  [ "$prev" = --title ] && title=$x
  [ "$prev" = --body-file ] && cp "$x" "$STUB_DIR/body"
  prev=$x
done
case "$1 $2" in
  "issue list") [ -f "$STUB_DIR/existing" ] && printf '[{"number":1,"title":"%s"}]' "$(cat "$STUB_DIR/existing")" | jq -r "$filter" ;;
  "issue create") printf '%s' "$title" > "$STUB_DIR/existing"; printf '%s' "$title" > "$STUB_DIR/created" ;;
esac
exit 0
STUB
chmod +x "$t/bin/gh"

g() { git -C "$t/up" -c user.name=t -c user.email=t@t "$@"; }
sk() { mkdir -p "$t/up/skills/$1"; printf -- '---\nname: %s\ndescription: x\n---\n%s\n' "${1##*/}" "$2" > "$t/up/skills/$1/SKILL.md"; }
git init -q "$t/up"
sk eng/a one; sk eng/b one; sk eng/foo-up one; sk wip/d one
g add -A; g commit -qm origin
origin=$(g rev-parse HEAD)
printf 'foo-up foo-here\n' > "$t/names"
printf -- '---\nname: a\ndescription: x\n---\n' > "$t/skills/a/SKILL.md"
printf -- '---\nname: foo-here\ndescription: x\n---\n' > "$t/skills/foo-here/SKILL.md"
printf '{"repo": "%s", "tag": "v0", "commit": "%s"}\n' "$t/up" "$origin" > "$t/pin.json"

run() { STUB_DIR="$t" PATH="$t/bin:$PATH" UPSTREAM_JSON="$t/pin.json" SKILLS_DIR="$t/skills" "$here/scripts/upstream-diff" "$@" >"$t/out" 2>&1; }
reset() { rm -f "$t/gh.log" "$t/existing" "$t/created" "$t/body"; : > "$t/gh.log"; }
ok() { echo "ok   $1"; }
no() { echo "FAIL $1"; cat "$t/out"; fail=1; }
calls() { grep -c "^issue $1" "$t/gh.log"; }
short() { echo "$1" | cut -c1-7; }

reset; run; [ "$(calls create)$(calls edit)" = 00 ] && ok no-difference-opens-nothing || no no-difference-opens-nothing

sk eng/a two; g add -A; g commit -qm "early change to a"
reviewed=$(g rev-parse HEAD)
sk eng/a three; sk eng/foo-up two; sk wip/d two
rm -r "$t/up/skills/eng/b"; sk wip/c one
g add -A; g commit -qm "later change to a"

reset; run --dry-run
if [ ! -s "$t/gh.log" ] && grep -q '^## a (changed)' "$t/out" && grep -q '1 file changed' "$t/out" && grep -q '/compare/' "$t/out"
then ok dry-run-prints-and-writes-nothing; else no dry-run-prints-and-writes-nothing; fi

if grep -q 'early change to a' "$t/out" && grep -q 'later change to a' "$t/out" && grep -q "reviewed $(short "$origin")" "$t/out"
then ok fallback-to-origin-without-reviewed; else no fallback-to-origin-without-reviewed; fi

printf '{"repo": "%s", "tag": "v0", "commit": "%s", "reviewed": "%s"}\n' "$t/up" "$origin" "$reviewed" > "$t/pin.json"
reset; run --dry-run
if grep -q 'later change to a' "$t/out" && ! grep -q 'early change to a' "$t/out" && grep -q "reviewed $(short "$reviewed")" "$t/out" && ! grep -q "$(short "$origin")" "$t/out"
then ok reviewed-commit-used-instead-of-origin; else no reviewed-commit-used-instead-of-origin; fi

grep -q '^## foo-here (upstream: foo-up) (changed)' "$t/out" && ok mapped-name-reported-under-local-name || no mapped-name-reported-under-local-name

if ! grep -q '^## [bcd] ' "$t/out" && grep -q '^- b .*wip\|^- b .*eng' "$t/out" && grep -q '^- b .*removed' "$t/out" && grep -q '^- c (wip): added' "$t/out" \
  && grep -q '^- d (wip): changed' "$t/out" && [ "$(grep -c '^- [bcd] ' "$t/out")" = 3 ]
then ok uncarried-skills-one-line-no-diff; else no uncarried-skills-one-line-no-diff; fi

grep -A8 '^## a (changed)' "$t/out" | grep -q '^- later change to a' && ok commit-subjects-in-carried-section || no commit-subjects-in-carried-section

grep -q 'standing rule' "$t/out" && grep -q 'docs/agents/upstream-rule.md' "$t/out" && ok body-names-standing-rule || no body-names-standing-rule

reset; run
[ "$(calls create)$(calls edit)" = 10 ] && [ "$(cat "$t/created")" = "Upstream skills changed since $(short "$reviewed")" ] && grep -q '^## a' "$t/body" \
  && ok title-carries-compared-short-sha || no title-carries-compared-short-sha

run
[ "$(calls create)$(calls edit)" = 11 ] && ok second-run-edits-issue || no second-run-edits-issue

reset; printf 'Upstream skills changed since v0' > "$t/existing"; run
[ "$(calls create)$(calls edit)" = 01 ] && ok old-style-title-edited-not-duplicated || no old-style-title-edited-not-duplicated
exit $fail
