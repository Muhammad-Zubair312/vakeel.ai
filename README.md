<<<<<<< HEAD
# Vakeel.ai - AI Legal Research Assistant

Vakeel.ai is an Agentic AI-powered legal research assistant designed specifically for immigration attorneys. Unlike standard LLM wrappers, Vakeel.ai uses a multi-agent workflow (LangGraph) backed by a robust Retrieval-Augmented Generation (RAG) pipeline to provide accurate, cited, and hallucination-free legal research.

## 🚀 Core AI Engineering Concepts Applied

This project moves beyond basic prompt engineering to demonstrate production-grade AI engineering, specifically implementing:

- **Harness Engineering over Prompt Engineering:** Orchestrates a multi-agent state machine (LangGraph) with a Planner, Retriever, and Validator, rather than relying on a single monolithic prompt.
- **Context Engineering:** Uses a dynamic **Context Graph** (Neo4j) to build structured, relational context for the LLM, moving away from simply stuffing long text into a prompt context window.
- **Structured Output & Repair Loops:** Enforces strict JSON schemas using Pydantic in the Validator node, complete with automatic repair loops (`_MAX_REPAIR_ATTEMPTS`) to gracefully handle malformed JSON from the LLM.
- **Agent Guardrails & Budgets:** Implements strict loop budgets, tool-call budgets, and token budgets to prevent runaway agents and infinite loops, ensuring deterministic termination conditions.
- **RAG Architecture & Freshness:** Queries ChromaDB for semantic search and traverses the Neo4j Knowledge Graph to ensure cited case law has not been overturned or superseded (staleness/freshness checking).
- **LLM Observability:** Treats observability as a first-class discipline, integrating Langfuse to track traces, spans, tokens, latency, and tool execution across the agentic workflow.
- **Multi-Tenant Isolation:** Safely segregates graph data using `firm_id`, `user_id`, and `session_id` to prevent cross-user context contamination.
- **Production Failure Modes:** Specifically engineered to handle hallucinated tool calls, out-of-scope requests (returning 0% confidence), and API rate limits with exponential backoff.

## 🛠️ Tech Stack

### Frontend
- **Framework:** Next.js (React)
- **Styling:** Tailwind CSS
- **State Management:** Zustand
- **Visualization:** D3 / Interactive Knowledge Graphs

### Backend
- **Framework:** FastAPI (Python)
- **Agent Orchestration:** LangGraph / LangChain
- **LLM Provider:** DeepSeek API
- **Background Tasks:** Celery + Redis

### Infrastructure & Data
- **Vector Database:** ChromaDB
- **Knowledge Graph:** Neo4j
- **Relational Database:** PostgreSQL
- **Containerization:** Docker & Docker Compose

## 🏃‍♂️ Getting Started

### Prerequisites
- Docker and Docker Compose installed.
- DeepSeek API key configured in `vakeel-backend/.env`.

### Installation

1. Clone the repository and navigate to the project root.
2. Start the entire infrastructure using Docker Compose:
   ```bash
   docker compose up -d
   ```
3. The services will be available at:
   - **Frontend:** http://localhost:3000
   - **Backend API:** http://localhost:8000
   - **Neo4j Browser:** http://localhost:7474

## 🛡️ Architecture & Guardrails

Vakeel.ai is built for enterprise legal environments where accuracy is paramount. 
- **Tool Budgets:** The agent operates within strict tool-call and token budgets to prevent infinite loops.
- **Integrity Penalties:** If the Knowledge Graph detects a retrieved case is overturned, the validator automatically penalizes the model's confidence score and warns the user.
- **Deterministic Routing:** Uses deterministic sub-task routing rather than purely stochastic function calling to ensure reliability across complex legal domains.
=======
⚖️ Vakeel.ai

Vakeel.ai is a comprehensive, full-stack legal technology platform designed to enhance legal research through AI-powered agents, contextual knowledge graphs, intelligent document ingestion, citation management, and real-time research workflows.

The platform consists of a modular Python backend and a modern Next.js frontend, supported by production-ready infrastructure, observability, monitoring, automated testing, and CI/CD pipelines.

✨ Key Capabilities
🤖 AI-Powered Legal Research

The platform uses modular AI agents to support complex legal research workflows, including:

LLM-powered reasoning
Research planning and orchestration
Intelligent document retrieval
Agent runtime execution
Tool integration
State management
Guardrails and validation
LLM tracing and observability
📚 Legal Document Ingestion

