import pytest

from deps.requested_revision import RequestedRevision as R


@pytest.fixture
def revision() -> R:
    return R("2025-06-15")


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
