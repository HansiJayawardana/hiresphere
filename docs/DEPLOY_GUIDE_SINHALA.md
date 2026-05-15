# HireSphere — Deploy guide (Sinhala + English)

**ඔයා කරනවා:** Report + Viva demo script  
**මේ guide එක:** GitHub, AWS (university email account), Cognito, Amplify, Docker (optional)

---

## 0. නව AWS account (university email)

1. Browser එකේ **Incognito** හෝ profile අලුතක් — පරණ AWS account login වෙන්න එපා.
2. [https://aws.amazon.com/](https://aws.amazon.com/) → **Create an AWS Account**
3. Email: **university mail** (`@*.ac.lk` / `@*.edu`)
4. Credit card verify (charge නැති verify එකක් — free tier)
5. Root user MFA on කරන්න (security)
6. **IAM user** හදන්න deploy කරන්න (root එපා day-to-day):
   - IAM → Users → Create → name: `hiresphere-deploy`
   - Access: **Programmatic access** + AWS CLI
   - Policy: `AdministratorAccess` (assignment deadline එකට — පසුව delete user)
   - Access Key ID + Secret Key save කරන්න (එක් වරක් පෙන්වනවා)

### AWS CLI install + configure (Windows)

```powershell
# AWS CLI v2 — https://aws.amazon.com/cli/
aws --version
aws configure
# AWS Access Key ID: (IAM user)
# AWS Secret Access Key: (IAM user)
# Default region: eu-west-1
# Default output: json
aws sts get-caller-identity
```

Account ID එක note කරන්න (12 digit) — ECR/K8s වලට ඕන.

### අනිවාර්ය tools

| Tool | Link |
|------|------|
| Docker Desktop | https://www.docker.com/products/docker-desktop/ |
| kubectl | `winget install Kubernetes.kubectl` |
| Git | https://git-scm.com/ |

**වියදම් අනතුරු ඇඟවීම:** EKS cluster + 2× `t3.medium` nodes **free tier එකට සම්පූර්ණයෙන් free නැහැ**. නව account එකට credits තිබ්බොත් assignment period එකට ප්‍රමාණවත්. Viva එකට පස්සේ stack delete කරන්න.

---

## 1. GitHub — repo push + Moodle

### 1.1 GitHub එකේ repo හදන්න

1. [https://github.com/new](https://github.com/new)
2. Name: `hiresphere` (හෝ ඔයාගේ naming)
3. **Private** recommended (assignment rules බලන්න)
4. README / .gitignore add **නොකරන්න** (empty repo)

### 1.2 Local project push

PowerShell — **project root** (`hiresphere` folder එකේ `docker-compose.yml` තියෙන තැන):

```powershell
cd C:\Users\User\Downloads\hiresphere\hiresphere

git init
git add .
git status
# .venv, node_modules, *.db push නොවෙනවා (.gitignore)

git commit -m "HireSphere cloud computing assignment"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/hiresphere.git
git push -u origin main
```

HTTPS push වෙලාවට GitHub **Personal Access Token** password වගේ use කරන්න.

### 1.3 Moodle

- Repo URL: `https://github.com/YOUR_USERNAME/hiresphere`
- CI: push එකට පස්සෙ GitHub → Actions tab එකේ `.github/workflows/ci.yml` green ද බලන්න

---

## 2. AWS — පියවර අනුපිළිවෙල (CloudFormation → EKS → API GW update → Amplify)

**Region:** `eu-west-1` (template default)

### පියවර 2.1 — CloudFormation (infrastructure)

පළමු deploy එකේ `BackendUrl` placeholder — K8s LB එක හදාපු පස්සෙ update කරනවා.

```powershell
cd C:\Users\User\Downloads\hiresphere\hiresphere
.\scripts\aws-deploy-cfn.ps1
```

හෝ manual:

```powershell
aws cloudformation deploy `
  --template-file infrastructure/cloudformation/master.yaml `
  --stack-name hiresphere `
  --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM `
  --parameter-overrides EnvironmentName=dev BackendUrl=http://127.0.0.1 `
  --region eu-west-1
```

**15–25 min** යනවා (EKS + NodeGroup).  
CloudFormation console → stack `hiresphere` → **CREATE_COMPLETE** වෙනකම් ඉන්න.

Outputs save කරන්න:

```powershell
aws cloudformation describe-stacks --stack-name hiresphere --region eu-west-1 `
  --query "Stacks[0].Outputs" --output table
```

| Output | භාවිතය |
|--------|---------|
| `UserPoolId` | Amplify `VITE_COGNITO_USER_POOL_ID` |
| `UserPoolClientId` | Amplify `VITE_COGNITO_CLIENT_ID` |
| `ApiGatewayEndpoint` | Amplify `VITE_API_URL` (පස්සෙ `/api` suffix) |
| `EksClusterName` | `hiresphere-dev` |

### පියවර 2.2 — kubectl connect

```powershell
aws eks update-kubeconfig --name hiresphere-dev --region eu-west-1
kubectl get nodes
```

Nodes `Ready` නම් හරි.

### පියවර 2.3 — Docker images → ECR → Kubernetes

```powershell
.\scripts\aws-push-ecr.ps1 -Region eu-west-1
```

Script එක:
- ECR repos හදනවා
- 7 images build + push කරනවා
- `k8s/microservices.yaml` එකේ image URIs update කරනවා

ConfigMap update — **ඔයාගේ account ID** සහ S3 bucket:

```powershell
# Submissions bucket name — CloudFormation Outputs හෝ S3 console
notepad k8s\configmap.yaml
```

`S3_BUCKET` line එක: CloudFormation එකේ `SubmissionsBucketName` output එක දාන්න.

Deploy:

```powershell
.\scripts\deploy-k8s.ps1
kubectl -n hiresphere get pods -w
```

සියල්ල `Running` වෙනකම් ඉන්න (5–10 min).

### පියවර 2.4 — API Gateway → backend link

LoadBalancer external address:

```powershell
kubectl -n hiresphere get svc api-gateway
```

`EXTERNAL-IP` (හෝ hostname) copy කරන්න — උදා: `a1b2c3d4.eu-west-1.elb.amazonaws.com`

CloudFormation **BackendUrl** update + redeploy:

```powershell
aws cloudformation deploy `
  --template-file infrastructure/cloudformation/master.yaml `
  --stack-name hiresphere `
  --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM `
  --parameter-overrides EnvironmentName=dev BackendUrl=http://YOUR_LB_DNS `
  --region eu-west-1
```

Test:

```powershell
$api = (aws cloudformation describe-stacks --stack-name hiresphere --region eu-west-1 `
  --query "Stacks[0].Outputs[?OutputKey=='ApiGatewayEndpoint'].OutputValue" --output text)
curl "$api/health/live"
```

### පියවර 2.5 — Amplify + Cognito (frontend)

1. AWS Console → **Amplify** → **Create new app** → **Host web app**
2. **GitHub** connect → repo `hiresphere` select
3. **Branch:** `main`
4. **Monorepo / App root:** `frontend` (repo root එක `hiresphere` folder නම්)
5. Build settings: auto-detect `amplify.yml` in `frontend/`
6. **Environment variables** (Build time):

| Variable | Value |
|----------|--------|
| `VITE_COGNITO_USER_POOL_ID` | CloudFormation `UserPoolId` |
| `VITE_COGNITO_CLIENT_ID` | CloudFormation `UserPoolClientId` |
| `VITE_COGNITO_REGION` | `eu-west-1` |
| `VITE_API_URL` | `https://xxxxx.execute-api.eu-west-1.amazonaws.com/dev/api` |

`VITE_API_URL` = **ApiGatewayEndpoint** + `/api` (trailing slash නැතිව)

7. Save and deploy — URL එක: `https://main.xxxxx.amplifyapp.com`

### Cognito — පළමු users

1. Cognito → User pools → `hiresphere-dev-users`
2. Users → Create user (email verified)
3. **Custom attribute** `custom:role` = `candidate` හෝ `interviewer` (viva demo සඳහා 2 users)

හෝ Amplify UI එකෙන් Sign up (app එක enable කළා නම්).

**Local auth fallback:** Cognito env vars නැතිව local `localhost:5173` JWT login — AWS demo වෙලාවට Amplify URL use කරන්න.

---

## 3. Docker (optional — local only)

AWS වෙනුවට machine එකේ test:

```powershell
.\START_DOCKER.ps1
# Frontend: .\START_FRONTEND.bat  → http://localhost:5173
```

DynamoDB mode (assignment style):

```powershell
.\START_DOCKER.ps1 -DynamoDB
```

---

## 4. Viva දවසට quick checklist

- [ ] CloudFormation `CREATE_COMPLETE` screen
- [ ] `kubectl get pods -n hiresphere` — all Running
- [ ] Amplify app URL open — Cognito login
- [ ] API health: `ApiGatewayEndpoint/health/live`
- [ ] Demo flow: search → book → accept → live session → submission
- [ ] Report PDF + architecture diagram

---

## 5. පස්සේ cost stop කරන්න

```powershell
# Kubernetes resources
kubectl delete namespace hiresphere

# Full stack (EKS, DynamoDB, Cognito, …)
aws cloudformation delete-stack --stack-name hiresphere --region eu-west-1

# ECR images (optional)
aws ecr delete-repository --repository-name hiresphere/user-service --force --region eu-west-1
# (repeat per service)
```

Amplify app console එකෙන් delete කරන්න.

---

## 6. Common problems

| Problem | Fix |
|---------|-----|
| `git push` rejected | `git pull --rebase origin main` then push |
| CFN rollback | Events tab → error message; බොහෝ විට IAM limits / region |
| Pods `ImagePullBackOff` | ECR push script නැවත run; image URI account ID හරිද බලන්න |
| Pods `Pending` | Node group Ready ද? `kubectl describe node` |
| Amplify build fail | `npm ci` — `frontend/package-lock.json` commit කළාද |
| API 502 | BackendUrl LB DNS හරිද; pods Running ද |
| Cognito login fail | `VITE_*` vars rebuild එකට පස්සෙ redeploy; Client ID හරිද |

---

## 7. Scripts summary

| Script | Purpose |
|--------|---------|
| `scripts/aws-deploy-cfn.ps1` | CloudFormation stack |
| `scripts/aws-push-ecr.ps1` | Build, push ECR, patch K8s YAML |
| `scripts/deploy-k8s.ps1` | kubectl apply |
| `START_DOCKER.ps1` | Local Docker backend |

Report / viva script: `docs/ASSIGNMENT_REPORT.md`, `docs/VIVA_DEPLOY.md`
