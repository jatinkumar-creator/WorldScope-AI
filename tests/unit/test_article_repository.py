
import sqlite3
from datetime import UTC, datetime

import pytest

from worldscope.database.article_models import StoredArticle
from worldscope.database.article_repository import ArticleRepository


@pytest.fixture
def repository(tmp_path):
    """Create an isolated SQLite database for each test."""

    database_path = tmp_path / "test_worldscope.db"

    return ArticleRepository(database_path)


def create_article(**overrides):
    """Create a valid article for testing."""

    data = {
        "source_id": "example-news",
        "title": "Example news article",
        "article_url": "https://example.com/news/story",
        "normalized_url": "https://example.com/news/story",
        "published_at_utc": datetime.now(UTC),
        "author": "Example Author",
        "summary": "Example article summary.",
        "collected_at_utc": datetime.now(UTC),
    }

    data.update(overrides)

    return StoredArticle(**data)


def test_article_table_is_created(repository):
    """Verify that the articles table exists."""

    with repository._connect() as connection:
        result = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'articles'
            """
        ).fetchone()

    assert result is not None


def test_article_indexes_are_created(repository):
    """Verify that the required indexes exist."""

    with repository._connect() as connection:
        rows = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'index'
            AND tbl_name = 'articles'
            """
        ).fetchall()

    index_names = {row["name"] for row in rows}

    assert "idx_articles_source_id" in index_names
    assert "idx_articles_published_at" in index_names


def test_repository_initialization_is_idempotent(repository):
    """Repeated initialization should not fail."""

    repository.initialize_database()
    repository.initialize_database()

    assert repository.get_article_count() == 0


def test_save_article_returns_database_id(repository):
    """Save an article and receive its generated ID."""

    article_id = repository.save_article(create_article())

    assert isinstance(article_id, int)
    assert article_id > 0


def test_save_article_preserves_all_fields(repository):
    """Verify that all article metadata is stored correctly."""

    article = create_article()

    article_id = repository.save_article(article)
    saved_article = repository.get_article(article_id)

    assert saved_article["source_id"] == article.source_id
    assert saved_article["title"] == article.title
    assert saved_article["article_url"] == article.article_url
    assert saved_article["normalized_url"] == article.normalized_url
    assert saved_article["author"] == article.author
    assert saved_article["summary"] == article.summary
    assert (
        saved_article["published_at_utc"]
        == article.published_at_utc.isoformat()
    )
    assert (
        saved_article["collected_at_utc"]
        == article.collected_at_utc.isoformat()
    )


def test_save_article_with_optional_fields_missing(repository):
    """Allow optional article metadata to be missing."""

    article = create_article(
        published_at_utc=None,
        author=None,
        summary=None,
        collected_at_utc=None,
    )

    article_id = repository.save_article(article)
    saved_article = repository.get_article(article_id)

    assert saved_article["published_at_utc"] is None
    assert saved_article["author"] is None
    assert saved_article["summary"] is None
    assert saved_article["collected_at_utc"] is not None


def test_save_article_rejects_invalid_object(repository):
    """Only StoredArticle objects can be saved."""

    with pytest.raises(TypeError, match="StoredArticle"):
        repository.save_article("invalid article")


def test_duplicate_normalized_url_is_rejected(repository):
    """Prevent storing the same normalized article URL twice."""

    article = create_article()

    repository.save_article(article)

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_article(article)


def test_get_article_returns_none_for_unknown_id(repository):
    """Return None when the requested article does not exist."""

    assert repository.get_article(999) is None


def test_get_article_rejects_invalid_id(repository):
    """Reject non-integer article IDs."""

    with pytest.raises(TypeError, match="integer"):
        repository.get_article("invalid")


def test_get_article_rejects_non_positive_id(repository):
    """Reject zero or negative article IDs."""

    with pytest.raises(ValueError, match="positive"):
        repository.get_article(0)


def test_get_articles_by_source(repository):
    """Retrieve articles belonging to a publisher."""

    repository.save_article(
        create_article(
            normalized_url="https://example.com/news/one",
        )
    )

    repository.save_article(
        create_article(
            normalized_url="https://example.com/news/two",
        )
    )

    repository.save_article(
        create_article(
            source_id="another-news",
            normalized_url="https://another.com/news/one",
        )
    )

    articles = repository.get_articles_by_source("example-news")

    assert len(articles) == 2
    assert all(
        article["source_id"] == "example-news"
        for article in articles
    )


def test_get_articles_by_source_rejects_empty_source_id(repository):
    """Reject an empty publisher ID."""

    with pytest.raises(ValueError, match="Source ID"):
        repository.get_articles_by_source("")


def test_get_article_count(repository):
    """Return the total number of stored articles."""

    assert repository.get_article_count() == 0

    repository.save_article(create_article())

    repository.save_article(
        create_article(
            normalized_url="https://example.com/news/two",
        )
    )

    assert repository.get_article_count() == 2



def test_article_table_includes_full_text_column(repository):
    """Verify that the articles table includes full_text."""

    with repository._connect() as connection:
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(articles)"
            ).fetchall()
        }

    assert "full_text" in columns


def test_existing_database_is_migrated_without_losing_articles(tmp_path):
    """Add full_text to an existing database without losing records."""

    database_path = tmp_path / "legacy_worldscope.db"

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                article_url TEXT NOT NULL,
                normalized_url TEXT NOT NULL UNIQUE,
                published_at_utc TEXT,
                author TEXT,
                summary TEXT,
                collected_at_utc TEXT NOT NULL
            )
            """
        )

        connection.execute(
            """
            INSERT INTO articles (
                source_id,
                title,
                article_url,
                normalized_url,
                collected_at_utc
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "example-news",
                "Existing article",
                "https://example.com/story",
                "https://example.com/story",
                datetime.now(UTC).isoformat(),
            ),
        )

    repository = ArticleRepository(database_path)

    article = repository.get_article(1)

    assert article is not None
    assert article["title"] == "Existing article"
    assert article["full_text"] is None
    assert repository.get_article_count() == 1


def test_article_migration_is_idempotent(repository):
    """Repeated initialization must not add errors."""

    repository.initialize_database()
    repository.initialize_database()

    with repository._connect() as connection:
        columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(articles)"
            ).fetchall()
        ]

    assert columns.count("full_text") == 1



def test_save_article_preserves_full_text(repository):
    """Verify that full text is stored independently of summary."""

    article = create_article(
        summary="Short RSS summary.",
        full_text="This is the complete extracted article content.",
    )

    article_id = repository.save_article(article)
    saved_article = repository.get_article(article_id)

    assert saved_article["summary"] == "Short RSS summary."
    assert (
        saved_article["full_text"]
        == "This is the complete extracted article content."
    )


def test_save_article_if_new_preserves_full_text(repository):
    """Verify that deduplicated insertion stores full text."""

    article = create_article(
        full_text="Complete article content.",
    )

    article_id = repository.save_article_if_new(article)

    assert article_id is not None

    saved_article = repository.get_article(article_id)

    assert saved_article["full_text"] == "Complete article content."


def test_save_article_without_full_text(repository):
    """Verify that full text remains NULL when not provided."""

    article = create_article(full_text=None)

    article_id = repository.save_article(article)
    saved_article = repository.get_article(article_id)

    assert saved_article["full_text"] is None
