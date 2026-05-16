# Build Docker images and push to ECR; patch k8s/microservices.yaml image URIs
param(
    [string]$Region = "eu-west-1",
    [string]$Project = "hiresphere"
)

$ErrorActionPreference = "Stop"
# Stop aws output opening `more` / `-- More --` on Windows (blocks script until q).
$env:AWS_PAGER = ""
$env:AWS_CLI_FILE_ENCODING = "UTF-8"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")

$AccountId = (aws sts get-caller-identity --query Account --output text).Trim()
if (-not $AccountId) { throw "aws sts get-caller-identity failed - run aws configure" }

$Services = @(
    "user-service", "booking-service", "interview-service", "notification-service",
    "submission-service", "messaging-service", "api-gateway"
)

Write-Host "Account: $AccountId  Region: $Region" -ForegroundColor Cyan

foreach ($svc in $Services) {
    $repo = "$Project/$svc"
    aws ecr describe-repositories --repository-names $repo --region $Region --no-cli-pager 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Creating ECR repo: $repo"
        aws ecr create-repository --repository-name $repo --region $Region | Out-Null
    }
}

aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin "$AccountId.dkr.ecr.$Region.amazonaws.com"

$K8sFile = Join-Path $Root "k8s\microservices.yaml"
$yaml = Get-Content $K8sFile -Raw

foreach ($svc in $Services) {
    $tag = "$AccountId.dkr.ecr.$Region.amazonaws.com/$Project/${svc}:latest"
    Write-Host "Building $svc ..."
    docker build -f (Join-Path $Root "docker\Dockerfile.service") `
        --build-arg "SERVICE_DIR=$svc" `
        -t $tag `
        $Root
    docker push $tag
    # Match whole line only — ECR URIs also contain "/hiresphere/<svc>:latest" and would corrupt substring replaces
    $esc = [regex]::Escape($svc)
    $pattern = "(?m)^(\s+image:\s+)(?:hiresphere/$esc:latest|.*/hiresphere/$esc:latest)\s*$"
    $yaml = $yaml -replace $pattern, "`${1}$tag"
}

Set-Content -Path $K8sFile -Value $yaml -Encoding utf8
Write-Host "Updated $K8sFile with ECR URIs." -ForegroundColor Green
Write-Host "Next: edit k8s/configmap.yaml S3_BUCKET, then .\scripts\deploy-k8s.ps1"
