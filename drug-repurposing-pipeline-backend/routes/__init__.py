from routes.health_routes import register_health_routes
from routes.query_routes import register_query_routes
from routes.rag_routes import register_rag_routes
from routes.repurpose_routes import register_repurpose_routes
from routes.disease_routes import register_disease_routes
from routes.events_routes import register_events_routes
from routes.variant_routes import register_variant_routes

def register_routes(app, txgnn_service):
    """Register all application routes"""
    register_health_routes(app)
    register_query_routes(app)
    register_rag_routes(app)
    register_repurpose_routes(app, txgnn_service)
    register_disease_routes(app)
    register_events_routes(app)
    register_variant_routes(app)