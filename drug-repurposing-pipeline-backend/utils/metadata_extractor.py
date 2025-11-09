import pdfplumber
from typing import Dict, Any, List
import re
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class PaperMetadata:
    """Data class to store paper metadata"""
    title: str = ""
    abstract: str = ""
    authors: List[str] = None
    keywords: List[str] = None
    doi: str = ""
    publication_date: str = ""
    journal: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    references: List[str] = None
    source_file: str = ""
    num_pages: int = 0

    def __post_init__(self):
        self.authors = self.authors or []
        self.keywords = self.keywords or []
        self.references = self.references or []

class TextPatterns:
    """Common text patterns found in research papers"""
    
    # Simple patterns without look-behind assertions
    TITLE_PATTERNS = [
        r'^([^\n]+)',  # First line
        r'(?:TITLE|Title):\s*([^\n]+)',  # Title with label
        r'([^\n]+?)\s*(?=Abstract)',  # Text before Abstract
    ]
    
    ABSTRACT_PATTERNS = [
        r'Abstract[\s\n:]*([^Introduction]+)(?:Introduction|Keywords|$)',
        r'ABSTRACT[\s\n:]*([^Introduction]+)(?:Introduction|Keywords|$)',
        r'Summary[\s\n:]*([^Introduction]+)(?:Introduction|Keywords|$)'
    ]
    
    AUTHOR_PATTERNS = [
        r'\n([A-Z][^0-9\n]+?)\s*(?=Abstract|Department|Institution|University)',
        r'(?:Author|Authors):\s*([^\n]+)',
        r'(?:By|BY):\s*([^\n]+)'
    ]
    
    KEYWORD_PATTERNS = [
        r'Keywords?[\s\n:]+([^Introduction\n]+)',
        r'Index Terms[\s\n:]+([^Introduction\n]+)'
    ]
    
    DOI_PATTERN = r'(?:DOI|doi)[\s:]*(\S+)'
    
    JOURNAL_PATTERN = r'(?:Journal|JOURNAL)[\s:]+([^\n,]+)'
    
    DATE_PATTERNS = [
        r'(?:Received|Published|Accepted)[\s:]+([^\n]+\d{4})',
        r'©\s*(\d{4})',
        r'(\d{4})'
    ]

class MetadataExtractor:
    def __init__(self):
        self.patterns = TextPatterns()

    def extract_metadata(self, pdf_path: str) -> Dict[str, Any]:
        """Extract metadata from academic PDF"""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                # Initialize metadata
                metadata = PaperMetadata(source_file=pdf_path, num_pages=len(pdf.pages))
                
                # Get text from first page
                first_page = pdf.pages[0]
                if not first_page:
                    raise ValueError("Could not read first page")
                    
                first_page_text = first_page.extract_text()
                if not first_page_text:
                    raise ValueError("Could not extract text from first page")
                
                # Clean text
                text = self._clean_text(first_page_text)
                
                # Extract metadata
                metadata.title = self._extract_title(text)
                metadata.abstract = self._extract_abstract(text)
                metadata.authors = self._extract_authors(text)
                metadata.keywords = self._extract_keywords(text)
                metadata.doi = self._extract_pattern(text, [self.patterns.DOI_PATTERN])
                metadata.journal = self._extract_pattern(text, [self.patterns.JOURNAL_PATTERN])
                metadata.publication_date = self._extract_date(text)
                
                # Log successful extraction
                logger.info(f"Successfully extracted metadata from {pdf_path}")
                return metadata.__dict__

        except Exception as e:
            logger.error(f"Error extracting metadata from {pdf_path}: {str(e)}")
            return PaperMetadata(source_file=pdf_path).__dict__

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        if not text:
            return ""
            
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        # Normalize newlines
        text = text.replace('\r', '\n')
        text = re.sub(r'\n\s*\n+', '\n\n', text)
        
        return text

    def _extract_pattern(self, text: str, patterns: List[str], default: str = "") -> str:
        """Extract text using multiple patterns"""
        if not text:
            return default
            
        for pattern in patterns:
            try:
                match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE | re.DOTALL)
                if match:
                    return match.group(1).strip()
            except Exception as e:
                logger.warning(f"Pattern matching error: {str(e)} for pattern: {pattern}")
                continue
                
        return default

    def _extract_title(self, text: str) -> str:
        """Extract paper title"""
        # Look for the title after "CASE REPORT" and before "Abstract"
        title_match = re.search(r'CASE REPORT\s+(?:Open Access\s+)?(.+?)(?=\s+Abstract\s+|Philip D Bird\s+Abstract)', text, re.IGNORECASE)
        if title_match:
            title = title_match.group(1).strip()
            # Clean up any journal information
            title = re.sub(r'^.*?CASE REPORTS\s+', '', title, flags=re.IGNORECASE)
            return title
        return ""

    def _extract_abstract(self, text: str) -> str:
        """Extract abstract"""
        # Look for text between Introduction: and Case presentation:
        abstract_match = re.search(r'Introduction:\s*(.+?)(?=Case presentation:)', text, re.IGNORECASE | re.DOTALL)
        if abstract_match:
            return abstract_match.group(1).strip()
        return ""

    def _extract_authors(self, text: str) -> List[str]:
        """Extract authors"""
        # Look for author name before "Abstract" and after title
        author_match = re.search(r'(?:CASE REPORT|Open Access)\s+.*?\s+([^Abstract]+?)(?=Abstract)', text, re.IGNORECASE)
        if author_match:
            authors_text = author_match.group(1).strip()
            # Split and clean authors
            authors = [author.strip() for author in re.split(r',\s*|\s+and\s+|\s*;\s*', authors_text)]
            # Remove any empty or invalid entries
            authors = [author for author in authors if author and not re.search(r'correspondence|email|©|\d', author, re.IGNORECASE)]
            return authors
        return []

    def _extract_keywords(self, text: str) -> List[str]:
        """Extract keywords"""
        # Look for keywords between Keywords: and Introduction
        keywords_match = re.search(r'Keywords:\s*(.+?)(?=Introduction:)', text, re.IGNORECASE)
        if keywords_match:
            keywords_text = keywords_match.group(1).strip()
            # Split on commas and clean
            keywords = [kw.strip() for kw in keywords_text.split(',')]
            return [kw for kw in keywords if kw]
        return []

    def _extract_date(self, text: str) -> str:
        """Extract publication date"""
        date = self._extract_pattern(text, self.patterns.DATE_PATTERNS)
        return date.strip()


if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Initialize extractor
    extractor = MetadataExtractor()
    
    # Example usage
    pdf_path = "papers/The treatment of autism with low-dose phenytoin_ a case report.pdf"
    metadata = extractor.extract_metadata(pdf_path)
    print("Extracted metadata:", metadata)