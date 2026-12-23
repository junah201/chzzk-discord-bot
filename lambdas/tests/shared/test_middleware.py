import importlib
import json

import pytest
from shared import middleware
from shared.discord.utils import AdminGuildsResult
from shared.exceptions import BadRequestError, UnauthorizedError, UserNotAdminError
from shared.middleware import with_json_headers

# `shared/__init__.py`가 `middleware` 함수를 같은 이름으로 re-export 하므로
# `shared.middleware` 문자열 경로로는 함수가 잡힌다. patch 대상은 모듈 객체로 가져온다.
middleware_module = importlib.import_module("shared.middleware")
discord_utils = importlib.import_module("shared.discord.utils")

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Content-Type": "application/json",
}


@pytest.fixture
def logger():
    return middleware_module.logger


@pytest.fixture
def handler(mocker):
    return mocker.Mock(return_value={"statusCode": 200, "body": "{}"})


@pytest.fixture
def is_guild_admin(mocker):
    return mocker.patch.object(middleware_module, "is_guild_admin", return_value=True)


@pytest.fixture
def verify_token_application(mocker):
    return mocker.patch.object(middleware_module, "verify_token_application")


@pytest.fixture
def get_admin_guilds(mocker):
    """is_guild_admin은 그대로 두고 디스코드 응답만 바꿔서 오류 변환까지 확인한다."""
    return mocker.patch.object(discord_utils, "get_admin_guilds")


def admin_event(**overrides):
    event = {
        "headers": {"Authorization": "Bearer token"},
        "pathParameters": {"guild_id": "123"},
    }
    event.update(overrides)
    return event


class TestWithJsonHeaders:
    def test_none_becomes_headers_only(self):
        assert with_json_headers(None) == {"headers": CORS_HEADERS}

    def test_merges_and_overrides_headers(self):
        res = {"statusCode": 200, "headers": {"X-Custom": "1", "Content-Type": "x"}}

        assert with_json_headers(res) == {
            "statusCode": 200,
            "headers": {"X-Custom": "1", **CORS_HEADERS},
        }

    def test_does_not_mutate_input(self):
        res = {"statusCode": 200}

        with_json_headers(res)

        assert res == {"statusCode": 200}


class TestResponseHandling:
    def test_adds_cors_and_json_headers(self, handler):
        res = middleware()(handler)({}, None)

        assert res == {"statusCode": 200, "body": "{}", "headers": CORS_HEADERS}

    def test_passes_event_and_context_to_handler(self, handler):
        event, context = {"a": 1}, object()
        middleware()(handler)(event, context)

        handler.assert_called_once_with(event, context)

    def test_keeps_existing_headers_but_overrides_content_type(self, handler):
        handler.return_value = {
            "statusCode": 200,
            "headers": {"X-Custom": "1", "Content-Type": "text/plain"},
        }

        res = middleware()(handler)({}, None)

        assert res["headers"] == {"X-Custom": "1", **CORS_HEADERS}

    def test_none_response_has_only_headers(self, handler):
        # 현재 동작: 핸들러가 None을 반환하면 statusCode 없이 headers만 반환된다.
        handler.return_value = None

        assert middleware()(handler)({}, None) == {"headers": CORS_HEADERS}

    def test_logs_event(self, mocker, logger, handler):
        info = mocker.patch.object(logger, "info")

        middleware()(handler)({"path": "/x"}, None)

        info.assert_called_once_with(json.dumps({"path": "/x"}))


class TestExceptionHandling:
    def test_base_exception_becomes_error_response(self, handler):
        handler.side_effect = BadRequestError("잘못됨")

        res = middleware()(handler)({}, None)

        assert res["statusCode"] == 400
        assert json.loads(res["body"]) == {
            "code": "INVALID_REQUEST",
            "message": "잘못됨",
        }
        assert res["headers"] == CORS_HEADERS

    def test_base_exception_is_not_logged_as_error(self, mocker, logger, handler):
        error = mocker.patch.object(logger, "error")
        handler.side_effect = UserNotAdminError()

        middleware()(handler)({}, None)

        error.assert_not_called()

    def test_unexpected_exception_becomes_500(self, mocker, logger, handler):
        error = mocker.patch.object(logger, "error")
        handler.side_effect = ValueError("internal-detail")

        res = middleware()(handler)({}, None)

        assert res["statusCode"] == 500
        assert json.loads(res["body"]) == {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.",
        }
        assert "internal-detail" not in res["body"]
        assert res["headers"] == CORS_HEADERS
        error.assert_called_once()
        logged = json.loads(error.call_args.args[0])
        assert logged["error"] == "internal-detail"
        assert "ValueError" in logged["traceback"]


