import importlib
import json

import pytest
import requests
import responses
from responses import matchers
from shared.discord.utils import (
    DISCORD_API_BASE_URL,
    DISCORD_API_TIMEOUT_SEC,
    DISCORD_MESSAGE_TIMEOUT_SEC,
    DISCORD_OAUTH2_ME_URL,
    DISCORD_TOKEN,
    DISCORD_USER_GUILDS_URL,
    AdminGuildsResult,
    admin_guilds_error,
    crosspost_message,
    delete_message,
    ensure_channel_id,
    get_admin_guilds,
    get_channel,
    is_guild_admin,
    is_snowflake,
    send_message,
    verify_token_application,
)
from shared.exceptions import (
    BadRequestError,
    BaseException,
    DiscordApiUnavailableError,
    RateLimitError,
    UnauthorizedError,
)

discord_utils = importlib.import_module("shared.discord.utils")

TOKEN = "Bearer user-token"
# v10은 permissions를 10진수 문자열로 준다.
ADMIN = str(0x8)
MANAGE_GUILD = str(0x20)


@pytest.fixture
def sleep(mocker):
    return mocker.patch.object(discord_utils.time, "sleep")


@pytest.fixture
def log_error(mocker):
    return mocker.patch.object(discord_utils.logger, "error")


def guild(guild_id="123", permissions=ADMIN, **extra):
    return {
        "id": guild_id,
        "name": f"guild-{guild_id}",
        "permissions": permissions,
        **extra,
    }


def add_guilds(rsps, guilds, status=200):
    rsps.add(responses.GET, DISCORD_USER_GUILDS_URL, json=guilds, status=status)


def add_rate_limited(rsps, retry_after=0.5):
    rsps.add(
        responses.GET,
        DISCORD_USER_GUILDS_URL,
        json={"message": "You are being rate limited.", "retry_after": retry_after},
        status=429,
    )


def logged(log_mock):
    return json.loads(log_mock.call_args.args[0])


class TestGetAdminGuilds:
    @pytest.mark.parametrize(
        "permissions",
        [ADMIN, str(0x8 | 0x20), str(0xFFFFFFFF), "2251799813685247"],
        ids=["admin", "admin-with-others", "all-32bit", "all-64bit"],
    )
    def test_keeps_admin_guilds(self, mock_requests, permissions):
        admin = guild(permissions=permissions)
        add_guilds(mock_requests, [admin])

        assert get_admin_guilds(TOKEN) == AdminGuildsResult([admin], 200, "")

    @pytest.mark.parametrize(
        "permissions",
        ["0", MANAGE_GUILD, "2251799813685239"],
        ids=["none", "manage-guild-only", "64bit-without-admin"],
    )
    def test_drops_non_admin_guilds(self, mock_requests, permissions):
        add_guilds(mock_requests, [guild(permissions=permissions)])

        assert get_admin_guilds(TOKEN) == AdminGuildsResult([], 200, "")

    def test_filters_mixed_guilds_in_order(self, mock_requests):
        guilds = [
            guild("1", ADMIN),
            guild("2", MANAGE_GUILD),
            guild("3", str(0x8 | 0x20)),
        ]
        add_guilds(mock_requests, guilds)

        result = get_admin_guilds(TOKEN)

        assert [g["id"] for g in result.guilds] == ["1", "3"]

    def test_empty_guild_list(self, mock_requests):
        add_guilds(mock_requests, [])

        assert get_admin_guilds(TOKEN) == AdminGuildsResult([], 200, "")

    def test_sends_token_with_timeout_and_no_params(self, mocker, mock_requests):
        add_guilds(mock_requests, [])
        spy = mocker.spy(discord_utils.session, "get")

        get_admin_guilds(TOKEN)

        assert mock_requests.calls[0].request.headers["Authorization"] == TOKEN
        assert mock_requests.calls[0].request.url == DISCORD_USER_GUILDS_URL
        assert spy.call_args.kwargs["timeout"] == DISCORD_API_TIMEOUT_SEC

    def test_with_counts(self, mock_requests):
        admin = guild(approximate_member_count=10, approximate_presence_count=3)
        mock_requests.add(
            responses.GET,
            DISCORD_USER_GUILDS_URL,
            json=[admin],
            match=[matchers.query_param_matcher({"with_counts": "true"})],
        )

        assert get_admin_guilds(TOKEN, with_counts=True).guilds == [admin]


