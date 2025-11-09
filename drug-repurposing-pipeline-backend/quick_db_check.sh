#!/bin/bash

# =============================================================================
# Quick Database Check - Count entities in all databases
# =============================================================================

echo "🔍 QUICK DATABASE CHECK"
echo "=" * 70
echo ""

cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate

# Check Neo4j
echo "🌐 NEO4J (Knowledge Graph)"
echo "------------------------"
python3 << 'PYTHON_NEO4J'
try:
    from db.neo4j_client import Neo4jClient
    client = Neo4jClient()
    
    # Total nodes
    result = client.execute_query('MATCH (n) RETURN count(n) as count')
    total_nodes = result[0]['count']
    print(f"   Total Nodes: {total_nodes:,}")
    
    # Total relationships
    result = client.execute_query('MATCH ()-[r]->() RETURN count(r) as count')
    total_rels = result[0]['count']
    print(f"   Total Relationships: {total_rels:,}")
    
    # Node types
    result = client.execute_query('CALL db.labels() YIELD label RETURN label LIMIT 10')
    print(f"   Node Types: {len(result)} (showing top)")
    for r in result[:5]:
        label_count = client.execute_query(f'MATCH (n:`{r["label"]}`) RETURN count(n) as count')
        print(f"      • {r['label']}: {label_count[0]['count']:,}")
    
    client.close()
    print("   ✅ Connected")
except Exception as e:
    print(f"   ❌ Failed: {str(e)[:80]}")
PYTHON_NEO4J

echo ""

# Check Pinecone
echo "📊 PINECONE (Vector Database)"
echo "------------------------"
python3 << 'PYTHON_PINECONE'
try:
    from config import Config
    from pinecone import Pinecone
    
    pc = Pinecone(api_key=Config.PINECONE_API_KEY)
    indexes_result = pc.list_indexes()
    
    # Handle different API versions
    if hasattr(indexes_result, 'indexes'):
        indexes = list(indexes_result.indexes())
    elif hasattr(indexes_result, 'names'):
        indexes = list(indexes_result.names())
    else:
        indexes = list(indexes_result)
    
    print(f"   Total Indexes: {len(indexes)}")
    
    total_vectors = 0
    for idx in indexes:
        index_name = idx.name if hasattr(idx, 'name') else str(idx)
        index = pc.Index(index_name)
        stats = index.describe_index_stats()
        vector_count = stats.get('total_vector_count', 0)
        total_vectors += vector_count
        print(f"      • {index_name}: {vector_count:,} vectors")
    
    print(f"   Total Vectors: {total_vectors:,}")
    print("   ✅ Connected")
except Exception as e:
    print(f"   ❌ Failed: {str(e)[:80]}")
PYTHON_PINECONE

echo ""

# Check MongoDB
echo "🍃 MONGODB (Document Database)"
echo "------------------------"
python3 << 'PYTHON_MONGO'
try:
    from config import Config
    from pymongo import MongoClient
    
    client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=5000)
    client.admin.command('ping')
    
    db_names = [d for d in client.list_database_names() if d not in ['admin', 'local', 'config']]
    print(f"   Total Databases: {len(db_names)}")
    
    total_docs = 0
    for db_name in db_names:
        db = client[db_name]
        collections = db.list_collection_names()
        db_total = 0
        for coll in collections:
            count = db[coll].count_documents({})
            db_total += count
        total_docs += db_total
        if db_total > 0:
            print(f"      • {db_name}: {db_total:,} documents in {len(collections)} collections")
    
    print(f"   Total Documents: {total_docs:,}")
    print("   ✅ Connected")
    client.close()
except ImportError:
    print("   ⚠️  pymongo not installed (pip install pymongo)")
except Exception as e:
    print(f"   ❌ Failed: {str(e)[:80]}")
PYTHON_MONGO

echo ""
echo "=" * 70
echo "✅ Database check complete!"

