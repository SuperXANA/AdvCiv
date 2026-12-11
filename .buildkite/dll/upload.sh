#!/usr/bin/env bash
# Run in the pipeline's initial command job, after the normal agent checkout.
set -euo pipefail

skip() { printf '%s\n' "$1"; exit 0; }
fail() { printf 'Error: %s\n' "$1" >&2; exit 1; }

case "${BUILDKITE_SOURCE:?}" in
  ui|api) source_kind=manual ;;
  webhook) source_kind=push ;;
  *) skip "Skipping build source $BUILDKITE_SOURCE." ;;
esac
if [[ -n ${BUILDKITE_REBUILT_FROM_BUILD_ID:-} ]]; then
  source_kind=manual
fi
if [[ $source_kind == push ]]; then
  [[ ${BUILDKITE_GITHUB_EVENT:-} == push ]] || skip 'Skipping non-push webhook.'
  [[ -z ${BUILDKITE_TAG:-} && ${BUILDKITE_PULL_REQUEST:-false} == false ]] ||
    skip 'Skipping tag or pull-request build.'
  case "${BUILDKITE_BRANCH:?}" in
    dll-build|dll-build-ChatGPT) skip "Skipping push to template branch $BUILDKITE_BRANCH." ;;
  esac
fi

sha=$(git rev-parse --verify 'HEAD^{commit}')
[[ $sha == "${BUILDKITE_COMMIT:?}" ]] || fail 'Checkout differs from the resolved Buildkite build commit.'

if [[ $source_kind == push ]]; then
  # A regular multi-commit push compares the original and final trees.
  # HEAD^ would miss edits made before the last commit in the push.
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  base=''
  if buildkite-agent meta-data get buildkite:webhook > "$tmp/event" && [[ -s $tmp/event ]]; then
    command -v jq >/dev/null || fail 'Install jq on the Linux controller to read GitHub push payloads.'
    jq -e 'type == "object"' "$tmp/event" >/dev/null || fail 'Malformed GitHub webhook.'
    if jq -e '.deleted == true' "$tmp/event" >/dev/null; then
      skip 'Skipping deleted branch.'
    fi
    jq -e --arg ref "refs/heads/$BUILDKITE_BRANCH" --arg sha "$sha" \
      '.ref == $ref and .after == $sha' "$tmp/event" >/dev/null ||
      fail 'GitHub push ref or tip differs from the Buildkite checkout.'
    before=$(jq -r '.before' "$tmp/event")
    count=$(jq -r 'if (.commits | type) == "array" then (.commits | length) else -1 end' "$tmp/event")
    if (( count > 1000 )); then
      echo 'Push exceeds 1,000 commits. Scheduling both DLL configurations.'
    elif [[ $before == 0000000000000000000000000000000000000000 ]]; then
      if (( count == 0 )); then skip 'New branch introduced no pushed commits.'; fi
      # Verify the pushed set before deriving its boundary. The webhook's order
      # is immaterial. Complex ancestry or shallow history takes the build path.
      if (( count > 0 )) && [[ $(git rev-parse --is-shallow-repository) == false ]]; then
        jq -r '.commits[].id' "$tmp/event" | LC_ALL=C sort > "$tmp/pushed"
        git rev-list --first-parent "--max-count=$count" "$sha" > "$tmp/chain"
        LC_ALL=C sort "$tmp/chain" > "$tmp/chain-sorted"
        if cmp -s "$tmp/pushed" "$tmp/chain-sorted"; then
          oldest=$(tail -n 1 "$tmp/chain")
          parents=$(git show -s --format=%P "$oldest")
          if [[ -z $parents ]]; then
            base=$(git hash-object -w -t tree --stdin < /dev/null)
          elif [[ $parents =~ ^[0-9a-f]{40}$ ]]; then
            base=$parents
          fi
        fi
      fi
    elif [[ $before =~ ^[0-9a-f]{40}$ ]]; then
      if git cat-file -e "${before}^{commit}" 2>/dev/null ||
          git fetch --no-tags --no-recurse-submodules origin "$before"; then
        base=$before
      fi
    fi
  fi
  if [[ -n $base ]]; then
    if git diff --quiet --no-ext-diff --no-renames "$base" "$sha" -- \
        CvGameCoreDLL/ .buildkite/ .github/workflows/auto-dll-build.yml; then
      skip 'No DLL sources or build workflow files changed in this push.'
    else
      rc=$?
      (( rc == 1 )) || fail "Git could not compare push trees (exit $rc)."
    fi
  else
    echo 'No exact diff range available or filtering bypassed. Scheduling the DLL build.'
  fi
fi

# Upload the versioned definition from the same Git object that the matrix
# records in its provenance. A changed branch tip cannot change this upload.
buildkite-agent meta-data set dll-pipeline-upload-sha "$sha"
git show "$sha:.buildkite/pipeline.yml" | buildkite-agent pipeline upload
