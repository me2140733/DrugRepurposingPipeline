from flask import Response
import json
import time
import queue
import logging
from services.session_service import event_queues

logger = logging.getLogger(__name__)

def register_events_routes(app):
    """Register routes for SSE event streams"""
    
    @app.route('/api/events/<session_id>', methods=['GET'])
    def event_stream(session_id):
        """SSE endpoint to stream events to the client"""
        def generate():
            if session_id not in event_queues:
                yield f"data: {json.dumps({'event': 'error', 'message': 'Session not found'})}\n\n"
                return
                
            q = event_queues[session_id]
            
            # Send initial connection established event
            yield f"data: {json.dumps({'event': 'connected', 'message': 'Connection established'})}\n\n"
            
            try:
                # Keep the connection open and stream events
                while True:
                    try:
                        # Try to get an event with a timeout
                        event = q.get(timeout=30)
                        yield f"data: {json.dumps(event)}\n\n"
                    except queue.Empty:
                        # Send a heartbeat to keep the connection alive
                        yield f"data: {json.dumps({'event': 'heartbeat'})}\n\n"
                        
                    # Brief pause to avoid maxing out CPU
                    time.sleep(0.1)
            except GeneratorExit:
                # Client disconnected - clean up if needed
                logger.info(f"Client disconnected from event stream for session {session_id}")
                    
        return Response(generate(), mimetype='text/event-stream')