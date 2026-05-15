# HireSphere — SE6020 Cloud Computing Assignment Report

**Module:** SE6020 Cloud Computing · **Product:** HireSphere mock interview platform

## 1. Problem & approach

HireSphere connects **candidates** with **verified interviewers** for mock technical interviews. The solution uses a **microservices architecture** on **Kubernetes**, fronted by an **API Gateway**, with **AWS Cognito** authentication, **React + Amplify** UI, and infrastructure provisioned via **CloudFormation**.

Design goals from the brief: **scalability** (stateless services, horizontal pod scaling), **security** (JWT/Cognito, TLS at ingress, encrypted S3), **fault tolerance** (circuit breakers, async notifications, graceful degradation), and **cost efficiency** (serverless-ready DynamoDB, pay-per-request tables, minimal fixed footprint).

## 2. Architecture

```mermaid
flowchart TB
  subgraph client [Client]
    Web[React + Amplify]
  end
  subgraph edge [Edge]
    APIGW[API Gateway / Ingress]
    GW[api-gateway microservice]
  end
  subgraph services [EKS Pods]
    U[user-service]
    B[booking-service]
    I[interview-service]
    S[submission-service]
    M[messaging-service]
    N[notification-service]
  end
  subgraph aws [AWS Managed]
    COG[Cognito]
    DDB[(DynamoDB)]
    S3[(S3)]
    SQS[SQS]
    SES[SES]
  end
  Web --> APIGW --> GW
  GW --> U & B & I & S & M & N
  Web --> COG
  U --> DDB
  B --> DDB
  N --> SQS
  N --> SES
  S --> S3
  I --> S3
```

## 3. Microservices

| Service | Responsibility |
|---------|----------------|
| **user-service** | Auth, profiles, interviewer search (domain, interview type, experience level, ratings, badges) |
| **booking-service** | Availability, pending/accept/reject bookings, packages, payment stub + circuit breaker |
| **interview-service** | Sessions, SSE real-time (chat, code, WebRTC signaling), evaluations, recordings |
| **submission-service** | File/GitHub challenge submissions, interviewer annotations |
| **messaging-service** | Direct messages between users |
| **notification-service** | Async email (SES stub locally), event templates |
| **api-gateway** | Route aggregation, circuit breakers, SSE proxy |

**Patterns:** API Gateway, Circuit Breaker, Retry (payments), Event-driven notifications (SQS stub), CQRS-lite (separate read APIs per service).

## 4. Frontend (React + Amplify + Cognito)

- **React (Vite)** SPA: login/signup, interviewer search, booking, submissions, history, messaging, live session (WebRTC + SSE).
- **AWS Amplify** hosts the built `dist/` (`frontend/amplify.yml`).
- **Cognito:** set `VITE_COGNITO_*` from CloudFormation outputs; local dev uses API JWT via user-service.

## 5. Data

- **Local/dev:** SQLite per service.
- **AWS:** DynamoDB tables (`users`, `bookings`) and **S3** for submissions/recordings (see CloudFormation). RDS PostgreSQL can replace SQLite by setting `DATABASE_URL`.

## 6. Kubernetes & API Gateway

Manifests in `k8s/`: Namespace, ConfigMap, Deployments/Services (2 replicas for core services), LoadBalancer on **api-gateway**, Ingress `/api` → gateway.

**Viva demo:**

```bash
aws cloudformation deploy --template-file infrastructure/cloudformation/master.yaml \
  --stack-name hiresphere --capabilities CAPABILITY_IAM
./scripts/build-images.sh
./scripts/deploy-k8s.sh
kubectl -n hiresphere port-forward svc/api-gateway 8080:80
```

## 7. CloudFormation

`infrastructure/cloudformation/master.yaml` provisions: VPC, Cognito, DynamoDB, S3, SQS, EKS cluster, HTTP API Gateway (stage). Outputs include User Pool IDs and EKS endpoint.

## 8. GitHub integration

`.github/workflows/ci.yml` runs Python compile checks, frontend build, and Docker image builds on push/PR — demonstrates CI on a real repository.

## 9. Non-functional requirements mapping

| Requirement | Implementation |
|-------------|----------------|
| Scalability | K8s replicas, stateless services, DynamoDB on-demand |
| Security | Cognito, JWT, HTTPS/TLS at edge, S3 encryption |
| Fault tolerance | Circuit breaker in gateway + payments; notification queue |
| Cost efficiency | Pay-per-request DynamoDB, autoscaling-ready EKS |

## 10. Help acknowledgment

*(Student: list index numbers of anyone you helped or who helped you, per assignment rules.)*

## 11. References

- AWS Well-Architected Framework
- Microservices patterns (Richardson)
- Assignment brief SE6020 — HireSphere, Jan 2026
