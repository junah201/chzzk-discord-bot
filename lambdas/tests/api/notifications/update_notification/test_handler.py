import importlib
import json
from datetime import UTC, datetime

import pytest
from botocore.exceptions import ClientError
from shared import notification_dispatcher
from shared.exceptions import BadRequestError

update_notification = importlib.import_module("api.notifications.update_notification")

pytestmark = pytest.mark.usefixtures("as_admin")

GUILD_ID = "1"
CHANNEL_ID = "100000000000000010"
CHZZK_ID = "abc"
WEBHOOK_URL = "https://discord.com/api/webhooks/1/token"


@pytest.fixture(autouse=True)
def ddb(mocker, dynamodb_table):
    mocker.patch.object(update_notification, "dynamodb", dynamodb_table.client)
    mocker.patch.object(notification_dispatcher, "table", dynamodb_table.table)
    return dynamodb_table


@pytest.fixture(autouse=True)
def verify_webhook(mocker):
    return mocker.patch.object(update_notification, "verify_webhook_guild")


def call(**body):
    payload = {"chzzk_id": CHZZK_ID, "guild_id": GUILD_ID, "channel_id": CHANNEL_ID}
    payload.update(body)
    event = {
        "headers": {"Authorization": "Bearer user-token"},
        "body": json.dumps({k: v for k, v in payload.items() if v is not None}),
    }
    res = update_notification.handler(event, None)
    return res, json.loads(res["body"]) if "body" in res else None


def put_guild(table, current_count=1, max_limit=5):
    table.put_item(
        Item={
            "PK": f"GUILD#{GUILD_ID}",
            "SK": f"GUILD#{GUILD_ID}",
            "type": "GUILD",
            "guild_id": GUILD_ID,
            "current_count": current_count,
            "max_limit": max_limit,
        }
    )


def put_subscription(table):
    table.put_item(
        Item={
            "PK": f"GUILD#{GUILD_ID}",
            "SK": "SUB#CURRENT",
            "type": "SUBSCRIPTION",
            "guild_id": GUILD_ID,
            "status": "ACTIVE",
            "expires_at": "2099-01-01T00:00:00+00:00",
        }
    )


def put_noti(table, guild_id=GUILD_ID, **attrs):
    table.put_item(
        Item={
            "PK": f"CHZZK#{CHZZK_ID}",
            "SK": f"NOTI#{CHANNEL_ID}",
            "type": "NOTI",
            "guild_id": guild_id,
            "channel_id": CHANNEL_ID,
            "custom_message": "예전 메시지",
            "disable_embed": False,
            "disable_button": False,
            "disable_notification": False,
            **attrs,
        }
    )


def get_noti(table):
    return table.get_item(Key={"PK": f"CHZZK#{CHZZK_ID}", "SK": f"NOTI#{CHANNEL_ID}"})[
        "Item"
    ]


@pytest.fixture
def setup(ddb):
    put_guild(ddb.table)
    put_noti(ddb.table)
    return ddb


