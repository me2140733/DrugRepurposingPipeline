#!/usr/bin/env python3

import requests
import json
import argparse
import logging
import os
import sys

# Import from local modules
from neo4j_client import Neo4jClient
from kb_creator.utils.file_utils import normalize_disease_name

logger = logging.getLogger(__name__)

def get_disease_efo_id(disease_name):
    """
    Get EFO ID for a disease name using Open Targets API.
    """
    query_string = """
    query searchDisease($searchTerm: String!) {
        diseases: search(queryString: $searchTerm, entityNames: ["disease"], page: { index: 0, size: 25 }) {
            hits {
                id
                name
                entity
                description
            }
        }
    }
    """

    base_url = "https://api.platform.opentargets.org/api/v4/graphql"
    
    try:
        variables = {
            "searchTerm": disease_name
        }
        
        response = requests.post(base_url, json={"query": query_string, "variables": variables})
        response.raise_for_status()
        results = response.json()
        
        if 'data' in results and 'diseases' in results['data'] and 'hits' in results['data']['diseases'] and results['data']['diseases']['hits']:
            top_result = results['data']['diseases']['hits'][0]
            logger.info(f"Found disease: {top_result['name']} (ID: {top_result['id']})")
            if 'description' in top_result and top_result['description']:
                logger.info(f"Description: {top_result['description']}")
            return top_result['id']
        else:
            raise Exception(f"No disease found with name: {disease_name}")
                
    except requests.exceptions.RequestException as e:
        raise Exception(f"Error making request: {e}")
    except json.JSONDecodeError as e:
        raise Exception(f"Error parsing response: {e}")
    except Exception as e:
        raise Exception(f"Unexpected error: {e}")

def get_disease_genes(disease_efo_id):
    """
    Get associated genes and their scores for a given disease EFO ID.
    Retrieves 100 genes by paginating through Open Targets API.
    """
    query_string = """
      query associatedTargets($efoId: String!, $pageIndex: Int!, $pageSize: Int!){
        disease(efoId: $efoId) {
          id
          name
          associatedTargets(page: {index: $pageIndex, size: $pageSize}) {
            count
            rows {
              target {
                id
                approvedSymbol
              }
              score
            }
          }
        }
      }
    """

    base_url = "https://api.platform.opentargets.org/api/v4/graphql"
    disease_name = None
    all_targets = []
    page_size = 25
    total_pages = 4  # To get 100 genes (4 pages of 25 each)
    
    for page_index in range(total_pages):
        logger.info(f"Fetching disease genes - page {page_index+1}/{total_pages}")
        variables = {
            "efoId": disease_efo_id,
            "pageIndex": page_index,
            "pageSize": page_size
        }
        
        response = requests.post(base_url, json={"query": query_string, "variables": variables})
        
        if response.status_code != 200:
            raise Exception(f"Failed to fetch data: {response.status_code}")
        
        api_response = response.json()
        disease_data = api_response['data']['disease']
        
        # Set disease name from first page
        if page_index == 0:
            disease_name = disease_data['name']
        
        associated_targets = disease_data['associatedTargets']['rows']
        all_targets.extend(associated_targets)
        
        # If we got fewer results than page size, we're done
        if len(associated_targets) < page_size:
            break
    
    # Sort targets by score in descending order
    sorted_targets = sorted(all_targets, key=lambda x: x['score'], reverse=True)
    
    logger.info(f"Retrieved {len(sorted_targets)} genes for {disease_name}")
    return disease_name, sorted_targets

