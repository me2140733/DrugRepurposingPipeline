"""
Knowledge Management Package

This package provides access to knowledge base functionality.
The actual implementation has been moved to the kb_creator folder and services/kb_service.py
"""

# Import from the new knowledge base service
from services.kb_service import get_or_create_knowledge_base, get_kb_service

# For backward compatibility
def create_and_save_knowledge_base(*args, **kwargs):
    """
    DEPRECATED: Use services.kb_service.get_or_create_knowledge_base instead
    """
    import warnings
    warnings.warn(
        "knowledge_management.create_and_save_knowledge_base is deprecated. "
        "Use services.kb_service.get_or_create_knowledge_base instead.",
        DeprecationWarning,
        stacklevel=2
    )
    # Extract disease name from args/kwargs
    disease_name = kwargs.get('disease_name') or (args[0] if args else None)
    if disease_name:
        return get_or_create_knowledge_base(disease_name)
    return None

def score_knowledge_base(*args, **kwargs):
    """
    DEPRECATED: Scoring is now integrated into the knowledge base creation process
    """
    import warnings
    warnings.warn(
        "knowledge_management.score_knowledge_base is deprecated. "
        "Scoring is now integrated into the knowledge base creation process.",
        DeprecationWarning,
        stacklevel=2
    )
    return None 