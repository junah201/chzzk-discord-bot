import importlib
from datetime import UTC, datetime

import pytest
from boto3.dynamodb.conditions import Key
from shared import notification_dispatcher
from shared.payment_request import parse_custom_id

payments = importlib.import_module("bot.admin_discord_interactions.payments")
service = importlib.import_module("bot.admin_discord_interactions.service")

NOW = datetime(2026, 1, 31, 15, 0, 0, tzinfo=UTC)
PK = "GUILD#1"
CURRENT = "PAYMENT_REQUEST#CURRENT"


@pytest.fixture(autouse=True)
def table(mocker, dynamodb_table):
    for module in (service, notification_dispatcher):
        mocker.patch.object(module, "dynamodb", dynamodb_table.client)
        mocker.patch.object(module, "table", dynamodb_table.table)
    return dynamodb_table.table


def put_request(table, **overrides):
    table.put_item(
        Item={
            "PK": PK,
            "SK": CURRENT,
            "type": "PAYMENT_REQUEST",
            "request_id": "r1",
            "guild_id": "1",
            "guild_name": "서버",
            "buyer_discord_id": "42",
            "buyer_username": "buyer",
            "product_type": "SLOT_10",
            "amount": 5000,
            "depositor_name": "홍길동",
            "status": "PENDING",
            "requested_at": "2026-01-31T14:00:00+00:00",
            **overrides,
        }
    )


def put_guild(table, **attrs):
    table.put_item(Item={"PK": PK, "SK": PK, "type": "GUILD", "guild_id": "1", **attrs})


def get(table, sk, pk=PK):
    return table.get_item(Key={"PK": pk, "SK": sk}).get("Item")


def orders(table):
    return table.query(
        KeyConditionExpression=Key("PK").eq(PK) & Key("SK").begins_with("ORDER#")
    )["Items"]


def press(action="payment_approve", request_id="r1"):
    return payments.handle_payment_button(action, "1", request_id, NOW)


def test_approve_adds_slots_and_records_order(table):
    put_request(table)
    put_guild(table, max_limit=5, current_count=3)

    res = press()

    assert res["type"] == 7
    assert res["data"]["components"] == []
    assert "승인 완료" in res["data"]["embeds"][0]["title"]
    guild = get(table, PK)
    assert (guild["max_limit"], guild["current_count"]) == (15, 3)
    [order] = orders(table)
    assert order["source"] == "DASHBOARD"
    assert order["request_id"] == "r1"
    assert order["requested_at"] == "2026-01-31T14:00:00+00:00"
    assert order["depositor_name"] == "홍길동"
    assert order["buyer_username"] == "buyer"
    assert order["guild_name"] == "서버"
    request = get(table, CURRENT)
    assert request["status"] == "APPROVED"
    assert request["processed_at"] == NOW.isoformat()
    assert request["order_sk"] == order["SK"]


def test_second_press_does_not_apply_twice(table):
    put_request(table)
    put_guild(table, max_limit=5)

    press()
    res = press()

    assert res["type"] == 7
    assert get(table, PK)["max_limit"] == 15
    assert len(orders(table)) == 1


def test_concurrent_approvals_apply_once(table, mocker):
    put_request(table)
    put_guild(table, max_limit=5)
    stale = get(table, CURRENT)
    press()
    # 두 요청이 모두 PENDING을 읽은 상황
    mocker.patch.object(service, "get_payment_request", return_value=stale)

    res = press()

    assert res["data"]["flags"] == 64
    assert get(table, PK)["max_limit"] == 15
    assert len(orders(table)) == 1


def test_changed_max_limit_aborts_everything(table, mocker):
    put_request(table)
    put_guild(table, max_limit=10)
    mocker.patch.object(service, "get_guild", return_value={"max_limit": 5})

    res = press()

    assert res["data"]["content"] == payments.CONFLICT_MESSAGE
    assert get(table, PK)["max_limit"] == 10
    assert get(table, CURRENT)["status"] == "PENDING"
    assert orders(table) == []


