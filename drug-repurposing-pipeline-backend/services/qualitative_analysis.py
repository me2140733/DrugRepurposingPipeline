"""
Qualitative analysis integration for drug repurposing.
This module contains the disease-specific knowledge bases and
scoring functions for qualitative analysis.
"""
import logging
import os
import json
import sys
import glob
from typing import Dict, List, Any, Tuple
from datetime import datetime

# Import the new KnowledgeBaseService
from services.kb_service import get_or_create_knowledge_base as kb_service_get_or_create

logger = logging.getLogger(__name__)

# Dictionary mapping disease names to their knowledge bases
DISEASE_KNOWLEDGE_BASES = {}

def get_knowledge_base_dir():
    """Get the directory for storing knowledge bases"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    kb_dir = os.path.join(base_dir, "..", "knowledge_bases")
    os.makedirs(kb_dir, exist_ok=True)
    return kb_dir

def load_knowledge_base(disease_name: str) -> Dict:
    """
    Load a disease knowledge base from file if it exists.
    This is kept for backward compatibility with existing files.
    
    Args:
        disease_name: Name of the disease
        
    Returns:
        Dict: Disease knowledge base or None if not found
    """
    kb_dir = get_knowledge_base_dir()
    
    # Try different filename variations
    potential_filenames = [
        f"{disease_name.lower().replace(' ', '_')}_kb_scored.json",
        f"{disease_name.lower().replace(' ', '_').replace('-', '_')}_kb_scored.json",
        f"{disease_name.lower().replace(' ', '_')}_kb.json",
        f"{disease_name.lower().replace(' ', '_').replace('-', '_')}_kb.json"
    ]
    
    for filename in potential_filenames:
        filepath = os.path.join(kb_dir, filename)
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r') as f:
                    kb = json.load(f)
                    logger.info(f"Loaded knowledge base from {filepath}")
                    return kb
            except Exception as e:
                logger.warning(f"Error loading knowledge base from {filepath}: {str(e)}")
    
    # Also try looking for any files that contain the disease name
    disease_name_normalized = disease_name.lower().replace(' ', '_').replace('-', '_')
    pattern = os.path.join(kb_dir, f"*{disease_name_normalized}*_kb*.json")
    matching_files = glob.glob(pattern)
    
    if matching_files:
        # Sort to prefer scored files over unscored ones
        matching_files.sort(key=lambda x: ('scored' in x, x))
        filepath = matching_files[0]
        try:
            with open(filepath, 'r') as f:
                kb = json.load(f)
                logger.info(f"Loaded knowledge base from pattern match: {filepath}")
                return kb
        except Exception as e:
            logger.warning(f"Error loading knowledge base from pattern match {filepath}: {str(e)}")
    
    logger.info(f"No knowledge base file found for {disease_name} in {kb_dir}")
    return None

def create_knowledge_base(disease_name: str) -> Dict:
    """
    DEPRECATED: This function is kept for backward compatibility.
    Use get_or_create_knowledge_base instead which uses the new KnowledgeBaseService.
    
    Args:
        disease_name: Name of the disease
        
    Returns:
        Dict: Created disease knowledge base or None if creation failed
    """
    logger.warning(f"create_knowledge_base is deprecated. Using new KnowledgeBaseService for {disease_name}")
    return kb_service_get_or_create(disease_name)

def get_or_create_knowledge_base(disease_name: str) -> Dict:
    """
    Get a knowledge base for a disease, creating it if it doesn't exist.
    Now uses the new KnowledgeBaseService with MongoDB caching and cleanup.
    
    Args:
        disease_name: Name of the disease
        
    Returns:
        Dict: Disease knowledge base or None if not available and creation failed
    """
    disease_name_lower = disease_name.lower()
    
    # Check if we already have it in memory
    if disease_name_lower in DISEASE_KNOWLEDGE_BASES:
        logger.info(f"Using cached knowledge base for {disease_name}")
        return DISEASE_KNOWLEDGE_BASES[disease_name_lower]
    
    # Try to load from local file first (for backward compatibility)
    kb = load_knowledge_base(disease_name)
    if kb:
        # Add to in-memory cache
        DISEASE_KNOWLEDGE_BASES[disease_name_lower] = kb
        logger.info(f"Loaded existing knowledge base for {disease_name} from local file")
        return kb
    
    # Use the new KnowledgeBaseService to get or create knowledge base
    logger.info(f"Using KnowledgeBaseService to get or create knowledge base for {disease_name}")
    kb = kb_service_get_or_create(disease_name)
    
    if kb:
        # Add to in-memory cache
        DISEASE_KNOWLEDGE_BASES[disease_name_lower] = kb
        logger.info(f"Successfully obtained knowledge base for {disease_name} from KnowledgeBaseService")
    else:
        logger.error(f"Failed to obtain knowledge base for {disease_name}")
    
    return kb

def calculate_gene_quality_score(disease_knowledge: Dict, drug_genes: List[str]) -> Tuple[float, List[Dict]]:
    """
    Calculate gene quality score based on matching genes between 
    the disease knowledge base and drug's target genes.
    
    Args:
        disease_knowledge: Disease knowledge base dictionary
        drug_genes: List of genes associated with the drug
        
    Returns:
        Tuple of (quality_score, matched_genes_details)
    """
    if not drug_genes or "genes" not in disease_knowledge:
        return 0.0, []
    
    gene_kb = disease_knowledge["genes"]
    
    # Create case-insensitive dictionary for gene matching
    gene_kb_lower = {k.lower(): (k, v) for k, v in gene_kb.items()}
    
    matched_genes = []
    total_score = 0.0
    
    for gene in drug_genes:
        # Try exact match first
        if gene in gene_kb:
            score = gene_kb[gene]
            matched_genes.append({
                "gene": gene,
                "importance": score,
                "match_type": "exact"
            })
            total_score += score
        # Try case-insensitive match
        elif gene.lower() in gene_kb_lower:
            original_gene, score = gene_kb_lower[gene.lower()]
            matched_genes.append({
                "gene": gene,
                "kb_gene": original_gene,
                "importance": score,
                "match_type": "case_insensitive"
            })
            total_score += score
    
    # Normalize score based on top 3 matches (or fewer if less matches)
    max_matches = min(3, len(matched_genes))
    if max_matches == 0:
        return 0.0, []
    
    # Sort matched genes by importance
    matched_genes.sort(key=lambda x: x["importance"], reverse=True)
    
    # Calculate score using top matches
    quality_score = sum(matched_genes[i]["importance"] for i in range(max_matches)) / max_matches
    
    return quality_score, matched_genes


def calculate_bp_quality_score(disease_knowledge: Dict, drug_processes: List[str]) -> Tuple[float, List[Dict]]:
    """
    Calculate biological process quality score based on matching processes.
    
    Args:
        disease_knowledge: Disease knowledge base dictionary
        drug_processes: List of biological processes associated with the drug
        
    Returns:
        Tuple of (quality_score, matched_processes_details)
    """
    if not drug_processes or "biological_processes" not in disease_knowledge:
        return 0.0, []
    
    bp_kb = disease_knowledge["biological_processes"]
    
    # Create case-insensitive dictionary for process matching
    # Also normalize whitespace to improve matching
    bp_kb_lower = {k.lower().strip(): (k, v) for k, v in bp_kb.items()}
    
    matched_processes = []
    
    for process in drug_processes:
        # Normalize the process string
        process_clean = process.strip()
        process_lower = process_clean.lower()
        
        # Try exact match first
        if process_clean in bp_kb:
            score = bp_kb[process_clean]
            matched_processes.append({
                "process": process_clean,
                "importance": score,
                "match_type": "exact"
            })
        # Try case-insensitive match
        elif process_lower in bp_kb_lower:
            original_process, score = bp_kb_lower[process_lower]
            matched_processes.append({
                "process": process_clean,
                "kb_process": original_process,
                "importance": score,
                "match_type": "case_insensitive"
            })
        else:
            # Look for partial matches
            found_partial_match = False
            for kb_process, importance in bp_kb.items():
                kb_process_lower = kb_process.lower().strip()
                # Check if either string contains the other
                if kb_process_lower in process_lower or process_lower in kb_process_lower:
                    # Apply a small penalty for partial matches
                    adjusted_score = importance * 0.9
                    matched_processes.append({
                        "process": process_clean,
                        "kb_process": kb_process,
                        "importance": adjusted_score,
                        "match_type": "partial"
                    })
                    found_partial_match = True
                    break
            
            if not found_partial_match:
                # Try token-based matching as a last resort
                process_tokens = set(process_lower.split())
                for kb_process, importance in bp_kb.items():
                    kb_process_tokens = set(kb_process.lower().split())
                    common_tokens = process_tokens.intersection(kb_process_tokens)
                    
                    # If at least 2 tokens match or >30% of tokens match
                    if len(common_tokens) >= 2 and len(common_tokens) / len(process_tokens) > 0.3:
                        # Apply a larger penalty for token matches
                        adjusted_score = importance * 0.7
                        matched_processes.append({
                            "process": process_clean,
                            "kb_process": kb_process,
                            "importance": adjusted_score,
                            "match_type": "token"
                        })
                        break

    # Normalize score based on top 3 matches (or fewer if less matches)
    max_matches = min(3, len(matched_processes))
    if max_matches == 0:
        return 0.0, []
    
    # Sort matched processes by importance
    matched_processes.sort(key=lambda x: x["importance"], reverse=True)
    
    # Calculate score using top matches
    quality_score = sum(matched_processes[i]["importance"] for i in range(max_matches)) / max_matches
    
    return quality_score, matched_processes


def calculate_mf_quality_score(disease_knowledge: Dict, drug_functions: List[str]) -> Tuple[float, List[Dict]]:
    """
    Calculate molecular function quality score based on matching functions.
    
    Args:
        disease_knowledge: Disease knowledge base dictionary
        drug_functions: List of molecular functions associated with the drug
        
    Returns:
        Tuple of (quality_score, matched_functions_details)
    """
    if not drug_functions or "molecular_functions" not in disease_knowledge:
        logger.debug(f"No MF matching possible: drug_functions={bool(drug_functions)}, 'molecular_functions' in KB={('molecular_functions' in disease_knowledge)}")
        return 0.0, []
    
    mf_kb = disease_knowledge["molecular_functions"]
    logger.debug(f"Matching {len(drug_functions)} drug functions against {len(mf_kb)} KB functions")
    
    # Debug logging - show some examples of what we're trying to match
    if drug_functions:
        logger.info(f"First 5 drug MFs: {', '.join(drug_functions[:5])}")
    
    if mf_kb:
        sample_kb_mfs = list(mf_kb.keys())[:5]
        logger.info(f"First 5 KB MFs: {', '.join(sample_kb_mfs)}")
    
    # Create case-insensitive dictionary for function matching
    # Also normalize whitespace to improve matching
    mf_kb_lower = {k.lower().strip(): (k, v) for k, v in mf_kb.items()}
    
    matched_functions = []
    
    for function in drug_functions:
        # Normalize the function string
        function_clean = function.strip()
        function_lower = function_clean.lower()
        
        # Try exact match first
        if function_clean in mf_kb:
            score = mf_kb[function_clean]
            logger.debug(f"Exact function match found: {function_clean} (score: {score})")
            matched_functions.append({
                "function": function_clean,
                "importance": score,
                "match_type": "exact"
            })
            logger.info(f"  ✓ Matched molecular function: {function_clean} (score: {score:.4f})")
        # Try case-insensitive match
        elif function_lower in mf_kb_lower:
            original_function, score = mf_kb_lower[function_lower]
            logger.debug(f"Case-insensitive function match found: {function_clean} -> {original_function} (score: {score})")
            matched_functions.append({
                "function": function_clean,
                "kb_function": original_function,
                "importance": score,
                "match_type": "case_insensitive"
            })
            logger.info(f"  ✓ Matched molecular function (case-insensitive): {function_clean} -> {original_function} (score: {score:.4f})")
        else:
            # Look for partial matches
            found_partial_match = False
            for kb_function, importance in mf_kb.items():
                kb_function_lower = kb_function.lower().strip()
                # Check if either string contains the other
                if kb_function_lower in function_lower or function_lower in kb_function_lower:
                    # Apply a small penalty for partial matches
                    adjusted_score = importance * 0.9
                    logger.debug(f"Partial function match found: {function_clean} ~ {kb_function} (score: {adjusted_score})")
                    matched_functions.append({
                        "function": function_clean,
                        "kb_function": kb_function,
                        "importance": adjusted_score,
                        "match_type": "partial"
                    })
                    logger.info(f"  ✓ Matched molecular function (partial): {function_clean} ~ {kb_function} (score: {adjusted_score:.4f})")
                    found_partial_match = True
                    break
            
            if not found_partial_match:
                # Try token-based matching as a last resort
                function_tokens = set(function_lower.split())
                for kb_function, importance in mf_kb.items():
                    kb_function_tokens = set(kb_function.lower().split())
                    common_tokens = function_tokens.intersection(kb_function_tokens)
                    
                    # Log token match attempts for debugging
                    significant_overlap = len(common_tokens) >= 2 and len(common_tokens) / len(function_tokens) > 0.3
                    if common_tokens and len(common_tokens) >= 2:
                        logger.debug(f"Token comparison: {function_clean} ↔ {kb_function}")
                        logger.debug(f"  Common tokens: {common_tokens}")
                        logger.debug(f"  Ratio: {len(common_tokens)}/{len(function_tokens)} = {len(common_tokens) / len(function_tokens):.2f}")
                        logger.debug(f"  Significant overlap: {significant_overlap}")
                    
                    # If at least 2 tokens match or >30% of tokens match
                    if significant_overlap:
                        # Apply a larger penalty for token matches
                        adjusted_score = importance * 0.7
                        logger.debug(f"Token function match found: {function_clean} ≈ {kb_function} (score: {adjusted_score})")
                        matched_functions.append({
                            "function": function_clean,
                            "kb_function": kb_function,
                            "importance": adjusted_score,
                            "match_type": "token"
                        })
                        logger.info(f"  ✓ Matched molecular function (token): {function_clean} ≈ {kb_function} (score: {adjusted_score:.4f})")
                        break
    
    # Normalize score based on top 3 matches (or fewer if less matches)
    max_matches = min(3, len(matched_functions))
    if max_matches == 0:
        logger.debug(f"No function matches found for drug")
        return 0.0, []
    
    # Sort matched functions by importance
    matched_functions.sort(key=lambda x: x["importance"], reverse=True)
    
    # Calculate score using top matches
    quality_score = sum(matched_functions[i]["importance"] for i in range(max_matches)) / max_matches
    logger.debug(f"Molecular function quality score: {quality_score:.4f} from {len(matched_functions)} matches")
    
    return quality_score, matched_functions


def calculate_cc_quality_score(disease_knowledge: Dict, drug_components: List[str]) -> Tuple[float, List[Dict]]:
    """
    Calculate cellular component quality score based on matching components.
    
    Args:
        disease_knowledge: Disease knowledge base dictionary
        drug_components: List of cellular components associated with the drug
        
    Returns:
        Tuple of (quality_score, matched_components_details)
    """
    if not drug_components or "cellular_components" not in disease_knowledge:
        logger.debug(f"No CC matching possible: drug_components={bool(drug_components)}, 'cellular_components' in KB={('cellular_components' in disease_knowledge)}")
        return 0.0, []
    
    cc_kb = disease_knowledge["cellular_components"]
    logger.debug(f"Matching {len(drug_components)} drug components against {len(cc_kb)} KB components")
    
    # Debug logging - show some examples of what we're trying to match
    if drug_components:
        logger.info(f"First 5 drug CCs: {', '.join(drug_components[:5])}")
    
    if cc_kb:
        sample_kb_ccs = list(cc_kb.keys())[:5]
        logger.info(f"First 5 KB CCs: {', '.join(sample_kb_ccs)}")
    
    # Create case-insensitive dictionary for component matching
    # Also normalize whitespace to improve matching
    cc_kb_lower = {k.lower().strip(): (k, v) for k, v in cc_kb.items()}
    
    matched_components = []
    
    for component in drug_components:
        # Normalize the component string
        component_clean = component.strip()
        component_lower = component_clean.lower()
        
        # Try exact match first
        if component_clean in cc_kb:
            score = cc_kb[component_clean]
            logger.debug(f"Exact component match found: {component_clean} (score: {score})")
            matched_components.append({
                "component": component_clean,
                "importance": score,
                "match_type": "exact"
            })
            logger.info(f"  ✓ Matched cellular component: {component_clean} (score: {score:.4f})")
        # Try case-insensitive match
        elif component_lower in cc_kb_lower:
            original_component, score = cc_kb_lower[component_lower]
            logger.debug(f"Case-insensitive component match found: {component_clean} -> {original_component} (score: {score})")
            matched_components.append({
                "component": component_clean,
                "kb_component": original_component,
                "importance": score,
                "match_type": "case_insensitive"
            })
            logger.info(f"  ✓ Matched cellular component (case-insensitive): {component_clean} -> {original_component} (score: {score:.4f})")
        else:
            # Look for partial matches
            found_partial_match = False
            for kb_component, importance in cc_kb.items():
                kb_component_lower = kb_component.lower().strip()
                # Check if either string contains the other
                if kb_component_lower in component_lower or component_lower in kb_component_lower:
                    # Apply a small penalty for partial matches
                    adjusted_score = importance * 0.9
                    logger.debug(f"Partial component match found: {component_clean} ~ {kb_component} (score: {adjusted_score})")
                    matched_components.append({
                        "component": component_clean,
                        "kb_component": kb_component,
                        "importance": adjusted_score,
                        "match_type": "partial"
                    })
                    logger.info(f"  ✓ Matched cellular component (partial): {component_clean} ~ {kb_component} (score: {adjusted_score:.4f})")
                    found_partial_match = True
                    break
            
            if not found_partial_match:
                # Try token-based matching as a last resort
                component_tokens = set(component_lower.split())
                for kb_component, importance in cc_kb.items():
                    kb_component_tokens = set(kb_component.lower().split())
                    common_tokens = component_tokens.intersection(kb_component_tokens)
                    
                    # Log token match attempts for debugging
                    significant_overlap = len(common_tokens) >= 2 and len(common_tokens) / len(component_tokens) > 0.3
                    if common_tokens and len(common_tokens) >= 2:
                        logger.debug(f"Token comparison: {component_clean} ↔ {kb_component}")
                        logger.debug(f"  Common tokens: {common_tokens}")
                        logger.debug(f"  Ratio: {len(common_tokens)}/{len(component_tokens)} = {len(common_tokens) / len(component_tokens):.2f}")
                        logger.debug(f"  Significant overlap: {significant_overlap}")
                    
                    # If at least 2 tokens match or >30% of tokens match
                    if significant_overlap:
                        # Apply a larger penalty for token matches
                        adjusted_score = importance * 0.7
                        logger.debug(f"Token component match found: {component_clean} ≈ {kb_component} (score: {adjusted_score})")
                        matched_components.append({
                            "component": component_clean,
                            "kb_component": kb_component,
                            "importance": adjusted_score,
                            "match_type": "token"
                        })
                        logger.info(f"  ✓ Matched cellular component (token): {component_clean} ≈ {kb_component} (score: {adjusted_score:.4f})")
                        break
    
    # Normalize score based on top 3 matches (or fewer if less matches)
    max_matches = min(3, len(matched_components))
    if max_matches == 0:
        logger.debug(f"No component matches found for drug")
        return 0.0, []
    
    # Sort matched components by importance
    matched_components.sort(key=lambda x: x["importance"], reverse=True)
    
    # Calculate score using top matches
    quality_score = sum(matched_components[i]["importance"] for i in range(max_matches)) / max_matches
    logger.debug(f"Cellular component quality score: {quality_score:.4f} from {len(matched_components)} matches")
    
    return quality_score, matched_components


def calculate_hybrid_score(
    quantitative_score: float, 
    gene_score: float, 
    bp_score: float, 
    mf_score: float,
    cc_score: float = 0.0,
    weights: Dict[str, float] = None
) -> float:
    """
    Calculate final hybrid score combining quantitative and qualitative scores.
    
    Args:
        quantitative_score: Original quantitative score (any scale)
        gene_score: Gene quality score (0-1 scale)
        bp_score: Biological process quality score (0-1 scale)
        mf_score: Molecular function quality score (0-1 scale)
        cc_score: Cellular component quality score (0-1 scale)
        weights: Dictionary with weights for each score component
        
    Returns:
        Hybrid score (same scale as input quantitative score)
    """
    # Log input scores
    logger.debug(f"Hybrid score calculation - Inputs: quant={quantitative_score:.4f}, gene={gene_score:.4f}, bp={bp_score:.4f}, mf={mf_score:.4f}, cc={cc_score:.4f}")
    
    # Default weights from config if not provided
    if weights is None:
        weights = Config.get_qualitative_weights()
    
    # Ensure all scores are valid
    if gene_score < 0 or gene_score > 1:
        logger.warning(f"Gene score {gene_score} outside 0-1 range, normalizing")
        gene_score = max(0, min(1, gene_score))
        
    if bp_score < 0 or bp_score > 1:
        logger.warning(f"Biological process score {bp_score} outside 0-1 range, normalizing")
        bp_score = max(0, min(1, bp_score))
        
    if mf_score < 0 or mf_score > 1:
        logger.warning(f"Molecular function score {mf_score} outside 0-1 range, normalizing")
        mf_score = max(0, min(1, mf_score))
        
    if cc_score < 0 or cc_score > 1:
        logger.warning(f"Cellular component score {cc_score} outside 0-1 range, normalizing")
        cc_score = max(0, min(1, cc_score))
    
    # Store original score for reference
    original_score = quantitative_score
    
    # Determine the scale of the quantitative score to handle both small and large scores
    score_scale = 100.0
    if quantitative_score > 100:
        # If the score is larger than 100, adjust the scale
        score_scale = max(100, min(10000, quantitative_score))  # Cap at reasonable bounds
        logger.debug(f"Adjusting score scale to {score_scale} for large score value")
    
    # Normalize quantitative score to 0-1 scale
    norm_quant_score = quantitative_score / score_scale
    logger.debug(f"Normalized quantitative score: {norm_quant_score:.4f} (scale: {score_scale})")
    
    # Calculate combined qualitative score
    qual_weight_sum = weights["gene"] + weights["biological_process"] + weights["molecular_function"] + weights["cellular_component"]
    
    qualitative_score = 0
    # Only calculate if at least one score is non-zero
    if gene_score > 0 or bp_score > 0 or mf_score > 0 or cc_score > 0:
        qualitative_score = (
            (weights["gene"] * gene_score) +
            (weights["biological_process"] * bp_score) +
            (weights["molecular_function"] * mf_score) +
            (weights["cellular_component"] * cc_score)
        ) / qual_weight_sum
    
    logger.debug(f"Combined qualitative score: {qualitative_score:.4f}")
    
    # Calculate hybrid score with appropriate boost
    # Instead of using a 0.5 midpoint (which penalizes scores below 0.5),
    # use qualitative score directly as a boost factor
    
    # A qualitative score of 0 = no boost (factor of 1.0)
    # A qualitative score of 1.0 = maximum boost (factor of 1.5)
    boost_factor = 1.0 + (qualitative_score * 0.5)
    
    # Ensure boost factor stays within reasonable bounds
    boost_factor = max(1.0, min(boost_factor, 1.5))
    
    logger.debug(f"Qualitative boost factor: {boost_factor:.4f}")
    hybrid_score = quantitative_score * boost_factor
    
    # Ensure the hybrid score doesn't go below some minimum threshold
    # relative to the original score (to avoid extreme penalties)
    min_threshold = original_score * 0.2  # 20% of original score is the minimum
    hybrid_score = max(min_threshold, hybrid_score)
    
    logger.debug(f"Final hybrid score: {hybrid_score:.4f}")
    
    # Calculate score change (use bounded original score to prevent extreme percentages)
    score_change = hybrid_score - original_score
    
    # Cap original score for percent change calculation to avoid extreme values
    orig_for_pct = max(1.0, original_score)  # Avoid division by very small numbers
    percent_change = (score_change / orig_for_pct) * 100
    
    logger.debug(f"Score change: {score_change:.4f} ({percent_change:.2f}%)")
    
    return hybrid_score

def apply_qualitative_analysis(
    drug_candidates: list, 
    disease_knowledge: Dict,
    debug: bool = False,
    debug_file: str = None
) -> list:
    """
    Apply qualitative analysis to drug candidates using the disease knowledge base.
    
    Args:
        drug_candidates: List of drug candidate dictionaries
        disease_knowledge: Disease knowledge base dictionary
        debug: If True, include detailed debugging info in results
        debug_file: If provided, save debug info to this file
        
    Returns:
        List of drug candidates with qualitative scores added
    """
    if not drug_candidates:
        logger.warning("No drug candidates to analyze")
        return []
        
    logger.info(f"Applying qualitative analysis to {len(drug_candidates)} drug candidates")
    
    # Initialize debug info if needed
    debug_info = {}
    if debug:
        logger.info(f"Debug mode enabled, collecting detailed entity matching info")
        debug_info = {
            "timestamp": datetime.now().isoformat(),
            "disease_kb": {
                "name": disease_knowledge.get("name", "unknown"),
                "entity_counts": {
                    "genes": len(disease_knowledge.get("genes", {})),
                    "biological_processes": len(disease_knowledge.get("biological_processes", {})),
                    "molecular_functions": len(disease_knowledge.get("molecular_functions", {})),
                    "cellular_components": len(disease_knowledge.get("cellular_components", {}))
                }
            },
            "drugs": {}
        }
    
    # Process each drug candidate
    processed_candidates = []
    
    for candidate in drug_candidates:
        drug_name = candidate["name"]
        logger.info(f"\nAnalyzing drug: {drug_name}")
        
        # Skip if no qualitative fields are present
        if not any(key in candidate for key in ["genes", "biological_processes", "molecular_functions", "cellular_components"]):
            logger.warning(f"Drug {drug_name} has no qualitative data, skipping analysis")
            # Preserve original quantitative score
            candidate["qualitative_score"] = 0.0
            candidate["hybrid_score"] = candidate["score"]
            processed_candidates.append(candidate)
            continue
        
        # Initialize debug info for this drug
        if debug:
            debug_info["drugs"][drug_name] = {
                "original_score": candidate["score"],
                "entities": {}
            }
            
        # Calculate gene score
        gene_score, matched_genes = calculate_gene_quality_score(
            disease_knowledge, 
            candidate.get("genes", [])
        )
        logger.info(f"Gene quality score: {gene_score:.4f}")
        
        # Calculate biological process score
        bp_score, matched_processes = calculate_bp_quality_score(
            disease_knowledge, 
            candidate.get("biological_processes", [])
        )
        logger.info(f"Biological process quality score: {bp_score:.4f}")
        
        # Calculate molecular function score
        mf_score, matched_functions = calculate_mf_quality_score(
            disease_knowledge, 
            candidate.get("molecular_functions", [])
        )
        logger.info(f"Molecular function quality score: {mf_score:.4f}")
        
        # Calculate cellular component score
        cc_score, matched_components = calculate_cc_quality_score(
            disease_knowledge, 
            candidate.get("cellular_components", [])
        )
        logger.info(f"Cellular component quality score: {cc_score:.4f}")
        
        # Calculate hybrid score
        hybrid_score = calculate_hybrid_score(
            candidate["score"], 
            gene_score, 
            bp_score, 
            mf_score,
            cc_score
        )
        
        # Store detailed matching info if in debug mode
        if debug:
            debug_info["drugs"][drug_name]["entities"] = {
                "genes": {
                    "score": gene_score,
                    "matches": matched_genes,
                    "count": len(matched_genes),
                    "total": len(candidate.get("genes", []))
                },
                "biological_processes": {
                    "score": bp_score,
                    "matches": matched_processes,
                    "count": len(matched_processes),
                    "total": len(candidate.get("biological_processes", []))
                },
                "molecular_functions": {
                    "score": mf_score,
                    "matches": matched_functions,
                    "count": len(matched_functions),
                    "total": len(candidate.get("molecular_functions", []))
                },
                "cellular_components": {
                    "score": cc_score,
                    "matches": matched_components,
                    "count": len(matched_components),
                    "total": len(candidate.get("cellular_components", []))
                }
            }
            # Add score info
            debug_info["drugs"][drug_name]["scores"] = {
                "gene_score": gene_score,
                "bp_score": bp_score,
                "mf_score": mf_score,
                "cc_score": cc_score,
                "qualitative_score": (gene_score + bp_score + mf_score + cc_score) / 4,
                "original_score": candidate["score"],
                "hybrid_score": hybrid_score
            }
        
        # Add scores to candidate
        candidate["qualitative_scores"] = {
            "gene_score": gene_score,
            "biological_process_score": bp_score,
            "molecular_function_score": mf_score,
            "cellular_component_score": cc_score
        }
        candidate["qualitative_score"] = (gene_score + bp_score + mf_score + cc_score) / 4
        candidate["hybrid_score"] = hybrid_score
        
        # Add detailed matching if in debug mode (but not in the debug file)
        if debug:
            # Limit matches to top 5 for each category to keep size reasonable
            candidate["matched_entities"] = {
                "genes": matched_genes[:5],
                "biological_processes": matched_processes[:5],
                "molecular_functions": matched_functions[:5],
                "cellular_components": matched_components[:5]
            }
            
        # Update lists
        processed_candidates.append(candidate)
    
    # Sort by hybrid score (descending)
    processed_candidates.sort(key=lambda x: x.get("hybrid_score", 0), reverse=True)
    
    # Save debug info to file if requested
    if debug and debug_file:
        try:
            with open(debug_file, 'w') as f:
                json.dump(debug_info, f, indent=2)
            logger.info(f"Debug information saved to {debug_file}")
        except Exception as e:
            logger.error(f"Error saving debug information: {e}")
    
    logger.info(f"Qualitative analysis completed for {len(processed_candidates)} candidates")
    return processed_candidates