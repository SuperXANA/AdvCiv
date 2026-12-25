$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
try {
  $root = 'R:\CvGameCoreDLL'
  $projectDir = Join-Path $root 'Project'
  $backupRoot = 'C:\Civ4SDK\Civ4BuildBackups'
  $stampPath = Join-Path $projectDir 'build-backup-stamp.txt'
  if (-not (Test-Path -LiteralPath $projectDir -PathType Container)) {
    throw ('Builder workspace ' + $projectDir + ' is missing; backup refused.')
  }
  # A running compiler holds files open and is still writing outputs.
  $busy = @(Get-Process cl,link,nmake,MSBuild,fastdep -ErrorAction SilentlyContinue)
  if ($busy.Count -ne 0) {
    throw 'Windows builder is still compiling; backup refused.'
  }
  # Which build owns the files currently on the RAM disk? The key ends up
  # in a path, so anything outside a strict character set is rejected.
  $key = $null
  if (Test-Path -LiteralPath $stampPath -PathType Leaf) {
    $key = ([string](@(Get-Content -LiteralPath $stampPath) + '')[0]).Trim()
    if ($key -notmatch '^[A-Za-z0-9_][A-Za-z0-9._-]{0,159}$') { $key = $null }
  }
  if (-not $key) {
    # No usable stamp: files left by a build from before this backup
    # existed. Keep them anyway, under a timestamped name.
    $sourceExtensions = @('.c', '.cpp', '.h', '.inl')
    $leftovers = @(Get-ChildItem -LiteralPath $root -Force | Where-Object { -not $_.PSIsContainer -and $sourceExtensions -contains $_.Extension.ToLowerInvariant() })
    if ($leftovers.Count -ne 0) {
      $key = 'unstamped_' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss') + 'Z'
    }
  }
  if ($key) {
    $dest = Join-Path $backupRoot $key
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    # Copy sources, Project files, logs, DLL and PDB. Compiler
    # intermediates are skipped: they are rebuilt by every build and are
    # by far the largest files, so keeping them would fill C: quickly.
    # Never add /MIR or /PURGE here: the same folder is topped up twice
    # (after the build and again before the next sync), and by the second
    # pass the cleanup step has already removed the DLL from the RAM disk.
    & robocopy.exe $root $dest /E /COPY:DAT /R:2 /W:2 /XJ /XF *.obj *.pch *.ilk *.idb /NP /NFL /NDL /NJH
    # Robocopy exit codes are a bit mask; 8 and above mean a failed copy.
    if ($LASTEXITCODE -ge 8) {
      throw ('Backup to ' + $dest + ' failed (robocopy exit code ' + $LASTEXITCODE + ').')
    }
    [Console]::WriteLine('Backed up ' + $root + ' to ' + $dest)
  } else {
    [Console]::WriteLine('Nothing to back up in ' + $root)
  }
  if ($NewBuildKey) {
    # Everything from the previous build is now safe on C:. Remove its
    # outputs and logs so that, if this job dies before its own build
    # starts, they are not later archived under this job's name.
    foreach ($dir in @('Release', 'Debug', 'temp_files', 'obj')) {
      $outputDir = Join-Path $projectDir $dir
      if (Test-Path -LiteralPath $outputDir) { Remove-Item -LiteralPath $outputDir -Recurse -Force }
    }
    foreach ($name in @('Build.log', 'JustErrors.log', 'JustWarnings.log', 'BuildTiming.log', 'codex-build-log-token.txt')) {
      $stalePath = Join-Path $projectDir $name
      if (Test-Path -LiteralPath $stalePath) { Remove-Item -LiteralPath $stalePath -Force }
    }
    # Never stamp the previous build's root copies as this build's outputs.
    foreach ($name in @('CvGameCoreDLL.dll', 'CvGameCoreDLL.pdb')) {
      $stalePath = Join-Path $root $name
      if (Test-Path -LiteralPath $stalePath -PathType Leaf) { Remove-Item -LiteralPath $stalePath -Force }
    }
    Set-Content -LiteralPath $stampPath -Encoding ASCII $NewBuildKey
    [Console]::WriteLine('Workspace stamped for build ' + $NewBuildKey)
  }
  exit 0
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