def get_gene_go_terms_from_primekg(neo4j_client, gene_symbol):
    """
    Get GO terms for a gene from PrimeKG Neo4j database.
    Returns organized GO terms by aspect (biological process, molecular function, cellular component).
    """
    try:
        # Query to get all GO terms associated with the gene through different relationship types
        query = """
        MATCH (g:gene_protein {name: $gene_symbol})-[:bioprocess_protein]-(bp:biological_process)
        RETURN 'biological_process' as aspect, bp.name as term_name, bp.id as go_id
        UNION
        MATCH (g:gene_protein {name: $gene_symbol})-[:molfunc_protein]-(mf:molecular_function)
        RETURN 'molecular_function' as aspect, mf.name as term_name, mf.id as go_id
        UNION
        MATCH (g:gene_protein {name: $gene_symbol})-[:cellcomp_protein]-(cc:cellular_component)
        RETURN 'cellular_component' as aspect, cc.name as term_name, cc.id as go_id
        """
        
        params = {"gene_symbol": gene_symbol}
        results = neo4j_client.execute_query(query, params)
        
        if not results:
            logger.warning(f"No GO terms found for {gene_symbol} in PrimeKG")
            return []
        
        # Transform results to match the expected format
        enriched_terms = []
        for result in results:
            aspect = result['aspect']
            term_name = result['term_name']
            go_id = result['go_id']
            
            # Skip invalid terms
            if not go_id or not term_name:
                continue
                
            enriched_term = {
                "GO ID": go_id,
                "Term": term_name,
                "Aspect": aspect,
                "Evidence": "IEA"  # Default evidence code since PrimeKG doesn't store this
            }
            enriched_terms.append(enriched_term)
        
        # Log counts for debugging
        bp_count = sum(1 for term in enriched_terms if term["Aspect"] == "biological_process")
        mf_count = sum(1 for term in enriched_terms if term["Aspect"] == "molecular_function")
        cc_count = sum(1 for term in enriched_terms if term["Aspect"] == "cellular_component")
        
        logger.info(f"Found {len(enriched_terms)} GO terms for {gene_symbol}: {bp_count} biological processes, {mf_count} molecular functions, {cc_count} cellular components")
        
        return enriched_terms
        
    except Exception as e:
        logger.error(f"Error getting GO terms for {gene_symbol} from PrimeKG: {str(e)}")
        return []

def create_disease_knowledge_base(disease_efo_id, neo4j_client):
    """
    Create a knowledge base for a disease by combining gene associations and GO terms from PrimeKG.
    Includes up to 100 genes, but only processes GO terms for the top 10 genes using PrimeKG.
    Selects the most frequent GO terms: 60 biological processes, 20 molecular functions, 20 cellular components.
    """
    try:
        # Get disease name and top genes
        disease_name, top_genes = get_disease_genes(disease_efo_id)
        
        logger.info(f"Creating knowledge base for: {disease_name}")
        logger.info(f"EFO ID: {disease_efo_id}")
        
        # Entity-wise knowledge base
        entity_wise_kb = {
            "disease": disease_name,
            "genes": {},
            "biological_processes": {},
            "molecular_functions": {},
            "cellular_components": {}
        }
        
        # Add all genes to the knowledge base
        for i, target in enumerate(top_genes):
            gene_symbol = target['target']['approvedSymbol']
            score = target['score']
            
            # Add gene to entity-wise knowledge base
            entity_wise_kb["genes"][gene_symbol] = score
            
        # Only process GO terms for the top 10 genes (using PrimeKG)
        go_term_limit = 10
        logger.info(f"Processing GO terms for the top {go_term_limit} genes from PrimeKG (out of {len(top_genes)} total genes)")
        
        # Frequency counters for GO terms
        bp_frequency = {}  # biological processes
        mf_frequency = {}  # molecular functions
        cc_frequency = {}  # cellular components
        
        # Process each top gene (limited to top 10)
        for i, target in enumerate(top_genes[:go_term_limit]):
            gene_symbol = target['target']['approvedSymbol']
            score = target['score']
            
            logger.info(f"Processing GO terms for gene {i+1}/{go_term_limit}: {gene_symbol} (Score: {score})")
            
            # Get GO terms for the gene from PrimeKG
            go_terms = get_gene_go_terms_from_primekg(neo4j_client, gene_symbol)
            
            if go_terms:
                # Count frequency of each GO term
                for term in go_terms:
                    aspect = term["Aspect"]
                    term_name = term["Term"]
                    
                    # Skip empty terms
                    if not term_name or term_name == "N/A":
                        continue
                    
                    if aspect == "biological_process":
                        bp_frequency[term_name] = bp_frequency.get(term_name, 0) + 1
                    elif aspect == "molecular_function":
                        mf_frequency[term_name] = mf_frequency.get(term_name, 0) + 1
                    elif aspect == "cellular_component":
                        cc_frequency[term_name] = cc_frequency.get(term_name, 0) + 1
            else:
                logger.warning(f"No GO terms found for {gene_symbol} in PrimeKG")
        
        # Select top GO terms based on frequency
        # Sort by frequency (descending) and select top N
        top_bp = sorted(bp_frequency.items(), key=lambda x: x[1], reverse=True)[:60]
        top_mf = sorted(mf_frequency.items(), key=lambda x: x[1], reverse=True)[:20]
        top_cc = sorted(cc_frequency.items(), key=lambda x: x[1], reverse=True)[:20]
        
        # Add selected GO terms to knowledge base
        for term_name, frequency in top_bp:
            entity_wise_kb["biological_processes"][term_name] = 0.0
            
        for term_name, frequency in top_mf:
            entity_wise_kb["molecular_functions"][term_name] = 0.0
            
        for term_name, frequency in top_cc:
            entity_wise_kb["cellular_components"][term_name] = 0.0
        
        # Log frequency statistics
        logger.info(f"GO term frequency analysis:")
        logger.info(f"  Total unique biological processes: {len(bp_frequency)} -> Selected top 60")
        logger.info(f"  Total unique molecular functions: {len(mf_frequency)} -> Selected top 20")
        logger.info(f"  Total unique cellular components: {len(cc_frequency)} -> Selected top 20")
        
        if top_bp:
            logger.info(f"  Top biological process: '{top_bp[0][0]}' (appears in {top_bp[0][1]}/{go_term_limit} genes)")
        if top_mf:
            logger.info(f"  Top molecular function: '{top_mf[0][0]}' (appears in {top_mf[0][1]}/{go_term_limit} genes)")
        if top_cc:
            logger.info(f"  Top cellular component: '{top_cc[0][0]}' (appears in {top_cc[0][1]}/{go_term_limit} genes)")
        
        # Debug: Log the final counts
        logger.info(f"Knowledge base created with {len(entity_wise_kb['genes'])} genes, " +
                     f"{len(entity_wise_kb['biological_processes'])} biological processes, " +
                     f"{len(entity_wise_kb['molecular_functions'])} molecular functions, " +
                     f"{len(entity_wise_kb['cellular_components'])} cellular components")
        
        return entity_wise_kb
        
    except Exception as e:
        logger.error(f"Error creating knowledge base: {str(e)}")
        return None

