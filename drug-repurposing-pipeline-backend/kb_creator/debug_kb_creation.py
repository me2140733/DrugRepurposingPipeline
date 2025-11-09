#!/usr/bin/env python3
"""
Debug script to test knowledge base creation step by step
"""

import sys
import logging
from pathlib import Path

# Add current directory to path
sys.path.append(str(Path(__file__).parent))

from knowledge_base_creator import get_disease_efo_id, get_disease_genes, get_gene_go_terms
from kb_creator.utils.logging_utils import setup_logging

logger = setup_logging("DebugKBCreation")

def test_disease_lookup():
    """Test disease EFO ID lookup"""
    print("=" * 50)
    print("Testing disease EFO ID lookup...")
    
    try:
        disease_name = "cystic fibrosis"
        efo_id = get_disease_efo_id(disease_name)
        print(f"✓ Found EFO ID: {efo_id}")
        return efo_id
    except Exception as e:
        print(f"✗ Error: {e}")
        return None

def test_gene_lookup(efo_id):
    """Test gene lookup for disease"""
    print("=" * 50)
    print("Testing gene lookup...")
    
    try:
        disease_name, genes = get_disease_genes(efo_id)
        print(f"✓ Found {len(genes)} genes for {disease_name}")
        print(f"Top 5 genes: {[g['target']['approvedSymbol'] for g in genes[:5]]}")
        return disease_name, genes
    except Exception as e:
        print(f"✗ Error: {e}")
        return None, None

def test_go_terms_single_gene(gene_symbol):
    """Test GO term lookup for a single gene"""
    print("=" * 50)
    print(f"Testing GO terms for gene: {gene_symbol}")
    
    try:
        go_terms = get_gene_go_terms(gene_symbol)
        print(f"✓ Found {len(go_terms)} GO terms")
        
        # Count by aspect
        bp_count = sum(1 for term in go_terms if term["Aspect"] == "biological_process")
        mf_count = sum(1 for term in go_terms if term["Aspect"] == "molecular_function")
        cc_count = sum(1 for term in go_terms if term["Aspect"] == "cellular_component")
        
        print(f"  Biological processes: {bp_count}")
        print(f"  Molecular functions: {mf_count}")
        print(f"  Cellular components: {cc_count}")
        
        return go_terms
    except Exception as e:
        print(f"✗ Error: {e}")
        return None

def test_go_terms_multiple_genes(genes, limit=3):
    """Test GO term lookup for multiple genes with timeout"""
    print("=" * 50)
    print(f"Testing GO terms for {limit} genes...")
    
    import time
    start_time = time.time()
    timeout = 60  # 60 seconds timeout
    
    for i, gene_data in enumerate(genes[:limit]):
        gene_symbol = gene_data['target']['approvedSymbol']
        
        print(f"\nProcessing gene {i+1}/{limit}: {gene_symbol}")
        
        # Check timeout
        if time.time() - start_time > timeout:
            print(f"✗ Timeout after {timeout} seconds")
            break
        
        try:
            gene_start = time.time()
            go_terms = get_gene_go_terms(gene_symbol)
            gene_time = time.time() - gene_start
            
            print(f"  ✓ Found {len(go_terms)} GO terms in {gene_time:.2f}s")
            
        except Exception as e:
            print(f"  ✗ Error for {gene_symbol}: {e}")

def main():
    """Run debug tests"""
    print("🧪 Debug: Knowledge Base Creation")
    print("=" * 50)
    
    # Test 1: Disease lookup
    efo_id = test_disease_lookup()
    if not efo_id:
        print("Stopping - disease lookup failed")
        return
    
    # Test 2: Gene lookup  
    disease_name, genes = test_gene_lookup(efo_id)
    if not genes:
        print("Stopping - gene lookup failed")
        return
    
    # Test 3: Single gene GO terms
    if genes:
        first_gene = genes[0]['target']['approvedSymbol']
        go_terms = test_go_terms_single_gene(first_gene)
    
    # Test 4: Multiple genes (this is likely where it hangs)
    print("\n" + "!" * 50)
    print("WARNING: This next test may hang - testing multiple genes")
    print("!" * 50)
    
    response = input("Continue with multiple gene test? (y/n): ")
    if response.lower() == 'y':
        test_go_terms_multiple_genes(genes, limit=3)
    
    print("\n🎉 Debug tests completed!")

if __name__ == "__main__":
    main() 