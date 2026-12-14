# Packs the code for the Oracle Cloud VMs (ORACLE-SETUP.md step 3). Run from anywhere on Windows:
#   powershell -ExecutionPolicy Bypass -File D:\Claude\Project1\deploy\oracle\make-bundles.ps1
# Output in deploy\oracle\out\:
#   arom-server.tgz  the network (coordinator and its modules) + these setup scripts  -> arom-net
#   arom-host.tgz    the host agent (provider, placement, shared) + these setup scripts -> arom-host-1..3
# Nothing from data\, share\, received\ or tests\ goes in, and no secret: the network key is made on the VM.
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$out = Join-Path $PSScriptRoot "out"
New-Item -ItemType Directory -Force $out | Out-Null

$server = @("coordinator", "placement", "integrity", "ledger", "shared", "ai_availability",
            "webcrypto", "dashboard", "webapp", "requirements.txt", "deploy/oracle")
$host_ = @("provider", "placement", "shared", "deploy/oracle")

function New-Bundle($name, $items) {
    $file = Join-Path $out $name
    if (Test-Path $file) { Remove-Item $file -Confirm:$false }
    # Windows' own tar (bsdtar). Paths inside use forward slashes, so Linux unpacks them as folders.
    & tar.exe -czf $file -C $root --exclude "__pycache__" --exclude "*.pyc" --exclude "deploy/oracle/out" $items
    if ($LASTEXITCODE -ne 0) { throw "tar failed for $name" }
    $mb = [math]::Round((Get-Item $file).Length / 1MB, 2)
    Write-Output "$name  $mb MB  ($file)"
}

New-Bundle "arom-server.tgz" $server
New-Bundle "arom-host.tgz" $host_
