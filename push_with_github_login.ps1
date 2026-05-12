# Run in PowerShell from this folder:
#   powershell -ExecutionPolicy Bypass -File .\push_with_github_login.ps1
# Full steps (token, username): see PUSH_TO_GITHUB.txt in this folder.
# Clears cached GitHub HTTPS credentials so the next push triggers login (browser or dialog).

$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot

Write-Host "=== Vision-to-Cart — push with GitHub login ===" -ForegroundColor Cyan
Write-Host ""

# Git Credential Manager: sign out of github.com for THIS push flow
$gcm = Get-Command git-credential-manager -ErrorAction SilentlyContinue
if ($gcm) {
    Write-Host "Signing out cached GitHub session (Git Credential Manager)..."
    & git credential-manager github logout 2>$null
}

# Alternate: erase generic HTTPS credential (helps if GCM version differs)
Write-Host "Erasing stored https://github.com credential entry..."
"protocol=https`nhost=github.com`n" | & git credential reject 2>$null

Write-Host ""
Write-Host "When prompted:" -ForegroundColor Yellow
Write-Host "  - Browser may open for github.com — sign in as the account that OWNS or can PUSH to:"
Write-Host "    https://github.com/shagunkombee/Hackathon3.0-"
Write-Host "  - Or use a Personal Access Token as the password if asked."
Write-Host ""

git push -u origin main

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Push failed. Try manually:" -ForegroundColor Red
    Write-Host "  1. Windows search -> Credential Manager -> Windows Credentials -> remove github.com git entries"
    Write-Host "  2. Run: git push -u origin main"
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Done." -ForegroundColor Green
