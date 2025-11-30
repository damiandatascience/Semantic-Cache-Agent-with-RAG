

###  Mejoras de Producción Sugeridas (FUTURO - NO IMPLEMENTADAS)

Durante el desarrollo, se identificaron estas mejoras para producción real. **NO están implementadas** pero se documentan para futuro:

1. **Async Redis Operations:**
   - Usar `AsyncSearchIndex` y cliente async
   - Mejora: Rendimiento bajo carga (múltiples usuarios)
   
2. **Circuit Breakers y Retry Logic:**
   - Agregar retries con backoff exponencial para OpenAI/Tavily
   - Mejora: Resiliencia ante fallas temporales de APIs
   
3. **TTL Diferenciado:**
   - Cache: TTL corto (1h)
   - Knowledge Base: TTL largo o sin TTL
   - Mejora: Mejor gestión de memoria en Redis
   
4. **Métricas Exportadas:**
   - Integración con Prometheus/Grafana
   - Mejora: Observabilidad en producción
   
5. **Semantic Cache Tuning:**
   - `CACHE_DISTANCE_THRESHOLD` actual: 0.3 (muy estricto)
   - Probar: 0.4 o 0.5 para más hits
   
**Nota:** Estas son optimizaciones para escala real. El proyecto actual es funcional y listo para portafolio.

---

