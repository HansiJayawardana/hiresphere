# HireSphere — Viva deployment guide

**Full step-by-step (Sinhala, new university AWS account, GitHub, Cognito):**  
→ [`DEPLOY_GUIDE_SINHALA.md`](./DEPLOY_GUIDE_SINHALA.md)

Windows scripts: `scripts/aws-deploy-cfn.ps1`, `scripts/aws-push-ecr.ps1`, `scripts/deploy-k8s.ps1`

## A. Local demo (5 minutes)

```powershell
cd hiresphere
.\setup.ps1
.\START_WINDOWS.bat
# New terminal:
.\START_FRONTEND.bat
```

Open **http://localhost:5173**

## B. AWS CloudFormation

```bash
aws cloudformation deploy \
  --template-file infrastructure/cloudformation/master.yaml \
  --stack-name hiresphere \
  --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM \
  --parameter-overrides EnvironmentName=dev BackendUrl=http://PLACEHOLDER:8080
```

Note outputs: `UserPoolId`, `UserPoolClientId`, `ApiGatewayEndpoint`, `EksClusterName`.

## C. EKS + microservices

```bash
aws eks update-kubeconfig --name hiresphere-dev --region eu-west-1
./scripts/build-images.sh
# Push images to ECR (account-specific) then update k8s image names
./scripts/deploy-k8s.sh
kubectl -n hiresphere get svc api-gateway
```

Set `BackendUrl` to `http://<EXTERNAL-IP>` and update stack or API Gateway integration.

## D. Amplify + Cognito

1. Connect GitHub repo to AWS Amplify Hosting.
2. Build settings: `frontend/amplify.yml`
3. Environment variables:
   - `VITE_COGNITO_USER_POOL_ID`
   - `VITE_COGNITO_CLIENT_ID`
   - `VITE_COGNITO_REGION`
   - `VITE_API_URL` = API Gateway URL + `/api`
4. Enable `USE_DYNAMODB=true` on EKS pods via ConfigMap.

## E. DynamoDB mode

Set on all pods / local:

```
USE_DYNAMODB=true
AWS_REGION=eu-west-1
```

Tables: `hiresphere-users`, `hiresphere-bookings`, etc. (from CloudFormation).

## F. GitHub

Push repo; CI runs `.github/workflows/ci.yml`. Submit repo URL on Moodle.

## G. Demo script (viva)

1. Show architecture diagram (report).
2. Show CloudFormation stack CREATE_COMPLETE.
3. Login via Cognito (Amplify) or local auth.
4. Candidate search → book → interviewer accept → live session.
5. Submission upload + interviewer annotation.
6. Show `kubectl get pods -n hiresphere` and API Gateway route.