class TestRateLimit:
    def test_retries_after_rate_limit(self, mock_requests, sleep):
        add_rate_limited(mock_requests, retry_after=0.5)
        add_guilds(mock_requests, [guild()])

        assert get_admin_guilds(TOKEN).guilds == [guild()]
        sleep.assert_called_once_with(0.6)
        assert len(mock_requests.calls) == 2

    def test_gives_up_after_retries(self, mocker, mock_requests, sleep):
        log_warning = mocker.patch.object(discord_utils.logger, "warning")
        for _ in range(3):
            add_rate_limited(mock_requests, retry_after=0.5)

        result = get_admin_guilds(TOKEN, retry=3)

        assert result.guilds is None
        assert (result.status_code, result.retry_after) == (429, 0.5)
        assert sleep.call_count == 2
        assert len(mock_requests.calls) == 3
        assert logged(log_warning)["type"] == "DISCORD_GET_ADMIN_GUILDS_RATE_LIMITED"

    def test_long_retry_after_returns_immediately(self, mock_requests, sleep):
        add_rate_limited(mock_requests, retry_after=30)

        result = get_admin_guilds(TOKEN)

        assert (result.status_code, result.retry_after) == (429, 30)
        sleep.assert_not_called()
        assert len(mock_requests.calls) == 1

    def test_missing_retry_after_retries_immediately(self, mock_requests, sleep):
        mock_requests.add(
            responses.GET, DISCORD_USER_GUILDS_URL, json={"message": "x"}, status=429
        )
        add_guilds(mock_requests, [])

        get_admin_guilds(TOKEN)

        sleep.assert_called_once_with(0.1)

    def test_non_json_rate_limit_body_is_zero(self, mock_requests, sleep):
        mock_requests.add(
            responses.GET, DISCORD_USER_GUILDS_URL, body="rate limited", status=429
        )

        result = get_admin_guilds(TOKEN, retry=1)

        assert (result.status_code, result.retry_after) == (429, 0)
        sleep.assert_not_called()

    @pytest.mark.parametrize("retry", [0, -1])
    def test_retry_below_one_still_requests_once(self, mock_requests, retry):
        add_guilds(mock_requests, [guild()])

        assert get_admin_guilds(TOKEN, retry=retry).status_code == 200
        assert len(mock_requests.calls) == 1


class TestHttpError:
    @pytest.mark.parametrize("status", [401, 403, 500, 502])
    def test_non_200_returns_status(self, mock_requests, sleep, log_error, status):
        mock_requests.add(
            responses.GET, DISCORD_USER_GUILDS_URL, json={"message": "x"}, status=status
        )

        result = get_admin_guilds(TOKEN)

        assert result == AdminGuildsResult(
            None, status, f'HTTPError: {status} - {{"message": "x"}}'
        )
        assert len(mock_requests.calls) == 1
        sleep.assert_not_called()
        assert logged(log_error) == {
            "type": "DISCORD_GET_ADMIN_GUILDS_HTTP_ERROR",
            "status_code": status,
            "text": '{"message": "x"}',
        }

    def test_token_is_not_logged(self, mock_requests, log_error):
        mock_requests.add(responses.GET, DISCORD_USER_GUILDS_URL, status=401)

        get_admin_guilds(TOKEN)

        assert "user-token" not in log_error.call_args.args[0]


