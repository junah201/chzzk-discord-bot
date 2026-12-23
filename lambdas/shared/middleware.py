import json
import logging
import traceback

from shared.discord.utils import is_guild_admin, verify_token_application
from shared.event import get_guild_id, get_token
from shared.exceptions import (
    BadRequestError,
    BaseException,
    InternalServerError,
    UnauthorizedError,
    UserNotAdminError,
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

JSON_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Content-Type": "application/json",
}


REDACTED = "[REDACTED]"
SENSITIVE_HEADERS = {"authorization", "cookie"}


def redact_event(event: dict, log_body: bool = True) -> dict:
    """로그에 남길 이벤트에서 로그인 토큰을 가립니다. log_body가 False이면 본문도 가립니다."""
    redacted = dict(event)
    for key in ("headers", "multiValueHeaders"):
        if redacted.get(key):
            redacted[key] = {
                name: REDACTED if name.lower() in SENSITIVE_HEADERS else value
                for name, value in redacted[key].items()
            }
    if not log_body and redacted.get("body"):
        redacted["body"] = REDACTED
    return redacted


def require_token(event: dict) -> str:
    token = get_token(event)
    if token is None:
        logger.info(json.dumps({"type": "MISSING_TOKEN"}))
        raise UnauthorizedError()
    return token


def require_guild_id(event: dict) -> str:
    try:
        guild_id = get_guild_id(event)
    except BadRequestError:
        logger.info(json.dumps({"type": "INVALID_JSON_BODY"}))
        raise
    if guild_id is None:
        logger.info(json.dumps({"type": "MISSING_GUILD_ID"}))
        raise BadRequestError()
    return guild_id


def check_guild_admin(guild_id: str, token: str) -> None:
    # 따로 rate limit을 두지 않은 이유: token은 요청한 유저의 OAuth 토큰이다.
    # 디스코드는 토큰별로 rate limit을 걸기 때문에 요청을 반복한 유저만
    # 429를 받고, 다른 유저는 영향을 받지 않는다.
    try:
        is_admin = is_guild_admin(guild_id, token)
    except BaseException as e:
        logger.info(
            json.dumps(
                {"type": "ADMIN_CHECK_FAILED", "guild_id": guild_id, "code": e.code}
            )
        )
        raise

    if not is_admin:
        logger.info(json.dumps({"type": "NOT_ADMIN", "guild_id": guild_id}))
        raise UserNotAdminError()


def with_json_headers(res: dict | None) -> dict:
    res = res or {}
    return {**res, "headers": {**res.get("headers", {}), **JSON_HEADERS}}


def middleware(
    require_guild_admin: bool = False,
    verify_token_app: bool = False,
    log_body: bool = True,
):
    if verify_token_app and not require_guild_admin:
        raise ValueError("verify_token_app requires require_guild_admin=True")

    def outer(func):
        def inner(event, context):
            logger.info(json.dumps(redact_event(event, log_body)))

            try:
                if require_guild_admin:
                    token = require_token(event)
                    guild_id = require_guild_id(event)
                    if verify_token_app:
                        verify_token_application(token)
                    check_guild_admin(guild_id, token)
                res = func(event, context)
            except BaseException as e:
                res = e.to_dict()
            except Exception as e:
                logger.error(
                    json.dumps(
                        {"error": str(e), "traceback": traceback.format_exc()},
                        ensure_ascii=False,
                    )
                )
                res = InternalServerError().to_dict()

            return with_json_headers(res)

        return inner

    return outer
