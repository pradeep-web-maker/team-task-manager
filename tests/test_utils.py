from datetime import datetime, timedelta, timezone
import pytest
from bson import ObjectId
from app.utils import (
    ApiError,
    clean_text,
    parse_iso_datetime,
    parse_object_id,
    serialize_document,
    utc_now,
)


def test_utc_now_is_timezone_aware_utc():
    now = utc_now()
    assert now.tzinfo is not None and now.utcoffset() == timedelta(0)


def test_parse_object_id():
    oid = ObjectId()
    assert parse_object_id(str(oid)) == oid
    assert parse_object_id("nope") is None
    assert parse_object_id(None) is None
    assert parse_object_id(123) is None


def test_serialize_document_converts_ids_dates_and_nested_lists():
    oid, member = ObjectId(), ObjectId()
    when = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
    doc = serialize_document({"_id": oid, "member_ids": [member], "created_at": when, "name": "x"})
    assert doc == {
        "name": "x", "member_ids": [str(member)],
        "created_at": "2026-12-06T10:00:00+00:00", "id": str(oid),
    }


def test_serialize_document_treats_naive_datetimes_as_utc_and_handles_none():
    doc = serialize_document({"_id": ObjectId(), "d": datetime(2026, 1, 1)})
    assert doc["d"] == "2026-01-01T00:00:00+00:00"
    assert serialize_document(None) is None


def test_clean_text():
    assert clean_text("  hi ", "F") == "hi"
    assert clean_text(None, "F") == ""
    with pytest.raises(ApiError):
        clean_text(None, "F", required=True)
    with pytest.raises(ApiError):
        clean_text("   ", "F", required=True)
    with pytest.raises(ApiError):
        clean_text(5, "F")
    with pytest.raises(ApiError):
        clean_text("x" * 11, "F", max_len=10)


@pytest.mark.parametrize("text, expected", [
    ("2026-12-20T18:00:00+05:30", datetime(2026, 12, 20, 12, 30, tzinfo=timezone.utc)),
    ("2026-12-20T18:00:00Z", datetime(2026, 12, 20, 18, 0, tzinfo=timezone.utc)),
    ("2026-12-20T18:00:00", datetime(2026, 12, 20, 18, 0, tzinfo=timezone.utc)),
    ("2026-12-20", datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)),
])
def test_parse_iso_datetime_valid(text, expected):
    assert parse_iso_datetime(text) == expected


@pytest.mark.parametrize("bad", ["", "   ", "tomorrow", "2026-13-45", 12345, None, ["x"]])
def test_parse_iso_datetime_invalid(bad):
    with pytest.raises(ApiError) as exc:
        parse_iso_datetime(bad)
    assert exc.value.status == 400
