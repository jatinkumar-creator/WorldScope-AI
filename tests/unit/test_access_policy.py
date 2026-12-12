
import pytest

from worldscope.ingestion.access_policy import SourcePolicyValidator
from worldscope.ingestion.models import NewsSource


@pytest.fixture
def validator():
    return SourcePolicyValidator()


@pytest.fixture
def approved_source():
    return NewsSource(
        source_id="approved_news",
        name="Approved News",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
        enabled=True,
        permission_status="approved",
        robots_review_status="approved",
        terms_review_status="approved",
    )


def test_approved_source_is_allowed(validator, approved_source):
    decision = validator.validate(approved_source)

    assert decision.allowed is True
    assert decision.reason == "Source passed all access policy checks."


def test_disabled_source_is_blocked(validator):
    source = NewsSource(
        source_id="disabled_news",
        name="Disabled News",
        base_url="https://example.com",
        country="IN",
        languages=["en"],
    )

    decision = validator.validate(source)

    assert decision.allowed is False
    assert "disabled" in decision.reason.lower()


def test_unapproved_permission_is_blocked(validator, approved_source):
    approved_source.permission_status = "pending_review"

    decision = validator.validate(approved_source)

    assert decision.allowed is False
    assert "permission" in decision.reason.lower()


def test_pending_robots_review_is_blocked(validator, approved_source):
    approved_source.robots_review_status = "pending_review"

    decision = validator.validate(approved_source)

    assert decision.allowed is False
    assert "robots.txt" in decision.reason.lower()


def test_rejected_robots_review_is_blocked(validator, approved_source):
    approved_source.robots_review_status = "rejected"

    decision = validator.validate(approved_source)

    assert decision.allowed is False
    assert "robots.txt" in decision.reason.lower()


def test_pending_terms_review_is_blocked(validator, approved_source):
    approved_source.terms_review_status = "pending_review"

    decision = validator.validate(approved_source)

    assert decision.allowed is False
    assert "terms of service" in decision.reason.lower()


def test_rejected_terms_review_is_blocked(validator, approved_source):
    approved_source.terms_review_status = "rejected"

    decision = validator.validate(approved_source)

    assert decision.allowed is False
    assert "terms of service" in decision.reason.lower()


def test_invalid_object_is_rejected(validator):
    with pytest.raises(TypeError):
        validator.validate("not a news source")
