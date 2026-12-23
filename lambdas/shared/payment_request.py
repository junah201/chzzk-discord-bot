from datetime import datetime, timedelta

from shared.discord import BUTTON_STYLE, COMPONENT_TYPE
from shared.products import product_label
from shared.utils import to_kst_string

PAYMENT_REQUEST_SK = "PAYMENT_REQUEST#CURRENT"
PENDING = "PENDING"
APPROVED = "APPROVED"
REJECTED = "REJECTED"

APPROVE_ACTION = "payment_approve"
REJECT_ACTION = "payment_reject"

RESULT_VISIBLE_PERIOD = timedelta(days=3)

_STATUS_STYLES = {
    PENDING: ("입금 확인 대기", 0xF59E0B),
    APPROVED: ("승인 완료", 0x10B981),
    REJECTED: ("거절됨", 0xEF4444),
}


def is_visible(request: dict, now: datetime) -> bool:
    """대시보드에 보여줄 신청인지 확인합니다. 처리된 신청은 3일 동안만 보여줍니다."""
    if request["status"] == PENDING:
        return True
    processed_at = datetime.fromisoformat(request["processed_at"])
    return now - processed_at < RESULT_VISIBLE_PERIOD


def _button(label: str, style: int, action: str, request: dict) -> dict:
    return {
        "type": COMPONENT_TYPE.BUTTON,
        "style": style,
        "label": label,
        "custom_id": f"{action}:{request['guild_id']}:{request['request_id']}",
    }


def parse_custom_id(custom_id: str | None) -> tuple[str, str, str] | None:
    """버튼의 custom_id를 (action, guild_id, request_id)로 나눕니다."""
    parts = (custom_id or "").split(":")
    if len(parts) != 3 or parts[0] not in (APPROVE_ACTION, REJECT_ACTION):
        return None
    return parts[0], parts[1], parts[2]


def _code(value: str) -> str:
    return f"`{value.replace('`', chr(39))}`"


def build_admin_message(
    request: dict, note: str | None = None, retry: bool = False
) -> dict:
    """관리자 채널에 보낼 신청 메시지입니다. 처리된 신청이면 버튼을 뺍니다.
    retry가 True이면 처리된 신청에도 승인 버튼을 남겨서 구독 적용을 다시 시도할 수 있게 합니다.
    """
    title, color = _STATUS_STYLES[request["status"]]
    fields = [
        ("입금자명", _code(request["depositor_name"])),
        ("금액", f"₩{int(request['amount']):,}"),
        ("상품", product_label(request["product_type"])),
        ("서버", f"{_code(request['guild_name'])}\n`{request['guild_id']}`"),
        (
            "구매자",
            f"{_code(request['buyer_username'])}\n`{request['buyer_discord_id']}`",
        ),
        ("신청 시각", f"{to_kst_string(request['requested_at'])} KST"),
    ]
    embed = {
        "title": f"결제 신청 · {title}",
        "color": color,
        "fields": [{"name": n, "value": v, "inline": True} for n, v in fields],
    }
    if note:
        embed["description"] = note

    buttons = []
    if request["status"] == PENDING:
        buttons = [
            _button("승인", BUTTON_STYLE.SUCCESS, APPROVE_ACTION, request),
            _button("거절", BUTTON_STYLE.DANGER, REJECT_ACTION, request),
        ]
    elif retry:
        buttons = [_button("다시 적용", BUTTON_STYLE.PRIMARY, APPROVE_ACTION, request)]

    return {
        "embeds": [embed],
        "components": [{"type": COMPONENT_TYPE.ACTION_ROW, "components": buttons}]
        if buttons
        else [],
        "allowed_mentions": {"parse": []},
    }
