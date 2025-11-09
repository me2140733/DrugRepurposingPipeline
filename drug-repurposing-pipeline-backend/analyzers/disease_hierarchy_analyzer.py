"""
Disease hierarchy-based drug repurposing analyzer.
Finds drug candidates by analyzing parent-child disease relationships.
Modified to optionally include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
import math
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging

logger = setup_logging("DiseaseHierarchyAnalyzer")


class DiseaseHierarchyAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates based on parent-child disease relationships.
    Identifies drugs that treat diseases with hierarchical connections to the target disease.
    """

    def get_candidates(self, disease_name, indication_drugs=None, include_indications=True, **kwargs):
        """
        Find drug candidates based on parent-child disease relationships.

        Args:
            disease_name (str): The disease to analyze.
            indication_drugs (set, optional): Drugs that are current indications.
            include_indications (bool): Whether to include indication drugs in results.

        Returns:
            list: Drug candidates with their connections through the disease hierarchy.
        """
        logger.info(f"Searching for disease-hierarchy-based drug candidates for '{disease_name}'...")

        # Retrieve indication drugs if not provided
        if indication_drugs is None:
            indication_drugs = self.get_indication_drugs(disease_name)

        # Query for drugs treating parent-child related diseases - updated for new schema
        hierarchy_query = """
        MATCH (d1:disease {name: $disease_name})-[r1:disease_disease]->(d2:disease)
        MATCH (d2)<-[r3:indication]-(drug:drug)
        WHERE r1.display_relation = 'parent-child'
        """
        
        # Only filter out indication drugs if we don't want to include them
        if not include_indications:
            hierarchy_query += "AND NOT drug.name IN $indication_drugs\n"
        
        hierarchy_query += """
        RETURN 
          drug.name AS Drug,
          COLLECT(DISTINCT d2.name) AS RelatedDiseases,
          COUNT(DISTINCT d2.name) AS DiseaseCount,
          CASE WHEN drug.name IN $indication_drugs THEN true ELSE false END AS IsIndication
        ORDER BY DiseaseCount DESC
        """

        hierarchy_candidates = self.db.execute_query(
            hierarchy_query,
            {'disease_name': disease_name, 'indication_drugs': list(indication_drugs)}
        )

        candidate_count = len(hierarchy_candidates)
        logger.info(f"Found {candidate_count} drug candidates through disease hierarchy.")

        if candidate_count == 0:
            logger.warning(f"No parent-child disease connections found for '{disease_name}'.")

        return hierarchy_candidates

    def score_candidates(self, candidates, max_candidates=500, include_indications=True, **kwargs):
        """
        Score drug candidates based on disease hierarchy relationships.
        
        Args:
            candidates (list): Records with drug candidates treating related diseases
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Scored drug candidates
        """
        logger.info("Scoring disease-hierarchy-based drug candidates...")
        
        if not candidates:
            logger.warning("No disease hierarchy candidates found to score")
            return []
        
        # Find maximum values for normalization
        max_disease_count = max(record['DiseaseCount'] for record in candidates) if candidates else 1
        
        scored_candidates = []
        for record in candidates:
            drug = record['Drug']
            disease_count = record['DiseaseCount']
            related_diseases = record['RelatedDiseases']
            is_indication = record['IsIndication']
            
            # Simple linear normalization
            hierarchy_score = disease_count / max_disease_count
            
            candidate = {
                'drug': drug,
                'repurposing_score': round(hierarchy_score, 4),
                'related_disease_count': disease_count,
                'related_diseases': related_diseases,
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