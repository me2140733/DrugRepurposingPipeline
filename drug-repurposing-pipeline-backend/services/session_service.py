from datetime import datetime
import uuid
import logging
import queue

logger = logging.getLogger(__name__)

# Global event queue for SSE
event_queues = {}

def init_session_tracking(app):
    """Initialize session state tracking for the app"""
    if not hasattr(app, 'session_states'):
        app.session_states = {}

def update_session_state(app, session_id, **kwargs):
    """Update session state with provided values"""
    if not hasattr(app, 'session_states'):
        app.session_states = {}
    
    if session_id not in app.session_states:
        app.session_states[session_id] = {}
    
    # Update provided values
    for key, value in kwargs.items():
        app.session_states[session_id][key] = value
    
    # Add timestamp
    app.session_states[session_id]['lastUpdated'] = datetime.now().isoformat()

def send_update(app, session_id, event_type, message, data=None, progress=None):
    """Send update to the client via the event queue and update session state"""
    if session_id not in event_queues:
        logger.warning(f"Queue for session {session_id} not found")
        return
        
    payload = {
        "event": event_type,
        "message": message
    }
    
    if data:
        payload["data"] = data
        
    if progress is not None:
        payload["progress"] = progress
        
        # Update session state with progress
        update_session_state(
            app,
            session_id,
            progress=progress
        )
    
    # Update session state based on event type
    if event_type == "stage_update":
        update_session_state(
            app,
            session_id,
            currentStage=message,
            isProcessing=True
        )
    elif event_type == "complete":
        update_session_state(
            app,
            session_id,
            isProcessing=False,
            isReady=True,
            progress=100
        )
    elif event_type == "error":
        update_session_state(
            app,
            session_id,
            isProcessing=False
        )
        
    event_queues[session_id].put(payload)
    logger.info(f"Sent {event_type} update to session {session_id}: {message}")

def generate_session_id():
    """Generate a unique ID for the session"""
    return str(uuid.uuid4())

def create_session(session_id=None):
    """Create a new session with optional custom ID"""
    session_id = session_id or generate_session_id()
    event_queues[session_id] = queue.Queue()
    return session_id

def delete_session(app, session_id):
    """Delete a session and its resources"""
    # Clean up event queue
    if session_id in event_queues:
        del event_queues[session_id]
    
    # Clean up session state
    if hasattr(app, 'session_states') and session_id in app.session_states:
        del app.session_states[session_id]
        
    # Clean up RAG agent if exists
    if f'session_{session_id}' in app.config:
        del app.config[f'session_{session_id}']
        
    return True

def get_session_state(app, session_id):
    """Get current session state"""
    if hasattr(app, 'session_states') and session_id in app.session_states:
        return app.session_states[session_id]
    return {}