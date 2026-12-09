from datetime import date, datetime

import pytest

from exceptions import InvalidRevision
from revision import Revision as R


@pytest.fixture
def revision() -> R:
    return R("2025-06-15")


@pytest.mark.parametrize(
    "invalid", ["not-a-date", "2025-13-45", "06/15/2025", "", None, 42],
)
def test_invalid_revision_raises(invalid):
    with pytest.raises(InvalidRevision) as exc_info:
        R(invalid)
    assert exc_info.value.status_code == 400


def test_revision_from_string():
    assert R("2025-06-15").revision == date(2025, 6, 15)


def test_revision_from_date():
    assert R(date(2025, 6, 15)).revision == date(2025, 6, 15)


def test_revision_from_datetime():
    reduced = R(datetime(2025, 6, 15, 10, 30))
    assert type(reduced.revision) is date
    assert reduced.revision == date(2025, 6, 15)


def test_revision_from_revision():
    assert R(R("2025-06-15")).revision == date(2025, 6, 15)
    # repeated wrapping should be idempotent
    assert R(R(R(R("2025-06-15")))).revision == date(2025, 6, 15)


def test_less_than(revision: R):
    assert revision < "2025-08-15"
    assert revision < R("2025-08-15")
    assert "2025-06-14" < revision
    assert R("2025-06-14") < revision


def test_less_than_or_equal(revision: R):
    assert revision <= "2025-06-15"
    assert revision <= R("2025-06-15")
    assert "2025-06-15" <= revision
    assert R("2025-06-15") <= revision


def test_greater_than(revision: R):
    assert revision > "2025-06-01"
    assert revision > R("2025-06-01")
    assert "2025-06-20" > revision
    assert R("2025-06-20") > revision


def test_greater_than_or_equal(revision: R):
    assert revision >= "2025-06-15"
    assert revision >= R("2025-06-15")
    assert "2025-06-15" >= revision
    assert R("2025-06-15") >= revision


def test_equal(revision: R):
    assert revision == "2025-06-15"
    assert revision == R("2025-06-15")
    assert "2025-06-15" == revision
    assert R("2025-06-15") == revision


def test_not_equal_unrelated_type(revision: R):
    assert revision != 42


def test_unsupported_comparison_raises(revision: R):
    with pytest.raises(TypeError):
        revision < 42


def test_dedupe(revision: R):
    assert {revision, revision} == {revision}
