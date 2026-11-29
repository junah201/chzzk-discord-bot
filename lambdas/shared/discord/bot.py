import json
import logging

from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

from shared.discord.dataclass import INTERACTION_CALLBACK_TYPE

EPHEMERAL = 64

PONG = {"type": INTERACTION_CALLBACK_TYPE.PONG}
INVALID_SIGNATURE_RESPONSE = {"statusCode": 401, "body": "Invalid request signature"}

logger = logging.getLogger()


def verify_signature(public_key: str, headers: dict | None, raw_body: str) -> bool:
    # 공개 키 설정이 잘못되면 모든 요청이 실패하므로 서명 실패(401)로 숨기지 않고 500으로 드러낸다.
    verify_key = VerifyKey(bytes.fromhex(public_key))
    headers = headers or {}
    signature = headers.get("x-signature-ed25519")
    timestamp = headers.get("x-signature-timestamp")
    try:
        verify_key.verify(f"{timestamp}{raw_body}".encode(), bytes.fromhex(signature))
    # 서명 헤더가 없거나(None), 16진수가 아니거나(ValueError), 64바이트가 아니면(nacl ValueError)
    # 디스코드가 보낸 요청이 아니므로 500 대신 서명 실패로 처리한다.
    except (BadSignatureError, TypeError, ValueError) as e:
        logger.info(
            json.dumps(
                {"type": "INVALID_REQUEST_SIGNATURE", "exception": str(e)},
                ensure_ascii=False,
            )
        )
        return False
    return True


def reply(
    content: str | None = None,
    *,
    embeds: list[dict] | None = None,
    components: list[dict] | None = None,
    ephemeral: bool = False,
) -> dict:
    data = {}
    if content is not None:
        data["content"] = content
    if embeds is not None:
        data["embeds"] = embeds
    if components is not None:
        data["components"] = components
    if ephemeral:
        data["flags"] = EPHEMERAL
    return {"type": INTERACTION_CALLBACK_TYPE.CHANNEL_MESSAGE_WITH_SOURCE, "data": data}