class TestSuccess:
    def test_updates_options(self, setup):
        res, body = call(
            custom_message="새 메시지",
            disable_embed=True,
            disable_button=True,
            disable_notification=True,
        )

        assert res["statusCode"] == 204
        assert body is None
        noti = get_noti(setup.table)
        assert noti["custom_message"] == "새 메시지"
        assert (
            noti["disable_embed"],
            noti["disable_button"],
            noti["disable_notification"],
        ) == (True, True, True)
        assert noti["is_subscription_active"] is False

    @pytest.mark.parametrize(
        "flag",
        ["disable_embed", "disable_button", "disable_tag", "disable_notification"],
    )
    def test_each_flag_is_saved_to_its_own_attribute(self, setup, flag):
        call(**{flag: True})

        noti = get_noti(setup.table)
        flags = (
            "disable_embed",
            "disable_button",
            "disable_tag",
            "disable_notification",
        )
        assert {f: noti[f] for f in flags} == {f: f == flag for f in flags}

    def test_missing_options_reset_to_defaults(self, setup):
        put_noti(setup.table, disable_embed=True, custom_message="예전 메시지")

        call()

        noti = get_noti(setup.table)
        assert noti["custom_message"] == ""
        assert noti["disable_embed"] is False

    def test_keeps_other_attributes(self, setup):
        put_noti(setup.table, chzzk_name="스트리머", noti_fail_count=2)

        call(custom_message="x")

        noti = get_noti(setup.table)
        assert (noti["chzzk_name"], noti["noti_fail_count"]) == ("스트리머", 2)

    def test_backfills_chzzk_id_on_legacy_notification(self, setup):
        assert "chzzk_id" not in get_noti(setup.table)

        call()

        assert get_noti(setup.table)["chzzk_id"] == CHZZK_ID

    def test_subscriber_options_are_saved(self, setup, verify_webhook):
        put_subscription(setup.table)

        res, _ = call(webhook_url=f" {WEBHOOK_URL} ", embed_color=" #FF0000 ")

        assert res["statusCode"] == 204
        verify_webhook.assert_called_once_with(WEBHOOK_URL, GUILD_ID)
        noti = get_noti(setup.table)
        assert noti["webhook_url"] == WEBHOOK_URL
        assert noti["embed_color"] == "#FF0000"
        assert noti["is_subscription_active"] is True

    def test_empty_embed_color_clears_saved_color(self, setup):
        put_noti(setup.table, embed_color="#FF0000")

        res, _ = call(embed_color="")

        assert res["statusCode"] == 204
        assert get_noti(setup.table)["embed_color"] == ""

    def test_omitted_embed_color_is_kept(self, setup):
        put_noti(setup.table, embed_color="#FF0000")

        call()

        assert get_noti(setup.table)["embed_color"] == "#FF0000"

    @pytest.mark.parametrize("value", ["", "   "], ids=["empty", "blank"])
    def test_empty_webhook_url_clears_saved_webhook(self, setup, verify_webhook, value):
        put_noti(setup.table, webhook_url=WEBHOOK_URL)

        res, _ = call(webhook_url=value)

        assert res["statusCode"] == 204
        verify_webhook.assert_not_called()
        assert get_noti(setup.table)["webhook_url"] == ""

    def test_clearing_webhook_does_not_need_subscription(self, setup):
        # 구독이 만료된 서버도 남아 있는 웹훅을 지울 수 있어야 한다.
        put_noti(setup.table, webhook_url=WEBHOOK_URL, is_subscription_active=True)

        res, _ = call(webhook_url="")

        assert res["statusCode"] == 204
        noti = get_noti(setup.table)
        assert noti["webhook_url"] == ""
        assert noti["is_subscription_active"] is False

    def test_omitted_webhook_url_is_kept(self, setup):
        put_noti(setup.table, webhook_url=WEBHOOK_URL)

        call(custom_message="x")

        assert get_noti(setup.table)["webhook_url"] == WEBHOOK_URL

    def test_count_at_limit_can_update(self, ddb):
        put_guild(ddb.table, current_count=5, max_limit=5)
        put_noti(ddb.table)

        res, _ = call(custom_message="x")

        assert res["statusCode"] == 204


class TestTimestamps:
    def test_updates_updated_at_and_keeps_created_at(self, setup):
        old = "2026-01-01T00:00:00+00:00"
        put_noti(setup.table, created_at=old, updated_at=old)

        before = datetime.now(UTC)
        call()
        after = datetime.now(UTC)

        noti = get_noti(setup.table)
        assert noti["created_at"] == old
        assert before <= datetime.fromisoformat(noti["updated_at"]) <= after

    def test_does_not_invent_created_at_for_old_notification(self, setup):
        call()

        assert "created_at" not in get_noti(setup.table)


class TestDisabledReason:
    def test_turning_off_records_user(self, setup):
        call(disable_notification=True)

        assert get_noti(setup.table)["disabled_reason"] == "USER"

    def test_turning_off_item_without_flag_records_user(self, setup):
        setup.table.update_item(
            Key={"PK": f"CHZZK#{CHZZK_ID}", "SK": f"NOTI#{CHANNEL_ID}"},
            UpdateExpression="REMOVE disable_notification",
        )

        call(disable_notification=True)

        assert get_noti(setup.table)["disabled_reason"] == "USER"

    @pytest.mark.parametrize("reason", ["USER", "AUTO_FAIL"])
    def test_editing_disabled_notification_keeps_reason(self, setup, reason):
        put_noti(setup.table, disable_notification=True, disabled_reason=reason)

        call(custom_message="x", disable_notification=True)

        noti = get_noti(setup.table)
        assert (noti["custom_message"], noti["disabled_reason"]) == ("x", reason)

    def test_editing_old_disabled_notification_leaves_reason_missing(self, setup):
        put_noti(setup.table, disable_notification=True)

        call(disable_notification=True)

        assert "disabled_reason" not in get_noti(setup.table)

    def test_turning_on_removes_reason(self, setup):
        put_noti(setup.table, disable_notification=True, disabled_reason="AUTO_FAIL")

        call(disable_notification=False)

        noti = get_noti(setup.table)
        assert noti["disable_notification"] is False
        assert "disabled_reason" not in noti

    def test_missing_notification_is_404_when_turning_off(self, ddb):
        put_guild(ddb.table)

        res, _ = call(disable_notification=True)

        assert res["statusCode"] == 404