class TestAdminCheck:
    def wrap(self, handler):
        return middleware(require_guild_admin=True)(handler)

    def test_admin_calls_handler(self, handler, is_guild_admin):
        event = admin_event()

        res = self.wrap(handler)(event, None)

        assert res["statusCode"] == 200
        is_guild_admin.assert_called_once_with("123", "Bearer token")
        handler.assert_called_once_with(event, None)

    def test_lowercase_authorization_header_is_accepted(self, handler, is_guild_admin):
        event = admin_event(headers={"authorization": "Bearer token"})

        res = self.wrap(handler)(event, None)

        assert res["statusCode"] == 200
        is_guild_admin.assert_called_once_with("123", "Bearer token")

    def test_missing_token_is_401(self, handler, is_guild_admin):
        res = self.wrap(handler)(admin_event(headers={}), None)

        assert res["statusCode"] == 401
        assert json.loads(res["body"])["code"] == "UNAUTHORIZED"
        is_guild_admin.assert_not_called()
        handler.assert_not_called()

    @pytest.mark.parametrize("value", ["token", "Bot token"], ids=["no-scheme", "bot"])
    def test_non_bearer_token_is_401(self, handler, is_guild_admin, value):
        res = self.wrap(handler)(admin_event(headers={"Authorization": value}), None)

        assert res["statusCode"] == 401
        is_guild_admin.assert_not_called()
        handler.assert_not_called()

    @pytest.mark.parametrize(
        "event", [{}, {"headers": None}], ids=["no-headers", "null-headers"]
    )
    def test_event_without_headers_is_401(self, handler, is_guild_admin, event):
        res = self.wrap(handler)(event, None)

        assert res["statusCode"] == 401
        is_guild_admin.assert_not_called()

    def test_guild_id_from_body(self, handler, is_guild_admin):
        event = admin_event(pathParameters=None, body=json.dumps({"guild_id": "456"}))

        res = self.wrap(handler)(event, None)

        assert res["statusCode"] == 200
        is_guild_admin.assert_called_once_with("456", "Bearer token")

    def test_path_guild_id_takes_precedence_over_body(self, handler, is_guild_admin):
        event = admin_event(body=json.dumps({"guild_id": "456"}))

        self.wrap(handler)(event, None)

        is_guild_admin.assert_called_once_with("123", "Bearer token")

    @pytest.mark.parametrize(
        "overrides",
        [
            {"pathParameters": None},
            {"pathParameters": {}},
            {"pathParameters": None, "body": "{}"},
            {"pathParameters": None, "body": "null"},
            {"pathParameters": {"guild_id": None}, "body": json.dumps({"x": 1})},
            {"pathParameters": None, "body": None},
            {"pathParameters": None, "body": ""},
            {"pathParameters": None, "body": "not-json"},
            {"pathParameters": None, "body": "[1, 2]"},
            {"pathParameters": None, "body": '"123"'},
        ],
        ids=[
            "no-path-no-body",
            "empty-path",
            "empty-body",
            "null-json-body",
            "no-guild-in-either",
            "body-none",
            "body-empty-string",
            "invalid-json",
            "json-array",
            "json-string",
        ],
    )
    def test_missing_guild_id_is_400(self, handler, is_guild_admin, overrides):
        res = self.wrap(handler)(admin_event(**overrides), None)

        assert res["statusCode"] == 400
        assert json.loads(res["body"])["code"] == "INVALID_REQUEST"
        is_guild_admin.assert_not_called()
        handler.assert_not_called()

    def test_body_is_not_parsed_when_path_has_guild_id(self, handler, is_guild_admin):
        res = self.wrap(handler)(admin_event(body="not-json"), None)

        assert res["statusCode"] == 200
        is_guild_admin.assert_called_once_with("123", "Bearer token")

    def test_rate_limited_is_429_with_retry_after(self, handler, get_admin_guilds):
        get_admin_guilds.return_value = AdminGuildsResult(
            None, 429, "RateLimited: {}", 2.5
        )

        res = self.wrap(handler)(admin_event(), None)

        assert res["statusCode"] == 429
        assert json.loads(res["body"]) == {
            "code": "RATE_LIMITED",
            "message": "디스코드에 요청이 몰려 일시적으로 제한되었습니다. 약 3초 뒤 다시 시도해 주세요.",
            "retry_after": 2.5,
        }
        assert res["headers"] == CORS_HEADERS
        handler.assert_not_called()

    def test_rate_limited_without_retry_after_defaults_to_zero(
        self, handler, get_admin_guilds
    ):
        get_admin_guilds.return_value = AdminGuildsResult(None, 429, "RateLimited: {}")

        res = self.wrap(handler)(admin_event(), None)

        assert json.loads(res["body"])["retry_after"] == 0

    def test_not_admin_is_403(self, handler, is_guild_admin):
        is_guild_admin.return_value = False

        res = self.wrap(handler)(admin_event(), None)

        assert res["statusCode"] == 403
        assert json.loads(res["body"])["code"] == "USER_NOT_ADMIN"
        handler.assert_not_called()

    @pytest.mark.parametrize("status_code", [401, 403])
    def test_expired_discord_login_is_401(self, handler, get_admin_guilds, status_code):
        get_admin_guilds.return_value = AdminGuildsResult(None, status_code, "error")

        res = self.wrap(handler)(admin_event(), None)

        assert res["statusCode"] == 401
        assert json.loads(res["body"]) == {
            "code": "UNAUTHORIZED",
            "message": "디스코드 로그인이 만료되었습니다. 다시 로그인해 주세요.",
        }
        handler.assert_not_called()

    @pytest.mark.parametrize(
        "status_code",
        [-1, -2, -3, 404, 500, 503],
        ids=["timeout", "connection-error", "unknown-error", "404", "500", "503"],
    )
    def test_discord_failure_is_502(self, handler, get_admin_guilds, status_code):
        get_admin_guilds.return_value = AdminGuildsResult(None, status_code, "error")

        res = self.wrap(handler)(admin_event(), None)

        assert res["statusCode"] == 502
        assert json.loads(res["body"])["code"] == "DISCORD_API_ERROR"
        assert res["headers"] == CORS_HEADERS
        handler.assert_not_called()

    def test_skips_is_admin_when_not_required(self, handler, is_guild_admin):
        res = middleware()(handler)({}, None)

        assert res["statusCode"] == 200
        is_guild_admin.assert_not_called()

    def test_skips_token_app_check_by_default(
        self, handler, is_guild_admin, verify_token_application
    ):
        self.wrap(handler)(admin_event(), None)

        verify_token_application.assert_not_called()


