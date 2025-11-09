from config import Config
from services.paper_fetcher import PaperFetcher
from services.embedding_service import EmbeddingService
from services.vector_store import VectorStore
from services.rag_agent import RAGAgent
from utils.pdf_processor import extract_text_from_pdf, chunk_text
from utils.metadata_extractor import MetadataExtractor
import os
from typing import List, Dict
import logging
from tqdm import tqdm

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def process_papers(pdf_paths: List[str], metadata_extractor: MetadataExtractor, 
                  embedding_service: EmbeddingService) -> List[Dict]:
    """Process PDFs and create vectors with embeddings and metadata"""
    vectors = []
    
    for pdf_path in tqdm(pdf_paths, desc="Processing papers"):
        try:
            logger.info(f"Processing paper: {pdf_path}")
            
            # Extract text and metadata
            text = extract_text_from_pdf(pdf_path)
            metadata = metadata_extractor.extract_metadata(pdf_path)
            
            if not text or not metadata:
                logger.warning(f"Skipping {pdf_path} - Failed to extract text or metadata")
                continue
            
            # Chunk text
            chunks = chunk_text(text, Config.CHUNK_SIZE, Config.CHUNK_OVERLAP)
            logger.info(f"Created {len(chunks)} chunks from paper")
            
            # Create embeddings
            embeddings = embedding_service.create_embeddings(chunks)
            
            # Prepare vectors
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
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
            logger.error(f"Error processing paper {pdf_path}: {e}")
            continue
    
    return vectors

def cleanup(index_name: str, vector_store: VectorStore):
    """Cleanup function to delete index and temporary files"""
    try:
        if index_name:
            logger.info("Cleaning up - deleting Pinecone index")
            vector_store.delete_index()
        
        # Clean up downloaded papers
        if os.path.exists("./papers"):
            for file in os.listdir("./papers"):
                if file.endswith(".pdf"):
                    try:
                        os.remove(os.path.join("./papers", file))
                    except Exception as e:
                        logger.error(f"Error removing file {file}: {e}")
            logger.info("Cleaned up downloaded papers")
            
    except Exception as e:
        logger.error(f"Error during cleanup: {e}")

def main():
    # Initialize services
    paper_fetcher = PaperFetcher("./papers")
    # Use Azure OpenAI for embeddings
    embedding_service = EmbeddingService(
            api_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_EMBEDDINGS_API_VERSION,
            embedding_deployment=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME
        )
    vector_store = VectorStore(Config.PINECONE_API_KEY, Config.PINECONE_ENV)
    metadata_extractor = MetadataExtractor()
    
    index_name = None
    
    try:
        print("\n=== Research Paper Query System ===")
        # Get user query
        query = input("\nEnter your research query: ")
        logger.info(f"Processing query: {query}")
        
        # Create papers directory if it doesn't exist
        os.makedirs("./papers", exist_ok=True)
        
        print("\nFetching papers...")
        # Fetch papers
        pdf_paths = paper_fetcher.fetch_papers(query, Config.MAX_PAPERS)
        if not pdf_paths:
            logger.error("No papers were downloaded. Please check your query and try again.")
            return
        
        print(f"\nDownloaded {len(pdf_paths)} papers")
        
        # Create new index
        print("\nCreating vector database...")
        index_name = vector_store.create_index()
        logger.info(f"Created Pinecone index: {index_name}")
        
        # Process papers and create vectors
        print("\nProcessing papers and creating embeddings...")
        vectors = process_papers(pdf_paths, metadata_extractor, embedding_service)
        if not vectors:
            logger.error("No vectors created from papers")
            return
            
        print(f"\nCreated {len(vectors)} vectors")
        
        # Upsert vectors
        print("\nUploading vectors to database...")
        vector_store.upsert_vectors(vectors)
        logger.info("Vectors uploaded to Pinecone")
        
        # Initialize RAG agent (Azure OpenAI for embeddings, K2 Think for LLM)
        print("\nInitializing AI research assistant...")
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
        
        # Interactive Q&A loop
        print("\n=== Research Assistant Ready ===")
        print("You can now ask questions about the papers.")
        print("Type 'quit' or 'exit' to end the session.")
        
        chat_history = []
        while True:
            question = input("\nYour question: ")
            if question.lower() in ['quit', 'exit']:
                break
                
            try:
                print("\nSearching research papers...")
                response = rag_agent.query(question, chat_history)
                
                print("\nAnswer:", response['answer'])
                
                if response['sources']:
                    print("\nSources:")
                    for source in response['sources']:
                        print(f"- {source['title']}")
                        if source.get('journal'):
                            print(f"  Published in: {source['journal']}")
                        if source.get('publication_date'):
                            print(f"  Date: {source['publication_date']}")
                        print()
                
                # Update chat history
                chat_history.append((question, response['answer']))
                
            except Exception as e:
                logger.error(f"Error getting answer: {e}")
                print("\nSorry, there was an error processing your question. Please try again.")
        
    except Exception as e:
        logger.error(f"Error during execution: {e}")
        print("\nAn error occurred during execution. Please check the logs for details.")
    
    finally:
        print("\nCleaning up...")
        cleanup(index_name, vector_store)
        print("\nSession ended. Thank you for using the Research Assistant!")

if __name__ == "__main__":
    main()