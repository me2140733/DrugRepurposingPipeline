import json
import logging
import statistics
from typing import List, Dict, Any, Optional
from config import Config
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging

logger = setup_logging("CombinedAnalyzer")

class CombinedAnalyzer(BaseAnalyzer):
    """
    Analyzer that combines results from multiple drug repurposing methods
    to provide more robust and comprehensive rankings.
    """
    
    def get_candidates(self, disease_name, **kwargs):
        """
        This method is not used in the combined analyzer as it depends
        on results from other analyzers.
        
        Raises:
            NotImplementedError: This method should not be called directly
        """
        raise NotImplementedError("CombinedAnalyzer does not implement get_candidates(). "
                                  "Use combine_results() with outputs from other analyzers instead.")
    
    def score_candidates(self, candidates_data, max_candidates=500, **kwargs):
        """
        This method is not used in the combined analyzer as it depends
        on results from other analyzers.
        
        Raises:
            NotImplementedError: This method should not be called directly
        """
        raise NotImplementedError("CombinedAnalyzer does not implement score_candidates(). "
                                  "Use combine_results() with outputs from other analyzers instead.")
    
    def combine_results(self, gene_results, phenotype_results, disease_similarity_results=None, 
                    disease_hierarchy_results=None, phenotype_gene_results=None,
                    molecular_function_results=None, biological_process_results=None,
                    weights=None, max_candidates=500, min_score=0, include_indications=True):
        """
        Enhanced method to combine multiple drug repurposing methods with better weighting.
        
        This corrected algorithm:
        1. Uses more conservative adjustment factors
        2. Implements a two-pass approach to ensure proper scaling
        3. Caps the maximum combined score at 95
        4. Ensures better differentiation between candidates
        
        Args:
            gene_results (dict): Results from gene-based analysis
            phenotype_results (list): Results from phenotype-based analysis
            disease_similarity_results (list, optional): Results from disease similarity analysis
            disease_hierarchy_results (list, optional): Results from disease hierarchy analysis
            phenotype_gene_results (list, optional): Results from phenotype-gene pathway analysis
            molecular_function_results (list, optional): Results from molecular function pathway analysis
            biological_process_results (list, optional): Results from biological process pathway analysis
            weights (dict, optional): Weights for each method (must sum to 1.0)
            max_candidates (int): Maximum number of candidates to return
            min_score (float): Minimum combined score threshold (0-100)
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Combined ranked drug candidates with detailed scoring information
        """
        logger.info("Combining multiple repurposing methods with corrected algorithm...")
        
        # Set default weights based on which methods are provided
        if weights is None:
            # Get default weights from config
            config_weights = Config.get_analyzer_weights()
            weights = {
                'gene': config_weights['GENE_WEIGHT'],
                'biological_process': config_weights['BIOLOGICAL_PROCESS_WEIGHT'],
                'molecular_function': config_weights['MOLECULAR_FUNCTION_WEIGHT'],
                'phenotype': config_weights['PHENOTYPE_WEIGHT'],
                'disease_similarity': config_weights['DISEASE_SIMILARITY_WEIGHT'],
                'phenotype_gene': config_weights['PHENOTYPE_GENE_WEIGHT'],
                'disease_hierarchy': config_weights['DISEASE_HIERARCHY_WEIGHT']
            }
            
            # Adjust weights based on which methods are available
            available_methods = []
            if gene_results:
                available_methods.append('gene')
            if phenotype_results:
                available_methods.append('phenotype')
            if disease_similarity_results:
                available_methods.append('disease_similarity')
            if disease_hierarchy_results:
                available_methods.append('disease_hierarchy')
            if phenotype_gene_results:
                available_methods.append('phenotype_gene')
            if molecular_function_results:
                available_methods.append('molecular_function')
            if biological_process_results:
                available_methods.append('biological_process')
                
            # Keep only weights for available methods and normalize
            weights = {k: weights[k] for k in available_methods}
            weight_sum = sum(weights.values())
            weights = {k: v/weight_sum for k, v in weights.items()}
        
        # Extract repurposing candidates from gene results
        gene_candidates = []
        indication_drugs = set()
        
        if gene_results:
            # Check if the structure is the new format (with current_indications)
            if 'repurposing_candidates' in gene_results and 'current_indications' in gene_results:
                gene_candidates = gene_results['repurposing_candidates']
                # Get set of indication drugs
                indication_drugs = set(drug['drug'] for drug in gene_results['current_indications'])
                logger.info(f"Found {len(indication_drugs)} indication drugs from gene analysis")
                
                # Add indications to candidates if requested
                if include_indications and gene_results['current_indications']:
                    for drug in gene_results['current_indications']:
                        # Mark as indication
                        drug['is_indication'] = True
                        gene_candidates.append(drug)
            else:
                # Legacy format
                gene_candidates = gene_results
        
        # Create lookup dictionaries for each method
        gene_scores = {drug['drug']: drug['repurposing_score'] for drug in gene_candidates} if gene_candidates else {}
        phenotype_scores = {drug['drug']: drug['repurposing_score'] for drug in phenotype_results} if phenotype_results else {}
        similarity_scores = {drug['drug']: drug['repurposing_score'] for drug in disease_similarity_results} if disease_similarity_results else {}
        hierarchy_scores = {drug['drug']: drug['repurposing_score'] for drug in disease_hierarchy_results} if disease_hierarchy_results else {}
        phenotype_gene_scores = {drug['drug']: drug['repurposing_score'] for drug in phenotype_gene_results} if phenotype_gene_results else {}
        molecular_function_scores = {drug['drug']: drug['repurposing_score'] for drug in molecular_function_results} if molecular_function_results else {}
        biological_process_scores = {drug['drug']: drug['repurposing_score'] for drug in biological_process_results} if biological_process_results else {}
        
        # Get all unique drugs across all methods
        all_drugs = set()
        for scores_dict in [gene_scores, phenotype_scores, similarity_scores, hierarchy_scores,
                        phenotype_gene_scores, molecular_function_scores, biological_process_scores]:
            if scores_dict:
                all_drugs |= set(scores_dict.keys())
            
        logger.info(f"Found {len(all_drugs)} unique drugs across all methods")
        
        # Get available methods count
        available_methods_count = len(weights)
        
        # First pass to calculate raw scores and track maximum
        candidates_with_scores = []
        max_raw_score = 0
        
        for drug in all_drugs:
            # Get scores (default to 0 if not found)
            gene_score = gene_scores.get(drug, 0)
            phenotype_score = phenotype_scores.get(drug, 0)
            similarity_score = similarity_scores.get(drug, 0)
            hierarchy_score = hierarchy_scores.get(drug, 0)
            phenotype_gene_score = phenotype_gene_scores.get(drug, 0)
            molecular_function_score = molecular_function_scores.get(drug, 0)
            biological_process_score = biological_process_scores.get(drug, 0)
            
            # Check if this is an indication drug
            is_indication = drug in indication_drugs
            
            # Count number of methods that found this drug
            methods_found_count = sum(1 for score in [gene_score, phenotype_score, similarity_score, 
                                                    hierarchy_score, phenotype_gene_score, 
                                                    molecular_function_score, biological_process_score] 
                                    if score > 0)
            
            # Calculate ensemble diversity factor (more conservative)
            ensemble_factor = 1.0
            if available_methods_count > 1:
                # Calculate what fraction of available methods found this drug
                method_fraction = methods_found_count / available_methods_count
                # More conservative adjustment (1.0-1.1 range)
                ensemble_factor = 1.0 + (0.1 * method_fraction)
            
            # Get non-zero scores for calculating variance
            non_zero_scores = [s for s in [gene_score, phenotype_score, similarity_score, 
                                        hierarchy_score, phenotype_gene_score, 
                                        molecular_function_score, biological_process_score] 
                            if s > 0]
            
            # Calculate consistency factor (more conservative)
            consistency_factor = 1.0
            if len(non_zero_scores) > 1:
                mean_score = statistics.mean(non_zero_scores)
                if mean_score > 0:
                    # Calculate coefficient of variation (standard deviation / mean)
                    stdev = statistics.stdev(non_zero_scores) if len(non_zero_scores) > 1 else 0
                    cv = stdev / mean_score if mean_score > 0 else 0
                    # More conservative adjustment (1.0-1.05 range)
                    consistency_factor = 1.0 + (0.05 * (1.0 - min(cv, 1.0)))
            
            # Calculate weighted combined score
            weighted_scores = []
            if 'gene' in weights and gene_score > 0:
                weighted_scores.append(weights['gene'] * gene_score)
            if 'phenotype' in weights and phenotype_score > 0:
                weighted_scores.append(weights['phenotype'] * phenotype_score)
            if 'disease_similarity' in weights and similarity_score > 0:
                weighted_scores.append(weights['disease_similarity'] * similarity_score)
            if 'disease_hierarchy' in weights and hierarchy_score > 0:
                weighted_scores.append(weights['disease_hierarchy'] * hierarchy_score)
            if 'phenotype_gene' in weights and phenotype_gene_score > 0:
                weighted_scores.append(weights['phenotype_gene'] * phenotype_gene_score)
            if 'molecular_function' in weights and molecular_function_score > 0:
                weighted_scores.append(weights['molecular_function'] * molecular_function_score)
            if 'biological_process' in weights and biological_process_score > 0:
                weighted_scores.append(weights['biological_process'] * biological_process_score)
            
            # Calculate base combined score (weighted average)
            combined_score = sum(weighted_scores)
            
            # Apply adjustment factors
            adjusted_score = combined_score * ensemble_factor * consistency_factor
            
            # Apply a dampening factor to prevent clustering at the top
            dampened_score = 0.9 * adjusted_score
            
            # Track maximum raw score
            max_raw_score = max(max_raw_score, dampened_score)
            
            # Skip further processing if score is too low
            if dampened_score * 100 < min_score:
                continue
            
            # Get additional information from individual results
            gene_info = next((item for item in gene_candidates if item['drug'] == drug), 
                            {'shared_genes_count': 0, 'shared_genes': []})
            
            phenotype_info = {}
            if phenotype_results:
                phenotype_info = next((item for item in phenotype_results if item['drug'] == drug), 
                                    {'connected_treatment_drugs': 0, 'total_phenotype_matches': 0})
            
            similarity_info = {}
            if disease_similarity_results:
                similarity_info = next((item for item in disease_similarity_results if item['drug'] == drug),
                                    {'gene_count': 0, 'disease_count': 0, 'related_diseases': [], 'related_genes': []})
            
            hierarchy_info = {}
            if disease_hierarchy_results:
                hierarchy_info = next((item for item in disease_hierarchy_results if item['drug'] == drug),
                                    {'related_disease_count': 0, 'related_diseases': []})
                                    
            phenotype_gene_info = {}
            if phenotype_gene_results:
                phenotype_gene_info = next((item for item in phenotype_gene_results if item['drug'] == drug),
                                        {'phenotype_count': 0, 'gene_count': 0, 'pathway_strength': 0})
                                        
            mol_func_info = {}
            if molecular_function_results:
                mol_func_info = next((item for item in molecular_function_results if item['drug'] == drug),
                                {'function_count': 0, 'disease_gene_count': 0, 'drug_gene_count': 0})
                                
            bio_process_info = {}
            if biological_process_results:
                bio_process_info = next((item for item in biological_process_results if item['drug'] == drug),
                                    {'process_count': 0, 'disease_gene_count': 0, 'drug_gene_count': 0})
            
            # Track found methods and method scores
            found_methods = []
            method_scores = {}
            metrics = {}
            
            if gene_score > 0:
                method_scores['gene'] = round(gene_score, 4)
                metrics['shared_genes_count'] = gene_info['shared_genes_count']
                found_methods.append('gene')
                
            if phenotype_score > 0:
                method_scores['phenotype'] = round(phenotype_score, 4)
                metrics['connected_treatment_drugs'] = phenotype_info.get('connected_treatment_drugs', 0)
                metrics['total_phenotype_matches'] = phenotype_info.get('total_phenotype_matches', 0)
                found_methods.append('phenotype')
                
            if similarity_score > 0:
                method_scores['disease_similarity'] = round(similarity_score, 4)
                metrics['similar_disease_genes'] = similarity_info.get('gene_count', 0)
                metrics['similar_disease_count'] = similarity_info.get('disease_count', 0)
                found_methods.append('disease_similarity')
                
            if hierarchy_score > 0:
                method_scores['disease_hierarchy'] = round(hierarchy_score, 4)
                metrics['hierarchy_disease_count'] = hierarchy_info.get('related_disease_count', 0)
                found_methods.append('disease_hierarchy')
                
            if phenotype_gene_score > 0:
                method_scores['phenotype_gene'] = round(phenotype_gene_score, 4)
                metrics['phenotype_gene_phenotypes'] = phenotype_gene_info.get('phenotype_count', 0)
                metrics['phenotype_gene_genes'] = phenotype_gene_info.get('gene_count', 0)
                metrics['phenotype_gene_strength'] = phenotype_gene_info.get('pathway_strength', 0)
                found_methods.append('phenotype_gene')
                
            if molecular_function_score > 0:
                method_scores['molecular_function'] = round(molecular_function_score, 4)
                metrics['molecular_function_count'] = mol_func_info.get('function_count', 0)
                metrics['molecular_function_disease_genes'] = mol_func_info.get('disease_gene_count', 0)
                metrics['molecular_function_drug_genes'] = mol_func_info.get('drug_gene_count', 0)
                found_methods.append('molecular_function')
                
            if biological_process_score > 0:
                method_scores['biological_process'] = round(biological_process_score, 4)
                metrics['biological_process_count'] = bio_process_info.get('process_count', 0)
                metrics['biological_process_disease_genes'] = bio_process_info.get('disease_gene_count', 0)
                metrics['biological_process_drug_genes'] = bio_process_info.get('drug_gene_count', 0)
                found_methods.append('biological_process')
            
            candidates_with_scores.append({
                'drug': drug,
                'raw_score': dampened_score,
                'method_scores': method_scores,
                'weights_used': weights,
                'ensemble_factor': ensemble_factor,
                'consistency_factor': consistency_factor,
                'methods_found_count': methods_found_count,
                'metrics': metrics,
                'found_in_methods': found_methods,
                'is_indication': is_indication  # Add indication flag
            })
        
        # Second pass to normalize scores to a 0-95 range
        combined_candidates = []
        for candidate in candidates_with_scores:
            # Normalize to 0-95 range to prevent 100% scores
            normalized_score = 95.0 * (candidate['raw_score'] / max_raw_score) if max_raw_score > 0 else 0
            
            combined_candidates.append({
                'drug': candidate['drug'],
                'combined_score': round(normalized_score, 2),
                'method_scores': candidate['method_scores'],
                'weights_used': candidate['weights_used'],
                'ensemble_factor': round(candidate['ensemble_factor'], 3),
                'consistency_factor': round(candidate['consistency_factor'], 3),
                'methods_found_count': candidate['methods_found_count'],
                'metrics': candidate['metrics'],
                'found_in_methods': candidate['found_in_methods'],
                'is_indication': candidate['is_indication']  # Include indication flag in final results
            })
        
        # Sort by combined score
        combined_candidates.sort(key=lambda x: x['combined_score'], reverse=True)
        logger.info(f"Combined scores calculated for {len(combined_candidates)} drugs")
        
        return combined_candidates[:max_candidates]