def create_and_save_knowledge_base(disease_name=None, disease_id=None, output_dir=None):
    """
    Create and save a knowledge base for a disease using PrimeKG for GO terms.
    
    Args:
        disease_name (str, optional): Name of the disease
        disease_id (str, optional): EFO ID of the disease
        output_dir (str, optional): Directory to save the knowledge base
        
    Returns:
        dict: The created knowledge base
    """
    try:
        # Initialize Neo4j client for PrimeKG
        neo4j_client = Neo4jClient()
        
        # Determine the disease EFO ID
        if disease_id:
            disease_efo_id = disease_id
        else:
            # Search for disease by name
            disease_efo_id = get_disease_efo_id(disease_name)
        
        # Create the knowledge base
        kb = create_disease_knowledge_base(disease_efo_id, neo4j_client)
        
        if kb:
            # Determine output directory
            if not output_dir:
                output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge_bases")
                
            # Create directory if it doesn't exist
            os.makedirs(output_dir, exist_ok=True)
            
            # Save the knowledge base using the original frontend disease name for the filename
            # instead of the OpenTargets name (kb['disease'])
            file_basename = normalize_disease_name(disease_name) if disease_name else normalize_disease_name(kb['disease'])
            output_file = os.path.join(output_dir, f"{file_basename}_kb.json")
            with open(output_file, 'w') as f:
                json.dump(kb, f, indent=2)
                
            logger.info(f"Knowledge base saved to {output_file}")
            
            # Store the original query name in the KB for future reference
            if disease_name and disease_name.lower() != kb['disease'].lower():
                logger.info(f"Original query '{disease_name}' differs from OpenTargets name '{kb['disease']}', storing both")
                kb['original_query'] = disease_name
            
            # Close Neo4j connection
            neo4j_client.close()
            
            return kb
        else:
            logger.error("Failed to create knowledge base")
            neo4j_client.close()
            return None
    
    except Exception as e:
        logger.error(f"Error creating and saving knowledge base: {str(e)}")
        return None

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser(description='Create a knowledge base for a disease using PrimeKG')
    disease_group = parser.add_mutually_exclusive_group(required=True)
    disease_group.add_argument('--disease-id', '-d', type=str, help='Disease EFO ID (e.g., EFO_0000349)')
    disease_group.add_argument('--disease-name', '-n', type=str, help='Disease name (e.g., "cystic fibrosis")')
    parser.add_argument('--output-dir', '-o', type=str, help='Output directory for knowledge base')
    args = parser.parse_args()
    
    create_and_save_knowledge_base(
        disease_name=args.disease_name,
        disease_id=args.disease_id,
        output_dir=args.output_dir
    ) 