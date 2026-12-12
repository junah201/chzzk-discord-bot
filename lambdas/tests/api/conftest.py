import importlib

import pytest
from shared.exceptions import UnauthorizedError

middleware_module = importlib.import_module("shared.middleware")


@pytest.fixture
def verify_token_application(mocker):
    """verify_token_app=True 핸들러에서 토큰을 치직 앱에서 발급된 것으로 통과시킨다."""
    return mocker.patch.object(middleware_module, "verify_token_application")


@pytest.fixture
def as_admin(mocker, request):
    """require_guild_admin=True 핸들러에서 요청한 유저를 서버 관리자로 통과시킨다."""
    request.getfixturevalue("verify_token_application")
    return mocker.patch.object(middleware_module, "is_guild_admin", return_value=True)


@pytest.fixture
def foreign_app_token(verify_token_application):
    """다른 앱에서 발급된 토큰으로 요청한 상황을 만든다."""
    verify_token_application.side_effect = UnauthorizedError()
    return verify_token_application
