"""
FastAPI REST API for Semantic Cache Agent.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime
import logging
import time

from tavily import TavilyClient

from app.core.config import settings
from app.core.database import get_redis_client
from app.services.cache_service import SemanticCacheWrapper
from app.services.knowledge_base import KnowledgeBaseManager
from app.agent.workflow import initialize_agent, create_agent_graph, run_agent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api")

# Initialize FastAPI
app = FastAPI(
    title="Semantic Cache Agent API",
    description="REST API for querying with semantic caching",
    version="1.0.0"
)

# CORS middleware for Gradio
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class LoadContentRequest(BaseModel):
    content: str
    source_id: str
    is_url: bool = False


class QueryRequest(BaseModel):
    query: str


class LoadContentResponse(BaseModel):
    success: bool
    message: str
    chunk_count: Optional[int] = None


class QueryResponse(BaseModel):
    answer: str
    metrics: Dict[str, Any]
    log_entry: str
    trace_steps: List[Dict[str, Any]] = []


class MetricsResponse(BaseModel):
    total_runs: int
    cache_hit_rate: float
    avg_latency_ms: float


# Agent service state (singleton)
class AgentService:
    """Manages agent state, KB, cache, and performance log."""
    
    def __init__(self):
        # Initialize Redis and services
        self.redis_client = get_redis_client()
        self.cache_service = SemanticCacheWrapper(
            name=settings.CACHE_NAME,
            distance_threshold=settings.CACHE_DISTANCE_THRESHOLD,
            ttl=settings.CACHE_TTL_SECONDS,
            redis_client=self.redis_client
        )
        self.kb_manager = KnowledgeBaseManager(self.redis_client)
        self.tavily_client = TavilyClient(api_key=settings.TAVILY_API_KEY)
        
        # Agent workflow
        self.agent_graph = create_agent_graph()
        
        # Performance tracking
        self.run_log: List[Dict[str, Any]] = []
        self.current_source_id: Optional[str] = None
    
    def reset_all(self):
        """Clear KB and cache for fresh start."""
        self.kb_manager.clear_knowledge_base()
        self.cache_service.cache.clear()
        self.cache_service.embeddings_cache.clear()
        self.current_source_id = None
        self.run_log = []
        logger.info("🧹 Reset complete: KB and cache cleared")
    
    def load_content(self, content: str, source_id: str, is_url: bool) -> LoadContentResponse:
        """Load content into knowledge base."""
        try:
            # Reset before loading new content
            self.reset_all()
            
            # Extract content if URL
            if is_url:
                logger.info(f"📡 Extracting content from URL: {source_id}")
                result = self.tavily_client.extract(
                    urls=[content],
                    extract_depth="advanced"
                )
                
                if not result or 'results' not in result or not result['results']:
                    return LoadContentResponse(
                        success=False,
                        message="No content extracted from URL"
                    )
                
                extracted = result['results'][0]
                content = extracted.get('raw_content', '') or extracted.get('content', '')
                
                if not content:
                    return LoadContentResponse(
                        success=False,
                        message="No readable content found in URL"
                    )
            
            # Create knowledge base
            success, message, kb_index = self.kb_manager.create_knowledge_base(
                source_id=source_id,
                content=content,
                chunk_size=4500,
                chunk_overlap=250
            )
            
            if success:
                # Initialize agent with new KB
                initialize_agent(self.cache_service, kb_index, self.kb_manager.embeddings)
                self.current_source_id = source_id
                
                # Extract chunk count from message
                chunk_count = None
                if "chunks" in message:
                    try:
                        chunk_count = int(message.split("chunks")[0].split()[-1])
                    except:
                        pass
                
                return LoadContentResponse(
                    success=True,
                    message=message,
                    chunk_count=chunk_count
                )
            else:
                return LoadContentResponse(
                    success=False,
                    message=message
                )
                
        except Exception as e:
            logger.error(f"❌ Load content failed: {e}")
            return LoadContentResponse(
                success=False,
                message=f"Error: {str(e)}"
            )
    
    def query_agent(self, query: str) -> QueryResponse:
        """Query the agent and return answer + metrics."""
        if not self.current_source_id:
            raise HTTPException(
                status_code=400,
                detail="No content loaded. Please load content first."
            )
        
        try:
            # Re-initialize agent with current KB
            kb_index = self.kb_manager.get_index_for_source(self.current_source_id)
            initialize_agent(self.cache_service, kb_index, self.kb_manager.embeddings)
            
            # Run agent
            start_time = time.perf_counter()
            result = run_agent(self.agent_graph, query, enable_caching=True)
            total_time = (time.perf_counter() - start_time) * 1000
            
            # Extract metrics
            answer = result.get('final_response', 'No response generated')
            cache_hits = len([h for h in result.get('cache_hits', {}).values() if h])
            total_questions = len(result.get('sub_questions', []))
            total_llm_calls = sum(result.get('llm_calls', {}).values()) if result.get('llm_calls') else 0
            estimated_tokens = total_llm_calls * 150
            
            # Create log entry 
            run_number = len(self.run_log) + 1
            timestamp = datetime.now().strftime("%H:%M:%S")
            question_preview = query[:50] + "..." if len(query) > 50 else query
            
            log_entry = f"#{run_number:2d} | {timestamp} | {total_time:4.0f}ms | {cache_hits}/{total_questions} hits | {total_llm_calls:2d} LLM | ~{estimated_tokens:4d} tokens | Q: {question_preview}"
            
            # Track run
            metrics = {
                "run_number": run_number,
                "timestamp": timestamp,
                "latency_ms": round(total_time, 2),
                "cache_hits": cache_hits,
                "total_questions": total_questions,
                "llm_calls": total_llm_calls,
                "estimated_tokens": estimated_tokens,
                "query": query
            }
            
            self.run_log.append(metrics)
            
            return QueryResponse(
                answer=answer,
                metrics=metrics,
                log_entry=log_entry,
                trace_steps=result.get("trace_steps", [])
            )
            
        except Exception as e:
            logger.error(f"❌ Query failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    def get_metrics(self) -> MetricsResponse:
        """Get overall performance metrics."""
        if not self.run_log:
            return MetricsResponse(
                total_runs=0,
                cache_hit_rate=0.0,
                avg_latency_ms=0.0
            )
        
        total_hits = sum(m['cache_hits'] for m in self.run_log)
        total_questions = sum(m['total_questions'] for m in self.run_log)
        avg_latency = sum(m['latency_ms'] for m in self.run_log) / len(self.run_log)
        
        return MetricsResponse(
            total_runs=len(self.run_log),
            cache_hit_rate=total_hits / total_questions if total_questions > 0 else 0.0,
            avg_latency_ms=round(avg_latency, 2)
        )


# Initialize service
service = AgentService()


# API Routes
@app.post("/knowledge-base", response_model=LoadContentResponse)
def load_knowledge_base(request: LoadContentRequest):
    """Load content (text or URL) into knowledge base."""
    return service.load_content(request.content, request.source_id, request.is_url)


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    """Ask a question to the agent."""
    return service.query_agent(request.query)


@app.get("/metrics", response_model=MetricsResponse)
def get_metrics():
    """Get overall cache and performance metrics."""
    return service.get_metrics()


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "current_source": service.current_source_id}