The ingestion pipeline processes legal data through:

Document extraction
Text parsing
Intelligent chunking
Embedding generation
CourtListener integration
Relationship building
Pipeline orchestration
🧠 Context Graph

Vakeel.ai uses a context graph architecture to represent relationships between legal information, including:

Cases
Citations
Legal entities
Research context
Related documents
Connected legal concepts

This enables more structured and context-aware legal research.

🔎 Legal Research Workspace

The platform provides an interactive research experience with:

AI-assisted research
Citation management
Research history
Streaming responses
Context graph visualization
WebSocket-powered real-time updates
Export functionality
📊 Observability & Monitoring

The platform includes production-grade observability through:

Langfuse integration
Structured logging
Prometheus metrics
Custom alerting rules
Uptime monitoring
Performance dashboards
🚀 Production-Ready Infrastructure

The system includes:

Docker containerization
Docker Compose environments
Nginx configuration
Firewall configuration
Automated CI/CD pipelines
Load testing with k6
Production deployment workflows
🏗️ System Architecture
                         ┌──────────────────────┐
                         │      User / Lawyer    │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │   Next.js Frontend   │
                         │                      │
                         │ • Research UI        │
                         │ • Citations          │
                         │ • Context Graph      │
                         │ • Dashboard           │
                         └──────────┬───────────┘
                                    │
                         REST API / WebSockets
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │    Python Backend    │
                         │                      │
                         │ • AI Agents          │
                         │ • Research Engine    │
                         │ • API Layer          │
                         │ • Authentication     │
                         └──────────┬───────────┘
                                    │
                 ┌──────────────────┼──────────────────┐
                 ▼                  ▼                  ▼
          ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
          │ AI Agents   │   │ Context     │   │ Ingestion   │
          │ & LLMs      │   │ Graph       │   │ Pipeline    │
          └─────────────┘   └─────────────┘   └─────────────┘
                 │                  │                  │
                 └──────────────────┼──────────────────┘
                                    ▼
                         ┌──────────────────────┐
                         │   Observability      │
                         │ Langfuse + Prometheus│
                         └──────────────────────┘
📁 Repository Structure
vakeel.ai/
│
├── vakeel-backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── guardrails/       # AI safety and validation
│   │   │   ├── llm/              # LLM clients and integrations
│   │   │   ├── orchestrators/    # Agent workflow orchestration
│   │   │   ├── planners/         # Research planning
│   │   │   ├── retrievers/       # Information retrieval
│   │   │   ├── runtime/          # Agent execution engine
│   │   │   ├── state/             # Agent state management
│   │   │   ├── tools/             # Agent tools
│   │   │   ├── tracing/           # Agent tracing
│   │   │   └── validators/        # Output validation
│   │   │
│   │   ├── api/
│   │   │   ├── auth/              # Authentication endpoints
│   │   │   ├── billing/           # Billing endpoints
│   │   │   ├── citations/         # Citation management
│   │   │   ├── history/            # Research history
│   │   │   ├── research/           # Research APIs
│   │   │   ├── common/             # Shared API utilities
│   │   │   └── websocket/          # Real-time communication
│   │   │
│   │   ├── ingestion/
│   │   │   ├── chunkers/           # Text chunking
│   │   │   ├── courtlistener/      # CourtListener integration
│   │   │   ├── embeddings/         # Embedding generation
│   │   │   ├── extractors/         # Document extraction
│   │   │   ├── parsers/            # Document parsing
│   │   │   ├── pipelines/          # Ingestion workflows
│   │   │   └── relationships/      # Relationship construction
│   │   │
│   │   ├── graph/
│   │   │   ├── context_graph/       # Context graph implementation
│   │   │   ├── schemas/              # Graph data schemas
│   │   │   └── serializers/          # Graph serialization
│   │   │
│   │   ├── observability/
│   │   │   ├── langfuse/             # LLM observability
│   │   │   ├── logging/              # Logging configuration
│   │   │   └── metrics/              # Prometheus metrics
│   │   │
│   │   ├── evals/                    # Evaluation suites
│   │   └── ...
│   │
│   ├── alembic/
│   │   └── versions/                 # Database migrations
│   │
│   ├── db-init/                      # Database initialization
│   └── tests/                        # Unit and integration tests
│
├── vakeel-frontend/
│   ├── app/
│   │   ├── (auth)/
│   │   │   ├── login/
│   │   │   └── signup/
│   │   │
│   │   ├── (dashboard)/
│   │   │   ├── citations/
│   │   │   ├── history/
│   │   │   ├── research/
│   │   │   └── settings/
│   │   │
│   │   └── (marketing)/
│   │       └── docs/
│   │
│   ├── components/
│   │   ├── auth/
│   │   ├── citations/
│   │   ├── graph/
│   │   ├── history/
│   │   ├── layout/
│   │   ├── marketing/
│   │   ├── providers/
│   │   ├── research/
│   │   ├── settings/
│   │   ├── shared/
│   │   └── ui/
│   │
│   ├── hooks/
│   │   ├── useContextGraph.ts
│   │   ├── useKeyboard.ts
│   │   ├── useResearch.ts
│   │   ├── useStream.ts
│   │   └── useToast.ts
│   │
│   └── lib/
│       ├── api/
│       ├── auth/
│       ├── exports/
│       ├── mock-data/
│       └── stores/
│
├── docs/
│   ├── alerting/
│   ├── uptime/
│   └── langfuse/
│
├── infra/
│   └── firewall/                    # Infrastructure security scripts
│
├── monitoring/
│   ├── prometheus.yml               # Prometheus configuration
│   └── alerting-rules.yml           # Monitoring alerts
│
├── k6/
│   └── load-test.js                 # Performance testing
│
├── nginx/                           # Nginx configuration
│
├── .github/
│   └── workflows/
│       ├── ci.yml                   # Continuous integration
│       └── deploy.yml               # Deployment automation
│
├── docker-compose.yml               # Development environment
└── docker-compose.prod.yml           # Production environment
🛠️ Technology Stack
Backend
Python
AI Agent Architecture
LLM Integrations
REST APIs
WebSockets
Alembic Database Migrations
Automated Testing
AI & Research
LLM-powered agents
Agent orchestration
Research planning
Retrieval pipelines
Context graphs
Embeddings
Guardrails
Validators
Langfuse tracing
Frontend
Next.js
React
Next.js App Router
TypeScript
Real-time streaming
WebSocket communication
Modular component architecture
Observability
Langfuse
Prometheus
Custom metrics
Alerting rules
Structured logging
Uptime monitoring
Infrastructure
Docker
Docker Compose
Nginx
GitHub Actions
k6
Firewall configuration
Production deployment automation
🚀 Development & Deployment

