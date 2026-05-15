# Deploy HireSphere CloudFormation stack (first time: BackendUrl placeholder)
param(
    [string]$Region = "eu-west-1",
    [string]$StackName = "hiresphere",
    [string]$BackendUrl = "http://127.0.0.1"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Template = Join-Path $Root "infrastructure\cloudformation\master.yaml"

Write-Host "Deploying stack '$StackName' in $Region ..." -ForegroundColor Cyan
Write-Host "Template: $Template"
Write-Host "This takes 15-25 minutes (EKS). BackendUrl=$BackendUrl (update after K8s LB is ready)" -ForegroundColor Yellow

aws cloudformation deploy `
  --template-file $Template `
  --stack-name $StackName `
  --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM `
  --parameter-overrides "EnvironmentName=dev" "BackendUrl=$BackendUrl" `
  --region $Region

Write-Host "`nStack outputs:" -ForegroundColor Green
aws cloudformation describe-stacks --stack-name $StackName --region $Region `
  --query "Stacks[0].Outputs" --output table