class TestRequestException:
    @pytest.mark.parametrize(
        ("error", "status_code", "prefix", "log_type"),
        [
            (requests.exceptions.ReadTimeout("read"), -1, "TimeoutError", "TIMEOUT"),
            (requests.exceptions.ConnectTimeout("conn"), -1, "TimeoutError", "TIMEOUT"),
            (
                requests.exceptions.ConnectionError("refused"),
                -2,
                "ConnectionError",
                "CONNECTION_ERROR",
            ),
            (RuntimeError("boom"), -3, "UnknownError", "UNKNOWN_ERROR"),
        ],
        ids=["read-timeout", "connect-timeout", "connection-error", "unknown"],
    )
    def test_returns_negative_code(
        self, mock_requests, log_error, error, status_code, prefix, log_type
    ):
        mock_requests.add(responses.GET, DISCORD_USER_GUILDS_URL, body=error)

        result = get_admin_guilds(TOKEN)

        assert result.guilds is None
        assert result.status_code == status_code
        assert result.error_message.startswith(f"{prefix}: ")
        assert len(mock_requests.calls) == 1
        assert logged(log_error)["type"] == f"DISCORD_GET_ADMIN_GUILDS_{log_type}"


class TestInvalidResponse:
    @pytest.mark.parametrize(
        "body",
        [
            "not-json",
            json.dumps({"message": "not a list"}),
            json.dumps([{"id": "123"}]),
            json.dumps([{"permissions": "8"}]),
            json.dumps([{"id": "123", "permissions": "abc"}]),
            json.dumps([{"id": "123", "permissions": None}]),
            json.dumps(["123"]),
        ],
        ids=[
            "not-json",
            "object",
            "missing-permissions",
            "missing-id",
            "non-numeric-permissions",
            "null-permissions",
            "list-of-strings",
        ],
    )
    def test_returns_minus_three(self, mock_requests, log_error, body):
        mock_requests.add(responses.GET, DISCORD_USER_GUILDS_URL, body=body, status=200)

        result = get_admin_guilds(TOKEN)

        assert result.guilds is None
        assert result.status_code == -3
        assert result.error_message.startswith("InvalidResponse: ")
        assert logged(log_error)["type"] == "DISCORD_GET_ADMIN_GUILDS_INVALID_RESPONSE"


class TestAdminGuildsError:
    def test_rate_limited(self):
        error = admin_guilds_error(AdminGuildsResult(None, 429, "", 2.5))

        assert isinstance(error, RateLimitError)
        assert error.retry_after == 2.5

    @pytest.mark.parametrize("status_code", [401, 403])
    def test_auth_failure_asks_to_log_in_again(self, status_code):
        error = admin_guilds_error(AdminGuildsResult(None, status_code, ""))

        assert isinstance(error, UnauthorizedError)
        assert (
            error.message == "디스코드 로그인이 만료되었습니다. 다시 로그인해 주세요."
        )

    @pytest.mark.parametrize("status_code", [-1, -2, -3, 404, 500, 503])
    def test_other_failure_is_discord_unavailable(self, status_code):
        error = admin_guilds_error(AdminGuildsResult(None, status_code, ""))

        assert isinstance(error, DiscordApiUnavailableError)


class TestIsGuildAdmin:
    @pytest.fixture
    def get_admin_guilds_mock(self, mocker):
        return mocker.patch.object(discord_utils, "get_admin_guilds")

    def test_admin_when_guild_is_in_admin_guilds(self, get_admin_guilds_mock):
        get_admin_guilds_mock.return_value = AdminGuildsResult(
            [guild("1"), guild("123")], 200
        )

        assert is_guild_admin("123", TOKEN) is True
        get_admin_guilds_mock.assert_called_once_with(TOKEN, retry=3)

    @pytest.mark.parametrize(
        "guilds", [[], [guild("999")]], ids=["no-admin-guilds", "other-guild"]
    )
    def test_not_admin_when_guild_is_missing(self, get_admin_guilds_mock, guilds):
        get_admin_guilds_mock.return_value = AdminGuildsResult(guilds, 200)

        assert is_guild_admin("123", TOKEN) is False

    def test_passes_retry(self, get_admin_guilds_mock):
        get_admin_guilds_mock.return_value = AdminGuildsResult([], 200)

        is_guild_admin("123", TOKEN, retry=1)

        get_admin_guilds_mock.assert_called_once_with(TOKEN, retry=1)

    @pytest.mark.parametrize(
        ("failure", "error_type"),
        [
            (AdminGuildsResult(None, 429, "RateLimited: {}", 2.5), RateLimitError),
            (
                AdminGuildsResult(None, -1, "TimeoutError: x"),
                DiscordApiUnavailableError,
            ),
            (AdminGuildsResult(None, 401, "HTTPError: 401 - x"), UnauthorizedError),
        ],
        ids=["rate-limited", "timeout", "unauthorized"],
    )
    def test_failure_raises(self, get_admin_guilds_mock, failure, error_type):
        get_admin_guilds_mock.return_value = failure

        with pytest.raises(error_type):
            is_guild_admin("123", TOKEN)

    def test_end_to_end_with_http(self, mock_requests):
        add_guilds(mock_requests, [guild("123", ADMIN), guild("456", MANAGE_GUILD)])

        assert is_guild_admin("123", TOKEN) is True

    def test_end_to_end_non_admin_with_http(self, mock_requests):
        add_guilds(mock_requests, [guild("123", ADMIN), guild("456", MANAGE_GUILD)])

        assert is_guild_admin("456", TOKEN) is False


