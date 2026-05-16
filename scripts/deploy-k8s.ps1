# Apply Kubernetes manifests (Windows)
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")

kubectl apply -f (Join-Path $Root "k8s\namespace.yaml")
kubectl apply -f (Join-Path $Root "k8s\configmap.yaml")
kubectl apply -f (Join-Path $Root "k8s\microservices.yaml")
kubectl apply -f (Join-Path $Root "k8s\ingress.yaml")

# Older kubectl has no `rollout restart deployment --all`; recreate pods so old InvalidImageName replicas go away.
Write-Host "`nRecreating pods from current Deployment specs..." -ForegroundColor Yellow
kubectl delete pods --all -n hiresphere --ignore-not-found 2>$null

Write-Host "`nPods (wait until Running):" -ForegroundColor Cyan
kubectl -n hiresphere get pods
Write-Host "`nServices (wait for EXTERNAL-IP on api-gateway):" -ForegroundColor Cyan
kubectl -n hiresphere get svc
