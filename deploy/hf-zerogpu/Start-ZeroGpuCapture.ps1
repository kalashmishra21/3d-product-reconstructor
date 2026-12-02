param(
  [Parameter(Mandatory = $true)][string]$ImagePath,
  [string]$OutputPath = "$env:LOCALAPPDATA\Pixel3Mesh\zerogpu\speaker-response.json"
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$vaultDir = Join-Path $env:LOCALAPPDATA 'Pixel3Mesh'
$vault = Get-ChildItem -LiteralPath $vaultDir -Filter 'zerogpu-token-*.dpapi' -File |
  Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $vault) { throw 'No locally protected inference credential found.' }
$workerToken = [Text.Encoding]::UTF8.GetString(
  [Security.Cryptography.ProtectedData]::Unprotect(
    [IO.File]::ReadAllBytes($vault.FullName), $null,
    [Security.Cryptography.DataProtectionScope]::CurrentUser))
if ($workerToken.Length -lt 32) { throw 'Protected inference credential is invalid.' }

$env:PIXEL3MESH_WORKER_TOKEN = $workerToken
$python = (& py -3.11 -c 'import sys; print(sys.executable)' | Out-String).Trim()
if (-not (Test-Path -LiteralPath $python)) { throw 'Python 3.11 interpreter is unavailable.' }
$captureScript = Join-Path $PSScriptRoot 'capture_inference.py'
$ImagePath = (Resolve-Path -LiteralPath $ImagePath).Path
$OutputPath = [IO.Path]::GetFullPath($OutputPath)
$outputDir = Split-Path -Parent $OutputPath
New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
$logPath = Join-Path $outputDir 'capture.log'
$errorPath = Join-Path $outputDir 'capture.err.log'
$argLine = '"{0}" "{1}" "{2}"' -f $captureScript, $ImagePath, $OutputPath
$process = Start-Process -FilePath $python -ArgumentList $argLine -WorkingDirectory $PSScriptRoot `
  -WindowStyle Hidden -RedirectStandardOutput $logPath -RedirectStandardError $errorPath -PassThru
[pscustomobject]@{
  Status = 'Started; this does not retry automatically'
  ProcessId = $process.Id
  Output = $OutputPath
  Report = "$OutputPath.report.json"
  Partial = "$OutputPath.partial"
  Log = $logPath
  ErrorLog = $errorPath
} | Format-List
Remove-Item Env:\PIXEL3MESH_WORKER_TOKEN
