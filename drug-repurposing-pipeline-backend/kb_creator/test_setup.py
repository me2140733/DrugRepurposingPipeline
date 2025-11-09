#!/usr/bin/env python3
"""
Test script to verify the standalone knowledge base creator setup (PrimeKG Enhanced)
"""

import sys
import os
from pathlib import Path

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

def test_imports():
    """Test that all required modules can be imported"""
    print("Testing imports...")
    try:
        import requests
        print("✓ requests")
        
        import neo4j
        print("✓ neo4j")
        
        import openai
        print("✓ openai")
        
        import pydantic
        print("✓ pydantic")
        
        from dotenv import load_dotenv
        print("✓ python-dotenv")
        
        import pymongo
        print("✓ pymongo")
        
        # Test local imports
        from config import Config
        print("✓ config")
        
        from kb_creator.utils.logging_utils import setup_logging
        print("✓ logging_utils")
        
        from neo4j_client import Neo4jClient
        print("✓ neo4j_client")
        
        from mongo_client import KnowledgeBaseMongoClient
        print("✓ mongo_client")
        
        from knowledge_base_creator import create_and_save_knowledge_base
        print("✓ knowledge_base_creator (PrimeKG-based)")
        
        from score_knowledge_base import score_knowledge_base
        print("✓ score_knowledge_base")
        
        print("\n✅ All imports successful!")
        return True
        
    except ImportError as e:
        print(f"\n❌ Import error: {e}")
        print("   Make sure all dependencies are installed: pip install -r requirements.txt")
        return False

def test_config():
    """Test configuration loading"""
    print("\nTesting configuration...")
    try:
        from config import Config
        
        # Check if .env file exists
        env_file = Path(__file__).parent / ".env"
        if env_file.exists():
            print("✓ .env file found")
        else:
            print("⚠️  .env file not found (copy from env_example.txt)")
        
        # Test config validation
        try:
            Config.validate_config()
            print("✓ Configuration is valid")
            return True
        except ValueError as e:
            print(f"⚠️  Configuration incomplete: {e}")
            print("   Please set up your .env file with the required credentials")
            return False
            
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False

def test_neo4j_connectivity():
    """Test Neo4j (PrimeKG) connectivity"""
    print("\nTesting Neo4j (PrimeKG) connectivity...")
    try:
        from neo4j_client import Neo4jClient
        
        client = Neo4jClient()
        
        # Test basic connectivity
        result = client.execute_query("RETURN 1 as test")
        if result and result[0]['test'] == 1:
            print("✓ Neo4j connectivity successful")
        else:
            print("❌ Neo4j connectivity test failed")
            return False
        
        # Test PrimeKG schema - check for required node types
        node_checks = [
            ("gene_protein", "MATCH (n:gene_protein) RETURN count(n) as count LIMIT 1"),
            ("biological_process", "MATCH (n:biological_process) RETURN count(n) as count LIMIT 1"),
            ("molecular_function", "MATCH (n:molecular_function) RETURN count(n) as count LIMIT 1"),
            ("cellular_component", "MATCH (n:cellular_component) RETURN count(n) as count LIMIT 1")
        ]
        
        for node_type, query in node_checks:
            try:
                result = client.execute_query(query)
                if result and result[0]['count'] > 0:
                    print(f"✓ {node_type} nodes found ({result[0]['count']} total)")
                else:
                    print(f"⚠️  No {node_type} nodes found in database")
            except Exception as e:
                print(f"❌ Error checking {node_type}: {str(e)}")
                client.close()
                return False
        
        # Test relationship types
        relationship_checks = [
            ("bioprocess_protein", "MATCH ()-[r:bioprocess_protein]-() RETURN count(r) as count LIMIT 1"),
            ("molfunc_protein", "MATCH ()-[r:molfunc_protein]-() RETURN count(r) as count LIMIT 1"),
            ("cellcomp_protein", "MATCH ()-[r:cellcomp_protein]-() RETURN count(r) as count LIMIT 1")
        ]
        
        for rel_type, query in relationship_checks:
            try:
                result = client.execute_query(query)
                if result and result[0]['count'] > 0:
                    print(f"✓ {rel_type} relationships found ({result[0]['count']} total)")
                else:
                    print(f"⚠️  No {rel_type} relationships found in database")
            except Exception as e:
                print(f"❌ Error checking {rel_type}: {str(e)}")
                client.close()
                return False
        
        client.close()
        print("✓ PrimeKG schema validation successful")
        return True
        
    except Exception as e:
        print(f"❌ Neo4j connectivity error: {e}")
        print("   Please check your Neo4j credentials and ensure the server is running")
        return False

