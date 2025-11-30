# 🚀 Semantic Cache Agent

> **Intelligent document Q&A agent that reduces LLM costs using semantic caching**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.6+-purple.svg)](https://langchain-ai.github.io/langgraph/)
[![Redis](https://img.shields.io/badge/Redis-Vector_DB-red.svg)](https://redis.io/)

---

## 🎯 The Problem

Every time you ask an LLM a question about your documentation, you pay:
- **⏱️ 3-5 seconds of latency** waiting for the response
- **💸 ~$0.01 per query** in API costs
- **🔄 Repeated work** when users ask the same thing in different words

**Example:**
- User 1 asks: *"What are the API rate limits?"*
- User 2 asks: *"Tell me about API rate limiting"*
- User 3 asks: *"How many requests can I make per minute?"*

Traditional RAG systems treat these as **3 separate queries**, making 3 LLM calls and charging you 3 times.

---

## ✨ The Solution

This agent uses **semantic caching** to detect that these questions are asking the same thing:

| Query | Cache Status | Latency | Cost | LLM Calls |
|-------|--------------|---------|------|-----------|
| *"What are the API rate limits?"* | ❌ MISS | 3-5s | $0.01 | 3-4 |
| *"Tell me about API rate limiting"* | ✅ **HIT** | 1-2s | **$0.001** | 0-1 |
| *"How many requests per minute?"* | ✅ **HIT** | 1-2s | **$0.001** | 0-1 |

**Result:** 95% cost reduction + 60% faster responses on cached queries.

---

## 🧠 How It Works

The agent uses a **5-step workflow** orchestrated by LangGraph:

```mermaid
graph TD
    User([👤 Usuario]) -->|Query| Decompose[🧠 decompose_query_node]
    
    subgraph "Agentic Workflow (app/agent)"
        Decompose -->|Sub-preguntas| CheckCache{🔍 check_cache_node}
        
        CheckCache -->|Hit ✅| Synthesize[🔗 synthesize_response_node]
        CheckCache -->|Miss ❌| Research[🔬 research_node]
        
        subgraph "Research Loop"
            Research -->|Vector Search| Tools[(📚 Knowledge Base)]
            Research -->|Respuesta Preliminar| Evaluate{⚖️ evaluate_quality_node}
            
            Evaluate -->|Score < 0.7| Research
            Evaluate -->|Score >= 0.7| Synthesize
        end
    end
    
    Synthesize -->|Respuesta Final| User
    
    style User fill:#f9f,stroke:#333,stroke-width:2px
    style CheckCache fill:#ff9,stroke:#333,stroke-width:2px
    style Evaluate fill:#ff9,stroke:#333,stroke-width:2px
```
### 🔄 Data Flow (Cache vs Research)

```mermaid
sequenceDiagram
    participant U as 👤 User
    participant A as 🐍 Agent Node
    participant C as 🔴 Cache Service
    participant KB as 📚 Knowledge Base
    participant L as ☁️ LLM (GPT-4o)

    U->>A: "Qué es Redis?" (Query)
    
    rect rgb(240, 248, 255)
        Note over A,C: 1. Fast Path (Caché)
        A->>A: Decompose Query (GPT-4.1)
        A->>C: check_cache(sub_questions)
        
        alt Cache Hit (Similitud > 85%)
            C-->>A: Retorna Respuesta Guardada
            A-->>U: Respuesta Inmediata ⚡
        else Cache Miss
            C-->>A: Miss
        end
    end
    
    rect rgb(255, 240, 245)
        Note over A,L: 2. Slow Path (Razonamiento)
        loop Research Loop
            A->>KB: search_knowledge_base(query)
            KB-->>A: Chunks Relevantes (RAG)
            A->>L: Research & Answer (GPT-4.1-mini)
            A->>L: Evaluate Quality
        end
        
        A->>L: Synthesize Final Answer
        L-->>A: Respuesta Generada
        
        A->>C: store(Query, Respuesta) 💾
        A-->>U: Respuesta Final 🐢
    end
```

### Step-by-Step:

1. **🔍 Decompose Query**: Break complex questions into focused sub-questions
   - Input: *"What are the API limits and authentication methods?"*
   - Output: [`"What are API limits?"`, `"What are authentication methods?"`]

2. **🎯 Check Semantic Cache**: Search Redis for similar questions using vector embeddings
   - Converts question to embedding vector (768 dimensions)
   - Finds cached answers with similarity > 85%
   - **If HIT**: Skip to step 5 ⚡

3. **📚 Research** (if cache miss): Query the knowledge base
   - Vector search in Redis using embeddings
   - Retrieves top-k relevant document chunks

4. **✅ Evaluate Quality**: Validate the answer meets requirements
   - Checks completeness and accuracy
   - Re-researches if quality is low

5. **📝 Synthesize Response**: Combine sub-answers into coherent final response
   - Stores new answer in semantic cache for future hits

---

## 🏗️ Technical Architecture

### System Overview

```mermaid
graph TB
    subgraph "User Interface Layer"
        UI[🎨 Gradio Web UI<br/>ui/gradio_app.py]
    end
    
    subgraph "API Layer"
        API[⚡ FastAPI REST API<br/>app/main.py]
        
        subgraph "AgentService (State Management)"
            Service[Service Class]
            Service --> Cache_Svc[Cache Service]
            Service --> KB_Svc[KB Manager]
            Service --> Agent_Graph[LangGraph Workflow]
        end
    end
    
    subgraph "Agent Layer (app/agent)"
        Nodes[nodes.py<br/>Decompose, Cache Check,<br/>Research, Evaluate, Synthesize]
        Edges[edges.py<br/>Routing Logic]
        Tools[tools.py<br/>KB Search Tool]
        Workflow[workflow.py<br/>Graph Assembly]
    end
    
    subgraph "Service Layer (app/services)"
        Cache[cache_service.py<br/>SemanticCacheWrapper]
        KB[knowledge_base.py<br/>KnowledgeBaseManager]
    end
    
    subgraph "Core Layer (app/core)"
        Config[config.py<br/>Pydantic Settings]
        DB[database.py<br/>Redis Singleton]
    end
    
    subgraph "Data Layer"
        Redis[(🔴 Redis Stack<br/>Semantic Cache + Vector Index)]
    end
    
    subgraph "External APIs"
        OpenAI[☁️ OpenAI<br/>GPT-4o/mini]
        Tavily[☁️ Tavily<br/>URL Extraction]
    end
    
    UI -->|HTTP POST/GET| API
    API --> Service
    Agent_Graph --> Nodes
    Agent_Graph --> Edges
    Nodes --> Tools
    Tools --> KB
    Edges --> Cache
    
    KB --> DB
    Cache --> DB
    DB --> Redis
    
    API --> Tavily
    Nodes --> OpenAI
```

### Technology Stack

- **Backend**: FastAPI (REST API), Pydantic (type safety)
- **Agent Orchestration**: LangGraph (state machine), LangChain
- **LLMs**: OpenAI gpt-4.1-2025-04-14 (reasoning), gpt-4.1-mini-2025-04-14 (evaluation)
- **Vector Database**: Redis + RedisVL (semantic search & caching)
- **Embeddings**: `redis/langcache-embed-v1` (Cache) & OpenAI `text-embedding-3-small` (KB)
- **Frontend**: Gradio (web interface)
- **Observability**: LangSmith (tracing), Python logging
- **Deployment**: Docker, uv (package manager)

---

## ⚡ Quick Start

### Prerequisites
- Python 3.11+
- **Redis**: Docker Desktop (Local) OR Redis Cloud (Managed)
- OpenAI API key
- Tavily API key

### 1. Clone & Install

```bash
git clone <your-repo>
cd production_agent

# Install dependencies
uv sync
```

### 2. Configure Environment

Create `.env` file:
```env
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...

# Option A: Local (Docker)
REDIS_URL=redis://localhost:6379

# Option B: Redis Cloud
# REDIS_URL=redis://default:password@host:port

CACHE_DISTANCE_THRESHOLD=0.3

# Optional: LangSmith Tracing
# LANGSMITH_TRACING=true
# LANGSMITH_ENDPOINT=https://api.smith.langchain.com
# LANGSMITH_API_KEY=lsv2_...
# LANGSMITH_PROJECT= Nombre del proyecto
```

> [!TIP]
> **Configuration System**: The app uses **Pydantic Settings** (`app/core/config.py`) with safe defaults.
> Don't modify `config.py` directly. Instead, add any variable to your `.env` file to override the default.
> 
> **Available Overrides**:
> - `CACHE_DISTANCE_THRESHOLD` (Default: 0.3) - Lower = stricter matching
> - `CACHE_TTL_SECONDS` (Default: 86400) - Cache expiration (24 hours)
> - `USE_CACHE_RERANKER` (Default: False) - Enable for higher precision (slower)

### 3. Start Redis

**Option A: Local Redis (Docker)**
```bash
# Ensure Docker Desktop is running
docker compose up -d
```

**Option B: Redis Cloud**
- Create a free database at [Redis Cloud](https://redis.io/try-free/)
- Copy your `REDIS_URL` into the `.env` file
- Skip the `docker compose` step

### 4. Run the App

**Option A: Gradio UI (Recommended)**
```bash
# Terminal 1: Start FastAPI
uv run python -m fastapi dev app/main.py --port 8000
# uv run uvicorn app.main:app --reload --port 8000 (opcional)

# Terminal 2: Start Gradio
uv run python ui/gradio_app.py
```

Open browser: `http://localhost:7860`

**Option B: LangGraph Studio (Visual Debugging)**
```bash
uv run langgraph dev
```

Open browser: `http://localhost:2024`

---

## 🎯 How to Use

1. **Load Content** (one time):
   - Paste a URL (e.g., `https://docs.tavily.com/docs/tavily-api/rest_api`)
   - Click "Process Content"
   - Wait ~10 seconds

2. **Ask Questions**:
   - First question: `What are the API limits?` (Cache MISS ~3-5s)
   - Similar question: `Tell me about API rate limits` (Cache HIT ~1-2s ✅)

3. **See Performance**:
   - Performance log shows: `#1 | 3500ms | 0/1 hits` → `#2 | 1200ms | 1/1 hits`

---

## 📁 Project Structure

```
production_agent/
├── app/
│   ├── main.py              # FastAPI backend
│   ├── agent/
│   │   ├── state.py         # State definitions
│   │   ├── llm_config.py    # LLM configuration
│   │   ├── prompts.py       # Centralized prompts
│   │   ├── nodes.py         # Agent orchestration
│   │   ├── edges.py         # Routing logic
│   │   ├── tools.py         # RAG tools
│   │   ├── workflow.py      # Graph orchestration
│   │   └── logic/           # Business logic modules
│   │       ├── decomposition.py  # Query decomposition
│   │       ├── cache.py          # Cache operations
│   │       ├── synthesis.py      # Response synthesis
│   │       ├── quality.py        # Quality evaluation
│   │       └── research.py       # Research operations
│   ├── core/
│   │   ├── config.py        # Pydantic settings
│   │   └── database.py      # Redis client
│   └── services/
│       ├── cache_service.py # Semantic cache
│       └── knowledge_base.py# KB manager
├── ui/
│   └── gradio_app.py        # Web interface
├── scripts/                  # Verification scripts
├── tests/                    # Unit tests
├── docker-compose.yml        # Redis setup
└── .env                      # Configuration
```

---

## 🧪 Testing

### Automated Verification
```bash
# Test full agent workflow
python scripts/verify_agent.py

# Test knowledge base
python scripts/verify_kb.py

# Test semantic search
python scripts/test_search_kb.py
```

### Manual Testing
1. Start Redis: `docker compose up -d`
2. Load KB via Gradio
3. Ask questions and observe cache hits

---

## 🎓 Key Features

### 1. Semantic Caching
- **Vector similarity** using Redis + HuggingFace embeddings
- **Configurable threshold** (0.3 = strict, 0.5 = permissive)
- **95% cost reduction** on repeated queries

### 2. RAG Pipeline
- **Automatic chunking** with RecursiveCharacterTextSplitter
- **Vector search** with RedisVL
- **Quality evaluation** with iterative improvement

### 3. Production Patterns
- **Type-safe config** with Pydantic
- **Singleton pattern** for Redis/Cache
- **Fail-fast validation** on startup
- **Comprehensive logging** + LangSmith tracing

---

## 📊 Performance Metrics

Typical results:

| Metric | First Query | Cached Query |
|--------|-------------|--------------|
| Latency | 3-5 seconds | 1-2 seconds |
| Cache Hit | 0/1 (MISS) | 1/1 (HIT) ✅ |
| LLM Calls | 3-4 | 0-1 |
| Cost | $0.01 | $0.001 |

---

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| "Cannot connect to Redis" | Run `docker compose up -d` |
| "Cache not initialized" | Load KB via Gradio first |
| "Tavily error" | Check `TAVILY_API_KEY` in `.env` |
| "No cache hits" | Try higher threshold (0.4-0.5) |

---

## 🚀 Deployment

### Docker (Coming Soon)


## 📝 License

MIT License - Feel free to use for your portfolio!

---

## 🙏 Acknowledgments

Inspired by the **Semantic Caching with Redis** course from DeepLearning.AI.

**Transformation**: Migrated from educational Jupyter Notebook to production-ready application following enterprise architecture patterns:

**Architectural Refactoring:**
- Applied SOLID principles (Single Responsibility, Dependency Injection)
- Separated state management (`state.py`) from business logic
- Extracted LLM configuration (`llm_config.py`) into dedicated module
- Modularized business logic into specialized modules (`logic/` directory)
- Refactored monolithic nodes.py (807→444 lines, -45%)
- Implemented layered architecture (core/services/agent/logic)

**Production Features:**
- FastAPI REST backend + Gradio client-server UI
- Type-safe configuration with Pydantic (fail-fast validation)
- Singleton patterns for Redis/Cache/LLM instances
- Docker deployment with environment management
- Comprehensive testing & technical documentation

Demonstrates ability to transform educational code into enterprise-grade implementation with clean architecture and software engineering best practices.

---

**Made with ❤️ for @AIconDamian**
