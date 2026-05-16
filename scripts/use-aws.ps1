# Adds AWS CLI to PATH for this PowerShell session, then runs aws if args given.
$awsDir = "C:\Program Files\Amazon\AWSCLIV2"
if (-not (Test-Path "$awsDir\aws.exe")) {
    Write-Host "AWS CLI not found. Install: winget install Amazon.AWSCLI" -ForegroundColor Red
    exit 1
}
$env:Path = "$awsDir;" + $env:Path
if ($args.Count -gt 0) {
    & "$awsDir\aws.exe" @args
} else {
    & "$awsDir\aws.exe" --version
}
