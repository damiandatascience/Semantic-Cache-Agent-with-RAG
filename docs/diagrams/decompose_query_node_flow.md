# Diagrama de Flujo: Decompose Query Node

Este diagrama representa paso a paso la lógica interna de la función `decompose_query_node` en `app/agent/nodes.py`.

```mermaid
flowchart TD
    %% Nodos de Inicio y Fin
    Start([Inicio: decompose_query_node]) --> InputState[Entrada: WorkflowState]
    
    %% Inicialización
    InputState --> StartTimer["Iniciar Cronómetro<br/>(time.perf_counter)"]
    StartTimer --> GetQuery["Obtener 'original_query' del Estado"]
    GetQuery --> LogStart["Log: '🧠 Decomposing query...'"]
    
    %% Bloque TRY
    LogStart --> TryBlock{Intentar<br/>Ejecución}
    
    %% Paso 1: Prompt
    TryBlock -->|Paso 1| BuildPrompt["Construir Prompt para el LLM<br/>(build_decomposition_prompt())"]
    
    %% Paso 2: LLM
    BuildPrompt -->|Paso 2| InvokeLLM["Invocar LLM de Análisis<br/>(get_analysis_llm().invoke)"]
    InvokeLLM --> TrackLLM["Tracking de uso de LLM<br/>"]
    
    %% Paso 3: Parseo
    TrackLLM -->|Paso 3| ParseResp["Procesa y limpia la respuesta del LLM<br/>(parse_decomposition_response)"]
    ParseResp --> CalcTime["Logging de tiempo de ejecución<br/>(decomposition_time)"]
    
    %% Logging Condicional
    CalcTime --> CheckCount{¿1 sola pregunta?}
    CheckCount -- Sí --> LogSingle["Log: 'Kept as single question'"]
    CheckCount -- No --> LogMulti["Log: 'Decomposed into N sub-questions'"]
    
    %% Paso 4: Estado de Investigación
    LogSingle -->|Paso 4| InitResearch["Inicializar Estado de Investigación<br/>(initialize_research_state)"]
    LogMulti --> InitResearch
    
    InitResearch --> CreateResearchDicts["Crear Diccionarios:<br/>- research_iterations<br/>- research_quality_scores<br/>- research_feedback<br/>- current_research_strategy"]
    
    %% Paso 5: Métricas
    CreateResearchDicts -->|Paso 5| UpdMetrics["Actualizar Métricas<br/>(update_metrics)"]
    UpdMetrics --> SetMetrics["Setear:<br/>- decomposition_latency<br/>- sub_question_count<br/>- llm_calls"]
    
    %% Paso 6: Construcción de Estado
    SetMetrics --> LogComplete["Log: '🧠 Query decomposition complete'"]
    LogComplete -->|Paso 6| BuildState[Construir Nuevo Estado]
    
    BuildState --> StateContent["Contenido del Nuevo Estado:<br/>- **state (original)<br/>- sub_questions (lista nueva)<br/>- sub_answers: {} (limpio)<br/>- cache_hits: {} (limpio)<br/>- cache_confidences: {} (limpio)<br/>- **research_state (fusionado)<br/>- execution_path + ['decomposed']<br/>- llm_calls (actualizado)<br/>- metrics (actualizado)"]
    
    %% Bloque EXCEPT (Fallback)
    TryBlock -- Excepción --> CatchError["Capturar Excepción (e)"]
    CatchError --> CallFallback[Llamar _create_fallback_state]
    
    subgraph FallbackLogic [Lógica de Fallback]
        CallFallback --> LogError["Log Error: '❌ Decomposition failed'"]
        LogError --> InitFallbackResearch["Init Research State con [original_query]"]
        InitFallbackResearch --> BuildFallbackState["Construir Estado de Respaldo:<br/>- sub_questions: [original_query]<br/>- execution_path + ['decomposition_failed']"]
    end
    
    %% Salida
    StateContent --> ReturnState([Retornar WorkflowState])
    BuildFallbackState --> ReturnState
    
    %% Estilos
    style Start fill:#f9f,stroke:#333,stroke-width:2px,color:#000
    style ReturnState fill:#9f9,stroke:#333,stroke-width:2px,color:#000
    style TryBlock fill:#e1f5fe,stroke:#01579b,color:#000
    style CatchError fill:#ffcdd2,stroke:#b71c1c,color:#000
    style FallbackLogic fill:#fff3e0,stroke:#e65100,stroke-dasharray: 5 5,color:#000
```