CHANNEL_ID = "100000000000000100"
MESSAGES_URL = f"{DISCORD_API_BASE_URL}/channels/{CHANNEL_ID}/messages"


class TestSendMessage:
    def test_sends_json_with_bot_token(self, mock_requests):
        mock_requests.add(responses.POST, MESSAGES_URL, json={"id": "1"})
        data = {"content": "방송 시작", "embeds": []}

        res = send_message(CHANNEL_ID, data)

        assert res.status_code == 200
        request = mock_requests.calls[0].request
        assert request.url == MESSAGES_URL
        assert request.headers["Authorization"] == f"Bot {DISCORD_TOKEN}"
        assert request.headers["Content-Type"] == "application/json"
        assert json.loads(request.body) == data

    def test_custom_token(self, mock_requests):
        mock_requests.add(responses.POST, MESSAGES_URL, json={"id": "1"})

        send_message(CHANNEL_ID, {"content": "x"}, token="admin-token")

        assert mock_requests.calls[0].request.headers["Authorization"] == (
            "Bot admin-token"
        )

    def test_files_are_sent_as_multipart_with_payload_json(self, mock_requests):
        mock_requests.add(responses.POST, MESSAGES_URL, json={"id": "1"})
        data = {"embeds": [{"title": "리포트"}]}

        send_message(
            CHANNEL_ID,
            data,
            files={"file": ("report.json", b'{"a": 1}', "application/json")},
        )

        request = mock_requests.calls[0].request
        assert request.headers["Content-Type"].startswith("multipart/form-data")
        body = request.body.decode()
        assert 'name="payload_json"' in body
        assert json.dumps(data) in body
        assert 'name="file"; filename="report.json"' in body

    def test_files_without_data_omit_payload_json(self, mock_requests):
        mock_requests.add(responses.POST, MESSAGES_URL, json={"id": "1"})

        send_message(CHANNEL_ID, {}, files={"file": ("a.txt", b"a", "text/plain")})

        assert 'name="payload_json"' not in mock_requests.calls[0].request.body.decode()

    @pytest.mark.parametrize("status", [403, 404, 500])
    def test_returns_error_response_as_is(self, mock_requests, status):
        mock_requests.add(
            responses.POST, MESSAGES_URL, json={"message": "x"}, status=status
        )

        assert send_message(CHANNEL_ID, {"content": "x"}).status_code == status

    @pytest.mark.parametrize("with_files", [False, True], ids=["json", "files"])
    def test_uses_timeout(self, mocker, mock_requests, with_files):
        mock_requests.add(responses.POST, MESSAGES_URL, json={"id": "1"})
        spy = mocker.spy(discord_utils.session, "post")
        files = {"file": ("a.txt", b"a", "text/plain")} if with_files else None

        send_message(CHANNEL_ID, {"content": "x"}, files=files)

        assert spy.call_args.kwargs["timeout"] == DISCORD_MESSAGE_TIMEOUT_SEC

    @pytest.mark.parametrize(
        "error",
        [
            requests.exceptions.ReadTimeout("read timed out"),
            requests.exceptions.ConnectTimeout("connect timed out"),
            requests.exceptions.ConnectionError("connection refused"),
        ],
        ids=["read-timeout", "connect-timeout", "connection-error"],
    )
    @pytest.mark.parametrize("with_files", [False, True], ids=["json", "files"])
    def test_network_error_returns_599(
        self, mock_requests, log_error, error, with_files
    ):
        mock_requests.add(responses.POST, MESSAGES_URL, body=error)
        files = {"file": ("a.txt", b"a", "text/plain")} if with_files else None

        res = send_message(CHANNEL_ID, {"content": "x"}, files=files)

        assert isinstance(res, requests.Response)
        assert res.status_code == 599
        assert res.text == str(error)
        assert json.loads(log_error.call_args.args[0]) == {
            "type": "DISCORD_SEND_MESSAGE_REQUEST_ERROR",
            "channel_id": CHANNEL_ID,
            "error": str(error),
        }

    def test_token_is_not_logged_on_network_error(self, mock_requests, log_error):
        mock_requests.add(
            responses.POST,
            MESSAGES_URL,
            body=requests.exceptions.ConnectionError("refused"),
        )

        send_message(CHANNEL_ID, {"content": "x"}, token="secret-bot-token")

        assert "secret-bot-token" not in log_error.call_args.args[0]


