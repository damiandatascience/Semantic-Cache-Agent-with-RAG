# Diagrama de Flujo: Check Cache Node

Este diagrama representa paso a paso la lógica interna de la función `check_cache_node` en `app/agent/nodes.py`.

```mermaid
flowchart TD
    %% Nodos de Inicio y Fin
    Start([Inicio: check_cache_node]) --> InputState[Entrada: WorkflowState]
    
    %% Verificación Inicial de Dependencia
    InputState --> CheckGlobal{¿Variable global<br/>'cache' inicializada?}
    CheckGlobal -- No --> RaiseError[Lanzar RuntimeError:<br/>'Cache not initialized']
    RaiseError --> Crash([Fin: CRASH DEL PROGRAMA])
    
    %% Inicio del Proceso
    CheckGlobal -- Sí --> StartTimer["Iniciar Cronómetro<br/>(time.perf_counter)"]
    StartTimer --> GetSubs["Obtener 'sub_questions'<br/>del Estado"]
    GetSubs --> LogStart["Log: '🔍 Supervisor: Checking cache...'"]
    
    %% Bloque TRY
    LogStart --> TryBlock{Intentar<br/>Ejecución}
    
    %% Paso 1: A/B Testing (Cache Enabled?)
    TryBlock -->|Paso 1| CheckEnabled{"¿Cache habilitado?"}
    
    %% RAMA: CACHÉ DESHABILITADO
    CheckEnabled -- No (False) --> HandleDisabled["Llamar handle_cache_disabled<br/>(cache_logic)"]
    HandleDisabled --> ReturnDisabled([Retornar Estado sin tocar caché])
    
    %% RAMA: CACHÉ HABILITADO (Camino Principal)
    CheckEnabled -- Sí (True) --> PerformChecks["Paso 2: Realizar Chequeos<br/>(cache_logic.perform_cache_checks)"]
    
    %% Paso 2: Lógica de Caché
    subgraph CacheLogic [Lógica Interna de Cache]
        PerformChecks --> Iterate["Iterar por cada Sub-Pregunta"]
        Iterate --> QueryRedis["Consultar Redis - Semantic Search"]
        QueryRedis --> CalcHits["Calcular Hits y Confianza"]
        CalcHits --> ReturnResults["Retornar: hits, confidences, answers, total_hits"]
    end
    
    %% Paso 3: Métricas
    ReturnResults --> CalcLatency["Paso 3: Calcular Latencia y Hit Rate"]
    CalcLatency --> LogResult["Log: '🔍 Cache check complete...'"]
    LogResult --> UpdMetrics["Actualizar Métricas<br/>(update_metrics)"]
    UpdMetrics --> SetMetrics["Setear:<br/>- cache_latency<br/>- cache_hit_rate<br/>- cache_hits_count"]
    
    %% Paso 4: Construcción de Estado
    SetMetrics -->|Paso 4| BuildState[Construir Nuevo Estado]
    
    BuildState --> StateContent["Contenido del Nuevo Estado:<br/>- **state (original)<br/>- cache_hits (nuevo)<br/>- cache_confidences (nuevo)<br/>- sub_answers (fusionado con lo nuevo)<br/>- execution_path + ['cache_checked']<br/>- metrics (actualizado)<br/>- trace_steps (info para UI)"]
    
    %% Bloque EXCEPT (Fallback)
    TryBlock -- Excepción --> CatchError["Capturar Excepción (e)"]
    CatchError --> CallFallback[Llamar _create_cache_fallback_state]
    
    subgraph FallbackLogic [Lógica de Fallback]
        CallFallback --> LogError["Log Error: '❌ Cache check failed'"]
        LogError --> InitFallbackData["Marcar todo como Miss:<br/>- cache_hits = False (para todas)<br/>- confidences = 0.0"]
        InitFallbackData --> BuildFallbackState["Construir Estado de Respaldo:<br/>- cache_hits: {False...}<br/>- execution_path + ['cache_error']"]
    end
    
    %% Salida
    StateContent --> ReturnState([Retornar WorkflowState])
    BuildFallbackState --> ReturnState
    
    %% Estilos
    style Start fill:#f9f,stroke:#333,stroke-width:2px,color:#000
    style ReturnState fill:#9f9,stroke:#333,stroke-width:2px,color:#000
    style Crash fill:#000,stroke:#f00,stroke-width:2px,color:#fff
    style TryBlock fill:#e1f5fe,stroke:#01579b,color:#000
    style CheckEnabled fill:#fff9c4,stroke:#fbc02d,color:#000
    style CatchError fill:#ffcdd2,stroke:#b71c1c,color:#000
    style FallbackLogic fill:#fff3e0,stroke:#e65100,stroke-dasharray: 5 5,color:#000
    style CacheLogic fill:#e8f5e9,stroke:#2e7d32,stroke-dasharray: 5 5,color:#000
```
