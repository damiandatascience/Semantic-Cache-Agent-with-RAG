## Diagrama de Ciclo de Vida Completo (Lifecycle Diagram)

Este diagrama muestra **exactamente** cuándo y cómo se inicializa cada componente del sistema, desde que arrancas FastAPI hasta que el usuario hace preguntas.

```mermaid
%%{init: {'theme':'base', 'themeVariables': { 'primaryColor':'#fff','primaryTextColor':'#000','primaryBorderColor':'#000','lineColor':'#000','secondaryColor':'#fff','tertiaryColor':'#fff','noteBkgColor':'#333','noteTextColor':'#fff','noteBorderColor':'#000','actorTextColor':'#000','labelTextColor':'#000','loopTextColor':'#000'}}}%%
sequenceDiagram
    participant User as 👤 Usuario
    participant Gradio as 🎨 Gradio UI
    participant FastAPI as ⚡ FastAPI
    participant AgentSvc as 📦 AgentService
    participant Cache as 💾 Cache Service
    participant KB as 📚 KB Manager
    participant Workflow as 🔄 workflow.py
    participant Nodes as 🎯 nodes.py
    participant Redis as 🔴 Redis

    rect rgb(200, 230, 200)
        Note over FastAPI,Redis: FASE 1: Arranque de FastAPI (Una sola vez)
        User->>FastAPI: uvicorn app.main:app
        activate FastAPI
        
        FastAPI->>AgentSvc: service = AgentService() (línea 253)
        activate AgentSvc
        
        AgentSvc->>Redis: get_redis_client() (línea 81)
        activate Redis
        Redis-->>AgentSvc: redis_client
        
        AgentSvc->>Cache: SemanticCacheWrapper(name, threshold, ttl) (línea 82-87)
        activate Cache
        Cache->>Redis: Conecta a redis://localhost:6379
        Cache-->>AgentSvc: cache_service (vacío)
        
        AgentSvc->>KB: KnowledgeBaseManager(redis_client) (línea 88)
        activate KB
        KB-->>AgentSvc: kb_manager
        
        AgentSvc->>Workflow: create_agent_graph() (línea 92)
        activate Workflow
        Workflow-->>AgentSvc: agent_graph (sin inicializar nodos)
        
        Note over AgentSvc: ⚠️ En este punto:<br/>- Cache existe pero está VACÍO<br/>- Nodos NO conocen el cache aún<br/>- KB no tiene contenido
        
        AgentSvc-->>FastAPI: service listo
        FastAPI-->>User: API corriendo en :8000
        deactivate AgentSvc
    end

    rect rgb(255, 220, 180)
        Note over User,Redis: FASE 2: Usuario Carga URL en Gradio
        User->>Gradio: Pega URL + Click "Process Content"
        activate Gradio
        
        Gradio->>FastAPI: POST /knowledge-base (línea 258)
        FastAPI->>AgentSvc: load_content(url, source_id) (línea 107)
        activate AgentSvc
        
        AgentSvc->>AgentSvc: reset_all() - Limpia KB y cache (línea 99)
        AgentSvc->>KB: create_knowledge_base(content) (línea 137)
        KB->>Redis: Crea vector index + embeddings
        Redis-->>KB: kb_index creado
        KB-->>AgentSvc: (success, message, kb_index)
        
        AgentSvc->>Workflow: initialize_agent(cache_service, kb_index, embeddings) (línea 146)
        Workflow->>Nodes: initialize_nodes(cache_service) (línea 50)
        activate Nodes
        Note over Nodes: global cache = cache_service<br/>✅ AHORA los nodos conocen el cache
        Nodes-->>Workflow: Nodos inicializados
        deactivate Nodes
        
        Workflow->>Workflow: initialize_edges(cache_service)
        Workflow->>Workflow: initialize_tools(kb_index, embeddings)
        Workflow-->>AgentSvc: Agent completamente inicializado
        
        AgentSvc-->>FastAPI: {"success": true, "chunk_count": N}
        FastAPI-->>Gradio: 200 OK
        Gradio-->>User: "✅ Content loaded! X chunks"
        deactivate AgentSvc
        deactivate Gradio
    end

    rect rgb(180, 220, 255)
        Note over User,Redis: FASE 3: Usuario Hace Primera Pregunta
        User->>Gradio: "What are the API limits?" + Submit
        activate Gradio
        
        Gradio->>FastAPI: POST /query (línea 264)
        FastAPI->>AgentSvc: query_agent("What are the API limits?") (línea 175)
        activate AgentSvc
        
        AgentSvc->>Workflow: initialize_agent() de nuevo (línea 186)
        Note over Workflow: Re-inicializa por seguridad<br/>(por si cambió algo)
        
        AgentSvc->>Workflow: run_agent(query) (línea 190)
        Workflow->>Workflow: initial_state = {...} (línea 103-123)
        Workflow->>Nodes: agent.invoke(initial_state)
        activate Nodes
        
        Note over Nodes: Nodo 1: decompose_query
        Nodes->>Nodes: decompose_query_node(state)
        Nodes->>Nodes: LLM divide en sub-preguntas
        
        Note over Nodes: Nodo 2: check_cache
        Nodes->>Cache: cache.check(sub_question)
        Cache->>Redis: Busca en semantic cache
        Redis-->>Cache: [] (vacío - primera vez)
        Cache-->>Nodes: MISS ❌
        
        Note over Nodes: Nodo 3: research
        Nodes->>KB: search_knowledge_base(sub_question)
        KB->>Redis: Vector search en KB
        Redis-->>KB: Chunks relevantes
        KB-->>Nodes: Resultados
        Nodes->>Nodes: LLM genera respuesta
        
        Note over Nodes: Nodo 4: evaluate_quality
        Nodes->>Nodes: LLM evalúa calidad (score >= 0.7)
        
        Note over Nodes: Nodo 5: synthesize
        Nodes->>Nodes: LLM sintetiza respuesta final
        
        Note over Nodes,Cache: 💾 GUARDANDO EN CACHE
        Nodes->>Cache: cache.store(question, answer)
        Cache->>Redis: Guarda embeddings + respuesta
        Redis-->>Cache: Almacenado ✅
        
        Nodes-->>Workflow: final_state con respuesta
        deactivate Nodes
        
        Workflow-->>AgentSvc: result dict
        AgentSvc-->>FastAPI: {"answer": "...", "metrics": {...}}
        FastAPI-->>Gradio: 200 OK
        Gradio-->>User: Respuesta + "🐢 3500ms | 0/3 hits"
        deactivate AgentSvc
        deactivate Gradio
    end

    rect rgb(255, 200, 230)
        Note over User,Redis: FASE 4: Usuario Hace Pregunta Similar
        User->>Gradio: "Tell me about API rate limits" + Submit
        activate Gradio
        
        Gradio->>FastAPI: POST /query
        FastAPI->>AgentSvc: query_agent("Tell me about API rate limits")
        activate AgentSvc
        
        AgentSvc->>Workflow: run_agent(query)
        Workflow->>Nodes: agent.invoke(initial_state)
        activate Nodes
        
        Nodes->>Nodes: decompose_query_node
        Nodes->>Cache: cache.check(sub_question)
        Cache->>Redis: Busca similitud semántica
        Redis-->>Cache: HIT! (distancia < 0.3) ✅
        Cache-->>Nodes: Respuesta cached
        
        Note over Nodes: ⚡ SKIP research, evaluation
        Nodes->>Nodes: synthesize (usa respuesta del cache)
        
        Nodes-->>Workflow: final_state
        deactivate Nodes
        
        Workflow-->>AgentSvc: result dict
        AgentSvc-->>FastAPI: {"answer": "...", "metrics": {...}}
        FastAPI-->>Gradio: 200 OK
        Gradio-->>User: Respuesta + "⚡ 1200ms | 3/3 hits"
        deactivate AgentSvc
        deactivate Gradio
        deactivate Redis
        deactivate KB
        deactivate Cache
        deactivate Workflow
        deactivate FastAPI
    end
```

### 🔑 Momentos Clave de Inicialización

| Momento | Qué se Crea | Dónde (Archivo:Línea) | Estado del Cache |
|---------|-------------|----------------------|------------------|
| **1. Arranque FastAPI** | `cache_service` vacío | `main.py:82-87` | Existe pero vacío |
| | | | Nodos NO lo conocen |
| **2. Load Content** | `initialize_nodes()` | `workflow.py:50` llamado desde `main.py:146` | Nodos ahora lo conocen |
| | | | Sigue vacío |
| **3. Primera Pregunta** | Cache se llena | `edges.py:120` después de `evaluate_quality` | Nodos guardan respuestas |
| **4. Segunda Pregunta** | Cache hit | `nodes.py:222` en `check_cache_node` | Nodos leen del cache |



