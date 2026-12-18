# WorldScope AI — System Architecture

## 1. Project Overview

WorldScope AI is a global news intelligence and analysis platform designed to collect, process, analyze, and visualize worldwide news and publicly available information.

The long-term vision combines evidence-based AI analysis, multilingual information processing, event intelligence, geospatial visualization, retrieval-augmented generation (RAG), and multi-agent workflows.

Development follows an incremental approach. The architecture distinguishes implemented capabilities from planned components so that documentation reflects the actual state of the repository.

## 2. Architecture Principles

- Evidence-based and source-attributed analysis.
- Global and multilingual information collection.
- Responsible use of publisher content and public information.
- Geographic representation of verified news events.
- Metadata-first article retention.
- Permission-aware content storage and retrieval.
- Secure and policy-compliant source access.
- Modular and testable services.
- Open-source-first technology selection.
- Local development with future deployment portability.
- Zero initial infrastructure budget.

## 3. Current Implementation Status

### 3.1 News Acquisition Foundation — Implemented

The current ingestion foundation includes:

- YAML-based source and feed configuration.
- News source registry.
- Source access policy validation.
- Robots.txt checking and audit support.
- Shared secure HTTP infrastructure.
- RSS feed collection.
- Generic JSON API ingestion.
- Article metadata extraction.
- Article content extraction.
- Cross-collector article deduplication.
- SQLite-based article persistence.
- Retention permission management.
- Permission-aware article retrieval.
- Integration and unit tests.

RSS and API collection use source access policies and robots authorization where required by source configuration. Collection fails closed when a required robots check is unavailable or denies access.

### 3.2 Current Technology and Dependencies

The project uses Python 3.12.

The dependency configuration declares:

**Core dependency**
- PyYAML.

**Optional development dependencies**
- Pytest.
- Pytest-Cov.
- Ruff.

**Optional ingestion dependencies**
- Scrapy.
- Beautiful Soup.
- HTTPX.
- Feedparser.

**Optional API dependencies**
- FastAPI.
- Uvicorn.
- Pydantic.

These are declared dependencies and optional dependency groups. Their presence in the configuration does not imply that every package is currently integrated into an active application workflow.

SQLite is currently used for article persistence.

## 4. Logical System Architecture

The long-term architecture is organized into the following layers.

### 4.1 Source Configuration and Governance

Responsibilities:

- Maintain approved source definitions.
- Maintain RSS feed and API configurations.
- Validate source access policies.
- Check robots.txt permissions where required.
- Maintain source access audit information.

Current status: Implemented ingestion foundation.

### 4.2 Acquisition Layer

Responsibilities:

- Collect RSS feeds.
- Collect permitted JSON API data.
- Use secure HTTP requests.
- Validate source and feed configuration.
- Extract article metadata and permitted content.

Current status: RSS and generic JSON API collection implemented.

Future work: Scheduling, retries, rate limiting, source health monitoring, and recovery mechanisms.

### 4.3 Processing Layer

Responsibilities:

- Normalize article records.
- Validate publication and collection timestamps.
- Detect duplicate articles.
- Identify language.
- Extract entities and other useful metadata.

Current status: Article extraction and deduplication implemented.

Future work: Advanced normalization, language detection, entity enrichment, and processing pipelines.

### 4.4 Intelligence Layer

Planned responsibilities:

- Classify news into meaningful categories.
- Extract entities, claims, and key facts.
- Generate source-grounded summaries.
- Compare reports from multiple publishers.
- Identify conflicting information.
- Build structured intelligence reports.

Planned technologies and approaches include LangChain, LangGraph, and suitable open-source models.

Current status: Planned.

### 4.5 Event Intelligence Layer

Planned responsibilities:

- Identify reports describing the same real-world event.
- Cluster related articles.
- Track event developments over time.
- Identify relationships between events.
- Maintain event timelines.
- Distinguish confirmed information from allegations and unverified reports.

Current status: Planned.

### 4.6 Geospatial Intelligence Layer

Planned responsibilities:

- Extract geographic entities from reports.
- Resolve locations using appropriate geocoding sources.
- Associate verified locations with events.
- Represent event locations through GeoJSON.
- Display events on an interactive global map.
- Support geographic timelines and event exploration.

Potential technologies include MapLibre, CesiumJS, Deck.gl, and PostGIS.

Current status: Planned. Geographic coordinates must not be invented when source evidence is insufficient.

### 4.7 Retrieval and Evidence Layer

Planned responsibilities:

- Index permitted content and metadata.
- Generate embeddings.
- Support semantic and keyword retrieval.
- Retrieve historical context.
- Provide traceable supporting sources.
- Ground generated answers in retrieved evidence.

Qdrant is a candidate vector database for future evaluation.

Current status: Planned.

### 4.8 Agent Orchestration Layer

Planned responsibilities:

- Coordinate specialized news intelligence agents.
- Execute multi-step research workflows.
- Retrieve and compare evidence.
- Generate structured reports.
- Maintain traceability between conclusions and supporting sources.

LangGraph is the intended primary orchestration approach. CrewAI and AutoGen may be evaluated experimentally.

Current status: Planned.

### 4.9 User Interface and Visualization

Planned responsibilities:

