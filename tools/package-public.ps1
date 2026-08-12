<#!
.SYNOPSIS
    Create a public source archive without local runtime data or credentials.

.DESCRIPTION
    The project directory contains local SQLite databases, sessions, .env files,
    and Windows DPAPI secret storage.  Compressing the whole directory would
    copy those files to another computer.  This script archives only files
    tracked by Git, so ignored runtime data cannot enter the public package.

    Run this after committing the code you want to publish.
#>
[CmdletBinding()]
param(
    [string]$Output = "",
    [switch]$AllowDirty
)

$ErrorActionPreference = "Stop"
$repo = (git rev-parse --show-toplevel).Trim()
if (-not $repo) { throw "Not a Git repository." }
Set-Location $repo

if (-not $AllowDirty) {
    $dirty = git status --porcelain
    if ($dirty) {
        throw "Working tree has uncommitted changes. Commit first or use -AllowDirty explicitly."
    }
}

if (-not $Output) {
    $branch = (git branch --show-current).Trim()
    if (-not $branch) { $branch = "source" }
    $safeBranch = $branch -replace '[^A-Za-z0-9._-]', '-'
    $Output = Join-Path $repo ("nanoclaw-{0}.zip" -f $safeBranch)
}
$Output = [IO.Path]::GetFullPath($Output)
$parent = Split-Path -Parent $Output
New-Item -ItemType Directory -Force -Path $parent | Out-Null

# git archive includes only committed/tracked files; ignored local data is excluded.
git archive --format=zip --output="$Output" HEAD
if ($LASTEXITCODE -ne 0) { throw "git archive failed." }

Add-Type -AssemblyName System.IO.Compression.FileSystem
$forbidden = @(
    '(^|/)\.env$',
    '^(data|workspace|outputs|projects)/',
    '^agent/business/data/',
    '(^|/).*\.((db)|(sqlite)|(sqlite3)|(db-wal)|(db-shm))$',
    '(^|/)email_secrets\.dpapi\.json$',
    '(^|/)session-secret\.key$',
    '(^|/)__pycache__/'
)
$entries = [IO.Compression.ZipFile]::OpenRead($Output)
try {
    $bad = @($entries.Entries | Where-Object {
        $name = $_.FullName
        $forbidden | Where-Object { $name -match $_ }
    } | Select-Object -ExpandProperty FullName -Unique)
} finally {
    $entries.Dispose()
}
if ($bad.Count -gt 0) {
    Remove-Item -LiteralPath $Output -Force
    throw ("Archive contains forbidden files:`n" + ($bad -join "`n"))
}

Write-Host "Created public source archive: $Output"
Write-Host "Only Git-tracked files are included; local mailbox data, mail records, databases, .env files, and secrets are excluded."