class TestIsSnowflake:
    @pytest.mark.parametrize("value", ["41771983423143937", "18446744073709551615"])
    def test_accepts_snowflake(self, value):
        assert is_snowflake(value)

    @pytest.mark.parametrize(
        "value",
        [
            "../guilds/999/members/555",
            "../webhooks/7/token?",
            "123",
            100000000000000010,
            "",
            "1" * 21,
            "１２３４５６７８９０１２３４５６７８",
            None,
        ],
    )
    def test_rejects_other_values(self, value):
        assert not is_snowflake(value)

    def test_ensure_channel_id_raises_400(self):
        with pytest.raises(BadRequestError) as exc_info:
            ensure_channel_id("../guilds/1")

        assert exc_info.value.status_code == 400
        assert exc_info.value.code == "INVALID_CHANNEL_ID"


class TestGetChannel:
    URL = f"{DISCORD_API_BASE_URL}/channels/{CHANNEL_ID}"

    def test_returns_channel(self, mock_requests):
        channel = {"id": CHANNEL_ID, "guild_id": "1", "type": 0}
        mock_requests.add(responses.GET, self.URL, json=channel)

        assert get_channel(CHANNEL_ID) == channel
        assert mock_requests.calls[0].request.headers["Authorization"] == (
            f"Bot {DISCORD_TOKEN}"
        )

    @pytest.mark.parametrize("status", [403, 404, 500])
    def test_non_200_returns_none(self, mock_requests, status):
        mock_requests.add(responses.GET, self.URL, json={"message": "x"}, status=status)

        assert get_channel(CHANNEL_ID) is None

    @pytest.mark.parametrize(
        "channel_id",
        [
            "../guilds/999/members/555",
            "../webhooks/7/token?",
            "123",
            100000000000000010,
        ],
        ids=["path-traversal", "webhook-path", "too-short", "not-string"],
    )
    def test_malformed_id_returns_none_without_request(self, mock_requests, channel_id):
        assert get_channel(channel_id) is None
        assert len(mock_requests.calls) == 0

    def test_non_object_response_returns_none(self, mock_requests):
        mock_requests.add(responses.GET, self.URL, json=[{"user": {}}])

        assert get_channel(CHANNEL_ID) is None

    def test_uses_timeout(self, mocker, mock_requests):
        mock_requests.add(responses.GET, self.URL, json={"id": CHANNEL_ID})
        spy = mocker.spy(discord_utils.session, "get")

        get_channel(CHANNEL_ID)

        assert spy.call_args.kwargs["timeout"] == DISCORD_API_TIMEOUT_SEC

    @pytest.mark.parametrize(
        "error",
        [
            requests.exceptions.ReadTimeout("read timed out"),
            requests.exceptions.ConnectionError("connection refused"),
        ],
        ids=["timeout", "connection-error"],
    )
    def test_network_error_raises_502(self, mock_requests, log_error, error):
        mock_requests.add(responses.GET, self.URL, body=error)

        with pytest.raises(DiscordApiUnavailableError) as exc_info:
            get_channel(CHANNEL_ID)

        assert exc_info.value.status_code == 502
        assert (
            json.loads(log_error.call_args.args[0])["type"]
            == "DISCORD_GET_CHANNEL_REQUEST_ERROR"
        )


