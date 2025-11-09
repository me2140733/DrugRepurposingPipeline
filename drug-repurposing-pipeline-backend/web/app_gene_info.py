import requests
import logging
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)

def get_uniprot_accession(gene_symbol: str) -> List[str]:
    """
    Get UniProt accession IDs for a gene symbol using the UniProt API.
    
    Args:
        gene_symbol (str): Gene symbol (e.g., "CFTR")
        
    Returns:
        List[str]: List of UniProt accession IDs or empty list if not found
    """
    try:
        # UniProt API endpoint for retrieving gene information
        url = f"https://rest.uniprot.org/uniprotkb/search?query=gene:{gene_symbol}+AND+reviewed:true&format=json"
        
        response = requests.get(url)
        response.raise_for_status()
        
        data = response.json()
        
        accessions = []
        if 'results' in data and data['results']:
            # Get all UniProt accessions from the results
            for result in data['results']:
                accessions.append(result['primaryAccession'])
            
            logger.info(f"Found {len(accessions)} UniProt accessions for gene {gene_symbol}")
            return accessions
        else:
            logger.warning(f"No UniProt accession found for gene {gene_symbol}")
            return []
            
    except Exception as e:
        logger.error(f"Error retrieving UniProt accession for {gene_symbol}: {str(e)}")
        return []

def get_gene_info(gene_symbol: str) -> Optional[Dict[str, Any]]:
    """
    Get detailed information about a gene from UniProt.
    
    Args:
        gene_symbol (str): Gene symbol (e.g., "CFTR")
        
    Returns:
        Optional[Dict[str, Any]]: Dictionary with gene information or None if not found
    """
    try:
        # Get UniProt accession for the gene
        accessions = get_uniprot_accession(gene_symbol)
        
        if not accessions:
            logger.warning(f"No UniProt accession found for gene {gene_symbol}")
            return None
        
        # Use the first UniProt accession
        uniprot_id = accessions[0]
        logger.info(f"Using UniProt accession {uniprot_id} for gene info retrieval")
        
        # UniProt API endpoint for retrieving detailed protein information
        url = f"https://rest.uniprot.org/uniprotkb/{uniprot_id}?format=json"
        
        response = requests.get(url)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract gene names (primary and synonyms)
        gene_names = []
        if 'genes' in data and data['genes']:
            for gene in data['genes']:
                if 'geneName' in gene:
                    gene_names.append(gene['geneName'].get('value', ''))
                if 'synonyms' in gene:
                    for synonym in gene['synonyms']:
                        if 'value' in synonym:
                            gene_names.append(synonym['value'])
        
        # Extract protein function
        function = ""
        if 'comments' in data:
            for comment in data['comments']:
                if comment.get('commentType') == 'FUNCTION':
                    if 'texts' in comment and comment['texts']:
                        function = comment['texts'][0].get('value', '')
                        break
        
        # Extract protein name
        protein_name = data.get('proteinDescription', {}).get('recommendedName', {}).get('fullName', {}).get('value', '')
        if not protein_name and 'proteinDescription' in data and 'submissionNames' in data['proteinDescription']:
            if data['proteinDescription']['submissionNames']:
                protein_name = data['proteinDescription']['submissionNames'][0].get('fullName', {}).get('value', '')
        
        # Extract organism
        organism = data.get('organism', {}).get('scientificName', '')
        
        gene_info = {
            'gene_symbol': gene_symbol,
            'uniprot_id': uniprot_id,
            'protein_name': protein_name,
            'organism': organism,
            'function': function,
            'gene_names': gene_names
        }
        
        logger.info(f"Retrieved gene information for {gene_symbol}")
        return gene_info
        
    except Exception as e:
        logger.error(f"Error retrieving gene information for {gene_symbol}: {str(e)}")
        return None

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Example usage
    gene_info = get_gene_info("CFTR")
    if gene_info:
        print(f"Gene Symbol: {gene_info['gene_symbol']}")
        print(f"UniProt ID: {gene_info['uniprot_id']}")
        print(f"Protein Name: {gene_info['protein_name']}")
        print(f"Organism: {gene_info['organism']}")
        print(f"Function: {gene_info['function']}")
        print(f"Gene Names: {', '.join(gene_info['gene_names'])}") 