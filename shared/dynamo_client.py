"""DynamoDB helpers — used when USE_DYNAMODB=true (AWS or local DynamoDB)."""
import json
from decimal import Decimal
from typing import Any

import boto3

from config import AWS_REGION, DYNAMODB_ENDPOINT, USE_DYNAMODB

PREFIX = "hiresphere"


def _resource():
    kw = {"region_name": AWS_REGION}
    if DYNAMODB_ENDPOINT:
        kw["endpoint_url"] = DYNAMODB_ENDPOINT
    return boto3.resource("dynamodb", **kw)


def table(name: str):
    return _resource().Table(f"{PREFIX}-{name}")


def enabled() -> bool:
    return USE_DYNAMODB


def _convert(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _convert(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_convert(v) for v in obj]
    return obj


def _deserialize(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj) if obj % 1 else int(obj)
    if isinstance(obj, dict):
        return {k: _deserialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deserialize(v) for v in obj]
    return obj


def put(table_name: str, item: dict):
    t = table(table_name)
    t.put_item(Item=_convert(item))


def get(table_name: str, pk: str) -> dict | None:
    r = table(table_name).get_item(Key={"pk": pk})
    item = r.get("Item")
    return _deserialize(item) if item else None


def delete(table_name: str, pk: str):
    table(table_name).delete_item(Key={"pk": pk})


def scan(table_name: str, filter_expr=None, expr_vals=None) -> list[dict]:
    t = table(table_name)
    kwargs = {}
    if filter_expr:
        kwargs["FilterExpression"] = filter_expr
        kwargs["ExpressionAttributeValues"] = expr_vals
    items = []
    resp = t.scan(**kwargs)
    items.extend(resp.get("Items", []))
    while "LastEvaluatedKey" in resp:
        resp = t.scan(ExclusiveStartKey=resp["LastEvaluatedKey"], **kwargs)
        items.extend(resp.get("Items", []))
    return [_deserialize(i) for i in items]


def query_pk_prefix(table_name: str, prefix: str) -> list[dict]:
    """Query GSI or scan with pk prefix — items use pk like ENTITY#id."""
    items = scan(table_name)
    return [i for i in items if str(i.get("pk", "")).startswith(prefix)]


def query_by_index(table_name: str, index_name: str, key_name: str, key_value: str) -> list[dict]:
    t = table(table_name)
    resp = t.query(
        IndexName=index_name,
        KeyConditionExpression=f"{key_name} = :v",
        ExpressionAttributeValues={":v": key_value},
    )
    return [_deserialize(i) for i in resp.get("Items", [])]
