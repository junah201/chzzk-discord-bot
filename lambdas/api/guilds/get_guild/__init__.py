import json
import logging
import os
from datetime import UTC, datetime

import boto3
import requests
from requests.adapters import HTTPAdapter
from shared import middleware
from shared.discord.utils import DISCORD_API_BASE_URL
from shared.event import get_path_param
from shared.exceptions import (
    BadRequestError,
    BotNotJoinedError,
    DiscordApiError,
    DiscordApiUnavailableError,
    ServerNotFoundError,
)
from shared.payment_request import PAYMENT_REQUEST_SK, is_visible
from shared.utils import build_response, pick
from urllib3.util import Timeout
from urllib3.util.retry import Retry

logger = logging.getLogger()
logger.setLevel(logging.INFO)

DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN")

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("chzzk-bot-db")

session = requests.Session()
retries = Retry(
    total=3,
    backoff_factor=0.5,
    status_forcelist=[500, 502, 503, 504],
    raise_on_status=False,
)
adapter = HTTPAdapter(max_retries=retries, pool_connections=10, pool_maxsize=10)
session.mount("https://", adapter)
session.headers.update({"Authorization": f"Bot {DISCORD_TOKEN}"})


@middleware(require_guild_admin=True)
def handler(event, _context):
    guild_id = get_path_param(event, "guild_id")

    if not guild_id:
        logger.info(
            json.dumps(
                {
                    "type": "MISSING_GUILD_ID",
                }
            )
        )
        raise BadRequestError()

    try:
        res = session.get(
            f"{DISCORD_API_BASE_URL}/guilds/{guild_id}",
            params={"with_counts": "true"},
            timeout=Timeout(connect=3.05, read=5.0),
        )
    except requests.exceptions.RequestException as e:
        logger.error(
            json.dumps(
                {
                    "type": "DISCORD_CONNECTION_FAILURE",
                    "guild_id": guild_id,
                    "error": str(e),
                }
            )
        )
        raise DiscordApiUnavailableError() from e

    logger.info(
        json.dumps(
            {
                "type": "GET_GUILD_BY_ID",
                "guild_id": guild_id,
                "status_code": res.status_code,
                "response": res.text,
            }
        )
    )

    if res.status_code == 404:
        raise ServerNotFoundError()

    if res.status_code == 403:
        raise BotNotJoinedError()

    if res.status_code != 200:
        raise DiscordApiError(res)

    ALLOWED_KEYS = {"id", "name", "icon", "description", "approximate_member_count"}
    guild_data = pick(res.json(), ALLOWED_KEYS)

    guild_res = table.get_item(
        Key={
            "PK": f"GUILD#{guild_id}",
            "SK": f"GUILD#{guild_id}",
        }
    )
    guild_item = guild_res.get("Item")

    current_count = int(guild_item.get("current_count", 0)) if guild_item else 0
    max_limit = int(guild_item.get("max_limit", 5)) if guild_item else 5

    guild_data["current_count"] = current_count
    guild_data["max_limit"] = max_limit

    now = datetime.now(UTC)
    guild_data["subscription_expires_at"] = get_subscription_expires_at(guild_id, now)
    guild_data["payment_request"] = get_payment_request(guild_id, now)

    return build_response(200, data=guild_data)


def get_subscription_expires_at(guild_id: str, now: datetime) -> str | None:
    subscription = _get_item(guild_id, "SUB#CURRENT")
    if not subscription or subscription.get("status") != "ACTIVE":
        return None
    expires_at = subscription.get("expires_at")
    if not expires_at or datetime.fromisoformat(expires_at) <= now:
        return None
    return expires_at


def get_payment_request(guild_id: str, now: datetime) -> dict | None:
    request = _get_item(guild_id, PAYMENT_REQUEST_SK)
    if not request or not is_visible(request, now):
        return None
    return {
        **pick(
            request,
            {"request_id", "product_type", "status", "requested_at", "processed_at"},
        ),
        "amount": int(request["amount"]),
    }


def _get_item(guild_id: str, sk: str) -> dict | None:
    return table.get_item(Key={"PK": f"GUILD#{guild_id}", "SK": sk}).get("Item")
