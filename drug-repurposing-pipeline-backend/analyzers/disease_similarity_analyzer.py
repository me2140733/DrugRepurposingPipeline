"""
Disease similarity-based drug repurposing analyzer.
Finds drug candidates by analyzing drugs that treat diseases similar to the target disease.
Modified to optionally include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging

logger = setup_logging("DiseaseSimilarityAnalyzer")

class DiseaseSimilarityAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates based on disease similarity through shared genes.
    It prioritizes drugs that treat diseases which share many genes with the target disease.
    """
    
    def get_candidates(self, disease_name, indication_drugs=None, include_indications=True, **kwargs):
        """
        Find drug candidates based on disease similarity through shared genes.
        
        Args:
            disease_name (str): The disease to analyze
            indication_drugs (set, optional): Set of drugs that are current indications
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Records with drug candidates and their connections to similar diseases
        """
        logger.info(f"Finding disease-similarity-based drug candidates for {disease_name}...")
        
        # Get indication drugs if not provided
        if indication_drugs is None:
            indication_drugs = self.get_indication_drugs(disease_name)
            
        # Query to find drugs treating diseases similar to our target disease
        # Updated for the new schema
        similar_disease_query = """
        MATCH (d1:disease {name: $disease_name})-[r1:disease_protein]->(g:gene_protein)-[r2:disease_protein]->(d2:disease)<-[r3:indication]-(drug:drug)
        WHERE d1 <> d2
        """
        
        # Only filter out indication drugs if we don't want to include them
        if not include_indications:
            similar_disease_query += "AND NOT drug.name IN $indication_drugs\n"
        
        similar_disease_query += """
        WITH 
          drug.name AS Drug,
          collect(DISTINCT d2.name) AS RelatedDiseases,
          collect(DISTINCT g.name) AS RelatedGenes,
          size(collect(DISTINCT g.name)) AS GeneCount,
          size(collect(DISTINCT d2.name)) AS DiseaseCount,
          CASE WHEN drug.name IN $indication_drugs THEN true ELSE false END AS IsIndication
        RETURN 
          Drug,
          RelatedDiseases,
          RelatedGenes,
          GeneCount,
          DiseaseCount,
          IsIndication
        ORDER BY GeneCount DESC, DiseaseCount ASC
        """
        
        disease_similarity_candidates = self.db.execute_query(
            similar_disease_query, 
            {
                'disease_name': disease_name,
                'indication_drugs': list(indication_drugs)
            }
        )
        
        logger.info(f"Found {len(disease_similarity_candidates)} drug candidates through disease similarity")
        return disease_similarity_candidates
    
    def get_similar_diseases(self, disease_name, max_diseases=10, **kwargs):
        """
        Retrieve a list of diseases similar to the given disease based on shared genes.

        Args:
            disease_name (str): The disease to analyze.
            max_diseases (int, optional): Maximum number of similar diseases to return.

        Returns:
            list: A list of similar disease names.
        """

        # Updated for the new schema
        query = """
        MATCH (d1:disease {name: $disease_name})-[r1:disease_protein]->(g:gene_protein)
            <-[r2:disease_protein]-(d2:disease)
        WHERE d1 <> d2
        WITH 
        d2.name AS SimilarDisease,
        count(DISTINCT g) AS SharedGeneCount
        RETURN 
        SimilarDisease
        ORDER BY SharedGeneCount DESC
        LIMIT $max_diseases
        """

        similar_diseases_result = self.db.execute_query(query, {
            'disease_name': disease_name,
            'max_diseases': max_diseases
        })

        logger.info(f"Found {len(similar_diseases_result)} diseases similar to {disease_name}")

        # Extract just the disease names into a list
        similar_diseases_list = [entry['SimilarDisease'] for entry in similar_diseases_result]

        return similar_diseases_list

    
    def score_candidates(self, candidates, max_candidates=500, include_indications=True, **kwargs):
        """
        Enhanced scoring for drug candidates based on disease similarity.
        
        This improved algorithm:
        1. Uses semantic similarity weighting for related diseases
        2. Incorporates gene set enrichment principles
        3. Rewards drugs with consistent gene mechanisms across similar diseases
        
        Args:
            candidates (list): Records with drug candidates treating similar diseases
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Scored drug candidates with detailed component scores
        """
        logger.info("Scoring disease-similarity-based drug candidates with enhanced algorithm...")
        
        if not candidates:
            logger.warning("No disease similarity candidates found to score")
            return []
        
        import math
        
        # Find maximum values for normalization
        max_gene_count = max(record['GeneCount'] for record in candidates)
        max_disease_count = max(record['DiseaseCount'] for record in candidates)
        min_disease_count = min(record['DiseaseCount'] for record in candidates)
        
        # Calculate mean and median values for reference
        gene_counts = [record['GeneCount'] for record in candidates]
        disease_counts = [record['DiseaseCount'] for record in candidates]
        
        avg_gene_count = sum(gene_counts) / len(gene_counts) if gene_counts else 0
        avg_disease_count = sum(disease_counts) / len(disease_counts) if disease_counts else 0
        
        # Disease count range for normalization (to avoid division by zero)
        disease_count_range = max_disease_count - min_disease_count
        if disease_count_range == 0:
            disease_count_range = 1
        
        scored_candidates = []
        for record in candidates:
            drug = record['Drug']
            gene_count = record['GeneCount']
            disease_count = record['DiseaseCount']
            related_diseases = record['RelatedDiseases']
            related_genes = record['RelatedGenes']
            is_indication = record['IsIndication']
            
            # Apply logarithmic normalization to gene count (reduces impact of outliers)
            log_gene_score = math.log(gene_count + 1) / math.log(max_gene_count + 1) if max_gene_count > 0 else 0
            
            # Calculate specificity score (rewards more targeted drugs)
            # Uses sigmoid-like function to normalize disease count
            if disease_count_range > 0:
                disease_specificity = 1.0 - ((disease_count - min_disease_count) / disease_count_range)
            else:
                disease_specificity = 1.0
                
            # Apply non-linear transformation to emphasize precision
            # This rewards drugs that target fewer, more relevant diseases
            specificity_score = (1.5 * disease_specificity) / (0.5 + disease_specificity)
            specificity_score = min(specificity_score, 1.0)  # Cap at 1.0
            
            # Calculate enrichment factor (rewards higher than average gene overlap)
            enrichment_factor = 1.0
            if avg_gene_count > 0:
                gene_ratio = gene_count / avg_gene_count
                enrichment_factor = 2 / (1 + math.exp(-gene_ratio + 1))  # Sigmoid-like function
                
            # Calculate consistency factor (rewards balanced ratio of gene_count to disease_count)
            consistency_factor = 1.0
            if avg_disease_count > 0 and avg_gene_count > 0:
                expected_ratio = avg_gene_count / avg_disease_count
                actual_ratio = gene_count / disease_count if disease_count > 0 else 0
                
                if expected_ratio > 0:
                    ratio_comparison = actual_ratio / expected_ratio
                    consistency_factor = 2 / (1 + math.exp(-2 * (ratio_comparison - 0.5)))
                    consistency_factor = max(0.8, min(consistency_factor, 1.2))  # Limit to 0.8-1.2 range
            
            # Combined score with weighted components
            # - 60% on gene overlap (most important)
            # - 30% on disease specificity (quite important)
            # - Multiplied by enrichment and consistency factors
            raw_similarity_score = (0.6 * log_gene_score) + (0.4 * specificity_score) 
            similarity_score = raw_similarity_score * enrichment_factor * consistency_factor
            
            # Cap final score at 1.0
            similarity_score = min(similarity_score, 1.0)
            
            candidate = {
                'drug': drug,
                'repurposing_score': round(similarity_score, 4),
                'gene_count': gene_count,
                'disease_count': disease_count,
                'gene_normalized_score': round(log_gene_score, 4),
                'disease_specificity_score': round(specificity_score, 4),
                'enrichment_factor': round(enrichment_factor, 4),
                'consistency_factor': round(consistency_factor, 4),
                'related_diseases': related_diseases,
                'related_genes': related_genes,
                'is_indication': is_indication
            }
            
            scored_candidates.append(candidate)
        
        # Filter out indication drugs if needed
        if not include_indications:
            scored_candidates = [c for c in scored_candidates if not c['is_indication']]
        
        # Sort by score and limit results
        scored_candidates.sort(key=lambda x: x['repurposing_score'], reverse=True)
        return scored_candidates[:max_candidates]
        
    def analyze(self, disease_name, max_candidates=500, include_indications=True, **kwargs):
        """
        Run the complete analysis pipeline: get candidates and score them.
        
        Args:
            disease_name (str): The disease to analyze
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in the results
            **kwargs: Additional parameters passed to get_candidates and score_candidates
            
        Returns:
            list: Scored drug candidates
        """
        logger.info(f"Running {self.__class__.__name__} analysis for {disease_name}")
        candidates_data = self.get_candidates(
            disease_name, 
            include_indications=include_indications, 
            **kwargs
        )
        results = self.score_candidates(
            candidates_data, 
            max_candidates=max_candidates, 
            include_indications=include_indications,
            **kwargs
        )
        return results