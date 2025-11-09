import os
import shutil
import logging
from services.vector_store import VectorStore
from services.session_service import send_update
from config import Config

logger = logging.getLogger(__name__)

def cleanup(app, session_id):
    """Cleanup function to delete index and temporary session files"""
    try:
        # Get session data from state
        session_data = app.session_states.get(session_id, {})
        index_name = session_data.get("index_name")
        session_dir = session_data.get("session_dir")
        
        # Clean up vector index
        if index_name:
            send_update(app, session_id, "status_update", f"Cleaning up - deleting vector index {index_name}")
            try:
                vector_store = VectorStore(Config.PINECONE_API_KEY, Config.PINECONE_ENV)
                vector_store.index_name = index_name
                vector_store.delete_index()
                logger.info(f"Successfully deleted vector index: {index_name}")
            except Exception as e:
                logger.error(f"Error deleting vector index {index_name}: {e}")
        
        # Clean up session directory with downloaded papers
        if session_dir and os.path.exists(session_dir):
            send_update(app, session_id, "status_update", f"Cleaning up session directory: {session_dir}")
            try:
                shutil.rmtree(session_dir)
                logger.info(f"Successfully deleted session directory: {session_dir}")
            except Exception as e:
                logger.error(f"Error removing session directory {session_dir}: {e}")
            
        send_update(app, session_id, "status_update", "Cleanup completed")
            
    except Exception as e:
        error_msg = f"Error during cleanup: {str(e)}"
        logger.error(error_msg)
        send_update(app, session_id, "error", error_msg)