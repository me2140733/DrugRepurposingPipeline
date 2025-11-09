# Standalone Knowledge Base Creator

A standalone tool for creating and scoring disease knowledge bases using OpenTargets API, PrimeKG Neo4j database, MongoDB Atlas for caching, and Azure OpenAI.

## Overview

This tool takes a disease name, verifies if it exists in a Neo4j knowledge graph, creates a comprehensive knowledge base using external APIs and the PrimeKG knowledge graph, and scores the entities using Azure OpenAI for relevance assessment.

## Features

- **Disease Verification**: Checks if a disease exists in your Neo4j knowledge graph
- **MongoDB Caching**: Automatically checks MongoDB Atlas for existing scored knowledge bases before creating new ones
- **Knowledge Base Creation**: Fetches genes from OpenTargets API and GO terms from PrimeKG Neo4j database
- **Optimized GO Term Retrieval**: Uses the integrated PrimeKG Harvard knowledge graph for fast GO term lookup instead of external APIs
- **AI-Powered Scoring**: Uses Azure OpenAI to score entity relevance to the disease
- **Automated Storage**: Stores scored knowledge bases in MongoDB Atlas for future reuse
- **Normalized Naming**: Follows consistent naming conventions for output files
- **Comprehensive Logging**: Detailed logging throughout the process

## File Structure

```
standalone_kb_creator/
├── main.py                     # Main orchestration script
├── config.py                   # Configuration management
├── neo4j_client.py            # Neo4j database client
├── mongo_client.py            # MongoDB Atlas client for caching
├── knowledge_base_creator.py   # Knowledge base creation logic (PrimeKG-based)
├── score_knowledge_base.py     # AI scoring logic
├── test_primekg_queries.py     # Test script for PrimeKG queries
├── test_mongodb.py            # Test script for MongoDB Atlas operations
├── requirements.txt            # Python dependencies
├── env_example.txt            # Environment variables example
├── README.md                  # This file
├── utils/
│   ├── __init__.py
│   └── logging_utils.py       # Logging utilities
└── web/
    ├── __init__.py
    ├── app_go_terms.py         # Legacy GO terms API integration (not used)
    └── app_gene_info.py        # Legacy gene information API integration (not used)
```

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Environment Configuration

Copy the example environment file and configure your credentials:

```bash
cp env_example.txt .env
```

Edit `.env` with your credentials:

```bash
# Neo4j Database Configuration (PrimeKG)
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password_here

# MongoDB Atlas Configuration (Knowledge Base Storage)
MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority

# Azure OpenAI Configuration
AZURE_OPENAI_API_KEY=your_azure_openai_api_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_GPT_4o_MINI_DEPLOYMENT_NAME=your_deployment_name
AZURE_GPT_4o_MINI_API_VERSION=2023-05-15

# Optional: Email for PubMed API (improves rate limits)
PUBMED_EMAIL=your_email@example.com
```

### 3. PrimeKG Database Setup

Ensure your Neo4j database contains the PrimeKG (Precision Medicine Knowledge Graph) with the following node types and relationships:

- **Node Types**: `gene_protein`, `biological_process`, `molecular_function`, `cellular_component`
- **Relationships**: `bioprocess_protein`, `molfunc_protein`, `cellcomp_protein`

## Usage

### Basic Usage

```bash
python main.py --disease "cystic fibrosis"
```

### Advanced Usage

```bash
# Specify custom output directory
python main.py --disease "autism spectrum disorder" --output-dir ./my_knowledge_bases

# Skip Neo4j verification (useful for testing)
python main.py --disease "alzheimer disease" --skip-neo4j-check

# Enable verbose logging
python main.py --disease "diabetes mellitus" --verbose
```

### Testing PrimeKG Connectivity

Test your PrimeKG setup and queries:

```bash
python test_primekg_queries.py
```

### Testing MongoDB Atlas Connectivity

Test your MongoDB Atlas connection and operations:

```bash
python test_mongodb.py
```

### Command Line Options

- `--disease, -d`: Disease name to create knowledge base for (required)
- `--output-dir, -o`: Output directory for knowledge base files (default: ./knowledge_bases)
- `--skip-neo4j-check`: Skip Neo4j disease verification
- `--verbose, -v`: Enable verbose logging

## Process Flow

1. **Disease Verification**: Checks if the disease exists in Neo4j knowledge graph
2. **MongoDB Cache Check**: Searches MongoDB Atlas for existing scored knowledge base
   - If found: Retrieves and returns the cached scored knowledge base
   - If not found: Proceeds to create new knowledge base
3. **Knowledge Base Creation** (if not cached):
   - Searches OpenTargets for the disease EFO ID
   - Fetches top 100 associated genes with scores from OpenTargets API
   - Retrieves GO terms for the top 10 genes directly from PrimeKG Neo4j database

- Selects the most frequent GO terms: 60 biological processes, 20 molecular functions, 20 cellular components
  - Organizes data into biological processes, molecular functions, and cellular components

4. **AI Scoring** (if not cached):
   - Uses Azure OpenAI to score each entity type for relevance to the disease
   - Processes entities in batches to handle API limits
   - Provides explanations for each score
