import os
import logging
import threading
from services.paper_fetcher import PaperFetcher
from services.embedding_service import EmbeddingService
from services.vector_store import VectorStore
from services.rag_agent import RAGAgent
from services.session_service import send_update, update_session_state
from utils.metadata_extractor import MetadataExtractor
from utils.pdf_processor import extract_text_from_pdf, chunk_text
from utils.cleanup_utils import cleanup
from config import Config
from collections import namedtuple

logger = logging.getLogger(__name__)

def process_papers(app, session_id, pdf_paths, metadata_extractor, embedding_service):
    """Process PDFs and create vectors with embeddings and metadata"""
    vectors = []
    total_papers = len(pdf_paths)
    
    for idx, pdf_path in enumerate(pdf_paths):
        try:
            progress = int((idx / total_papers) * 100)
            paper_name = os.path.basename(pdf_path)
            send_update(app, session_id, "processing_paper", f"Processing paper: {paper_name}", progress=progress)
            
            # Extract text and metadata
            send_update(app, session_id, "status_update", f"Extracting text from {paper_name}")
            text = extract_text_from_pdf(pdf_path)
            
            send_update(app, session_id, "status_update", f"Extracting metadata from {paper_name}")
            metadata = metadata_extractor.extract_metadata(pdf_path)
            
            if not text or not metadata:
                logger.warning(f"Skipping {pdf_path} - Failed to extract text or metadata")
                send_update(app, session_id, "warning", f"Skipping {paper_name} - Failed to extract text or metadata")
                continue
            
            # Chunk text
            send_update(app, session_id, "status_update", f"Chunking text from {paper_name}")
            chunks = chunk_text(text, Config.CHUNK_SIZE, Config.CHUNK_OVERLAP)
            send_update(app, session_id, "info", f"Created {len(chunks)} chunks from {paper_name}")
            
            # Create embeddings
            send_update(app, session_id, "status_update", f"Creating embeddings for {paper_name}", progress=progress)
            embeddings = embedding_service.create_embeddings(chunks)
            
            # Prepare vectors
            chunk_count = len(chunks)
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                # Only send updates for every 10% of chunks to avoid flooding
                if i % max(1, int(chunk_count/10)) == 0:
                    chunk_progress = int((i / chunk_count) * 100)
                    send_update(app, session_id, "status_update", 
                              f"Processing chunk {i+1}/{chunk_count} for {paper_name}",
                              progress=chunk_progress)
                
                vectors.append({
                    'id': f"{os.path.basename(pdf_path)}_{i}",
                    'values': embedding,
                    'metadata': {
                        **metadata,
                        'text': chunk,
                        'chunk_index': i,
                        'source': pdf_path
                    }
                })
                
        except Exception as e:
            error_msg = f"Error processing paper {pdf_path}: {str(e)}"
            logger.error(error_msg)
            send_update(app, session_id, "error", error_msg)
            continue
    
    return vectors

def process_query_task(app, session_id, query, max_papers=None):
    """Background task to process the research query"""
    try:
        # Use provided max_papers or fallback to config default
        if max_papers is None:
            max_papers = Config.MAX_PAPERS
        
        # Make sure max_papers is within the valid range (1-10)
        max_papers = max(1, min(10, max_papers))
            
        # Initialize session state
        update_session_state(
            app,
            session_id,
            isProcessing=True,
            isReady=False,
            progress=0,
            currentStage="Initializing",
            query=query,
            max_papers=max_papers
        )
        
        # Initialize services
        paper_fetcher = PaperFetcher("./papers")
        # Use Azure OpenAI for embeddings
        embedding_service = EmbeddingService(
            api_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_EMBEDDINGS_API_VERSION,
            embedding_deployment=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME,
        )
        vector_store = VectorStore(Config.PINECONE_API_KEY, Config.PINECONE_ENV)
        metadata_extractor = MetadataExtractor()
        
        index_name = None
        session_dir = None
        paper_filenames = []
        
        # Create papers directory if it doesn't exist
        os.makedirs("./papers", exist_ok=True)
        
        # Fetch papers
        send_update(app, session_id, "stage_update", "Fetching papers from repositories", progress=0)
        
        # Pass max_papers to the fetch_papers method
        pdf_paths, session_dir, paper_filenames = paper_fetcher.fetch_papers(query, max_papers)
        
        if not pdf_paths:
            send_update(app, session_id, "error", "No papers were downloaded. Please check your query and try again.")
            return
        
        # Store session information for cleanup
        app.session_states[session_id].update({
            "session_dir": session_dir,
            "paper_filenames": paper_filenames
        })
            
        send_update(app, session_id, "info", f"Downloaded {len(pdf_paths)} papers", progress=20)
        
         # Create new index with unique name including session ID for easier tracking
        send_update(app, session_id, "stage_update", "Creating vector database", progress=25)
        # Use only lowercase alphanumeric characters and hyphens for the index name
        sanitized_session_id = session_id[:8].lower()
        index_name = vector_store.create_index(name_prefix=f"query-{sanitized_session_id}")
        # Store index name in session state
        app.session_states[session_id].update({"index_name": index_name})
        
        send_update(app, session_id, "info", f"Created vector index: {index_name}", progress=30)
        
        # Process papers and create vectors
        send_update(app, session_id, "stage_update", "Processing papers and creating embeddings", progress=35)
        vectors = process_papers(app, session_id, pdf_paths, metadata_extractor, embedding_service)
        if not vectors:
            send_update(app, session_id, "error", "No vectors created from papers")
            cleanup(app, session_id)
            return
            
        send_update(app, session_id, "info", f"Created {len(vectors)} vectors", progress=70)
        
        # Upsert vectors
        send_update(app, session_id, "stage_update", "Uploading vectors to database", progress=75)
        vector_store.upsert_vectors(vectors)
        send_update(app, session_id, "info", "Vectors uploaded to database", progress=90)
        
        # Initialize RAG agent (Azure OpenAI for embeddings, K2 Think for LLM)
        send_update(app, session_id, "stage_update", "Initializing AI research assistant", progress=95)
        rag_agent = RAGAgent(
            # Azure OpenAI for embeddings
            azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            azure_api_key=Config.AZURE_OPENAI_API_KEY,
            azure_api_version=Config.AZURE_EMBEDDINGS_API_VERSION,
            embedding_deployment=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME,
            # K2 Think for LLM
            k2think_api_key=Config.K2_THINK_API_KEY,
            k2think_base_url=Config.K2_THINK_BASE_URL,
            llm_model=Config.LLM_MODEL,
            # Pinecone
            pinecone_api_key=Config.PINECONE_API_KEY,
            index_name=index_name
        )
        
        # Store the index_name and agent in a session storage for later use
        SessionData = namedtuple('SessionData', ['index_name', 'rag_agent'])
        app.config[f'session_{session_id}'] = SessionData(index_name, rag_agent)
        
        send_update(app, session_id, "complete", "Research Assistant is ready", progress=100)
        
    except Exception as e:
        error_msg = f"Error during execution: {str(e)}"
        logger.error(error_msg)
        send_update(app, session_id, "error", error_msg)
        cleanup(app, session_id)

def start_query_process(app, query, max_papers=None, session_id=None):
    """Start the query processing in a background thread"""
    from services.session_service import create_session
    
    # Generate session ID if not provided
    if not session_id:
        session_id = create_session()
    
    # Start processing in a background thread
    thread = threading.Thread(target=process_query_task, args=(app, session_id, query, max_papers))
    thread.daemon = True
    thread.start()
    
    return session_id