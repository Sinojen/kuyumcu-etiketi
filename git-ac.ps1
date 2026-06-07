# Enable git in this repo for the current PowerShell session.
# Usage: . .\git-ac.ps1
$env:GIT_CONFIG_COUNT = 1
$env:GIT_CONFIG_KEY_0 = "safe.directory"
$env:GIT_CONFIG_VALUE_0 = "E:/Cursor/usta-kuka-tesbih"
Set-Location $PSScriptRoot
Write-Host "Git ready in: $PWD"
Write-Host "Try: git status"