The project supports separate development and production environments through Docker Compose.

Development
docker compose up
Production
docker compose -f docker-compose.prod.yml up -d

The CI/CD pipeline automatically handles:

Code validation
Automated testing
Build processes
Deployment workflows
📊 Monitoring & Performance

The platform includes a dedicated monitoring stack for maintaining system reliability and performance.

Prometheus

Used for:

Application metrics
Infrastructure metrics
Performance monitoring
Alert evaluation
Langfuse

Used for:

LLM request tracing
Agent execution monitoring
Prompt observability
AI workflow debugging
k6

Used for:

Load testing
Performance benchmarking
API stress testing
Capacity evaluation
🧪 Testing

The backend includes multiple testing layers:

Unit tests
Integration tests
Evaluation suites
AI agent evaluations
Load testing with k6

Testing is integrated into the CI/CD workflow to help maintain application quality and reliability.

🔐 Security

The platform includes infrastructure and application-level security measures such as:

Authentication workflows
Firewall configurations
Protected API routes
Environment-based secrets
Production reverse proxy configuration
Automated CI/CD controls
Monitoring and alerting
🎯 Project Vision

Vakeel.ai aims to make legal research more intelligent, structured, and efficient by combining:

AI-powered reasoning
Context-aware retrieval
Legal document ingestion
Citation intelligence
Knowledge graph relationships
Real-time research workflows
Production-grade observability

The result is a modern legal technology platform designed to help legal professionals spend less time searching through information and more time understanding and applying it.

📄 Documentation

Additional documentation is available in the docs/ directory, covering:

Alerting
Uptime monitoring
Langfuse dashboards
Operational workflows
Infrastructure configuration
👨‍💻 Engineering Principles

The platform is built around the following principles:

Modular architecture — independent, maintainable system components
AI reliability — guardrails, validation, and observability
Production readiness — monitoring, testing, and automated deployment
Scalability — containerized services and modular infrastructure
Developer experience — clear separation between backend, frontend, infrastructure, and operations

Vakeel.ai — Building intelligent infrastructure for the future of legal research.
>>>>>>> b5f403fbc5ea3d8fd87fbb57f34b0ab2b4a95076
