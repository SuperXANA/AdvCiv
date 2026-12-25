$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0
try {
  [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding
  if ($PSVersionTable.PSVersion.Major -lt 4) {
    throw 'Source verification requires Windows PowerShell 4.0 or newer.'
  }
  $root = 'R:\CvGameCoreDLL'
  $extensions = @('.cpp', '.h', '.inl', '.c')
  $files = @(Get-ChildItem -LiteralPath $root -Force | Where-Object { -not $_.PSIsContainer -and $extensions -contains $_.Extension.ToLowerInvariant() })
  if ($files.Count -eq 0) {
    throw 'No root source files found on the Windows builder.'
  }
  foreach ($file in $files) {
    if (($file.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
      throw ('Source reparse point is not permitted: ' + $file.FullName)
    }
    if ($file.Name -match '[\r\n\\]') {
      throw ('Unsupported source path: ' + $file.FullName)
    }
    $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash
    # Match GNU sha256sum's text record, not its formatted PowerShell table.
    [Console]::WriteLine(('{0}  ./{1}' -f $hash.ToLowerInvariant(), $file.Name))
  }
  exit 0
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 1
}
