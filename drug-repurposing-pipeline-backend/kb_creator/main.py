#!/usr/bin/env python3
"""
Standalone Knowledge Base Creator and Scorer

This script takes a disease name, verifies if it exists in the Neo4j knowledge graph,
creates a knowledge base using OpenTargets and UniProt APIs, and scores it using Azure OpenAI.

Usage:
    python main.py --disease "cystic fibrosis"
    python main.py --disease "autism spectrum disorder" --output-dir ./custom_output
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

# Add the current directory to the path for imports
sys.path.append(str(Path(__file__).parent))

from config import Config
from neo4j_client import Neo4jClient
from mongo_client import KnowledgeBaseMongoClient
from knowledge_base_creator import create_and_save_knowledge_base
from score_knowledge_base import score_knowledge_base
from kb_creator.utils.logging_utils import setup_logging
from kb_creator.utils.file_utils import normalize_disease_name

logger = setup_logging("StandaloneKBCreator")

def verify_disease_exists(disease_name):
    """
    Verify if a disease exists in the Neo4j knowledge graph
    
    Args:
        disease_name (str): Disease to verify
        
    Returns:
        bool: True if disease exists, False otherwise
    """
    neo4j_client = None
    try:
        neo4j_client = Neo4jClient()
        
        # Check if disease exists in graph
        disease_query = """
        MATCH (d:disease)
        WHERE d.name = $disease_name
        RETURN count(d) > 0 as exists
        """
        
        result = neo4j_client.execute_query(
            disease_query, 
            {'disease_name': disease_name}
        )
        
        if result:
            exists = result[0]['exists']
            if exists:
                logger.info(f"✓ Disease '{disease_name}' found in Neo4j knowledge graph")
                return True
            else:
                logger.warning(f"✗ Disease '{disease_name}' not found in Neo4j knowledge graph")
                return False
        else:
            logger.error("Failed to execute disease verification query")
            return False
            
    except Exception as e:
        logger.error(f"Error verifying disease existence: {str(e)}")
        return False
    finally:
        if neo4j_client:
            neo4j_client.close()

# normalize_disease_name function now imported from utils.file_utils

def main():
    """Main function to orchestrate the knowledge base creation and scoring process"""
    
    # Set up argument parser
    parser = argparse.ArgumentParser(
        description='Create and score a knowledge base for a disease',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python main.py --disease "cystic fibrosis"
    python main.py --disease "autism spectrum disorder" --output-dir ./my_kbs
    python main.py --disease "alzheimer disease" --skip-neo4j-check
        """
    )
    parser.add_argument('--disease', '-d', type=str, required=True,
                       help='Disease name to create knowledge base for')
    parser.add_argument('--output-dir', '-o', type=str, default='./knowledge_bases',
                       help='Output directory for knowledge base files (default: ./knowledge_bases)')
    parser.add_argument('--skip-neo4j-check', action='store_true',
                       help='Skip Neo4j disease verification (useful for testing)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose logging')
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    disease_name = args.disease.strip()
    output_dir = args.output_dir
    
    logger.info(f"Starting knowledge base creation for: {disease_name}")
    logger.info(f"Output directory: {output_dir}")
    
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)
    
    # Step 1: Verify disease exists in Neo4j (unless skipped)
    if not args.skip_neo4j_check:
        logger.info("Step 1: Verifying disease exists in Neo4j knowledge graph...")
        if not verify_disease_exists(disease_name):
            logger.error(f"Disease '{disease_name}' not found in Neo4j knowledge graph.")
            logger.error("Please check the disease name or use --skip-neo4j-check to bypass this check.")
            sys.exit(1)
    else:
        logger.info("Step 1: Skipping Neo4j disease verification as requested")
    
    # Step 2: Check MongoDB for existing scored knowledge base
    logger.info("Step 2: Checking MongoDB for existing scored knowledge base...")
    mongo_client = None
    scored_kb = None
    
    try:
        mongo_client = KnowledgeBaseMongoClient()
        
        if mongo_client.knowledge_base_exists(disease_name):
            logger.info("Found existing scored knowledge base in MongoDB")
            scored_kb = mongo_client.get_knowledge_base(disease_name)
            
            if scored_kb:
                logger.info("✓ Successfully retrieved scored knowledge base from MongoDB")
                
                # Optionally save to local file for consistency
                normalized_name = normalize_disease_name(disease_name)
                scored_file = os.path.join(output_dir, f"{normalized_name}_kb_scored.json")
                with open(scored_file, 'w') as f:
                    json.dump(scored_kb, f, indent=2)
                logger.info(f"Saved retrieved knowledge base to: {scored_file}")
                
                # Print summary and exit
                print_summary(scored_kb)
                mongo_client.close()
                logger.info("🎉 Knowledge base retrieved from MongoDB successfully!")
                return
            else:
                logger.warning("Failed to retrieve knowledge base from MongoDB, will create new one")
        else:
            logger.info("No existing scored knowledge base found in MongoDB, will create new one")
            
    except Exception as e:
        logger.warning(f"Error connecting to MongoDB: {str(e)}")
        logger.info("Proceeding with local knowledge base creation...")
        if mongo_client:
            mongo_client.close()
        mongo_client = None
    
    # Step 3: Create knowledge base (if not found in MongoDB)
    logger.info("Step 3: Creating knowledge base...")
    try:
        kb = create_and_save_knowledge_base(
            disease_name=disease_name,
            output_dir=output_dir
        )
        
        if not kb:
            logger.error("Failed to create knowledge base")
            sys.exit(1)
            
        logger.info("✓ Knowledge base created successfully")
        
    except Exception as e:
        logger.error(f"Error creating knowledge base: {str(e)}")
        sys.exit(1)
    
    # Step 4: Score the knowledge base
    logger.info("Step 4: Scoring knowledge base with Azure OpenAI...")
    try:
        # Construct the path to the created knowledge base file
        normalized_name = normalize_disease_name(disease_name)
        kb_file = os.path.join(output_dir, f"{normalized_name}_kb.json")
        
        if not os.path.exists(kb_file):
            logger.error(f"Knowledge base file not found: {kb_file}")
            sys.exit(1)
        
        # Score the knowledge base
        scored_kb = score_knowledge_base(kb_file)
        
        if not scored_kb:
            logger.error("Failed to score knowledge base")
            sys.exit(1)
            
        logger.info("✓ Knowledge base scored successfully")
        
        # Output file paths
        scored_file = os.path.join(output_dir, f"{normalized_name}_kb_scored.json")
        
        logger.info(f"Knowledge base files created:")
        logger.info(f"  Unscored: {kb_file}")
        logger.info(f"  Scored:   {scored_file}")
        
    except Exception as e:
        logger.error(f"Error scoring knowledge base: {str(e)}")
        sys.exit(1)
    
    # Step 5: Store scored knowledge base in MongoDB
    logger.info("Step 5: Storing scored knowledge base in MongoDB...")
    try:
        if not mongo_client:
            mongo_client = KnowledgeBaseMongoClient()
        
        if mongo_client.store_knowledge_base(disease_name, scored_kb):
            logger.info("✓ Successfully stored scored knowledge base in MongoDB")
        else:
            logger.warning("Failed to store knowledge base in MongoDB")
            
    except Exception as e:
        logger.warning(f"Error storing knowledge base in MongoDB: {str(e)}")
        logger.info("Knowledge base created locally but not stored in MongoDB")
    finally:
        if mongo_client:
            mongo_client.close()
    
    # Print summary statistics
    print_summary(scored_kb)
    
    logger.info("🎉 Knowledge base creation and scoring completed successfully!")

