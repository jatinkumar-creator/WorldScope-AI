
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from worldscope.database.article_models import StoredArticle

DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "worldscope.db"
)


class ArticleRepository:
    """Handles SQLite persistence and retrieval of news articles."""

    def __init__(
        self,
        database_path: Path | str = DEFAULT_DATABASE_PATH,
    ):
        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize_database()

    def _connect(self) -> sqlite3.Connection:
        """Create and return a SQLite database connection."""

        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row

        return connection

    def initialize_database(self) -> None:
        """Create database tables and apply backward-compatible migrations."""

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS articles (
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

            # Add full_text to existing databases if it is missing.
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(articles)"
                ).fetchall()
            }

            if "full_text" not in columns:
                connection.execute(
                    """
                    ALTER TABLE articles
                    ADD COLUMN full_text TEXT
                    """
                )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_articles_source_id
                ON articles(source_id)
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_articles_published_at
                ON articles(published_at_utc)
                """
            )

    @staticmethod
    def _serialize_timestamp(
        value: datetime | None,
    ) -> str | None:
        """Convert a datetime into an ISO-8601 UTC string."""

        if value is None:
            return None

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Timestamp must be timezone-aware."
            )

        return value.astimezone(UTC).isoformat()

    @staticmethod
    def _deserialize_timestamp(
        value: str | None,
    ) -> datetime | None:
        """Convert an ISO-8601 timestamp string into a datetime."""

        if value is None:
            return None

        timestamp = datetime.fromisoformat(value)

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError(
                "Stored timestamp must be timezone-aware."
            )

        return timestamp.astimezone(UTC)

    @staticmethod
    def _validate_article(article: StoredArticle) -> None:
        """Ensure that the supplied object is a StoredArticle."""

        if not isinstance(article, StoredArticle):
            raise TypeError(
                "Article must be a StoredArticle object."
            )

    @staticmethod
    def _validate_article_id(article_id: int) -> None:
        """Validate an article database ID."""

        if (
            not isinstance(article_id, int)
            or isinstance(article_id, bool)
        ):
            raise TypeError(
                "Article ID must be an integer."
            )

        if article_id <= 0:
            raise ValueError(
                "Article ID must be positive."
            )

    @staticmethod
    def _validate_source_id(source_id: str) -> None:
        """Validate a publisher/source ID."""

        if (
            not isinstance(source_id, str)
            or not source_id.strip()
        ):
            raise ValueError(
                "Source ID cannot be empty."
            )

    def save_article(
        self,
        article: StoredArticle,
    ) -> int:
        """Save an article and return its database ID."""

        self._validate_article(article)

        collected_at = (
            article.collected_at_utc
            if article.collected_at_utc is not None
            else datetime.now(UTC)
        )

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO articles (
                    source_id,
                    title,
                    article_url,
                    normalized_url,
                    published_at_utc,
                    author,
                    summary,
                    full_text,
                    collected_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article.source_id,
                    article.title,
                    article.article_url,
                    article.normalized_url,
                    self._serialize_timestamp(
                        article.published_at_utc
                    ),
                    article.author,
                    article.summary,
                    article.full_text,
                    self._serialize_timestamp(collected_at),
                ),
            )

            return cursor.lastrowid

    def save_article_if_new(
        self,
        article: StoredArticle,
    ) -> int | None:
        """Save an article only if its normalized URL is not already stored."""

        self._validate_article(article)

        collected_at = (
            article.collected_at_utc
            if article.collected_at_utc is not None
            else datetime.now(UTC)
        )

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO articles (
                    source_id,
                    title,
                    article_url,
                    normalized_url,
                    published_at_utc,
                    author,
                    summary,
                    full_text,
                    collected_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article.source_id,
                    article.title,
                    article.article_url,
                    article.normalized_url,
                    self._serialize_timestamp(
                        article.published_at_utc
                    ),
                    article.author,
                    article.summary,
                    article.full_text,
                    self._serialize_timestamp(collected_at),
                ),
            )

            if cursor.rowcount == 0:
                return None

            return cursor.lastrowid

    def update_article_full_text(
        self,
        normalized_url: str,
        full_text: str,
    ) -> bool:
        """
        Update only the full text of an existing article.

        Returns:
            True if an article was updated.
            False if no article matched the normalized URL.
        """

        if not isinstance(normalized_url, str):
            raise TypeError(
                "Normalized URL must be a string."
            )

        if not normalized_url.strip():
            raise ValueError(
                "Normalized URL cannot be empty."
            )

        if not isinstance(full_text, str):
            raise TypeError(
                "Full text must be a string."
            )

        if not full_text.strip():
            raise ValueError(
                "Full text cannot be empty."
            )

        with self._connect() as connection:
            cursor = connection.execute(
                """
                UPDATE articles
                SET full_text = ?
                WHERE normalized_url = ?
                """,
                (
                    full_text.strip(),
                    normalized_url.strip(),
                ),
            )

            return cursor.rowcount > 0

    def get_article(
        self,
        article_id: int,
    ) -> dict | None:
        """Retrieve an article using its database ID."""

        self._validate_article_id(article_id)

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM articles
                WHERE id = ?
                """,
                (article_id,),
            ).fetchone()

            return dict(row) if row is not None else None

    def get_articles_by_source(
        self,
        source_id: str,
    ) -> list[dict]:
        """Retrieve all articles belonging to a source."""

        self._validate_source_id(source_id)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM articles
                WHERE source_id = ?
                ORDER BY collected_at_utc DESC
                """,
                (source_id.strip(),),
            ).fetchall()

            return [
                dict(row)
                for row in rows
            ]

    def get_article_count(self) -> int:
        """Return the total number of stored articles."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS article_count
                FROM articles
                """
            ).fetchone()

            return row["article_count"]