- Global news dashboard.
- Search and filtering.
- Country and region exploration.
- Interactive event maps.
- Event timelines.
- Reports and intelligence summaries.
- Animated charts and motion graphics.

React and TypeScript are candidate frontend technologies.

Current status: Planned.

### 4.10 Multilingual and Voice Intelligence

Planned responsibilities:

- Hindi and English interaction.
- Speech recognition.
- Language detection.
- Translation.
- Text-to-speech.
- Voice-driven news research and exploration.

Additional languages may be introduced incrementally.

Current status: Planned.

## 5. Current News Ingestion Workflow

The implemented ingestion workflow follows this general sequence:

1. Load configured news sources and feeds.
2. Validate source configuration.
3. Validate source access policy.
4. Check robots.txt authorization when required.
5. Fetch RSS or permitted JSON API data through the acquisition layer.
6. Parse and normalize collected records.
7. Extract available article metadata and content.
8. Check for duplicate articles.
9. Apply retention permissions.
10. Persist permitted article data in SQLite.
11. Retrieve stored records through permission-aware repository operations.

The precise processing steps depend on the collector and source configuration.

## 6. Planned End-to-End Intelligence Workflow

The future platform is expected to extend the ingestion foundation through the following workflow:

1. Register approved news sources.
2. Collect permitted news data.
3. Normalize and deduplicate article records.
4. Detect language and classify news.
5. Extract entities, claims, and locations.
6. Identify related reports and events.
7. Retrieve relevant historical context.
8. Compare evidence across publishers.
9. Generate source-backed analysis.
10. Associate verified geographic information with events.
11. Publish structured intelligence through dashboards, maps, reports, and APIs.

These capabilities will be introduced incrementally as their respective development milestones are completed.

## 7. Data Storage and Retention Policy

WorldScope AI follows a metadata-first retention approach.

### 7.1 Article Metadata

The platform may store:

- Article headline.
- Publisher and source identifier.
- Original article URL.
- Publication timestamp.
- Update timestamp, where available.
- Collection timestamp.
- Language, when available.
- Category, when available.
- Event reference, when available.

### 7.2 Article Content

Article excerpts and full article text may only be retained when the applicable permission, license, and source policy allow it.

The existence of full-text storage functionality does not mean that full-text retention is enabled or permitted for every source.

### 7.3 Retention Governance

The ingestion foundation includes:

- Explicit retention permission handling.
- Retention status management.
- Append-only retention permission history.
- Permission-aware article retrieval.

Content must not be retained or exposed beyond the permissions applicable to its source.

## 8. Security, Reliability, and Trust

The architecture follows these principles:

- Validate source configuration before collection.
- Enforce source access policies.
- Respect robots.txt requirements.
- Use secure HTTP infrastructure.
- Validate URLs and redirect behavior.
- Avoid unauthorized collection.
- Preserve original publisher attribution.
- Apply retention permissions before storing or retrieving content.
- Keep collection and processing logic testable.
- Mock external network interactions in automated tests.
- Distinguish facts, allegations, analysis, and forecasts.
- Identify conflicting reports rather than silently resolving them.
- Maintain traceability between generated conclusions and their supporting sources.

Scheduling, retries, rate limiting, source health monitoring, and automated recovery remain planned reliability enhancements.

## 9. Storage and Infrastructure Evolution

### Current

- SQLite for article persistence.
- YAML for source and feed configuration.
- Local Python development environment.

### Planned Evaluation

- PostgreSQL for broader application data.
- PostGIS for geographic queries.
- Qdrant for vector retrieval.
- Redis for caching or coordination where justified.
- RabbitMQ and Celery for distributed background processing where justified.

These technologies are candidates for future implementation, not claims about the current deployed architecture.

## 10. Deployment Strategy

### Current Development

- Windows local development environment.
- Python virtual environment.
- Git and GitHub.
- Automated testing with Pytest.
- Code quality checks with Ruff.

### Future Production Readiness

- Docker-based packaging.
- CI/CD through GitHub Actions.
- Application security controls.
- Monitoring and logging.
- Backup and recovery.
- Performance and reliability testing.
- Deployment evaluation.

AWS remains a possible future deployment target, subject to the zero-cost initial infrastructure constraint. No paid infrastructure should be introduced without explicit approval.

## 11. Quality and Validation

All implementation changes should follow these engineering requirements:

- Maintain modular and understandable code.
- Add unit tests for new functionality.
- Add integration tests for cross-component behavior.
- Mock external network calls in automated tests.
- Preserve existing test coverage.
- Run the complete test suite.
- Run Ruff checks.
- Run Git whitespace and patch validation.
- Review code and documentation before committing changes.

The latest recorded validation for the current Sprint 1 work is 519 passing tests. This count should be refreshed whenever the test suite changes.

## 12. Development Methodology

WorldScope AI follows incremental Agile development.

Each sprint should:

1. Define a clear scope.
2. Identify dependencies and acceptance criteria.
3. Implement small, reviewable changes.
4. Add or update automated tests.
5. Run regression and quality checks.
6. Update technical documentation.
7. Review the completed work before merging.

The Agile roadmap in `docs/AGILE_ROADMAP.md` is the source of truth for sprint sequencing and implementation status.