def print_summary(kb):
    """Print a summary of the knowledge base"""
    print("\n" + "="*60)
    print("KNOWLEDGE BASE SUMMARY")
    print("="*60)
    print(f"Disease: {kb.get('disease', 'Unknown')}")
    
    if 'original_query' in kb and kb['original_query'] != kb.get('disease', ''):
        print(f"Original Query: {kb['original_query']}")
    
    print(f"Genes: {len(kb.get('genes', {}))}")
    print(f"Biological Processes: {len(kb.get('biological_processes', {}))}")
    print(f"Molecular Functions: {len(kb.get('molecular_functions', {}))}")
    print(f"Cellular Components: {len(kb.get('cellular_components', {}))}")
    
    if 'scoring_timestamp' in kb:
        print(f"Scored: {kb['scoring_timestamp']}")
    
    # Show top scored entities
    if kb.get('genes'):
        print(f"\nTop 5 Genes:")
        genes = kb['genes']
        if isinstance(genes, dict):
            top_genes = sorted(genes.items(), key=lambda x: x[1], reverse=True)[:5]
            for gene, score in top_genes:
                print(f"  {gene}: {score:.3f}")
    
    if kb.get('biological_processes'):
        print(f"\nTop 5 Biological Processes:")
        bps = kb['biological_processes']
        if isinstance(bps, dict):
            top_bps = sorted(bps.items(), key=lambda x: x[1], reverse=True)[:5]
            for bp, score in top_bps:
                print(f"  {bp}: {score:.3f}")
    
    print("="*60)

if __name__ == "__main__":
    main() 