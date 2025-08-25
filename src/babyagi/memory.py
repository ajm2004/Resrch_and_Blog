"""Vector memory store for BabyAGI persistent context."""

import json
import logging
import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import asyncio
from datetime import datetime

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    chromadb = None

from sentence_transformers import SentenceTransformer

from config.settings import settings

logger = logging.getLogger(__name__)

class VectorMemory:
    """Vector-based memory store for research context and results."""
    
    def __init__(self):
        self.memory_path = settings.vector_store_full_path
        self.memory_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize embedding model
        self.embedding_model = None
        self._embeddings_cache = {}
        
        # Initialize vector database
        if CHROMADB_AVAILABLE:
            self.client = chromadb.PersistentClient(
                path=str(self.memory_path),
                settings=ChromaSettings(anonymized_telemetry=False)
            )
            self.collection = self.client.get_or_create_collection(
                name="research_memory",
                metadata={"description": "Research findings and context"}
            )
        else:
            self.client = None
            self.collection = None
            # Fallback to simple file-based storage
            self.memory_file = self.memory_path / "memory.json"
            self._memory_data = self._load_memory_file()
    
    def _get_embedding_model(self):
        """Lazy load embedding model."""
        if self.embedding_model is None:
            try:
                self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            except Exception as e:
                logger.warning(f"Failed to load embedding model: {e}")
                self.embedding_model = None
        return self.embedding_model
    
    def _load_memory_file(self) -> List[Dict[str, Any]]:
        """Load memory from JSON file (fallback)."""
        if self.memory_file.exists():
            try:
                with open(self.memory_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load memory file: {e}")
        return []
    
    def _save_memory_file(self):
        """Save memory to JSON file (fallback)."""
        try:
            with open(self.memory_file, 'w', encoding='utf-8') as f:
                json.dump(self._memory_data, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save memory file: {e}")
    
    async def store_result(self, context: str, result: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Store a research result with context."""
        try:
            # Create document ID
            doc_id = f"result_{len(self._memory_data) if not CHROMADB_AVAILABLE else self.collection.count()}"
            
            # Prepare document
            document = f"Context: {context}\nResult: {result}"
            doc_metadata = metadata or {}
            doc_metadata.update({
                "context": context,
                "result": result,
                "timestamp": str(datetime.utcnow())
            })
            
            if CHROMADB_AVAILABLE and self.collection:
                # Store in ChromaDB
                self.collection.add(
                    documents=[document],
                    metadatas=[doc_metadata],
                    ids=[doc_id]
                )
            else:
                # Fallback storage
                self._memory_data.append({
                    "id": doc_id,
                    "document": document,
                    "metadata": doc_metadata
                })
                self._save_memory_file()
            
            logger.debug(f"Stored result in memory: {doc_id}")
            return doc_id
            
        except Exception as e:
            logger.error(f"Failed to store result: {e}")
            return ""
    
    async def search_similar(self, query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        """Search for similar stored results."""
        try:
            if CHROMADB_AVAILABLE and self.collection:
                # Use ChromaDB search
                results = self.collection.query(
                    query_texts=[query],
                    n_results=max_results
                )
                
                similar_docs = []
                for i, doc in enumerate(results['documents'][0]):
                    similar_docs.append({
                        "document": doc,
                        "metadata": results['metadatas'][0][i],
                        "distance": results['distances'][0][i] if 'distances' in results else 0.0
                    })
                
                return similar_docs
            
            else:
                # Fallback: simple text matching
                results = []
                query_lower = query.lower()
                
                for item in self._memory_data:
                    doc_lower = item['document'].lower()
                    # Simple relevance scoring based on word overlap
                    query_words = set(query_lower.split())
                    doc_words = set(doc_lower.split())
                    overlap = len(query_words.intersection(doc_words))
                    
                    if overlap > 0:
                        results.append({
                            "document": item['document'],
                            "metadata": item['metadata'],
                            "distance": 1.0 - (overlap / len(query_words))
                        })
                
                # Sort by relevance
                results.sort(key=lambda x: x['distance'])
                return results[:max_results]
        
        except Exception as e:
            logger.error(f"Failed to search memory: {e}")
            return []
    
    async def get_context_summary(self, topic: str) -> str:
        """Get a summary of relevant context for a topic."""
        similar_results = await self.search_similar(topic, max_results=10)
        
        if not similar_results:
            return "No relevant context found in memory."
        
        # Combine relevant results
        context_parts = []
        for result in similar_results[:5]:  # Limit to top 5
            metadata = result.get('metadata', {})
            context = metadata.get('context', 'Unknown context')
            result_text = metadata.get('result', result.get('document', ''))
            
            context_parts.append(f"- {context}: {result_text[:200]}...")
        
        return "Relevant previous findings:\n" + "\n".join(context_parts)
    
    async def clear_memory(self) -> None:
        """Clear all stored memory (for testing/reset)."""
        try:
            if CHROMADB_AVAILABLE and self.collection:
                # Clear ChromaDB collection
                self.client.delete_collection("research_memory")
                self.collection = self.client.create_collection(
                    name="research_memory",
                    metadata={"description": "Research findings and context"}
                )
            else:
                # Clear file-based storage
                self._memory_data.clear()
                self._save_memory_file()
            
            logger.info("Memory cleared")
            
        except Exception as e:
            logger.error(f"Failed to clear memory: {e}")
    
    async def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory storage statistics."""
        try:
            if CHROMADB_AVAILABLE and self.collection:
                count = self.collection.count()
            else:
                count = len(self._memory_data)
            
            return {
                "total_documents": count,
                "storage_type": "chromadb" if CHROMADB_AVAILABLE else "json_file",
                "storage_path": str(self.memory_path)
            }
            
        except Exception as e:
            logger.error(f"Failed to get memory stats: {e}")
            return {"error": str(e)}
