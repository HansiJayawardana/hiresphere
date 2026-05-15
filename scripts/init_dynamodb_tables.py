"""Create HireSphere DynamoDB tables (local Docker or AWS). Run once before services start."""
import os
import sys

import boto3

ENDPOINT = os.getenv("DYNAMODB_ENDPOINT", "http://localhost:8042")
REGION = os.getenv("AWS_REGION", "eu-west-1")
TABLES = ["users", "bookings", "interviews", "submissions", "messages", "notifications"]


def main():
    kw = {"region_name": REGION}
    if ENDPOINT:
        kw["endpoint_url"] = ENDPOINT
        kw["aws_access_key_id"] = os.getenv("AWS_ACCESS_KEY_ID", "local")
        kw["aws_secret_access_key"] = os.getenv("AWS_SECRET_ACCESS_KEY", "local")
    client = boto3.client("dynamodb", **kw)
    for name in TABLES:
        table = f"hiresphere-{name}"
        try:
            client.describe_table(TableName=table)
            print(f"exists: {table}")
        except client.exceptions.ResourceNotFoundException:
            client.create_table(
                TableName=table,
                KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
                BillingMode="PAY_PER_REQUEST",
            )
            print(f"created: {table}")
    print("DynamoDB tables ready.")


if __name__ == "__main__":
    main()
    sys.exit(0)
