param([string]$Python)

$ErrorActionPreference = 'Stop'
$environmentPath = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'NegotiationResearch/SearchComplexity/python312'
$kernel = Join-Path $environmentPath 'Scripts/python.exe'
if (-not (Test-Path -LiteralPath $kernel)) {
    if ($Python) {
        & $Python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))"
        if ($LASTEXITCODE -ne 0) { throw 'Choose a Python 3.12 executable with -Python.' }
        & $Python -m venv $environmentPath
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -m venv $environmentPath
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))"
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 or pass its executable path with -Python.' }
        & python -m venv $environmentPath
    } else {
        throw 'Install Python 3.12 or pass its executable path with -Python.'
    }
    if ($LASTEXITCODE -ne 0) { throw 'Creating the Python 3.12 environment failed.' }
}

$requirements = Join-Path $PSScriptRoot 'requirements.txt'
$stamp = Join-Path $environmentPath 'requirements.sha256'
$hash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
if (-not (Test-Path -LiteralPath $stamp) -or (Get-Content -LiteralPath $stamp -Raw).Trim() -ne $hash) {
    & $kernel -I -m pip --disable-pip-version-check install --quiet -r $requirements
    if ($LASTEXITCODE -ne 0) { throw 'Installing the replication dependencies failed.' }
    Set-Content -LiteralPath $stamp -Value $hash -Encoding ascii
}

& $kernel -I (Join-Path $PSScriptRoot 'scripts/run_notebook.py')
exit $LASTEXITCODE
