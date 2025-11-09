from flask import request, jsonify
from services.query_service import start_query_process
from services.session_service import create_session, update_session_state

def register_query_routes(app):
    """Register routes for research query functionality"""
    
    @app.route('/api/query', methods=['POST'])
    def start_query_process_route():
        data = request.json
        query = data.get('query')
        max_papers = data.get('max_papers')  # Get max_papers from request or use default
        
        if not query:
            return jsonify({"error": "No query provided"}), 400
        
        # Create session and start processing
        session_id = create_session()
        
        # Update session state with query and max_papers
        update_session_state(
            app,
            session_id,
            isProcessing=True,
            isReady=False,
            progress=0,
            currentStage="Initializing",
            query=query,
            max_papers=max_papers
        )
        
        # Start the query processing
        start_query_process(app, query, max_papers, session_id)
        
        # Return the session ID to the client for event streaming
        return jsonify({"session_id": session_id})
    
    @app.route('/api/validate-session/<session_id>', methods=['GET'])
    def validate_session_route(session_id):
        """Validate if a session exists and is still active"""
        # Import here to avoid circular imports
        from services.session_service import event_queues, get_session_state
        
        # Check if session exists in our tracking
        session_exists = session_id in event_queues
        
        # Check if session exists in app config (for the RAG agent)
        session_data = None
        if f'session_{session_id}' in app.config:
            session_data = app.config[f'session_{session_id}']
        
        # Get session state tracker if it exists
        session_state = get_session_state(app, session_id)
        
        # If neither exists, the session is invalid
        if not session_exists and not session_data and not session_state:
            # Use 200 instead of 404 to prevent frontend errors during normal operation
            return jsonify({
                "valid": False,
                "message": "Session not found or expired"
            })
        
        # Return session status information
        return jsonify({
            "valid": True,
            "status": {
                "isReady": session_state.get('isReady', False) if session_state else (session_data is not None),
                "isProcessing": session_state.get('isProcessing', False),
                "progress": session_state.get('progress', 0),
                "currentStage": session_state.get('currentStage', ""),
            },
            "message": "Session is valid"
        })
        
    @app.route('/api/cancel/<session_id>', methods=['POST'])
    def cancel_operation_route(session_id):
        """Cancel ongoing operations for a session"""
        try:
            # Import to avoid circular imports
            from utils.cleanup_utils import cleanup
            from services.session_service import delete_session
            
            # Run cleanup to handle both index and downloaded papers
            cleanup(app, session_id)
            
            # Delete session data
            delete_session(app, session_id)
            
            return jsonify({"success": True, "message": "Operation canceled"})
        except Exception as e:
            error_msg = f"Error canceling operation: {str(e)}"
            app.logger.error(error_msg)
            return jsonify({"success": False, "error": error_msg}), 500