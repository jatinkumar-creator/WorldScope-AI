# WorldScope AI — Agile Development Roadmap

## 1. Development Approach

- **Methodology:** Agile development with Scrum-inspired sprint planning.
- **Planning baseline:** Two weeks per sprint; actual duration depends on scope and available time.
- **Version control:** Git and GitHub.
- **Language:** Python 3.12.
- **Testing:** Pytest.
- **Code quality:** Ruff.
- **Development strategy:** Incremental, modular, security-first, and open-source-first.
- **Initial infrastructure budget:** ₹0.

### Progress Status

- **Complete:** Implementation and validation are complete.
- **In Progress:** Work has started but is not yet closed.
- **Planned:** Not yet implemented.
- **Review Pending:** Implementation exists but requires final review or documentation before closure.

---

## 2. Phase 1 — Secure News Ingestion Foundation

### Sprint 0 — Project Foundation

**Status: Complete**

- GitHub repository and version control.
- Initial project directory structure.
- Python virtual environment.
- Project configuration and packaging.
- Initial test infrastructure.
- Architecture documentation.
- Agile roadmap.

### Sprint 1 — Secure News Ingestion

**Status: Review Pending**

The initial ingestion foundation has been implemented and validated.

#### Implemented capabilities

- YAML-based news source configuration.
- Source registry and feed registry.
- Source configuration validation.
- Publisher and feed approval controls.
- Source access policy validation.
- Robots.txt checking and audit history.
- Secure HTTP infrastructure.
- RSS feed collection.
- Generic JSON API ingestion.
- API endpoint configuration and response parsing.
- RSS and API collector integration.
- Article metadata extraction.
- Article content extraction.
- Article URL normalization and deduplication.
- SQLite article persistence.
- Article repository and database migration.
- Append-only content-retention permission history.
- Permission-aware metadata and excerpt persistence.
- Permission-aware full-text retrieval and persistence.
- Integration tests for shared RSS/API deduplication.
- Unit and integration test coverage.

#### Sprint 1 closure activities

- Final production-code review.
- Review of integration and regression tests.
- Update README, roadmap, and architecture documentation.
- Verify all quality checks.
- Record sprint review and closure.

**Important:** Adaptive scheduling, automated retries, rate limiting, and source-health monitoring are not considered completed Sprint 1 capabilities. They are planned for Sprint 2.

---

## 3. Phase 2 — Collection Reliability and Data Intelligence

### Sprint 2 — Collection Reliability

**Status: Planned**

- Scheduled news collection.
- Configurable collection intervals.
- Adaptive scheduling strategy.
- Retry policies and exponential backoff.
- Rate limiting and request coordination.
- Source availability and health monitoring.
- Failure tracking and recovery.
- Collection execution history.
- Structured operational logging.

### Sprint 3 — Article Normalization and Enrichment

**Status: Planned**

- Standardized article data model.
- Publication and update timestamp normalization.
- Language detection.
- Advanced duplicate detection.
- Publisher and source metadata enrichment.
- Entity extraction foundation.
- Data quality validation.
- Normalized storage and retrieval interfaces.

### Sprint 4 — AI News Classification and Analysis

**Status: Planned**

- News category classification.
- Topic and domain classification.
- Named Entity Recognition (NER).
- AI-assisted article summarization.
- Multilingual text-processing foundation.
- Claim and key-information extraction.
- Structured analysis output.
- Evaluation of model quality and factual consistency.

---

## 4. Phase 3 — Event and Geospatial Intelligence

### Sprint 5 — Event Intelligence

**Status: Planned**

- Related-article clustering.
- Event identification and grouping.
- Cross-publisher event correlation.
- Event timelines.
- Entity and event relationships.
- Conflicting-report identification.
- Evidence and source attribution.
- Event-level database models.

### Sprint 6 — Geospatial Intelligence

**Status: Planned**

- Geographic entity extraction.
- Location resolution and geocoding.
- Coordinate validation.
- Country, region, and city identification.
- Event-to-location relationships.
- GeoJSON output.
- Interactive global event map.
- Map-based event filtering and exploration.
- Planned technology evaluation: MapLibre, CesiumJS, Deck.gl, and PostGIS.

Geographic coordinates must be validated and traceable to evidence. The system must not invent event locations.

### Sprint 7 — Motion Graphics and Visual Intelligence

**Status: Planned**

