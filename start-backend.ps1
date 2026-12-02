$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot\backend2\backend2\entitynet-backend
if (Get-Command python -ErrorAction SilentlyContinue) {
    python run.py
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    py run.py
} else {
    Write-Error "Python not found in PATH."
}
