from openai import AzureOpenAI
from typing import List

class EmbeddingService:
    def __init__(self, api_endpoint: str, api_key: str, api_version: str, embedding_deployment: str):
        """
        Initializes the EmbeddingService with Azure OpenAI client.
        
        Args:
            api_endpoint (str): The Azure OpenAI endpoint URL.
            api_key (str): The Azure OpenAI API key.
            api_version (str): The API version for the Azure OpenAI service.
            embedding_deployment (str): The name of the embedding model deployment.
        """
        if not all([api_key, api_version, api_endpoint, embedding_deployment]):
            raise ValueError("API credentials and deployment name must be provided.")
            
        self.client = AzureOpenAI(
            azure_endpoint=api_endpoint,
            api_key=api_key,
            api_version=api_version
        )
        self.embedding_deployment = embedding_deployment
        
    def create_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Creates embeddings for a list of texts using the specified Azure deployment.
        """
        try:
            response = self.client.embeddings.create(
                model=self.embedding_deployment,
                input=texts
            )
            return [data.embedding for data in response.data]
        except Exception as e:
            print(f"Error creating embeddings with Azure OpenAI: {e}")
            raise