# 🔍 Database Entity Count Check

## Run This Command:

```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate
python check_databases.py
```

## Expected Output:

The script will check all three databases and count entities in each:

### 1. **Neo4j (Knowledge Graph)**
- Node types (labels) with counts
- Total nodes
- Relationship types with counts
- Total relationships

### 2. **Pinecone (Vector Database)**  
- All indexes
- Vector counts per index
- Dimensions
- Namespaces

### 3. **MongoDB (Document Database)**
- All databases
- Collections per database
- Document counts per collection
- Total documents

---

## Your Database Configuration:

Based on your `Backend.env`:

### ✅ Neo4j:
- **URI**: `bolt://94.202.21.171:8687`
- **Username**: `neo4j`
- **Password**: `prime007!`

### ✅ Pinecone:
- **API Key**: `pcsk_4Fkf7z_...`
- **Environment**: `gcp-starter`

### ✅ MongoDB:
- **URI**: `mongodb+srv://renaiscentuae:...`

---

## If Permission Error Occurs:

Run directly in your terminal (not through this IDE):

```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend

# Activate virtual environment
source arvia/bin/activate

# Run the checker
python check_databases.py
```

---

## Quick Count Commands:

If you want to check individual databases:

### Neo4j Quick Count:
```bash
source arvia/bin/activate
python -c "
from db.neo4j_client import Neo4jClient

client = Neo4jClient()

# Get total nodes
result = client.execute_query('MATCH (n) RETURN count(n) as count')
print(f'Total Nodes: {result[0][\"count\"]:,}')

# Get total relationships
result = client.execute_query('MATCH ()-[r]->() RETURN count(r) as count')
print(f'Total Relationships: {result[0][\"count\"]:,}')

client.close()
"
```

### Pinecone Quick Count:
```bash
source arvia/bin/activate
python -c "
from config import Config
from pinecone import Pinecone

pc = Pinecone(api_key=Config.PINECONE_API_KEY)
indexes = list(pc.list_indexes())

print(f'Pinecone Indexes: {len(indexes)}')

for idx in indexes:
    index_name = idx.name if hasattr(idx, 'name') else str(idx)
    index = pc.Index(index_name)
    stats = index.describe_index_stats()
    print(f'  {index_name}: {stats[\"total_vector_count\"]:,} vectors')
"
```

### MongoDB Quick Count:
```bash
source arvia/bin/activate
python -c "
from config import Config
from pymongo import MongoClient

client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=5000)
db_names = [d for d in client.list_database_names() if d not in ['admin', 'local', 'config']]

print(f'MongoDB Databases: {len(db_names)}')

for db_name in db_names:
    db = client[db_name]
    collections = db.list_collection_names()
    total = sum(db[c].count_documents({}) for c in collections)
    print(f'  {db_name}: {total:,} documents across {len(collections)} collections')

client.close()
"
```

---

## Troubleshooting:

### If Neo4j fails:
- Check if Neo4j server is running
- Verify credentials in .env file
- Test connection: `bolt://94.202.21.171:8687`

### If Pinecone fails:
- Verify API key is correct
- Check if you have active indexes
- Ensure environment matches your account

### If MongoDB fails:
- Install pymongo: `pip install pymongo`
- Check connection string is valid
- Verify network access to MongoDB Atlas

---

## What This Tells You:

The entity counts will help you understand:
- **Neo4j**: How many diseases, drugs, genes, proteins, pathways are in your knowledge graph
- **Pinecone**: How many research paper embeddings you have stored
- **MongoDB**: How many documents/records are stored

This is useful for:
- Verifying data has been loaded
- Understanding the scale of your data
- Debugging missing entities
- Planning queries and analyses

