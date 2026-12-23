import json
import logging
import os
import uuid
from datetime import UTC, datetime

from api.payments.create_payment_request import service
from shared import middleware
from shared.discord.utils import get_bot_guild, get_current_user, send_message
from shared.event import get_json_body, get_path_param, get_token
from shared.exceptions import (
    BadRequestError,
    PaymentRequestPendingError,
    PaymentRequestSendError,
    SlotPurchaseUnavailableError,
)
from shared.payment_request import PAYMENT_REQUEST_SK, PENDING, build_admin_message
from shared.products import SLOT_PRODUCTS, SUBSCRIPTION_MAX_LIMIT, product_amount
from shared.utils import build_response, pick

ADMIN_DISCORD_TOKEN = os.environ.get("ADMIN_DISCORD_TOKEN")
DISCORD_PAYMENT_REQUEST_CHANNEL_ID = os.environ.get(
    "DISCORD_PAYMENT_REQUEST_CHANNEL_ID"
)
MAX_DEPOSITOR_NAME_LENGTH = 20

logger = logging.getLogger()
logger.setLevel(logging.INFO)


# 입금자명(실명)이 로그에 남지 않게 한다.
@middleware(require_guild_admin=True, verify_token_app=True, log_body=False)
def handler(event, _context):
    guild_id = get_path_param(event, "guild_id")
    if not guild_id:
        raise BadRequestError()

    body = get_json_body(event)
    product_type = body.get("product_type")
    amount = product_amount(product_type) if isinstance(product_type, str) else None
    if amount is None:
        raise BadRequestError("알 수 없는 상품입니다.", code="INVALID_PRODUCT")
    depositor_name = parse_depositor_name(body.get("depositor_name"))

    if product_type in SLOT_PRODUCTS and (
        service.get_max_limit(guild_id) >= SUBSCRIPTION_MAX_LIMIT
    ):
        raise SlotPurchaseUnavailableError()

    user = get_current_user(get_token(event))
    guild = get_bot_guild(guild_id)

    request = {
        "PK": f"GUILD#{guild_id}",
        "SK": PAYMENT_REQUEST_SK,
        "type": "PAYMENT_REQUEST",
        "request_id": uuid.uuid4().hex[:16],
        "guild_id": guild_id,
        "guild_name": guild["name"],
        "buyer_discord_id": user["id"],
        "buyer_username": user["username"],
        "product_type": product_type,
        "amount": amount,
        "depositor_name": depositor_name,
        "status": PENDING,
        "requested_at": datetime.now(UTC).isoformat(),
    }
    if not service.save_request(request):
        raise PaymentRequestPendingError()

    res = send_message(
        channel_id=DISCORD_PAYMENT_REQUEST_CHANNEL_ID,
        data=build_admin_message(request),
        token=ADMIN_DISCORD_TOKEN,
    )
    if res.status_code not in (200, 201):
        logger.error(
            json.dumps(
                {
                    "type": "PAYMENT_REQUEST_SEND_ERROR",
                    "guild_id": guild_id,
                    "status_code": res.status_code,
                    "text": res.text[:1000],
                },
                ensure_ascii=False,
            )
        )
        # 관리자가 모르는 신청이 대기 상태로 남으면 다시 신청할 수 없으므로 지운다.
        service.delete_request(request)
        raise PaymentRequestSendError()

    return build_response(
        201,
        data=pick(
            request, {"request_id", "product_type", "amount", "status", "requested_at"}
        ),
    )


def parse_depositor_name(value) -> str:
    name = value.strip() if isinstance(value, str) else ""
    if not name or len(name) > MAX_DEPOSITOR_NAME_LENGTH or not name.isprintable():
        raise BadRequestError(
            f"입금자명을 {MAX_DEPOSITOR_NAME_LENGTH}자 이내로 입력해 주세요.",
            code="INVALID_DEPOSITOR_NAME",
        )
    return name
