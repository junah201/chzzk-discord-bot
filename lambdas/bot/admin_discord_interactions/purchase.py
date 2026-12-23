from dataclasses import dataclass
from datetime import datetime

from dateutil.relativedelta import relativedelta
from shared.products import (
    MONTHLY_SUB,
    MONTHLY_SUB_AMOUNT,
    SLOT_PRODUCTS,
    SUBSCRIPTION_MAX_LIMIT,
)
from shared.utils import to_kst_string


@dataclass(frozen=True)
class Purchase:
    order_item: dict
    old_max_limit: int
    new_max_limit: int
    message: str
    subscription_item: dict | None = None


def order_sk(now: datetime, short_id: str) -> str:
    return f"ORDER#{now:%Y%m%d%H%M%S}#{short_id}"


def build_purchase(
    *,
    guild_id: str,
    buyer_id: str,
    product_type: str,
    old_max_limit: int,
    now: datetime,
    sk: str,
    current_subscription: dict | None = None,
    details: dict[str, str | None] | None = None,
) -> Purchase | None:
    """상품 구매로 저장할 아이템과 결과 메시지를 만듭니다. 모르는 상품이면 None을 반환합니다.
    current_subscription은 Table 리소스로 읽은 SUB#CURRENT 아이템입니다.
    details는 주문에 함께 남길 문자열 필드이며, 값이 없는 필드는 저장하지 않습니다.
    """
    if product_type in SLOT_PRODUCTS:
        purchase = _build_slot_purchase(
            guild_id, buyer_id, product_type, old_max_limit, now, sk
        )
    elif product_type == MONTHLY_SUB:
        purchase = _build_monthly_subscription(
            guild_id,
            buyer_id,
            old_max_limit,
            now,
            sk,
            renewal_base(now, current_subscription),
        )
    else:
        return None
    purchase.order_item.update(
        {key: {"S": value} for key, value in (details or {}).items() if value}
    )
    return purchase


def renewal_base(now: datetime, current_subscription: dict | None) -> datetime:
    """구독 기간을 더할 기준 시각입니다. 활성 구독이 남아 있으면 그 만료일, 아니면 now입니다."""
    if not current_subscription or current_subscription.get("status") != "ACTIVE":
        return now
    expires_at = current_subscription.get("expires_at")
    if not expires_at:
        return now
    return max(now, datetime.fromisoformat(expires_at))


def _order_item(
    guild_id, buyer_id, product_type, amount, now, sk, slot_info: dict
) -> dict:
    return {
        "PK": {"S": f"GUILD#{guild_id}"},
        "SK": {"S": sk},
        "type": {"S": "ORDER"},
        "guild_id": {"S": guild_id},
        "buyer_discord_id": {"S": buyer_id},
        "product_type": {"S": product_type},
        "amount": {"N": str(amount)},
        "payment_status": {"S": "SUCCESS"},
        "purchased_at": {"S": now.isoformat()},
        "slot_info": {"M": {k: {"N": str(v)} for k, v in slot_info.items()}},
    }


def _build_slot_purchase(guild_id, buyer_id, product_type, old_max_limit, now, sk):
    added_slots, amount = SLOT_PRODUCTS[product_type]
    new_max_limit = old_max_limit + added_slots
    order_item = _order_item(
        guild_id,
        buyer_id,
        product_type,
        amount,
        now,
        sk,
        {
            "previous_slot": old_max_limit,
            "added_slot": added_slots,
            "final_slot": new_max_limit,
        },
    )
    message = (
        f"**단일 구매 슬롯 추가 완료!**\n"
        f"- 서버 ID: `{guild_id}`\n"
        f"- 구매자 ID: `{buyer_id}`\n"
        f"- 상품: `₩{amount:,} 단일 구매 (+{added_slots}개)`\n"
        f"- 슬롯 변경: 기존 **{old_max_limit}개**에서 **{new_max_limit}개**로 늘어났습니다."
    )
    return Purchase(
        order_item=order_item,
        old_max_limit=old_max_limit,
        new_max_limit=new_max_limit,
        message=message,
    )


def _build_monthly_subscription(guild_id, buyer_id, old_max_limit, now, sk, base):
    # 정확히 1달 뒤로 계산 (예: 1월 31일 -> 2월 28일)
    expires_at = base + relativedelta(months=1)
    order_item = _order_item(
        guild_id,
        buyer_id,
        MONTHLY_SUB,
        MONTHLY_SUB_AMOUNT,
        now,
        sk,
        {"previous_slot": old_max_limit, "final_slot": SUBSCRIPTION_MAX_LIMIT},
    )
    order_item["period_start"] = {"S": base.isoformat()}
    order_item["period_end"] = {"S": expires_at.isoformat()}
    subscription_item = {
        "PK": {"S": f"GUILD#{guild_id}"},
        "SK": {"S": "SUB#CURRENT"},
        "type": {"S": "SUBSCRIPTION"},
        "guild_id": {"S": guild_id},
        "buyer_discord_id": {"S": buyer_id},
        "plan_type": {"S": MONTHLY_SUB},
        "status": {"S": "ACTIVE"},
        "amount": {"N": str(MONTHLY_SUB_AMOUNT)},
        "purchased_at": {"S": now.isoformat()},
        "expires_at": {"S": expires_at.isoformat()},
        "auto_renew": {"BOOL": False},
    }
    message = (
        f"**월 정기 구독 등록 완료!**\n"
        f"- 서버 ID: `{guild_id}`\n"
        f"- 구매자 ID: `{buyer_id}`\n"
        f"- 상품: `월 ₩{MONTHLY_SUB_AMOUNT:,} 정기 구독`\n"
        f"- 슬롯 변경: 기존 **{old_max_limit}개**에서 **{SUBSCRIPTION_MAX_LIMIT}개**로 늘어났습니다.\n"
        f"- 구독 만료일: `{to_kst_string(expires_at)} KST`"
    )
    return Purchase(
        order_item=order_item,
        old_max_limit=old_max_limit,
        new_max_limit=SUBSCRIPTION_MAX_LIMIT,
        message=message,
        subscription_item=subscription_item,
    )
