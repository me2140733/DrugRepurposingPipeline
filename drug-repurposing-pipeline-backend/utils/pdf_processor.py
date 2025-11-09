import pdfplumber
from typing import List, Dict
import re

def clean_text(text: str) -> str:
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'(?<=[.!?])\s+', '\n', text)
    text = re.sub(r'[\n]{3,}', '\n\n', text)
    return text.strip()

def chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> List[str]:
    chunks = []
    sentences = text.split('.')
    current_chunk = []
    current_size = 0
    
    for sentence in sentences:
        current_chunk.append(sentence)
        current_size += len(sentence.split())
        
        if current_size >= chunk_size:
            chunks.append('.'.join(current_chunk))
            current_chunk = current_chunk[-overlap:]
            current_size = sum(len(s.split()) for s in current_chunk)
    
    return chunks

def extract_text_from_pdf(pdf_path: str) -> str:
    with pdfplumber.open(pdf_path) as pdf:
        text = ""
        for page in pdf.pages:
            text += page.extract_text() + "\n"
    return clean_text(text)