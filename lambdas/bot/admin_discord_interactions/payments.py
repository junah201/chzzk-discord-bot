import json
import logging
import uuid
from datetime import datetime

from bot.admin_discord_interactions import service
from bot.admin_discord_interactions.purchase import build_purchase, order_sk
from shared import INTERACTION_CALLBACK_TYPE
from shared.discord.bot import reply
from shared.notification_dispatcher import activate_subscription_for_guild
from shared.payment_request import (
    APPROVE_ACTION,
    APPROVED,
    PENDING,
    REJECTED,
    build_admin_message,
)
from shared.products import (
    DEFAULT_MAX_LIMIT,
    MONTHLY_SUB,
    SLOT_PRODUCTS,
    SUBSCRIPTION_MAX_LIMIT,
)

logger = logging.getLogger()

CONFLICT_MESSAGE = (
    "❌ 처리하는 동안 서버 정보가 바뀌어 적용하지 않았습니다. 다시 눌러 주세요."
)


def handle_payment_button(
    action: str, guild_id: str, request_id: str, now: datetime
) -> dict:
    try:
        request = service.get_payment_request(guild_id)
        if request is None or request["request_id"] != request_id:
            return reply(
                "❌ 신청을 찾을 수 없습니다. 취소되었거나 이미 처리된 신청입니다.",
                ephemeral=True,
            )
        if request["status"] == PENDING:
            if action == APPROVE_ACTION:
                return _approve(request, now)
            return _reject(request, now)
        # 처리는 끝났지만 메시지가 갱신되지 않았거나, 구독 적용을 다시 시도하는 경우
        if request["status"] == APPROVED:
            return _apply_and_update(request)
        return _update_message(request)

    except service.PurchaseConflictError:
        return reply(CONFLICT_MESSAGE, ephemeral=True)
    except Exception as e:
        logger.error(
            json.dumps(
                {
                    "type": "PAYMENT_REQUEST_PROCESS_ERROR",
                    "guild_id": guild_id,
                    "request_id": request_id,
                    "action": action,
                    "error": str(e),
                },
                ensure_ascii=False,
            )
        )
        return reply(f"❌ 처리 중 오류가 발생했습니다: {e}", ephemeral=True)


def _approve(request: dict, now: datetime) -> dict:
    guild_id = request["guild_id"]
    product_type = request["product_type"]
    guild = service.get_guild(guild_id) or {}
    max_limit = int(guild.get("max_limit", DEFAULT_MAX_LIMIT))
    if product_type in SLOT_PRODUCTS and max_limit >= SUBSCRIPTION_MAX_LIMIT:
        return reply(
            "❌ 구독 중인 서버라 슬롯을 추가할 수 없습니다. "
            "신청을 거절하고 구매자에게 환불해 주세요.",
            ephemeral=True,
        )

    purchase = build_purchase(
        guild_id=guild_id,
        buyer_id=request["buyer_discord_id"],
        product_type=product_type,
        old_max_limit=max_limit,
        now=now,
        sk=order_sk(now, str(uuid.uuid4())[:16]),
        current_subscription=(
            service.get_subscription(guild_id) if product_type == MONTHLY_SUB else None
        ),
        details={
            "buyer_username": request["buyer_username"],
            "depositor_name": request["depositor_name"],
            "guild_name": request["guild_name"],
            "source": "DASHBOARD",
            "request_id": request["request_id"],
            "requested_at": request["requested_at"],
        },
    )
    processed_at = now.isoformat()
    service.save_purchase(
        guild_id,
        purchase,
        request_id=request["request_id"],
        processed_at=processed_at,
    )
    return _apply_and_update(
        {**request, "status": APPROVED, "processed_at": processed_at},
        note=f"슬롯: {purchase.old_max_limit}개 → {purchase.new_max_limit}개",
    )


def _apply_and_update(request: dict, note: str | None = None) -> dict:
    if request["product_type"] != MONTHLY_SUB:
        return _update_message(request, note=note)
    try:
        activate_subscription_for_guild(request["guild_id"])
    except Exception as e:
        logger.error(
            json.dumps(
                {
                    "type": "SUBSCRIPTION_ACTIVATE_NOTI_ERROR",
                    "guild_id": request["guild_id"],
                    "error": str(e),
                },
                ensure_ascii=False,
            )
        )
        return _update_message(
            request,
            note="⚠️ 구독은 등록됐지만 기존 알림에 구독 기능을 켜지 못했습니다. "
            "아래 버튼으로 다시 적용해 주세요.",
            retry=True,
        )
    return _update_message(request, note=note)


def _reject(request: dict, now: datetime) -> dict:
    rejected = {**request, "status": REJECTED, "processed_at": now.isoformat()}
    service.reject_payment_request(
        rejected,
        history_sk=f"PAYMENT_REQUEST#{now:%Y%m%d%H%M%S}#{request['request_id']}",
    )
    return _update_message(rejected)


def _update_message(request: dict, note: str | None = None, retry=False) -> dict:
    return {
        "type": INTERACTION_CALLBACK_TYPE.UPDATE_MESSAGE,
        "data": build_admin_message(request, note=note, retry=retry),
    }
