import logging

import boto3
from boto3.dynamodb.conditions import Key
from shared import middleware
from shared.event import get_path_param
from shared.exceptions import BadRequestError
from shared.utils import build_response, pick

logger = logging.getLogger()
logger.setLevel(logging.INFO)

table = boto3.resource("dynamodb").Table("chzzk-bot-db")

# 입금자명과 구매자 정보는 다른 관리자에게 보이지 않도록 응답에 넣지 않는다.
PUBLIC_KEYS = {"product_type", "purchased_at", "period_end"}


@middleware(require_guild_admin=True)
def handler(event, _context):
    guild_id = get_path_param(event, "guild_id")
    if not guild_id:
        raise BadRequestError()
    return build_response(200, data=[to_public(o) for o in query_orders(guild_id)])


def to_public(order: dict) -> dict:
    slot_info = order.get("slot_info", {})
    return {
        **pick(order, PUBLIC_KEYS),
        "amount": int(order["amount"]),
        **{
            key: int(slot_info[key])
            for key in ("previous_slot", "final_slot")
            if key in slot_info
        },
    }


def query_orders(guild_id: str) -> list[dict]:
    orders = []
    query_args = {
        "KeyConditionExpression": Key("PK").eq(f"GUILD#{guild_id}")
        & Key("SK").begins_with("ORDER#"),
        "ScanIndexForward": False,
    }
    while True:
        response = table.query(**query_args)
        orders.extend(response["Items"])
        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            return orders
        query_args["ExclusiveStartKey"] = last_key
