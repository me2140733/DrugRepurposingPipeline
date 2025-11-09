"""
Scoring Service

This module provides centralized scoring functionality for drug candidates
based on various scoring methods and strategies.
"""

import logging
from typing import Dict, List, Any, Tuple
from config import Config

logger = logging.getLogger(__name__)

# Note: GPT_WEIGHT is accessed from Config when needed, not at import time

def integrate_gpt_scores(combined_results: List[Dict], gpt_scores: Dict, gpt_weight: float = None) -> List[Dict]:
    """
    Integrate GPT scores into the combined drug candidate results
    
    Args:
        combined_results: List of drug candidates with existing scores
        gpt_scores: Dictionary containing GPT scores for drugs
        gpt_weight: Weight factor for GPT scores
        
    Returns:
        Updated list of drug candidates with integrated scores
    """
    # Use config weight if not specified
    if gpt_weight is None:
        gpt_weight = Config.GPT_WEIGHT
        
    try:
        # Create a map of drug names to GPT scores
        gpt_score_map = {item['drug'].lower(): item['score'] for item in gpt_scores.get('scores', [])}
        
        # Update combined results with GPT scores
        for drug_entry in combined_results:
            drug_name_lower = drug_entry['drug'].lower()
            if drug_name_lower in gpt_score_map:
                gpt_score = gpt_score_map[drug_name_lower]
                # Original score is adjusted with GPT score
                original_score = drug_entry.get('combined_score', 0)
                new_score = (1 - gpt_weight) * original_score + gpt_weight * gpt_score * 100
                drug_entry['combined_score'] = new_score
                drug_entry['gpt_score'] = gpt_score  # Store GPT score separately for reference
        
        # Sort by updated score
        combined_results.sort(key=lambda x: x.get('combined_score', 0), reverse=True)
        logger.info(f"Integrated GPT scores with weight {gpt_weight}")
        return combined_results
    
    except Exception as e:
        logger.error(f"Error integrating GPT scores: {str(e)}")
        return combined_results  # Return original results if integration fails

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
    # Use weights from config if not provided
    if weights is None:
        weights = Config.get_qualitative_weights()
    
    # Ensure all scores are valid
    gene_score = max(0, min(1, gene_score))
    bp_score = max(0, min(1, bp_score))
    mf_score = max(0, min(1, mf_score))
    cc_score = max(0, min(1, cc_score))
    
    # Store original score for reference
    original_score = quantitative_score
    
    # Determine the scale of the quantitative score to handle both small and large scores
    score_scale = 100.0
    if quantitative_score > 100:
        # If the score is larger than 100, adjust the scale
        score_scale = max(100, min(10000, quantitative_score))  # Cap at reasonable bounds
    
    # Normalize quantitative score to 0-1 scale
    norm_quant_score = quantitative_score / score_scale
    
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
    
    # Calculate hybrid score with appropriate boost
    # A qualitative score of 0 = no boost (factor of 1.0)
    # A qualitative score of 1.0 = maximum boost (factor of 1.5)
    boost_factor = 1.0 + (qualitative_score * 0.5)
    
    # Ensure boost factor stays within reasonable bounds
    boost_factor = max(1.0, min(boost_factor, 1.5))
    
    hybrid_score = quantitative_score * boost_factor
    
    # Ensure the hybrid score doesn't go below some minimum threshold
    # relative to the original score (to avoid extreme penalties)
    min_threshold = original_score * 0.2  # 20% of original score is the minimum
    hybrid_score = max(min_threshold, hybrid_score)
    
    return hybrid_score 