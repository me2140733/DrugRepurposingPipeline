"""
Base analyzer class with modifications to include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from abc import ABC, abstractmethod
from db.neo4j_client import Neo4jClient
from utils.logging_utils import setup_logging

logger = setup_logging("BaseAnalyzer")

class BaseAnalyzer(ABC):
    """
    Abstract base class for drug repurposing analyzers.
    Provides common functionality and defines the interface that all analyzers must implement.
    """
    
    def __init__(self, neo4j_client=None):
        """
        Initialize the analyzer with a Neo4j client.
        
        Args:
            neo4j_client (Neo4jClient, optional): Neo4j client instance. 
                If None, a new client will be created.
        """
        self.db = neo4j_client if neo4j_client else Neo4jClient()
        
    def close(self):
        """Close database connections."""
        if hasattr(self, 'db') and self.db:
            self.db.close()
    
    def get_indication_drugs(self, disease_name):
        """
        Get existing indication drugs for a disease.
        
        Args:
            disease_name (str): The disease name to query
            
        Returns:
            set: Set of drug names that are current indications
        """
        # Updated to use the specific 'indication' relationship 
        # instead of INTERACTS_WITH with relation='indication'
        indications_query = """
        MATCH (d:disease {name: $disease_name})-[r:indication]->(drug:drug)
        RETURN collect(drug.name) as indication_drugs
        """
        
        indication_results = self.db.execute_query(indications_query, {'disease_name': disease_name})
        indication_drugs = set(indication_results[0]['indication_drugs'] if indication_results else [])
        logger.info(f"Found {len(indication_drugs)} existing indication drugs for {disease_name}")
        
        return indication_drugs
    
    @abstractmethod
    def get_candidates(self, disease_name, **kwargs):
        """
        Abstract method to get drug candidates using a specific approach.
        Must be implemented by subclasses.
        
        Args:
            disease_name (str): The disease to analyze
            **kwargs: Additional arguments specific to each analyzer
            
        Returns:
            Various: Analyzer-specific candidate data
        """
        pass
    
    @abstractmethod
    def score_candidates(self, candidates_data, max_candidates=500, include_indications=True, **kwargs):
        """
        Abstract method to score drug candidates using a specific approach.
        Must be implemented by subclasses.
        
        Args:
            candidates_data: Analyzer-specific candidate data from get_candidates()
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            **kwargs: Additional arguments specific to each analyzer
            
        Returns:
            list: Scored drug candidates
        """
        pass
    
    def analyze(self, disease_name, max_candidates=500, include_indications=True, **kwargs):
        """
        Run the complete analysis pipeline: get candidates and score them.
        
        Args:
            disease_name (str): The disease to analyze
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            **kwargs: Additional parameters passed to get_candidates and score_candidates
            
        Returns:
            Various: Scored drug candidates (format depends on implementation)
        """
        logger.info(f"Running {self.__class__.__name__} analysis for {disease_name}")
        candidates_data = self.get_candidates(disease_name, include_indications=include_indications, **kwargs)
        results = self.score_candidates(candidates_data, max_candidates, include_indications=include_indications, **kwargs)
        return results