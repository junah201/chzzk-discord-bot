import pytest
from bot.admin_discord_interactions.guides import (
    NOTIFICATION_DELAY_GUIDE,
    PAYMENT_INFO_GUIDE,
    SERVER_ID_GUIDE,
    find_guide,
)


@pytest.mark.parametrize(
    ("topic", "guide"),
    [
        ("server_id", SERVER_ID_GUIDE),
        ("notification_delay", NOTIFICATION_DELAY_GUIDE),
        ("payment_info", PAYMENT_INFO_GUIDE),
    ],
)
def test_find_guide_returns_selected_topic(topic, guide):
    options = [{"name": "주제", "type": 3, "value": topic}]

    assert find_guide(options) is guide


@pytest.mark.parametrize(
    "options",
    [
        [],
        [{"name": "주제", "type": 3, "value": "unknown"}],
        [{"name": "다른옵션", "type": 3, "value": "server_id"}],
    ],
)
def test_find_guide_returns_none_without_known_topic(options):
    assert find_guide(options) is None


@pytest.mark.parametrize("guide", [SERVER_ID_GUIDE, PAYMENT_INFO_GUIDE])
def test_server_id_images_show_pc_then_mobile_publicly(guide):
    data = guide["data"]

    assert "flags" not in data
    assert [e["image"]["url"] for e in data["embeds"]] == [
        "https://chzzk.junah.dev/guides/server-id-pc.png",
        "https://chzzk.junah.dev/guides/server-id-mobile.png",
    ]
    # 임베드의 url이 같으면 디스코드가 이미지를 하나로 묶어 가로로 보여준다.
    assert all("url" not in e for e in data["embeds"])


def test_notification_delay_guide_is_public_plain_message():
    data = NOTIFICATION_DELAY_GUIDE["data"]

    assert set(data) == {"content"}
    assert data["content"].startswith("방송을 시작한 뒤")


def test_payment_info_guide_asks_for_depositor_name_and_server_id():
    content = PAYMENT_INFO_GUIDE["data"]["content"]

    assert "- **입금자명**" in content
    assert "- **요금제를 적용할 서버의 ID**" in content
