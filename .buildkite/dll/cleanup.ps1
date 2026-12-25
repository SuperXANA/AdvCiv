$ErrorActionPreference = "Stop"
Write-Output "Scrubbing workspace build artifacts..."
Set-Location "R:\CvGameCoreDLL\Project"
$logToken = "codex-build-log-token.txt"
if (!(Test-Path -LiteralPath $logToken) -or
    (Get-Content -LiteralPath $logToken) -ne $BuildToken) {
  throw 'Build token missing or mismatched; workspace cleanup refused.'
}
$busy = @(Get-Process cl,link,nmake,MSBuild,fastdep -ErrorAction SilentlyContinue)
if ($busy.Count -ne 0) {
  throw 'Windows builder is still compiling; workspace cleanup refused.'
}
$cleanupDirs = @("Release", "Debug", "temp_files", "obj")
foreach ($dir in $cleanupDirs) {
  if (Test-Path $dir) {
    Remove-Item -Path $dir -Recurse -Force
    Write-Output "Successfully wiped: $dir"
  }
}
foreach ($name in @('..\CvGameCoreDLL.dll', '..\CvGameCoreDLL.pdb')) {
  if (Test-Path -LiteralPath $name -PathType Leaf) {
    Remove-Item -LiteralPath $name -Force
    Write-Output "Successfully wiped: $name"
  }
}
Remove-Item -LiteralPath $logToken -Force
Write-Output "Successfully wiped: $logToken"
