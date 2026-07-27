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
