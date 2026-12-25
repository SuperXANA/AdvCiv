#!/usr/bin/env bash
# Run over Cygwin SSH in R:\CvGameCoreDLL after a successful MSBuild.
# stdout is a sha256sum manifest relative to both the RAM disk and its backup.
set -euo pipefail
cfg=${1:?}
token=${2:?}
case "$cfg" in Release|Debug) ;; *) exit 1 ;; esac
if [[ $(tr -d '\r\n' < Project/codex-build-log-token.txt) != "$token" ]]; then
  echo 'Build token mismatch; refusing to publish Windows binaries.' >&2
  exit 1
fi

dll=CvGameCoreDLL.dll
pdb=CvGameCoreDLL.pdb
linked="Project/temp_files/$cfg"
files=("Project/$cfg/$dll")
if [[ $cfg == Debug ]]; then files+=("$linked/$pdb"); fi

# The makefile copies link.exe's output to Project/<cfg>. Check that copy
# before publishing anything. Never select a binary by age or fall back to root.
records=()
for src in "${files[@]}"; do
  if [[ ! -f $src || ! -s $src || -L $src ]]; then
    echo "Missing or invalid build output: $src" >&2
    exit 1
  fi
  digest=$(sha256sum -b -- "$src")
  digest=${digest%% *}
  records+=("$digest *$src" "$digest *${src##*/}")
  if [[ $src == "Project/$cfg/$dll" ]]; then
    printf '%s *%s\n' "$digest" "$linked/$dll" | sha256sum -c - >&2
    records+=("$digest *$linked/$dll")
  fi
done

# Remove any old names first, including Debug symbols on a Release build.
rm -f -- "$dll" "$pdb"
# Failed jobs are archived too. Keep a failed or partial copy out of the backup.
trap 'rm -f -- "$dll" "$pdb"' EXIT
for src in "${files[@]}"; do
  cp -- "$src" .
done
printf '%s\n' "${records[@]}" | sha256sum -c - >&2
printf '%s\n' "${records[@]}"
trap - EXIT
