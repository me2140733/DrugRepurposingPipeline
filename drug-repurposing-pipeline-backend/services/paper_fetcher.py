import subprocess
from typing import List, Dict, Tuple
import os
import re
import logging
import uuid
import shutil
from datetime import datetime

logger = logging.getLogger(__name__)

class PaperFetcher:
    def __init__(self, base_output_dir: str):
        self.base_output_dir = base_output_dir
        
    def fetch_papers(self, query: str, max_papers: int = 5) -> Tuple[List[str], str, List[str]]:
        """
        Fetch papers using PyPaperBot
        
        Args:
            query: The search query string
            max_papers: Maximum number of papers to download (1-10)
            
        Returns:
            Tuple containing:
            - List of paths to newly downloaded papers
            - Session directory path (for cleanup)
            - List of paper filenames (for cleanup reference)
        """
        try:
            # Ensure max_papers is within valid range
            max_papers = max(1, min(10, max_papers))
            
            # Create base output directory if it doesn't exist
            os.makedirs(self.base_output_dir, exist_ok=True)
            
            # Create a unique session directory for this query
            session_id = str(uuid.uuid4())[:8]
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            clean_query = re.sub(r'[^\w]', '_', query)[:30]  # Truncate to avoid too long paths
            
            session_dir = os.path.join(self.base_output_dir, f"{timestamp}_{clean_query}_{session_id}")
            os.makedirs(session_dir, exist_ok=True)
            
            logger.info(f"Created session directory for query: {session_dir}")
            logger.info(f"Set to download maximum of {max_papers} papers")
            
            # Calculate scholar-pages and results-per-page to get desired number of papers
            # PyPaperBot tends to download fewer papers than requested, so we request more
            # to increase chances of getting close to max_papers
            
            # We'll use a single page but increase results per page
            scholar_pages = 1
            scholar_results = max_papers  # Request max_papers results per page
            
            # Construct PyPaperBot command
            command = [
                "python", "-m", "PyPaperBot",
                "--query", query,
                "--scholar-pages", str(scholar_pages),
                "--max-dwn-year", str(max_papers),  # Keep this as max_papers for backward compatibility
                "--dwn-dir", session_dir,
                "--scholar-results", str(scholar_results)  # Set the results per page
            ]
            
            logger.info(f"Executing PyPaperBot with command: {' '.join(command)}")
            
            # Execute PyPaperBot
            subprocess.run(command, check=True)
            
            # Get list of downloaded papers
            downloaded_papers = [
                os.path.join(session_dir, f) 
                for f in os.listdir(session_dir) 
                if f.endswith('.pdf')
            ]
            
            # If we downloaded more than max_papers, keep only the first max_papers
            if len(downloaded_papers) > max_papers:
                logger.info(f"Downloaded {len(downloaded_papers)} papers, limiting to {max_papers} as requested")
                excess_papers = downloaded_papers[max_papers:]
                downloaded_papers = downloaded_papers[:max_papers]
                
                # Remove excess papers
                for paper in excess_papers:
                    try:
                        os.remove(paper)
                        logger.info(f"Removed excess paper: {os.path.basename(paper)}")
                    except Exception as e:
                        logger.warning(f"Failed to remove excess paper {paper}: {e}")
            
            # Keep track of the filenames for cleanup reference
            paper_filenames = [os.path.basename(p) for p in downloaded_papers]
            
            logger.info(f"Downloaded {len(downloaded_papers)} papers in session {session_id}")
            
            return downloaded_papers, session_dir, paper_filenames
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Error running PyPaperBot: {e}")
            return [], "", []
        except Exception as e:
            logger.error(f"Unexpected error in paper fetcher: {e}")
            return [], "", []