5. **Storage and Output**:
   - Stores scored knowledge base in MongoDB Atlas for future reuse
   - Saves unscored knowledge base as `{disease_name}_kb.json`
   - Saves scored knowledge base as `{disease_name}_kb_scored.json`

## Key Improvements

### PrimeKG Integration

The new approach uses the Harvard PrimeKG database for GO term retrieval, which provides:

- **Faster Performance**: Direct Neo4j queries instead of multiple API calls
- **Better Reliability**: No external API rate limits or timeouts
- **Comprehensive Coverage**: PrimeKG contains extensive GO term annotations
- **Reduced Dependencies**: Fewer external API dependencies

### GO Term Query Structure

The system uses the following Cypher queries to retrieve GO terms:

```cypher
# Biological Processes
MATCH (g:gene_protein {name: $gene_symbol})-[:bioprocess_protein]-(bp:biological_process)
RETURN bp.name as term_name, bp.id as go_id

# Molecular Functions
MATCH (g:gene_protein {name: $gene_symbol})-[:molfunc_protein]-(mf:molecular_function)
RETURN mf.name as term_name, mf.id as go_id

# Cellular Components
MATCH (g:gene_protein {name: $gene_symbol})-[:cellcomp_protein]-(cc:cellular_component)
RETURN cc.name as term_name, cc.id as go_id
```

## Output Files

### Naming Convention

Disease names are normalized for file naming:

- Lowercase conversion
- Spaces replaced with underscores
- Hyphens replaced with underscores

Examples:

- "Cystic Fibrosis" → `cystic_fibrosis_kb.json`
- "Autism Spectrum Disorder" → `autism_spectrum_disorder_kb.json`

### File Structure

**Unscored Knowledge Base** (`{disease}_kb.json`):

```json
{
  "disease": "Cystic fibrosis",
  "genes": {
    "CFTR": 0.95,
    "SCNN1A": 0.78,
    ...
  },
  "biological_processes": {
    "chloride transport": 0.0,
    "ion transport": 0.0,
    ...
  },
  "molecular_functions": {
    "chloride channel activity": 0.0,
    ...
  },
  "cellular_components": {
    "plasma membrane": 0.0,
    ...
  }
}
```

**Scored Knowledge Base** (`{disease}_kb_scored.json`):

```json
{
  "disease": "Cystic fibrosis",
  "genes": {
    "CFTR": 0.95,
    "SCNN1A": 0.78,
    ...
  },
  "biological_processes": {
    "chloride transport": 0.92,
    "ion transport": 0.85,
    ...
  },
  "molecular_functions": {
    "chloride channel activity": 0.95,
    ...
  },
  "cellular_components": {
    "plasma membrane": 0.78,
    ...
  },
  "scoring_timestamp": "2024-01-15 14:30:22",
  "scoring_method": "azure_openai"
}
```

## Dependencies

### Primary APIs and Databases

- **OpenTargets API**: For disease-gene associations and disease information
- **PrimeKG Neo4j Database**: For GO terms (biological processes, molecular functions, cellular components)
- **MongoDB Atlas**: For caching scored knowledge bases (database: `knowledge_bases`, collection: `disease_entity_scores`)
- **Azure OpenAI**: For entity relevance scoring

### Legacy Dependencies (No Longer Used)

- ~~UniProt API~~: Replaced by PrimeKG for GO term retrieval
- ~~QuickGO API~~: No longer needed as fallback

## Error Handling

- Graceful handling of API failures
- Continuation on partial failures
- Detailed error logging
- Validation of required environment variables
- Neo4j connection error handling

## Troubleshooting

### Common Issues

1. **Neo4j Connection Issues**:

   - Verify `NEO4J_URI`, `NEO4J_USERNAME`, and `NEO4J_PASSWORD` in `.env`
   - Ensure Neo4j server is running
   - Test connection with `python test_primekg_queries.py`

2. **MongoDB Atlas Connection Issues**:

   - Verify `MONGO_URI` in `.env` file
   - Ensure MongoDB Atlas cluster is running and accessible
   - Check network connectivity and IP whitelist settings
   - Test connection with `python test_mongodb.py`

3. **Missing GO Terms**:

   - Verify PrimeKG database contains the required node types and relationships
   - Check gene symbols match exactly (case-sensitive)
   - Run test script to verify sample genes have GO terms

4. **Azure OpenAI Errors**:
   - Verify Azure OpenAI credentials in `.env`
   - Check deployment name and API version
   - Monitor rate limits and quotas

## Performance

- **MongoDB Cache Hit**: ~1-2 seconds to retrieve existing scored knowledge base
- **Gene Retrieval**: ~2-5 seconds for 100 genes from OpenTargets
- **GO Term Retrieval**: ~0.1-0.5 seconds per gene from PrimeKG (significantly faster than API-based approach)
- **AI Scoring**: ~30-60 seconds depending on entity count and batch size
- **MongoDB Storage**: ~1-3 seconds to store scored knowledge base
- **Total Time**:
  - Cache hit: ~1-2 seconds
  - New knowledge base: 2-5 minutes (vs 10-20 minutes with API-based GO term retrieval)

## License

This tool is part of the BioNexus knowledge graph project.
