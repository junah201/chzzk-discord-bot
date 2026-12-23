import json
import logging
from concurrent.futures import ThreadPoolExecutor

from shared.discord.utils import get_bot_guild, get_user, is_snowflake

logger = logging.getLogger()

# 디스코드 인터랙션은 3초 안에 응답해야 하므로 짧게 기다린다.
LOOKUP_TIMEOUT_SEC = 1


def lookup_names(guild_id: str, user_id: str) -> dict[str, str | None]:
    """주문에 남길 서버명과 유저명을 조회합니다. 조회하지 못한 값은 None입니다."""
    with ThreadPoolExecutor(max_workers=2) as executor:
        guild_name = executor.submit(_lookup, get_bot_guild, guild_id, "name")
        username = executor.submit(_lookup, get_user, user_id, "username")
        return {
            "guild_name": guild_name.result(),
            "buyer_username": username.result(),
        }


def _lookup(fetch, id_: str, key: str) -> str | None:
    if not is_snowflake(id_):
        return None
    try:
        return (fetch(id_, timeout=LOOKUP_TIMEOUT_SEC) or {}).get(key)
    except Exception as e:
        logger.warning(
            json.dumps(
                {"type": "ORDER_NAME_LOOKUP_ERROR", "id": id_, "error": str(e)},
                ensure_ascii=False,
            )
        )
        return None
