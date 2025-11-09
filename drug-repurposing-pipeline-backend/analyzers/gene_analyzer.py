"""
Gene-based drug repurposing analyzer.
Finds drug candidates based on shared genes with a disease.
Modified to optionally include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging

logger = setup_logging("GeneAnalyzer")

class GeneAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates based on shared gene targets with a disease.
    """
    
    def get_candidates(self, disease_name, include_indications=False, **kwargs):
        """
        Find all drugs based on shared gene targets with a disease.
        
        Args:
            disease_name (str): The disease to analyze
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            tuple: (drug candidates list, set of current indication drugs)
        """
        logger.info(f"Finding gene-based drug candidates for {disease_name}...")
        
        # Get current indication drugs
        indication_drugs = self.get_indication_drugs(disease_name)
        
        # Find ALL drugs that share genes with the disease
        # Updated to use specific relationship types rather than generic INTERACTS_WITH
        gene_based_query = """
        MATCH (d:disease {name: $disease_name})-[r1:disease_protein]->(g:gene_protein)<-[r2:drug_protein]-(drug:drug)
        WHERE r1.display_relation = 'associated with'
          AND r2.display_relation = 'target'
        WITH 
          drug.name AS Drug,
          collect(DISTINCT g.name) AS SharedGenes,
          count(DISTINCT g.name) AS GeneCount,
          CASE WHEN drug.name IN $indication_drugs THEN true ELSE false END AS IsIndication
        RETURN 
          Drug,
          SharedGenes, 
          GeneCount,
          IsIndication
        ORDER BY GeneCount DESC
        """
        
        gene_candidates = self.db.execute_query(
            gene_based_query, 
            {'disease_name': disease_name, 'indication_drugs': list(indication_drugs)}
        )
        
        logger.info(f"Found {len(gene_candidates)} drugs with shared genes (including current indications)")
        return gene_candidates, indication_drugs
    
    def get_gene_names(self, disease_name, **kwargs):
        """
        Retrieve a dictionary mapping each drug to its associated gene names.
        
        Args:
            disease_name (str): The disease to analyze.
            
        Returns:
            dict: {drug_name: [gene_name1, gene_name2, ...]}
        """
        # Updated to use specific relationship types rather than generic INTERACTS_WITH
        gene_based_query = """
        MATCH (d:disease {name: $disease_name})-[r1:disease_protein]->(g:gene_protein)<-[r2:drug_protein]-(drug:drug)
        WHERE r1.display_relation = 'associated with'
        AND r2.display_relation = 'target'
        WITH 
        drug.name AS Drug,
        collect(DISTINCT g.name) AS SharedGenes
        RETURN 
        Drug,
        SharedGenes
        """

        gene_candidates = self.db.execute_query(
            gene_based_query, 
            {'disease_name': disease_name}
        )

        drug_gene_dict = {entry['Drug']: entry['SharedGenes'] for entry in gene_candidates}

        return drug_gene_dict
    
    def score_candidates(self, candidates_data, max_candidates=500, include_indications=True, **kwargs):
        """
        Enhanced scoring for drug candidates based on shared genes with the disease.
        
        This algorithm ensures scores are realistic and differentiated:
        1. Applies logarithmic normalization to reduce the impact of outliers
        2. Uses more conservative adjustment factors
        3. Ensures final scores don't cluster at the maximum value
        4. Preserves meaningful differentiation between candidates
        
        Args:
            candidates_data (tuple): (gene_candidates list, indication_drugs set)
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs
            
        Returns:
            dict: Dictionary containing both repurposing candidates and current indications with detailed scores
        """
        gene_candidates, indication_drugs = candidates_data
        logger.info("Scoring gene-based drug candidates with enhanced algorithm...")
        
        import math
        import statistics
        
        # Skip if no candidates
        if not gene_candidates:
            logger.warning("No gene candidates found to score")
            return {
                'repurposing_candidates': [],
                'current_indications': []
            }
        
        # Calculate metrics for the dataset
        gene_counts = [record['GeneCount'] for record in gene_candidates]
        
        # Use 95th percentile for normalization to reduce outlier impact
        max_gene_count = sorted(gene_counts)[min(int(len(gene_counts) * 0.95), len(gene_counts)-1)]
        
        # Calculate average gene count
        avg_gene_count = statistics.mean(gene_counts)
        
        # Get the total number of genes for the disease
        all_disease_genes = set()
        for record in gene_candidates:
            all_disease_genes.update(record['SharedGenes'])
        
        total_disease_genes = len(all_disease_genes)
        logger.info(f"Disease has {total_disease_genes} total associated genes")
        
        # Create a lookup of how many drugs each gene is associated with (for specificity)
        gene_drug_counts = {}
        for record in gene_candidates:
            drug = record['Drug']
            for gene in record['SharedGenes']:
                if gene not in gene_drug_counts:
                    gene_drug_counts[gene] = set()
                gene_drug_counts[gene].add(drug)
        
        # Process all drugs
        repurposing_candidates = []
        current_indications = []
        
        # Keep track of max score to ensure proper scaling
        max_calculated_score = 0
        
        # First pass to calculate raw scores
        candidates_with_scores = []
        
        for record in gene_candidates:
            drug = record['Drug']
            gene_count = record['GeneCount']
            shared_genes = record['SharedGenes']
            is_indication = record.get('IsIndication', False) or drug in indication_drugs
            
            # Cap the gene count to reduce outlier impact
            capped_gene_count = min(gene_count, max_gene_count)
            
            # Apply logarithmic normalization
            log_gene_score = math.log(capped_gene_count + 1) / math.log(max_gene_count + 1)
            
            # Apply a dampening factor to ensure scores don't cluster at the top
            # This transforms the score to be more evenly distributed
            dampened_gene_score = 0.8 * log_gene_score
            
            # Calculate gene enrichment factor (more conservative)
            # Rewards drugs with higher than average gene matches, but with smaller effect
            enrichment_factor = 1.0
            if avg_gene_count > 0:
                ratio = gene_count / avg_gene_count
                # More conservative sigmoid function that will give values between 0.9 and 1.1
                enrichment_factor = 1.0 + (0.1 * (2.0 / (1.0 + math.exp(-ratio + 1.0)) - 1.0))
            
            # Calculate gene specificity (more conservative)
            gene_specificity = 0.0
            if shared_genes:
                specificity_scores = []
                for gene in shared_genes:
                    drug_count = len(gene_drug_counts.get(gene, set()))
                    if drug_count > 0:
                        # Use a more moderate scaling for specificity
                        specificity_scores.append(1.0 / (1.0 + math.log(drug_count)))
                
                if specificity_scores:
                    gene_specificity = sum(specificity_scores) / len(specificity_scores)
            
            # Scale specificity to a narrower range (0.5-1.0)
            norm_specificity = 0.5 + (0.5 * gene_specificity)
            
            # Calculate coverage - what percentage of all disease genes are covered
            # But scale it to a 0-0.6 range to prevent dominating the score
            coverage = 0.6 * (gene_count / total_disease_genes) if total_disease_genes > 0 else 0
            
            # Final score combining multiple factors with adjusted weights to ensure differentiation
            # - 50% on gene count (log-normalized and dampened)
            # - 30% on gene specificity (scaled to a narrower range)
            # - 20% on coverage of disease genes (capped at 0.6)
            final_score = (
                0.50 * dampened_gene_score + 
                0.30 * norm_specificity + 
                0.20 * coverage
            ) * enrichment_factor
            
            # Track the maximum calculated score
            max_calculated_score = max(max_calculated_score, final_score)
            
            candidates_with_scores.append({
                'drug': drug,
                'raw_score': final_score,
                'shared_genes_count': gene_count,
                'gene_coverage_fraction': coverage,
                'gene_specificity_score': norm_specificity,
                'enrichment_factor': enrichment_factor,
                'shared_genes': shared_genes,
                'is_indication': is_indication
            })
        
        # Second pass to normalize scores and create final candidates
        # This ensures the best candidate gets a high but not perfect score
        for candidate in candidates_with_scores:
            # Normalize to a 0-0.95 range, ensuring even the best candidate doesn't get 1.0
            normalized_score = 0.95 * (candidate['raw_score'] / max_calculated_score) if max_calculated_score > 0 else 0
            
            final_candidate = {
                'drug': candidate['drug'],
                'repurposing_score': round(normalized_score, 4),
                'shared_genes_count': candidate['shared_genes_count'],
                'gene_coverage_fraction': round(candidate['gene_coverage_fraction'], 4),
                'gene_specificity_score': round(candidate['gene_specificity_score'], 4),
                'enrichment_factor': round(candidate['enrichment_factor'], 4),
                'shared_genes': candidate['shared_genes'],
                'is_indication': candidate['is_indication']
            }
            
            # Split into repurposing candidates vs current indications
            if candidate['is_indication']:
                current_indications.append(final_candidate)
            else:
                repurposing_candidates.append(final_candidate)
        
        # Sort both lists by score
        repurposing_candidates.sort(key=lambda x: x['repurposing_score'], reverse=True)
        current_indications.sort(key=lambda x: x['repurposing_score'], reverse=True)
        
        logger.info(f"Scored {len(repurposing_candidates)} repurposing candidates and {len(current_indications)} current indications")
        
        # For non-combined analysis, we need to adjust the structure for better result consistency
        if not include_indications:
            return {
                'repurposing_candidates': repurposing_candidates[:max_candidates],
                'current_indications': []
            }
        
        return {
            'repurposing_candidates': repurposing_candidates[:max_candidates],
            'current_indications': current_indications
        }
    
    def analyze(self, disease_name, max_candidates=500, include_indications=True, **kwargs):
        """
        Run the complete analysis pipeline: get candidates and score them.
        
        Args:
            disease_name (str): The disease to analyze
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in the results
            **kwargs: Additional parameters passed to get_candidates and score_candidates
            
        Returns:
            dict: Dictionary containing both repurposing candidates and current indications
        """
        logger.info(f"Running {self.__class__.__name__} analysis for {disease_name}")
        
        # Get all candidates, including indications
        candidates_data = self.get_candidates(disease_name, include_indications=True, **kwargs)
        
        # Score candidates, respecting the include_indications flag
        results = self.score_candidates(
            candidates_data, 
            max_candidates=max_candidates,
            include_indications=include_indications, 
            **kwargs
        )
        
        return results