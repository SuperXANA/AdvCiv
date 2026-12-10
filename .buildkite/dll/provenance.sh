#!/usr/bin/env bash
set -euo pipefail

pipeline_dir=.buildkite
pins_file=$pipeline_dir/dll/pins.env
source_dir=CvGameCoreDLL
provenance=build-provenance.txt
rm -f "$provenance" expected-sources.txt actual-sources.txt source-hashes.diff source-verification.txt
printf '%s\n' "commit=$BUILDKITE_COMMIT" "configuration=$BUILD_CONFIGURATION" > "$provenance"
touch "$DLL_STATE_DIR/provenance-started"

fail() {
  printf 'provenance_error=%s\n' "$1" >> "$provenance"
  printf 'Error: %s\n' "$1" >&2
  exit 1
}

tmp=$(mktemp -d)
trap 'rc=$?; if (( rc != 0 )); then echo provenance_preflight=failed >> "$provenance"; fi; rm -rf -- "$tmp"; exit "$rc"' EXIT

# Read the four literal assignments as data. A branch name can contain shell
# metacharacters. Neither the file nor any right-hand side is shell code.
unset BASE_COMMIT_SHA FEATURE_COMMIT_SHA WORKFLOW_COMMIT_SHA FEATURE_SOURCE_REF
[[ -f "$pins_file" && ! -L "$pins_file" ]] || fail "Missing or nonregular $pins_file."
while IFS= read -r assignment || [[ -n "$assignment" ]]; do
  case "$assignment" in
    BASE_COMMIT_SHA=*|FEATURE_COMMIT_SHA=*|WORKFLOW_COMMIT_SHA=*|FEATURE_SOURCE_REF=*)
      key=${assignment%%=*}
      [[ ! ${!key+x} ]] || fail "Duplicate $key in $pins_file."
      printf -v "$key" '%s' "${assignment#*=}"
      ;;
    *) fail "Expected a literal pin assignment in $pins_file." ;;
  esac
done < "$pins_file"
for key in BASE_COMMIT_SHA FEATURE_COMMIT_SHA WORKFLOW_COMMIT_SHA FEATURE_SOURCE_REF; do
  [[ ${!key+x} ]] || fail "Missing $key in $pins_file."
done
printf '%s\n' "base=$BASE_COMMIT_SHA" "feature_source=$FEATURE_COMMIT_SHA" \
  "workflow_source=$WORKFLOW_COMMIT_SHA" "feature_source_ref=$FEATURE_SOURCE_REF" >> "$provenance"

for key in BASE_COMMIT_SHA FEATURE_COMMIT_SHA WORKFLOW_COMMIT_SHA; do
  pin=${!key}
  [[ "$pin" =~ ^[0-9a-f]{40}$ && "$pin" != 0000000000000000000000000000000000000000 ]] ||
    fail "$key must be a full lowercase commit SHA, not a placeholder, short SHA or ref."
done

# The upload job recorded the commit from which it read the pipeline.
upload_sha=$(buildkite-agent meta-data get dll-pipeline-upload-sha) ||
  fail 'Could not read the pipeline upload commit from Buildkite.'
checkout_sha=$(git rev-parse --verify HEAD)
printf '%s\n' "workflow_run_sha=$upload_sha" "checkout_sha=$checkout_sha" >> "$provenance"
[[ "$checkout_sha" == "$BUILDKITE_COMMIT" && "$checkout_sha" == "$upload_sha" ]] ||
  fail "Checkout $checkout_sha does not match build commit $BUILDKITE_COMMIT and pipeline upload commit $upload_sha."

