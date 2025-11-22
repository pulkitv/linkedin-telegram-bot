"""Embeddings and vector store management using FAISS."""
import faiss
import numpy as np
from langchain_openai import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.schema import Document
from typing import List, Dict, Optional
import os
import pickle

from app.config import settings
from app.telemetry import get_logger

logger = get_logger(__name__)


class EmbeddingManager:
    """Manages embeddings and FAISS vector store."""
    
    def __init__(self):
        self.embeddings = OpenAIEmbeddings(
            openai_api_key=settings.openai_api_key,
            model=settings.embedding_model
        )
        self.vector_store: Optional[FAISS] = None
        self.index_path = settings.index_path
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        
        # Load existing index if available
        self._load_index()
    
    def _load_index(self) -> None:
        """Load existing FAISS index."""
        try:
            if os.path.exists(f"{self.index_path}.faiss"):
                self.vector_store = FAISS.load_local(
                    self.index_path, 
                    self.embeddings,
                    allow_dangerous_deserialization=True
                )
                logger.info("FAISS index loaded", path=self.index_path)
            else:
                logger.info("No existing FAISS index found")
        except Exception as e:
            logger.error("Failed to load FAISS index", error=str(e))
    
    def _save_index(self) -> None:
        """Save FAISS index to disk."""
        if self.vector_store:
            try:
                self.vector_store.save_local(self.index_path)
                logger.info("FAISS index saved", path=self.index_path)
            except Exception as e:
                logger.error("Failed to save FAISS index", error=str(e))
    
    def chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """Split text into overlapping chunks."""
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            # Try to break at sentence boundary
            if end < len(text):
                last_period = chunk.rfind('.')
                last_newline = chunk.rfind('\n')
                break_point = max(last_period, last_newline)
                
                if break_point > start + chunk_size // 2:
                    chunk = text[start:break_point + 1]
                    end = break_point + 1
            
            chunks.append(chunk.strip())
            start = end - overlap
            
            if start >= len(text):
                break
        
        return chunks
    
    def add_sources_to_index(self, sources: List[Dict], idea_id: int) -> None:
        """Add research sources to the vector index."""
        documents = []
        
        for source in sources:
            # Chunk the content
            chunks = self.chunk_text(source["content"])
            
            for i, chunk in enumerate(chunks):
                doc = Document(
                    page_content=chunk,
                    metadata={
                        "source_url": source["url"],
                        "source_title": source["title"],
                        "idea_id": idea_id,
                        "chunk_index": i,
                        "total_chunks": len(chunks)
                    }
                )
                documents.append(doc)
        
        try:
            if self.vector_store is None:
                # Create new vector store
                self.vector_store = FAISS.from_documents(documents, self.embeddings)
            else:
                # Add to existing vector store
                new_store = FAISS.from_documents(documents, self.embeddings)
                self.vector_store.merge_from(new_store)
            
            self._save_index()
            logger.info("Sources added to vector index", 
                       sources_count=len(sources), 
                       chunks_count=len(documents))
            
        except Exception as e:
            logger.error("Failed to add sources to index", error=str(e))
    
    def search_similar(self, query: str, k: int = 5, idea_id: Optional[int] = None) -> List[Dict]:
        """Search for similar content in the vector store."""
        if not self.vector_store:
            logger.warning("No vector store available for search")
            return []
        
        try:
            # Perform similarity search
            docs = self.vector_store.similarity_search_with_score(query, k=k * 2)
            
            # Filter by idea_id if provided and score threshold
            filtered_docs = []
            for doc, score in docs:
                if idea_id and doc.metadata.get("idea_id") != idea_id:
                    continue
                if score < 0.8:  # Only include relevant results
                    filtered_docs.append({
                        "content": doc.page_content,
                        "metadata": doc.metadata,
                        "score": score
                    })
            
            return filtered_docs[:k]
            
        except Exception as e:
            logger.error("Vector search failed", query=query, error=str(e))
            return []