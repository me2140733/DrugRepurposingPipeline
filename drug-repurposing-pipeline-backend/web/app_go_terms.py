import requests
import logging
from typing import Dict, List, Optional, Any, Set
from collections import defaultdict

logger = logging.getLogger(__name__)

def get_uniprot_accession(gene_symbol: str) -> str:
    """
    Get UniProt accession ID for a gene symbol using the UniProt API.
    
    Args:
        gene_symbol (str): Gene symbol (e.g., "CFTR")
        
    Returns:
        str: UniProt accession ID or None if not found
    """
    try:
        # UniProt API endpoint for retrieving gene information
        url = f"https://rest.uniprot.org/uniprotkb/search?query=gene:{gene_symbol}+AND+reviewed:true&format=json"
        
        response = requests.get(url)
        response.raise_for_status()
        
        data = response.json()
        
        if 'results' in data and data['results']:
            # Get the first (typically primary) UniProt accession
            uniprot_id = data['results'][0]['primaryAccession']
            logger.info(f"Found UniProt accession {uniprot_id} for gene {gene_symbol}")
            return uniprot_id
        else:
            logger.warning(f"No UniProt accession found for gene {gene_symbol}")
            return None
            
    except Exception as e:
        logger.error(f"Error retrieving UniProt accession for {gene_symbol}: {str(e)}")
        return None

def get_go_terms(uniprot_id: str) -> List[Dict[str, Any]]:
    """
    Get GO terms for a protein using its UniProt accession ID
    
    Args:
        uniprot_id (str): UniProt accession ID
        
    Returns:
        list: List of dictionaries with GO term information
    """
    if not uniprot_id:
        return []
        
    try:
        # UniProt API endpoint for retrieving GO annotations
        url = f"https://rest.uniprot.org/uniprotkb/{uniprot_id}?format=json"
        
        response = requests.get(url)
        response.raise_for_status()
        
        data = response.json()
        go_terms = []
        
        # Extract GO terms from GO section in UniProt response
        # Check for GO terms in the crossReferences
        if 'uniProtKBCrossReferences' in data:
            for ref in data['uniProtKBCrossReferences']:
                if ref['database'] == 'GO':
                    go_id = ref['id']
                    properties = {prop['key']: prop['value'] for prop in ref.get('properties', [])}
                    
                    # Extract the term name without the prefix
                    term = properties.get('term', '')
                    if ':' in term:
                        term_name = term.split(':', 1)[1].strip()
                    else:
                        term_name = term
                    
                    # Determine the aspect (P, F, or C) from the properties
                    aspect_type = "unknown"
                    for prop in ref.get('properties', []):
                        if prop['key'] == 'GoTerm':
                            go_type = prop['value']
                            if go_type.startswith('P:'):
                                aspect_type = "biological_process"
                                break
                            elif go_type.startswith('F:'):
                                aspect_type = "molecular_function"
                                break
                            elif go_type.startswith('C:'):
                                aspect_type = "cellular_component"
                                break
                    
                    # If not found in GoTerm, check the term property
                    if aspect_type == "unknown" and 'term' in properties:
                        term_value = properties['term']
                        if term_value.startswith('P:'):
                            aspect_type = "biological_process"
                        elif term_value.startswith('F:'):
                            aspect_type = "molecular_function"
                        elif term_value.startswith('C:'):
                            aspect_type = "cellular_component"
                    
                    # Extract evidence code
                    evidence = properties.get('evidence', 'N/A')
                    
                    go_terms.append({
                        'GO ID': go_id,
                        'Term': term_name,
                        'Aspect': aspect_type,
                        'Evidence': evidence
                    })
        
        # Also check GO Terms in the database GO section
        if 'keywords' in data:
            for kw in data['keywords']:
                if kw.get('category') == 'Biological process':
                    go_terms.append({
                        'GO ID': 'KW:' + kw.get('id', 'N/A'),
                        'Term': kw.get('name', 'N/A'),
                        'Aspect': 'biological_process',
                        'Evidence': 'KW'
                    })
                elif kw.get('category') == 'Molecular function':
                    go_terms.append({
                        'GO ID': 'KW:' + kw.get('id', 'N/A'),
                        'Term': kw.get('name', 'N/A'),
                        'Aspect': 'molecular_function',
                        'Evidence': 'KW'
                    })
                elif kw.get('category') == 'Cellular component':
                    go_terms.append({
                        'GO ID': 'KW:' + kw.get('id', 'N/A'),
                        'Term': kw.get('name', 'N/A'),
                        'Aspect': 'cellular_component',
                        'Evidence': 'KW'
                    })
        
        # Also check direct GO annotations in the database
        if 'GO' in data.get('dbReferences', []):
            for ref in data.get('dbReferences', []):
                if ref['type'] == 'GO':
                    go_id = ref['id']
                    props = ref.get('properties', {})
                    term_name = props.get('term', 'N/A')
                    
                    aspect_type = "unknown"
                    if term_name.startswith('P:'):
                        aspect_type = "biological_process"
                        term_name = term_name[2:]
                    elif term_name.startswith('F:'):
                        aspect_type = "molecular_function"
                        term_name = term_name[2:]
                    elif term_name.startswith('C:'):
                        aspect_type = "cellular_component"
                        term_name = term_name[2:]
                    
                    go_terms.append({
                        'GO ID': go_id,
                        'Term': term_name,
                        'Aspect': aspect_type,
                        'Evidence': props.get('evidence', 'N/A')
                    })
        
        # Count aspects for debugging
        bp_count = sum(1 for term in go_terms if term['Aspect'] == 'biological_process')
        mf_count = sum(1 for term in go_terms if term['Aspect'] == 'molecular_function')
        cc_count = sum(1 for term in go_terms if term['Aspect'] == 'cellular_component')
        unk_count = sum(1 for term in go_terms if term['Aspect'] == 'unknown')
        
        logger.info(f"Retrieved {len(go_terms)} GO terms for UniProt ID {uniprot_id}")
        logger.info(f"Term breakdown: {bp_count} biological processes, {mf_count} molecular functions, {cc_count} cellular components, {unk_count} unknown")
        
        return go_terms
    
    except Exception as e:
        logger.error(f"Error retrieving GO terms for {uniprot_id}: {str(e)}")
        return []

