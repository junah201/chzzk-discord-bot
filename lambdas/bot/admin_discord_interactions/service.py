import boto3
from bot.admin_discord_interactions.purchase import Purchase
from botocore.exceptions import ClientError
from shared.dynamodb import python_to_dynamo
from shared.payment_request import APPROVED, PAYMENT_REQUEST_SK, PENDING, REJECTED

TABLE_NAME = "chzzk-bot-db"

dynamodb = boto3.client("dynamodb")
table = boto3.resource("dynamodb").Table(TABLE_NAME)


def get_guild(guild_id: str) -> dict | None:
    guild_pk = f"GUILD#{guild_id}"
    return table.get_item(Key={"PK": guild_pk, "SK": guild_pk}).get("Item")


def get_subscription(guild_id: str) -> dict | None:
    return table.get_item(Key={"PK": f"GUILD#{guild_id}", "SK": "SUB#CURRENT"}).get(
        "Item"
    )


def get_payment_request(guild_id: str) -> dict | None:
    return table.get_item(
        Key={"PK": f"GUILD#{guild_id}", "SK": PAYMENT_REQUEST_SK},
        ConsistentRead=True,
    ).get("Item")


class PurchaseConflictError(Exception):
    """읽은 뒤에 신청이 처리됐거나 슬롯 한도가 바뀌어서 저장하지 않았을 때 발생합니다."""

    def __init__(self):
        super().__init__("처리하는 동안 서버 정보가 바뀌었습니다. 다시 시도해 주세요.")


def save_purchase(
    guild_id: str,
    purchase: Purchase,
    *,
    request_id: str | None = None,
    processed_at: str | None = None,
) -> None:
    """주문 기록, (구독이면) 구독 정보, 길드 max_limit을 한 트랜잭션으로 저장합니다.
    request_id를 넘기면 대기 중인 그 신청을 승인 상태로 바꾸는 작업도 묶습니다.
    """
    guild_pk = f"GUILD#{guild_id}"
    items = [
        {
            "Put": {
                "TableName": TABLE_NAME,
                "Item": purchase.order_item,
                "ConditionExpression": "attribute_not_exists(SK)",
            }
        }
    ]
    if purchase.subscription_item is not None:
        items.append(
            {"Put": {"TableName": TABLE_NAME, "Item": purchase.subscription_item}}
        )
    items.append(
        {
            "Update": {
                "TableName": TABLE_NAME,
                "Key": {"PK": {"S": guild_pk}, "SK": {"S": guild_pk}},
                "UpdateExpression": (
                    "SET max_limit = :max_limit, "
                    "current_count = if_not_exists(current_count, :zero), "
                    "guild_id = if_not_exists(guild_id, :guild_id), "
                    "#type = if_not_exists(#type, :type)"
                ),
                "ConditionExpression": (
                    "attribute_not_exists(max_limit) OR max_limit = :old_max_limit"
                ),
                "ExpressionAttributeNames": {"#type": "type"},
                "ExpressionAttributeValues": {
                    ":max_limit": {"N": str(purchase.new_max_limit)},
                    ":old_max_limit": {"N": str(purchase.old_max_limit)},
                    ":zero": {"N": "0"},
                    ":guild_id": {"S": guild_id},
                    ":type": {"S": "GUILD"},
                },
            }
        }
    )
    if request_id is not None:
        items.append(
            _finish_request(
                guild_id,
                request_id,
                APPROVED,
                processed_at,
                order_sk=purchase.order_item["SK"]["S"],
            )
        )
    _transact(items)


def reject_payment_request(rejected: dict, history_sk: str) -> None:
    """신청을 거절 상태로 바꾸고, 다음 신청이 덮어써도 남도록 이력을 따로 저장합니다."""
    _transact(
        [
            _finish_request(
                rejected["guild_id"],
                rejected["request_id"],
                REJECTED,
                rejected["processed_at"],
            ),
            {
                "Put": {
                    "TableName": TABLE_NAME,
                    "Item": python_to_dynamo({**rejected, "SK": history_sk}),
                }
            },
        ]
    )


def _finish_request(
    guild_id: str,
    request_id: str,
    status: str,
    processed_at: str,
    order_sk: str | None = None,
) -> dict:
    update = "SET #status = :status, processed_at = :processed_at"
    values = {
        ":status": {"S": status},
        ":processed_at": {"S": processed_at},
        ":pending": {"S": PENDING},
        ":request_id": {"S": request_id},
    }
    if order_sk is not None:
        update += ", order_sk = :order_sk"
        values[":order_sk"] = {"S": order_sk}
    return {
        "Update": {
            "TableName": TABLE_NAME,
            "Key": {"PK": {"S": f"GUILD#{guild_id}"}, "SK": {"S": PAYMENT_REQUEST_SK}},
            "UpdateExpression": update,
            "ConditionExpression": "request_id = :request_id AND #status = :pending",
            "ExpressionAttributeNames": {"#status": "status"},
            "ExpressionAttributeValues": values,
        }
    }


def _transact(items: list[dict]) -> None:
    try:
        dynamodb.transact_write_items(TransactItems=items)
    except ClientError as e:
        if e.response["Error"]["Code"] == "TransactionCanceledException":
            raise PurchaseConflictError() from e
        raise


def set_current_count(guild_id: str, count: int) -> None:
    guild_pk = f"GUILD#{guild_id}"
    dynamodb.update_item(
        TableName=TABLE_NAME,
        Key={"PK": {"S": guild_pk}, "SK": {"S": guild_pk}},
        UpdateExpression="SET current_count = :real_count",
        ExpressionAttributeValues={":real_count": {"N": str(count)}},
    )
