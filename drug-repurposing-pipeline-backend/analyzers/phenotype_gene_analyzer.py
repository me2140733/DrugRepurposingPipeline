"""
Phenotype-Gene based drug repurposing analyzer.
Finds drug candidates based on pathways: 
disease → phenotype → gene ← drug
Modified to include indication drugs in results.
Adapted for the new knowledge graph schema.
"""
from analyzers.base_analyzer import BaseAnalyzer
from utils.logging_utils import setup_logging

logger = setup_logging("PhenotypeGeneAnalyzer")

class PhenotypeGeneAnalyzer(BaseAnalyzer):
    """
    Analyzer that finds drug candidates by tracing paths:
    disease -- (disease_phenotype_positive) --> effect/phenotype -- (associated_with) --> gene/protein <-- (target) -- drug
    
    This approach prioritizes drugs that:
    1. Target genes associated with disease phenotypes
    2. Address multiple phenotypes of the disease
    3. Have stronger connections to disease-relevant genes
    """
    
    def get_candidates(self, disease_name, indication_drugs=None, include_indications=False, **kwargs):
        """
        Find drug candidates based on disease phenotype to gene to drug pathways.
        
        Args:
            disease_name (str): The disease to analyze
            indication_drugs (set, optional): Set of drugs that are current indications
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Records with drug candidates and their pathway metrics
        """
        logger.info(f"Finding phenotype-gene pathway candidates for {disease_name}...")
        
        # Get indication drugs if not provided
        if indication_drugs is None:
            indication_drugs = self.get_indication_drugs(disease_name)
        
        # Modified query for the new knowledge graph schema
        pathway_query = """
        MATCH (disease:disease {name: $disease_name})
            -[r1:disease_phenotype_positive]->(phenotype:`effect/phenotype`)
            -[r2:phenotype_protein]->(gene:gene_protein)
            <-[r3:drug_protein]-(drug:drug)
        WHERE 
            r1.display_relation = 'phenotype present'
            AND r2.display_relation = 'associated with'
            AND r3.display_relation = 'target'
        """
        
        # Only filter out indication drugs if we don't want to include them
        if not include_indications:
            pathway_query += "AND NOT drug.name IN $indication_drugs\n"
        
        pathway_query += """
        WITH 
            drug.name AS Drug,
            count(DISTINCT phenotype.name) AS PhenotypeCount,
            count(DISTINCT gene.name) AS GeneCount,
            collect(DISTINCT phenotype.name) AS Phenotypes,
            collect(DISTINCT gene.name) AS Genes,
            count(DISTINCT phenotype) * count(DISTINCT gene) AS PathwayStrength,
            CASE WHEN drug.name IN $indication_drugs THEN true ELSE false END AS IsIndication
        RETURN 
            Drug,
            PhenotypeCount,
            GeneCount,
            Phenotypes,
            Genes,
            PathwayStrength,
            IsIndication
        ORDER BY PathwayStrength DESC, PhenotypeCount DESC, GeneCount DESC
        """
        
        phenotype_gene_candidates = self.db.execute_query(
            pathway_query, 
            {
                'disease_name': disease_name,
                'indication_drugs': list(indication_drugs)
            }
        )
        
        logger.info(f"Found {len(phenotype_gene_candidates)} drug candidates through phenotype-gene pathways")
        return phenotype_gene_candidates
    
    def score_candidates(self, candidates, max_candidates=500, include_indications=True, **kwargs):
        """
        Score drug candidates based on phenotype-gene pathway metrics.
        Prioritizes drugs targeting more genes associated with more phenotypes.
        Modified to include indication drugs in results.
        
        Args:
            candidates (list): Records with drug candidates and their pathway metrics
            max_candidates (int): Maximum number of candidates to return
            include_indications (bool): Whether to include indication drugs in results
            
        Returns:
            list: Scored drug candidates
        """
        logger.info("Scoring phenotype-gene pathway candidates...")
        
        if not candidates:
            logger.warning("No phenotype-gene pathway candidates found to score")
            return []
        
        # Find maximum values for normalization
        max_phenotype_count = max(record['PhenotypeCount'] for record in candidates)
        max_gene_count = max(record['GeneCount'] for record in candidates)
        max_pathway_strength = max(record['PathwayStrength'] for record in candidates)
        
        scored_candidates = []
        for record in candidates:
            drug = record['Drug']
            phenotype_count = record['PhenotypeCount']
            gene_count = record['GeneCount']
            phenotypes = record['Phenotypes']
            genes = record['Genes']
            pathway_strength = record['PathwayStrength']
            is_indication = record['IsIndication'] if 'IsIndication' in record else False
            
            # Normalize metrics
            norm_phenotype_score = phenotype_count / max_phenotype_count if max_phenotype_count > 0 else 0
            norm_gene_score = gene_count / max_gene_count if max_gene_count > 0 else 0
            norm_pathway_score = pathway_strength / max_pathway_strength if max_pathway_strength > 0 else 0
            
            # Calculate final score with weighted emphasis on phenotype coverage
            # 60% weight on phenotypes, 20% on genes, 20% on overall pathway strength
            repurposing_score = (
                0.6 * norm_phenotype_score + 
                0.2 * norm_gene_score + 
                0.2 * norm_pathway_score
            )
            
            candidate = {
                'drug': drug,
                'repurposing_score': round(repurposing_score, 4),
                'phenotype_count': phenotype_count,
                'gene_count': gene_count,
                'pathway_strength': pathway_strength,
                'phenotype_normalized_score': round(norm_phenotype_score, 4),
                'gene_normalized_score': round(norm_gene_score, 4), 
                'pathway_normalized_score': round(norm_pathway_score, 4),
                'phenotypes': phenotypes[:10] if len(phenotypes) > 10 else phenotypes,  # Limit to first 10
                'genes': genes[:10] if len(genes) > 10 else genes,  # Limit to first 10
                'is_indication': is_indication  # Add flag to identify indication drugs
            }
            
            scored_candidates.append(candidate)
        
        # Sort by score
        scored_candidates.sort(key=lambda x: x['repurposing_score'], reverse=True)
        
        return scored_candidates[:max_candidates]