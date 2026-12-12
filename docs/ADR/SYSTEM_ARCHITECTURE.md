
# WorldScope AI — System Architecture

## 1. Project Overview

WorldScope AI is a Global News Intelligence and Analysis
Platform designed to collect, process, analyze and visualize
worldwide news and official information.

The platform uses AI, multi-agent workflows, RAG,
geospatial intelligence, motion graphics and multilingual
voice interaction.

## 2. Architecture Principles

- Evidence-based AI analysis.
- Global and multilingual information collection.
- Geographic representation of news events.
- Metadata-first article retention.
- Adaptive news collection scheduling.
- Modular and scalable services.
- Open-source-first technology.
- Local development with AWS-compatible deployment.
- Zero initial cloud infrastructure budget.

## 3. Main System Components

### 3.1 User Interface
- React
- TypeScript
- CesiumJS
- MapLibre
- Deck.gl

### 3.2 Backend
- Python
- FastAPI
- Pydantic

### 3.3 News Acquisition
- Scrapy
- Beautiful Soup
- HTTPX
- RSS parsers
- Permitted news APIs

### 3.4 Processing
- Normalization
- Language detection
- Deduplication
- Entity extraction
- Event clustering

### 3.5 AI Intelligence
- LangGraph
- LangChain
- RAG
- Claim extraction
- Evidence assessment
- Domain analysis

### 3.6 Storage
- PostgreSQL
- PostGIS
- Qdrant
- Redis

### 3.7 Distributed Processing
- RabbitMQ
- Celery

### 3.8 Voice Intelligence
- Speech-to-text
- Language detection
- Translation
- Text-to-speech

### 3.9 Deployment
- GitHub
- Docker
- GitHub Actions
- AWS (future deployment target)

## 4. News Processing Workflow

1. Register approved news sources.
2. Schedule collection adaptively.
3. Collect permitted news metadata.
4. Normalize article records.
5. Identify duplicates.
6. Classify news.
7. Extract entities and claims.
8. Identify related events.
9. Retrieve supporting evidence.
10. Generate source-backed analysis.
11. Identify geographic information.
12. Publish structured event information.

## 5. Data Retention Policy

The default retention policy is metadata-first.

Store:
- Headline
- Publisher
- Original URL
- Publication timestamp
- Update timestamp
- Collection timestamp
- Language
- Category
- Event reference
- Permitted excerpts

Full article text may only be retained where the
relevant permission or license allows it.

## 6. Deployment Strategy

Development:
- Local Windows environment
- Python virtual environment
- Docker
- GitHub

Future deployment:
- AWS-compatible containers
- Optional managed services
- Cloud infrastructure only within approved
  zero-cost constraints

## 7. Quality and Trust

- Preserve source attribution.
- Distinguish facts from allegations.
- Identify conflicting reports.
- Label analysis and forecasts.
- Do not invent geographic coordinates.
- Validate AI-generated factual claims.

## 8. Development Methodology

Agile development with two-week sprint planning.

All changes must be:
- Version controlled.
- Tested.
- Documented.
- Reviewed before merging.
