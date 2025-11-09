#!/usr/bin/env python3
"""
Script to identify and optionally clean up duplicate gene variants in the Neo4j database.
This script will identify variants with the same name but different IDs, and can either:
1. Just report them (analysis mode)
2. Merge them together (cleanup mode)
"""

import sys
import os
import argparse
import logging
from datetime import datetime

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.neo4j_client import Neo4jClient

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"variant_deduplication_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def find_duplicate_variants():
    """
    Find variants with the same name but different IDs.
    Returns a dictionary with variant names as keys and lists of IDs as values.
    """
    neo4j_client = Neo4jClient()
    
    # Find variants with the same name but different IDs
    query = """
    MATCH (v:gene_variant)
    WITH v.name as name, collect(v.id) as ids
    WHERE size(ids) > 1
    RETURN name, ids, size(ids) as count
    ORDER BY count DESC
    """
    
    results = neo4j_client.execute_query(query)
    neo4j_client.close()
    
    duplicates = {}
    for record in results:
        duplicates[record['name']] = record['ids']
    
    return duplicates

def analyze_duplicate_relationships(variant_name, variant_ids):
    """
    Analyze the relationships of duplicate variants to see if they connect to the same genes.
    """
    neo4j_client = Neo4jClient()
    
    # Get all genes connected to these variants
    query = """
    MATCH (gp:gene_protein)-[:variant]->(gv:gene_variant)
    WHERE gv.id IN $variant_ids
    RETURN gv.id as variant_id, gv.name as variant_name, 
           collect(distinct gp.id) as gene_ids, 
           collect(distinct gp.name) as gene_names
    """
    
    results = neo4j_client.execute_query(query, {'variant_ids': variant_ids})
    neo4j_client.close()
    
    analysis = {
        'variant_name': variant_name,
        'variant_count': len(variant_ids),
        'variant_ids': variant_ids,
        'relationships': results
    }
    
    # Check if all variants connect to the same genes
    if len(results) > 0:
        gene_ids_sets = [set(r['gene_ids']) for r in results]
        all_same_genes = all(s == gene_ids_sets[0] for s in gene_ids_sets)
        analysis['all_same_genes'] = all_same_genes
    else:
        analysis['all_same_genes'] = True  # No relationships
    
    return analysis

def merge_duplicate_variants(variant_name, variant_ids, keep_id=None):
    """
    Merge duplicate variants by keeping one variant and redirecting all relationships to it.
    If keep_id is not provided, the first ID in the list will be kept.
    """
    if not keep_id:
        keep_id = variant_ids[0]
        
    if keep_id not in variant_ids:
        logger.error(f"Keep ID {keep_id} not in variant IDs list {variant_ids}")
        return False
        
    neo4j_client = Neo4jClient()
    
    # Get all duplicate IDs except the one to keep
    duplicate_ids = [vid for vid in variant_ids if vid != keep_id]
    
    # Transfer all relationships to the variant we're keeping
    transfer_query = """
    MATCH (gp:gene_protein)-[r:variant]->(gv:gene_variant)
    WHERE gv.id IN $duplicate_ids
    WITH gp, r, gv
    MATCH (keep_gv:gene_variant {id: $keep_id})
    MERGE (gp)-[:variant]->(keep_gv)
    DELETE r
    RETURN count(*) as transferred_relationships
    """
    
    transfer_result = neo4j_client.execute_query(
        transfer_query, 
        {'duplicate_ids': duplicate_ids, 'keep_id': keep_id}
    )
    
    transferred = transfer_result[0]['transferred_relationships'] if transfer_result else 0
    
    # Delete the duplicate variants
    delete_query = """
    MATCH (gv:gene_variant)
    WHERE gv.id IN $duplicate_ids
    DETACH DELETE gv
    RETURN count(*) as deleted_variants
    """
    
    delete_result = neo4j_client.execute_query(
        delete_query,
        {'duplicate_ids': duplicate_ids}
    )
    
    deleted = delete_result[0]['deleted_variants'] if delete_result else 0
    
    neo4j_client.close()
    
    logger.info(f"Merged {deleted} duplicate variants for '{variant_name}', transferred {transferred} relationships")
    return True

def main():
    parser = argparse.ArgumentParser(description='Find and clean up duplicate gene variants')
    parser.add_argument('--cleanup', action='store_true', help='Perform cleanup (otherwise just report)')
    parser.add_argument('--limit', type=int, default=None, help='Limit to a certain number of variants')
    
    args = parser.parse_args()
    
    logger.info("Starting variant deduplication script")
    logger.info(f"Mode: {'Cleanup' if args.cleanup else 'Analysis'}")
    
    duplicates = find_duplicate_variants()
    
    logger.info(f"Found {len(duplicates)} variant names with duplicates")
    
    # Limit if requested
    variant_names = list(duplicates.keys())
    if args.limit:
        variant_names = variant_names[:args.limit]
    
    for i, variant_name in enumerate(variant_names):
        variant_ids = duplicates[variant_name]
        logger.info(f"Processing {i+1}/{len(variant_names)}: '{variant_name}' with {len(variant_ids)} duplicate variants")
        
        # Analyze before taking action
        analysis = analyze_duplicate_relationships(variant_name, variant_ids)
        
        if analysis['all_same_genes']:
            logger.info(f"All duplicates of '{variant_name}' connect to the same genes, safe to merge")
            
            if args.cleanup:
                merge_duplicate_variants(variant_name, variant_ids)
        else:
            logger.warning(f"Duplicates of '{variant_name}' connect to different genes, manual review needed")
            gene_sets = [set(r['gene_names']) for r in analysis['relationships']]
            for i, genes in enumerate(gene_sets):
                logger.info(f"  Variant ID {analysis['relationships'][i]['variant_id']} connects to genes: {', '.join(genes)}")
    
    logger.info("Script completed")

if __name__ == "__main__":
    main() 