def get_gene_go_terms(gene_symbol: str) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """
    Get GO terms for a given gene symbol.
    
    Args:
        gene_symbol (str): Gene symbol (e.g., "CFTR")
        
    Returns:
        Dict: Dictionary of GO terms organized by aspect and GO ID
    """
    try:
        uniprot_id = get_uniprot_accession(gene_symbol)
        terms = get_go_terms(uniprot_id)
        
        if not terms:
            return None
            
        # Group by aspect and GO ID
        aspects = {
            "biological_process": {},
            "molecular_function": {},
            "cellular_component": {},
            "N/A": {}
        }
        
        for term in terms:
            aspect = term["Aspect"].lower()
            go_id = term["GO ID"]
            go_name = term["Term"]
            evidence = term["Evidence"]
            
            # Determine which aspect category to use
            target_aspect = "N/A"
            if "biological_process" in aspect:
                target_aspect = "biological_process"
            elif "molecular_function" in aspect:
                target_aspect = "molecular_function"
            elif "cellular_component" in aspect:
                target_aspect = "cellular_component"
            
            # Initialize or update the term in the appropriate aspect
            if go_id not in aspects[target_aspect]:
                aspects[target_aspect][go_id] = {
                    "Term": go_name,
                    "Evidence": {evidence}
                }
            else:
                aspects[target_aspect][go_id]["Evidence"].add(evidence)
        
        return aspects
        
    except Exception as e:
        logger.error(f"Error getting GO terms for {gene_symbol}: {str(e)}")
        return None

def get_go_terms_by_aspect(uniprot_id: str) -> Dict[str, List[Dict[str, str]]]:
    """
    Get Gene Ontology (GO) terms for a protein organized by aspect.
    
    Args:
        uniprot_id (str): UniProt accession ID
        
    Returns:
        Dict[str, List[Dict[str, str]]]: Dictionary of GO terms organized by aspect
    """
    go_terms = get_go_terms(uniprot_id)
    
    # Organize by aspect
    result = {
        "biological_process": [],
        "molecular_function": [],
        "cellular_component": []
    }
    
    for term in go_terms:
        aspect = term["Aspect"].lower()
        if aspect in result:
            # Create a standardized term format for the aspect-based dictionary
            result[aspect].append({
                'id': term['GO ID'],
                'name': term['Term'],
                'evidence': term['Evidence']
            })
    
    return result

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Example usage
    gene_symbol = "CFTR"
    
    # Get GO terms for the gene
    go_terms_dict = get_gene_go_terms(gene_symbol)
    
    if go_terms_dict:
        print(f"\nGO Terms for {gene_symbol}:")
        
        # Process each aspect
        for aspect_name, terms_dict in go_terms_dict.items():
            if terms_dict:
                print(f"\n{aspect_name.upper()}:")
                for go_id, term_info in sorted(terms_dict.items()):
                    evidence_codes = ", ".join(sorted(term_info["Evidence"]))
                    print(f"{go_id} | {term_info['Term']} | Evidence: {evidence_codes}")
    else:
        print(f"No GO terms found for {gene_symbol}") 