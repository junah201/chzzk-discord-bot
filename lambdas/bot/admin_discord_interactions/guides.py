from shared import BUTTON_STYLE, COMPONENT_TYPE
from shared.discord.bot import reply

SITE_URL = "https://chzzk.junah.dev"
EMBED_COLOR = 0x02E895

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
            "image": {"url": f"{SITE_URL}/guides/server-id-pc.png"},
        },
        {
            "description": "**모바일 화면**",
            "color": EMBED_COLOR,
            "image": {"url": f"{SITE_URL}/guides/server-id-mobile.png"},
        },
    ],
    components=[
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
    ],
)

# 키는 디스코드에 등록한 /가이드 명령어의 `주제` 선택지 value와 같아야 한다.
GUIDES = {"server_id": SERVER_ID_GUIDE}


def find_guide(options: list[dict]) -> dict | None:
    topic = next((o.get("value") for o in options if o.get("name") == "주제"), None)
    return GUIDES.get(topic)