- Animated event timelines.
- Geographic event animations.
- Country and regional comparisons.
- Dynamic charts and statistical visualizations.
- Event progression visualizations.
- Map-based motion graphics.
- Visual reporting and presentation exports.

---

## 5. Phase 4 — Evidence Retrieval and Multi-Agent Intelligence

### Sprint 8 — Retrieval-Augmented Generation (RAG)

**Status: Planned**

- Document and article chunking.
- Embedding generation.
- Vector indexing.
- Semantic retrieval.
- Evidence-grounded question answering.
- Historical context retrieval.
- Source-linked citations.
- Retrieval quality evaluation.
- Planned technology evaluation: Qdrant and open-source embedding models.

### Sprint 9 — Multi-Agent Intelligence

**Status: Planned**

- LangGraph workflow foundation.
- News research agent.
- Event analysis agent.
- Geospatial intelligence agent.
- Evidence verification workflow.
- Source comparison and conflict analysis.
- Structured intelligence report generation.
- Agent orchestration and workflow tracing.
- Evaluation of agent reliability and hallucination risks.

CrewAI and AutoGen may be evaluated experimentally, but the primary orchestration architecture will remain controlled and modular.

---

## 6. Phase 5 — Application and Multilingual Interaction

### Sprint 10 — User Interface and Intelligence Dashboard

**Status: Planned**

- Web application foundation.
- News and event dashboard.
- Global event map integration.
- Search and filtering.
- Country and category views.
- Event detail pages.
- Evidence and source exploration.
- Intelligence reports.
- User preferences and accessibility.
- Backend API integration.

Planned frontend technologies include React and TypeScript, with map visualization technologies selected according to requirements.

### Sprint 11 — Multilingual and Voice Intelligence

**Status: Planned**

- Hindi and English interaction.
- Speech-to-text.
- Voice-command interface.
- Language detection.
- Translation.
- Text-to-speech.
- Voice-driven news search.
- Voice-driven event exploration.
- Evaluation of multilingual speech tools, including suitable open-source options.

Additional languages may be introduced incrementally.

---

## 7. Phase 6 — Production Readiness

### Production Engineering and Deployment

**Status: Planned**

- Docker-based application packaging.
- GitHub Actions CI/CD.
- Application security review.
- Authentication and authorization.
- API security and input validation.
- Performance and load testing.
- Monitoring and observability.
- Backup and recovery.
- Database maintenance and migration strategy.
- Background processing and distributed task execution.
- Evaluation of RabbitMQ, Celery, and Redis where justified.
- Deployment architecture and infrastructure evaluation.
- AWS-compatible deployment planning within the approved budget constraints.

Cloud deployment must not introduce paid infrastructure without explicit budget approval.

---

## 8. Architecture and Engineering Principles

1. Evidence-first intelligence: preserve source attribution and traceability.
2. Responsible collection: respect publisher permissions, licensing, access policies, and robots.txt.
3. Permission-aware retention: retain full text or excerpts only where explicitly permitted.
4. Metadata-first default: metadata is the default retention approach.
5. Security by design: validate URLs, control redirects, and use secure network access.
6. Modular architecture: keep ingestion, processing, intelligence, storage, and presentation components independently testable.
7. Open-source first: prioritize free and open-source tools.
8. Reproducible engineering: maintain tests, documentation, and version-controlled changes.
9. Human accountability: distinguish reported facts, allegations, analysis, and forecasts.
10. Geospatial integrity: never fabricate coordinates or claim unsupported location certainty.

---

## 9. Sprint Completion Criteria

A sprint is considered complete only when:

- Its planned implementation is delivered.
- Relevant unit and integration tests pass.
- Existing regression tests remain intact.
- Ruff checks pass.
- `git diff --check` passes.
- Security and permission requirements are reviewed.
- Documentation reflects the actual implementation.
- Changes are reviewed before merging or pushing.

---

## 10. Current Project Position

WorldScope AI has established its initial secure ingestion foundation, including RSS and JSON API collection, source access governance, robots.txt checks, article extraction, deduplication, SQLite persistence, and permission-aware retention.

The latest recorded full test run passed **519 tests**.

The immediate priority is to finish the Sprint 1 documentation and final review. The next engineering milestone is Sprint 2: collection reliability and scheduling.

The project will progress incrementally, with each layer validated before the next major capability is introduced.
