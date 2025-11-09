from flask import Flask
from flask_cors import CORS
import logging
import os
from dotenv import load_dotenv

# Import route modules
from routes import register_routes

# Import services
from services.session_service import init_session_tracking
from services.txgnn_service import TXGNNService
from config import Config

# Load environment variables from .env file
load_dotenv()

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Initialize TXGNN service
txgnn_service = TXGNNService(
    base_url=Config.TXGNN_BASE_URL,
    client_id=Config.TXGNN_CLIENT_ID,
    client_secret=Config.TXGNN_CLIENT_SECRET,
    username=Config.TXGNN_USERNAME,
    password=Config.TXGNN_PASSWORD
)

# Create and configure the Flask app
def create_app():
    app = Flask(__name__)
    
    CORS(app, 
         origins=["http://localhost:5173", "https://bionexus.renaiscentuae.com", "https://jolly-dune-03ec25700.6.azurestaticapps.net"],
         supports_credentials=True,
         allow_headers=["Content-Type", "Authorization", "Accept"],
         methods=["GET", "POST", "OPTIONS"])
    
    # Initialize session tracking
    init_session_tracking(app)
    
    # Register all routes
    register_routes(app, txgnn_service)
    
    return app

# Create app instance at module level for Gunicorn to find
app = create_app()

# Application entry point
if __name__ == "__main__":
    port = Config.PORT  # Use port from Config (default: 5005)
    app.run(debug=True, threaded=True, host='0.0.0.0', port=port)