#!/usr/bin/env python3
"""
Database Status Checker - Check all databases and count entities
"""

import sys
from config import Config
from db.neo4j_client import Neo4jClient
from pinecone import Pinecone
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

def check_neo4j():
    """Check Neo4j knowledge graph database"""
    print("\n" + "=" * 70)
    print("🌐 NEO4J (Knowledge Graph Database)")
    print("=" * 70)
    
    if not Config.NEO4J_URI:
        print("❌ Neo4j not configured")
        return False
    
    print(f"URI: {Config.NEO4J_URI}")
    print(f"Username: {Config.NEO4J_USERNAME}")
    
    try:
        client = Neo4jClient()
        
        # Get database statistics
        stats_query = """
        CALL db.labels() YIELD label
        WITH collect(label) as labels
        UNWIND labels as label
        CALL apoc.cypher.run(
            'MATCH (n:`' + label + '`) RETURN count(n) as count',
            {}
        ) YIELD value
        RETURN label, value.count as count
        ORDER BY value.count DESC
        """
        
        # Try simple query first
        simple_query = """
        CALL db.labels() YIELD label
        RETURN label
        LIMIT 10
        """
        
        print("\n📊 Checking available node labels...")
        labels = client.execute_query(simple_query)
        
        if labels:
            print(f"   Found {len(labels)} node types")
            print("\n📈 Entity Counts by Type:")
            
            total_nodes = 0
            for label_info in labels:
                label = label_info['label']
                try:
                    count_query = f"MATCH (n:`{label}`) RETURN count(n) as count"
                    result = client.execute_query(count_query)
                    if result:
                        count = result[0]['count']
                        total_nodes += count
                        print(f"   ✅ {label}: {count:,} entities")
                except Exception as e:
                    print(f"   ⚠️  {label}: Error counting ({str(e)[:50]})")
            
            print(f"\n   📊 TOTAL NODES: {total_nodes:,}")
            
            # Get relationship count
            print("\n📈 Relationship Counts:")
            rel_query = "MATCH ()-[r]->() RETURN count(r) as count"
            rel_result = client.execute_query(rel_query)
            if rel_result:
                rel_count = rel_result[0]['count']
                print(f"   ✅ Total Relationships: {rel_count:,}")
            
            # Get relationship types
            rel_type_query = "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType LIMIT 20"
            rel_types = client.execute_query(rel_type_query)
            if rel_types:
                print(f"   📋 Relationship Types: {len(rel_types)}")
                for rt in rel_types[:10]:
                    print(f"      • {rt['relationshipType']}")
                if len(rel_types) > 10:
                    print(f"      ... and {len(rel_types) - 10} more")
        else:
            print("   ⚠️  No labels found in database")
        
        client.close()
        print("\n✅ Neo4j connection successful")
        return True
        
    except Exception as e:
        print(f"\n❌ Neo4j connection failed: {str(e)}")
        return False

def check_pinecone():
    """Check Pinecone vector database"""
    print("\n" + "=" * 70)
    print("📊 PINECONE (Vector Database)")
    print("=" * 70)
    
    if not Config.PINECONE_API_KEY:
        print("❌ Pinecone not configured")
        return False
    
    print(f"API Key: {Config.PINECONE_API_KEY[:15]}...")
    print(f"Environment: {Config.PINECONE_ENV}")
    
    try:
        pc = Pinecone(api_key=Config.PINECONE_API_KEY)
        
        # List all indexes
        indexes = pc.list_indexes()
        
        if hasattr(indexes, 'indexes'):
            index_list = indexes.indexes()
        elif hasattr(indexes, 'names'):
            index_list = indexes.names()
        else:
            index_list = list(indexes)
        
        print(f"\n📈 Pinecone Indexes Found: {len(index_list)}")
        
        total_vectors = 0
        for idx in index_list:
            try:
                # Get index name
                if hasattr(idx, 'name'):
                    index_name = idx.name
                else:
                    index_name = str(idx)
                
                # Get index stats
                index = pc.Index(index_name)
                stats = index.describe_index_stats()
                
                vector_count = stats.get('total_vector_count', 0)
                dimension = stats.get('dimension', 'Unknown')
                namespaces = stats.get('namespaces', {})
                
                total_vectors += vector_count
                
                print(f"\n   ✅ Index: {index_name}")
                print(f"      Vectors: {vector_count:,}")
                print(f"      Dimensions: {dimension}")
                
                if namespaces:
                    print(f"      Namespaces: {len(namespaces)}")
                    for ns_name, ns_data in list(namespaces.items())[:5]:
                        ns_count = ns_data.get('vector_count', 0)
                        print(f"         • {ns_name}: {ns_count:,} vectors")
                    if len(namespaces) > 5:
                        print(f"         ... and {len(namespaces) - 5} more")
                
            except Exception as e:
                print(f"   ⚠️  Index {index_name}: Error - {str(e)[:100]}")
        
        print(f"\n   📊 TOTAL VECTORS ACROSS ALL INDEXES: {total_vectors:,}")
        print("\n✅ Pinecone connection successful")
        return True
        
    except Exception as e:
        print(f"\n❌ Pinecone connection failed: {str(e)}")
        return False

