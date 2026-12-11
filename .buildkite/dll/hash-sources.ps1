$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
try {
  [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding
  if ($PSVersionTable.PSVersion.Major -lt 4) {
    throw 'Source verification requires Windows PowerShell 4.0 or newer.'
  }
  $root = 'R:\CvGameCoreDLL'
  $extensions = @('.cpp', '.h', '.inl', '.c')
  function Get-CheckedDirectory([string]$path) {
    $item = Get-Item -LiteralPath $path -Force
    if (-not $item.PSIsContainer -or
        ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
      throw ('Not a plain source directory: ' + $item.FullName)
    }
    return $item
  }
  function Write-SourceHash($file, [string]$relativePath) {
    if ($file.PSIsContainer -or
        ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
      throw ('Not a plain source file: ' + $file.FullName)
    }
    if ($relativePath -match '[\r\n\\]') {
      throw ('Unsupported source path: ' + $file.FullName)
    }
    $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
    [Console]::WriteLine(('{0}  ./{1}' -f $hash.ToLowerInvariant(), $relativePath))
  }
  $rootDir = Get-CheckedDirectory $root
  $vendorDir = Get-CheckedDirectory (Join-Path $rootDir.FullName 'sqlite')
  $buildDir = Get-CheckedDirectory (Join-Path $rootDir.FullName 'BuildSQLite')
  $projectDir = Get-CheckedDirectory (Join-Path $rootDir.FullName 'Project')
  $rootFiles = @(Get-ChildItem -LiteralPath $rootDir.FullName -Force | Where-Object { $extensions -contains $_.Extension.ToLowerInvariant() })
  $vendorFiles = @(Get-ChildItem -LiteralPath $vendorDir.FullName -Force)
  if ($rootFiles.Count -eq 0 -or $vendorFiles.Count -eq 0) {
    throw 'Missing game or SQLite sources.'
  }
  foreach ($file in $rootFiles) {
    Write-SourceHash $file $file.Name
  }
  foreach ($file in $vendorFiles) {
    Write-SourceHash $file ('sqlite/' + $file.Name)
  }
  Write-SourceHash (Get-Item -LiteralPath (Join-Path $buildDir.FullName 'Makefile.sqlite') -Force) 'BuildSQLite/Makefile.sqlite'
  Write-SourceHash (Get-Item -LiteralPath (Join-Path $projectDir.FullName 'ConflictAspects.vcxproj') -Force) 'Project/AdvCiv.vcxproj'
  exit 0
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
