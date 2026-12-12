
from worldscope.ingestion.models import NewsSource


class SourceRegistry:
    """Manages registered news sources."""

    def __init__(self):
        self._sources: dict[str, NewsSource] = {}

    def add_source(self, source: NewsSource) -> None:
        """Register a new news source."""

        if source.source_id in self._sources:
            raise ValueError(
                f"Source '{source.source_id}' already exists."
            )

        self._sources[source.source_id] = source

    def get_source(self, source_id: str) -> NewsSource:
        """Retrieve a source by its ID."""

        if source_id not in self._sources:
            raise KeyError(
                f"Source '{source_id}' was not found."
            )

        return self._sources[source_id]

    def list_sources(self) -> list[NewsSource]:
        """Return all registered sources."""

        return list(self._sources.values())

    def list_enabled_sources(self) -> list[NewsSource]:
        """Return only approved and enabled sources."""

        return [
            source
            for source in self._sources.values()
            if source.enabled
            and source.permission_status == "approved"
        ]

    def remove_source(self, source_id: str) -> None:
        """Remove a registered source."""

        if source_id not in self._sources:
            raise KeyError(
                f"Source '{source_id}' was not found."
            )

        del self._sources[source_id]

    def count(self) -> int:
        """Return the number of registered sources."""

        return len(self._sources)
    
    def add_sources(self, sources: list[NewsSource]) -> None:
        """Register multiple sources atomically."""

        pending_sources = {}

        for source in sources:
            if not isinstance(source, NewsSource):
                raise TypeError("Every item must be a NewsSource.")

            source_id = source.source_id

            if source_id in self._sources or source_id in pending_sources:
                raise ValueError(
                    f"Source '{source_id}' already exists."
                )

            pending_sources[source_id] = source

        self._sources.update(pending_sources)
