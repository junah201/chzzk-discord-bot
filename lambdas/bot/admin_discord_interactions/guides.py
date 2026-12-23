from shared import BUTTON_STYLE, COMPONENT_TYPE
from shared.discord.bot import reply

SITE_URL = "https://chzzk.junah.dev"
EMBED_COLOR = 0x02E895

SERVER_ID_PC_IMAGE = {"url": f"{SITE_URL}/guides/server-id-pc.png"}
SERVER_ID_MOBILE_EMBED = {
    "description": "**모바일 화면**",
    "color": EMBED_COLOR,
    "image": {"url": f"{SITE_URL}/guides/server-id-mobile.png"},
}
DASHBOARD_BUTTON = [
    {
        "type": COMPONENT_TYPE.ACTION_ROW,
        "components": [
            {
                "type": COMPONENT_TYPE.BUTTON,
                "style": BUTTON_STYLE.LINK,
                "label": "대시보드 열기",
                "url": f"{SITE_URL}/dashboard/",
            }
        ],
    }
]

SERVER_ID_GUIDE = reply(
    embeds=[
        {
            "title": "서버 ID 복사 방법",
            "description": (
                "1. 치직 대시보드에 로그인합니다.\n"
                "2. 서버 목록에서 ID를 복사할 서버를 선택합니다.\n"
                "3. 서버 이름 아래의 **ID 버튼**을 누릅니다.\n\n"
                "**복사한 서버 ID를 이 채널에 붙여넣어 주세요.**\n\n"
                "**PC 화면**"
            ),
            "color": EMBED_COLOR,
            "image": SERVER_ID_PC_IMAGE,
        },
        SERVER_ID_MOBILE_EMBED,
    ],
    components=DASHBOARD_BUTTON,
)

NOTIFICATION_DELAY_GUIDE = reply(
    "방송을 시작한 뒤 알림이 오기까지 최대 5분 정도 걸릴 수 있습니다.\n\n"
    "치직은 17,000개 이상의 치지직 채널을 약 5분마다 확인합니다. "
    "그래서 방송을 시작한 시점에 따라 알림이 바로 오기도 하고, 몇 분 뒤에 오기도 합니다. "
    "양해 부탁드립니다.\n\n"
    "**알림이 10분 이상 늦었다면 아래 정보를 이 채널에 남겨 주세요. "
    "원인을 확인해 보겠습니다.**\n"
    "- 디스코드 서버 ID\n"
    "- 치지직 채널 주소 또는 ID\n"
    "- 방송을 시작한 시각과 알림이 온 시각"
)

PAYMENT_INFO_GUIDE = reply(
    "입금해 주셔서 감사합니다. 아래 두 가지를 이 채널에 남겨 주시면, "
    "입금을 확인한 뒤 요금제를 적용해 드리겠습니다.\n\n"
    "- **입금자명**\n"
    "- **요금제를 적용할 서버의 ID**\n\n"
    "**서버 ID 복사 방법**\n"
    "치직 대시보드에서 서버를 선택하고, 서버 이름 아래의 **ID 버튼**을 눌러 주세요.",
    embeds=[
        {
            "description": "**PC 화면**",
            "color": EMBED_COLOR,
            "image": SERVER_ID_PC_IMAGE,
        },
        SERVER_ID_MOBILE_EMBED,
    ],
    components=DASHBOARD_BUTTON,
)

# 키는 디스코드에 등록한 /가이드 명령어의 `주제` 선택지 value와 같아야 한다.
GUIDES = {
    "server_id": SERVER_ID_GUIDE,
    "notification_delay": NOTIFICATION_DELAY_GUIDE,
    "payment_info": PAYMENT_INFO_GUIDE,
}


def find_guide(options: list[dict]) -> dict | None:
    topic = next((o.get("value") for o in options if o.get("name") == "주제"), None)
    return GUIDES.get(topic)
