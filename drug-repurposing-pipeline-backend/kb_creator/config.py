import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Neo4j credentials
    NEO4J_URI = os.getenv("NEO4J_URI")
    NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
    NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
    
    # K2 Think API settings
    K2_THINK_API_KEY = os.getenv("K2_THINK_API_KEY", "IFM-jR8ImBGmYej0KKQF")
    K2_THINK_BASE_URL = os.getenv("K2_THINK_BASE_URL", "https://llm-api.k2think.ai/v1/")
    LLM_MODEL = os.getenv("LLM_MODEL", "MBZUAI-IFM/K2-Think")
    LLM_MINI_MODEL = os.getenv("LLM_MINI_MODEL", "MBZUAI-IFM/K2-Think")
    
    # Email settings for PubMed API
    PUBMED_EMAIL = os.getenv("PUBMED_EMAIL")
    
    @classmethod
    def validate_config(cls):
        """Validate that all required configuration is present"""
        missing = []
        
        # Check Neo4j credentials
        if not cls.NEO4J_URI:
            missing.append("NEO4J_URI")
        if not cls.NEO4J_USERNAME:
            missing.append("NEO4J_USERNAME")
        if not cls.NEO4J_PASSWORD:
            missing.append("NEO4J_PASSWORD")
            
        # Check K2 Think API credentials
        if not cls.K2_THINK_API_KEY:
            missing.append("K2_THINK_API_KEY")
        if not cls.K2_THINK_BASE_URL:
            missing.append("K2_THINK_BASE_URL")
        if not cls.LLM_MINI_MODEL:
            missing.append("LLM_MINI_MODEL")
        
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        
        return True 