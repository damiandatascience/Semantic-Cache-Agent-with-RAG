"""
Knowledge Base Manager.
"""

import logging
import hashlib
import time
from typing import Dict, Any, List, Optional, Tuple

import redis
from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from redisvl.utils.vectorize import OpenAITextVectorizer
from redisvl.index import SearchIndex

from app.core.database import get_redis_client
from app.core.config import settings

# Configure logging
logger = logging.getLogger("kb-manager")


class KnowledgeBaseManager:
    """Administra bases de conocimiento vectoriales en Redis """
    
    def __init__(self, redis_client: redis.Redis = None, embeddings: Optional[OpenAITextVectorizer] = None):
        """
        Inicializa el gestor de bases de conocimiento.
        
        Args:
            redis_client: Cliente Redis (usa singleton si es None)
            embeddings: Vectorizador OpenAI (crea uno nuevo si es None)
        """
        # Usar singleton de producción o inyectar para testing
        self.redis_client = redis_client or get_redis_client()
        
        # Crear embeddings (API key viene del .env como en L5)
        # Usamos text-embedding-3-small (más moderno y barato que ada-002)
        self.embeddings = embeddings or OpenAITextVectorizer(
            model="text-embedding-3-small"
        )
        
        self.active_indexes = {}  # Track active indexes by source hash

    def create_knowledge_base(
        self, 
        source_id: str, 
        content,  # Puede ser str o List[str]
        chunk_size: int = 2500, 
        chunk_overlap: int = 250,
        skip_chunking: bool = False
    ) -> Tuple[bool, str, Optional[SearchIndex]]:
        """
        Crea una base de conocimientos
        Args:
            source_id: Identificador de la fuente (URL o ID personalizado)
            content: String (será chunkeado) o lista de strings (usados tal cual)
            chunk_size: Tamaño de chunks (ignorado si content es lista o skip_chunking=True)
            chunk_overlap: Solapamiento entre chunks (ignorado si content es lista o skip_chunking=True)
            skip_chunking: Si True, trata string como un solo chunk
            
        Returns:
            Tupla (success, message, search_index)
        """
        try:
            if not content:
                return False, "No content to process", None
            
            # Crear índice único basado en source_id
            source_hash = hashlib.md5(source_id.encode()).hexdigest()[:8]
            
            # 1. Preparar Chunks
            try:
                text_chunks, source_type = self._prepare_chunks(content, source_id, chunk_size, chunk_overlap, skip_chunking)
            except ValueError as e:
                return False, str(e), None
            
            # 2. Crear Índice
            kb_index = self._create_index(source_hash)
            
            # 3. Cargar Datos
            success, msg = self._load_data(kb_index, text_chunks, source_id, source_type, source_hash)
            
            if not success:
                return False, msg, None
            
            return True, msg, kb_index
            
        except Exception as e:
            error_msg = f"❌ Knowledge base creation failed: {e}"
            logger.error(error_msg)
            return False, error_msg, None

    def _prepare_chunks(self, content, source_id, chunk_size, chunk_overlap, skip_chunking):
        """Encapsula lógica de chunks manteniendo estructura original."""
        # Manejar diferentes tipos de contenido (lógica exacta de L5)
        if isinstance(content, list):
            # Contenido ya es lista de chunks de texto
            text_chunks = content
            source_type = "text_list"
            logger.info(f"Using provided list of {len(text_chunks)} text chunks")
        elif isinstance(content, str):
            if skip_chunking:
                # Tratar string completo como un solo chunk
                text_chunks = [content]
                source_type = "text_single"
                logger.info("Using entire text as single chunk")
            else:
                # Dividir contenido en chunks
                splitter = RecursiveCharacterTextSplitter(
                    chunk_size=chunk_size, 
                    chunk_overlap=chunk_overlap
                )
                
                # Crear documentos y dividir
                docs = [Document(page_content=content, metadata={"source_id": source_id, "source": "text"})]
                doc_chunks = splitter.split_documents(docs)
                text_chunks = [chunk.page_content for chunk in doc_chunks]
                source_type = "text_chunked"
                logger.info(f"Split text into {len(text_chunks)} chunks")
        else:
            raise ValueError(f"Unsupported content type: {type(content)}")
            
        return text_chunks, source_type

    def _create_index(self, source_hash):
        """Encapsula la creación del índice en Redis."""
        index_name = f"kb-{source_hash}"
        
        # Crear esquema de índice Redis (schema exacto de L5)
        schema = {
            "index": {"name": index_name, "prefix": f"kb:{source_hash}:"},
            "fields": [
                {"name": "content", "type": "text"},
                {"name": "source_id", "type": "tag"},
                {"name": "source_type", "type": "tag"},
                {"name": "chunk_index", "type": "numeric"},
                {
                    "name": "content_vector",
                    "type": "vector",
                    "attrs": {
                        "dims": 1536,  # OpenAI embedding dimensions
                        "distance_metric": "cosine",
                        "algorithm": "hnsw",
                        "datatype": "float32",
                    },
                },
            ],
        }
        
        # Crear y poblar base de conocimientos
        kb_index = SearchIndex.from_dict(schema, redis_client=self.redis_client)
        kb_index.create(overwrite=True)
        return kb_index

    def _load_data(self, kb_index, text_chunks, source_id, source_type, source_hash):
        """Encapsula la vectorización y carga de datos."""
        # Preparar documentos para indexar
        payload = []
        for i, text_chunk in enumerate(text_chunks):
            try:
                embedding = self.embeddings.embed(text_chunk, as_buffer=True)
                payload.append({
                    "content": text_chunk,
                    "source_id": source_id,
                    "source_type": source_type,
                    "chunk_index": i,
                    "content_vector": embedding,
                })
            except Exception as e:
                logger.warning(f"Failed to embed chunk {i}: {e}")
                continue
        
        if not payload:
            return False, "Failed to create embeddings for content"
        
        # Cargar datos en el índice
        kb_index.load(payload)
        
        # Guardar referencia al índice activo
        self.active_indexes[source_hash] = {
            "index": kb_index,
            "source_id": source_id,
            "source_type": source_type,
            "chunks": len(text_chunks),
            "created_at": time.time()
        }
        
        success_msg = f"✅ Created knowledge base with {len(text_chunks)} chunks ({source_type})"
        logger.info(success_msg)
        return True, success_msg
    
    def get_index_for_source(self, source_id: str) -> Optional[SearchIndex]:
        """Obtiene el índice de búsqueda para un source_id específico."""
        source_hash = hashlib.md5(source_id.encode()).hexdigest()[:8]
        index_info = self.active_indexes.get(source_hash)
        return index_info["index"] if index_info else None
    
    # Backward compatibility con L5
    def get_index_for_url(self, url: str) -> Optional[SearchIndex]:
        """Obtiene el índice para una URL específica (compatibilidad con L5)."""
        return self.get_index_for_source(url)
    
    def clear_knowledge_base(self, source_id: str = None) -> str:
        """
        Clear knowledge base(s).
        
        Args:
            source_id: Specific source ID to clear (clears all if None)
            
        Returns:
            Status message
        """
        try:
            if source_id:
                # Clear specific source
                source_hash = hashlib.md5(source_id.encode()).hexdigest()[:8]
                if source_hash in self.active_indexes:
                    index_info = self.active_indexes[source_hash]
                    index_info["index"].delete(drop=True)
                    del self.active_indexes[source_hash]
                    return f"✅ Cleared knowledge base for {source_id}"
                else:
                    return f"⚠️ No knowledge base found for {source_id}"
            else:
                # Clear all indexes
                cleared_count = 0
                for source_hash, index_info in list(self.active_indexes.items()):
                    try:
                        index_info["index"].delete(drop=True)
                        cleared_count += 1
                    except Exception as e:
                        logger.warning(f"Failed to clear index {source_hash}: {e}")
                
                self.active_indexes.clear()
                return f"✅ Cleared {cleared_count} knowledge bases"
                
        except Exception as e:
            error_msg = f"❌ Clear operation failed: {e}"
            logger.error(error_msg)
            return error_msg
    
    def get_status(self) -> Dict[str, Any]:
        """Obtiene el estado de todas las bases de conocimiento activas."""
        status = {
            "total_indexes": len(self.active_indexes),
            "indexes": []
        }
        
        for source_hash, index_info in self.active_indexes.items():
            status["indexes"].append({
                "source_hash": source_hash,
                "source_id": index_info["source_id"],
                "source_type": index_info["source_type"],
                "chunks": index_info["chunks"],
                "created_at": index_info["created_at"],
                "age_seconds": time.time() - index_info["created_at"]
            })
        
        return status


# Función wrapper de conveniencia (usada en L5 notebook)
def create_knowledge_base_from_texts(
    texts: List[str],
    source_id: str = "custom_texts",
    redis_client: redis.Redis = None,
    skip_chunking: bool = True
) -> Tuple[bool, str, Optional[SearchIndex]]:
    """
    Función de conveniencia para crear KB directamente desde textos.
    Migrado desde L5/agent/knowledge_base_utils.py (líneas 231-251)
    
    Args:
        texts: Lista de strings de texto
        source_id: Identificador para la fuente de contenido
        redis_client: Cliente Redis (usa singleton si es None)
        skip_chunking: Si True, usa textos tal cual; si False, chunkea cada texto
        
    Returns:
        Tupla (success, message, search_index)
    """
    # Si no se proporciona cliente, usar el singleton de producción
    if redis_client is None:
        redis_client = get_redis_client()
    
    kb_manager = KnowledgeBaseManager(redis_client)
    return kb_manager.create_knowledge_base(source_id, texts, skip_chunking=skip_chunking)
