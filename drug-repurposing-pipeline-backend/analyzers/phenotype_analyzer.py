"""
Phenotype-based drug repurposing analyzer.
Finds drug candidates based on shared phenotypes with indication drugs.
Modified to optionally include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from collections import defaultdict
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging

logger = setup_logging("PhenotypeAnalyzer")

class PhenotypeAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates based on shared phenotypes (side effects)
    with drugs that are known to treat the target disease.
    """
    
    def get_candidates(self, disease_name, include_indications=True, limit=None, **kwargs):
        """
        Find drug candidates based on shared phenotypes with indication drugs.
        
        Args:
            disease_name (str): The disease to analyze
            include_indications (bool): Whether to include indication drugs in results
            limit (int, optional): Limit the number of relationships to query
            
        Returns:
            dict: Mapping of drug2 to its connections with indication drugs
        """
        logger.info(f"Finding phenotype-based drug candidates for {disease_name}...")
        
        # Get current indication drugs
        indication_drugs = self.get_indication_drugs(disease_name)
        
        # Optimized query that pre-calculates phenotype counts - adapted for new schema
        # Use backticks to handle the node label with special characters
        query = """
        MATCH (disease:disease)-[r1:indication]->(drug1:drug)-[r2:drug_effect]->(effect:`effect/phenotype`)<-[r3:drug_effect]-(drug2:drug)
        WHERE disease.name = $disease_name
          AND drug1 <> drug2
        WITH 
          disease.name AS Disease,
          drug1.name AS Drug1,
          drug2.name AS Drug2,
          count(DISTINCT effect.name) AS PhenotypeCount,
          drug2.name IN $indication_drugs AS IsIndication
        RETURN 
          Disease,
          Drug1,
          Drug2,
          PhenotypeCount,
          IsIndication
        ORDER BY PhenotypeCount DESC, Disease, Drug1, Drug2
        """
        
        if limit:
            query += f" LIMIT {limit}"
        
        phenotype_counts = self.db.execute_query(
            query, 
            {'disease_name': disease_name, 'indication_drugs': list(indication_drugs)}
        )
        logger.info(f"Found {len(phenotype_counts)} drug-drug connections with phenotype counts")
        
        # Process results to organize by drug2
        drug_connections = defaultdict(dict)
        
        for record in phenotype_counts:
            drug1 = record['Drug1']
            drug2 = record['Drug2']
            phenotype_count = record['PhenotypeCount']
            is_indication = record['IsIndication']
            
            if drug2 not in drug_connections:
                drug_connections[drug2] = {
                    'connections': {}, 
                    'total_phenotypes': 0,
                    'is_indication': is_indication
                }
            
            drug_connections[drug2]['connections'][drug1] = phenotype_count
            drug_connections[drug2]['total_phenotypes'] += phenotype_count
        
        logger.info(f"Processed {len(drug_connections)} potential drug candidates")
        
        # If we don't want to include indications, filter them out
        if not include_indications:
            drug_connections = {
                drug: data for drug, data in drug_connections.items() 
                if not data['is_indication']
            }
            logger.info(f"Filtered to {len(drug_connections)} drugs after removing indications")
            
        return drug_connections
    
    def get_phenotype_names(self, disease_name, **kwargs):
        """
        Retrieve a dictionary mapping each drug to its associated phenotype names.

        Args:
            disease_name (str): The disease to analyze.

        Returns:
            dict: {drug_name: [phenotype_name1, phenotype_name2, ...]}
        """
        
        # Updated query for new schema - using backticks for node label with special characters
        query = """
        MATCH (disease:disease)-[r1:indication]->(drug1:drug)
            -[r2:drug_effect]->(effect:`effect/phenotype`)
        WHERE disease.name = $disease_name
        WITH 
        drug1.name AS Drug,
        collect(DISTINCT effect.name) AS PhenotypeNames
        RETURN 
        Drug,
        PhenotypeNames
        ORDER BY size(PhenotypeNames) DESC
        """

        phenotype_results = self.db.execute_query(query, {'disease_name': disease_name})
        logger.info(f"Retrieved {len(phenotype_results)} drugs with associated phenotypes")

        # Convert results to a dictionary {drug_name: [phenotype1, phenotype2, ...]}
        drug_to_phenotype_dict = {entry['Drug']: entry['PhenotypeNames'] for entry in phenotype_results}

        return drug_to_phenotype_dict

    
    def score_candidates(self, drug_connections, max_candidates=500, include_indications=True, **kwargs):
        """
        Enhanced scoring for drug candidates based on phenotype connections.
        
        This corrected algorithm:
        1. Uses more conservative adjustment factors
        2. Applies a dampening factor to raw scores
        3. Ensures proper normalization prevents scores from reaching 100%
        4. Maintains meaningful differentiation between candidates
        
        Args:
            drug_connections (dict): Mapping of drug2 to their connections with pre-calculated counts
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Scored drug candidates with detailed component scores
        """
        logger.info("Scoring phenotype-based drug candidates with corrected algorithm...")
        
        if not drug_connections:
            logger.warning("No phenotype connections found to score")
            return []
        
        import math
        import statistics
        
        # First pass to get metrics for normalization
        drug1_counts = []
        phenotype_sums = []
        max_phenotype_per_connections = []
        
        for drug2, data in drug_connections.items():
            drug1_count = len(data['connections'])
            phenotype_sum = sum(data['connections'].values())
            max_phenotype_in_connections = max(data['connections'].values()) if data['connections'] else 0
            
            drug1_counts.append(drug1_count)
            phenotype_sums.append(phenotype_sum)
            max_phenotype_per_connections.append(max_phenotype_in_connections)
        
        # Calculate statistics for normalization
        drug1_counts.sort()
        phenotype_sums.sort()
        max_phenotype_per_connections.sort()
        
        p95_drug1_count = drug1_counts[min(int(len(drug1_counts) * 0.95), len(drug1_counts)-1)] if drug1_counts else 1
        p95_phenotype_sum = phenotype_sums[min(int(len(phenotype_sums) * 0.95), len(phenotype_sums)-1)] if phenotype_sums else 1
        p95_max_phenotype = max_phenotype_per_connections[min(int(len(max_phenotype_per_connections) * 0.95), len(max_phenotype_per_connections)-1)] if max_phenotype_per_connections else 1
        
        # Calculate averages
        avg_drug1_count = statistics.mean(drug1_counts) if drug1_counts else 0
        avg_phenotype_sum = statistics.mean(phenotype_sums) if phenotype_sums else 0
        
        # First pass to calculate raw scores and track maximum
        candidates_with_scores = []
        max_raw_score = 0
        
        for drug2, data in drug_connections.items():
            connections = data['connections']
            drug1_count = len(connections)
            phenotype_sum = sum(connections.values())
            is_indication = data.get('is_indication', False)
            
            max_phenotype_match = max(connections.values()) if connections else 0
            avg_phenotype_match = phenotype_sum / drug1_count if drug1_count > 0 else 0
            
            # Apply soft caps to reduce outlier impact
            capped_drug1_count = min(drug1_count, p95_drug1_count)
            capped_phenotype_sum = min(phenotype_sum, p95_phenotype_sum)
            
            # Apply logarithmic normalization with dampening
            log_drug1_score = 0.8 * (math.log(capped_drug1_count + 1) / math.log(p95_drug1_count + 1))
            log_phenotype_score = 0.8 * (math.log(capped_phenotype_sum + 1) / math.log(p95_phenotype_sum + 1))
            
            # Calculate connection strength factor (more conservative)
            strength_factor = 1.0
            if p95_max_phenotype > 0:
                norm_max_match = min(max_phenotype_match / p95_max_phenotype, 1.0)
                # More subtle effect (0.95-1.05 range)
                strength_factor = 0.95 + (0.1 * norm_max_match)
            
            # Calculate breadth factor (more conservative)
            breadth_factor = 1.0
            if avg_drug1_count > 0:
                ratio = drug1_count / avg_drug1_count
                # More subtle effect (0.95-1.05 range)
                breadth_factor = 1.0 + (0.05 * (2.0 / (1.0 + math.exp(-ratio + 1.0)) - 1.0))
            
            # Calculate consistency factor (more conservative)
            consistency_factor = 1.0
            if drug1_count > 1:
                phenotype_values = list(connections.values())
                stdev = statistics.stdev(phenotype_values) if len(phenotype_values) > 1 else 0
                cv = stdev / avg_phenotype_match if avg_phenotype_match > 0 else 0
                
                # More subtle effect (0.95-1.05 range)
                consistency_factor = 0.95 + (0.1 * (1.0 - min(cv, 1.0)))
            
            # Calculate raw score with weighted components
            raw_score = (
                0.50 * log_phenotype_score + 
                0.30 * log_drug1_score + 
                0.20 * (0.8 * (max_phenotype_match / p95_max_phenotype if p95_max_phenotype > 0 else 0))
            ) * strength_factor * breadth_factor * consistency_factor
            
            # Track maximum raw score
            max_raw_score = max(max_raw_score, raw_score)
            
            candidates_with_scores.append({
                'drug': drug2,
                'raw_score': raw_score,
                'connected_treatment_drugs': drug1_count,
                'total_phenotype_matches': phenotype_sum,
                'phenotype_score': log_phenotype_score,
                'connection_score': log_drug1_score,
                'strength_factor': strength_factor,
                'breadth_factor': breadth_factor,
                'consistency_factor': consistency_factor,
                'is_indication': is_indication,
                'connection_details': {
                    'treatment_drugs': list(connections.keys()),
                    'phenotype_counts_by_drug': connections,
                    'max_phenotype_match': max_phenotype_match,
                    'avg_phenotype_match': round(avg_phenotype_match, 2)
                }
            })
        
        # Filter out indication drugs if not needed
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
                'connected_treatment_drugs': candidate['connected_treatment_drugs'],
                'total_phenotype_matches': candidate['total_phenotype_matches'],
                'phenotype_score': round(candidate['phenotype_score'], 4),
                'connection_score': round(candidate['connection_score'], 4),
                'strength_factor': round(candidate['strength_factor'], 4),
                'breadth_factor': round(candidate['breadth_factor'], 4),
                'consistency_factor': round(candidate['consistency_factor'], 4),
                'is_indication': candidate['is_indication'],
                'connection_details': candidate['connection_details']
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
            include_indications (bool): Whether to include indication drugs in results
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