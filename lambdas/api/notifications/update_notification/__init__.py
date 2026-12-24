import json
import logging
from datetime import UTC, datetime

import boto3
from botocore.exceptions import ClientError
from shared import CHANNEL_TYPE, get_channel, middleware
from shared.discord.utils import ensure_channel_id
from shared.event import get_json_body
from shared.exceptions import BadRequestError, NotificationNotFoundError
from shared.live_message import ensure_message_not_empty
from shared.notification_dispatcher import (
    is_guild_subscription_active,
    is_valid_webhook_url,
    parse_embed_color,
    verify_webhook_guild,
)
from shared.utils import build_response

dynamodb = boto3.client("dynamodb")

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def is_notification_enabled(chzzk_id: str, channel_id: str) -> bool:
    res = dynamodb.get_item(
        TableName="chzzk-bot-db",
        Key={
            "PK": {"S": f"CHZZK#{chzzk_id}"},
            "SK": {"S": f"NOTI#{channel_id}"},
        },
        ProjectionExpression="disable_notification",
        ConsistentRead=True,
    )
    item = res.get("Item", {})
    return not item.get("disable_notification", {"BOOL": False})["BOOL"]


@middleware(require_guild_admin=True, verify_token_app=True)
def handler(event, _context):
    body = get_json_body(event)

    chzzk_id = body.get("chzzk_id")
    guild_id = body.get("guild_id")
    channel_id = body.get("channel_id")
    custom_message = body.get("custom_message", "")

    disable_embed = body.get("disable_embed", False)
    disable_button = body.get("disable_button", False)
    disable_tag = body.get("disable_tag", False)
    disable_notification = body.get("disable_notification", False)
    webhook_url = body.get("webhook_url", "").strip()
    has_webhook_url = "webhook_url" in body
    embed_color = body.get("embed_color", "").strip()
    has_embed_color = "embed_color" in body
    auto_crosspost = body.get("auto_crosspost", False)
    has_auto_crosspost = "auto_crosspost" in body
    is_subscription_active = is_guild_subscription_active(guild_id)

    if not all([chzzk_id, guild_id, channel_id]):
        raise BadRequestError()
    ensure_channel_id(channel_id)
    ensure_message_not_empty(body)
    if webhook_url and not is_valid_webhook_url(webhook_url):
        raise BadRequestError(
            "디스코드 웹훅 URL 형식이 아닙니다.", code="INVALID_WEBHOOK_URL"
        )
    if webhook_url and not is_guild_subscription_active(guild_id):
        raise BadRequestError(
            "커스텀 웹훅은 월간 구독 서버 전용 기능입니다.",
            code="SUBSCRIPTION_REQUIRED",
        )
    if embed_color and parse_embed_color(embed_color) is None:
        raise BadRequestError(
            "임베드 색상은 #RRGGBB 형식으로 입력해 주세요.",
            code="INVALID_EMBED_COLOR",
        )
    if embed_color and not is_subscription_active:
        raise BadRequestError(
            "커스텀 임베드 색상은 월간 구독 서버 전용 기능입니다.",
            code="SUBSCRIPTION_REQUIRED",
        )
    if auto_crosspost and not is_subscription_active:
        raise BadRequestError(
            "공지 채널 자동 게시는 월간 구독 서버 전용 기능입니다.",
            code="SUBSCRIPTION_REQUIRED",
        )
    if webhook_url:
        verify_webhook_guild(webhook_url, guild_id)
    if auto_crosspost:
        channel_data = get_channel(channel_id)
        if not channel_data:
            raise BadRequestError(
                "치직 봇이 이 채널에 접근할 수 없습니다. 채널 권한을 확인해 주세요.",
                code="BOT_CHANNEL_ACCESS_DENIED",
            )
        if channel_data.get("type") != CHANNEL_TYPE.GUILD_NEWS:
            raise BadRequestError(
                "공지 채널 자동 게시는 공지 채널에서만 사용할 수 있습니다.",
                code="CROSSPOST_REQUIRES_ANNOUNCEMENT_CHANNEL",
            )

    try:
        guild_response = dynamodb.get_item(
            TableName="chzzk-bot-db",
            Key={
                "PK": {"S": f"GUILD#{guild_id}"},
                "SK": {"S": f"GUILD#{guild_id}"},
            },
        )

        guild_item = guild_response.get("Item")

        if not guild_item:
            return build_response(
                404,
                "서버 메타데이터를 찾을 수 없습니다. 서버가 삭제되었거나, 알림 설정이 존재하지 않을 수 있습니다. 새로고침 후 다시 시도해주세요. 만약 계속 실패하면 서포트 서버를 통해 관리자에게 문의해주세요.",
            )

        current_count = int(guild_item.get("current_count", {"N": "0"})["N"])
        max_limit = int(guild_item.get("max_limit", {"N": "5"})["N"])

        if current_count > max_limit:
            raise BadRequestError(
                f"등록된 알림 {current_count}개가 슬롯 {max_limit}개를 넘어 수정할 수 없습니다.",
                code="NOTIFICATION_LIMIT_EXCEEDED",
                details={"max_limit": max_limit, "current_count": current_count},
            )

        set_parts = [
            "custom_message = :cm",
            "disable_embed = :de",
            "disable_button = :db",
            "disable_tag = :dt",
            "disable_notification = :dn",
            "is_subscription_active = :isa",
            "chzzk_id = :cid",
            "updated_at = :ua",
        ]
        expression_values = {
            ":cid": {"S": chzzk_id},
            ":cm": {"S": custom_message},
            ":de": {"BOOL": disable_embed},
            ":db": {"BOOL": disable_button},
            ":dt": {"BOOL": disable_tag},
            ":dn": {"BOOL": disable_notification},
            ":gid": {"S": guild_id},
            ":isa": {"BOOL": is_subscription_active},
            ":ua": {"S": datetime.now(UTC).isoformat()},
        }
        # 키가 있으면 빈 값이어도 저장해서 웹훅을 지울 수 있게 한다. (embed_color와 동일)
        if has_webhook_url:
            set_parts.append("webhook_url = :wu")
            expression_values[":wu"] = {"S": webhook_url}
        if has_embed_color:
            set_parts.append("embed_color = :ec")
            expression_values[":ec"] = {"S": embed_color}
        if has_auto_crosspost:
            set_parts.append("auto_crosspost = :ac")
            expression_values[":ac"] = {"BOOL": auto_crosspost}

        # 이미 꺼진 알림은 AUTO_FAIL을 덮어쓰지 않도록 기존 이유를 그대로 둔다.
        if disable_notification and is_notification_enabled(chzzk_id, channel_id):
            set_parts.append("disabled_reason = :dr")
            expression_values[":dr"] = {"S": "USER"}

        update_expression = "SET " + ", ".join(set_parts)
        if not disable_notification:
            update_expression += " REMOVE disabled_reason"

        dynamodb.update_item(
            TableName="chzzk-bot-db",
            Key={
                "PK": {"S": f"CHZZK#{chzzk_id}"},
                "SK": {"S": f"NOTI#{channel_id}"},
            },
            UpdateExpression=update_expression,
            ConditionExpression="guild_id = :gid",
            ExpressionAttributeValues=expression_values,
        )
        logger.info(
            json.dumps(
                {
                    "type": "UPDATE_NOTIFICATION_SUCCESS",
                    "chzzk_id": chzzk_id,
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                }
            )
        )

    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise NotificationNotFoundError() from e

        logger.error(
            json.dumps(
                {
                    "type": "UPDATE_NOTIFICATION_ERROR",
                    "chzzk_id": chzzk_id,
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "error": str(e),
                }
            )
        )
        return build_response(500, "알림 설정 업데이트 중 오류가 발생했습니다.")

    return build_response(204)
