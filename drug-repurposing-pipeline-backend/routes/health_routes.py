from flask import jsonify
from datetime import datetime

def register_health_routes(app):
    """Register health check routes"""
    
    @app.route('/hello', methods=['GET'])
    def hello():
        """Simple hello endpoint to verify server is running"""
        return jsonify({
            "message": "Hello! The server is up and running.",
            "timestamp": datetime.now().isoformat(),
            "status": "OK"
        })

    @app.route('/api/health', methods=['GET'])
    def health_check():
        """Simple endpoint to check if the server is alive"""
        return jsonify({
            "status": "ok",
            "timestamp": datetime.now().isoformat()
        })