from flask import request, jsonify
import logging

logger = logging.getLogger(__name__)

def register_rag_routes(app):
    """Register routes for RAG Q&A functionality"""
    
    @app.route('/api/ask', methods=['POST'])
    def ask_question():
        data = request.json
        session_id = data.get('session_id')
        question = data.get('question')
        
        if not session_id or not question:
            return jsonify({"error": "Session ID and question required"}), 400
            
        if f'session_{session_id}' not in app.config:
            return jsonify({"error": "Session not found or expired"}), 404
        
        # Get the RAG agent from the session
        session_data = app.config[f'session_{session_id}']
        rag_agent = session_data.rag_agent
        
        try:
            # Process the question
            response = rag_agent.query(question)
            return jsonify(response)
        except Exception as e:
            logger.error(f"Error getting answer: {e}")
            return jsonify({"error": f"Error processing question: {str(e)}"}), 500