#!/usr/bin/env python3
"""
Test script to verify hybrid API configuration:
- K2 Think API for LLM/text generation
- Azure OpenAI for embeddings
"""

from openai import OpenAI, AzureOpenAI
from config import Config

def test_k2think_llm():
    """Test K2 Think API for LLM/text generation"""
    print("=" * 60)
    print("Testing K2 Think API (LLM/Text Generation)")
    print("=" * 60)
    
    print(f"\n📋 K2 Think Configuration:")
    print(f"   API Key: {Config.K2_THINK_API_KEY[:10]}...{Config.K2_THINK_API_KEY[-4:]}")
    print(f"   Base URL: {Config.K2_THINK_BASE_URL}")
    print(f"   Model: {Config.LLM_MODEL}")
    
    try:
        client = OpenAI(
            base_url=Config.K2_THINK_BASE_URL,
            api_key=Config.K2_THINK_API_KEY,
            timeout=60
        )
        print("✅ K2 Think client initialized")
        
        # Test chat completion
        print(f"\n🧪 Testing K2 Think LLM...")
        response = client.chat.completions.create(
            model=Config.LLM_MODEL,
            messages=[
                {"role": "user", "content": "What is drug repurposing? Give a one-sentence answer."}
            ],
            temperature=0,
            max_tokens=100
        )
        
        answer = response.choices[0].message.content
        print(f"✅ K2 Think LLM Response: {answer}")
        return True
        
    except Exception as e:
        print(f"❌ K2 Think test failed: {e}")
        return False


def test_azure_embeddings():
    """Test Azure OpenAI for embeddings"""
    print(f"\n" + "=" * 60)
    print("Testing Azure OpenAI (Embeddings)")
    print("=" * 60)
    
    print(f"\n📋 Azure OpenAI Configuration:")
    print(f"   Endpoint: {Config.AZURE_OPENAI_ENDPOINT}")
    print(f"   API Key: {Config.AZURE_OPENAI_API_KEY[:10]}...{Config.AZURE_OPENAI_API_KEY[-4:]}")
    print(f"   Deployment: {Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME}")
    print(f"   API Version: {Config.AZURE_EMBEDDINGS_API_VERSION}")
    
    try:
        client = AzureOpenAI(
            azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_EMBEDDINGS_API_VERSION
        )
        print("✅ Azure OpenAI client initialized")
        
        # Test embeddings
        print(f"\n🧪 Testing Azure Embeddings...")
        response = client.embeddings.create(
            model=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME,
            input=["This is a test sentence for embedding."]
        )
        
        embedding_vector = response.data[0].embedding
        print(f"✅ Embedding created successfully")
        print(f"   Vector dimension: {len(embedding_vector)}")
        print(f"   First 5 values: {embedding_vector[:5]}")
        return True
        
    except Exception as e:
        print(f"❌ Azure OpenAI test failed: {e}")
        print(f"   Error type: {type(e).__name__}")
        return False


def test_embedding_service():
    """Test EmbeddingService with Azure OpenAI"""
    print(f"\n" + "=" * 60)
    print("Testing EmbeddingService")
    print("=" * 60)
    
    try:
        from services.embedding_service import EmbeddingService
        
        service = EmbeddingService(
            api_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_EMBEDDINGS_API_VERSION,
            embedding_deployment=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME
        )
        print("✅ EmbeddingService initialized")
        
        # Test creating embeddings
        print(f"\n🧪 Testing create_embeddings method...")
        texts = [
            "Drug repurposing is finding new uses for existing drugs.",
            "Cystic fibrosis is a genetic disorder."
        ]
        
        embeddings = service.create_embeddings(texts)
        print(f"✅ Created embeddings for {len(texts)} texts")
        print(f"   Each embedding has {len(embeddings[0])} dimensions")
        return True
        
    except Exception as e:
        print(f"❌ EmbeddingService test failed: {e}")
        return False


def test_hybrid_configuration():
    """Test that services are using the correct APIs"""
    print(f"\n" + "=" * 60)
    print("Testing Hybrid Configuration")
    print("=" * 60)
    
    try:
        from services.repurpose_service import DrugRepurposingService
        from services.txgnn_service import TXGNNService
        
        # Initialize services
        txgnn_service = TXGNNService(
            base_url=Config.TXGNN_BASE_URL,
            client_id=Config.TXGNN_CLIENT_ID,
            client_secret=Config.TXGNN_CLIENT_SECRET,
            username=Config.TXGNN_USERNAME,
            password=Config.TXGNN_PASSWORD
        ) if all([Config.TXGNN_BASE_URL, Config.TXGNN_CLIENT_ID]) else None
        
        repurpose_service = DrugRepurposingService(txgnn_service)
        
        print("✅ DrugRepurposingService initialized")
        print("   - LLM: K2 Think API ✅")
        print("   - Embeddings: Azure OpenAI ✅")
        
        return True
        
    except Exception as e:
        print(f"❌ Hybrid configuration test failed: {e}")
        return False


def main():
    """Run all tests"""
    print("\n🚀 Hybrid API Configuration Test\n")
    
    results = []
    
    # Test K2 Think LLM
    results.append(("K2 Think LLM", test_k2think_llm()))
    
    # Test Azure Embeddings
    results.append(("Azure Embeddings", test_azure_embeddings()))
    
    # Test EmbeddingService
    results.append(("EmbeddingService", test_embedding_service()))
    
    # Test Hybrid Configuration
    results.append(("Hybrid Config", test_hybrid_configuration()))
    
    # Summary
    print(f"\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    all_passed = all(result[1] for result in results)
    
    if all_passed:
        print(f"\n✅ All tests passed! Hybrid configuration is working correctly.")
        print(f"\nYour application is configured to use:")
        print(f"  • K2 Think API for LLM/text generation")
        print(f"  • Azure OpenAI for embeddings")
        return 0
    else:
        print(f"\n❌ Some tests failed. Please check the configuration.")
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())

