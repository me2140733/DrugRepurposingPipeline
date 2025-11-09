"""
Biological Process based drug repurposing analyzer.
Finds drug candidates based on pathways: 
disease → gene → biological_process ← gene ← drug
Modified to optionally include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging
import numpy as np

logger = setup_logging("BiologicalProcessAnalyzer")

class BiologicalProcessAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates by tracing paths:
    disease → gene → biological_process ← gene ← drug
    
    This approach identifies drugs that target genes involved in the same biological
    processes as genes associated with the disease.
    """
    
    def get_candidates(self, disease_name, indication_drugs=None, include_indications=True, **kwargs):
        """
        Find drug candidates based on shared biological processes between
        disease genes and drug targets.
        
        Args:
            disease_name (str): The disease to analyze
            indication_drugs (set, optional): Set of drugs to exclude as they are current indications
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Records with drug candidates and their biological process metrics
        """
        logger.info(f"Finding biological process pathway candidates for {disease_name}...")
        
        # Get indication drugs if not provided
        if indication_drugs is None:
            indication_drugs = self.get_indication_drugs(disease_name)
        
        # Optimized query with split approach for better performance - adapted for new schema
        bio_process_query = """
        MATCH (disease:disease {name: $disease_name})
            -[r1:disease_protein]->(gene:gene_protein)
            -[r2:bioprocess_protein]->(bp:biological_process)
        WHERE r2.display_relation = 'interacts with'
        WITH 
            disease, bp, collect(DISTINCT gene.name) AS DiseaseGenes
        MATCH (gene2:gene_protein)-[r3:bioprocess_protein]->(bp),
              (d:drug)-[r4:drug_protein]->(gene2)
        WHERE r3.display_relation = 'interacts with'
        AND r4.display_relation = 'target'
        """
        
        # Only filter out indication drugs if we don't want to include them
        if not include_indications:
            bio_process_query += "WHERE NOT d.name IN $indication_drugs\n"
        
        bio_process_query += """
        WITH 
            d.name AS Drug,
            count(DISTINCT bp.name) AS ProcessCount,
            collect(DISTINCT bp.name) AS BiologicalProcesses,
            count(DISTINCT DiseaseGenes) AS DiseaseGeneCount,
            count(DISTINCT gene2.name) AS DrugGeneCount,
            CASE WHEN d.name IN $indication_drugs THEN true ELSE false END AS IsIndication
        RETURN 
            Drug,
            ProcessCount,
            BiologicalProcesses,
            DiseaseGeneCount,
            DrugGeneCount,
            IsIndication
        ORDER BY ProcessCount DESC, DrugGeneCount DESC
        LIMIT 500
        """
        
        biological_process_candidates = self.db.execute_query(
            bio_process_query, 
            {
                'disease_name': disease_name,
                'indication_drugs': list(indication_drugs)
            }
        )
        
        logger.info(f"Found {len(biological_process_candidates)} drug candidates through biological process pathways")
        return biological_process_candidates
    
    def get_biological_processes(self, disease_name, **kwargs):
        """
        Retrieve a dictionary mapping drugs to their associated biological processes 
        based on shared pathways with disease genes.

        Args:
            disease_name (str): The disease to analyze.

        Returns:
            dict: A dictionary where keys are drug names and values are lists of biological processes.
        """

        query = """
        MATCH (disease:disease {name: $disease_name})
            -[r1:disease_protein]->(gene:gene_protein)
            -[r2:bioprocess_protein]->(bp:biological_process)
        WHERE r2.display_relation = 'interacts with'
        WITH 
            disease, bp
        MATCH (gene2:gene_protein)-[r3:bioprocess_protein]->(bp)
            <-[r4:drug_protein]-(drug:drug)
        WHERE r3.display_relation = 'interacts with'
        AND r4.display_relation = 'target'
        WITH 
            drug.name AS Drug,
            collect(DISTINCT bp.name) AS BiologicalProcesses
        RETURN 
            Drug,
            BiologicalProcesses
        """

        results = self.db.execute_query(query, {'disease_name': disease_name})

        logger.info(f"Found {len(results)} drugs with biological processes for {disease_name}")

        # Convert results to dictionary format
        drug_bio_process_dict = {entry['Drug']: entry['BiologicalProcesses'] for entry in results}

        return drug_bio_process_dict


    
    def score_candidates(self, candidates, max_candidates=500, include_indications=True, **kwargs):
        """
        Enhanced scoring for drug candidates based on biological process pathway metrics.
        
        This corrected algorithm:
        1. Uses log-normalization with dampening to prevent excessive high scores
        2. Implements a two-pass approach to ensure proper scaling
        3. Applies more conservative adjustment factors
        4. Caps the maximum score at 0.95 (95%)
        
        Args:
            candidates (list): Records with drug candidates and their biological process metrics
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Scored drug candidates with detailed component scores
        """
        logger.info("Scoring biological process pathway candidates with corrected algorithm...")
        
        if not candidates:
            logger.warning("No biological process pathway candidates found to score")
            return []
        
        # Find maximum values for normalization with protection against outliers
        process_counts = [record['ProcessCount'] for record in candidates]
        disease_gene_counts = [record['DiseaseGeneCount'] for record in candidates]
        drug_gene_counts = [record['DrugGeneCount'] for record in candidates]
        
        # Use percentile cutoffs to reduce outlier impact
        process_counts.sort()
        disease_gene_counts.sort()
        drug_gene_counts.sort()
        
        max_process_count = process_counts[min(int(len(process_counts) * 0.95), len(process_counts)-1)] if process_counts else 1
        max_disease_gene_count = disease_gene_counts[min(int(len(disease_gene_counts) * 0.95), len(disease_gene_counts)-1)] if disease_gene_counts else 1
        max_drug_gene_count = drug_gene_counts[min(int(len(drug_gene_counts) * 0.95), len(drug_gene_counts)-1)] if drug_gene_counts else 1
        
        # Get average values for reference
        avg_process_count = sum(process_counts) / len(process_counts) if process_counts else 0
        avg_disease_gene_count = sum(disease_gene_counts) / len(disease_gene_counts) if disease_gene_counts else 0
        avg_drug_gene_count = sum(drug_gene_counts) / len(drug_gene_counts) if drug_gene_counts else 0
        
        import math
        
        # First pass to calculate raw scores and track maximum
        candidates_with_scores = []
        max_raw_score = 0
        
        for record in candidates:
            drug = record['Drug']
            process_count = record['ProcessCount']
            biological_processes = record['BiologicalProcesses']
            disease_gene_count = record['DiseaseGeneCount']
            drug_gene_count = record['DrugGeneCount']
            is_indication = record['IsIndication']
            
            # Apply soft cap to extreme values
            capped_process_count = min(process_count, max_process_count)
            capped_disease_gene_count = min(disease_gene_count, max_disease_gene_count)
            capped_drug_gene_count = min(drug_gene_count, max_drug_gene_count)
            
            # Apply dampened log-normalization (adding 1 to avoid log(0))
            # The 0.8 factor dampens the scores to prevent clustering at the top
            log_process_score = 0.8 * (math.log(capped_process_count + 1) / math.log(max_process_count + 1)) if max_process_count > 0 else 0
            log_disease_gene_score = 0.8 * (math.log(capped_disease_gene_count + 1) / math.log(max_disease_gene_count + 1)) if max_disease_gene_count > 0 else 0
            log_drug_gene_score = 0.8 * (math.log(capped_drug_gene_count + 1) / math.log(max_drug_gene_count + 1)) if max_drug_gene_count > 0 else 0
            
            # Calculate complexity factor with more conservative effect
            complexity_factor = 1.0
            if avg_process_count > 0:
                ratio = process_count / avg_process_count
                # More conservative scaling that ranges from approximately 0.95 to 1.05
                complexity_factor = 1.0 + (0.05 * (2.0 / (1.0 + math.exp(-ratio + 1.0)) - 1.0))
            
            # Calculate balance factor with more conservative effect
            balance_factor = 1.0
            if disease_gene_count > 0 and drug_gene_count > 0:
                disease_ratio = disease_gene_count / avg_disease_gene_count if avg_disease_gene_count > 0 else 1
                drug_ratio = drug_gene_count / avg_drug_gene_count if avg_drug_gene_count > 0 else 1
                ratio_difference = abs(disease_ratio - drug_ratio)
                # More conservative scaling that ranges from approximately 0.95 to 1.05
                balance_factor = 1.0 + (0.05 * (1.0 - min(ratio_difference / 2.0, 1.0)))
            
            # Calculate raw score with weighted components
            raw_score = (
                0.55 * log_process_score + 
                0.25 * log_disease_gene_score + 
                0.20 * log_drug_gene_score
            ) * complexity_factor * balance_factor
            
            # Track maximum raw score
            max_raw_score = max(max_raw_score, raw_score)
            
            candidates_with_scores.append({
                'drug': drug,
                'raw_score': raw_score,
                'process_count': process_count,
                'disease_gene_count': disease_gene_count,
                'drug_gene_count': drug_gene_count,
                'process_score': log_process_score,
                'disease_gene_score': log_disease_gene_score,
                'drug_gene_score': log_drug_gene_score,
                'complexity_factor': complexity_factor,
                'balance_factor': balance_factor,
                'biological_processes': biological_processes[:10] if len(biological_processes) > 10 else biological_processes,
                'is_indication': is_indication
            })
        
        # Filter out indication drugs if needed
        if not include_indications:
            candidates_with_scores = [c for c in candidates_with_scores if not c['is_indication']]
        
        # Second pass to normalize scores to a 0-0.95 range
        scored_candidates = []
        for candidate in candidates_with_scores:
            # Normalize to 0-0.95 range to prevent 100% scores
            normalized_score = 0.95 * (candidate['raw_score'] / max_raw_score) if max_raw_score > 0 else 0
            
            scored_candidates.append({
                'drug': candidate['drug'],
                'repurposing_score': round(normalized_score, 4),
                'process_count': candidate['process_count'],
                'disease_gene_count': candidate['disease_gene_count'],
                'drug_gene_count': candidate['drug_gene_count'],
                'process_score': round(candidate['process_score'], 4),
                'disease_gene_score': round(candidate['disease_gene_score'], 4),
                'drug_gene_score': round(candidate['drug_gene_score'], 4),
                'complexity_factor': round(candidate['complexity_factor'], 4),
                'balance_factor': round(candidate['balance_factor'], 4),
                'biological_processes': candidate['biological_processes'],
                'is_indication': candidate['is_indication']
            })
        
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