import requests
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)

class OpenTargetsEntityEnhancer:
    """
    Service for accessing Open Targets Platform API
    """
    def __init__(self):
        self.api_url = 'https://api.platform.opentargets.org/api/v4/graphql'
    
    def _execute_query(self, query: str, variables: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Execute a GraphQL query against the Open Targets API
        """
        try:
            response = requests.post(
                self.api_url,
                json={'query': query, 'variables': variables or {}}
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Error querying Open Targets API: {e}")
            raise

    def search_entity_all_types(
        self,
        search_term: str,
        entity_names: Optional[List[str]] = None,
        page_size: int = 25
    ) -> Dict[str, Any]:
        """
        Search for entities with pagination and entity filtering

        Args:
            search_term (str): Main search term
            entity_names (List[str], optional): List of entity names to filter by
            page_size (int): Maximum number of results to return
            
        Returns:
            Dict[str, Any]: Response from the GraphQL server
        """
        query_string = """
        query searchEntity($searchTerm: String!, $entityNames: [String!], $index: Int!, $size: Int!) {
            search(queryString: $searchTerm, entityNames: $entityNames, page: {index: $index, size: $size}) {
                hits {
                    id
                    name
                    entity
                    description
                    score
                }
                total
            }
        }
        """
        
        # Prepare variables
        variables = {
            "searchTerm": search_term,
            "index": 0,
            "size": page_size
        }
        
        # Add optional parameters if provided
        if entity_names:
            variables["entityNames"] = entity_names
            
        return self._execute_query(query_string, variables)

    def find_similar_diseases(self, disease_name: str, max_results: int = 25) -> List[Dict[str, Any]]:
        """
        Find diseases similar to the provided name
        
        Args:
            disease_name (str): Disease name to search for
            max_results (int): Maximum number of results to return
            
        Returns:
            List[Dict]: List of similar disease objects with id, name, score
        """
        try:
            results = self.search_entity_all_types(
                search_term=disease_name, 
                entity_names=["disease"],
                page_size=max_results
            )
            
            if 'data' in results and 'search' in results['data']:
                hits = results['data']['search']['hits']
                return [{
                    'id': hit.get('id', ''),
                    'name': hit.get('name', ''),
                    'description': hit.get('description', ''),
                    'score': hit.get('score', 0)
                } for hit in hits]
            return []
            
        except Exception as e:
            logger.error(f"Error finding similar diseases: {e}")
            return []