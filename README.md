# HireSphere — Cloud-Native Mock Interview Platform

SE6020 Cloud Computing assignment implementation: microservices, Kubernetes, API Gateway, React + Amplify + Cognito, CloudFormation.

## Quick start (local demo for viva prep)

### 1. Backend (Windows)

```cmd
cd hiresphere
pip install -r requirements.txt
START_WINDOWS.bat
```

Or Docker:

```cmd
docker compose up --build
```

API Gateway: **http://localhost:8080/api**

### 2. Frontend

```cmd
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open **http://localhost:5173** — register as candidate + interviewer, book, accept, run live session.

## Architecture

```
Browser → React (Amplify) → API Gateway (:8080) → microservices
                              ├── user-service         (:8001)
                              ├── booking-service      (:8002)
                              ├── interview-service    (:8003)
                              ├── notification-service (:8004)
                              ├── submission-service   (:8005)
                              ├── messaging-service    (:8006)
```

## Assignment checklist

| Requirement | Location |
|-------------|----------|
| Microservices | `user-service`, `booking-service`, `interview-service`, `submission-service`, `messaging-service`, `notification-service` |
| API Gateway | `api-gateway/` |
| React UI | `frontend/` |
| Amplify | `frontend/amplify.yml` |
| Cognito | CloudFormation + `VITE_COGNITO_*` / `shared/auth.py` |
| Docker images | `docker/`, `docker-compose.yml` |
| Kubernetes | `k8s/` |
| CloudFormation | `infrastructure/cloudformation/master.yaml` |
| Report | `docs/ASSIGNMENT_REPORT.md` |
| GitHub CI | `.github/workflows/ci.yml` |

## Platform features

**Candidates:** search interviewers (domain, DSA/System Design/Behavioral, Senior/Staff/Principal, ratings, badges), book slots, submit challenges (file/GitHub), live WebRTC session, evaluations, messages, recordings.

**Interviewers:** availability, pricing, accept/reject bookings, packages, live sessions, evaluations, annotate submissions.

**NFRs:** circuit breaker + retry (payments, gateway), async notifications, horizontal scaling via K8s replicas.

## CloudFormation (viva)

```bash
aws cloudformation deploy \
  --template-file infrastructure/cloudformation/master.yaml \
  --stack-name hiresphere \
  --capabilities CAPABILITY_IAM
```

Outputs: Cognito Pool ID, S3 buckets, EKS cluster, API Gateway URL.

## Kubernetes

```bash
./scripts/build-images.sh
./scripts/deploy-k8s.sh
kubectl -n hiresphere get svc api-gateway
```

## Cognito + Amplify (production)

1. Deploy CloudFormation stack.
2. Set `frontend/.env`: `VITE_COGNITO_USER_POOL_ID`, `VITE_COGNITO_CLIENT_ID`, `VITE_API_URL` to API Gateway URL.
3. Connect Amplify Hosting to this repo; build spec in `amplify.yml`.

## API examples

```bash
# Register
curl -X POST http://localhost:8080/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@test.com","password":"pass123","role":"candidate","full_name":"Alice"}'
```

See `docs/ASSIGNMENT_REPORT.md` for full architecture and viva narrative.
