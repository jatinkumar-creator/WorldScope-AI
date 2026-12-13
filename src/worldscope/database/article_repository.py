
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
    """Stores and retrieves article metadata using SQLite."""

    def __init__(
        self,
        database_path: str | Path = DEFAULT_DATABASE_PATH,
    ):
        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize_database()

    def _connect(self) -> sqlite3.Connection:
        """Create a connection to the SQLite database."""

        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row

        return connection

    def initialize_database(self) -> None:
        """Create the articles table and indexes if necessary."""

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

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_articles_source_id
                ON articles(source_id)
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                idx_articles_published_at
                ON articles(published_at_utc)
                """
            )

    def save_article(self, article: StoredArticle) -> int:
        """Save an article and return its database ID."""

        if not isinstance(article, StoredArticle):
            raise TypeError(
                "article must be a StoredArticle instance."
            )

        collected_at = (
            article.collected_at_utc or datetime.now(UTC)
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
                    collected_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    article.source_id,
                    article.title,
                    article.article_url,
                    article.normalized_url,
                    (
                        article.published_at_utc.isoformat()
                        if article.published_at_utc
                        else None
                    ),
                    article.author,
                    article.summary,
                    collected_at.isoformat(),
                ),
            )

            return cursor.lastrowid

    def save_article_if_new(
        self,
        article: StoredArticle,
    ) -> int | None:
        """
        Save an article only if its normalized URL is new.

        Returns:
            Database ID if inserted.
            None if the normalized URL already exists.
        """

        if not isinstance(article, StoredArticle):
            raise TypeError(
                "article must be a StoredArticle instance."
            )

        collected_at = (
            article.collected_at_utc or datetime.now(UTC)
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
                    collected_at_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(normalized_url) DO NOTHING
                """,
                (
                    article.source_id,
                    article.title,
                    article.article_url,
                    article.normalized_url,
                    (
                        article.published_at_utc.isoformat()
                        if article.published_at_utc
                        else None
                    ),
                    article.author,
                    article.summary,
                    collected_at.isoformat(),
                ),
            )

            if cursor.rowcount == 0:
                return None

            return cursor.lastrowid

    def get_article(self, article_id: int) -> dict | None:
        """Retrieve one article using its database ID."""

        if (
            not isinstance(article_id, int)
            or isinstance(article_id, bool)
        ):
            raise TypeError("Article ID must be an integer.")

        if article_id <= 0:
            raise ValueError("Article ID must be positive.")

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM articles
                WHERE id = ?
                """,
                (article_id,),
            ).fetchone()

            return dict(row) if row else None

    def get_articles_by_source(
        self,
        source_id: str,
    ) -> list[dict]:
        """Retrieve article history for a news source."""

        if (
            not isinstance(source_id, str)
            or not source_id.strip()
        ):
            raise ValueError("Source ID cannot be empty.")

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM articles
                WHERE source_id = ?
                ORDER BY collected_at_utc DESC, id DESC
                """,
                (source_id.strip(),),
            ).fetchall()

            return [dict(row) for row in rows]

    def get_article_count(self) -> int:
        """Return the total number of stored articles."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM articles
                """
            ).fetchone()

            return row["total"]
