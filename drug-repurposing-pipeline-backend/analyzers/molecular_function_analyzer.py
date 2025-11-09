"""
Molecular Function based drug repurposing analyzer.
Finds drug candidates based on pathways: 
disease → gene → molecular_function ← gene ← drug
Modified to optionally include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging
import logging
import numpy as np

logger = setup_logging("MolecularFunctionAnalyzer")

class MolecularFunctionAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates by tracing paths:
    disease → gene → molecular_function ← gene ← drug
    
    This approach identifies drugs that target genes involved in the same molecular
    functions as genes associated with the disease.
    """
    
    def get_candidates(self, disease_name, indication_drugs=None, include_indications=True, **kwargs):
        """
        Find drug candidates based on shared molecular functions between
        disease genes and drug targets.
        
        Args:
            disease_name (str): The disease to analyze
            indication_drugs (set, optional): Set of drugs to exclude as they are current indications
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Records with drug candidates and their molecular function metrics
        """
        logger.info(f"Finding molecular function pathway candidates for {disease_name}...")
        
        # Get indication drugs if not provided
        if indication_drugs is None:
            indication_drugs = self.get_indication_drugs(disease_name)
        
        # Updated query for the new schema - fixed relationships and structure
        mol_func_query = """
        MATCH (disease:disease {name: $disease_name})
            -[r1:disease_protein]->(gene:gene_protein)
            -[r2:molfunc_protein]->(mf:molecular_function)
        WHERE r1.display_relation = 'associated with'
        AND r2.display_relation = 'interacts with'
        WITH disease, mf, collect(DISTINCT gene.name) AS DiseaseGenes
        MATCH (gene2:gene_protein)-[r3:molfunc_protein]->(mf),
              (drug:drug)-[r4:drug_protein]->(gene2)
        WHERE r3.display_relation = 'interacts with'
        AND r4.display_relation = 'target'
        """

        # Only filter out indication drugs if we don't want to include them
        if not include_indications:
            mol_func_query += "WHERE NOT drug.name IN $indication_drugs\n"

        mol_func_query += """
        WITH 
            drug.name AS Drug,
            count(DISTINCT mf.name) AS FunctionCount,
            collect(DISTINCT mf.name) AS MolecularFunctions,
            count(DISTINCT DiseaseGenes) AS DiseaseGeneCount,
            count(DISTINCT gene2.name) AS DrugGeneCount,
            CASE WHEN drug.name IN $indication_drugs THEN true ELSE false END AS IsIndication
        RETURN 
            Drug,
            FunctionCount,
            MolecularFunctions,
            DiseaseGeneCount,
            DrugGeneCount,
            IsIndication
        ORDER BY FunctionCount DESC, DrugGeneCount DESC
        LIMIT 500
        """
        
        molecular_function_candidates = self.db.execute_query(
            mol_func_query, 
            {
                'disease_name': disease_name,
                'indication_drugs': list(indication_drugs)
            }
        )
        
        logger.info(f"Found {len(molecular_function_candidates)} drug candidates through molecular function pathways")
        return molecular_function_candidates
    

    def get_molecular_functions(self, disease_name, **kwargs):
        """
        Retrieve a dictionary mapping drugs to their associated molecular functions.

        Args:
            disease_name (str): The disease to analyze

        Returns:
            dict: Dictionary mapping drug names to lists of molecular functions
        """
        # Fixed query for the new schema
        mol_func_query = """
        MATCH (disease:disease {name: $disease_name})
            -[r1:disease_protein]->(gene:gene_protein)
            -[r2:molfunc_protein]->(mf:molecular_function)
        WHERE r1.display_relation = 'associated with'
        AND r2.display_relation = 'interacts with'
        WITH disease, mf
        MATCH (gene2:gene_protein)-[r3:molfunc_protein]->(mf),
              (drug:drug)-[r4:drug_protein]->(gene2)
        WHERE r3.display_relation = 'interacts with'
        AND r4.display_relation = 'target'
        WITH 
            drug.name AS Drug,
            collect(DISTINCT mf.name) AS MolecularFunctions
        RETURN 
            Drug,
            MolecularFunctions
        ORDER BY size(MolecularFunctions) DESC
        """

        molecular_function_candidates = self.db.execute_query(
            mol_func_query, 
            {
                'disease_name': disease_name
            }
        )

        # Convert query result to dictionary {drug1: [MolecularFunctions], drug2: [MolecularFunctions]}
        drug_function_dict = {entry['Drug']: entry['MolecularFunctions'] for entry in molecular_function_candidates}

        return drug_function_dict


    def score_candidates(self, candidates, max_candidates=500, include_indications=True, **kwargs):
        """
        Enhanced scoring for drug candidates based on molecular function pathway metrics.
        
        This corrected algorithm:
        1. Uses more conservative scaling factors
        2. Ensures scores are well-differentiated and don't cluster at 100%
        3. Applies a final normalization to keep scores in a realistic range
        4. Makes adjustment factors more subtle in their effects
        
        Args:
            candidates (list): List of dictionaries with drug candidate metrics
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: List of scored drug candidates with detailed component scores
        """
        logger.info("Scoring molecular function pathway candidates with corrected algorithm...")
        
        if not candidates:
            logger.warning("No candidates found to score.")
            return []
        
        try:
            import math
            import numpy as np
            
            # Extract metric values
            function_counts = np.array([c.get('FunctionCount', 0) for c in candidates])
            disease_gene_counts = np.array([c.get('DiseaseGeneCount', 0) for c in candidates])
            drug_gene_counts = np.array([c.get('DrugGeneCount', 0) for c in candidates])
            
            # Calculate percentiles to handle outliers
            p95_function_count = np.percentile(function_counts, 95) if len(function_counts) > 0 else 1
            p95_disease_gene_count = np.percentile(disease_gene_counts, 95) if len(disease_gene_counts) > 0 else 1
            p95_drug_gene_count = np.percentile(drug_gene_counts, 95) if len(drug_gene_counts) > 0 else 1
            
            # Calculate averages for reference
            avg_function_count = np.mean(function_counts) if len(function_counts) > 0 else 0
            avg_disease_gene_count = np.mean(disease_gene_counts) if len(disease_gene_counts) > 0 else 0
            avg_drug_gene_count = np.mean(drug_gene_counts) if len(drug_gene_counts) > 0 else 0
            
            # First pass to calculate raw scores and track maximum
            candidates_with_scores = []
            max_raw_score = 0
            
            for record in candidates:
                drug = record.get('Drug', 'Unknown')
                function_count = record.get('FunctionCount', 0)
                disease_gene_count = record.get('DiseaseGeneCount', 0)
                drug_gene_count = record.get('DrugGeneCount', 0)
                molecular_functions = record.get('MolecularFunctions', [])
                is_indication = record.get('IsIndication', False)
                
                # Apply soft cap to extreme values
                capped_function_count = min(function_count, p95_function_count)
                capped_disease_gene_count = min(disease_gene_count, p95_disease_gene_count)
                capped_drug_gene_count = min(drug_gene_count, p95_drug_gene_count)
                
                # Apply log normalization with dampening factor
                log_function_score = 0.8 * (math.log(capped_function_count + 1) / math.log(p95_function_count + 1))
                log_disease_gene_score = 0.8 * (math.log(capped_disease_gene_count + 1) / math.log(p95_disease_gene_count + 1))
                log_drug_gene_score = 0.8 * (math.log(capped_drug_gene_count + 1) / math.log(p95_drug_gene_count + 1))
                
                # Calculate function diversity factor (more subtle effect)
                diversity_factor = 1.0
                if avg_function_count > 0:
                    ratio = function_count / avg_function_count
                    # More conservative adjustment (0.95-1.05 range)
                    diversity_factor = 1.0 + (0.05 * (2.0 / (1.0 + math.exp(-ratio + 1.0)) - 1.0))
                
                # Calculate gene balance factor (more subtle effect)
                balance_factor = 1.0
                if disease_gene_count > 0 and drug_gene_count > 0:
                    # Ideal ratio would be 1:1 (equal representation)
                    if drug_gene_count > disease_gene_count:
                        balance = disease_gene_count / drug_gene_count
                    else:
                        balance = drug_gene_count / disease_gene_count
                    # More conservative adjustment (0.95-1.05 range)
                    balance_factor = 0.95 + (0.1 * balance)
                
                # Compute weighted repurposing score with adjusted weights
                raw_score = (
                    0.55 * log_function_score +
                    0.25 * log_disease_gene_score +
                    0.20 * log_drug_gene_score
                ) * diversity_factor * balance_factor
                
                # Track maximum raw score
                max_raw_score = max(max_raw_score, raw_score)
                
                candidates_with_scores.append({
                    'drug': drug,
                    'raw_score': raw_score,
                    'function_count': function_count,
                    'disease_gene_count': disease_gene_count,
                    'drug_gene_count': drug_gene_count,
                    'function_score': log_function_score,
                    'disease_gene_score': log_disease_gene_score,
                    'drug_gene_score': log_drug_gene_score,
                    'diversity_factor': diversity_factor,
                    'balance_factor': balance_factor,
                    'molecular_functions': molecular_functions[:10],
                    'is_indication': is_indication
                })
            
            # Filter out indication drugs if needed
            if not include_indications:
                candidates_with_scores = [c for c in candidates_with_scores if not c['is_indication']]
            
            # Second pass to normalize scores
            scored_candidates = []
            for candidate in candidates_with_scores:
                # Normalize to a 0-0.95 range
                normalized_score = 0.95 * (candidate['raw_score'] / max_raw_score) if max_raw_score > 0 else 0
                
                scored_candidates.append({
                    'drug': candidate['drug'],
                    'repurposing_score': round(normalized_score, 4),
                    'function_count': candidate['function_count'],
                    'disease_gene_count': candidate['disease_gene_count'],
                    'drug_gene_count': candidate['drug_gene_count'],
                    'function_score': round(candidate['function_score'], 4),
                    'disease_gene_score': round(candidate['disease_gene_score'], 4),
                    'drug_gene_score': round(candidate['drug_gene_score'], 4),
                    'diversity_factor': round(candidate['diversity_factor'], 4),
                    'balance_factor': round(candidate['balance_factor'], 4),
                    'molecular_functions': candidate['molecular_functions'],
                    'is_indication': candidate['is_indication']
                })
            
            # Sort candidates in descending order of score
            return sorted(scored_candidates, key=lambda x: x['repurposing_score'], reverse=True)[:max_candidates]
        
        except Exception as e:
            logger.error(f"Error scoring candidates: {e}", exc_info=True)
            return []
            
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