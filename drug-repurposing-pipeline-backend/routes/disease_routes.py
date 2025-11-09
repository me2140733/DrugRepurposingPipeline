from flask import request, jsonify
import logging
from db.neo4j_client import Neo4jClient
from services.repurpose_service import DrugRepurposingService
from config import Config

logger = logging.getLogger(__name__)

def register_disease_routes(app):
    """Register routes for disease suggestion functionality"""
    
    @app.route('/api/disease-suggestions', methods=['GET'])
    def get_disease_suggestions():
        """
        Get similar disease suggestions based on a search term using vector similarity
        """
        neo4j_client = None
        try:
            # Get search term from query parameters
            search_term = request.args.get('query', '')
            
            if not search_term:
                return jsonify({"error": "Search term is required"}), 400
            
            # Initialize repurposing service for using vector search
            from services.txgnn_service import TXGNNService
            txgnn_service = TXGNNService(
                base_url=Config.TXGNN_BASE_URL,
                client_id=Config.TXGNN_CLIENT_ID,
                client_secret=Config.TXGNN_CLIENT_SECRET,
                username=Config.TXGNN_USERNAME,
                password=Config.TXGNN_PASSWORD
            )
            repurpose_service = DrugRepurposingService(txgnn_service)
            
            # Find diseases using vector similarity
            vector_similar_diseases = repurpose_service.find_similar_diseases_by_vector(search_term, top_k=10)
            
            # Create Neo4j client for database verification
            neo4j_client = Neo4jClient()
            
            # Get list of disease names from vector results
            vector_disease_names = [d['name'] for d in vector_similar_diseases]
            
            # Check which diseases exist in our KG - UPDATED to use 'disease' (lowercase) label
            existing_diseases_query = """
            MATCH (d:disease)
            WHERE d.name IN $disease_names
            RETURN d.name as name
            """
            
            existing_diseases = neo4j_client.execute_query(
                existing_diseases_query,
                {'disease_names': vector_disease_names}
            )
            
            existing_disease_names = [d['name'] for d in existing_diseases]
            logger.info(f"Found {len(existing_disease_names)} similar diseases in our KG")
            
            # Create response with available diseases
            all_suggestions = []
            
            # Add vector results (with availability status)
            for d in vector_similar_diseases:
                suggestion = {
                    'id': f"vector_{d['name']}",
                    'name': d['name'],
                    'description': f"Match found via disease database. Source: {d.get('source', 'Unknown')}",
                    'score': d['score'],
                    'available': d['name'] in existing_disease_names,
                    'match_type': 'vector'
                }
                all_suggestions.append(suggestion)
            
            return jsonify({
                "search_term": search_term,
                "suggestions": all_suggestions,
                "available_count": sum(1 for s in all_suggestions if s['available']),
                "vector_results_count": len(vector_similar_diseases)
            })
                
        except Exception as e:
            logger.error(f"Error getting disease suggestions: {str(e)}", exc_info=True)
            return jsonify({"error": str(e)}), 500
        
        finally:
            if neo4j_client:
                neo4j_client.close()