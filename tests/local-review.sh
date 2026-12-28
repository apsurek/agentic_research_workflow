#!/bin/sh
# Run in a disposable installed workspace, including a path with a space.
set -eu
package=$(cd "$(dirname "$0")/.." && pwd)
trial=$(mktemp -d)
trial=$(cd "$trial" && pwd -P)
trap 'rm -rf "$trial"' EXIT
human="$trial/human checkout"
workspace="$trial/agent workspace"
export GIT_AUTHOR_NAME=Trial GIT_AUTHOR_EMAIL=trial@example.invalid
export GIT_COMMITTER_NAME=Trial GIT_COMMITTER_EMAIL=trial@example.invalid
mkdir -p "$workspace/workflow_tools" "$workspace/memory"
git init -qb main "$human"
git -C "$human" commit -q --allow-empty -m Base
git clone -q --no-local "$human" "$workspace/research"
cd "$workspace"
git init -qb checkpoints memory
git init -qb literature wiki
mkdir -p test_space tex-build
cp "$package/WORKFLOW.md" .
cp "$package/PROJECT.template.md" PROJECT.md
cp "$package/PROJECT.template.json" PROJECT.json
cp "$package/workflow_tools/workspace.py" "$package/workflow_tools/research_state.py" workflow_tools/
cp -R "$package/workflow_tools/check-baseline" "$package/workflow_tools/prepare-local-review" workflow_tools/
python3 workflow_tools/research_state.py "$human" > AGENTS.md
cp AGENTS.md memory/checkpoint.md
helper=workflow_tools/prepare-local-review/scripts/handoff.py
git -C research switch -qc session/test
python3 "$helper" "$human" | grep -q 'No commits'
git -C research commit -q --allow-empty -m 'Earlier pending work'
task=$(git -C research rev-parse HEAD)
echo tested > research/example
git -C research add example
git -C research commit -qm 'Current task'
head=$(git -C research rev-parse HEAD)
base=$(git -C "$human" rev-parse main)
(cd research && python3 "../$helper" "$human" --task-base "$task") > handoff
(cd "$trial" && python3 "$workspace/$helper" "$human" --workspace "$workspace" --task-base "$task") > outside
cmp handoff outside
test "$(git -C "$human" rev-parse main)" = "$base"
test -z "$(git -C "$human" branch --list 'review/*')"
grep -Fq "git diff $task..$head" handoff
grep -Fq "git diff $base..$head" handoff
# Execute the emitted shell blocks as a simulated human in the fixture only.
sed -n '/^cd /,/^$/p' handoff | sh >/dev/null
test "$(git -C "$human" rev-parse review/test)" = "$head"
(cd "$human" && sed -n '/^git switch main/,$p' "$workspace/handoff" | sh) >/dev/null
test "$(git -C "$human" rev-parse main)" = "$head"
test -z "$(git -C "$human" branch --list review/test)"
python3 workflow_tools/research_state.py "$human" --check AGENTS.md memory/checkpoint.md --accept-clean-advance | grep -q 'Accepted clean'
git -C research commit -q --allow-empty -m 'Later work'
git -C "$human" branch review/test "$head"
git -C "$human" switch -q review/test
git -C "$human" commit -q --allow-empty -m 'Different proposal history'
git -C "$human" switch -q main
if python3 "$helper" "$human"; then exit 1; fi
python3 "$helper" "$human" --review-name review/test-revised >/dev/null
echo 'PASS: no-diff, cumulative handoff, fetch, fast-forward, cleanup, clean advance and rewritten proposal'
