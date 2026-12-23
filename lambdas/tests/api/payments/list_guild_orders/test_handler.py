import importlib
import json

import pytest

list_orders = importlib.import_module("api.payments.list_guild_orders")


@pytest.fixture(autouse=True)
def table(mocker, dynamodb_table):
    mocker.patch.object(list_orders, "table", dynamodb_table.table)
    return dynamodb_table.table


def call():
    event = {
        "headers": {"Authorization": "Bearer t"},
        "pathParameters": {"guild_id": "1"},
    }
    res = list_orders.handler(event, None)
    return res, json.loads(res["body"])


def put_order(table, sk, guild_id="1", **attrs):
    table.put_item(
        Item={
            "PK": f"GUILD#{guild_id}",
            "SK": f"ORDER#{sk}",
            "type": "ORDER",
            "buyer_discord_id": "42",
            "buyer_username": "buyer",
            "depositor_name": "홍길동",
            **attrs,
        }
    )


@pytest.mark.usefixtures("as_admin")
def test_lists_newest_first_without_buyer_info(table):
    put_order(
        table,
        "20260101000000#a",
        product_type="SLOT_5",
        amount=3000,
        purchased_at="2026-01-01T00:00:00+00:00",
        slot_info={"previous_slot": 5, "added_slot": 5, "final_slot": 10},
    )
    put_order(
        table,
        "20260201000000#b",
        product_type="MONTHLY_SUB_2000",
        amount=2000,
        purchased_at="2026-02-01T00:00:00+00:00",
        period_end="2026-03-01T00:00:00+00:00",
    )
    put_order(table, "20260301000000#c", guild_id="2", amount=1)
    table.put_item(Item={"PK": "GUILD#1", "SK": "PAYMENT_REQUEST#CURRENT"})

    res, body = call()

    assert res["statusCode"] == 200
    assert body == [
        {
            "product_type": "MONTHLY_SUB_2000",
            "amount": 2000,
            "purchased_at": "2026-02-01T00:00:00+00:00",
            "period_end": "2026-03-01T00:00:00+00:00",
        },
        {
            "product_type": "SLOT_5",
            "amount": 3000,
            "purchased_at": "2026-01-01T00:00:00+00:00",
            "previous_slot": 5,
            "final_slot": 10,
        },
    ]


@pytest.mark.usefixtures("as_admin")
def test_no_orders():
    res, body = call()

    assert (res["statusCode"], body) == (200, [])


def test_non_admin_is_403(as_admin):
    as_admin.return_value = False

    assert call()[0]["statusCode"] == 403