class TestValidation:
    @pytest.mark.parametrize("missing", ["chzzk_id", "guild_id", "channel_id"])
    def test_missing_field_is_400(self, setup, missing):
        res, body = call(**{missing: None})

        assert res["statusCode"] == 400
        assert body["code"] == "INVALID_REQUEST"
        assert get_noti(setup.table)["custom_message"] == "예전 메시지"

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
    def test_malformed_channel_id_is_400(self, setup, channel_id):
        res, body = call(channel_id=channel_id)

        assert res["statusCode"] == 400
        assert body["code"] == "INVALID_CHANNEL_ID"
        assert get_noti(setup.table)["custom_message"] == "예전 메시지"

    @pytest.mark.parametrize(
        ("body", "code", "message"),
        [
            (
                {"webhook_url": "https://example.com/hook"},
                "INVALID_WEBHOOK_URL",
                "디스코드 웹훅 URL 형식이 아닙니다.",
            ),
            (
                {"webhook_url": WEBHOOK_URL},
                "SUBSCRIPTION_REQUIRED",
                "커스텀 웹훅은 월간 구독 서버 전용 기능입니다.",
            ),
            (
                {"embed_color": "red"},
                "INVALID_EMBED_COLOR",
                "임베드 색상은 #RRGGBB 형식으로 입력해 주세요.",
            ),
            (
                {"embed_color": "#FF0000"},
                "SUBSCRIPTION_REQUIRED",
                "커스텀 임베드 색상은 월간 구독 서버 전용 기능입니다.",
            ),
        ],
        ids=[
            "invalid-webhook",
            "webhook-without-subscription",
            "invalid-color",
            "color-without-subscription",
        ],
    )
    def test_subscriber_option_errors(self, setup, verify_webhook, body, code, message):
        res, response = call(custom_message="바뀌면 안 됨", **body)

        assert res["statusCode"] == 400
        assert response["code"] == code
        assert response["message"] == message
        assert get_noti(setup.table)["custom_message"] == "예전 메시지"
        verify_webhook.assert_not_called()

    @pytest.mark.parametrize("custom_message", [None, "", "  \n"])
    def test_empty_message_is_400(self, setup, custom_message):
        res, body = call(
            custom_message=custom_message, disable_embed=True, disable_button=True
        )

        assert res["statusCode"] == 400
        assert body["code"] == "EMPTY_NOTIFICATION_MESSAGE"
        noti = get_noti(setup.table)
        assert noti["custom_message"] == "예전 메시지"
        assert noti["disable_embed"] is False

    def test_webhook_verification_error_keeps_notification(self, setup, verify_webhook):
        put_subscription(setup.table)
        verify_webhook.side_effect = BadRequestError("다른 서버")

        res, response = call(custom_message="바뀌면 안 됨", webhook_url=WEBHOOK_URL)

        assert res["statusCode"] == 400
        assert response["message"] == "다른 서버"
        noti = get_noti(setup.table)
        assert noti["custom_message"] == "예전 메시지"
        assert "webhook_url" not in noti


