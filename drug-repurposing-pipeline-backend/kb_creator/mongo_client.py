#!/usr/bin/env python3
"""
MongoDB Atlas client for storing and retrieving scored knowledge bases.
"""

import os
import json
from datetime import datetime
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, DuplicateKeyError
from kb_creator.utils.logging_utils import setup_logging
from kb_creator.utils.file_utils import normalize_disease_name

logger = setup_logging("MongoClient")

class KnowledgeBaseMongoClient:
    """
    Client for interacting with MongoDB Atlas to store and retrieve scored knowledge bases.
    """
    
    def __init__(self, connection_string=None):
        """
        Initialize MongoDB client.
        
        Args:
            connection_string (str, optional): MongoDB connection string. 
                                             Defaults to MONGO_URI environment variable.
        """
        self.connection_string = connection_string or os.getenv('MONGO_URI')
        
        if not self.connection_string:
            raise ValueError("Missing MongoDB connection string. Provide through constructor or MONGO_URI environment variable.")
        
        self.client = None
        self.db = None
        self.collection = None
        
        # Database and collection names
        self.db_name = "knowledge_bases"
        self.collection_name = "disease_entity_scores"
        
        self._connect()
    
    def _connect(self):
        """Establish connection to MongoDB Atlas."""
        try:
            self.client = MongoClient(self.connection_string)
            # Test the connection
            self.client.admin.command('ping')
            
            self.db = self.client[self.db_name]
            self.collection = self.db[self.collection_name]
            
            # Create index on disease_normalized for faster queries
            self.collection.create_index("disease_normalized", unique=True)
            
            logger.info(f"Connected to MongoDB Atlas database: {self.db_name}")
            
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB Atlas: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Error setting up MongoDB connection: {str(e)}")
            raise
    
    def close(self):
        """Close the MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")
    
    def knowledge_base_exists(self, disease_name):
        """
        Check if a scored knowledge base exists for the given disease.
        
        Args:
            disease_name (str): Disease name to check
            
        Returns:
            bool: True if knowledge base exists, False otherwise
        """
        try:
            normalized_name = normalize_disease_name(disease_name)
            
            result = self.collection.find_one(
                {"disease_normalized": normalized_name},
                {"_id": 1}  # Only return the _id field for efficiency
            )
            
            exists = result is not None
            
            if exists:
                logger.info(f"✓ Scored knowledge base found for '{disease_name}' in MongoDB")
            else:
                logger.info(f"✗ No scored knowledge base found for '{disease_name}' in MongoDB")
            
            return exists
            
        except Exception as e:
            logger.error(f"Error checking knowledge base existence: {str(e)}")
            return False
    
    def get_knowledge_base(self, disease_name):
        """
        Retrieve a scored knowledge base for the given disease.
        
        Args:
            disease_name (str): Disease name to retrieve
            
        Returns:
            dict or None: Knowledge base data if found, None otherwise
        """
        try:
            normalized_name = normalize_disease_name(disease_name)
            
            result = self.collection.find_one(
                {"disease_normalized": normalized_name}
            )
            
            if result:
                # Remove MongoDB-specific fields from the returned data
                kb_data = result.copy()
                kb_data.pop('_id', None)
                kb_data.pop('disease_normalized', None)
                kb_data.pop('created_at', None)
                kb_data.pop('updated_at', None)
                
                logger.info(f"Retrieved scored knowledge base for '{disease_name}' from MongoDB")
                return kb_data
            else:
                logger.warning(f"No scored knowledge base found for '{disease_name}' in MongoDB")
                return None
                
        except Exception as e:
            logger.error(f"Error retrieving knowledge base: {str(e)}")
            return None
    
    def store_knowledge_base(self, disease_name, knowledge_base_data):
        """
        Store a scored knowledge base in MongoDB.
        
        Args:
            disease_name (str): Disease name
            knowledge_base_data (dict): Scored knowledge base data
            
        Returns:
            bool: True if successfully stored, False otherwise
        """
        try:
            normalized_name = normalize_disease_name(disease_name)
            
            # Prepare the document for MongoDB
            document = knowledge_base_data.copy()
            document.update({
                "disease_normalized": normalized_name,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            })
            
            # Use upsert to either insert new or update existing
            result = self.collection.replace_one(
                {"disease_normalized": normalized_name},
                document,
                upsert=True
            )
            
            if result.upserted_id or result.modified_count > 0:
                action = "stored" if result.upserted_id else "updated"
                logger.info(f"Successfully {action} scored knowledge base for '{disease_name}' in MongoDB")
                return True
            else:
                logger.warning(f"No changes made when storing knowledge base for '{disease_name}'")
                return False
                
        except DuplicateKeyError:
            logger.error(f"Duplicate key error when storing knowledge base for '{disease_name}'")
            return False
        except Exception as e:
            logger.error(f"Error storing knowledge base: {str(e)}")
            return False
    
    def get_all_diseases(self):
        """
        Get a list of all diseases with stored knowledge bases.
        
        Returns:
            list: List of disease names
        """
        try:
            diseases = self.collection.distinct("disease")
            logger.info(f"Found {len(diseases)} diseases with stored knowledge bases")
            return diseases
        except Exception as e:
            logger.error(f"Error retrieving disease list: {str(e)}")
            return []
    
    def get_collection_stats(self):
        """
        Get statistics about the knowledge base collection.
        
        Returns:
            dict: Collection statistics
        """
        try:
            stats = {
                "total_documents": self.collection.count_documents({}),
                "database_name": self.db_name,
                "collection_name": self.collection_name
            }
            
            # Get sample of recent entries
            recent_entries = list(self.collection.find(
                {},
                {"disease": 1, "created_at": 1, "_id": 0}
            ).sort("created_at", -1).limit(5))
            
            stats["recent_entries"] = recent_entries
            
            return stats
        except Exception as e:
            logger.error(f"Error retrieving collection stats: {str(e)}")
            return {} 