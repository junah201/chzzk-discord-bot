import importlib

import pytest
from shared.exceptions import DiscordApiUnavailableError

lookup = importlib.import_module("bot.admin_discord_interactions.lookup")

GUILD_ID = "123456789012345678"
USER_ID = "223456789012345678"


@pytest.fixture
def api(mocker):
    mocker.patch.object(lookup, "get_bot_guild", return_value={"name": "서버"})
    mocker.patch.object(lookup, "get_user", return_value={"username": "buyer"})


@pytest.mark.usefixtures("api")
def test_returns_names():
    assert lookup.lookup_names(GUILD_ID, USER_ID) == {
        "guild_name": "서버",
        "buyer_username": "buyer",
    }


@pytest.mark.usefixtures("api")
def test_failures_become_none():
    lookup.get_bot_guild.side_effect = DiscordApiUnavailableError()
    lookup.get_user.return_value = None

    assert lookup.lookup_names(GUILD_ID, USER_ID) == {
        "guild_name": None,
        "buyer_username": None,
    }


@pytest.mark.usefixtures("api")
def test_invalid_ids_are_not_looked_up():
    lookup.lookup_names("../x", "123")

    lookup.get_bot_guild.assert_not_called()
    lookup.get_user.assert_not_called()
