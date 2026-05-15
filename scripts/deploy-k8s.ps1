# Apply Kubernetes manifests (Windows)
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")

kubectl apply -f (Join-Path $Root "k8s\namespace.yaml")
kubectl apply -f (Join-Path $Root "k8s\configmap.yaml")
kubectl apply -f (Join-Path $Root "k8s\microservices.yaml")
kubectl apply -f (Join-Path $Root "k8s\ingress.yaml")

Write-Host "`nPods:" -ForegroundColor Cyan
kubectl -n hiresphere get pods
Write-Host "`nServices (wait for EXTERNAL-IP on api-gateway):" -ForegroundColor Cyan
kubectl -n hiresphere get svc
