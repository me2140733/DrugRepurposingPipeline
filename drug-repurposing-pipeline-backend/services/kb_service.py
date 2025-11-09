"""
Knowledge Base Service for Drug Repurposing
Integrates the kb_creator folder with MongoDB caching and local file cleanup.
"""

import os
import sys
import json
import logging
import tempfile
import shutil
from typing import Dict, Optional, Tuple
from pathlib import Path

# Add kb_creator to path
kb_creator_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'kb_creator')
sys.path.insert(0, kb_creator_path)

from kb_creator.mongo_client import KnowledgeBaseMongoClient
from kb_creator.knowledge_base_creator import create_and_save_knowledge_base
from kb_creator.score_knowledge_base import score_knowledge_base
from kb_creator.utils.file_utils import normalize_disease_name
from config import Config

logger = logging.getLogger(__name__)

class KnowledgeBaseService:
    """
    Service for managing disease knowledge bases with MongoDB caching and local cleanup.
    """
    
    def __init__(self):
        """Initialize the knowledge base service."""
        self.mongo_client = None
        self.temp_dir = None
        self._temp_files = []  # Track temporary files for cleanup
        
    def _ensure_mongo_client(self):
        """Ensure MongoDB client is initialized."""
        if not self.mongo_client:
            try:
                self.mongo_client = KnowledgeBaseMongoClient()
                logger.info("MongoDB client initialized successfully")
            except Exception as e:
                logger.warning(f"Failed to initialize MongoDB client: {e}")
                self.mongo_client = None
    
    def _create_temp_directory(self) -> str:
        """Create a temporary directory for knowledge base files."""
        if not self.temp_dir:
            self.temp_dir = tempfile.mkdtemp(prefix="kb_creator_")
            logger.info(f"Created temporary directory: {self.temp_dir}")
        return self.temp_dir
    
    def _add_temp_file(self, filepath: str):
        """Add a file to the temporary files list for cleanup."""
        if filepath and os.path.exists(filepath):
            self._temp_files.append(filepath)
    
    def _cleanup_temp_files(self):
        """Clean up temporary files and directories."""
        # Clean up individual temporary files
        for temp_file in self._temp_files:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                    logger.debug(f"Removed temporary file: {temp_file}")
            except Exception as e:
                logger.warning(f"Failed to remove temporary file {temp_file}: {e}")
        
        self._temp_files.clear()
        
        # Clean up temporary directory
        if self.temp_dir and os.path.exists(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir)
                logger.info(f"Cleaned up temporary directory: {self.temp_dir}")
                self.temp_dir = None
            except Exception as e:
                logger.warning(f"Failed to cleanup temporary directory: {e}")
    
    def _cleanup_local_kb_files(self, disease_name: str):
        """
        Clean up local knowledge base files that may have been created during the process.
        
        Args:
            disease_name: Name of the disease
        """
        try:
            normalized_name = normalize_disease_name(disease_name)
            
            # Define potential local file paths that might have been created
            local_kb_dirs = [
                "knowledge_bases",  # Main project knowledge_bases directory
                os.path.join("kb_creator", "knowledge_bases"),  # kb_creator knowledge_bases
                "."  # Current directory
            ]
            
            for kb_dir in local_kb_dirs:
                if os.path.exists(kb_dir):
                    # Look for both scored and unscored knowledge base files
                    kb_file = os.path.join(kb_dir, f"{normalized_name}_kb.json")
                    scored_kb_file = os.path.join(kb_dir, f"{normalized_name}_kb_scored.json")
                    
                    for file_path in [kb_file, scored_kb_file]:
                        if os.path.exists(file_path):
                            try:
                                os.remove(file_path)
                                logger.info(f"Cleaned up local knowledge base file: {file_path}")
                            except Exception as e:
                                logger.warning(f"Failed to remove local KB file {file_path}: {e}")
        
        except Exception as e:
            logger.warning(f"Error during local KB file cleanup: {e}")
    
    def get_or_create_knowledge_base(self, disease_name: str) -> Optional[Dict]:
        """
        Get or create a knowledge base for a disease with MongoDB caching.
        
        Args:
            disease_name: Name of the disease
            
        Returns:
            Dictionary containing the scored knowledge base, or None if failed
        """
        try:
            # Step 1: Check MongoDB for existing scored knowledge base
            logger.info(f"Checking MongoDB for existing knowledge base: {disease_name}")
            self._ensure_mongo_client()
            
            if self.mongo_client and self.mongo_client.knowledge_base_exists(disease_name):
                logger.info(f"Found existing knowledge base in MongoDB for: {disease_name}")
                kb = self.mongo_client.get_knowledge_base(disease_name)
                if kb:
                    logger.info(f"Successfully retrieved knowledge base from MongoDB")
                    return kb
                else:
                    logger.warning(f"Failed to retrieve knowledge base from MongoDB")
            
            # Step 2: Create new knowledge base if not found in MongoDB
            logger.info(f"Creating new knowledge base for: {disease_name}")
            return self._create_and_cache_knowledge_base(disease_name)
            
        except Exception as e:
            logger.error(f"Error in get_or_create_knowledge_base: {e}")
            return None
        finally:
            # Always cleanup temp files and local KB files
            self._cleanup_temp_files()
            self._cleanup_local_kb_files(disease_name)
    
    def _create_and_cache_knowledge_base(self, disease_name: str) -> Optional[Dict]:
        """
        Create a new knowledge base and cache it in MongoDB.
        
        Args:
            disease_name: Name of the disease
            
        Returns:
            Dictionary containing the scored knowledge base, or None if failed
        """
        temp_dir = None
        try:
            # Create temporary directory for knowledge base creation
            temp_dir = self._create_temp_directory()
            
            # Step 1: Create unscored knowledge base using kb_creator
            logger.info(f"Creating unscored knowledge base for: {disease_name}")
            kb = create_and_save_knowledge_base(
                disease_name=disease_name,
                output_dir=temp_dir
            )
            
            if not kb:
                logger.error(f"Failed to create knowledge base for: {disease_name}")
                return None
            
            # Step 2: Score the knowledge base
            logger.info(f"Scoring knowledge base for: {disease_name}")
            normalized_name = normalize_disease_name(disease_name)
            kb_file = os.path.join(temp_dir, f"{normalized_name}_kb.json")
            
            if not os.path.exists(kb_file):
                logger.error(f"Knowledge base file not found: {kb_file}")
                return None
            
            # Track the KB file for cleanup
            self._add_temp_file(kb_file)
            
            scored_kb = score_knowledge_base(kb_file)
            
            if not scored_kb:
                logger.error(f"Failed to score knowledge base for: {disease_name}")
                return None
            
            logger.info(f"Successfully scored knowledge base for: {disease_name}")
            
            # Step 3: Store in MongoDB
            self._cache_knowledge_base(disease_name, scored_kb)
            
            return scored_kb
            
        except Exception as e:
            logger.error(f"Error creating and caching knowledge base: {e}")
            return None
    
    def _cache_knowledge_base(self, disease_name: str, scored_kb: Dict):
        """
        Cache the scored knowledge base in MongoDB.
        
        Args:
            disease_name: Name of the disease
            scored_kb: Scored knowledge base dictionary
        """
        try:
            self._ensure_mongo_client()
            
            if self.mongo_client:
                if self.mongo_client.store_knowledge_base(disease_name, scored_kb):
                    logger.info(f"Successfully cached knowledge base in MongoDB for: {disease_name}")
                else:
                    logger.warning(f"Failed to cache knowledge base in MongoDB for: {disease_name}")
            else:
                logger.warning("MongoDB client not available, skipping caching")
                
        except Exception as e:
            logger.warning(f"Error caching knowledge base in MongoDB: {e}")
    
    def get_knowledge_base_stats(self) -> Dict:
        """
        Get statistics about cached knowledge bases.
        
        Returns:
            Dictionary with statistics
        """
        try:
            self._ensure_mongo_client()
            
            if self.mongo_client:
                stats = self.mongo_client.get_collection_stats()
                diseases = self.mongo_client.get_all_diseases()
                
                return {
                    "total_knowledge_bases": stats.get("total_documents", 0),
                    "diseases": diseases,
                    "database": stats.get("database_name", "N/A"),
                    "collection": stats.get("collection_name", "N/A"),
                    "recent_entries": stats.get("recent_entries", [])
                }
            else:
                return {
                    "total_knowledge_bases": 0,
                    "diseases": [],
                    "database": "N/A",
                    "collection": "N/A",
                    "recent_entries": [],
                    "error": "MongoDB not available"
                }
                
        except Exception as e:
            logger.error(f"Error getting knowledge base stats: {e}")
            return {
                "error": str(e)
            }
    
    def delete_knowledge_base(self, disease_name: str) -> bool:
        """
        Delete a knowledge base from MongoDB cache.
        
        Args:
            disease_name: Name of the disease
            
        Returns:
            True if deleted successfully, False otherwise
        """
        try:
            self._ensure_mongo_client()
            
            if self.mongo_client:
                normalized_name = normalize_disease_name(disease_name)
                result = self.mongo_client.collection.delete_one(
                    {"disease_normalized": normalized_name}
                )
                
                if result.deleted_count > 0:
                    logger.info(f"Successfully deleted knowledge base for: {disease_name}")
                    return True
                else:
                    logger.warning(f"No knowledge base found to delete for: {disease_name}")
                    return False
            else:
                logger.warning("MongoDB client not available")
                return False
                
        except Exception as e:
            logger.error(f"Error deleting knowledge base: {e}")
            return False
    
    def close(self):
        """Close the service and cleanup resources."""
        try:
            if self.mongo_client:
                self.mongo_client.close()
                self.mongo_client = None
                
            self._cleanup_temp_files()
            
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")

# Global service instance
_kb_service = None

def get_kb_service():
    """Get or create the global KnowledgeBaseService instance."""
    global _kb_service
    if _kb_service is None:
        _kb_service = KnowledgeBaseService()
    return _kb_service

def get_or_create_knowledge_base(disease_name: str) -> Optional[Dict]:
    """
    Convenience function to get or create a knowledge base.
    
    Args:
        disease_name: Name of the disease
        
    Returns:
        Dictionary containing the scored knowledge base, or None if failed
    """
    service = get_kb_service()
    return service.get_or_create_knowledge_base(disease_name) 