def check_mongodb():
    """Check MongoDB database"""
    print("\n" + "=" * 70)
    print("🍃 MONGODB (Document Database)")
    print("=" * 70)
    
    mongo_uri = getattr(Config, 'MONGO_URI', None)
    
    if not mongo_uri:
        print("⚠️  MongoDB not configured in config.py")
        print("   (Found in Backend.env but not loaded)")
        return False
    
    print(f"URI: {mongo_uri[:30]}...{mongo_uri[-20:]}")
    
    try:
        from pymongo import MongoClient
        
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        
        # Test connection
        client.admin.command('ping')
        
        # Get database names
        db_names = client.list_database_names()
        print(f"\n📈 Databases Found: {len(db_names)}")
        
        total_documents = 0
        for db_name in db_names:
            if db_name in ['admin', 'local', 'config']:
                continue
                
            db = client[db_name]
            collections = db.list_collection_names()
            
            if collections:
                print(f"\n   ✅ Database: {db_name}")
                print(f"      Collections: {len(collections)}")
                
                for coll_name in collections:
                    try:
                        count = db[coll_name].count_documents({})
                        total_documents += count
                        print(f"         • {coll_name}: {count:,} documents")
                    except Exception as e:
                        print(f"         • {coll_name}: Error counting")
        
        print(f"\n   📊 TOTAL DOCUMENTS: {total_documents:,}")
        
        client.close()
        print("\n✅ MongoDB connection successful")
        return True
        
    except ImportError:
        print("❌ pymongo not installed")
        print("   Install with: pip install pymongo")
        return False
    except Exception as e:
        print(f"\n❌ MongoDB connection failed: {str(e)}")
        return False

def print_summary(results):
    """Print summary of all database checks"""
    print("\n" + "=" * 70)
    print("📊 DATABASE STATUS SUMMARY")
    print("=" * 70)
    
    databases = {
        'Neo4j (Knowledge Graph)': results.get('neo4j', False),
        'Pinecone (Vector Database)': results.get('pinecone', False),
        'MongoDB (Document Store)': results.get('mongodb', False),
    }
    
    for db_name, status in databases.items():
        status_icon = "✅" if status else "❌"
        print(f"{status_icon} {db_name}: {'Connected' if status else 'Failed/Not configured'}")
    
    connected_count = sum(1 for v in databases.values() if v)
    print(f"\n📈 {connected_count}/{len(databases)} databases accessible")
    
    if connected_count < len(databases):
        print("\n💡 Tips for missing databases:")
        if not results.get('neo4j'):
            print("   • Neo4j: Check NEO4J_URI, username, and password in .env")
        if not results.get('pinecone'):
            print("   • Pinecone: Check PINECONE_API_KEY and PINECONE_ENV in .env")
        if not results.get('mongodb'):
            print("   • MongoDB: Add MONGO_URI to config.py or install pymongo")

def main():
    print("🔍 CHECKING ALL DATABASES")
    print("=" * 70)
    print("\nThis script will check the status and entity counts for all databases")
    print("used in the drug repurposing pipeline.\n")
    
    results = {}
    
    # Check each database
    results['neo4j'] = check_neo4j()
    results['pinecone'] = check_pinecone()
    results['mongodb'] = check_mongodb()
    
    # Print summary
    print_summary(results)
    
    print("\n" + "=" * 70)
    if all(results.values()):
        print("✅ All databases are accessible and have been checked!")
        return 0
    else:
        print("⚠️  Some databases could not be accessed")
        return 1

if __name__ == "__main__":
    sys.exit(main())

