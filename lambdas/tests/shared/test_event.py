import json

import pytest
from shared.event import (
    get_guild_id,
    get_header,
    get_json_body,
    get_path_param,
    get_token,
)
from shared.exceptions import BadRequestError


class TestGetHeader:
    @pytest.mark.parametrize("key", ["Origin", "origin", "ORIGIN"])
    def test_is_case_insensitive(self, key):
        event = {"headers": {key: "https://chzzk.junah.dev"}}

        assert get_header(event, "Origin") == "https://chzzk.junah.dev"
        assert get_header(event, "origin") == "https://chzzk.junah.dev"

    @pytest.mark.parametrize(
        "event",
        [{}, {"headers": None}, {"headers": {}}, {"headers": {"Other": "x"}}],
        ids=["no-headers", "null-headers", "empty-headers", "other-key"],
    )
    def test_missing_is_none(self, event):
        assert get_header(event, "Origin") is None


class TestGetToken:
    @pytest.mark.parametrize("key", ["Authorization", "authorization"])
    def test_reads_authorization_header(self, key):
        assert get_token({"headers": {key: "Bearer t"}}) == "Bearer t"

    @pytest.mark.parametrize("value", ["bearer t", "BEARER t", "Bearer  t "])
    def test_normalizes_bearer_scheme(self, value):
        assert get_token({"headers": {"Authorization": value}}) == "Bearer t"

    @pytest.mark.parametrize(
        "value",
        ["t", "Bot t", "Basic dXNlcjpwYXNz", "Bearer", "Bearer ", ""],
        ids=["no-scheme", "bot", "basic", "scheme-only", "empty-token", "empty"],
    )
    def test_non_bearer_is_none(self, value):
        assert get_token({"headers": {"Authorization": value}}) is None

    @pytest.mark.parametrize(
        "event",
        [{}, {"headers": None}, {"headers": {}}],
        ids=["no-headers", "null-headers", "empty-headers"],
    )
    def test_missing_is_none(self, event):
        assert get_token(event) is None


class TestGetPathParam:
    def test_reads_path_parameter(self):
        assert get_path_param({"pathParameters": {"guild_id": "1"}}, "guild_id") == "1"

    @pytest.mark.parametrize(
        "event",
        [{}, {"pathParameters": None}, {"pathParameters": {}}],
        ids=["no-params", "null-params", "empty-params"],
    )
    def test_missing_is_none(self, event):
        assert get_path_param(event, "guild_id") is None


class TestGetJsonBody:
    def test_parses_object(self):
        assert get_json_body({"body": json.dumps({"a": 1})}) == {"a": 1}

    @pytest.mark.parametrize(
        "event",
        [{}, {"body": None}, {"body": ""}],
        ids=["no-body", "null-body", "empty-body"],
    )
    def test_missing_is_empty_dict(self, event):
        assert get_json_body(event) == {}

    @pytest.mark.parametrize(
        "body",
        ["not-json", "null", "[1, 2]", '"123"'],
        ids=["invalid-json", "json-null", "json-array", "json-string"],
    )
    def test_non_object_raises_bad_request(self, body):
        with pytest.raises(BadRequestError):
            get_json_body({"body": body})


class TestGetGuildId:
    def test_reads_path_parameter(self):
        assert get_guild_id({"pathParameters": {"guild_id": "1"}}) == "1"

    def test_path_takes_precedence_over_body(self):
        event = {
            "pathParameters": {"guild_id": "1"},
            "body": json.dumps({"guild_id": "2"}),
        }

        assert get_guild_id(event) == "1"

    def test_body_is_not_parsed_when_path_has_guild_id(self):
        event = {"pathParameters": {"guild_id": "1"}, "body": "not-json"}

        assert get_guild_id(event) == "1"

    def test_falls_back_to_body(self):
        event = {"pathParameters": None, "body": json.dumps({"guild_id": "2"})}

        assert get_guild_id(event) == "2"

    @pytest.mark.parametrize(
        "event",
        [{}, {"pathParameters": {}, "body": None}, {"body": "{}"}],
        ids=["empty", "body-none", "no-key"],
    )
    def test_missing_is_none(self, event):
        assert get_guild_id(event) is None

    def test_invalid_body_raises_bad_request(self):
        with pytest.raises(BadRequestError):
            get_guild_id({"body": "not-json"})
