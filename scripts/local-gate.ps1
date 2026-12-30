#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Local verification gate. -Fast before saying "done", no flag before pushing.
  All logic lives in harness/checks/gate.py so every platform runs the same gate.
#>
param(
    [switch]$Fast
)
Set-StrictMode -Version Latest

$gate = Join-Path (Split-Path -Parent $PSScriptRoot) "harness/checks/gate.py"
$gateArgs = @(if ($Fast) { "--fast" })
python $gate @gateArgs
exit $LASTEXITCODE
