# GitHub CLI helper — install once, then login and push.
# Install: winget install GitHub.cli
# Or: https://cli.github.com/

Write-Host "Checking GitHub CLI (gh)..."
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Host "gh not found. Install with:"
    Write-Host "  winget install GitHub.cli"
    Write-Host "Then run: gh auth login"
    exit 1
}

Set-Location $PSScriptRoot
$env:GIT_CONFIG_COUNT = 1
$env:GIT_CONFIG_KEY_0 = "safe.directory"
$env:GIT_CONFIG_VALUE_0 = "E:/Cursor/usta-kuka-tesbih"

gh auth status
Write-Host ""
Write-Host "Repo status:"
git status
Write-Host ""
Write-Host "Remotes:"
git remote -v
if (-not (git remote get-url origin 2>$null)) {
    Write-Host ""
    Write-Host "No remote yet. Example:"
    Write-Host '  git remote add origin https://github.com/USER/kuyumcu-etiketi.git'
    Write-Host '  git push -u origin main'
}
