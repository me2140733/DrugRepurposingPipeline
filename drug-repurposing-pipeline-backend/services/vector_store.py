from pinecone import Pinecone, ServerlessSpec
from typing import List, Dict, Any
import time
import uuid
import logging

logger = logging.getLogger(__name__)

class VectorStore:
    def __init__(self, api_key: str, environment: str):
        self.pc = Pinecone(api_key=api_key)
        self.environment = environment
        self.index_name = None
        
    def create_index(self, name_prefix: str = "research") -> str:
        """Create a new Pinecone index with unique name"""
        try:
            # Sanitize the name_prefix to ensure it only contains allowed characters
            # Pinecone only allows lowercase alphanumeric characters and hyphens
            sanitized_prefix = "".join(c if c.isalnum() or c == '-' else '-' for c in name_prefix.lower())
            
            # Generate a unique index name using the provided prefix
            self.index_name = f"{sanitized_prefix}-{uuid.uuid4().hex[:8]}"
            
            # Create index using standard client
            self.pc.create_index(
                name=self.index_name,
                dimension=1536,  # OpenAI embedding dimension
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region="us-east-1"
                )
            )
            
            logger.info(f"Waiting for index {self.index_name} to be ready...")
            time.sleep(20)  # Wait for index to initialize
            return self.index_name
            
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            raise
        
    def upsert_vectors(self, vectors: List[Dict]) -> None:
        """Upsert vectors to Pinecone index"""
        if not self.index_name:
            raise ValueError("No index created")
            
        index = self.pc.Index(self.index_name)
        
        # Batch upsert
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            try:
                index.upsert(vectors=batch)
                logger.info(f"Upserted batch {i//batch_size + 1}")
            except Exception as e:
                logger.error(f"Error upserting batch: {e}")
            
    def delete_index(self) -> None:
        """Delete the current index"""
        if self.index_name:
            try:
                self.pc.delete_index(self.index_name)
            except Exception as e:
                logger.error(f"Error deleting index: {e}")
            finally:
                self.index_name = None