import importlib
import json

import pytest
from shared.exceptions import BotNotJoinedError

create = importlib.import_module("api.payments.create_payment_request")
service = importlib.import_module("api.payments.create_payment_request.service")

GUILD_ID = "123456789012345678"
KEY = {"PK": f"GUILD#{GUILD_ID}", "SK": "PAYMENT_REQUEST#CURRENT"}


@pytest.fixture(autouse=True)
def ddb(mocker, dynamodb_table):
    mocker.patch.object(service, "table", dynamodb_table.table)
    return dynamodb_table.table


@pytest.fixture(autouse=True)
def discord(mocker):
    mocker.patch.object(
        create, "get_current_user", return_value={"id": "42", "username": "buyer"}
    )
    mocker.patch.object(create, "get_bot_guild", return_value={"name": "서버"})
    return mocker.patch.object(
        create, "send_message", return_value=mocker.Mock(status_code=200)
    )


def call(product_type="SLOT_10", depositor_name="홍길동", **extra):
    event = {
        "headers": {"Authorization": "Bearer user-token"},
        "pathParameters": {"guild_id": GUILD_ID},
        "body": json.dumps(
            {"product_type": product_type, "depositor_name": depositor_name, **extra}
        ),
    }
    res = create.handler(event, None)
    return res, json.loads(res["body"])


def saved(table):
    return table.get_item(Key=KEY).get("Item")


@pytest.mark.usefixtures("as_admin")
class TestCreate:
    def test_saves_and_notifies_admin(self, ddb, discord):
        # 금액과 구매자는 요청 값이 아니라 서버가 정한 값을 쓴다.
        res, body = call(depositor_name=" 홍길동 ", amount=1, buyer_discord_id="999")

        assert res["statusCode"] == 201
        item = saved(ddb)
        assert body == {
            "request_id": item["request_id"],
            "product_type": "SLOT_10",
            "amount": 5000,
            "status": "PENDING",
            "requested_at": item["requested_at"],
        }
        assert item["amount"] == 5000
        assert item["buyer_discord_id"] == "42"
        assert item["buyer_username"] == "buyer"
        assert item["guild_name"] == "서버"
        assert item["depositor_name"] == "홍길동"
        assert "expires_at" not in item

        data = discord.call_args.kwargs["data"]
        assert [b["custom_id"] for b in data["components"][0]["components"]] == [
            f"payment_approve:{GUILD_ID}:{item['request_id']}",
            f"payment_reject:{GUILD_ID}:{item['request_id']}",
        ]
        assert data["allowed_mentions"] == {"parse": []}

    @pytest.mark.parametrize("product", ["SLOT_99", None, ["SLOT_5"]])
    def test_unknown_product_is_400(self, ddb, product):
        res, body = call(product_type=product)

        assert (res["statusCode"], body["code"]) == (400, "INVALID_PRODUCT")
        assert saved(ddb) is None

    @pytest.mark.parametrize("name", ["", "  ", None, "가" * 21, "홍\n길동", 1])
    def test_invalid_depositor_name_is_400(self, ddb, name):
        res, body = call(depositor_name=name)

        assert (res["statusCode"], body["code"]) == (400, "INVALID_DEPOSITOR_NAME")
        assert saved(ddb) is None

    def test_second_pending_request_is_409(self, ddb, discord):
        call()
        first = saved(ddb)

        res, body = call(product_type="SLOT_5")

        assert (res["statusCode"], body["code"]) == (409, "PAYMENT_REQUEST_PENDING")
        assert saved(ddb) == first
        assert discord.call_count == 1

    @pytest.mark.parametrize("status", ["APPROVED", "REJECTED"])
    def test_processed_request_is_replaced(self, ddb, status):
        ddb.put_item(Item={**KEY, "request_id": "old", "status": status})

        res, _ = call()

        assert res["statusCode"] == 201
        assert saved(ddb)["status"] == "PENDING"

    def test_subscribed_guild_can_only_renew(self, ddb):
        ddb.put_item(
            Item={"PK": KEY["PK"], "SK": KEY["PK"], "type": "GUILD", "max_limit": 250}
        )

        res, body = call(product_type="SLOT_5")
        assert (res["statusCode"], body["code"]) == (409, "SLOT_PURCHASE_UNAVAILABLE")

        res, _ = call(product_type="MONTHLY_SUB_2000")
        assert res["statusCode"] == 201

    def test_send_failure_cancels_request(self, mocker, ddb, discord):
        discord.return_value = mocker.Mock(status_code=599, text="timeout")

        res, body = call()

        assert (res["statusCode"], body["code"]) == (502, "PAYMENT_REQUEST_SEND_FAILED")
        assert saved(ddb) is None

    def test_guild_without_bot_is_404(self, ddb):
        create.get_bot_guild.side_effect = BotNotJoinedError()

        res, body = call()

        assert (res["statusCode"], body["code"]) == (404, "BOT_NOT_JOINED")
        assert saved(ddb) is None

    def test_name_and_token_are_not_logged(self, caplog):
        with caplog.at_level("INFO"):
            call()

        assert "홍길동" not in caplog.text
        assert "\\ud64d" not in caplog.text
        assert "user-token" not in caplog.text


@pytest.mark.usefixtures("foreign_app_token")
def test_other_app_token_is_401(ddb):
    res, _ = call()

    assert res["statusCode"] == 401
    assert saved(ddb) is None


def test_non_admin_is_403(as_admin, ddb):
    as_admin.return_value = False

    res, _ = call()

    assert res["statusCode"] == 403
    assert saved(ddb) is None
