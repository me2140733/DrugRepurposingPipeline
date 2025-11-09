# Knowledge Graph PyPaperBot Agent

A framework for creating knowledge graphs from research papers, analyzing knowledge bases, and performing drug repurposing analysis.

## Installation

```bash
pip install -r requirements.txt
```

Required packages:

- openai
- pinecone-client
- pdfplumber
- PyPaperBot
- python-dotenv
- undetected-chromedriver
- langchain
- langchain-openai
- langchain-pinecone
- flask
- flask-cors
- neo4j
- gunicorn

The project structure is updated with kb_creator.py

## Project Structure

```
.
├── app.py                  # Main Flask application entry point
├── config.py               # Configuration settings
├── main.py                 # Command-line application entry point
├── requirements.txt        # Project dependencies
├── analyzers/              # Analysis modules for various data types
├── db/                     # Database connection and utilities
├── knowledge_bases/        # Storage for knowledge base files
├── knowledge_management/   # Knowledge base creation and analysis modules
│   ├── analyze_kb.py       # Knowledge base analysis utilities
│   ├── knowledge_base_creator.py # Knowledge base creation
│   ├── score_entity_kb.py  # Entity scoring
│   └── score_knowledge_base.py # Knowledge base scoring
├── papers/                 # Storage for downloaded research papers
├── routes/                 # API route definitions
├── scripts/                # Utility scripts
│   └── dump_go_terms.py    # Script for extracting GO terms
├── services/               # Core services
│   ├── embedding_service.py # Embedding generation
│   ├── paper_fetcher.py    # Research paper fetching
│   ├── qualitative_analysis.py # Qualitative analysis
│   ├── repurpose_service.py # Drug repurposing
│   ├── scoring_service.py  # Scoring utilities
│   └── txgnn_service.py    # TXGNN service integration
├── utils/                  # Utility functions
└── web/                    # Web application endpoints
    ├── app_gene_info.py    # Gene information endpoints
    ├── app_go_terms.py     # GO terms endpoints
    └── app_pathway_analysis.py # Pathway analysis endpoints
```

## Usage

### Running the Web Application

```bash
python app.py
```

### Running the Command-Line Interface

```bash
python main.py
```

### Analyzing a Knowledge Base

```bash
python -m knowledge_management.analyze_kb --knowledge-base knowledge_bases/example_kb.json
```

## License

MIT
