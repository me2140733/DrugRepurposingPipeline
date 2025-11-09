import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Server settings
    PORT = int(os.getenv("PORT", "5005"))
    
    # PUBMED Email settings
    PUBMED_EMAIL = os.getenv("PUBMED_EMAIL")
    
    # Database Credentials
    # OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
    PINECONE_ENV = os.getenv("PINECONE_ENV")
    
    # MongoDB credentials
    MONGO_URI = os.getenv("MONGO_URI")
    
    # Neo4j credentials
    NEO4J_URI = os.getenv("NEO4J_URI")
    NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
    NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
    
    # Document processing constants
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
    CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
    MAX_PAPERS = int(os.getenv("MAX_PAPERS", "5"))
    
    # TXGNN API settings
    TXGNN_BASE_URL = os.getenv("TXGNN_BASE_URL")
    TXGNN_CLIENT_ID = os.getenv("TXGNN_CLIENT_ID")
    TXGNN_CLIENT_SECRET = os.getenv("TXGNN_CLIENT_SECRET")
    TXGNN_USERNAME = os.getenv("TXGNN_USERNAME")
    TXGNN_PASSWORD = os.getenv("TXGNN_PASSWORD")
    TXGNN_DEFAULT_MODEL = os.getenv("TXGNN_DEFAULT_MODEL", "Full Graph Model")
    
    # K2 Think API settings (for LLM/text generation)
    K2_THINK_API_KEY = os.getenv("K2_THINK_API_KEY", "IFM-jR8ImBGmYej0KKQF")
    K2_THINK_BASE_URL = os.getenv("K2_THINK_BASE_URL", "https://llm-api.k2think.ai/v1/")
    
    # LLM Model settings (K2 Think specific models)
    LLM_MODEL = os.getenv("LLM_MODEL", "MBZUAI-IFM/K2-Think")
    LLM_MINI_MODEL = os.getenv("LLM_MINI_MODEL", "MBZUAI-IFM/K2-Think")
    
    # Azure OpenAI settings (for embeddings only)
    AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "https://renaiscent999.openai.azure.com/")
    AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "DXGmZaj52qPeeHjrSGBfRbuDavBIBUQ7kFsxHjbDsOyqbOJUN6lhJQQJ99BDACYeBjFXJ3w3AAABACOGQFCy")
    AZURE_EMBEDDINGS_DEPLOYMENT_NAME = os.getenv("AZURE_EMBEDDINGS_DEPLOYMENT_NAME", "text-embedding-ada-002")
    AZURE_EMBEDDINGS_API_VERSION = os.getenv("AZURE_EMBEDDINGS_API_VERSION", "2025-01-01-preview")
    
    # Weight settings for scoring
    # TXGNN integration weight
    TXGNN_WEIGHT = float(os.getenv("TXGNN_WEIGHT", "0.4"))
    
    # GPT integration weight
    GPT_WEIGHT = float(os.getenv("GPT_WEIGHT", "0.35"))
    
    # Qualitative analysis component weights
    QUALITATIVE_WEIGHT_QUANTITATIVE = float(os.getenv("QUAL_WEIGHT_QUANTITATIVE", "0.5"))
    QUALITATIVE_WEIGHT_GENE = float(os.getenv("QUAL_WEIGHT_GENE", "0.25"))
    QUALITATIVE_WEIGHT_BP = float(os.getenv("QUAL_WEIGHT_BP", "0.1"))
    QUALITATIVE_WEIGHT_MF = float(os.getenv("QUAL_WEIGHT_MF", "0.075"))
    QUALITATIVE_WEIGHT_CC = float(os.getenv("QUAL_WEIGHT_CC", "0.075"))
    
    # Analyzer weights for combining results
    ANALYZER_WEIGHT_GENE = float(os.getenv("ANALYZER_WEIGHT_GENE", "0.30"))
    ANALYZER_WEIGHT_PHENOTYPE = float(os.getenv("ANALYZER_WEIGHT_PHENOTYPE", "0.25"))
    ANALYZER_WEIGHT_DISEASE_SIMILARITY = float(os.getenv("ANALYZER_WEIGHT_DISEASE_SIMILARITY", "0.25"))
    ANALYZER_WEIGHT_BIOLOGICAL_PROCESS = float(os.getenv("ANALYZER_WEIGHT_BIOLOGICAL_PROCESS", "0.20"))
    ANALYZER_WEIGHT_MOLECULAR_FUNCTION = float(os.getenv("ANALYZER_WEIGHT_MOLECULAR_FUNCTION", "0.15"))
    ANALYZER_WEIGHT_PHENOTYPE_GENE = float(os.getenv("ANALYZER_WEIGHT_PHENOTYPE_GENE", "0.08"))
    ANALYZER_WEIGHT_DISEASE_HIERARCHY = float(os.getenv("ANALYZER_WEIGHT_DISEASE_HIERARCHY", "0.07"))
    
    @classmethod
    def get_qualitative_weights(cls):
        """Get a dictionary of qualitative analysis weights"""
        return {
            "quantitative": cls.QUALITATIVE_WEIGHT_QUANTITATIVE,
            "gene": cls.QUALITATIVE_WEIGHT_GENE,
            "biological_process": cls.QUALITATIVE_WEIGHT_BP,
            "molecular_function": cls.QUALITATIVE_WEIGHT_MF,
            "cellular_component": cls.QUALITATIVE_WEIGHT_CC
        }
    
    @classmethod
    def get_analyzer_weights(cls):
        """Get a dictionary of analyzer weights for combining results"""
        return {
            'gene': cls.ANALYZER_WEIGHT_GENE,
            'phenotype': cls.ANALYZER_WEIGHT_PHENOTYPE,
            'disease_similarity': cls.ANALYZER_WEIGHT_DISEASE_SIMILARITY,
            'biological_process': cls.ANALYZER_WEIGHT_BIOLOGICAL_PROCESS,
            'molecular_function': cls.ANALYZER_WEIGHT_MOLECULAR_FUNCTION,
            'phenotype_gene': cls.ANALYZER_WEIGHT_PHENOTYPE_GENE,
            'disease_hierarchy': cls.ANALYZER_WEIGHT_DISEASE_HIERARCHY
        }