class TestDeleteMessage:
    URL = f"{MESSAGES_URL}/200"

    def test_deletes_message(self, mock_requests):
        mock_requests.add(responses.DELETE, self.URL, status=204)

        delete_message(CHANNEL_ID, "200")

        assert mock_requests.calls[0].request.headers["Authorization"] == (
            f"Bot {DISCORD_TOKEN}"
        )

    @pytest.mark.parametrize("status", [200, 403, 404])
    def test_non_204_raises(self, mock_requests, status):
        mock_requests.add(
            responses.DELETE, self.URL, body="Unknown Message", status=status
        )

        with pytest.raises(Exception, match=f"Failed to delete message: {status}"):
            delete_message(CHANNEL_ID, "200")

    def test_uses_timeout(self, mocker, mock_requests):
        mock_requests.add(responses.DELETE, self.URL, status=204)
        spy = mocker.spy(discord_utils.session, "delete")

        delete_message(CHANNEL_ID, "200")

        assert spy.call_args.kwargs["timeout"] == DISCORD_API_TIMEOUT_SEC

    def test_network_error_raises(self, mock_requests):
        mock_requests.add(
            responses.DELETE,
            self.URL,
            body=requests.exceptions.ConnectionError("refused"),
        )

        with pytest.raises(Exception, match="Failed to delete message: refused"):
            delete_message(CHANNEL_ID, "200")


class TestSession:
    def test_does_not_keep_response_cookies(self, mock_requests):
        mock_requests.add(
            responses.POST,
            MESSAGES_URL,
            json={"id": "1"},
            headers={"Set-Cookie": "__cf_bm=x; Domain=discord.com; Path=/"},
        )

        send_message(CHANNEL_ID, {"content": "x"})

        assert len(discord_utils.session.cookies) == 0


class TestCrosspostMessage:
    URL = f"{MESSAGES_URL}/200/crosspost"

    def test_crossposts_with_bot_token(self, mocker, mock_requests):
        mock_requests.add(responses.POST, self.URL, json={"id": "200"})
        spy = mocker.spy(discord_utils.session, "post")

        res = crosspost_message(CHANNEL_ID, "200")

        assert res.status_code == 200
        assert mock_requests.calls[0].request.headers["Authorization"] == (
            f"Bot {DISCORD_TOKEN}"
        )
        assert spy.call_args.kwargs["timeout"] == DISCORD_API_TIMEOUT_SEC

    @pytest.mark.parametrize("status", [400, 403, 429])
    def test_http_error_is_returned_as_is(self, mock_requests, status):
        mock_requests.add(responses.POST, self.URL, status=status)

        assert crosspost_message(CHANNEL_ID, "200").status_code == status

    def test_network_error_returns_599(self, mock_requests):
        mock_requests.add(
            responses.POST,
            self.URL,
            body=requests.exceptions.ConnectionError("refused"),
        )

        res = crosspost_message(CHANNEL_ID, "200")

        assert res.status_code == 599
        assert res.text == "refused"


