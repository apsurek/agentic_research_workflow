#!/bin/sh
# Supply a new directory to retain the synthetic repositories for inspection.
set -eu
package=$(cd "$(dirname "$0")/.." && pwd)
trial=${1:-$(mktemp -d)/trial}
mkdir "$trial"
trial=$(cd "$trial" && pwd)
human="$trial/human"
ws="$trial/workspace"
mkdir "$ws"
export GIT_AUTHOR_NAME="Synthetic human" GIT_AUTHOR_EMAIL="human@example.invalid"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
git init -qb main "$human"
echo 'Outcome is seller ask.' > "$human/PROJECT.md"
git -C "$human" add PROJECT.md
git -C "$human" commit -qm 'Define research outcome'
git clone -q --no-local "$human" "$ws/research"
cd "$ws"
git init -qb checkpoints memory
git init -qb literature wiki
mkdir wiki/Papers
echo "Synthetic paper note" > wiki/Papers/example.md
git -C wiki add Papers/example.md
git -C wiki commit -qm "Record paper note"
wiki_head=$(git -C wiki rev-parse HEAD)
mkdir -p workflow_tools
mkdir -p test_space tex-build
cp "$package/WORKFLOW.md" .
cp "$package/PROJECT.template.md" PROJECT.md
cp "$package/PROJECT.template.json" PROJECT.json
cp "$package/workflow_tools/workspace.py" "$package/workflow_tools/research_state.py" workflow_tools/
echo 'Read workspace PROJECT.md and memory/checkpoint.md. Check both baseline records before editing.' > AGENTS.md
echo '# Session checkpoints' > memory/checkpoint.md
record() {
    state=$(python3 workflow_tools/research_state.py "$human")
    printf '%s\n' "$state" >> AGENTS.md
    printf '%s\n' "$state" >> memory/checkpoint.md
}
check() {
    python3 workflow_tools/research_state.py "$human" --check AGENTS.md memory/checkpoint.md --accept-clean-advance
}
pause() {
    if output=$(check 2>&1); then echo "Missed change: $1" >&2; exit 1; fi
    echo "$output" | grep -q PAUSE
    echo "PASS detected $1"
}
record
check >/dev/null
export GIT_AUTHOR_NAME="Synthetic agent" GIT_AUTHOR_EMAIL="agent@example.invalid"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
git -C research switch -qc session/ask
echo 'Ask is measured in cents.' >> research/PROJECT.md
git -C research add PROJECT.md
git -C research commit -qm 'Document seller ask units'
pending=$(git -C research rev-parse HEAD)
echo "Pending proposal: session/ask $pending. Next: check auction clearing price." >> memory/checkpoint.md
git -C memory add checkpoint.md
git -C memory commit -qm 'Record pending audit and next check'
memory_head=$(git -C memory rev-parse HEAD)
export GIT_AUTHOR_NAME="Synthetic human" GIT_AUTHOR_EMAIL="human@example.invalid"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
echo 'draft one' >> "$human/PROJECT.md"
pause 'unstaged tracked edit'
first=$(python3 workflow_tools/research_state.py "$human")
echo 'another edit' >> "$human/PROJECT.md"
test "$first" != "$(python3 workflow_tools/research_state.py "$human")"
git -C "$human" add PROJECT.md
pause 'staged edit'
git -C "$human" restore --staged --worktree PROJECT.md
check >/dev/null
echo measurement > "$human/field note.txt"
pause 'untracked file'
git -C "$human" fetch -q "$ws/research" session/ask:refs/heads/review/ask
git -C "$human" diff --exit-code review/ask "$pending"
git -C "$human" merge -q --ff-only review/ask
git -C "$human" add 'field note.txt'
git -C "$human" commit -qm 'Add human measurement note'
echo pending >> "$human/PROJECT.md"
pause 'advanced main with unstaged edit'
git -C "$human" restore PROJECT.md
check | grep -q 'Accepted clean canonical main advance'
# Both records are current even under the original read-only check.
python3 workflow_tools/research_state.py "$human" --check AGENTS.md memory/checkpoint.md >/dev/null
test "$(git -C research rev-parse session/ask)" = "$pending"
echo 'PASS accepted clean advance and retained research branch'
# Preserve a second, unsubmitted task before replacing the clone.
git -C research switch -qc session/next
export GIT_AUTHOR_NAME="Synthetic agent" GIT_AUTHOR_EMAIL="agent@example.invalid"
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
echo 'Proposed sensitivity check' > research/sensitivity.md
git -C research add sensitivity.md
git -C research commit -qm 'Propose separate sensitivity check'
open_head=$(git -C research rev-parse HEAD)
echo "Pending session/next $open_head in archived-research. Next: check auction clearing price." >> memory/checkpoint.md
git -C memory commit -qam 'Preserve open task location'
mv research archived-research
git clone -q --no-local "$human" research
git -C research switch -qc session/resumed
test "$(git -C research rev-parse HEAD)" = "$(git -C "$human" rev-parse main)"
git -C research merge-base --is-ancestor "$pending" HEAD
test -f 'research/field note.txt'
test ! -e research/sensitivity.md
test "$(git -C wiki rev-parse HEAD)" = "$wiki_head"
grep -Fxq "Synthetic paper note" wiki/Papers/example.md
if git -C "$human" cat-file -e "$wiki_head" 2>/dev/null; then exit 1; fi
test "$(git -C archived-research rev-parse session/next)" = "$open_head"
grep -F "$open_head" memory/checkpoint.md
grep -F 'check auction clearing price' memory/checkpoint.md >/dev/null
git -C memory merge-base --is-ancestor "$memory_head" HEAD
if git -C "$human" cat-file -e "$memory_head" 2>/dev/null; then exit 1; fi
record
check >/dev/null
git -C memory commit -qam 'Record approved refreshed baseline'
echo "PASS recovered accepted and pending work, independent memory and matching refreshed records in $trial"
