"""Service URLs and runtime configuration (env-driven for K8s / CloudFormation)."""
import os

JWT_SECRET = os.getenv("JWT_SECRET", "hiresphere-dev-secret-change-in-prod")

USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://localhost:8001")
BOOKING_SERVICE_URL = os.getenv("BOOKING_SERVICE_URL", "http://localhost:8002")
INTERVIEW_SERVICE_URL = os.getenv("INTERVIEW_SERVICE_URL", "http://localhost:8003")
NOTIFICATION_SERVICE_URL = os.getenv("NOTIFICATION_SERVICE_URL", "http://localhost:8004")
SUBMISSION_SERVICE_URL = os.getenv("SUBMISSION_SERVICE_URL", "http://localhost:8005")
MESSAGING_SERVICE_URL = os.getenv("MESSAGING_SERVICE_URL", "http://localhost:8006")

DATABASE_URL = os.getenv("DATABASE_URL", "")  # postgresql://... for RDS
DATA_DIR = os.getenv("DATA_DIR", "")  # persistent SQLite dir in Docker (e.g. /data)
USE_DYNAMODB = os.getenv("USE_DYNAMODB", "false").lower() == "true"
DYNAMODB_ENDPOINT = os.getenv("DYNAMODB_ENDPOINT", "")
AWS_REGION = os.getenv("AWS_REGION", "eu-west-1")

COGNITO_USER_POOL_ID = os.getenv("COGNITO_USER_POOL_ID", "")
COGNITO_CLIENT_ID = os.getenv("COGNITO_CLIENT_ID", "")
COGNITO_REGION = os.getenv("COGNITO_REGION", AWS_REGION)

UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(os.path.dirname(__file__), "..", "uploads"))
S3_BUCKET = os.getenv("S3_BUCKET", "")
