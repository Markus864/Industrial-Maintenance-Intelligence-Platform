# fix-firewall.ps1
# Double-click this on Windows to open port 80 on the GCP VM.
# Requirements: gcloud must be installed.

$ErrorActionPreference = "Stop"

Write-Host "=== IMIP Firewall Fix ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Logging in to Google Cloud..." -ForegroundColor Yellow
gcloud auth login

Write-Host ""
Write-Host "Opening port 80..." -ForegroundColor Yellow
gcloud compute firewall-rules create imip-allow-http `
    --project=your-gcp-project-id `
    --network=your-vpc-name `
    --direction=INGRESS `
    --priority=900 `
    --action=ALLOW `
    --rules=tcp:80 `
    --source-ranges=0.0.0.0/0

Write-Host ""
Write-Host "Done! Open http://YOUR_VM_EXTERNAL_IP/ in your browser." -ForegroundColor Green
Write-Host "Press any key to close..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
