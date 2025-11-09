import requests
import logging
import os
import sys
from typing import Dict, List, Optional, Any

# Add parent directory to path to allow importing from the same directory
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from app_gene_info import get_uniprot_accession

logger = logging.getLogger(__name__)

def get_pathways(uniprot_id: str) -> List[Dict[str, str]]:
    """
    Get pathway information for a protein using its UniProt accession ID.
    
    Args:
        uniprot_id (str): UniProt accession ID
        
    Returns:
        List[Dict[str, str]]: List of pathways with id, name, and database
    """
    try:
        # UniProt API endpoint
        url = f"https://rest.uniprot.org/uniprotkb/{uniprot_id}"
        
        response = requests.get(url, headers={"Accept": "application/json"})
        response.raise_for_status()
        
        data = response.json()
        pathways = []
        
        # Extract pathway information from UniProt
        if "uniProtKBCrossReferences" in data:
            for reference in data["uniProtKBCrossReferences"]:
                db_type = reference.get("database", "")
                
                # Include pathways from various databases (Reactome, KEGG, etc.)
                if db_type in ["Reactome", "KEGG", "WikiPathways", "BioCyc"]:
                    pathway_id = reference.get("id", "")
                    
                    # Extract pathway name from properties
                    pathway_name = ""
                    if "properties" in reference:
                        for prop in reference["properties"]:
                            if prop.get("key") == "pathway name":
                                pathway_name = prop.get("value", "")
                                break
                    
                    if pathway_id and pathway_name:
                        pathways.append({
                            "id": pathway_id,
                            "name": pathway_name,
                            "database": db_type
                        })
        
        logger.info(f"Found {len(pathways)} pathways for UniProt ID {uniprot_id}")
        return pathways
    
    except Exception as e:
        logger.error(f"Error retrieving pathways for UniProt ID {uniprot_id}: {str(e)}")
        return []

def get_gene_pathways(gene_symbol: str) -> List[Dict[str, str]]:
    """
    Get pathway information for a gene using its gene symbol.
    
    Args:
        gene_symbol (str): Gene symbol (e.g., "CFTR")
        
    Returns:
        List[Dict[str, str]]: List of pathways with id, name, and database
    """
    try:
        # Get UniProt accession for the gene
        accessions = get_uniprot_accession(gene_symbol)
        
        if not accessions:
            logger.warning(f"No UniProt accession found for gene {gene_symbol}")
            return []
        
        # Use the first UniProt accession to get pathways
        uniprot_id = accessions[0]
        logger.info(f"Getting pathways for gene {gene_symbol} using UniProt ID {uniprot_id}")
        
        return get_pathways(uniprot_id)
        
    except Exception as e:
        logger.error(f"Error retrieving pathways for gene {gene_symbol}: {str(e)}")
        return []

def get_reactome_pathways(gene_symbol: str) -> List[Dict[str, str]]:
    """
    Get Reactome pathway information for a gene using its gene symbol.
    This function directly queries the Reactome API.
    
    Args:
        gene_symbol (str): Gene symbol (e.g., "CFTR")
        
    Returns:
        List[Dict[str, str]]: List of Reactome pathways with id and name
    """
    try:
        # Reactome API endpoint for retrieving pathways by gene symbol
        url = f"https://reactome.org/ContentService/data/query/{gene_symbol}/pathways?species=Homo+sapiens"
        
        response = requests.get(url)
        response.raise_for_status()
        
        data = response.json()
        pathways = []
        
        for pathway in data:
            pathway_id = pathway.get("stId", "")
            pathway_name = pathway.get("displayName", "")
            
            if pathway_id and pathway_name:
                pathways.append({
                    "id": pathway_id,
                    "name": pathway_name,
                    "database": "Reactome"
                })
        
        logger.info(f"Found {len(pathways)} Reactome pathways for gene {gene_symbol}")
        return pathways
    
    except Exception as e:
        logger.error(f"Error retrieving Reactome pathways for gene {gene_symbol}: {str(e)}")
        return []

def enrich_pathways_with_description(pathway_list: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Enrich pathway information with descriptions, particularly for Reactome pathways.
    
    Args:
        pathway_list (List[Dict[str, str]]): List of pathways
        
    Returns:
        List[Dict[str, str]]: Enriched list of pathways with additional information
    """
    try:
        enriched_pathways = []
        
        for pathway in pathway_list:
            enriched_pathway = pathway.copy()
            
            # Get additional information for Reactome pathways
            if pathway.get("database") == "Reactome" and pathway.get("id"):
                try:
                    # Reactome API endpoint for pathway details
                    url = f"https://reactome.org/ContentService/data/query/{pathway['id']}/more"
                    
                    response = requests.get(url)
                    if response.status_code == 200:
                        data = response.json()
                        
                        # Extract description/summation if available
                        if "summation" in data and data["summation"]:
                            enriched_pathway["description"] = data["summation"][0].get("text", "")
                except Exception as e:
                    logger.warning(f"Failed to get details for Reactome pathway {pathway['id']}: {str(e)}")
            
            enriched_pathways.append(enriched_pathway)
        
        return enriched_pathways
    
    except Exception as e:
        logger.error(f"Error enriching pathways with descriptions: {str(e)}")
        return pathway_list  # Return original list in case of error

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Example usage
    gene_symbol = "CFTR"
    
    # Get pathways from UniProt
    uniprot_pathways = get_gene_pathways(gene_symbol)
    
    # Get pathways from Reactome
    reactome_pathways = get_reactome_pathways(gene_symbol)
    
    # Combine results
    all_pathways = uniprot_pathways + reactome_pathways
    
    # Enrich with descriptions
    enriched_pathways = enrich_pathways_with_description(all_pathways)
    
    # Print results
    print(f"Pathways for {gene_symbol}:")
    for i, pathway in enumerate(enriched_pathways):
        print(f"\n{i+1}. {pathway['name']} ({pathway['id']}, {pathway['database']})")
        if "description" in pathway and pathway["description"]:
            print(f"   Description: {pathway['description'][:200]}..." if len(pathway["description"]) > 200 else f"   Description: {pathway['description']}") 