class TestTokenAppCheck:
    def wrap(self, handler):
        return middleware(require_guild_admin=True, verify_token_app=True)(handler)

    def test_own_app_token_calls_handler(
        self, handler, is_guild_admin, verify_token_application
    ):
        res = self.wrap(handler)(admin_event(), None)

        assert res["statusCode"] == 200
        verify_token_application.assert_called_once_with("Bearer token")
        is_guild_admin.assert_called_once_with("123", "Bearer token")

    def test_other_app_token_is_401(
        self, handler, is_guild_admin, verify_token_application
    ):
        verify_token_application.side_effect = UnauthorizedError()

        res = self.wrap(handler)(admin_event(), None)

        assert res["statusCode"] == 401
        assert json.loads(res["body"])["code"] == "UNAUTHORIZED"
        assert res["headers"] == CORS_HEADERS
        is_guild_admin.assert_not_called()
        handler.assert_not_called()

    def test_missing_guild_id_is_400_before_token_app_check(
        self, handler, verify_token_application
    ):
        res = self.wrap(handler)(admin_event(pathParameters=None), None)

        assert res["statusCode"] == 400
        verify_token_application.assert_not_called()

    def test_requires_guild_admin_check(self):
        with pytest.raises(ValueError):
            middleware(verify_token_app=True)


class TestRedaction:
    def logged(self, mocker, logger, handler, event, **options):
        info = mocker.patch.object(logger, "info")
        middleware(**options)(handler)(event, None)
        return json.loads(info.call_args_list[0].args[0])

    def test_login_token_is_not_logged(self, mocker, logger, handler):
        event = {
            "headers": {"authorization": "Bearer secret", "Accept": "*/*"},
            "multiValueHeaders": {"Authorization": ["Bearer secret"]},
            "body": "{}",
        }

        logged = self.logged(mocker, logger, handler, event)

        assert logged["headers"] == {"authorization": "[REDACTED]", "Accept": "*/*"}
        assert logged["multiValueHeaders"] == {"Authorization": "[REDACTED]"}
        assert logged["body"] == "{}"
        # 핸들러에는 원래 값이 전달되어야 한다.
        assert handler.call_args.args[0]["headers"]["authorization"] == "Bearer secret"

    def test_body_is_hidden_when_disabled(self, mocker, logger, handler):
        logged = self.logged(mocker, logger, handler, {"body": "x"}, log_body=False)

        assert logged["body"] == "[REDACTED]"
