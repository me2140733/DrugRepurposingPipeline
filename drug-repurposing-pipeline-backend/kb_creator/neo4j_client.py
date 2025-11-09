"""
Neo4j database client for interacting with PrimeKG knowledge graph.
"""
from neo4j import GraphDatabase
import os
from kb_creator.utils.logging_utils import setup_logging

logger = setup_logging("Neo4jClient")

class Neo4jClient:
    """
    Client for interacting with a Neo4j database instance.
    Handles connection management and query execution.
    """
    
    def __init__(self, uri=None, username=None, password=None):
        """
        Initialize Neo4j client with connection parameters.
        
        Args:
            uri (str, optional): Neo4j URI. Defaults to NEO4J_URI environment variable.
            username (str, optional): Neo4j username. Defaults to NEO4J_USERNAME environment variable.
            password (str, optional): Neo4j password. Defaults to NEO4J_PASSWORD environment variable.
        """
        self.neo4j_uri = uri or os.getenv('NEO4J_URI')
        self.neo4j_username = username or os.getenv('NEO4J_USERNAME')
        self.neo4j_password = password or os.getenv('NEO4J_PASSWORD')

        # Validate credentials
        if not all([self.neo4j_uri, self.neo4j_username, self.neo4j_password]):
            raise ValueError("Missing required Neo4j credentials. Provide through constructor or environment variables.")
        
        self.driver = GraphDatabase.driver(
            self.neo4j_uri, 
            auth=(self.neo4j_username, self.neo4j_password)
        )
        logger.info(f"Connected to Neo4j database at {self.neo4j_uri}")

    def close(self):
        """Close the Neo4j connection."""
        if hasattr(self, 'driver') and self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")

    def execute_query(self, query, params=None):
        """
        Execute a Neo4j query and return results.
        
        Args:
            query (str): The Cypher query to execute
            params (dict, optional): Query parameters
            
        Returns:
            list: List of query results as dictionaries
        """
        try:
            with self.driver.session() as session:
                params = params or {}
                result = session.run(query, params)
                records = list(result)
                return [dict(record) for record in records]
                
        except Exception as e:
            logger.error(f"Error executing query: {str(e)}")
            return [] 