#!/usr/bin/env python3

import sys
import json
import logging
from app_go_terms import get_uniprot_accession, get_go_terms
from app_gene_info import get_uniprot_accession as app_gene_info_get_uniprot_accession

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def dump_go_terms(gene_symbol):
    """Dump all GO terms for a gene to the console."""
    try:
        # Get UniProt accession for the gene
        print(f"\nFetching UniProt accessions for gene {gene_symbol}...")
        uniprot_accessions = app_gene_info_get_uniprot_accession(gene_symbol)
        
        if not uniprot_accessions:
            print(f"No UniProt accession found for {gene_symbol}")
            return
        
        print(f"Found {len(uniprot_accessions)} UniProt accessions: {', '.join(uniprot_accessions)}")
        
        # Use the first UniProt accession
        uniprot_id = uniprot_accessions[0]
        print(f"Using UniProt accession {uniprot_id}")
        
        # Get GO terms from UniProt
        print(f"\nFetching GO terms for UniProt ID {uniprot_id}...")
        go_terms = get_go_terms(uniprot_id)
        
        if not go_terms:
            print(f"No GO terms found for {gene_symbol} (UniProt: {uniprot_id})")
            return
        
        print(f"Found {len(go_terms)} GO terms")
        
        # Show sample term format
        print("\nSample GO term format:")
        if go_terms:
            print(json.dumps(go_terms[0], indent=2))
        
        # Count aspects
        bp_terms = [term for term in go_terms if term["Aspect"] == "biological_process"]
        mf_terms = [term for term in go_terms if term["Aspect"] == "molecular_function"]
        cc_terms = [term for term in go_terms if term["Aspect"] == "cellular_component"]
        other_terms = [term for term in go_terms if term["Aspect"] not in ["biological_process", "molecular_function", "cellular_component"]]
        
        print(f"\nTerm breakdown: {len(bp_terms)} biological processes, {len(mf_terms)} molecular functions, {len(cc_terms)} cellular components, {len(other_terms)} unknown")
        
        # Print all biological process terms with details
        print("\nBiological Processes:")
        for i, term in enumerate(bp_terms[:10], 1):  # Show first 10 terms
            print(f"{i}. GO ID: {term.get('GO ID', 'N/A')}")
            print(f"   Term: {term.get('Term', 'N/A')}")
            print(f"   Evidence: {term.get('Evidence', 'N/A')}")
            print()
        
        if len(bp_terms) > 10:
            print(f"... and {len(bp_terms) - 10} more biological processes")
        
        # Print all molecular function terms with details
        print("\nMolecular Functions:")
        for i, term in enumerate(mf_terms[:10], 1):  # Show first 10 terms
            print(f"{i}. GO ID: {term.get('GO ID', 'N/A')}")
            print(f"   Term: {term.get('Term', 'N/A')}")
            print(f"   Evidence: {term.get('Evidence', 'N/A')}")
            print()
            
        if len(mf_terms) > 10:
            print(f"... and {len(mf_terms) - 10} more molecular functions")
        
        # Print all cellular component terms with details
        print("\nCellular Components:")
        for i, term in enumerate(cc_terms[:10], 1):  # Show first 10 terms
            print(f"{i}. GO ID: {term.get('GO ID', 'N/A')}")
            print(f"   Term: {term.get('Term', 'N/A')}")
            print(f"   Evidence: {term.get('Evidence', 'N/A')}")
            print()
            
        if len(cc_terms) > 10:
            print(f"... and {len(cc_terms) - 10} more cellular components")
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python dump_go_terms.py <gene_symbol>")
        sys.exit(1)
    
    gene_symbol = sys.argv[1]
    dump_go_terms(gene_symbol) 