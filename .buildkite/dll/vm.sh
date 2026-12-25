#!/usr/bin/env bash
# The driver starts each phase in its own shell so errexit works inside the phase.
set -euo pipefail

vm_scripts=.buildkite/dll
case "${BUILD_CONFIGURATION:?}" in
  Release|Debug) CONFIG=$BUILD_CONFIGURATION ;;
  *) echo "Unexpected DLL build configuration: $BUILD_CONFIGURATION" >&2; exit 1 ;;
esac
# This token is used inside single-quoted literals in PowerShell and Cygwin SSH commands.
if [[ ! ${BUILD_TOKEN:?} =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo 'Invalid build token.' >&2
  exit 1
fi

case "${1:-}" in
  prepare)
    # Refuse to overwrite an already compiling Windows workspace.
    PREFLIGHT_SCRIPT='$ErrorActionPreference = "Stop"; $busy = @(Get-Process cl,link,nmake,MSBuild,fastdep -ErrorAction SilentlyContinue); if ($busy.Count -ne 0) { throw "Windows builder is already compiling; source sync refused." }; Write-Output $env:COMPUTERNAME'
    PREFLIGHT_ENCODED=$(printf '%s' "$PREFLIGHT_SCRIPT" | iconv -t UTF-16LE | base64 -w 0)
    WINDOWS_HOST=$(ssh -o IPQoS=throughput "Administrator@$WINDOWS_IP" \
      "powershell.exe -EncodedCommand $PREFLIGHT_ENCODED" | tr -d '\r\n')
    if [[ "${WINDOWS_HOST^^}" != "$EXPECTED_WINDOWS_HOST" ]]; then
      echo "Error: Expected Windows builder $EXPECTED_WINDOWS_HOST, reached '$WINDOWS_HOST'."
      exit 1
    fi
    printf 'Verified Windows builder: %s (%s)\n' "$WINDOWS_HOST" "$WINDOWS_IP"

    # Name under which THIS build's files will be archived later on:
    # ref name for readability, commit for identity, configuration because
    # Release and Debug can land on the same builder, and run id/attempt so
    # that a re-run never merges into an earlier attempt's folder.
    # The ref part is capped so the Windows path stays well below 260 chars.
    BUILD_KEY=$(printf '%s' "bk_${SAFE_REF_NAME:0:60}_${VERIFIED_FEATURE_SHA}_${CONFIG}_run${BUILD_RUN_ID}-${BUILD_ATTEMPT}" \
      | tr -c 'A-Za-z0-9._-' '_')
    printf '%s\n' "$BUILD_KEY" > "$DLL_STATE_DIR/build-key"

    # Archive whatever the previous build left on the RAM disk before the
    # rsync passes below delete and overwrite it. A failed backup stops the
    # job here, so nothing is ever replaced without a copy on C:.
    BACKUP_ENCODED=$({ printf "\$NewBuildKey = '%s'\n" "$BUILD_KEY"; cat "$vm_scripts/backup.ps1"; } \
      | iconv -t UTF-16LE | base64 -w 0)
    if ! ssh -o IPQoS=throughput "Administrator@$WINDOWS_IP" \
      "powershell.exe -EncodedCommand $BACKUP_ENCODED"; then
      echo 'Error: Backup of the previous build workspace failed; source sync refused.'
      exit 1
    fi

    # Delete stale top-level source files only. Excluded directories and
    # machine-local Project files are protected from this delete pass.
    rsync -avz --checksum --delete --blocking-io \
    -e "ssh -o IPQoS=throughput" \
    --include='/*.cpp' --include='/*.h' --include='/*.inl' --include='/*.c' \
    --exclude='/*' \
    ./CvGameCoreDLL/ Administrator@$WINDOWS_IP:"/cygdrive/r/cvgamecoredll"

    # Sync the complete pinned-base-plus-feature source overlay into the Windows Server's RAM Disk workspace.
    rsync -avz --checksum --blocking-io \
    -e "ssh -o IPQoS=throughput" \
    --exclude='/CvGameCoreDLL.dll' --exclude='/CvGameCoreDLL.pdb' \
    --exclude='/sqlite/' --exclude='/Project/*' \
    --exclude='/.git/*' \
    --exclude='/.github/*' \
    --include='*/' --include='*' --include='*.cpp' --include='*.h' --include='*.inl' --include='*.c' --exclude='*/' --exclude='*' \
    ./CvGameCoreDLL/ Administrator@$WINDOWS_IP:"/cygdrive/r/cvgamecoredll"

    # Preserve the VM's AdvCiv project; compile with this pinned copy beside it.
    rsync -avz --checksum --blocking-io -e "ssh -o IPQoS=throughput" \
      ./CvGameCoreDLL/Project/AdvCiv.vcxproj \
      "Administrator@$WINDOWS_IP:/cygdrive/r/cvgamecoredll/Project/ConflictAspects.vcxproj"

    # Confirm the complete set of vendor files. The Project directory has machine-local inputs.
    rsync -avz --checksum --delete --blocking-io -e "ssh -o IPQoS=throughput" \
      ./CvGameCoreDLL/sqlite/ "Administrator@$WINDOWS_IP:/cygdrive/r/cvgamecoredll/sqlite/"

    scope='root:.c,.cpp,.h,.inl+sqlite:all+BuildSQLite/Makefile.sqlite+Project/AdvCiv.vcxproj'
    printf '%s\n' "scope=$scope" 'algorithm=SHA256' 'status=collecting' > source-verification.txt
    (
      cd CvGameCoreDLL
      {
        find . -maxdepth 1 \( -iname '*.cpp' -o -iname '*.h' -o -iname '*.inl' -o -iname '*.c' \) -print0
        find ./sqlite -mindepth 1 -maxdepth 1 -print0
        printf '%s\0' ./BuildSQLite/Makefile.sqlite ./Project/AdvCiv.vcxproj
      } | while IFS= read -r -d '' file; do
        if [[ -L "$file" || ! -f "$file" || "$file" == *$'\n'* || "$file" == *$'\r'* || "$file" == *\\* ]]; then
          printf 'Unsupported source path: %q\n' "$file" >&2
          exit 1
        fi
        sha256sum -- "$file"
      done
    ) | LC_ALL=C sort -k2 > expected-sources.txt
    test -s expected-sources.txt

    # Encode the command for PowerShell
    ENCODED_SCRIPT=$(iconv -t UTF-16LE "$vm_scripts/hash-sources.ps1" | base64 -w 0)

    # Enumerate and hash the Windows files independently. Only the MANIFEST's CR characters are removed; source bytes are never altered.
    ssh -o IPQoS=throughput Administrator@$WINDOWS_IP \
    "powershell.exe -EncodedCommand $ENCODED_SCRIPT" \
    | tr -d '\r' | LC_ALL=C sort -k2 > actual-sources.txt
    test -s actual-sources.txt

    if ! diff -u expected-sources.txt actual-sources.txt > source-hashes.diff; then
      printf '%s\n' 'status=failed' >> source-verification.txt
      cat source-hashes.diff
      echo 'Error: Windows source names or SHA-256 hashes differ; build refused.'
      exit 1
    fi
    printf '%s\n' 'status=passed' >> source-verification.txt

    # Append transfer metadata to the provenance verified before Windows sync.
    printf '%s\n' 'compiler=_MSC_VER_1310' "runner=$BUILDKITE_AGENT_NAME" "windows_host=$WINDOWS_HOST" "windows_ip=$WINDOWS_IP" \
      "run_id=$BUILD_RUN_ID" "run_attempt=$BUILD_ATTEMPT" "build_token=$BUILD_TOKEN" \
      "host_backup_dir=C:\\Civ4SDK\\Civ4BuildBackups\\$BUILD_KEY" >> build-provenance.txt
    # Add hash verification to build provenance
    {
      printf '%s\n' 'source_hash_algorithm=SHA256' \
      "source_scope=$scope" \
      'source_manifest_format=sha256sum-v1' 'source_hash_verification=passed'
      printf 'expected_sources_manifest_sha256=%s\n' \
      "$(sha256sum expected-sources.txt | cut -d ' ' -f 1)"
      printf 'actual_sources_manifest_sha256=%s\n' \
      "$(sha256sum actual-sources.txt | cut -d ' ' -f 1)"
    } >> build-provenance.txt
    ;;
  compile)
    # Encode the command for PowerShell
    ENCODED_SCRIPT=$(iconv -t UTF-16LE "$vm_scripts/compile.ps1" | base64 -w 0)
    # Cleanup is allowed only after we have entered the build invocation.
    touch "$DLL_STATE_DIR/build-started"

    # Connect to local Windows Server builder virtual machine and start the build remotely
    ssh Administrator@$WINDOWS_IP "powershell.exe -Command \"& ([scriptblock]::Create([System.Text.Encoding]::Unicode.GetString([System.Convert]::FromBase64String('$ENCODED_SCRIPT')))) -cfg '$CONFIG' -BuildToken '$BUILD_TOKEN'\""

    # Publish before any artifact transfers. Never treat partial SSH output as
    # a successful build, even if the Windows backup runs after a failure.
    ssh -o IPQoS=throughput "Administrator@$WINDOWS_IP" \
      "cd /cygdrive/r/cvgamecoredll && bash -s -- '$CONFIG' '$BUILD_TOKEN'" \
      < "$vm_scripts/publish.sh" | tr -d '\r' > "$DLL_STATE_DIR/windows.tmp"
    test -s "$DLL_STATE_DIR/windows.tmp"
    mv "$DLL_STATE_DIR/windows.tmp" "$DLL_STATE_DIR/windows.sha256"
    ;;
  copy-logs)
    # Stage files for Buildkite artifact upload
    mkdir -p artifacts
    rm -f ./artifacts/*.log

    REMOTE_LOG_TOKEN=$(ssh -o IPQoS=throughput Administrator@$WINDOWS_IP \
      'cat /cygdrive/r/cvgamecoredll/project/codex-build-log-token.txt' | tr -d '\r\n')
    if [ "$REMOTE_LOG_TOKEN" != "$BUILD_TOKEN" ]; then
      echo 'Error: Current build log token is missing or mismatched; refusing stale logs.'
      exit 1
    fi

    # Get the build log that MSBUild created - local build with updated msbuild cmd verified that these were created in source R:/CvGameCoreDLL/Project
    for LOG in Build.log JustErrors.log JustWarnings.log BuildTiming.log; do
      if ! scp "Administrator@$WINDOWS_IP:/cygdrive/r/cvgamecoredll/project/$LOG" ./artifacts/; then
        echo "Warning: No current $LOG could be copied."
      fi
    done
    ;;
  copy-dll)
    # Stage files for Buildkite artifact upload
    mkdir -p artifacts
    # Remove earlier local binaries before starting a new transfer.
    rm -f ./artifacts/CvGameCoreDLL.dll ./artifacts/CvGameCoreDLL.pdb ./artifacts/output-checksums.txt

    # Get the game DLL file - known-working source location
    scp Administrator@$WINDOWS_IP:/cygdrive/r/cvgamecoredll/project/$CONFIG/CvGameCoreDLL.dll ./artifacts/CvGameCoreDLL.dll
    # Get the PDB file if this is a Debug build - known-working source location
    if [ "$CONFIG" = "Debug" ]; then
      scp Administrator@$WINDOWS_IP:/cygdrive/r/cvgamecoredll/project/temp_files/$CONFIG/CvGameCoreDLL.pdb ./artifacts/CvGameCoreDLL.pdb
      test -s ./artifacts/CvGameCoreDLL.pdb
    fi

    test -s ./artifacts/CvGameCoreDLL.dll
    # Hash the same DLL, symbols and logs on the builder and in the upload directory.
    remote_files=("$CONFIG/CvGameCoreDLL.dll")
    if [[ "$CONFIG" == Debug ]]; then
      remote_files+=("temp_files/$CONFIG/CvGameCoreDLL.pdb")
    fi
    for log in Build.log JustErrors.log JustWarnings.log BuildTiming.log; do
      if [[ -f "artifacts/$log" ]]; then
        remote_files+=("$log")
      fi
    done

    # Recheck the published binaries against the post-link hashes before
    # emitting the original portable manifest from the Project files.
    ssh -o IPQoS=throughput "Administrator@$WINDOWS_IP" \
      "cd /cygdrive/r/cvgamecoredll && test \"\$(tr -d '\r\n' < Project/codex-build-log-token.txt)\" = '$BUILD_TOKEN' && sha256sum -c - >&2 && cd Project && sha256sum -b -- ${remote_files[*]}" \
      < "$DLL_STATE_DIR/windows.sha256" \
      | tr -d '\r' | sed -E 's@^([[:xdigit:]]{64}) [ *](.*/)?([^/]+)$@\1  \3@' > artifacts/output-checksums.txt
    (cd artifacts && sha256sum --strict -c output-checksums.txt)
    ;;
  backup)
    # Empty key = back up only; the workspace keeps this build's stamp.
    ENCODED_SCRIPT=$({ printf '%s\n' "\$NewBuildKey = ''"; cat "$vm_scripts/backup.ps1"; } \
      | iconv -t UTF-16LE | base64 -w 0)
    ssh -o IPQoS=throughput "Administrator@$WINDOWS_IP" "powershell.exe -EncodedCommand $ENCODED_SCRIPT"
    # A failed compile still gets a diagnostic backup. For a published build,
    # verify the actual C: copies before allowing cleanup of the RAM disk.
    if [[ -f "$DLL_STATE_DIR/windows.sha256" ]]; then
      BUILD_KEY=$(cat "$DLL_STATE_DIR/build-key")
      [[ $BUILD_KEY =~ ^[A-Za-z0-9_][A-Za-z0-9._-]{0,159}$ ]]
      ssh -o IPQoS=throughput "Administrator@$WINDOWS_IP" \
        "cd /cygdrive/c/Civ4SDK/Civ4BuildBackups/$BUILD_KEY && sha256sum -c -" \
        < "$DLL_STATE_DIR/windows.sha256"
    fi
    ;;
  cleanup)
    # Encode the command for PowerShell
    ENCODED_SCRIPT=$({ printf "\$BuildToken = '%s'\n" "$BUILD_TOKEN"; cat "$vm_scripts/cleanup.ps1"; } \
      | iconv -t UTF-16LE | base64 -w 0)

    # Execute remotely over SSH
    ssh Administrator@$WINDOWS_IP "powershell -EncodedCommand $ENCODED_SCRIPT"

    # Clean up the pulled local data on the Linux orchestrator VM so subsequent runs start completely fresh without old DLL state.
    rm -f ./artifacts/CvGameCoreDLL.dll ./artifacts/CvGameCoreDLL.pdb  ./artifacts/*.log \
      ./build-provenance.txt ./expected-sources.txt ./actual-sources.txt \
     ./source-hashes.diff ./source-verification.txt ./artifacts/output-checksums.txt
    ;;
  *)
    echo "Usage: $0 {prepare|compile|copy-logs|copy-dll|backup|cleanup}" >&2
    exit 2
    ;;
esac