def test_approve_creates_missing_guild_item(table):
    put_request(table)

    press()

    assert get(table, PK) == {
        "PK": PK,
        "SK": PK,
        "type": "GUILD",
        "guild_id": "1",
        "max_limit": 15,
        "current_count": 0,
    }


def put_noti(table):
    table.put_item(
        Item={"PK": "CHZZK#abc", "SK": "NOTI#10", "type": "NOTI", "guild_id": "1"}
    )


def test_approve_renews_subscription(table):
    put_request(table, product_type="MONTHLY_SUB_2000", amount=2000)
    put_guild(table, max_limit=250)
    put_noti(table)
    table.put_item(
        Item={
            "PK": PK,
            "SK": "SUB#CURRENT",
            "status": "ACTIVE",
            "expires_at": "2026-02-10T00:00:00+00:00",
        }
    )

    press()

    assert get(table, "SUB#CURRENT")["expires_at"] == "2026-03-10T00:00:00+00:00"
    [order] = orders(table)
    assert order["period_start"] == "2026-02-10T00:00:00+00:00"
    assert order["period_end"] == "2026-03-10T00:00:00+00:00"
    assert get(table, "NOTI#10", "CHZZK#abc")["is_subscription_active"] is True


def test_failed_activation_can_be_retried(table, mocker):
    put_request(table, product_type="MONTHLY_SUB_2000", amount=2000)
    put_guild(table, max_limit=5)
    put_noti(table)
    activate = mocker.patch.object(
        payments, "activate_subscription_for_guild", side_effect=RuntimeError("boom")
    )

    res = press()

    [button] = res["data"]["components"][0]["components"]
    assert button["custom_id"] == "payment_approve:1:r1"
    assert get(table, "SUB#CURRENT")["status"] == "ACTIVE"

    mocker.stop(activate)
    res = press()

    assert res["data"]["components"] == []
    assert get(table, "NOTI#10", "CHZZK#abc")["is_subscription_active"] is True
    assert len(orders(table)) == 1


def test_slots_are_refused_when_subscribed_after_request(table):
    put_request(table)
    put_guild(table, max_limit=250)

    res = press()

    assert res["data"]["flags"] == 64
    assert "환불" in res["data"]["content"]
    assert get(table, CURRENT)["status"] == "PENDING"
    assert orders(table) == []


def test_reject_keeps_history_and_changes_nothing_else(table):
    put_request(table)
    put_guild(table, max_limit=5)

    res = press("payment_reject")

    assert "거절됨" in res["data"]["embeds"][0]["title"]
    assert res["data"]["components"] == []
    assert get(table, CURRENT)["status"] == "REJECTED"
    history = get(table, "PAYMENT_REQUEST#20260131150000#r1")
    assert history["status"] == "REJECTED"
    assert history["depositor_name"] == "홍길동"
    assert get(table, PK)["max_limit"] == 5
    assert orders(table) == []


def test_approve_after_reject_does_nothing(table):
    put_request(table)
    put_guild(table, max_limit=5)
    press("payment_reject")

    res = press()

    assert "거절됨" in res["data"]["embeds"][0]["title"]
    assert get(table, PK)["max_limit"] == 5


@pytest.mark.parametrize("request_id", ["old", "r1"])
def test_unknown_request_is_answered_privately(table, request_id):
    if request_id == "old":
        put_request(table)

    res = press(request_id=request_id)

    assert res["data"]["flags"] == 64
    assert orders(table) == []


@pytest.mark.parametrize(
    ("custom_id", "expected"),
    [
        ("payment_approve:1:r1", ("payment_approve", "1", "r1")),
        ("payment_reject:1:r1", ("payment_reject", "1", "r1")),
        ("other:1:r1", None),
        ("payment_approve:1", None),
        (None, None),
    ],
)
def test_parse_custom_id(custom_id, expected):
    assert parse_custom_id(custom_id) == expected
