#!/usr/bin/env python3
"""
MongoDB testing script for the knowledge base creator
"""

import os
import sys
import json
from pathlib import Path

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

from dotenv import load_dotenv
from mongo_client import KnowledgeBaseMongoClient
from kb_creator.utils.logging_utils import setup_logging

logger = setup_logging("MongoTest")

def test_basic_operations():
    """Test basic MongoDB operations"""
    print("🧪 Testing MongoDB Basic Operations")
    print("=" * 50)
    
    try:
        # Load environment variables
        load_dotenv()
        
        # Test connection
        print("1. Testing MongoDB connection...")
        mongo_client = KnowledgeBaseMongoClient()
        print("✓ Connected to MongoDB successfully")
        
        # Test collection stats
        print("\n2. Testing collection statistics...")
        stats = mongo_client.get_collection_stats()
        print(f"✓ Collection stats retrieved:")
        print(f"   Database: {stats.get('database_name')}")
        print(f"   Collection: {stats.get('collection_name')}")
        print(f"   Total documents: {stats.get('total_documents')}")
        
        if stats.get('recent_entries'):
            print(f"   Recent entries: {len(stats.get('recent_entries'))}")
            for entry in stats.get('recent_entries', [])[:3]:
                print(f"     - {entry.get('disease', 'Unknown disease')}")
        
        # Test disease list
        print("\n3. Testing disease list retrieval...")
        diseases = mongo_client.get_all_diseases()
        print(f"✓ Found {len(diseases)} diseases with stored knowledge bases")
        if diseases[:5]:  # Show first 5
            print("   Sample diseases:")
            for disease in diseases[:5]:
                print(f"     - {disease}")
        
        mongo_client.close()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_knowledge_base_operations():
    """Test knowledge base specific operations"""
    print("\n🧪 Testing Knowledge Base Operations")
    print("=" * 50)
    
    try:
        mongo_client = KnowledgeBaseMongoClient()
        
        # Test diseases
        test_diseases = [
            "cystic fibrosis",
            "autism spectrum disorder", 
            "aromatic l-amino acid decarboxylase deficiency",
            "nonexistent disease 12345"
        ]
        
        for disease in test_diseases:
            print(f"\nTesting '{disease}':")
            
            # Check existence
            exists = mongo_client.knowledge_base_exists(disease)
            print(f"  Exists: {exists}")
            
            if exists:
                # Try to retrieve
                kb = mongo_client.get_knowledge_base(disease)
                if kb:
                    print(f"  ✓ Retrieved knowledge base")
                    print(f"    Disease: {kb.get('disease', 'N/A')}")
                    print(f"    Genes: {len(kb.get('genes', []))}")
                    print(f"    GO Terms: {len(kb.get('go_terms', []))}")
                    if 'entity_scores' in kb:
                        print(f"    Entity scores: {len(kb['entity_scores'])}")
                else:
                    print(f"  ❌ Failed to retrieve knowledge base")
        
        mongo_client.close()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_store_dummy_kb():
    """Test storing a dummy knowledge base"""
    print("\n🧪 Testing Knowledge Base Storage")
    print("=" * 50)
    
    try:
        mongo_client = KnowledgeBaseMongoClient()
        
        # Create dummy knowledge base
        dummy_disease = "test_disease_for_mongodb"
        dummy_kb = {
            "disease": dummy_disease,
            "genes": [
                {"symbol": "TEST1", "score": 0.95},
                {"symbol": "TEST2", "score": 0.85}
            ],
            "go_terms": [
                {
                    "aspect": "biological_process",
                    "term_name": "test process",
                    "go_id": "GO:0000001"
                }
            ],
            "entity_scores": {
                "TEST1": {"relevance_score": 0.95},
                "TEST2": {"relevance_score": 0.85}
            },
            "metadata": {
                "total_genes": 2,
                "total_go_terms": 1,
                "test": True
            }
        }
        
        print(f"1. Storing dummy knowledge base for '{dummy_disease}'...")
        success = mongo_client.store_knowledge_base(dummy_disease, dummy_kb)
        if success:
            print("✓ Successfully stored dummy knowledge base")
        else:
            print("❌ Failed to store dummy knowledge base")
            return False
        
        print("\n2. Verifying storage...")
        exists = mongo_client.knowledge_base_exists(dummy_disease)
        if exists:
            print("✓ Dummy knowledge base found in MongoDB")
        else:
            print("❌ Dummy knowledge base not found")
            return False
        
        print("\n3. Retrieving stored knowledge base...")
        retrieved_kb = mongo_client.get_knowledge_base(dummy_disease)
        if retrieved_kb:
            print("✓ Successfully retrieved dummy knowledge base")
            print(f"   Disease: {retrieved_kb.get('disease')}")
            print(f"   Genes: {len(retrieved_kb.get('genes', []))}")
            print(f"   Test flag: {retrieved_kb.get('metadata', {}).get('test')}")
        else:
            print("❌ Failed to retrieve dummy knowledge base")
            return False
        
        # Optional: Clean up the test data
        print("\n4. Cleaning up test data...")
        try:
            result = mongo_client.collection.delete_one({"disease_normalized": "test_disease_for_mongodb"})
            if result.deleted_count > 0:
                print("✓ Test data cleaned up")
            else:
                print("⚠️  No test data to clean up")
        except Exception as e:
            print(f"⚠️  Cleanup warning: {e}")
        
        mongo_client.close()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    """Run all MongoDB tests"""
    print("🧪 MongoDB Atlas Knowledge Base Testing")
    print("=" * 60)
    
    # Check environment
    load_dotenv()
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        print("❌ MONGO_URI environment variable not set")
        print("   Please set up your .env file with MongoDB Atlas connection string")
        return False
    
    success = True
    
    # Run tests
    success &= test_basic_operations()
    success &= test_knowledge_base_operations()
    success &= test_store_dummy_kb()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 All MongoDB tests passed!")
        print("\nMongoDB Atlas integration is working correctly.")
        print("You can now use the main script with MongoDB caching.")
    else:
        print("❌ Some MongoDB tests failed.")
        print("\nTroubleshooting:")
        print("1. Check your MONGO_URI in .env file")
        print("2. Ensure MongoDB Atlas cluster is running and accessible")
        print("3. Verify network connectivity to MongoDB Atlas")
        print("4. Check MongoDB Atlas user permissions")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 