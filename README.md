# WorldScope AI

**Global News Intelligence & Analysis Platform powered by AI**

WorldScope AI is a project developed with an open-source-first approach, designed to build a global news intelligence platform that collects information from permitted sources, processes news data, identifies related events, and delivers evidence-based analysis with geographic context.

The long-term vision includes multilingual news intelligence, interactive global event visualization, retrieval-augmented generation (RAG), and AI-powered analytical workflows.

> **Development status:** Active development — Sprint 1 (Secure News Ingestion Foundation).

## Project Vision

WorldScope AI aims to make global information easier to explore and understand through:

- Global news collection from approved RSS feeds and permitted APIs.
- Reliable article processing, normalization, and deduplication.
- AI-powered news classification, entity extraction, and summarization.
- Event detection and cross-source intelligence.
- Geographic visualization of global events.
- Source-backed research and evidence retrieval.
- Multilingual interaction, including Hindi and English.

These are project goals; features are being developed incrementally.

## Current Implementation

### Sprint 1 — Secure News Ingestion Foundation

Implemented capabilities include:

- Configurable news source registry.
- YAML-based source configuration.
- Source access policy validation.
- Robots.txt authorization checks.
- Secure HTTP infrastructure.
- RSS feed collection.
- Permitted JSON API ingestion.
- Article metadata extraction and content processing.
- Article deduplication.
- SQLite-based article persistence.
- Permission-aware article retention and retrieval.
- Integration testing across RSS and API collection workflows.

**Validation:** The current reported test suite passes 519 tests. This reflects the development state at the time of the latest validation.

## Architecture

The project follows a modular architecture:

1. **Source Management** — Register and configure approved news sources.
2. **Access Governance** — Validate source policies and robots.txt permissions.
3. **News Acquisition** — Collect permitted RSS and API content.
4. **Article Processing** — Extract, normalize, and deduplicate records.
5. **Storage and Retention** — Persist article data under configured retention permissions.
6. **Intelligence Layer** — Planned AI analysis, event detection, and evidence retrieval.
7. **Geospatial Layer** — Planned global event mapping and geographic analysis.
8. **Application Layer** — Planned dashboards, search, reporting, and multilingual interaction.

See [System Architecture](docs/ADR/SYSTEM_ARCHITECTURE.md) for details.

### Technology Stack

## Core dependencies and technologies

- Python 3.12
- PyYAML
- SQLite
- Git and GitHub

### Optional dependencies declared in `pyproject.toml`

- **Ingestion:** Scrapy, BeautifulSoup, HTTPX, Feedparser
- **API:** FastAPI, Uvicorn, Pydantic
- **Development and testing:** Pytest, Pytest-Cov, Ruff

The optional dependencies are declared for specific development capabilities; not all are necessarily integrated into active workflows.

### Planned technologies

- FastAPI
- LangChain and LangGraph
- Retrieval-Augmented Generation (RAG)
- Qdrant
- PostgreSQL and PostGIS
- React and TypeScript
- CesiumJS / MapLibre
- Docker and GitHub Actions

Planned technologies are not necessarily integrated into the current application.

## Repository Structure

```text
WorldScope-AI/
├── config/          # Source and application configuration
├── data/            # Local development data
├── deployment/      # Deployment-related resources
├── docker/          # Docker resources
├── docs/            # Project documentation
│   └── ADR/         # Architecture decision records
├── evaluation/      # Evaluation resources
├── frontend/        # Frontend development
├── notebooks/       # Experiments and notebooks
├── scripts/         # Utility scripts
├── src/             # Application source code
├── tests/           # Unit and integration tests
├── pyproject.toml   # Project and dependency configuration
└── README.md
```

## Getting Started

### Prerequisites

- Windows, Linux, or macOS
- Python 3.12
- Git

### 1. Clone the repository

```bash
git clone https://github.com/jatinkumar-creator/WorldScope-AI.git
cd WorldScope-AI
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

Install the project with development and ingestion dependencies:

```bash
python -m pip install -e ".[dev,ingestion]"
```

### 4. Run tests

```bash
python -m pytest -v
```

### 5. Run code quality checks

```bash
python -m ruff check .
```

## Development Roadmap

Development is organized into incremental sprints.

| Sprint | Focus |
|---|---|
| Sprint 1 | Secure news ingestion foundation |
| Sprint 2 | Scheduling, retries, rate limiting, and source health |
| Sprint 3 | Normalization and article enrichment |
| Sprint 4 | AI classification, NER, and summarization |
| Sprint 5 | Event detection and clustering |
| Sprint 6 | Geospatial intelligence |
| Sprint 7 | Motion graphics and visual intelligence |
| Sprint 8 | RAG and evidence retrieval |
| Sprint 9 | Multi-agent intelligence |
| Sprint 10 | Dashboard, search, and reports |
| Sprint 11 | Multilingual and voice intelligence |
| Phase 6 | Production readiness |

See [Agile Roadmap](docs/AGILE_ROADMAP.md).

## Development Principles

- Open-source-first development.
- Zero initial infrastructure budget.
- Respect for publisher permissions, licensing, and access policies.
- Source attribution and evidence traceability.
- Privacy-conscious data handling.
- Modular architecture and test-driven development.
- No unsupported claims presented as verified facts.

## Project Status

WorldScope AI is under active development. The current priority is completing and reviewing the secure ingestion foundation before progressing to advanced AI intelligence features.

## License

A project license has not yet been declared. Until a license is added, do not assume that the repository is licensed for unrestricted reuse.
