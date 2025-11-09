#!/usr/bin/env python3
"""
Test script to verify PrimeKG Neo4j queries for GO terms.
"""

import sys
from pathlib import Path
import logging

# Add the current directory to the path for imports
sys.path.append(str(Path(__file__).parent))

from neo4j_client import Neo4jClient
from kb_creator.utils.logging_utils import setup_logging

logger = setup_logging("TestPrimeKGQueries")

def test_gene_exists(neo4j_client, gene_symbol):
    """Test if a gene exists in PrimeKG"""
    try:
        query = """
        MATCH (g:gene_protein {name: $gene_symbol})
        RETURN count(g) > 0 as exists, g.name as name, g.id as id
        """
        results = neo4j_client.execute_query(query, {"gene_symbol": gene_symbol})
        
        if results:
            exists = results[0]['exists']
            if exists:
                logger.info(f"✓ Gene '{gene_symbol}' found in PrimeKG")
                logger.info(f"  Name: {results[0]['name']}")
                logger.info(f"  ID: {results[0]['id']}")
                return True
            else:
                logger.warning(f"✗ Gene '{gene_symbol}' not found in PrimeKG")
                return False
        return False
    except Exception as e:
        logger.error(f"Error checking gene existence: {str(e)}")
        return False

def test_go_term_relationships(neo4j_client, gene_symbol):
    """Test GO term relationships for a specific gene"""
    try:
        # Test biological processes
        bp_query = """
        MATCH (g:gene_protein {name: $gene_symbol})-[:bioprocess_protein]-(bp:biological_process)
        RETURN bp.name as term_name, bp.id as go_id
        LIMIT 5
        """
        bp_results = neo4j_client.execute_query(bp_query, {"gene_symbol": gene_symbol})
        logger.info(f"Biological processes for {gene_symbol}: {len(bp_results) if bp_results else 0}")
        for result in (bp_results or [])[:3]:
            logger.info(f"  - {result['term_name']} ({result['go_id']})")
        
        # Test molecular functions
        mf_query = """
        MATCH (g:gene_protein {name: $gene_symbol})-[:molfunc_protein]-(mf:molecular_function)
        RETURN mf.name as term_name, mf.id as go_id
        LIMIT 5
        """
        mf_results = neo4j_client.execute_query(mf_query, {"gene_symbol": gene_symbol})
        logger.info(f"Molecular functions for {gene_symbol}: {len(mf_results) if mf_results else 0}")
        for result in (mf_results or [])[:3]:
            logger.info(f"  - {result['term_name']} ({result['go_id']})")
        
        # Test cellular components
        cc_query = """
        MATCH (g:gene_protein {name: $gene_symbol})-[:cellcomp_protein]-(cc:cellular_component)
        RETURN cc.name as term_name, cc.id as go_id
        LIMIT 5
        """
        cc_results = neo4j_client.execute_query(cc_query, {"gene_symbol": gene_symbol})
        logger.info(f"Cellular components for {gene_symbol}: {len(cc_results) if cc_results else 0}")
        for result in (cc_results or [])[:3]:
            logger.info(f"  - {result['term_name']} ({result['go_id']})")
        
        return True
    except Exception as e:
        logger.error(f"Error testing GO term relationships: {str(e)}")
        return False

def test_combined_query(neo4j_client, gene_symbol):
    """Test the combined query used in the actual knowledge base creator"""
    try:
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
        
        results = neo4j_client.execute_query(query, {"gene_symbol": gene_symbol})
        
        if results:
            logger.info(f"Combined query results for {gene_symbol}: {len(results)} total GO terms")
            
            # Count by aspect
            bp_count = sum(1 for r in results if r['aspect'] == 'biological_process')
            mf_count = sum(1 for r in results if r['aspect'] == 'molecular_function')
            cc_count = sum(1 for r in results if r['aspect'] == 'cellular_component')
            
            logger.info(f"  Biological processes: {bp_count}")
            logger.info(f"  Molecular functions: {mf_count}")
            logger.info(f"  Cellular components: {cc_count}")
            
            # Show some examples
            logger.info("Sample GO terms:")
            for result in results[:5]:
                logger.info(f"  {result['aspect']}: {result['term_name']} ({result['go_id']})")
            
        else:
            logger.warning(f"No GO terms found for {gene_symbol}")
        
        return results is not None
    except Exception as e:
        logger.error(f"Error with combined query: {str(e)}")
        return False

def main():
    """Main test function"""
    logger.info("Testing PrimeKG GO term queries...")
    
    # Test genes commonly found in disease associations
    test_genes = ["CFTR", "BRCA1", "TP53", "APP", "APOE"]
    
    try:
        # Initialize Neo4j client
        neo4j_client = Neo4jClient()
        
        for gene in test_genes:
            logger.info(f"\n{'='*50}")
            logger.info(f"Testing gene: {gene}")
            logger.info(f"{'='*50}")
            
            # Test if gene exists
            if test_gene_exists(neo4j_client, gene):
                # Test GO term relationships
                test_go_term_relationships(neo4j_client, gene)
                
                # Test combined query
                test_combined_query(neo4j_client, gene)
            else:
                logger.warning(f"Skipping GO term tests for {gene} (not found)")
        
        # Close connection
        neo4j_client.close()
        logger.info("\n✓ Testing completed successfully!")
        
    except Exception as e:
        logger.error(f"Error during testing: {str(e)}")
        return False
    
    return True

if __name__ == "__main__":
    main() 