# Kuyumcu Etiketi — PowerShell launcher
Set-Location $PSScriptRoot
pip install -r requirements.txt -q
if (-not (Test-Path printer_config.json)) {
    Copy-Item printer_config.example.json printer_config.json
}
Write-Host "Kuyumcu Etiketi starting..."
Start-Job { Start-Sleep 2; Start-Process "http://127.0.0.1:5000" } | Out-Null
python app.py
