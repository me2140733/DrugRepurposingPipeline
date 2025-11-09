# services/txgnn_service.py

import requests
import base64
import logging
from typing import Dict, List, Optional
from config import Config

logger = logging.getLogger(__name__)

class TXGNNService:
    """
    Service for accessing the TXGNN API
    """
    def __init__(self, base_url, client_id, client_secret, username, password):
        """
        Initialize with authentication credentials
        """
        self.base_url = base_url
        self.client_id = client_id
        self.client_secret = client_secret
        self.username = username
        self.password = password
        self.access_token = None
    
    def get_access_token(self) -> Optional[str]:
        """
        Get OAuth2 access token from the API.
        """
        auth_url = f"{self.base_url}/auth/token"
        
        # Create basic auth header from client credentials
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {encoded_credentials}"
        }
        
        payload = {
            "grant_type": "password",
            "username": self.username,
            "password": self.password
        }
        
        try:
            response = requests.post(auth_url, headers=headers, data=payload)
            
            if response.status_code != 200:
                logger.error(f"Error getting TXGNN token: {response.status_code}")
                logger.error(response.text)
                return None
            
            token_data = response.json()
            print("token data is ", token_data["access_token"])
            self.access_token = token_data["access_token"]
            return self.access_token
            
        except Exception as e:
            logger.error(f"Exception getting TXGNN token: {e}")
            return None
    
    def get_drug_scores(self, disease_name: str, model: str = "Full Graph Model", relation: str = "indication", range_value: int = 200) -> List[Dict]:
        """
        Query the TXGNN API for drug scores for a specific disease.
        
        Args:
            disease_name: Target disease name
            model: TXGNN model to use
            relation: Relation type
            range_value: Number of results to return (max 200)
            
        Returns:
            List of dictionaries with drug names and scores
        """
        if not self.access_token:
            self.access_token = self.get_access_token()
            if not self.access_token:
                logger.error("Failed to get access token for TXGNN")
                return []
        
        query_url = f"{self.base_url}/api/txgnn_query"
        
        headers = {
            "Authorization": f"Bearer {self.access_token}"
        }
        
        params = {
            "selectModel": model,
            "disease_name": disease_name,
            "relation": relation,
            "_range": range_value
        }
        
        try:
            response = requests.get(query_url, headers=headers, params=params)
            
            if response.status_code != 200:
                logger.error(f"Error querying TXGNN API: {response.status_code}")
                logger.error(response.text)
                # Try refreshing the token once and retrying
                if response.status_code == 401:  # Unauthorized
                    self.access_token = self.get_access_token()
                    if self.access_token:
                        headers["Authorization"] = f"Bearer {self.access_token}"
                        response = requests.get(query_url, headers=headers, params=params)
                        if response.status_code != 200:
                            logger.error(f"Error querying TXGNN API after token refresh: {response.status_code}")
                            return []
                    else:
                        return []
                else:
                    return []
            
            result_data = response.json()
            print("result data is  ", result_data)
            return result_data.get("drugs", [])
            
        except Exception as e:
            logger.error(f"Exception querying TXGNN API: {e}")
            return []


def create_txgnn_score_map(txgnn_results: List[Dict]) -> Dict[str, float]:
    """
    Create a dictionary mapping drug names to their TXGNN scores.
    
    Args:
        txgnn_results: List of drug results from TXGNN
        
    Returns:
        Dictionary mapping drug names to scores
    """
    score_map = {}
    for drug_entry in txgnn_results:
        drug_name = drug_entry.get('drug')
        score = drug_entry.get('score', 0.0)
        if drug_name:
            score_map[drug_name] = float(score)
    return score_map


def integrate_txgnn_scores(
    kg_candidates: List[Dict], 
    txgnn_score_map: Dict[str, float], 
    txgnn_weight: float = None
) -> List[Dict]:
    """
    Integrate TXGNN scores with knowledge graph scores.
    
    Args:
        kg_candidates: List of drug candidates from knowledge graph
        txgnn_score_map: Dictionary mapping drug names to TXGNN scores
        txgnn_weight: Weight to give TXGNN scores (0.0-1.0)
        
    Returns:
        List of drug candidates with integrated scores
    """
    # Use config weight if not provided
    if txgnn_weight is None:
        txgnn_weight = Config.TXGNN_WEIGHT
        
    kg_weight = 1.0 - txgnn_weight
    
    enhanced_candidates = []
    
    for candidate in kg_candidates:
        drug_name = candidate.get('drug')
        # Get the original score
        original_score = candidate.get('combined_score', candidate.get('score', 0.0))
        
        # Get TXGNN score if available, otherwise 0
        txgnn_score = txgnn_score_map.get(drug_name, 0.0)
        
        # Calculate weighted combined score
        new_score = (original_score * kg_weight) + (txgnn_score * txgnn_weight)
        
        # Create a copy of the candidate with the new score
        new_candidate = candidate.copy()
        new_candidate['original_score'] = original_score
        new_candidate['txgnn_score'] = txgnn_score
        new_candidate['combined_score'] = new_score
        
        # Add to the evidence types if not already present
        if 'evidence_types' in new_candidate and isinstance(new_candidate['evidence_types'], list):
            if 'txgnn' not in new_candidate['evidence_types']:
                new_candidate['evidence_types'].append('txgnn')
        else:
            new_candidate['evidence_types'] = ['txgnn']
            
        # Add to method scores
        if 'method_scores' in new_candidate and isinstance(new_candidate['method_scores'], dict):
            new_candidate['method_scores']['txgnn'] = txgnn_score
        else:
            new_candidate['method_scores'] = {'txgnn': txgnn_score}
            
        enhanced_candidates.append(new_candidate)
    
    # Sort by the new combined score
    enhanced_candidates.sort(key=lambda x: x['combined_score'], reverse=True)
    
    return enhanced_candidates