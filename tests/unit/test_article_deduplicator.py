
import pytest

from worldscope.ingestion.rss.deduplication import (
    ArticleDeduplicator,
)


def test_first_url_is_not_duplicate():
    deduplicator = ArticleDeduplicator()

    assert not deduplicator.is_duplicate(
        "https://example.com/news/story"
    )


def test_repeated_url_is_duplicate():
    deduplicator = ArticleDeduplicator()

    url = "https://example.com/news/story"

    assert not deduplicator.is_duplicate(url)
    assert deduplicator.is_duplicate(url)


def test_tracking_parameters_are_ignored():
    deduplicator = ArticleDeduplicator()

    first_url = "https://example.com/news/story?utm_source=twitter"
    second_url = "https://example.com/news/story?fbclid=12345"

    assert not deduplicator.is_duplicate(first_url)
    assert deduplicator.is_duplicate(second_url)


def test_hostname_is_case_insensitive():
    deduplicator = ArticleDeduplicator()

    assert not deduplicator.is_duplicate(
        "https://EXAMPLE.com/news"
    )

    assert deduplicator.is_duplicate(
        "https://example.com/news"
    )


def test_trailing_slash_is_normalized():
    deduplicator = ArticleDeduplicator()

    assert not deduplicator.is_duplicate(
        "https://example.com/news/"
    )

    assert deduplicator.is_duplicate(
        "https://example.com/news"
    )


def test_different_paths_are_not_duplicates():
    deduplicator = ArticleDeduplicator()

    assert not deduplicator.is_duplicate(
        "https://example.com/news/one"
    )

    assert not deduplicator.is_duplicate(
        "https://example.com/news/two"
    )


def test_different_meaningful_query_parameters_are_preserved():
    deduplicator = ArticleDeduplicator()

    assert not deduplicator.is_duplicate(
        "https://example.com/article?id=1"
    )

    assert not deduplicator.is_duplicate(
        "https://example.com/article?id=2"
    )


def test_invalid_url_is_rejected():
    deduplicator = ArticleDeduplicator()

    with pytest.raises(ValueError):
        deduplicator.is_duplicate("")


def test_unsupported_scheme_is_rejected():
    deduplicator = ArticleDeduplicator()

    with pytest.raises(ValueError):
        deduplicator.is_duplicate(
            "ftp://example.com/news"
        )


def test_reset_clears_history():
    deduplicator = ArticleDeduplicator()

    url = "https://example.com/news"

    deduplicator.is_duplicate(url)
    deduplicator.reset()

    assert not deduplicator.is_duplicate(url)


def test_count_returns_unique_url_count():
    deduplicator = ArticleDeduplicator()

    deduplicator.is_duplicate("https://example.com/one")
    deduplicator.is_duplicate("https://example.com/two")
    deduplicator.is_duplicate("https://example.com/one")

    assert deduplicator.count() == 2