def test_api_connectivity():
    """Test external API connectivity"""
    print("\nTesting external API connectivity...")
    try:
        import requests
        
        # Test OpenTargets API with a proper GraphQL query
        ot_url = "https://api.platform.opentargets.org/api/v4/graphql"
        test_query = """
        {
            search(queryString: "test", entityNames: ["disease"], page: {index: 0, size: 1}) {
                hits {
                    id
                    name
                }
            }
        }
        """
        
        response = requests.post(
            ot_url, 
            json={'query': test_query}, 
            timeout=10
        )
        if response.status_code == 200:
            print("✓ OpenTargets API reachable")
        else:
            print(f"⚠️  OpenTargets API response unexpected (status: {response.status_code})")
        
        return True
        
    except Exception as e:
        print(f"❌ API connectivity error: {e}")
        return False

def test_k2think_api():
    """Test K2 Think API connectivity"""
    print("\nTesting K2 Think API connectivity...")
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        import os
        from openai import OpenAI
        
        # Check if K2 Think API credentials are configured
        api_key = os.getenv("K2_THINK_API_KEY", "IFM-jR8ImBGmYej0KKQF")
        base_url = os.getenv("K2_THINK_BASE_URL", "https://llm-api.k2think.ai/v1/")
        
        if not api_key or not base_url:
            print(f"⚠️  Missing K2 Think API configuration")
            return False
        
        # Test connection (without making a costly API call)
        try:
            client = OpenAI(
                api_key=api_key,
                base_url=base_url
            )
            print("✓ K2 Think API client initialized successfully")
            print("   (Note: Actual API call not tested to avoid costs)")
            return True
        except Exception as e:
            print(f"❌ K2 Think API client initialization failed: {e}")
            return False
        
    except Exception as e:
        print(f"❌ K2 Think API test error: {e}")
        return False

def test_mongodb_connectivity():
    """Test MongoDB Atlas connectivity"""
    print("\nTesting MongoDB Atlas connectivity...")
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        import os
        
        # Check if MongoDB URI is configured
        mongo_uri = os.getenv("MONGO_URI")
        if not mongo_uri:
            print("⚠️  Missing MongoDB configuration: MONGO_URI")
            return False
        
        # Test connection
        try:
            from mongo_client import KnowledgeBaseMongoClient
            
            mongo_client = KnowledgeBaseMongoClient()
            
            # Test basic operations
            stats = mongo_client.get_collection_stats()
            print(f"✓ MongoDB Atlas connection successful")
            print(f"  Database: {stats.get('database_name', 'N/A')}")
            print(f"  Collection: {stats.get('collection_name', 'N/A')}")
            print(f"  Total documents: {stats.get('total_documents', 0)}")
            
            mongo_client.close()
            return True
            
        except Exception as e:
            print(f"❌ MongoDB Atlas connection failed: {e}")
            return False
        
    except Exception as e:
        print(f"❌ MongoDB test error: {e}")
        return False

def main():
    """Run all tests"""
    print("🧪 Testing Standalone Knowledge Base Creator Setup (PrimeKG Enhanced + MongoDB)")
    print("=" * 75)
    
    success = True
    
    # Test imports
    success &= test_imports()
    
    # Test configuration
    success &= test_config()
    
    # Test Neo4j/PrimeKG connectivity
    success &= test_neo4j_connectivity()
    
    # Test external API connectivity
    success &= test_api_connectivity()
    
    # Test K2 Think API
    success &= test_k2think_api()
    
    # Test MongoDB connectivity
    success &= test_mongodb_connectivity()
    
    print("\n" + "=" * 75)
    if success:
        print("🎉 Setup test completed successfully!")
        print("\nYou can now run the main script:")
        print("  python main.py --disease 'cystic fibrosis'")
        print("\nOr test PrimeKG queries specifically:")
        print("  python test_primekg_queries.py")
        print("\nOr run the example script:")
        print("  bash run_example.sh")
    else:
        print("❌ Setup test found issues. Please resolve them before running the main script.")
        print("\nTroubleshooting:")
        print("1. Install dependencies: pip install -r requirements.txt")
        print("2. Copy and configure .env: cp env_example.txt .env")
        print("3. Set up your Neo4j (PrimeKG), MongoDB Atlas, and K2 Think API credentials")
        print("4. Ensure Neo4j server is running with PrimeKG data loaded")
        print("5. Ensure MongoDB Atlas cluster is accessible")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 