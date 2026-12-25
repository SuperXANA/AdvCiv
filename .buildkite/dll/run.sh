#!/usr/bin/env bash
# One Buildkite command job owns this checkout and its paired Windows VM.
set -euo pipefail

case "${BUILDKITE_AGENT_NAME:?}" in
  civ4-build-runner)   WINDOWS_IP=192.168.2.252; EXPECTED_WINDOWS_HOST=CIV4-BUILD-SYS ;;
  civ4-build-runner-2) WINDOWS_IP=192.168.2.238; EXPECTED_WINDOWS_HOST=CIV4-BUILD-SYS2 ;;
  *) printf 'Unexpected Linux agent %s. No builder selected.\n' "$BUILDKITE_AGENT_NAME" >&2; exit 1 ;;
esac
case "${BUILD_CONFIGURATION:?}" in
  Release|Debug) ;;
  *) printf 'Unknown configuration %s\n' "$BUILD_CONFIGURATION" >&2; exit 1 ;;
esac
printf 'Agent %s is paired with %s (%s)\n' "$BUILDKITE_AGENT_NAME" "$EXPECTED_WINDOWS_HOST" "$WINDOWS_IP"

BUILD_RUN_ID=${BUILDKITE_BUILD_NUMBER:?}
retry_count=${BUILDKITE_RETRY_COUNT:-0}
if [[ ! $BUILD_RUN_ID =~ ^[0-9]+$ || ! $retry_count =~ ^[0-9]+$ ]]; then
  echo 'Invalid Buildkite build number or retry count.' >&2
  exit 1
fi
BUILD_ATTEMPT=$((10#$retry_count + 1))
BUILD_TOKEN="bk-${BUILD_RUN_ID}-${BUILD_ATTEMPT}-${BUILD_CONFIGURATION}-${BUILDKITE_COMMIT:?}-${BUILDKITE_JOB_ID:?}"
SAFE_REF_NAME=${BUILDKITE_BRANCH:?}
SAFE_REF_NAME=${SAFE_REF_NAME//\//-}
# These names also go into the Buildkite artifact CLI's glob expressions.
SAFE_REF_NAME=$(printf '%s' "$SAFE_REF_NAME" | LC_ALL=C tr -c 'A-Za-z0-9._-' '_')
artifact_suffix="${BUILD_CONFIGURATION}-${SAFE_REF_NAME:0:100}-${BUILDKITE_COMMIT}-attempt-${BUILD_ATTEMPT}"
DLL_STATE_DIR=$(mktemp -d)
trap 'rm -rf -- "$DLL_STATE_DIR"' EXIT
export BUILD_RUN_ID BUILD_ATTEMPT BUILD_TOKEN SAFE_REF_NAME DLL_STATE_DIR WINDOWS_IP EXPECTED_WINDOWS_HOST

# Return the step's status for branching, and retain the first failure for Buildkite.
result=0
interrupted=0
on_signal() {
  interrupted=$1
  if (( result == 0 )); then result=$interrupted; fi
}
# Use the agent's cancellation grace period for the same post-build stages.
# If the agent force-stops, the next pre-sync backup handles the remaining files.
trap 'on_signal 143' TERM
trap 'on_signal 130' INT
stage() {
  local label=$1 status
  shift
  printf '\n--- %s\n' "$label"
  if "$@"; then return 0; else status=$?; fi
  printf 'Stage "%s" failed (exit %s).\n' "$label" "$status" >&2
  if (( result == 0 )); then result=$status; fi
  return "$status"
}

# Buildkite stores individual files under their upload paths. Stage each original
# named set in a private directory and upload it synchronously before VM cleanup.
upload_set() {
  local group="$1-$artifact_suffix" count=0 file
  shift
  mkdir -p -- "$DLL_STATE_DIR/$group" || return 1
  for file in "$@"; do
    [[ -f $file ]] || continue
    cp -- "$file" "$DLL_STATE_DIR/$group/" || return 1
    ((count+=1))
  done
  if (( count == 0 )); then
    printf 'No current files to upload for %s.\n' "$group" >&2
    return 1
  fi
  if [[ $group == CvGameCoreDLL-* ]]; then
    # Check the exact files Buildkite will read, including the last local copy.
    (cd "$DLL_STATE_DIR/$group" && sha256sum --strict -c output-checksums.txt) || return 1
  fi
  (cd "$DLL_STATE_DIR" && buildkite-agent artifact upload "$group/*")
}

vm=(bash .buildkite/dll/vm.sh)
compiled=false
copied_logs=false
if stage 'Verify DLL build provenance' bash .buildkite/dll/provenance.sh && (( interrupted == 0 )); then
  VERIFIED_FEATURE_SHA=$(cat "$DLL_STATE_DIR/feature-sha")
  export VERIFIED_FEATURE_SHA
  if stage 'Back up, sync and verify sources' "${vm[@]}" prepare && (( interrupted == 0 )); then
    if stage 'Build DLL via MSBuild' "${vm[@]}" compile; then compiled=true; fi
  fi
fi

if [[ -f $DLL_STATE_DIR/build-started ]]; then
  if stage 'Copy current build logs' "${vm[@]}" copy-logs; then
    copied_logs=true
    if [[ $compiled == false ]]; then
      stage 'Upload compiler failure logs' upload_set compilation-failure-artifacts artifacts/*.log || :
    fi
  fi
fi
if [[ -f $DLL_STATE_DIR/provenance-started ]]; then
  stage 'Upload source verification diagnostics' upload_set source-verification \
    expected-sources.txt actual-sources.txt source-hashes.diff source-verification.txt build-provenance.txt || :
fi
if [[ $compiled == true && $copied_logs == true ]]; then
  if stage 'Copy DLL and verify output checksums' "${vm[@]}" copy-dll; then
    stage 'Upload compiled DLL' upload_set CvGameCoreDLL \
      artifacts/CvGameCoreDLL.dll artifacts/CvGameCoreDLL.pdb artifacts/output-checksums.txt artifacts/*.log || :
  fi
fi
if [[ -f $DLL_STATE_DIR/build-started ]]; then
  if stage 'Back up finished build on Windows' "${vm[@]}" backup; then
    stage 'Clean up RAM disk build files' "${vm[@]}" cleanup || :
  fi
fi
exit "$result"