if [[ "$FEATURE_SOURCE_REF" != pinned-snapshot ]]; then
  [[ "$FEATURE_SOURCE_REF" == refs/heads/* ]] && git check-ref-format "$FEATURE_SOURCE_REF" ||
    fail 'FEATURE_SOURCE_REF must be a full branch ref (refs/heads/...) or pinned-snapshot.'
  remote_tip=$(git ls-remote --exit-code --refs origin "$FEATURE_SOURCE_REF") ||
    fail "Could not resolve feature branch $FEATURE_SOURCE_REF on origin."
  [[ "$remote_tip" == *$'\t'"$FEATURE_SOURCE_REF" && "$remote_tip" != *$'\n'* ]] ||
    fail "Expected exactly one origin ref for $FEATURE_SOURCE_REF."
  observed_sha=${remote_tip%%$'\t'*}
  printf 'feature_ref_observed_sha=%s\n' "$observed_sha" >> "$provenance"
  [[ "$observed_sha" == "$FEATURE_COMMIT_SHA" ]] ||
    fail "Stale feature pin: $FEATURE_SOURCE_REF is at $observed_sha, but FEATURE_COMMIT_SHA is $FEATURE_COMMIT_SHA. Reassemble and update the pin."
fi

for key in BASE_COMMIT_SHA FEATURE_COMMIT_SHA WORKFLOW_COMMIT_SHA; do
  pin=${!key}
  if ! git cat-file -e "$pin" 2>/dev/null; then
    git fetch --no-tags --no-recurse-submodules --depth=1 origin "$pin" ||
      fail "Could not fetch $key ($pin) from origin."
  fi
  [[ "$(git cat-file -t "$pin")" == commit ]] || fail "$key ($pin) is not a commit."
done

# Include file modes, all scripts, the uploader and the YAML in the template check.
# Only the four right-hand sides in the data-only pin file may change.
git diff --quiet --no-ext-diff "$WORKFLOW_COMMIT_SHA" "$checkout_sha" -- \
  "$pipeline_dir" ":(exclude)$pins_file" || fail 'The .buildkite pipeline differs from the pinned template.'
normalize_pins() {
  sed -E 's/^(BASE_COMMIT_SHA|FEATURE_COMMIT_SHA|WORKFLOW_COMMIT_SHA|FEATURE_SOURCE_REF)=.*$/\1=/'
}
for commit in "$WORKFLOW_COMMIT_SHA" "$checkout_sha"; do
  mode=$(git ls-tree "$commit" -- "$pins_file" | cut -d ' ' -f1)
  [[ "$mode" == 100644 || "$mode" == 100755 ]] || fail "$commit lacks a regular tracked $pins_file."
  {
    echo "$mode"
    git show "$commit:$pins_file" | normalize_pins
  } > "$tmp/pins-$commit" || fail "Could not read $pins_file from $commit."
done
cmp -s "$tmp/pins-$WORKFLOW_COMMIT_SHA" "$tmp/pins-$checkout_sha" ||
  fail "$pins_file differs from the template outside its four pin values."

pipeline_status=$(git status --porcelain=v1 --untracked-files=all --ignored -- "$pipeline_dir") ||
  fail 'Could not check .buildkite worktree status.'
[[ -z "$pipeline_status" ]] || fail 'The .buildkite worktree is not clean.'

for commit in "$BASE_COMMIT_SHA" "$FEATURE_COMMIT_SHA" "$checkout_sha"; do
  [[ "$(git cat-file -t "$commit:$source_dir" 2>/dev/null)" == tree ]] ||
    fail "$commit does not contain a tracked $source_dir tree."
done
# Recreate the file overlay in an isolated Git index. The feature replaces
# matching baseline files. Every other baseline file stays in the expected tree.
expected_tree=$(
  export GIT_INDEX_FILE="$tmp/overlay.index"
  git read-tree "$BASE_COMMIT_SHA:$source_dir" &&
    git ls-tree -rz "$FEATURE_COMMIT_SHA:$source_dir" | git update-index -z --index-info &&
    git write-tree
) || fail 'Could not reconstruct the pinned baseline + feature overlay.'
assembled_tree=$(git rev-parse --verify "$checkout_sha:$source_dir")
printf '%s\n' "expected_dll_tree=$expected_tree" "checkout_dll_tree=$assembled_tree" >> "$provenance"
if [[ "$expected_tree" != "$assembled_tree" ]]; then
  git diff --no-renames --name-status "$expected_tree" "$assembled_tree" | tee -a "$provenance"
  fail 'Checked-out CvGameCoreDLL differs from the pinned baseline + feature overlay.'
fi
worktree_status=$(git status --porcelain=v1 --untracked-files=all --ignored -- "$source_dir") ||
  fail 'Could not check CvGameCoreDLL worktree status.'
[[ -z "$worktree_status" ]] ||
  fail 'CvGameCoreDLL worktree is not clean. Refusing to sync unverified files.'

printf '%s\n' "$FEATURE_COMMIT_SHA" > "$DLL_STATE_DIR/feature-sha"
echo 'provenance_preflight=passed' >> "$provenance"