class TestVerifyTokenApplication:
    def add_me(self, rsps, status=200, **kwargs):
        rsps.add(responses.GET, DISCORD_OAUTH2_ME_URL, status=status, **kwargs)

    def test_own_app_token_passes(self, mocker, mock_requests):
        self.add_me(
            mock_requests, json={"application": {"id": "test-discord-client-id"}}
        )
        spy = mocker.spy(discord_utils.session, "get")

        verify_token_application(TOKEN)

        assert mock_requests.calls[0].request.headers["Authorization"] == TOKEN
        assert spy.call_args.kwargs["timeout"] == DISCORD_API_TIMEOUT_SEC

    @pytest.mark.parametrize(
        "body",
        [{"application": {"id": "other-app"}}, {"application": {}}, {}, []],
        ids=["other-app", "no-id", "no-application", "not-object"],
    )
    def test_other_app_token_is_unauthorized(self, mock_requests, body):
        self.add_me(mock_requests, json=body)

        with pytest.raises(UnauthorizedError) as exc:
            verify_token_application(TOKEN)

        assert exc.value.message == UnauthorizedError().message

    def test_unset_client_id_rejects_every_token(self, monkeypatch, mock_requests):
        monkeypatch.setattr(discord_utils, "DISCORD_CLIENT_ID", None)
        self.add_me(mock_requests, json={})

        with pytest.raises(UnauthorizedError):
            verify_token_application(TOKEN)

    @pytest.mark.parametrize("status", [401, 403])
    def test_expired_token_is_unauthorized(self, mock_requests, status):
        self.add_me(mock_requests, status=status, json={"message": "401: Unauthorized"})

        with pytest.raises(UnauthorizedError) as exc:
            verify_token_application(TOKEN)

        assert exc.value.message == (
            "디스코드 로그인이 만료되었습니다. 다시 로그인해 주세요."
        )

    def test_rate_limited(self, mock_requests):
        self.add_me(mock_requests, status=429, json={"retry_after": 1.5})

        with pytest.raises(RateLimitError) as exc:
            verify_token_application(TOKEN)

        assert exc.value.retry_after == 1.5

    def test_rate_limited_without_retry_after(self, mock_requests):
        self.add_me(mock_requests, status=429, body="not-json")

        with pytest.raises(RateLimitError) as exc:
            verify_token_application(TOKEN)

        assert exc.value.retry_after == 0

    def test_server_error_is_unavailable(self, mock_requests, log_error):
        self.add_me(mock_requests, status=500, body="oops")

        with pytest.raises(DiscordApiUnavailableError):
            verify_token_application(TOKEN)

        assert logged(log_error)["type"] == "DISCORD_OAUTH2_ME_HTTP_ERROR"

    def test_network_error_is_unavailable(self, mock_requests, log_error):
        self.add_me(mock_requests, body=requests.ConnectionError("refused"))

        with pytest.raises(DiscordApiUnavailableError):
            verify_token_application(TOKEN)

        assert logged(log_error)["type"] == "DISCORD_OAUTH2_ME_REQUEST_ERROR"


class TestLookups:
    CASES = (
        ("get_current_user", "Bearer t", "/users/@me", "Bearer t"),
        ("get_bot_guild", "1", "/guilds/1", "Bot test-discord-token"),
        ("get_user", "1", "/users/1", "Bot test-discord-token"),
    )

    @pytest.mark.parametrize(("name", "arg", "path", "auth"), CASES)
    def test_returns_json(self, mock_requests, name, arg, path, auth):
        mock_requests.get(f"{DISCORD_API_BASE_URL}{path}", json={"id": "1"})

        assert getattr(discord_utils, name)(arg) == {"id": "1"}
        assert mock_requests.calls[0].request.headers["Authorization"] == auth

    @pytest.mark.parametrize(
        ("name", "arg", "path", "status", "code"),
        [
            ("get_current_user", "Bearer t", "/users/@me", 401, 401),
            ("get_current_user", "Bearer t", "/users/@me", 500, 502),
            ("get_bot_guild", "1", "/guilds/1", 404, 404),
            ("get_bot_guild", "1", "/guilds/1", 500, 502),
            ("get_user", "1", "/users/1", 500, 502),
            ("get_user", "1", "/users/1", 429, 429),
        ],
    )
    def test_errors(self, mock_requests, name, arg, path, status, code):
        mock_requests.get(f"{DISCORD_API_BASE_URL}{path}", status=status, json={})

        with pytest.raises(BaseException) as error:
            getattr(discord_utils, name)(arg)
        assert error.value.status_code == code

    def test_missing_user_is_none(self, mock_requests):
        mock_requests.get(f"{DISCORD_API_BASE_URL}/users/1", status=404)

        assert discord_utils.get_user("1") is None