class TestNotFound:
    def test_missing_guild_is_404(self, ddb):
        put_noti(ddb.table)

        res, body = call()

        assert res["statusCode"] == 404
        assert body["message"].startswith("서버 메타데이터를 찾을 수 없습니다.")

    def test_missing_notification_is_404(self, ddb):
        put_guild(ddb.table)

        res, body = call()

        assert res["statusCode"] == 404
        assert body["code"] == "NOTIFICATION_NOT_FOUND"
        assert (
            ddb.table.get_item(
                Key={"PK": f"CHZZK#{CHZZK_ID}", "SK": f"NOTI#{CHANNEL_ID}"}
            ).get("Item")
            is None
        )

    def test_notification_of_other_guild_is_404_and_unchanged(self, ddb):
        put_guild(ddb.table)
        put_noti(ddb.table, guild_id="2")

        res, _ = call(custom_message="바뀌면 안 됨")

        assert res["statusCode"] == 404
        noti = get_noti(ddb.table)
        assert (noti["guild_id"], noti["custom_message"]) == ("2", "예전 메시지")


class TestOverLimit:
    def test_over_limit_blocks_update(self, ddb):
        put_guild(ddb.table, current_count=6, max_limit=5)
        put_noti(ddb.table)

        res, body = call(custom_message="바뀌면 안 됨")

        assert res["statusCode"] == 400
        assert body["code"] == "NOTIFICATION_LIMIT_EXCEEDED"
        assert (body["max_limit"], body["current_count"]) == (5, 6)
        assert body["message"] == (
            "등록된 알림 6개가 슬롯 5개를 넘어 수정할 수 없습니다."
        )
        assert get_noti(ddb.table)["custom_message"] == "예전 메시지"


def test_other_dynamodb_error_is_500(mocker, setup):
    log_error = mocker.patch.object(update_notification.logger, "error")
    mocker.patch.object(
        setup.client,
        "update_item",
        side_effect=ClientError(
            {"Error": {"Code": "ProvisionedThroughputExceededException"}},
            "UpdateItem",
        ),
    )

    res, body = call()

    assert res["statusCode"] == 500
    assert body["message"] == "알림 설정 업데이트 중 오류가 발생했습니다."
    assert (
        json.loads(log_error.call_args.args[0])["type"] == "UPDATE_NOTIFICATION_ERROR"
    )


class TestAutoCrosspost:
    @pytest.fixture
    def get_channel(self, mocker):
        return mocker.patch.object(
            update_notification,
            "get_channel",
            return_value={"id": CHANNEL_ID, "guild_id": GUILD_ID, "type": 5},
        )

    def test_enabling_is_saved(self, setup, get_channel):
        put_subscription(setup.table)

        res, _ = call(auto_crosspost=True)

        assert res["statusCode"] == 204
        get_channel.assert_called_once_with(CHANNEL_ID)
        noti = get_noti(setup.table)
        assert noti["auto_crosspost"] is True
        assert noti["is_subscription_active"] is True

    def test_disabling_needs_no_subscription_or_channel_check(self, setup, get_channel):
        put_noti(setup.table, auto_crosspost=True)

        res, _ = call(auto_crosspost=False)

        assert res["statusCode"] == 204
        get_channel.assert_not_called()
        assert get_noti(setup.table)["auto_crosspost"] is False

    def test_omitted_option_is_kept(self, setup, get_channel):
        put_noti(setup.table, auto_crosspost=True)

        call(custom_message="x")

        get_channel.assert_not_called()
        assert get_noti(setup.table)["auto_crosspost"] is True

    def test_without_subscription_is_400(self, setup, get_channel):
        res, body = call(auto_crosspost=True)

        assert res["statusCode"] == 400
        assert body["code"] == "SUBSCRIPTION_REQUIRED"
        get_channel.assert_not_called()
        assert "auto_crosspost" not in get_noti(setup.table)

    @pytest.mark.parametrize(
        ("channel", "code"),
        [
            ({"id": CHANNEL_ID, "type": 0}, "CROSSPOST_REQUIRES_ANNOUNCEMENT_CHANNEL"),
            (None, "BOT_CHANNEL_ACCESS_DENIED"),
        ],
        ids=["text-channel", "inaccessible-channel"],
    )
    def test_channel_errors(self, setup, get_channel, channel, code):
        put_subscription(setup.table)
        get_channel.return_value = channel

        res, body = call(auto_crosspost=True)

        assert res["statusCode"] == 400
        assert body["code"] == code
        assert "auto_crosspost" not in get_noti(setup.table)


def test_token_from_other_app_is_401(foreign_app_token):
    res, body = call()

    assert res["statusCode"] == 401
    assert body["code"] == "UNAUTHORIZED"
    foreign_app_token.assert_called_once_with("Bearer user-token")
