#!/usr/bin/env python3
"""
Test script to verify K2 Think API integration
Based on the provided Python example
"""

from openai import OpenAI
from config import Config

def test_k2think_connection():
    """Test basic connection to K2 Think API"""
    print("=" * 60)
    print("Testing K2 Think API Connection")
    print("=" * 60)
    
    # Display configuration
    print(f"\n📋 Configuration:")
    print(f"   API Key: {Config.K2_THINK_API_KEY[:10]}...{Config.K2_THINK_API_KEY[-4:]}")
    print(f"   Base URL: {Config.K2_THINK_BASE_URL}")
    print(f"   Model: {Config.LLM_MODEL}")
    print(f"   Embedding Model: {Config.EMBEDDING_MODEL}")
    
    # Initialize client
    print(f"\n🔌 Initializing OpenAI client with K2 Think endpoint...")
    try:
        client = OpenAI(
            base_url=Config.K2_THINK_BASE_URL,
            api_key=Config.K2_THINK_API_KEY,
            timeout=60  # Short timeout for testing
        )
        print("✅ Client initialized successfully")
    except Exception as e:
        print(f"❌ Failed to initialize client: {e}")
        return False
    
    # Test 1: Simple chat completion
    print(f"\n🧪 Test 1: Simple Chat Completion")
    print(f"   Sending test message...")
    try:
        messages = [
            {"role": "user", "content": "Say 'Hello, K2 Think API is working!' if you can read this."}
        ]
        
        response = client.chat.completions.create(
            model=Config.LLM_MODEL,
            messages=messages,
            stream=False,
            temperature=0,
            max_tokens=100
        )
        
        answer = response.choices[0].message.content
        print(f"✅ Response received: {answer}")
        
    except Exception as e:
        print(f"❌ Chat completion failed: {e}")
        print(f"   Error type: {type(e).__name__}")
        return False
    
    # Test 2: Embeddings
    print(f"\n🧪 Test 2: Text Embeddings")
    print(f"   Creating embeddings for test text...")
    try:
        embedding_response = client.embeddings.create(
            model=Config.EMBEDDING_MODEL,
            input=["This is a test sentence for embedding."]
        )
        
        embedding_vector = embedding_response.data[0].embedding
        print(f"✅ Embedding created successfully")
        print(f"   Vector dimension: {len(embedding_vector)}")
        print(f"   First 5 values: {embedding_vector[:5]}")
        
    except Exception as e:
        print(f"❌ Embedding creation failed: {e}")
        print(f"   Error type: {type(e).__name__}")
        return False
    
    # Test 3: Drug repurposing question
    print(f"\n🧪 Test 3: Drug Repurposing Query")
    print(f"   Asking about drug repurposing...")
    try:
        messages = [
            {"role": "user", "content": "What is drug repurposing? Give a brief one-sentence answer."}
        ]
        
        response = client.chat.completions.create(
            model=Config.LLM_MODEL,
            messages=messages,
            temperature=0,
            max_tokens=100
        )
        
        answer = response.choices[0].message.content
        print(f"✅ Response: {answer}")
        
    except Exception as e:
        print(f"❌ Query failed: {e}")
        return False
    
    print(f"\n" + "=" * 60)
    print("✅ All tests passed! K2 Think API is working correctly.")
    print("=" * 60)
    return True


def test_with_seed():
    """Test with seed for reproducibility (like the example)"""
    print(f"\n" + "=" * 60)
    print("Testing with SEED for Reproducibility")
    print("=" * 60)
    
    client = OpenAI(
        base_url=Config.K2_THINK_BASE_URL,
        api_key=Config.K2_THINK_API_KEY,
        timeout=60
    )
    
    SEED = 42
    question = "Solve the 24 game [2,3,5,6]"
    
    print(f"\n🎲 Testing with seed={SEED}")
    print(f"   Question: {question}")
    
    try:
        messages = [
            {"role": "user", "content": question}
        ]
        
        response = client.chat.completions.create(
            model=Config.LLM_MODEL,
            messages=messages,
            temperature=0,
            seed=SEED  # For reproducibility
        )
        
        answer = response.choices[0].message.content
        print(f"✅ Response: {answer}")
        
    except Exception as e:
        print(f"❌ Failed: {e}")
        return False
    
    return True


if __name__ == "__main__":
    import sys
    
    print("\n🚀 K2 Think API Integration Test\n")
    
    # Run connection tests
    success = test_k2think_connection()
    
    if success:
        # Run seed test
        test_with_seed()
        print("\n✅ All tests completed successfully!")
        sys.exit(0)
    else:
        print("\n❌ Tests failed. Please check your configuration.")
        sys.exit(1)

