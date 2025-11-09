#!/usr/bin/env python3
"""
File utility functions for the standalone knowledge base creator
"""

import re

def normalize_disease_name(disease_name):
    """
    Normalize disease name for consistent file naming across the application.
    
    This function ensures that disease names are converted to a consistent
    format suitable for file names by:
    1. Converting to lowercase
    2. Replacing spaces with underscores
    3. Replacing hyphens with underscores
    4. Removing or replacing other problematic characters
    
    Args:
        disease_name (str): Original disease name
        
    Returns:
        str: Normalized disease name suitable for file naming
        
    Examples:
        >>> normalize_disease_name("Cystic Fibrosis")
        'cystic_fibrosis'
        >>> normalize_disease_name("aromatic L-amino acid decarboxylase deficiency")
        'aromatic_l_amino_acid_decarboxylase_deficiency'
        >>> normalize_disease_name("Parkinson's Disease")
        'parkinson_s_disease'
    """
    if not disease_name:
        return ""
    
    # Convert to lowercase
    normalized = disease_name.lower()
    
    # Replace spaces and hyphens with underscores
    normalized = normalized.replace(' ', '_').replace('-', '_')
    
    # Replace apostrophes with underscores (for names like "Parkinson's")
    normalized = normalized.replace("'", '_')
    
    # Remove or replace other problematic characters for file names
    # Keep only alphanumeric characters and underscores
    normalized = re.sub(r'[^a-z0-9_]', '_', normalized)
    
    # Replace multiple consecutive underscores with single underscore
    normalized = re.sub(r'_+', '_', normalized)
    
    # Remove leading/trailing underscores
    normalized = normalized.strip('_')
    
    return normalized

def get_knowledge_base_filename(disease_name, scored=False, output_dir=None):
    """
    Generate consistent knowledge base filename.
    
    Args:
        disease_name (str): Disease name
        scored (bool): Whether this is a scored knowledge base
        output_dir (str, optional): Output directory path
        
    Returns:
        str: Full path to knowledge base file
    """
    import os
    
    normalized_name = normalize_disease_name(disease_name)
    suffix = "_kb_scored.json" if scored else "_kb.json"
    filename = f"{normalized_name}{suffix}"
    
    if output_dir:
        return os.path.join(output_dir, filename)
    return filename 