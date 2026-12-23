import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError
from shared.payment_request import PENDING
from shared.products import DEFAULT_MAX_LIMIT

table = boto3.resource("dynamodb").Table("chzzk-bot-db")


def get_max_limit(guild_id: str) -> int:
    guild_pk = f"GUILD#{guild_id}"
    item = table.get_item(Key={"PK": guild_pk, "SK": guild_pk}).get("Item") or {}
    return int(item.get("max_limit", DEFAULT_MAX_LIMIT))


def save_request(request: dict) -> bool:
    """신청을 저장합니다. 대기 중인 신청이 이미 있으면 저장하지 않고 False를 반환합니다."""
    try:
        table.put_item(
            Item=request,
            ConditionExpression=Attr("PK").not_exists() | Attr("status").ne(PENDING),
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
    return True


def delete_request(request: dict) -> None:
    try:
        table.delete_item(
            Key={"PK": request["PK"], "SK": request["SK"]},
            ConditionExpression=Attr("request_id").eq(request["request_id"])
            & Attr("status").eq(PENDING),
        )
    except ClientError as e:
        # 응답만 늦었고 메시지는 전송되어 그 사이 관리자가 처리한 경우
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
