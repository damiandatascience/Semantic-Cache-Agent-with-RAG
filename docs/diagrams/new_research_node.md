# Diagrama de Flujo: New Research Node (Refactorizado)

Este diagrama representa la nueva arquitectura del `research_node` en `app/agent/nodes.py`, destacando la delegación de lógica al módulo `app/agent/logic/research.py`.

```mermaid
flowchart TD
    %% Nodos de Inicio y Fin
    Start([Inicio: research_node]) --> InputState[Entrada: WorkflowState]

    %% Inicialización
    InputState --> StartTimer["Iniciar Cronómetro<br/>(time.perf_counter)"]
    StartTimer --> GetVars["Obtener Variables del Estado:<br/>- cache_hits<br/>- sub_answers<br/>- research_iterations<br/>- current_strategies<br/>- feedback"]
    GetVars --> LogStart["Log: '🔬 Research: Starting investigation...'"]

    %% Bloque TRY
    LogStart --> TryBlock{"Intentar<br/>Ejecución"}

    %% Delegación a Lógica
    TryBlock --> CallLogic["Llamar a research_logic.perform_research(...)"]

    subgraph LogicModule [Módulo: app.agent.logic.research]
        direction TB
        CallLogic --> InitAgent["Inicializar Agente ReAct<br/>(create_react_agent)"]
        InitAgent --> LoopStart{"Para cada<br/>sub_question<br/>en cache_hits"}

        LoopStart -- Fin del Bucle --> ReturnLogic["Retornar Tupla:<br/>(answers, iterations, strategies, count, llm_calls)"]
        LoopStart -- Siguiente --> CheckCache{"¿Está en Caché?<br/>(is_cached)"}

        CheckCache -- Sí --> LoopStart
        CheckCache -- No --> PrepStrat["Obtener Estrategia Actual"]
        
        PrepStrat --> CheckFeedback{"¿Iteración > 0 y<br/>tiene feedback?"}
        CheckFeedback -- Sí --> AdaptPrompt["Adaptar Prompt con Feedback"]
        CheckFeedback -- No --> DefaultPrompt["Usar sub_question original"]

        AdaptPrompt --> InvokeAgent["Invocar Agente ReAct<br/>(researcher_agent.invoke)"]
        DefaultPrompt --> InvokeAgent

        InvokeAgent --> CheckResult{"¿Tiene respuesta?"}
        
        CheckResult -- Sí --> ExtractAns["Extraer Respuesta Final"]
        ExtractAns --> UpdateLocal["Actualizar Variables Locales:<br/>- sub_answers<br/>- research_iterations<br/>- current_strategies"]
        UpdateLocal --> LogSuccess["Log: '✅ Research complete'"]
        LogSuccess --> LoopStart

        CheckResult -- No --> LogWarn["Log Warning: '❌ No response'"]
        LogWarn --> AssignFallback["Asignar Fallback Local"]
        AssignFallback --> LoopStart
        
        %% Manejo de error interno en lógica
        InvokeAgent -- Error --> CatchLogicError["Capturar Excepción Interna"]
        CatchLogicError --> AssignErrorLocal["Asignar Error Local"]
        AssignErrorLocal --> LoopStart
    end

    %% Retorno de Lógica
    ReturnLogic --> Unpack["Desempaquetar Resultados:<br/>updated_answers, updated_iterations, etc."]

    %% Finalización
    Unpack --> CalcTime["Calcular Tiempo Total<br/>(research_time)"]
    CalcTime --> UpdateMetrics["Actualizar Métricas<br/>(update_metrics)"]
    UpdateMetrics --> LogComplete["Log: '🔬 Research complete...'"]

    LogComplete --> BuildState["Construir Nuevo Estado:<br/>- **state (original)<br/>- sub_answers (actualizado)<br/>- research_iterations (actualizado)<br/>- current_research_strategy (actualizado)<br/>- execution_path + ['researched']<br/>- llm_calls (actualizado)<br/>- metrics (actualizado)"]

    %% Bloque EXCEPT (Fallback Global)
    TryBlock -- Excepción --> CatchError["Capturar Excepción Global (e)"]
    CatchError --> LogError["Log Error: '❌ Research failed'"]

    LogError --> FallbackLoop{"Para cada<br/>sub_question<br/>sin respuesta"}
    FallbackLoop -- Fin del Bucle --> BuildErrorState
    FallbackLoop -- Siguiente --> AssignErrorFallback["Asignar Error Fallback Global:<br/>'I encountered an error...'"]
    AssignErrorFallback --> FallbackLoop

    BuildErrorState["Construir Estado de Error:<br/>- sub_answers (con fallbacks)<br/>- execution_path + ['research_failed']"]

    %% Salida
    BuildState --> ReturnState([Retornar WorkflowState])
    BuildErrorState --> ReturnState

    %% Estilos
    style Start fill:#f9f,stroke:#333,stroke-width:2px,color:#000
    style ReturnState fill:#9f9,stroke:#333,stroke-width:2px,color:#000
    style TryBlock fill:#e1f5fe,stroke:#01579b,color:#000
    style CatchError fill:#ffcdd2,stroke:#b71c1c,color:#000
    style LoopStart fill:#fff9c4,stroke:#fbc02d,color:#000
    style FallbackLoop fill:#fff9c4,stroke:#fbc02d,color:#000
    style LogicModule fill:#f3e5f5,stroke:#7b1fa2,stroke-dasharray: 5 5
```
