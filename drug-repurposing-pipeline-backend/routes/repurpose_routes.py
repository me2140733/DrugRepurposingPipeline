from flask import request, jsonify
import logging
from services.repurpose_service import DrugRepurposingService
from config import Config

logger = logging.getLogger(__name__)

def register_repurpose_routes(app, txgnn_service):
    """Register routes for drug repurposing functionality"""
    
    # Initialize the service
    repurpose_service = DrugRepurposingService(txgnn_service)
    
    @app.route('/api/repurpose', methods=['POST'])
    def drug_repurposing():
        """
        API endpoint to run drug repurposing analysis with TXGNN, GPT, and qualitative analysis integration
        """
        try:
            data = request.get_json()
            disease_name = data.get('disease', '')
            
            if not disease_name:
                return jsonify({"error": "Disease name is required"}), 400
            
            # Verify disease exists
            disease_exists, suggestions = repurpose_service.verify_disease_exists(disease_name)
            
            if not disease_exists:
                if suggestions:
                    return jsonify({
                        "error": f"Disease '{disease_name}' not found in our knowledge graph.",
                        "suggestions": suggestions,
                        "message": "Please try one of the suggested diseases."
                    }), 404
                else:
                    return jsonify({
                        "error": f"Disease '{disease_name}' not found in our knowledge graph and no similar diseases found.",
                        "message": "Please try a different disease name."
                    }), 404
            
            # Get parameters
            max_candidates = data.get('max_candidates', 500)
            use_gpt = data.get('use_gpt', True)
            gpt_model = data.get('gpt_model', 'gpt-4o')
            use_txgnn = data.get('use_txgnn', True)
            txgnn_model = data.get('txgnn_model', 'Full Graph Model')
            include_indications = data.get('include_indications', True)
            # New parameter for qualitative analysis
            apply_qualitative = data.get('apply_qualitative', True)
            
            # Always use weights from server config
            gpt_weight = Config.GPT_WEIGHT
            txgnn_weight = Config.TXGNN_WEIGHT
            
            # Log the received parameters
            logger.info(f"Repurposing request for disease: {disease_name}")
            logger.info(f"Parameters: max_candidates={max_candidates}, use_gpt={use_gpt}, use_txgnn={use_txgnn}, apply_qualitative={apply_qualitative}")
            logger.info(f"Using server-defined weights: gpt_weight={gpt_weight}, txgnn_weight={txgnn_weight}")
            
            # Run analysis
            results = repurpose_service.analyze_disease(
                disease_name=disease_name,
                max_candidates=max_candidates,
                use_gpt=use_gpt,
                gpt_model=gpt_model,
                gpt_weight=gpt_weight,
                use_txgnn=use_txgnn,
                txgnn_model=txgnn_model,
                txgnn_weight=txgnn_weight,
                include_indications=include_indications,
                apply_qualitative=apply_qualitative
            )
            
            return jsonify(results)
            
        except Exception as e:
            logger.error(f"Error in API execution: {str(e)}", exc_info=True)
            return jsonify({"error": str(e)}), 500

    @app.route('/api/knowledge-base/<disease_name>', methods=['GET'])
    def get_knowledge_base(disease_name):
        """
        API endpoint to retrieve the disease knowledge base created during qualitative analysis
        """
        try:
            from services.kb_service import get_or_create_knowledge_base
            
            # Get the knowledge base for the disease
            kb = get_or_create_knowledge_base(disease_name)
            
            if not kb:
                return jsonify({
                    "error": f"Knowledge base for '{disease_name}' not found. Try running repurposing first."
                }), 404
            
            return jsonify({
                "disease": disease_name,
                "knowledge_base": kb
            })
            
        except Exception as e:
            logger.error(f"Error retrieving knowledge base: {str(e)}", exc_info=True)
            return jsonify({"error": str(e)}), 500

    @app.route('/api/knowledge-base/stats', methods=['GET'])
    def get_knowledge_base_stats():
        """
        API endpoint to get statistics about cached knowledge bases
        """
        try:
            from services.kb_service import get_kb_service
            
            service = get_kb_service()
            stats = service.get_knowledge_base_stats()
            
            return jsonify(stats)
            
        except Exception as e:
            logger.error(f"Error getting knowledge base stats: {str(e)}", exc_info=True)
            return jsonify({"error": str(e)}), 500

    @app.route('/api/knowledge-base/<disease_name>', methods=['DELETE'])
    def delete_knowledge_base(disease_name):
        """
        API endpoint to delete a cached knowledge base
        """
        try:
            from services.kb_service import get_kb_service
            
            service = get_kb_service()
            success = service.delete_knowledge_base(disease_name)
            
            if success:
                return jsonify({
                    "message": f"Knowledge base for '{disease_name}' deleted successfully"
                })
            else:
                return jsonify({
                    "error": f"Knowledge base for '{disease_name}' not found"
                }), 404
            
        except Exception as e:
            logger.error(f"Error deleting knowledge base: {str(e)}", exc_info=True)
            return jsonify({"error": str(e)}), 500