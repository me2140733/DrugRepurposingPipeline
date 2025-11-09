"""
Logging utilities for the standalone knowledge base creator.
"""
import logging

def setup_logging(name):
    """
    Configure logging with consistent formatting.
    
    Args:
        name (str): Logger name
        
    Returns:
        logging.Logger: Configured logger object
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Avoid duplicate handlers if this function is called multiple times
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    
    return logger 